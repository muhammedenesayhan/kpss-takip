"""Ana Tarama, Filtreleme, Resmî Doğrulama, Tekilleştirme ve Günlük Bildirim Orkestratörü."""
from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from .classifier import ClassificationResult, classify_listing
from .config import (
    FCM_DISABLED_CODE,
    LEGACY_NOTIFICATIONS_DISABLED_CODE,
    LEGACY_NOTIFICATIONS_DISABLED_MESSAGE,
    get_settings,
)
from .core.locks import acquire_scan_lock, is_scan_lock_held
from .db import init_db, session_scope
from .dedup import (
    SOURCE_PRIORITY,
    build_fingerprint,
    find_cross_source_duplicate,
    normalize_institution_key,
)
from .models import (
    ATTENTION,
    ELIGIBLE,
    NOT_JOB,
    ST_ACTIVE,
    ST_CANCELLED,
    ST_EXPIRED,
    ST_REMOVED,
    ST_UPCOMING,
    Listing,
    ProcessedDocument,
    ScanRun,
    SourceStatus,
    utcnow_naive,
)
from .notifier import send_and_record_daily_report
from .services.listing_enrichment import apply_structured_fields
from .telegram_notifier import send_and_record_telegram_report
from .schemas import RawListing
from .scrapers.base import ScrapeOutcome
from .scrapers.generic_official import GenericOfficialScraper
from .scrapers.ilangovtr import IlanGovTrScraper
from .scrapers.iskur import IskurScraper
from .scrapers.kariyerkapisi import KariyerKapisiScraper
from .scrapers.news_discovery import NewsDiscoveryScraper
from .scrapers.osym import OsymScraper
from .scrapers.resmigazete import ResmiGazeteScraper
from .utils import BELIRTILMEMIS, make_uid, sha256_text, tr_lower

logger = logging.getLogger(__name__)


def is_scan_running(target_engine: Engine | None = None) -> bool:
    """Yerel SQLite veya dağıtık PostgreSQL (pg_locks) tarama kilidinin durumunu döndürür."""
    return is_scan_lock_held(engine=target_engine)


def _record_source_status(session: Session, outcome: ScrapeOutcome, duration_ms: int) -> None:
    now_utc = utcnow_naive()
    row = session.get(SourceStatus, outcome.source_name)
    if row is None:
        row = SourceStatus(name=outcome.source_name, display_name=outcome.display_name)
        session.add(row)
    row.display_name = outcome.display_name
    row.last_run_at = now_utc
    row.last_status = outcome.status
    row.duration_ms = duration_ms
    row.items_last_run = len(outcome.listings)
    if outcome.status == "ok":
        row.last_success_at = now_utc
        row.last_error = "; ".join(outcome.notes[:2])
        row.consecutive_failures = 0
    else:
        row.last_error = outcome.error_message[:800]
        if outcome.status == "error":
            row.consecutive_failures = (row.consecutive_failures or 0) + 1


def _handle_cancellation_notice(session: Session, raw: RawListing) -> int:
    """İptal ilanı geldiğinde aynı kuruma ait aktif ilanları kontrol edip iptal durumuna çeker."""
    ikey = normalize_institution_key(raw.institution)
    if not ikey:
        return 0
    cancel_low = tr_lower(f"{raw.title} {raw.raw_text}")
    # Öğretim üyesi iptali ise lise/sözleşmeli ilanları iptal etme
    if "öğretim üyesi" in cancel_low or "öğretim elemanı" in cancel_low:
        return 0

    candidates = session.scalars(
        select(Listing).where(
            Listing.duplicate_of.is_(None),
            Listing.status.in_([ST_ACTIVE, ST_UPCOMING]),
        )
    ).all()
    affected = 0
    for c in candidates:
        if normalize_institution_key(c.institution) == ikey:
            c.status = ST_CANCELLED
            c.status_notified_at = None
            c.verification_note = f"İptal duyurusu tespit edildi ({raw.official_url})"
            c.updated_at = datetime.now(timezone.utc)
            affected += 1
    return affected


def _upsert_listing(
    session: Session,
    raw: RawListing,
    cls: ClassificationResult,
    now_utc: datetime,
) -> tuple[Listing, bool]:
    """Tekil bir ilanı ekler veya günceller. (kayıt, yeni_mi) döndürür."""
    uid = make_uid(raw.source, raw.external_id)
    existing = session.scalars(select(Listing).where(Listing.uid == uid)).first()
    c_hash = sha256_text(f"{raw.title}|{cls.position_summary}|{cls.end_date}|{raw.raw_text[:4000]}")
    fp = build_fingerprint(raw.institution, raw.title, cls.position_summary, cls.end_date)

    if existing is not None:
        now_aware = now_utc.replace(tzinfo=timezone.utc) if now_utc.tzinfo is None else now_utc.astimezone(timezone.utc)
        existing.last_seen_at = now_utc
        existing.last_checked_at = now_utc
        status_changed = False
        if existing.status not in (ST_CANCELLED,) and existing.status != cls.status:
            existing.status = cls.status
            status_changed = True
        if existing.content_hash != c_hash:
            existing.title = raw.title or existing.title
            existing.institution = raw.institution or existing.institution
            existing.positions_json = json.dumps(cls.positions_data, ensure_ascii=False)
            existing.position_summary = cls.position_summary
            existing.total_count = cls.total_count
            existing.locations = cls.locations
            existing.education_req = cls.education_req
            existing.kpss_type = cls.kpss_type
            existing.min_score = cls.min_score
            existing.kpss_required = cls.kpss_required
            existing.age_req = cls.age_req
            existing.special_conditions = cls.special_conditions
            existing.application_method = cls.application_method
            existing.start_date = cls.start_date or existing.start_date
            existing.end_date = cls.end_date or existing.end_date
            existing.eligibility = cls.eligibility
            existing.eligibility_reasons = "; ".join(cls.reasons)
            existing.content_hash = c_hash
            existing.updated_content_at = now_utc
            apply_structured_fields(existing, now_utc=now_aware, force_touch_updated_at=True)
        elif status_changed or existing.updated_at is None:
            apply_structured_fields(existing, now_utc=now_aware, force_touch_updated_at=status_changed)
        return existing, False

    # Yeni kayıt: kaynaklar arası kopya kontrolü
    dup_master: Listing | None = None
    if cls.eligibility in (ELIGIBLE, ATTENTION, "uncertain"):
        dup_master = find_cross_source_duplicate(
            session,
            uid=uid,
            source=raw.source,
            institution=raw.institution,
            title=raw.title,
            position_summary=cls.position_summary,
            official_url=raw.official_url,
            apply_url=raw.apply_url,
            end_date=cls.end_date,
            published_date=raw.published_date,
        )

    row = Listing(
        uid=uid,
        source=raw.source,
        external_id=raw.external_id[:495],
        fingerprint=fp,
        institution=(raw.institution or BELIRTILMEMIS)[:495],
        title=raw.title or BELIRTILMEMIS,
        positions_json=json.dumps(cls.positions_data, ensure_ascii=False),
        position_summary=cls.position_summary,
        total_count=cls.total_count,
        locations=cls.locations,
        education_req=cls.education_req,
        kpss_type=cls.kpss_type,
        min_score=cls.min_score,
        kpss_required=cls.kpss_required,
        age_req=cls.age_req,
        special_conditions=cls.special_conditions,
        application_method=cls.application_method,
        official_url=raw.official_url,
        apply_url=raw.apply_url or raw.official_url,
        discovered_via=raw.discovered_via,
        published_date=raw.published_date,
        start_date=cls.start_date,
        end_date=cls.end_date,
        status=cls.status,
        eligibility=cls.eligibility,
        eligibility_reasons="; ".join(cls.reasons),
        verified=raw.verified,
        verification_note=raw.verification_note,
        content_hash=c_hash,
        raw_text=(raw.raw_text or "")[:20000],
        first_seen_at=now_utc,
        last_seen_at=now_utc,
        last_checked_at=now_utc,
    )
    now_aware = now_utc.replace(tzinfo=timezone.utc) if now_utc.tzinfo is None else now_utc.astimezone(timezone.utc)
    apply_structured_fields(row, now_utc=now_aware, force_touch_updated_at=True)
    session.add(row)
    session.flush()

    if dup_master is not None:
        my_prio = SOURCE_PRIORITY.get(raw.source, 5)
        master_prio = SOURCE_PRIORITY.get(dup_master.source, 5)
        if my_prio < master_prio and raw.verified:
            # Yeni gelen kayıt daha yetkili bir resmi kaynaksa (ör. önce haber keşfi, sonra Kariyer Kapısı)
            dup_master.duplicate_of = row.id
            if dup_master.notified_new_at and not row.notified_new_at:
                row.notified_new_at = dup_master.notified_new_at
        else:
            row.duplicate_of = dup_master.id
            # Eksik başvuru linki veya tarih varsa ana kaydı zenginleştir
            if (not dup_master.apply_url or dup_master.apply_url == dup_master.official_url) and raw.apply_url:
                dup_master.apply_url = raw.apply_url
            if not dup_master.end_date and cls.end_date:
                dup_master.end_date = cls.end_date

    return row, True


def _refresh_lifecycle_statuses(
    session: Session,
    now_local: datetime,
    active_sets: dict[str, set[str]],
) -> None:
    """Süresi dolan aktif ilanları 'süresi doldu', tam liste veren kaynaklardan erken kalkanları 'yayından kaldırıldı' yapar."""
    now_naive = now_local.replace(tzinfo=None)
    now_aware = datetime.now(timezone.utc)
    active_rows = session.scalars(
        select(Listing).where(Listing.status.in_([ST_ACTIVE, ST_UPCOMING]))
    ).all()
    for item in active_rows:
        if item.end_date is not None and item.end_date < now_naive:
            item.status = ST_EXPIRED
            item.updated_at = now_aware
            continue
        if item.start_date is not None and item.start_date <= now_naive and item.status == ST_UPCOMING:
            item.status = ST_ACTIVE
            item.updated_at = now_aware
        src_active = active_sets.get(item.source)
        if src_active is not None and len(src_active) >= 5 and item.external_id not in src_active:
            if item.end_date is None or item.end_date > now_naive:
                item.status = ST_REMOVED
                item.status_notified_at = None
                item.updated_at = now_aware


def run_full_scan(
    *,
    trigger: str = "manual",
    send_email: bool = True,
    send_telegram: bool = True,
    send_fcm: bool = False,
    include_fcm_daily_digest: bool = False,
    fcm_transport=None,
    only_sources: set[str] | None = None,
    target_engine: Engine | None = None,
) -> dict:
    """Tüm etkin kaynakları dağıtık kilit altında tarar, filtreler, tekilleştirir ve kaydeder."""
    with acquire_scan_lock(engine=target_engine) as scan_lock:
        if not scan_lock.acquired:
            logger.warning(
                "Tarama atlandı: dağıtık kilit başka bir süreç/worker tarafından tutuluyor "
                "(backend=%s, lock_key=%s, trigger=%s).",
                scan_lock.backend,
                scan_lock.lock_key,
                trigger,
            )
            return {
                "status": "skipped_locked",
                "already_running": True,
                "lock_backend": scan_lock.backend,
                "message": "Başka bir tarama şu anda devam ediyor (dağıtık kilit aktif).",
            }

        init_db(target_engine=target_engine)
        settings = get_settings()
        now_local = datetime.now(settings.tz)
        log_lines: list[str] = []

        with session_scope(target_engine=target_engine) as session:
            existing_total = session.scalar(select(func.count(Listing.id))) or 0
            first_run = existing_total == 0
            known_urls = set(session.scalars(select(ProcessedDocument.url)).all())

            scan_run = ScanRun(trigger=trigger, started_at=utcnow_naive(), status="running")
            session.add(scan_run)
            session.flush()
            run_id = scan_run.id

        # Öncelik sırasına göre tarayıcılar (Kariyer Kapısı -> İŞKUR -> Resmî Gazete -> ÖSYM -> Kurumlar -> ilan.gov.tr -> Keşif)
        primary_scrapers = [
            KariyerKapisiScraper(),
            IskurScraper(),
            ResmiGazeteScraper(),
            OsymScraper(),
            IlanGovTrScraper(),
        ]

        outcomes: list[tuple[ScrapeOutcome, int]] = []
        active_sets: dict[str, set[str]] = {}

        for scraper in primary_scrapers:
            if only_sources and scraper.name not in only_sources:
                continue
            if not settings.source_enabled(scraper.name):
                continue
            t0 = time.monotonic()
            try:
                out = scraper.scrape(known_urls=known_urls, first_run=first_run)
            except Exception as exc:
                logger.exception("Tarayıcı beklenmeyen hata (%s)", scraper.name)
                out = ScrapeOutcome(scraper.name, scraper.display_name, status="error", error_message=str(exc))
            dt_ms = int((time.monotonic() - t0) * 1000)
            outcomes.append((out, dt_ms))
            if out.status == "ok" and out.active_external_ids is not None:
                active_sets[scraper.name] = out.active_external_ids
            msg_line = (
                f"[{out.display_name}] durum={out.status} ilan={len(out.listings)} süre={dt_ms}ms "
                f"{out.error_message or ' '.join(out.notes)}"
            )
            logger.info("%s", msg_line)
            log_lines.append(msg_line)

        # Doğrulanmış resmî kurum duyuru sayfaları (farklı alan adları paralel, alan adı başına hız sınırı korunarak)
        if (not only_sources or "generic" in only_sources) and settings.source_enabled("generic"):
            from concurrent.futures import ThreadPoolExecutor, as_completed
            from .config import load_generic_sources

            gen = GenericOfficialScraper()
            gen_sources = load_generic_sources()

            def _run_one_gen(scfg: dict) -> tuple[ScrapeOutcome, int]:
                ts = time.monotonic()
                o = gen.scrape_single_source(scfg, known_urls=known_urls)
                return o, int((time.monotonic() - ts) * 1000)

            with ThreadPoolExecutor(max_workers=6) as pool:
                futs = [pool.submit(_run_one_gen, sc) for sc in gen_sources]
                for fut in as_completed(futs):
                    out, dt_ms = fut.result()
                    outcomes.append((out, dt_ms))
                    if out.listings or out.status != "ok":
                        gline = f"[{out.display_name}] durum={out.status} aday={len(out.listings)} süre={dt_ms}ms {out.error_message}"
                        logger.info("%s", gline)
                        log_lines.append(gline)

        # Son olarak haber keşif & resmî kaynak doğrulama modülü (resmî kaynaklardan sonra çalışır ki mükerrerler otomatik eşleşsin)
        if (not only_sources or "news_discovery" in only_sources) and settings.source_enabled("news_discovery"):
            nd = NewsDiscoveryScraper()
            t0 = time.monotonic()
            out = nd.scrape(known_urls=known_urls, first_run=first_run)
            dt_ms = int((time.monotonic() - t0) * 1000)
            outcomes.append((out, dt_ms))
            log_lines.append(
                f"[{out.display_name}] durum={out.status} keşif={len(out.listings)} süre={dt_ms}ms {' '.join(out.notes)}"
            )

        # Veritabanına işleme ve sınıflandırma
        found_count = 0
        new_count = 0
        new_eligible_count = 0
        new_eligible_ids: list[int] = []
        error_count = 0
        email_result: dict = {"sent": False, "error": "E-posta gönderimi istenmedi"}
        telegram_result: dict = {"sent": False, "error": "Telegram gönderimi istenmedi"}
        fcm_result: dict = {
            "status": "not_requested",
            "candidates": 0,
            "claimed": 0,
            "sent": 0,
            "skipped_duplicate": 0,
            "token_invalid": 0,
            "failed": 0,
            "disabled_devices": 0,
        }

        with session_scope(target_engine=target_engine) as session:
            now_utc = utcnow_naive()
            now_local = datetime.now(settings.tz)

            for out, dt_ms in outcomes:
                _record_source_status(session, out, dt_ms)
                if out.status == "error":
                    error_count += 1

                for raw in out.listings:
                    found_count += 1
                    cls = classify_listing(raw, now_local=now_local)

                    # Belge URL'sini işlenmiş olarak işaretle (Resmî Gazete PDF / kurum detay / keşif URL'lerini tekrar indirmemek için)
                    doc_url = raw.discovered_via or (
                        raw.official_url if raw.source in ("resmigazete", "generic", "osym", "ilangovtr") else ""
                    )
                    if doc_url and len(doc_url) < 990 and doc_url not in known_urls:
                        known_urls.add(doc_url)
                        session.add(
                            ProcessedDocument(
                                url=doc_url,
                                source=raw.source,
                                relevant=cls.eligibility in (ELIGIBLE, ATTENTION, "uncertain"),
                                note=cls.eligibility,
                                processed_at=now_utc,
                            )
                        )

                    if raw.is_cancellation or cls.status == ST_CANCELLED:
                        _handle_cancellation_notice(session, raw)
                        continue

                    # Personel ilanı olmayan genel duyuruları (ihale, sınav sonucu vb.) tabloyu şişirmemek için atla
                    if cls.eligibility == NOT_JOB:
                        continue

                    row, is_new = _upsert_listing(session, raw, cls, now_utc)
                    if is_new and row.duplicate_of is None:
                        new_count += 1
                        if row.eligibility in (ELIGIBLE, ATTENTION) and row.verified:
                            new_eligible_count += 1
                            if row.id is not None:
                                new_eligible_ids.append(row.id)

            _refresh_lifecycle_statuses(session, now_local, active_sets)
            session.flush()

            if not settings.enable_legacy_notifications:
                if send_telegram:
                    telegram_result = {
                        "sent": False,
                        "disabled": True,
                        "reason": LEGACY_NOTIFICATIONS_DISABLED_CODE,
                        "error": LEGACY_NOTIFICATIONS_DISABLED_MESSAGE,
                    }
                if send_email:
                    email_result = {
                        "sent": False,
                        "disabled": True,
                        "reason": LEGACY_NOTIFICATIONS_DISABLED_CODE,
                        "error": LEGACY_NOTIFICATIONS_DISABLED_MESSAGE,
                    }
                if send_telegram or send_email:
                    log_lines.append(
                        f"[BİLDİRİM] {LEGACY_NOTIFICATIONS_DISABLED_CODE} (ENABLE_LEGACY_NOTIFICATIONS=false)"
                    )
            else:
                will_send_email = send_email and settings.email_configured
                will_send_tg = send_telegram and settings.telegram_configured

                if will_send_tg:
                    telegram_result = send_and_record_telegram_report(
                        session,
                        kind="telegram",
                        mark_notified=not will_send_email,
                    )
                    log_lines.append(
                        f"[TELEGRAM] gönderildi={telegram_result['sent']} parça={telegram_result.get('chunks', 0)} "
                        f"sayaçlar={telegram_result['counts']} {telegram_result['error']}"
                    )
                elif send_telegram and not will_send_email:
                    telegram_result = {"sent": False, "error": "TELEGRAM_BOT_TOKEN veya TELEGRAM_CHAT_ID tanımlı değil"}

                if will_send_email:
                    email_result = send_and_record_daily_report(session, kind="daily", mark_notified=True)
                    log_lines.append(
                        f"[E-POSTA] gönderildi={email_result['sent']} konu='{email_result['subject']}' "
                        f"sayaçlar={email_result['counts']} {email_result['error']}"
                    )
                    # E-posta başarısız ama Telegram başarılı olduysa mükerrer bildirim gitmesin diye işaretle
                    if not email_result.get("sent") and telegram_result.get("sent"):
                        from .notifier import build_daily_report_payload
                        p = build_daily_report_payload(session)
                        now_m = utcnow_naive()
                        for it in p["refs"]["new"]:
                            it.notified_new_at = now_m
                        for it in p["refs"]["rem3"]:
                            it.reminder3_sent_at = now_m
                        for it in p["refs"]["rem1"]:
                            it.reminder1_sent_at = now_m
                        for it in p["refs"]["cancelled"]:
                            it.status_notified_at = now_m

            run_row = session.get(ScanRun, run_id)
            if run_row:
                run_row.finished_at = utcnow_naive()
                run_row.found_count = found_count
                run_row.new_count = new_count
                run_row.new_eligible_count = new_eligible_count
                run_row.error_count = error_count
                run_row.email_sent = bool(email_result.get("sent") or telegram_result.get("sent"))
                run_row.status = "partial" if error_count > 0 else "success"
                run_row.log = "\n".join(log_lines)[:30000]

        # Tarama ve yaşam döngüsü commit edildikten sonra (hâlâ dağıtık kilit altında) FCM push dağıtımı
        if send_fcm:
            if not settings.enable_fcm_notifications:
                fcm_result = {
                    "status": FCM_DISABLED_CODE,
                    "candidates": 0,
                    "claimed": 0,
                    "sent": 0,
                    "skipped_duplicate": 0,
                    "token_invalid": 0,
                    "failed": 0,
                    "disabled_devices": 0,
                }
                log_lines.append(f"[FCM] {FCM_DISABLED_CODE} (ENABLE_FCM_NOTIFICATIONS=false)")
            else:
                from .notifications.fcm_service import FcmNotificationService

                fcm_service = FcmNotificationService(
                    engine=target_engine,
                    transport=fcm_transport,
                    settings=settings,
                )
                fcm_result = fcm_service.dispatch_from_database(
                    new_listing_ids=new_eligible_ids,
                    include_daily_digest=include_fcm_daily_digest,
                )
                log_lines.append(
                    f"[FCM] durum={fcm_result.get('status')} gönderildi={fcm_result.get('sent', 0)} "
                    f"atlanan_mükerrer={fcm_result.get('skipped_duplicate', 0)} "
                    f"geçersiz_token={fcm_result.get('token_invalid', 0)} "
                    f"hata={fcm_result.get('failed', 0)}"
                )

        return {
            "status": "ok",
            "run_id": run_id,
            "lock_backend": scan_lock.backend,
            "found_count": found_count,
            "new_count": new_count,
            "new_eligible_count": new_eligible_count,
            "error_count": error_count,
            "telegram": telegram_result,
            "email": email_result,
            "fcm": fcm_result,
            "log": log_lines,
        }
