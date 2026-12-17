"""Uygulama yapılandırması.

- Gizli bilgiler (.env / ortam değişkenleri): DATABASE_URL, ADMIN_PASSWORD vb.
- Genel ayarlar (config/settings.yaml): zamanlama, tarama ayarları, bildirim tercihleri
- Üretim ortamında (APP_ENV=production) PostgreSQL DATABASE_URL zorunludur;
  SQLite'a sessizce geri dönüş yapılmaz.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml
from dotenv import load_dotenv
from sqlalchemy.engine.url import make_url

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = Path(os.getenv("KPSS_CONFIG_DIR", BASE_DIR / "config"))
DATA_DIR = Path(os.getenv("KPSS_DATA_DIR", BASE_DIR / "data"))
DEFAULT_BACKUP_DIR = Path(os.getenv("BACKUP_DIR", BASE_DIR / "backups"))

load_dotenv(BASE_DIR / ".env")

PRODUCTION_ENVS = {"production", "prod"}
LEGACY_NOTIFICATIONS_DISABLED_CODE = "legacy_notifications_disabled"
LEGACY_NOTIFICATIONS_DISABLED_MESSAGE = (
    "Eski bildirim kanalları (Telegram/SMTP) devre dışıdır "
    "(ENABLE_LEGACY_NOTIFICATIONS=false)."
)
FCM_DISABLED_CODE = "fcm_disabled"
FCM_DISABLED_MESSAGE = (
    "Firebase Cloud Messaging (FCM) bildirimleri devre dışıdır "
    "(ENABLE_FCM_NOTIFICATIONS=false)."
)
FCM_NOT_CONFIGURED_CODE = "fcm_not_configured"
FCM_NOT_CONFIGURED_MESSAGE = (
    "Firebase servis hesabı kimlik bilgileri tanımlı veya geçerli değil "
    "(FIREBASE_CREDENTIALS_JSON / FIREBASE_CREDENTIALS_FILE)."
)


class DatabaseConfigurationError(RuntimeError):
    """Veritabanı yapılandırması eksik, geçersiz veya üretim politikasına aykırı."""


def _bool(v: str | None, default: bool = False) -> bool:
    if v is None or v == "":
        return default
    return v.strip().lower() in {"1", "true", "yes", "evet", "on"}


def _int(
    v: str | None,
    default: int,
    *,
    minimum: int | None = None,
    maximum: int | None = None,
) -> int:
    if v is None or v.strip() == "":
        return default
    val = int(v.strip())
    if minimum is not None and val < minimum:
        raise ValueError(f"Değer en az {minimum} olmalıdır (verilen: {val})")
    if maximum is not None and val > maximum:
        raise ValueError(f"Değer en fazla {maximum} olabilir (verilen: {val})")
    return val


def _load_yaml(path: Path) -> dict:
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def mask_database_url(url: str) -> str:
    """Parolayı gizleyerek güvenli bir veritabanı bağlantı özeti döndürür."""
    if not url:
        return "<empty>"
    try:
        return make_url(url).render_as_string(hide_password=True)
    except Exception:
        return "<invalid-database-url>"


def resolve_database_url(
    raw_url: str | None,
    *,
    app_env: str = "development",
    data_dir: Path | None = None,
    base_dir: Path | None = None,
) -> str:
    """Ortam kurallarına göre DATABASE_URL değerini doğrular ve normalize eder.

    - APP_ENV=production ise DATABASE_URL boş olamaz ve SQLite olamaz (fail-closed).
    - postgres:// ve postgresql:// önekleri SQLAlchemy 2 + psycopg3 için
      postgresql+psycopg:// biçimine dönüştürülür.
    - Geliştirme/test ortamlarında DATABASE_URL boşsa yerel SQLite kullanılır.
    """
    env_name = (app_env or "development").strip().lower()
    is_prod = env_name in PRODUCTION_ENVS
    db_url = (raw_url or "").strip()

    if is_prod:
        if not db_url:
            raise DatabaseConfigurationError(
                "Üretim ortamında (APP_ENV=production) DATABASE_URL ortam değişkeni zorunludur. "
                "SQLite veritabanına otomatik geri dönüş güvenlik ve veri kalıcılığı nedeniyle kapalıdır."
            )
        if db_url.lower().startswith("sqlite"):
            raise DatabaseConfigurationError(
                "Üretim ortamında (APP_ENV=production) SQLite kullanılamaz. "
                "Lütfen geçerli bir PostgreSQL DATABASE_URL (postgresql+psycopg://...) tanımlayın."
            )

    if not db_url:
        target_data_dir = data_dir or DATA_DIR
        target_data_dir.mkdir(parents=True, exist_ok=True)
        db_url = f"sqlite:///{(target_data_dir / 'kpss.db').as_posix()}"

    if db_url.startswith("postgres://"):
        db_url = "postgresql+psycopg://" + db_url[len("postgres://"):]
    elif db_url.startswith("postgresql://"):
        db_url = "postgresql+psycopg://" + db_url[len("postgresql://"):]

    if db_url.startswith("sqlite:///") and db_url != "sqlite:///:memory:":
        p = Path(db_url[len("sqlite:///"):])
        if not p.is_absolute():
            p = ((base_dir or BASE_DIR) / p).resolve()
        p.parent.mkdir(parents=True, exist_ok=True)
        db_url = f"sqlite:///{p.as_posix()}"

    try:
        parsed = make_url(db_url)
    except Exception as exc:
        raise DatabaseConfigurationError(
            "DATABASE_URL biçimi geçersiz; bağlantı dizesini kontrol edin."
        ) from exc

    if is_prod:
        if not parsed.drivername.startswith("postgresql"):
            raise DatabaseConfigurationError(
                f"Üretim ortamında yalnızca PostgreSQL desteklenir (algılanan sürücü: {parsed.drivername})."
            )
        if not parsed.host or not parsed.database:
            raise DatabaseConfigurationError(
                f"Üretim PostgreSQL DATABASE_URL içinde host ve veritabanı adı zorunludur: {mask_database_url(db_url)}"
            )

    return db_url


@dataclass
class Settings:
    # ortam & çalışma modu
    app_env: str = "development"

    # gizli / ortam (eski bildirim alanları geriye dönük uyumluluk için korunur)
    enable_legacy_notifications: bool = False
    # Firebase Cloud Messaging (FCM v1) yapılandırması (varsayılan kapalı)
    enable_fcm_notifications: bool = False
    firebase_credentials_json: str = field(default="", repr=False)
    firebase_credentials_file: str = ""
    fcm_max_retries: int = 3
    fcm_batch_size: int = 500
    fcm_consolidated_digest: bool = True
    # Google AdMob app-ads.txt yayıncı kimliği (opsiyonel, ör. pub-1234567890123456)
    admob_publisher_id: str = ""
    # Halka açık web sitesi ve Google AdSense yapılandırması (opsiyonel)
    site_base_url: str = "https://kamu-firsat-api.onrender.com"
    adsense_client_id: str = ""
    adsense_slot_home: str = ""
    adsense_slot_central: str = ""
    adsense_slot_detail: str = ""
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_security: str = "starttls"
    smtp_user: str = ""
    smtp_password: str = ""
    telegram_bot_token: str = ""
    telegram_chat_ids: list[str] = field(default_factory=list)
    admin_username: str = "admin"
    admin_password: str = ""

    # veritabanı ve bağlantı havuzu
    database_url: str = ""
    db_pool_size: int = 5
    db_max_overflow: int = 10
    db_pool_timeout: int = 30
    db_pool_recycle: int = 1800
    db_connect_timeout: int = 10
    db_echo: bool = False
    auto_create_tables: bool = True
    backup_dir: str = str(DEFAULT_BACKUP_DIR)

    # zamanlayıcı & loglama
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
    def is_production(self) -> bool:
        return self.app_env.strip().lower() in PRODUCTION_ENVS

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def masked_database_url(self) -> str:
        return mask_database_url(self.database_url)

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone)

    @property
    def email_configured(self) -> bool:
        return bool(
            self.smtp_user
            and self.smtp_password
            and self.recipients
            and not any("example.com" in r for r in self.recipients)
        )

    @property
    def telegram_configured(self) -> bool:
        return bool(self.telegram_bot_token and self.telegram_chat_ids)

    @property
    def legacy_email_active(self) -> bool:
        return bool(self.enable_legacy_notifications and self.email_configured)

    @property
    def legacy_telegram_active(self) -> bool:
        return bool(self.enable_legacy_notifications and self.telegram_configured)

    @property
    def fcm_configured(self) -> bool:
        return bool(self.firebase_credentials_json or self.firebase_credentials_file)

    @property
    def fcm_active(self) -> bool:
        return bool(self.enable_fcm_notifications and self.fcm_configured)

    def source_enabled(self, name: str) -> bool:
        return bool(self.sources_enabled.get(name, True))


@lru_cache
def get_settings() -> Settings:
    y = _load_yaml(CONFIG_DIR / "settings.yaml")
    notif = y.get("notification", {}) or {}
    sched = y.get("schedule", {}) or {}
    scan = y.get("scan", {}) or {}
    rem = y.get("reminders", {}) or {}

    app_env = os.getenv("APP_ENV", "development").strip().lower() or "development"
    is_prod = app_env in PRODUCTION_ENVS

    db_url = resolve_database_url(
        os.getenv("DATABASE_URL"),
        app_env=app_env,
        data_dir=DATA_DIR,
        base_dir=BASE_DIR,
    )

    # Üretimde otomatik create_all() kesinlikle kapalıdır; Alembic kullanılır.
    auto_create_tables = False if is_prod else _bool(os.getenv("AUTO_CREATE_TABLES"), True)

    recipients_env = os.getenv("MAIL_TO", "").strip()
    recipients = (
        [r.strip() for r in recipients_env.split(",") if r.strip()]
        if recipients_env
        else [str(r).strip() for r in (notif.get("recipients") or []) if str(r).strip()]
    )

    tg_chat_env = os.getenv("TELEGRAM_CHAT_ID", "").strip()
    tg_chat_ids = [c.strip() for c in tg_chat_env.split(",") if c.strip()]

    return Settings(
        app_env=app_env,
        enable_legacy_notifications=_bool(os.getenv("ENABLE_LEGACY_NOTIFICATIONS"), False),
        enable_fcm_notifications=_bool(os.getenv("ENABLE_FCM_NOTIFICATIONS"), False),
        firebase_credentials_json=os.getenv("FIREBASE_CREDENTIALS_JSON", "").strip(),
        firebase_credentials_file=os.getenv("FIREBASE_CREDENTIALS_FILE", "").strip(),
        fcm_max_retries=_int(os.getenv("FCM_MAX_RETRIES"), 3, minimum=1, maximum=5),
        fcm_batch_size=_int(os.getenv("FCM_BATCH_SIZE"), 500, minimum=1, maximum=500),
        fcm_consolidated_digest=_bool(os.getenv("FCM_CONSOLIDATED_DIGEST"), True),
        admob_publisher_id=os.getenv("ADMOB_PUBLISHER_ID", "").strip(),
        site_base_url=(
            os.getenv("SITE_BASE_URL", "https://kamu-firsat-api.onrender.com").strip().rstrip("/")
            or "https://kamu-firsat-api.onrender.com"
        ),
        adsense_client_id=os.getenv("ADSENSE_CLIENT_ID", "").strip(),
        adsense_slot_home=os.getenv("ADSENSE_SLOT_HOME", "").strip(),
        adsense_slot_central=os.getenv("ADSENSE_SLOT_CENTRAL", "").strip(),
        adsense_slot_detail=os.getenv("ADSENSE_SLOT_DETAIL", "").strip(),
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
        db_pool_size=_int(os.getenv("DB_POOL_SIZE"), 5, minimum=1),
        db_max_overflow=_int(os.getenv("DB_MAX_OVERFLOW"), 10, minimum=0),
        db_pool_timeout=_int(os.getenv("DB_POOL_TIMEOUT"), 30, minimum=1),
        db_pool_recycle=_int(os.getenv("DB_POOL_RECYCLE"), 1800, minimum=60),
        db_connect_timeout=_int(os.getenv("DB_CONNECT_TIMEOUT"), 10, minimum=1),
        db_echo=_bool(os.getenv("DB_ECHO"), False),
        auto_create_tables=auto_create_tables,
        backup_dir=os.getenv("BACKUP_DIR", str(DEFAULT_BACKUP_DIR)).strip() or str(DEFAULT_BACKUP_DIR),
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
