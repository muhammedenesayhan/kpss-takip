"""FastAPI ve uygulama geneli merkezi yapılandırma köprüsü.

Aşama 1'de kurulan app.config (DATABASE_URL, APP_ENV fail-closed, connection pooling)
yapısını yeniden yazmadan sarar; REST API, Swagger görünürlüğü, üretimde fail-closed
JWT / ADMIN_PASSWORD / CORS sertleştirmesi ile rate limiting ve brute-force ayarlarını yönetir.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from urllib.parse import urlparse

from app.config import (
    BASE_DIR,
    CONFIG_DIR,
    DATA_DIR,
    FCM_DISABLED_CODE,
    FCM_DISABLED_MESSAGE,
    FCM_NOT_CONFIGURED_CODE,
    FCM_NOT_CONFIGURED_MESSAGE,
    LEGACY_NOTIFICATIONS_DISABLED_CODE,
    LEGACY_NOTIFICATIONS_DISABLED_MESSAGE,
    PRODUCTION_ENVS,
    DatabaseConfigurationError,
    Settings,
    get_settings,
    mask_database_url,
    resolve_database_url,
)

ALLOWED_JWT_ALGORITHMS: frozenset[str] = frozenset({"HS256", "HS384", "HS512"})
JWT_SECRET_MIN_LENGTH = 32
ADMIN_PASSWORD_MIN_LENGTH = 12
_DEV_ONLY_JWT_SECRET = "dev-only-non-production-jwt-secret-key-do-not-use-in-prod-0000"
_WEAK_SECRET_MARKERS = (
    "changeme",
    "change-me",
    "change_me",
    "dev-only",
    "replace-me",
    "replace_with",
    "your-secret",
    "guclu-bir-jwt",
    "example-secret",
)
_WEAK_ADMIN_PASSWORDS = frozenset(
    {
        "admin",
        "admin123",
        "password",
        "password123",
        "123456",
        "12345678",
        "123456789012",
        "changeme",
        "change-me",
        "secret",
        "qwerty",
        "root",
        "guclu-bir-sifre-belirleyin",
        "guclu-ve-benzersiz-bir-sifre-belirleyin",
    }
)


class SecurityConfigurationError(RuntimeError):
    """JWT, ADMIN_PASSWORD, CORS veya güvenlik yapılandırması üretim politikasına aykırı."""


def _parse_bool(raw: str | None, default: bool) -> bool:
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "evet", "on"}


def _parse_csv(raw: str | None) -> list[str]:
    if not raw or not raw.strip():
        return []
    return [item.strip() for item in raw.split(",") if item.strip()]


def _parse_int(
    raw: str | None,
    default: int,
    *,
    minimum: int = 1,
    maximum: int | None = None,
) -> int:
    if raw is None or raw.strip() == "":
        return default
    val = int(raw.strip())
    if val < minimum:
        raise ValueError(f"Değer en az {minimum} olmalıdır (verilen: {val})")
    if maximum is not None and val > maximum:
        raise ValueError(f"Değer en fazla {maximum} olabilir (verilen: {val})")
    return val


def resolve_jwt_algorithm(raw_alg: str | None) -> str:
    """JWT imzalama algoritmasını izinli liste ile doğrular; alg='none' kesinlikle reddedilir."""
    alg = (raw_alg or "HS256").strip().upper()
    if alg not in ALLOWED_JWT_ALGORITHMS:
        raise SecurityConfigurationError(
            f"Geçersiz veya güvensiz JWT_ALGORITHM değeri: {raw_alg!r}. "
            f"İzinli algoritmalar: {', '.join(sorted(ALLOWED_JWT_ALGORITHMS))}."
        )
    return alg


def resolve_jwt_secret_key(raw_secret: str | None, *, app_env: str = "development") -> str:
    """Ortam kurallarına göre JWT_SECRET_KEY değerini doğrular (production: fail-closed)."""
    is_prod = (app_env or "development").strip().lower() in PRODUCTION_ENVS
    secret = (raw_secret or "").strip()

    if is_prod:
        if not secret:
            raise SecurityConfigurationError(
                "Üretim ortamında (APP_ENV=production) JWT_SECRET_KEY ortam değişkeni zorunludur. "
                "Varsayılan anahtara geri dönüş güvenlik nedeniyle kapalıdır."
            )
        if len(secret) < JWT_SECRET_MIN_LENGTH:
            raise SecurityConfigurationError(
                f"Üretim ortamında JWT_SECRET_KEY en az {JWT_SECRET_MIN_LENGTH} karakter olmalıdır."
            )
        low = secret.lower()
        if secret == _DEV_ONLY_JWT_SECRET or any(marker in low for marker in _WEAK_SECRET_MARKERS):
            raise SecurityConfigurationError(
                "Üretim ortamında varsayılan veya yer tutucu JWT_SECRET_KEY kullanılamaz."
            )
        if len(set(secret)) < 8:
            raise SecurityConfigurationError(
                "Üretim ortamında JWT_SECRET_KEY yeterli entropiye sahip olmalıdır."
            )
        return secret

    if not secret:
        return _DEV_ONLY_JWT_SECRET

    if len(secret) < JWT_SECRET_MIN_LENGTH:
        raise SecurityConfigurationError(
            f"JWT_SECRET_KEY en az {JWT_SECRET_MIN_LENGTH} karakter olmalıdır."
        )
    return secret


def validate_production_admin_password(raw_password: str | None, *, app_env: str = "development") -> None:
    """Üretim ortamında boş, zayıf veya yer tutucu ADMIN_PASSWORD değerini reddeder (P0 fail-closed)."""
    is_prod = (app_env or "development").strip().lower() in PRODUCTION_ENVS
    if not is_prod:
        return

    pwd = (raw_password or "").strip()
    if not pwd:
        raise SecurityConfigurationError(
            "Üretim ortamında (APP_ENV=production) ADMIN_PASSWORD boş bırakılamaz."
        )
    if len(pwd) < ADMIN_PASSWORD_MIN_LENGTH:
        raise SecurityConfigurationError(
            f"Üretim ortamında ADMIN_PASSWORD en az {ADMIN_PASSWORD_MIN_LENGTH} karakter olmalıdır."
        )
    low = pwd.lower()
    if low in _WEAK_ADMIN_PASSWORDS or any(marker in low for marker in _WEAK_SECRET_MARKERS):
        raise SecurityConfigurationError(
            "Üretim ortamında zayıf veya yer tutucu ADMIN_PASSWORD kullanılamaz."
        )
    if len(set(pwd)) < 6:
        raise SecurityConfigurationError(
            "Üretim ortamında ADMIN_PASSWORD yeterli karmaşıklığa sahip olmalıdır."
        )


DEFAULT_PRODUCTION_HOST = "kamu-firsat-api.onrender.com"


def resolve_allowed_hosts(
    raw_hosts: str | None,
    *,
    site_base_url: str,
    is_production: bool,
) -> list[str]:
    """İzinli Host listesini oluşturur; üretimde site_base_url ve Render alan adını otomatik ekler."""
    candidates: list[str] = []
    for item in _parse_csv(raw_hosts):
        cleaned = item.strip().lower()
        if "://" in cleaned:
            parsed = urlparse(cleaned)
            if parsed.hostname:
                cleaned = parsed.hostname.lower()
        if cleaned and cleaned not in candidates:
            candidates.append(cleaned)

    if is_production:
        parsed_site = urlparse((site_base_url or "").strip())
        site_host = (parsed_site.hostname or "").strip().lower()
        for auto_host in (site_host, DEFAULT_PRODUCTION_HOST):
            if auto_host and auto_host not in candidates:
                candidates.append(auto_host)

    return candidates


def resolve_cors_origins(
    raw_origins: str | None,
    *,
    app_env: str = "development",
    allow_credentials: bool = False,
) -> list[str]:
    """CORS origin listesini ortam güvenlik kurallarına göre doğrular.

    - APP_ENV=production iken '*' (wildcard) veya geçersiz / http(s) dışı origin reddedilir.
    - Tüm ortamlarda '*' + allow_credentials=True birleşimi kesinlikle yasaktır.
    """
    is_prod = (app_env or "development").strip().lower() in PRODUCTION_ENVS
    origins = _parse_csv(raw_origins)
    validated: list[str] = []

    for origin in origins:
        cleaned = origin.rstrip("/") if origin != "*" else "*"
        if cleaned == "*" or "*" in cleaned:
            if is_prod or allow_credentials:
                raise SecurityConfigurationError(
                    "CORS_ALLOWED_ORIGINS içinde wildcard ('*') üretim ortamında veya "
                    "allow_credentials=true ile birlikte kullanılamaz."
                )
            validated.append(cleaned)
            continue

        parsed = urlparse(cleaned)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise SecurityConfigurationError(
                f"Geçersiz CORS origin biçimi (yalnızca http:// veya https:// kabul edilir): {origin!r}"
            )
        if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
            raise SecurityConfigurationError(
                f"CORS origin yol/sorgu parametresi içeremez: {origin!r}"
            )
        validated.append(cleaned)

    return validated


@dataclass(frozen=True)
class ApiSettings:
    """FastAPI REST katmanı, JWT, rate limiting, brute-force ve güvenlik yapılandırması."""

    app_name: str = "Kamu Fırsat API (KPSS Ortaöğretim)"
    service_slug: str = "kamu-firsat-api"
    app_version: str = "2.2.0"
    api_v1_prefix: str = "/api/v1"
    app_env: str = "development"
    docs_enabled: bool = True
    cors_origins: list[str] = field(default_factory=list)
    cors_allow_credentials: bool = False
    log_level: str = "INFO"
    log_json: bool = False
    session_ttl_hours: int = 168

    # JWT yapılandırması (jwt_secret_key repr çıktısında gizlidir)
    jwt_secret_key: str = field(default=_DEV_ONLY_JWT_SECRET, repr=False)
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 15
    jwt_refresh_token_expire_days: int = 14
    jwt_issuer: str = "kamu-firsat-api"
    jwt_audience: str = "kamu-firsat-clients"

    # Rate limiting ve güvenilir proxy ayarları
    rate_limit_enabled: bool = True
    rate_limit_window_seconds: int = 60
    rate_limit_login_per_min: int = 10
    rate_limit_register_per_min: int = 5
    rate_limit_refresh_per_min: int = 20
    rate_limit_password_per_min: int = 5
    rate_limit_auth_recovery_per_min: int = 3
    rate_limit_auth_recovery_confirm_per_min: int = 5
    rate_limit_listing_report_per_min: int = 5
    rate_limit_general_per_min: int = 120
    rate_limit_admin_per_min: int = 15
    rate_limit_public_web_per_min: int = 120
    rate_limit_redis_url: str = field(default="", repr=False)
    rate_limit_redis_prefix: str = "kamu_firsat:rl"
    trusted_proxies: list[str] = field(default_factory=list)

    # Web / API güvenlik duvarı ve istek limitleri
    allowed_hosts: list[str] = field(default_factory=list)
    max_request_body_bytes: int = 1048576
    max_url_length: int = 2048
    scanner_ban_threshold: int = 10
    scanner_ban_seconds: int = 900
    admin_max_failed_attempts: int = 5
    admin_lockout_seconds: int = 900

    # Brute-force hesap kilitleme politikası
    login_max_failed_attempts: int = 5
    login_lockout_minutes: int = 15

    # Eski bildirim kanalları (Telegram / SMTP) yapısal izolasyon bayrağı
    enable_legacy_notifications: bool = False

    # Firebase Cloud Messaging (FCM v1) yapılandırması (varsayılan kapalı)
    enable_fcm_notifications: bool = False
    firebase_credentials_json: str = field(default="", repr=False)
    firebase_credentials_file: str = ""
    fcm_max_retries: int = 3
    fcm_batch_size: int = 500

    # Google AdMob app-ads.txt yayıncı kimliği (opsiyonel, ör. pub-1234567890123456)
    admob_publisher_id: str = ""
    fcm_consolidated_digest: bool = True
    # Halka açık web sitesi ve Google AdSense yapılandırması (opsiyonel)
    site_base_url: str = "https://kamu-firsat-api.onrender.com"
    adsense_client_id: str = ""
    adsense_slot_home: str = ""
    adsense_slot_central: str = ""
    adsense_slot_detail: str = ""

    # Hesap kurtarma ve e-posta doğrulama işlemsel e-posta ayarları (eski ilan SMTP'den izole)
    auth_mail_enabled: bool = False
    auth_smtp_host: str = ""
    auth_smtp_port: int = 587
    auth_smtp_user: str = ""
    auth_smtp_password: str = field(default="", repr=False)
    auth_mail_from: str = ""
    password_reset_token_expire_minutes: int = 15
    email_verify_token_expire_hours: int = 24

    @property
    def is_production(self) -> bool:
        return self.app_env.strip().lower() in PRODUCTION_ENVS

    @property
    def docs_url(self) -> str | None:
        return "/docs" if self.docs_enabled else None

    @property
    def redoc_url(self) -> str | None:
        return "/redoc" if self.docs_enabled else None

    @property
    def openapi_url(self) -> str | None:
        return "/openapi.json" if self.docs_enabled else None


@lru_cache
def get_api_settings() -> ApiSettings:
    """Ortam değişkenlerinden API, JWT ve üretim sertleştirme ayarlarını üretir."""
    base = get_settings()
    docs_raw = os.getenv("API_DOCS_ENABLED")
    if docs_raw is None:
        docs_raw = os.getenv("ENABLE_DOCS")
    docs_default = not base.is_production
    docs_enabled = _parse_bool(docs_raw, default=docs_default)

    prefix = os.getenv("API_V1_PREFIX", "/api/v1").strip() or "/api/v1"
    if not prefix.startswith("/"):
        prefix = "/" + prefix
    prefix = prefix.rstrip("/") or "/api/v1"

    # Üretimde P0 fail-closed kontroller: JWT_SECRET_KEY, ADMIN_PASSWORD ve CORS
    jwt_secret = resolve_jwt_secret_key(os.getenv("JWT_SECRET_KEY"), app_env=base.app_env)
    jwt_alg = resolve_jwt_algorithm(os.getenv("JWT_ALGORITHM"))
    validate_production_admin_password(base.admin_password, app_env=base.app_env)

    cors_allow_creds = _parse_bool(os.getenv("CORS_ALLOW_CREDENTIALS"), default=False)
    cors_origins = resolve_cors_origins(
        os.getenv("CORS_ALLOWED_ORIGINS"),
        app_env=base.app_env,
        allow_credentials=cors_allow_creds,
    )

    return ApiSettings(
        app_name=os.getenv("APP_NAME", "Kamu Fırsat API (KPSS Ortaöğretim)").strip()
        or "Kamu Fırsat API (KPSS Ortaöğretim)",
        service_slug="kamu-firsat-api",
        app_version=os.getenv("APP_VERSION", "2.2.0").strip() or "2.2.0",
        api_v1_prefix=prefix,
        app_env=base.app_env,
        docs_enabled=docs_enabled,
        cors_origins=cors_origins,
        cors_allow_credentials=cors_allow_creds,
        log_level=base.log_level,
        log_json=_parse_bool(os.getenv("LOG_JSON"), default=False),
        session_ttl_hours=_parse_int(
            os.getenv("SESSION_TTL_HOURS"), default=168, minimum=1, maximum=2160
        ),
        jwt_secret_key=jwt_secret,
        jwt_algorithm=jwt_alg,
        jwt_access_token_expire_minutes=_parse_int(
            os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES"), default=15, minimum=1, maximum=1440
        ),
        jwt_refresh_token_expire_days=_parse_int(
            os.getenv("JWT_REFRESH_TOKEN_EXPIRE_DAYS"), default=14, minimum=1, maximum=90
        ),
        jwt_issuer=os.getenv("JWT_ISSUER", "kamu-firsat-api").strip() or "kamu-firsat-api",
        jwt_audience=os.getenv("JWT_AUDIENCE", "kamu-firsat-clients").strip()
        or "kamu-firsat-clients",
        rate_limit_enabled=_parse_bool(os.getenv("RATE_LIMIT_ENABLED"), default=True),
        rate_limit_window_seconds=_parse_int(
            os.getenv("RATE_LIMIT_WINDOW_SECONDS"), default=60, minimum=1, maximum=3600
        ),
        rate_limit_login_per_min=_parse_int(
            os.getenv("RATE_LIMIT_LOGIN_PER_MIN"), default=10, minimum=1, maximum=10000
        ),
        rate_limit_register_per_min=_parse_int(
            os.getenv("RATE_LIMIT_REGISTER_PER_MIN"), default=5, minimum=1, maximum=10000
        ),
        rate_limit_refresh_per_min=_parse_int(
            os.getenv("RATE_LIMIT_REFRESH_PER_MIN"), default=20, minimum=1, maximum=10000
        ),
        rate_limit_password_per_min=_parse_int(
            os.getenv("RATE_LIMIT_PASSWORD_PER_MIN"), default=5, minimum=1, maximum=10000
        ),
        rate_limit_auth_recovery_per_min=_parse_int(
            os.getenv("RATE_LIMIT_AUTH_RECOVERY_PER_MIN"), default=3, minimum=1, maximum=10000
        ),
        rate_limit_auth_recovery_confirm_per_min=_parse_int(
            os.getenv("RATE_LIMIT_AUTH_RECOVERY_CONFIRM_PER_MIN"), default=5, minimum=1, maximum=10000
        ),
        rate_limit_listing_report_per_min=_parse_int(
            os.getenv("RATE_LIMIT_LISTING_REPORT_PER_MIN"), default=5, minimum=1, maximum=10000
        ),
        rate_limit_general_per_min=_parse_int(
            os.getenv("RATE_LIMIT_GENERAL_PER_MIN"), default=120, minimum=1, maximum=100000
        ),
        rate_limit_admin_per_min=_parse_int(
            os.getenv("RATE_LIMIT_ADMIN_PER_MIN"), default=15, minimum=1, maximum=10000
        ),
        rate_limit_public_web_per_min=_parse_int(
            os.getenv("RATE_LIMIT_PUBLIC_WEB_PER_MIN"), default=120, minimum=1, maximum=100000
        ),
        rate_limit_redis_url=(
            os.getenv("RATE_LIMIT_REDIS_URL") or os.getenv("REDIS_URL") or ""
        ).strip(),
        rate_limit_redis_prefix=(
            os.getenv("RATE_LIMIT_REDIS_PREFIX", "kamu_firsat:rl").strip() or "kamu_firsat:rl"
        ),
        trusted_proxies=_parse_csv(os.getenv("TRUSTED_PROXIES")),
        allowed_hosts=resolve_allowed_hosts(
            os.getenv("ALLOWED_HOSTS"),
            site_base_url=base.site_base_url,
            is_production=base.is_production,
        ),
        max_request_body_bytes=_parse_int(
            os.getenv("MAX_REQUEST_BODY_BYTES"),
            default=1048576,
            minimum=1024,
            maximum=52428800,
        ),
        max_url_length=_parse_int(
            os.getenv("MAX_URL_LENGTH"),
            default=2048,
            minimum=128,
            maximum=16384,
        ),
        scanner_ban_threshold=_parse_int(
            os.getenv("SCANNER_BAN_THRESHOLD"),
            default=10,
            minimum=1,
            maximum=500,
        ),
        scanner_ban_seconds=_parse_int(
            os.getenv("SCANNER_BAN_SECONDS"),
            default=900,
            minimum=10,
            maximum=86400,
        ),
        admin_max_failed_attempts=_parse_int(
            os.getenv("ADMIN_MAX_FAILED_ATTEMPTS"),
            default=5,
            minimum=1,
            maximum=50,
        ),
        admin_lockout_seconds=_parse_int(
            os.getenv("ADMIN_LOCKOUT_SECONDS"),
            default=900,
            minimum=10,
            maximum=86400,
        ),
        login_max_failed_attempts=_parse_int(
            os.getenv("LOGIN_MAX_FAILED_ATTEMPTS"), default=5, minimum=1, maximum=50
        ),
        login_lockout_minutes=_parse_int(
            os.getenv("LOGIN_LOCKOUT_MINUTES"), default=15, minimum=1, maximum=1440
        ),
        enable_legacy_notifications=base.enable_legacy_notifications,
        enable_fcm_notifications=base.enable_fcm_notifications,
        firebase_credentials_json=base.firebase_credentials_json,
        firebase_credentials_file=base.firebase_credentials_file,
        fcm_max_retries=base.fcm_max_retries,
        fcm_batch_size=base.fcm_batch_size,
        admob_publisher_id=base.admob_publisher_id,
        fcm_consolidated_digest=base.fcm_consolidated_digest,
        site_base_url=base.site_base_url,
        adsense_client_id=base.adsense_client_id,
        adsense_slot_home=base.adsense_slot_home,
        adsense_slot_central=base.adsense_slot_central,
        adsense_slot_detail=base.adsense_slot_detail,
        auth_mail_enabled=_parse_bool(os.getenv("AUTH_MAIL_ENABLED"), default=False),
        auth_smtp_host=os.getenv("AUTH_SMTP_HOST", "").strip(),
        auth_smtp_port=_parse_int(os.getenv("AUTH_SMTP_PORT"), default=587, minimum=1, maximum=65535),
        auth_smtp_user=os.getenv("AUTH_SMTP_USER", "").strip(),
        auth_smtp_password=os.getenv("AUTH_SMTP_PASSWORD", "").strip(),
        auth_mail_from=os.getenv("AUTH_MAIL_FROM", "").strip(),
        password_reset_token_expire_minutes=_parse_int(
            os.getenv("PASSWORD_RESET_TOKEN_EXPIRE_MINUTES"), default=15, minimum=5, maximum=120
        ),
        email_verify_token_expire_hours=_parse_int(
            os.getenv("EMAIL_VERIFY_TOKEN_EXPIRE_HOURS"), default=24, minimum=1, maximum=168
        ),
    )


def clear_settings_cache() -> None:
    """Test ve yeniden yapılandırma durumlarında tüm ayar önbelleklerini temizler."""
    get_settings.cache_clear()
    get_api_settings.cache_clear()


__all__ = [
    "ADMIN_PASSWORD_MIN_LENGTH",
    "ALLOWED_JWT_ALGORITHMS",
    "ApiSettings",
    "BASE_DIR",
    "CONFIG_DIR",
    "DATA_DIR",
    "DatabaseConfigurationError",
    "FCM_DISABLED_CODE",
    "FCM_DISABLED_MESSAGE",
    "FCM_NOT_CONFIGURED_CODE",
    "FCM_NOT_CONFIGURED_MESSAGE",
    "JWT_SECRET_MIN_LENGTH",
    "LEGACY_NOTIFICATIONS_DISABLED_CODE",
    "LEGACY_NOTIFICATIONS_DISABLED_MESSAGE",
    "PRODUCTION_ENVS",
    "SecurityConfigurationError",
    "Settings",
    "clear_settings_cache",
    "get_api_settings",
    "get_settings",
    "mask_database_url",
    "resolve_allowed_hosts",
    "resolve_cors_origins",
    "resolve_database_url",
    "resolve_jwt_algorithm",
    "resolve_jwt_secret_key",
    "validate_production_admin_password",
]
