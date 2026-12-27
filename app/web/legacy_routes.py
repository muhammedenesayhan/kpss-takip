"""Mevcut Jinja2 SSR Web Yönetim Paneli rotaları (geriye dönük uyumluluk için ayrılmıştır).

REST API (/api/v1/*) katmanından izole edilmiştir ve Swagger/OpenAPI şemasına
dahil edilmez (include_in_schema=False).
"""
from __future__ import annotations

import logging
import secrets
import threading
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlparse

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.templating import Jinja2Templates
from sqlalchemy import select

from app.config import (
    LEGACY_NOTIFICATIONS_DISABLED_CODE,
    LEGACY_NOTIFICATIONS_DISABLED_MESSAGE,
    get_settings,
)
from app.core.config import get_api_settings
from app.core.rate_limit import resolve_client_ip
from app.core.security_middleware import AbuseTracker
from app.db import session_scope
from app.models import (
    ATTENTION,
    ELIGIBLE,
    ST_ACTIVE,
    ST_CANCELLED,
    ST_EXPIRED,
    ST_REMOVED,
    ST_UPCOMING,
    UNCERTAIN,
    EmailLog,
    Listing,
    ScanRun,
    SourceStatus,
)
from app.notifier import (
    build_daily_report_payload,
    send_and_record_daily_report,
    serialize_listing_for_report,
)
from app.pipeline import is_scan_running, run_full_scan
from app.scheduler import get_scheduler_info
from app.telegram_notifier import send_and_record_telegram_report
from app.utils import PROVINCES_81, tr_lower

logger = logging.getLogger(__name__)
TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
security = HTTPBasic(auto_error=False)
_admin_lockout_lock = threading.Lock()
_admin_lockout_tracker: AbuseTracker | None = None
_admin_lockout_cfg: tuple[int, int] = (5, 900)


def _get_admin_lockout_tracker() -> AbuseTracker:
    global _admin_lockout_tracker, _admin_lockout_cfg
    api_cfg = get_api_settings()
    desired = (api_cfg.admin_max_failed_attempts, api_cfg.admin_lockout_seconds)
    with _admin_lockout_lock:
        if _admin_lockout_tracker is None or _admin_lockout_cfg != desired:
            _admin_lockout_cfg = desired
            _admin_lockout_tracker = AbuseTracker(
                threshold=desired[0],
                window_seconds=desired[1],
                ban_seconds=desired[1],
                max_tracked_ips=5000,
            )
        return _admin_lockout_tracker


def reset_admin_lockouts() -> None:
    """Test izolasyonu için yönetim paneli IP kilitleme sayaçlarını sıfırlar."""
    with _admin_lockout_lock:
        if _admin_lockout_tracker is not None:
            _admin_lockout_tracker.reset()

legacy_router = APIRouter(include_in_schema=False)


def _extract_source_netloc(raw_url: str) -> str:
    cleaned = (raw_url or "").strip()
    if not cleaned or cleaned.lower() == "null":
        return ""
    try:
        parsed = urlparse(cleaned)
    except ValueError:
        return ""
    return (parsed.netloc or "").strip().lower()


def _hosts_match_csrf(source_netloc: str, request_host: str) -> bool:
    src = (source_netloc or "").strip().lower()
    req = (request_host or "").strip().lower()
    if not src or not req:
        return False
    if src == req:
        return True

    def _strip_default_port(h: str) -> str:
        if h.endswith(":443") or h.endswith(":80"):
            base, _, _ = h.rpartition(":")
            return base
        return h

    return _strip_default_port(src) == _strip_default_port(req)


def verify_admin_csrf(request: Request) -> None:
    """Yönetim paneli durum değiştiren POST istekleri için Origin/Referer/Sec-Fetch-Site CSRF koruması."""
    sec_fetch_site = (request.headers.get("sec-fetch-site") or "").strip().lower()
    if sec_fetch_site == "cross-site":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Geçersiz istek kaynağı (CSRF koruması).",
        )

    req_host = (request.headers.get("host") or request.url.netloc or "").strip().lower()
    origin = request.headers.get("origin")
    if origin is not None and origin.strip() != "":
        if not _hosts_match_csrf(_extract_source_netloc(origin), req_host):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Geçersiz istek kaynağı (CSRF koruması).",
            )
        return

    referer = request.headers.get("referer")
    if referer is not None and referer.strip() != "":
        if not _hosts_match_csrf(_extract_source_netloc(referer), req_host):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Geçersiz istek kaynağı (CSRF koruması).",
            )


def verify_admin(
    request: Request,
    credentials: HTTPBasicCredentials | None = Depends(security),
) -> None:
    cfg = get_settings()
    if cfg.is_production:
        from app.core.config import SecurityConfigurationError, validate_production_admin_password

        try:
            validate_production_admin_password(cfg.admin_password, app_env=cfg.app_env)
        except SecurityConfigurationError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Yönetim paneli üretim güvenlik yapılandırması eksik.",
            ) from exc
    elif not cfg.admin_password:
        return  # Yalnızca yerel geliştirme/test: şifre boşsa açık

    api_cfg = get_api_settings()
    client_ip = resolve_client_ip(request, api_cfg.trusted_proxies)
    lockout = _get_admin_lockout_tracker()
    remaining = lockout.is_banned(client_ip)
    if remaining > 0:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Çok fazla hatalı yönetim girişi. Lütfen daha sonra tekrar deneyin.",
            headers={"Retry-After": str(remaining)},
        )

    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yönetim paneli girişi gerekli",
            headers={"WWW-Authenticate": "Basic"},
        )
    ok_user = secrets.compare_digest(
        credentials.username.encode("utf-8"), cfg.admin_username.encode("utf-8")
    )
    ok_pass = secrets.compare_digest(
        credentials.password.encode("utf-8"), cfg.admin_password.encode("utf-8")
    )
    if not (ok_user and ok_pass):
        locked_for = lockout.record_strike(client_ip)
        if locked_for > 0:
            logger.warning(
                "Yönetim paneli başarısız giriş eşiği aşıldı; IP geçici kilitlendi (süre=%ss).",
                locked_for,
            )
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Çok fazla hatalı yönetim girişi. Lütfen daha sonra tekrar deneyin.",
                headers={"Retry-After": str(locked_for)},
            )
        logger.warning("Yönetim paneli başarısız Basic Auth giriş denemesi.")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Hatalı kullanıcı adı veya şifre",
            headers={"WWW-Authenticate": "Basic"},
        )
    lockout.clear(client_ip)


def _utc_to_local_str(dt: datetime | None) -> str:
    if dt is None:
        return "Henüz yok"
    cfg = get_settings()
    aware = dt.replace(tzinfo=timezone.utc).astimezone(cfg.tz)
    return aware.strftime("%d.%m.%Y %H:%M")


def render_dashboard_html(
    request: Request,
    *,
    view: str = "active",
    q: str = "",
    institution: str = "",
    city: str = "",
    kpss: str = "",
    msg: str = "",
) -> HTMLResponse:
    cfg = get_settings()
    now_local = datetime.now(cfg.tz)
    today = now_local.date()
    now_naive = now_local.replace(tzinfo=None)

    with session_scope() as session:
        all_rows = session.scalars(
            select(Listing)
            .where(Listing.duplicate_of.is_(None))
            .order_by(Listing.end_date.asc().nulls_last(), Listing.first_seen_at.desc())
        ).all()

        kpis = {
            "active": 0,
            "new": 0,
            "ongoing": 0,
            "approaching": 0,
            "nokpss": 0,
            "attention": 0,
            "past": 0,
            "uncertain": 0,
        }
        institutions_set: set[str] = set()

        for r in all_rows:
            is_open = r.status in (ST_ACTIVE, ST_UPCOMING) and (
                r.end_date is None or r.end_date >= now_naive
            )
            is_elig = r.eligibility in (ELIGIBLE, ATTENTION) and r.verified
            if is_elig and r.institution:
                institutions_set.add(r.institution)
            if is_open and is_elig:
                kpis["active"] += 1
                if r.notified_new_at is None:
                    kpis["new"] += 1
                else:
                    kpis["ongoing"] += 1
                if r.end_date is not None and 0 <= (r.end_date.date() - today).days <= 3:
                    kpis["approaching"] += 1
                if r.kpss_required == "no":
                    kpis["nokpss"] += 1
                if r.eligibility == ATTENTION:
                    kpis["attention"] += 1
            elif r.eligibility in (ELIGIBLE, ATTENTION) and (
                not is_open or r.status in (ST_EXPIRED, ST_CANCELLED, ST_REMOVED)
            ):
                kpis["past"] += 1
            elif r.eligibility == UNCERTAIN or (
                r.eligibility in (ELIGIBLE, ATTENTION) and not r.verified
            ):
                kpis["uncertain"] += 1

        filtered: list[dict] = []
        q_low = tr_lower(q.strip())
        city_low = tr_lower(city.strip())

        for r in all_rows:
            is_open = r.status in (ST_ACTIVE, ST_UPCOMING) and (
                r.end_date is None or r.end_date >= now_naive
            )
            is_elig = r.eligibility in (ELIGIBLE, ATTENTION) and r.verified

            if view == "active" and not (is_open and is_elig):
                continue
            elif view == "new" and not (is_open and is_elig and r.notified_new_at is None):
                continue
            elif view == "ongoing" and not (
                is_open and is_elig and r.notified_new_at is not None
            ):
                continue
            elif view == "approaching":
                if not (
                    is_open
                    and is_elig
                    and r.end_date is not None
                    and 0 <= (r.end_date.date() - today).days <= 3
                ):
                    continue
            elif view == "nokpss" and not (
                is_open and is_elig and r.kpss_required == "no"
            ):
                continue
            elif view == "attention" and not (
                is_open and r.verified and r.eligibility == ATTENTION
            ):
                continue
            elif view == "past":
                if not (
                    r.eligibility in (ELIGIBLE, ATTENTION)
                    and (not is_open or r.status in (ST_EXPIRED, ST_CANCELLED, ST_REMOVED))
                ):
                    continue
            elif view == "uncertain":
                if not (
                    r.eligibility == UNCERTAIN
                    or (r.eligibility in (ELIGIBLE, ATTENTION) and not r.verified)
                ):
                    continue

            if institution and r.institution != institution:
                continue
            if kpss == "p94" and r.kpss_required == "no":
                continue
            if kpss == "nokpss" and r.kpss_required != "no":
                continue
            if city_low:
                loc_low = tr_lower(f"{r.locations} {r.institution} {r.title}")
                if city_low not in loc_low and "türkiye geneli" not in loc_low:
                    continue
            if q_low:
                hay = tr_lower(
                    f"{r.institution} {r.title} {r.position_summary} {r.locations} {r.special_conditions}"
                )
                if q_low not in hay:
                    continue

            filtered.append(serialize_listing_for_report(r, today))

        last_run = session.scalars(
            select(ScanRun).order_by(ScanRun.id.desc()).limit(1)
        ).first()
        if last_run:
            last_scan_info = {
                "time_str": _utc_to_local_str(last_run.finished_at or last_run.started_at),
                "summary": f"Durum: {last_run.status} • İncelenen: {last_run.found_count} • Uygun yeni: {last_run.new_eligible_count}",
            }
        else:
            last_scan_info = {
                "time_str": "Henüz çalışmadı",
                "summary": "Şimdi Tara ile başlatabilirsiniz.",
            }

        last_ok_mail = session.scalars(
            select(EmailLog)
            .where(EmailLog.success.is_(True))
            .order_by(EmailLog.id.desc())
            .limit(1)
        ).first()
        if last_ok_mail:
            last_email_info = {
                "time_str": _utc_to_local_str(last_ok_mail.sent_at),
                "summary": f"Alıcı: {last_ok_mail.recipients}",
            }
        else:
            last_email_info = {
                "time_str": "Henüz gönderilmedi",
                "summary": "Bildirim altyapısı sonraki aşamalarda FCM ile çalışacaktır.",
            }

        src_rows = session.scalars(select(SourceStatus)).all()
        source_counts = {
            "ok": sum(1 for s in src_rows if s.last_status == "ok"),
            "blocked": sum(1 for s in src_rows if s.last_status == "blocked"),
            "error": sum(1 for s in src_rows if s.last_status == "error"),
        }

    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {
            "items": filtered[:250],
            "kpis": kpis,
            "institutions": sorted(institutions_set),
            "provinces": sorted(PROVINCES_81),
            "filters": {
                "view": view,
                "q": q,
                "institution": institution,
                "city": city,
                "kpss": kpss,
            },
            "scheduler": get_scheduler_info(),
            "scan_running": is_scan_running(),
            "last_scan": last_scan_info,
            "last_email": last_email_info,
            "source_counts": source_counts,
            "email_configured": cfg.email_configured,
            "telegram_configured": cfg.telegram_configured,
            "msg": msg,
        },
    )


@legacy_router.get("/healthz")
def legacy_healthz() -> JSONResponse:
    """Eski Docker/Render/Railway sağlık kontrolü ucu (geriye dönük uyumlu)."""
    return JSONResponse(
        {
            "status": "ok",
            "scan_running": is_scan_running(),
            "scheduler": get_scheduler_info(),
        }
    )


@legacy_router.get("/dashboard", response_class=HTMLResponse, dependencies=[Depends(verify_admin)])
def dashboard_page(
    request: Request,
    view: str = Query("active"),
    q: str = Query(""),
    institution: str = Query(""),
    city: str = Query(""),
    kpss: str = Query(""),
    msg: str = Query(""),
):
    return render_dashboard_html(
        request,
        view=view,
        q=q,
        institution=institution,
        city=city,
        kpss=kpss,
        msg=msg,
    )


@legacy_router.get(
    "/listing/{listing_id}",
    response_class=HTMLResponse,
    dependencies=[Depends(verify_admin)],
)
def listing_detail(request: Request, listing_id: int):
    cfg = get_settings()
    today = datetime.now(cfg.tz).date()
    with session_scope() as session:
        row = session.get(Listing, listing_id)
        if row is None:
            raise HTTPException(status_code=404, detail="İlan bulunamadı")
        card = serialize_listing_for_report(row, today)
        positions = row.positions
        raw_text = row.raw_text
    return templates.TemplateResponse(
        request,
        "listing_detail.html",
        {"item": card, "positions": positions, "raw_text": raw_text, "msg": ""},
    )


@legacy_router.get("/sources", response_class=HTMLResponse, dependencies=[Depends(verify_admin)])
def sources_page(request: Request, msg: str = Query("")):
    with session_scope() as session:
        srcs = session.scalars(select(SourceStatus).order_by(SourceStatus.name.asc())).all()
        src_list = [
            {
                "name": s.name,
                "display_name": s.display_name or s.name,
                "last_status": s.last_status,
                "last_run_str": _utc_to_local_str(s.last_run_at),
                "items_last_run": s.items_last_run,
                "duration_ms": s.duration_ms,
                "consecutive_failures": s.consecutive_failures,
                "last_error": s.last_error,
            }
            for s in srcs
        ]
        runs = session.scalars(select(ScanRun).order_by(ScanRun.id.desc()).limit(15)).all()
        run_list = [
            {
                "started_str": _utc_to_local_str(r.started_at),
                "trigger": r.trigger,
                "status": r.status,
                "found_count": r.found_count,
                "new_count": r.new_count,
                "new_eligible_count": r.new_eligible_count,
                "email_sent": r.email_sent,
                "log": r.log,
            }
            for r in runs
        ]
        mails = session.scalars(select(EmailLog).order_by(EmailLog.id.desc()).limit(15)).all()
        mail_list = [
            {
                "sent_str": _utc_to_local_str(m.sent_at),
                "recipients": m.recipients,
                "subject": m.subject,
                "success": m.success,
                "error": m.error,
                "counts_json": m.counts_json,
            }
            for m in mails
        ]
    return templates.TemplateResponse(
        request,
        "sources.html",
        {"sources": src_list, "runs": run_list, "emails": mail_list, "msg": msg},
    )


@legacy_router.get(
    "/email-preview",
    response_class=HTMLResponse,
    dependencies=[Depends(verify_admin)],
)
def email_preview():
    with session_scope() as session:
        payload = build_daily_report_payload(session)
    return HTMLResponse(payload["html_body"])


@legacy_router.post(
    "/actions/scan",
    dependencies=[Depends(verify_admin), Depends(verify_admin_csrf)],
)
def trigger_manual_scan():
    if is_scan_running():
        text = "Tarama zaten devam ediyor; lütfen birkaç saniye sonra sayfayı yenileyin."
    else:
        threading.Thread(
            target=lambda: run_full_scan(
                trigger="manual", send_email=False, send_telegram=False
            ),
            name="manual-scan",
            daemon=True,
        ).start()
        text = "Canlı tarama arka planda başlatıldı. Sonuçlar 15-45 saniye içinde panele yansıyacaktır."
    return RedirectResponse(url=f"/dashboard?msg={quote(text)}", status_code=303)


@legacy_router.post(
    "/actions/send-telegram",
    dependencies=[Depends(verify_admin), Depends(verify_admin_csrf)],
)
def trigger_manual_telegram():
    if not get_settings().enable_legacy_notifications:
        text = f"Eski bildirim kanalları devre dışı ({LEGACY_NOTIFICATIONS_DISABLED_CODE}): {LEGACY_NOTIFICATIONS_DISABLED_MESSAGE}"
        return RedirectResponse(url=f"/dashboard?msg={quote(text)}", status_code=303)
    with session_scope() as session:
        res = send_and_record_telegram_report(session, kind="telegram", mark_notified=False)
    if res["sent"]:
        text = f"Günlük rapor Telegram botundan başarıyla gönderildi ({res['chunks']} mesaj)."
    else:
        text = f"Telegram gönderilemedi: {res['error']}"
    return RedirectResponse(url=f"/dashboard?msg={quote(text)}", status_code=303)


@legacy_router.post(
    "/actions/send-email",
    dependencies=[Depends(verify_admin), Depends(verify_admin_csrf)],
)
def trigger_manual_email():
    if not get_settings().enable_legacy_notifications:
        text = f"Eski bildirim kanalları devre dışı ({LEGACY_NOTIFICATIONS_DISABLED_CODE}): {LEGACY_NOTIFICATIONS_DISABLED_MESSAGE}"
        return RedirectResponse(url=f"/dashboard?msg={quote(text)}", status_code=303)
    with session_scope() as session:
        res = send_and_record_daily_report(session, kind="manual", mark_notified=False)
    if res["sent"]:
        text = f"Günlük rapor e-postası başarıyla gönderildi ({res['subject']})."
    else:
        text = f"E-posta gönderilemedi: {res['error']}"
    return RedirectResponse(url=f"/dashboard?msg={quote(text)}", status_code=303)
