"""FastAPI ve uygulama geneli merkezi yapılandırma köprüsü.

Aşama 1'de kurulan app.config (DATABASE_URL, APP_ENV fail-closed, connection pooling)
yapısını yeniden yazmadan sarar ve REST API'ye özgü ayarları (API sürüm öneki,
Swagger/OpenAPI üretim görünürlüğü, CORS, yapısal loglama) yönetir.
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


def _parse_bool(raw: str | None, default: bool) -> bool:
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "evet", "on"}


def _parse_csv(raw: str | None) -> list[str]:
    if not raw or not raw.strip():
        return []
    return [item.strip() for item in raw.split(",") if item.strip()]


def _parse_int(raw: str | None, default: int, *, minimum: int = 1, maximum: int | None = None) -> int:
    if raw is None or raw.strip() == "":
        return default
    val = int(raw.strip())
    if val < minimum:
        raise ValueError(f"Değer en az {minimum} olmalıdır (verilen: {val})")
    if maximum is not None and val > maximum:
        raise ValueError(f"Değer en fazla {maximum} olabilir (verilen: {val})")
    return val


@dataclass(frozen=True)
class ApiSettings:
    """FastAPI REST katmanı yapılandırması."""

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
    """Ortam değişkenlerinden API ayarlarını üretir.

    - Production ortamında Swagger/ReDoc/OpenAPI varsayılan olarak KAPALIDIR;
      gerekirse API_DOCS_ENABLED=true ile açıkça etkinleştirilebilir.
    - Geliştirme/test ortamlarında Swagger varsayılan olarak AÇIKTIR.
    """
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
        session_ttl_hours=_parse_int(os.getenv("SESSION_TTL_HOURS"), default=168, minimum=1, maximum=2160),
    )


def clear_settings_cache() -> None:
    """Test ve yeniden yapılandırma durumlarında tüm ayar önbelleklerini temizler."""
    get_settings.cache_clear()
    get_api_settings.cache_clear()


__all__ = [
    "ApiSettings",
    "BASE_DIR",
    "CONFIG_DIR",
    "DATA_DIR",
    "DatabaseConfigurationError",
    "PRODUCTION_ENVS",
    "Settings",
    "clear_settings_cache",
    "get_api_settings",
    "get_settings",
    "mask_database_url",
    "resolve_database_url",
]
