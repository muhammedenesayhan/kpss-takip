"""Uygulama yapılandırması.

- Gizli bilgiler (.env): SMTP kimlik bilgileri, panel şifresi, DATABASE_URL
- Genel ayarlar (config/settings.yaml): alıcı e-posta adresleri, zamanlama, tarama ayarları
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = Path(os.getenv("KPSS_CONFIG_DIR", BASE_DIR / "config"))
DATA_DIR = Path(os.getenv("KPSS_DATA_DIR", BASE_DIR / "data"))

load_dotenv(BASE_DIR / ".env")


def _bool(v: str | None, default: bool = False) -> bool:
    if v is None or v == "":
        return default
    return v.strip().lower() in {"1", "true", "yes", "evet", "on"}


def _load_yaml(path: Path) -> dict:
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


@dataclass
class Settings:
    # gizli / ortam
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_security: str = "starttls"
    smtp_user: str = ""
    smtp_password: str = ""
    telegram_bot_token: str = ""
    telegram_chat_ids: list[str] = field(default_factory=list)
    admin_username: str = "admin"
    admin_password: str = ""
    database_url: str = ""
    run_scheduler: bool = True
    catch_up_missed_run: bool = True
    log_level: str = "INFO"

    # settings.yaml
    recipients: list[str] = field(default_factory=list)
    sender_name: str = "KPSS Ortaöğretim İlan Takip"
    include_unverified_tips: bool = True
    send_when_empty: bool = True
    timezone: str = "Europe/Istanbul"
    schedule_hour: int = 9
    schedule_minute: int = 0
    resmigazete_lookback_days: int = 4
    resmigazete_first_run_days: int = 14
    max_details_per_source: int = 60
    request_timeout: int = 30
    max_retries: int = 3
    polite_delay_seconds: float = 1.0
    user_agent: str = "Mozilla/5.0 (compatible; KPSS-Takip/1.0)"
    reminder_three_day: list[int] = field(default_factory=lambda: [2, 3])
    reminder_one_day: list[int] = field(default_factory=lambda: [0, 1])
    profile: dict = field(default_factory=dict)
    sources_enabled: dict = field(default_factory=dict)

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)

    @property
    def email_configured(self) -> bool:
        return bool(self.smtp_user and self.smtp_password and self.recipients
                    and not any("example.com" in r for r in self.recipients))

    @property
    def telegram_configured(self) -> bool:
        return bool(self.telegram_bot_token and self.telegram_chat_ids)

    def source_enabled(self, name: str) -> bool:
        return bool(self.sources_enabled.get(name, True))


@lru_cache
def get_settings() -> Settings:
    y = _load_yaml(CONFIG_DIR / "settings.yaml")
    notif = y.get("notification", {}) or {}
    sched = y.get("schedule", {}) or {}
    scan = y.get("scan", {}) or {}
    rem = y.get("reminders", {}) or {}

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    db_url = os.getenv("DATABASE_URL", "").strip() or f"sqlite:///{(DATA_DIR / 'kpss.db').as_posix()}"
    if db_url.startswith("sqlite:///"):
        # göreli sqlite yolunu proje köküne göre çöz, klasörü oluştur
        p = Path(db_url[len("sqlite:///"):])
        if not p.is_absolute():
            p = (BASE_DIR / p).resolve()
        p.parent.mkdir(parents=True, exist_ok=True)
        db_url = f"sqlite:///{p.as_posix()}"
    if db_url.startswith("postgres://"):
        db_url = "postgresql+psycopg://" + db_url[len("postgres://"):]
    elif db_url.startswith("postgresql://"):
        db_url = "postgresql+psycopg://" + db_url[len("postgresql://"):]

    recipients_env = os.getenv("MAIL_TO", "").strip()
    recipients = [r.strip() for r in recipients_env.split(",") if r.strip()] if recipients_env \
        else [str(r).strip() for r in (notif.get("recipients") or []) if str(r).strip()]

    tg_chat_env = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    tg_chat_ids = [c.strip() for c in tg_chat_env.split(",") if c.strip()]

    return Settings(
        smtp_host=os.getenv("SMTP_HOST", "smtp.gmail.com"),
        smtp_port=int(os.getenv("SMTP_PORT", "587")),
        smtp_security=os.getenv("SMTP_SECURITY", "starttls").lower(),
        smtp_user=os.getenv("SMTP_USER", "").strip(),
        smtp_password=os.getenv("SMTP_PASSWORD", "").replace(" ", "").strip(),
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", "").strip(),
        telegram_chat_ids=tg_chat_ids,
        admin_username=os.getenv("ADMIN_USERNAME", "admin"),
        admin_password=os.getenv("ADMIN_PASSWORD", ""),
        database_url=db_url,
        run_scheduler=_bool(os.getenv("RUN_SCHEDULER"), True),
        catch_up_missed_run=_bool(os.getenv("CATCH_UP_MISSED_RUN"), True),
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
        recipients=recipients,
        sender_name=notif.get("sender_name", "KPSS Ortaöğretim İlan Takip"),
        include_unverified_tips=bool(notif.get("include_unverified_tips", True)),
        send_when_empty=bool(notif.get("send_when_empty", True)),
        timezone=os.getenv("TZ_NAME", sched.get("timezone", "Europe/Istanbul")),
        schedule_hour=int(os.getenv("SCAN_HOUR", sched.get("hour", 9))),
        schedule_minute=int(os.getenv("SCAN_MINUTE", sched.get("minute", 0))),
        resmigazete_lookback_days=int(scan.get("resmigazete_lookback_days", 4)),
        resmigazete_first_run_days=int(scan.get("resmigazete_first_run_days", 14)),
        max_details_per_source=int(scan.get("max_details_per_source", 60)),
        request_timeout=int(scan.get("request_timeout", 30)),
        max_retries=int(scan.get("max_retries", 3)),
        polite_delay_seconds=float(scan.get("polite_delay_seconds", 1.0)),
        user_agent=scan.get("user_agent", "Mozilla/5.0 (compatible; KPSS-Takip/1.0)"),
        reminder_three_day=list(rem.get("three_day", [2, 3])),
        reminder_one_day=list(rem.get("one_day", [0, 1])),
        profile=y.get("profile", {}) or {},
        sources_enabled=y.get("sources", {}) or {},
    )


def load_generic_sources() -> list[dict]:
    data = _load_yaml(CONFIG_DIR / "sources_generic.yaml")
    return [s for s in (data.get("sources") or []) if s.get("enabled", True) and s.get("url")]
