"""FastAPI ve uygulama geneli merkezi yapılandırma köprüsü.

Aşama 1'de kurulan app.config (DATABASE_URL, APP_ENV fail-closed, connection pooling)
yapısını yeniden yazmadan sarar; REST API, Swagger görünürlüğü ve üretimde
fail-closed JWT ayarlarını yönetir.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache

from app.config import (
    BASE_DIR,
    CONFIG_DIR,
    DATA_DIR,
    PRODUCTION_ENVS,
    DatabaseConfigurationError,
    Settings,
    get_settings,
    mask_database_url,
    resolve_database_url,
)

ALLOWED_JWT_ALGORITHMS: frozenset[str] = frozenset({"HS256", "HS384", "HS512"})
JWT_SECRET_MIN_LENGTH = 32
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


class SecurityConfigurationError(RuntimeError):
    """JWT veya güvenlik yapılandırması eksik, zayıf ya da üretim politikasına aykırı."""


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
    """Ortam kurallarına göre JWT_SECRET_KEY değerini doğrular.

    - APP_ENV=production iken eksik, varsayılan/yer tutucu veya 32 karakterden
      kısa anahtar kesinlikle reddedilir (fail-closed).
    - Geliştirme/test ortamlarında açıkça kısa anahtar verilirse yine reddedilir;
      hiç tanımlanmamışsa yalnızca yerel geliştirme/test anahtarı kullanılır.
    """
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


@dataclass(frozen=True)
class ApiSettings:
    """FastAPI REST katmanı ve JWT yapılandırması."""

    app_name: str = "Kamu Fırsat API (KPSS Ortaöğretim)"
    service_slug: str = "kamu-firsat-api"
    app_version: str = "2.0.0-alpha.1"
    api_v1_prefix: str = "/api/v1"
    app_env: str = "development"
    docs_enabled: bool = True
    cors_origins: list[str] = field(default_factory=list)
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
    """Ortam değişkenlerinden API ve JWT ayarlarını üretir."""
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

    jwt_secret = resolve_jwt_secret_key(os.getenv("JWT_SECRET_KEY"), app_env=base.app_env)
    jwt_alg = resolve_jwt_algorithm(os.getenv("JWT_ALGORITHM"))

    return ApiSettings(
        app_name=os.getenv("APP_NAME", "Kamu Fırsat API (KPSS Ortaöğretim)").strip()
        or "Kamu Fırsat API (KPSS Ortaöğretim)",
        service_slug="kamu-firsat-api",
        app_version=os.getenv("APP_VERSION", "2.0.0-alpha.1").strip() or "2.0.0-alpha.1",
        api_v1_prefix=prefix,
        app_env=base.app_env,
        docs_enabled=docs_enabled,
        cors_origins=_parse_csv(os.getenv("CORS_ALLOWED_ORIGINS")),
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
    )


def clear_settings_cache() -> None:
    """Test ve yeniden yapılandırma durumlarında tüm ayar önbelleklerini temizler."""
    get_settings.cache_clear()
    get_api_settings.cache_clear()


__all__ = [
    "ALLOWED_JWT_ALGORITHMS",
    "ApiSettings",
    "BASE_DIR",
    "CONFIG_DIR",
    "DATA_DIR",
    "DatabaseConfigurationError",
    "JWT_SECRET_MIN_LENGTH",
    "PRODUCTION_ENVS",
    "SecurityConfigurationError",
    "Settings",
    "clear_settings_cache",
    "get_api_settings",
    "get_settings",
    "mask_database_url",
    "resolve_database_url",
    "resolve_jwt_algorithm",
    "resolve_jwt_secret_key",
]
