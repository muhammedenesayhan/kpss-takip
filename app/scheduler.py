"""APScheduler tabanlı günlük 09.00 (Europe/Istanbul) zamanlayıcı ve yeniden başlatma telafisi."""
from __future__ import annotations

import logging
import threading
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import select

from .config import get_settings
from .db import session_scope
from .models import EmailLog, ScanRun
from .pipeline import run_full_scan

logger = logging.getLogger(__name__)

_scheduler: BackgroundScheduler | None = None


def _scheduled_job() -> None:
    settings = get_settings()
    legacy_on = settings.enable_legacy_notifications
    logger.info("Günlük 09.00 zamanlanmış kamu ilan taraması başlatılıyor (legacy_notify=%s)...", legacy_on)
    res = run_full_scan(trigger="schedule", send_email=legacy_on, send_telegram=legacy_on)
    logger.info("Günlük tarama tamamlandı: %s", res.get("status"))


def _catch_up_if_needed() -> None:
    """Sunucu saat 09.00'dan sonra açıldıysa ve bugün henüz başarılı çalışma yoksa telafi çalıştırır."""
    settings = get_settings()
    if not settings.catch_up_missed_run:
        return
    now_local = datetime.now(settings.tz)
    target_minutes = settings.schedule_hour * 60 + settings.schedule_minute
    now_minutes = now_local.hour * 60 + now_local.minute

    with session_scope() as session:
        # Veritabanında hiç tarama yoksa veya bugün 09.00 sonrası henüz e-posta/tarama yapılmadıysa kontrol et
        today = now_local.date()
        sent_today = session.scalars(
            select(EmailLog).where(EmailLog.report_date == today, EmailLog.success.is_(True))
        ).first()
        any_run = session.scalars(select(ScanRun).order_by(ScanRun.id.desc()).limit(1)).first()

    should_run = False
    notify_configured = settings.enable_legacy_notifications and (
        settings.telegram_configured or settings.email_configured
    )
    send_notify = False
    if any_run is None:
        # İlk kurulumda veritabanını hemen gerçek ilanlarla doldur
        should_run = True
        send_notify = now_minutes >= target_minutes and notify_configured
    elif now_minutes >= target_minutes and sent_today is None and notify_configured:
        should_run = True
        send_notify = True

    if should_run:
        logger.info("Telafi / ilk başlangıç taraması arka planda başlatılıyor (notify=%s)...", send_notify)
        run_full_scan(trigger="catchup", send_email=send_notify, send_telegram=send_notify)


def start_scheduler() -> BackgroundScheduler | None:
    global _scheduler
    settings = get_settings()
    if not settings.run_scheduler:
        logger.info("Zamanlayıcı devre dışı (RUN_SCHEDULER=false).")
        return None
    if _scheduler is not None and _scheduler.running:
        return _scheduler

    sched = BackgroundScheduler(timezone=settings.tz)
    trigger = CronTrigger(
        hour=settings.schedule_hour,
        minute=settings.schedule_minute,
        timezone=settings.tz,
    )
    sched.add_job(
        _scheduled_job,
        trigger=trigger,
        id="daily_kpss_scan",
        name="Günlük 09.00 KPSS Ortaöğretim Kamu İlanları Taraması",
        replace_existing=True,
        coalesce=True,
        misfire_grace_time=7200,
    )
    sched.start()
    _scheduler = sched
    next_run = sched.get_job("daily_kpss_scan").next_run_time
    logger.info(
        "Zamanlayıcı aktif (%s %02d:%02d). Sonraki çalışma: %s",
        settings.timezone,
        settings.schedule_hour,
        settings.schedule_minute,
        next_run,
    )

    threading.Thread(target=_catch_up_if_needed, name="kpss-catchup", daemon=True).start()
    return sched


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None and _scheduler.running:
        _scheduler.shutdown(wait=False)
    _scheduler = None


def get_scheduler_info() -> dict:
    settings = get_settings()
    running = bool(_scheduler and _scheduler.running)
    next_run_str = "Devre dışı"
    if running:
        job = _scheduler.get_job("daily_kpss_scan")
        if job and job.next_run_time:
            next_run_str = job.next_run_time.astimezone(settings.tz).strftime("%d.%m.%Y %H:%M (%Z)")
    return {
        "running": running,
        "timezone": settings.timezone,
        "schedule_time": f"{settings.schedule_hour:02d}:{settings.schedule_minute:02d}",
        "next_run": next_run_str,
    }
