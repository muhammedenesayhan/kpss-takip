"""Günlük HTML + düz metin e-posta raporu oluşturucu ve SMTP (Gmail uyumlu) gönderici."""
from __future__ import annotations

import json
import logging
import smtplib
import ssl
from datetime import date, datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import (
    LEGACY_NOTIFICATIONS_DISABLED_CODE,
    LEGACY_NOTIFICATIONS_DISABLED_MESSAGE,
    get_settings,
)
from .models import (
    ATTENTION,
    ELIGIBLE,
    ST_ACTIVE,
    ST_CANCELLED,
    ST_REMOVED,
    ST_UPCOMING,
    EmailLog,
    Listing,
    utcnow_naive,
)
from .utils import BELIRTILMEMIS, format_dt_tr

logger = logging.getLogger(__name__)

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
_jinja = Environment(
    loader=FileSystemLoader(str(TEMPLATES_DIR)),
    autoescape=select_autoescape(["html", "xml"]),
)


def serialize_listing_for_report(item: Listing, today: date) -> dict:
    """Bir Listing kaydını 18 zorunlu raporlama alanına eksiksiz dönüştürür."""
    def val(v: str | None) -> str:
        s = (v or "").strip()
        return s if s else BELIRTILMEMIS

    if item.kpss_required == "no":
        kpss_req_text = "KPSS şartı aranmamaktadır"
    elif item.kpss_required == "yes":
        kpss_req_text = "KPSS şartı aranmaktadır"
    else:
        kpss_req_text = BELIRTILMEMIS

    days_left: int | None = None
    days_left_label = ""
    if item.end_date is not None:
        days_left = (item.end_date.date() - today).days
        if days_left == 0:
            days_left_label = "BUGÜN SON GÜN!"
        elif days_left == 1:
            days_left_label = "SON 1 GÜN"
        elif days_left > 1:
            days_left_label = f"Son {days_left} gün"

    off_url = (item.official_url or "").strip()
    app_url = (item.apply_url or "").strip() or off_url

    return {
        "id": item.id,
        "source": item.source,
        "institution": val(item.institution),
        "title": val(item.title),
        "position_summary": val(item.position_summary),
        "total_count": val(item.total_count),
        "locations": val(item.locations),
        "education_req": val(item.education_req),
        "kpss_type": val(item.kpss_type),
        "min_score": val(item.min_score),
        "kpss_req_text": kpss_req_text,
        "kpss_required": item.kpss_required,
        "age_req": val(item.age_req),
        "special_conditions": val(item.special_conditions),
        "start_date_str": format_dt_tr(item.start_date, with_time=True),
        "end_date_str": format_dt_tr(item.end_date, with_time=True),
        "application_method": val(item.application_method),
        "official_url": off_url or BELIRTILMEMIS,
        "official_url_valid": off_url.startswith(("http://", "https://")),
        "apply_url": app_url or BELIRTILMEMIS,
        "apply_url_valid": app_url.startswith(("http://", "https://")),
        "published_date_str": format_dt_tr(item.published_date),
        "status": val(item.status),
        "eligibility": item.eligibility,
        "eligibility_label": item.eligibility_label,
        "verified": item.verified,
        "verification_note": item.verification_note or "",
        "is_new": item.notified_new_at is None,
        "days_left": days_left,
        "days_left_label": days_left_label,
    }


def build_daily_report_payload(session: Session, now_local: datetime | None = None) -> dict:
    """A..F kategorilerindeki ilanları sorgular ve şablon verisini hazırlar."""
    settings = get_settings()
    if now_local is None:
        now_local = datetime.now(settings.tz)
    today = now_local.date()

    q = (
        select(Listing)
        .where(
            Listing.duplicate_of.is_(None),
            Listing.verified.is_(True),
            Listing.eligibility.in_([ELIGIBLE, ATTENTION]),
            Listing.status.in_([ST_ACTIVE, ST_UPCOMING]),
        )
        .order_by(Listing.end_date.asc().nulls_last(), Listing.first_seen_at.desc())
    )
    active_items = session.scalars(q).all()

    sections: dict[str, list[dict]] = {"A": [], "B": [], "C": [], "D": [], "E": [], "F": []}
    listing_refs: dict[str, list[Listing]] = {"new": [], "rem3": [], "rem1": [], "cancelled": []}

    for item in active_items:
        # Süresi geçmiş olan kalmışsa atla
        if item.end_date is not None and item.end_date < now_local.replace(tzinfo=None):
            continue
        card = serialize_listing_for_report(item, today)
        dleft = card["days_left"]
        is_new = item.notified_new_at is None

        if is_new:
            listing_refs["new"].append(item)

        # D: Son 1 gün (0 veya 1 gün kalanlar)
        if dleft is not None and dleft in settings.reminder_one_day:
            sections["D"].append(card)
            if item.reminder1_sent_at is None:
                listing_refs["rem1"].append(item)
        # C: Son 3 gün (2 veya 3 gün kalanlar)
        elif dleft is not None and dleft in settings.reminder_three_day:
            sections["C"].append(card)
            if item.reminder3_sent_at is None:
                listing_refs["rem3"].append(item)

        # A (Yeni uygun) vs B (Başvurusu devam eden uygun) vs F (Özel şartlı)
        if item.eligibility == ELIGIBLE:
            if is_new:
                sections["A"].append(card)
            else:
                sections["B"].append(card)
        elif item.eligibility == ATTENTION:
            sections["F"].append(card)

        # E: KPSS şartı olmayan uygun kamu alımları
        if item.kpss_required == "no":
            sections["E"].append(card)

    # İptal edilen veya yayından kaldırılan (henüz bildirilmemiş) ilanlar
    cancelled_rows = session.scalars(
        select(Listing).where(
            Listing.duplicate_of.is_(None),
            Listing.eligibility.in_([ELIGIBLE, ATTENTION]),
            Listing.status.in_([ST_CANCELLED, ST_REMOVED]),
            Listing.status_notified_at.is_(None),
        )
    ).all()
    cancelled_cards = [serialize_listing_for_report(c, today) for c in cancelled_rows]
    listing_refs["cancelled"] = list(cancelled_rows)

    report_date_str = today.strftime("%d.%m.%Y")
    subject = f"KPSS ORTAÖĞRETİM | Günlük Kamu İlanları | {report_date_str}"
    has_any_new = len(listing_refs["new"]) > 0

    tmpl = _jinja.get_template("email_daily.html")
    html_body = tmpl.render(
        subject=subject,
        report_date_str=report_date_str,
        sections=sections,
        has_any_new=has_any_new,
        cancelled_items=cancelled_cards,
    )
    text_body = _render_plain_text(subject, sections, has_any_new, cancelled_cards)

    counts = {k: len(v) for k, v in sections.items()}
    counts["new_total"] = len(listing_refs["new"])
    counts["cancelled"] = len(cancelled_cards)

    return {
        "subject": subject,
        "report_date": today,
        "html_body": html_body,
        "text_body": text_body,
        "sections": sections,
        "counts": counts,
        "refs": listing_refs,
    }


def _render_plain_text(subject: str, sections: dict[str, list[dict]], has_any_new: bool, cancelled: list[dict]) -> str:
    lines = [
        subject,
        "=" * len(subject),
        "",
        "Merhaba,",
        "",
        "Bugün Türkiye genelinde lise mezunlarının başvurabileceği kamu personeli alım ilanları aşağıda listelenmiştir.",
        "",
    ]
    if not has_any_new:
        lines.append(
            "Bugün Türkiye genelinde KPSS Ortaöğretim P94 veya KPSS şartı olmadan lise mezunlarının "
            "başvurabileceği yeni bir kamu personeli alım ilanı bulunamadı."
        )
        lines.append("")

    headings = [
        ("A", "A. YENİ YAYIMLANAN UYGUN İLANLAR"),
        ("D", "D. SON BAŞVURU TARİHİNE 1 GÜN KALAN İLANLAR"),
        ("C", "C. SON BAŞVURU TARİHİNE 3 GÜN KALAN İLANLAR"),
        ("B", "B. BAŞVURUSU DEVAM EDEN İLANLAR"),
        ("E", "E. KPSS ŞARTI OLMAYAN UYGUN KAMU ALIMLARI"),
        ("F", "F. ÖZEL ŞARTLARI NEDENİYLE DİKKAT GEREKTİREN İLANLAR"),
    ]
    for key, title in headings:
        items = sections.get(key) or []
        lines.append(f"{title} ({len(items)})")
        lines.append("-" * 60)
        if not items:
            lines.append("Bu kategoride ilan bulunmamaktadır.")
            lines.append("")
            continue
        for idx, it in enumerate(items, 1):
            lines.extend([
                f"[{idx}] {'[YENİ] ' if it['is_new'] else ''}{it['institution']} — {it['title']}",
                f"  1. Kurum adı               : {it['institution']}",
                f"  2. İlanın başlığı          : {it['title']}",
                f"  3. Pozisyon / kadro adı    : {it['position_summary']}",
                f"  4. Alınacak personel sayısı: {it['total_count']}",
                f"  5. Şehir ve görev yeri     : {it['locations']}",
                f"  6. Eğitim şartı            : {it['education_req']}",
                f"  7. KPSS puan türü          : {it['kpss_type']}",
                f"  8. Minimum KPSS puanı      : {it['min_score']}",
                f"  9. KPSS şartı durumu       : {it['kpss_req_text']}",
                f" 10. Yaş şartı               : {it['age_req']}",
                f" 11. Özel başvuru koşulları  : {it['special_conditions']}",
                f" 12. Başvuru başlangıç tarihi: {it['start_date_str']}",
                f" 13. Son başvuru tarihi      : {it['end_date_str']}",
                f" 14. Başvuru yöntemi         : {it['application_method']}",
                f" 15. Resmî ilan bağlantısı   : {it['official_url']}",
                f" 16. Doğrudan başvuru linki  : {it['apply_url']}",
                f" 17. İlanın yayımlanma tarihi: {it['published_date_str']}",
                f" 18. İlanın güncel durumu    : {it['status']}",
                "",
            ])
    if cancelled:
        lines.append("İPTAL EDİLEN / YAYINDAN KALDIRILAN İLANLAR")
        lines.append("-" * 60)
        for c in cancelled:
            lines.append(f"- {c['institution']} | {c['title']} | Durum: {c['status']} | {c['official_url']}")
    return "\n".join(lines)


def send_smtp_email(subject: str, html_body: str, text_body: str, recipients: list[str] | None = None) -> tuple[bool, str]:
    """SMTP üzerinden HTML + Plain-Text çok parçalı e-posta gönderir."""
    settings = get_settings()
    if not settings.enable_legacy_notifications:
        logger.info("SMTP gönderimi engellendi: %s", LEGACY_NOTIFICATIONS_DISABLED_CODE)
        return False, f"{LEGACY_NOTIFICATIONS_DISABLED_CODE}: {LEGACY_NOTIFICATIONS_DISABLED_MESSAGE}"

    to_list = recipients or settings.recipients

    if not settings.email_configured or not to_list:
        return False, (
            "E-posta yapılandırması eksik (.env içinde SMTP_USER, SMTP_PASSWORD ve "
            "config/settings.yaml veya MAIL_TO içinde gerçek alıcı adresi tanımlanmalıdır)."
        )

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = formataddr((settings.sender_name, settings.smtp_user))
    msg["To"] = ", ".join(to_list)
    msg.attach(MIMEText(text_body, "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    context = ssl.create_default_context()
    try:
        if settings.smtp_security == "ssl" or settings.smtp_port == 465:
            with smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, context=context, timeout=30) as server:
                server.login(settings.smtp_user, settings.smtp_password)
                server.sendmail(settings.smtp_user, to_list, msg.as_string())
        else:
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=30) as server:
                server.ehlo()
                server.starttls(context=context)
                server.ehlo()
                server.login(settings.smtp_user, settings.smtp_password)
                server.sendmail(settings.smtp_user, to_list, msg.as_string())
        return True, ""
    except Exception as exc:
        logger.exception("SMTP gönderim hatası")
        return False, str(exc)


def send_and_record_daily_report(
    session: Session,
    *,
    kind: str = "daily",
    mark_notified: bool = True,
) -> dict:
    """Günlük raporu oluşturur, SMTP ile gönderir ve başarılıysa bildirim işaretlerini günceller."""
    settings = get_settings()
    if not settings.enable_legacy_notifications:
        logger.info("Eski SMTP günlük rapor gönderimi engellendi (%s).", LEGACY_NOTIFICATIONS_DISABLED_CODE)
        return {
            "sent": False,
            "disabled": True,
            "reason": LEGACY_NOTIFICATIONS_DISABLED_CODE,
            "error": LEGACY_NOTIFICATIONS_DISABLED_MESSAGE,
            "subject": "",
            "counts": {},
        }

    payload = build_daily_report_payload(session)
    ok, err = send_smtp_email(payload["subject"], payload["html_body"], payload["text_body"])

    now_utc = utcnow_naive()
    log_row = EmailLog(
        sent_at=now_utc,
        kind=kind,
        recipients=", ".join(settings.recipients),
        subject=payload["subject"],
        success=ok,
        error=err,
        counts_json=json.dumps(payload["counts"], ensure_ascii=False),
        report_date=payload["report_date"],
    )
    session.add(log_row)

    if ok and mark_notified:
        for it in payload["refs"]["new"]:
            it.notified_new_at = now_utc
        for it in payload["refs"]["rem3"]:
            it.reminder3_sent_at = now_utc
        for it in payload["refs"]["rem1"]:
            it.reminder1_sent_at = now_utc
        for it in payload["refs"]["cancelled"]:
            it.status_notified_at = now_utc

    return {
        "sent": ok,
        "error": err,
        "subject": payload["subject"],
        "counts": payload["counts"],
    }
