"""Uygulama ve veritabanı sağlık durumu servis katmanı."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.engine import Engine

from app.core.config import ApiSettings
from app.repositories.health_repository import HealthRepository
from app.schemas.common import ApiEndpointsSummary, ApiRootResponse
from app.schemas.health import (
    ApiV1HealthResponse,
    DatabaseHealthResponse,
    DatabaseStatusDetail,
    HealthResponse,
)


class HealthService:
    """API kök bilgisi, uygulama sağlığı ve veritabanı sağlığı yanıtlarını üretir."""

    def __init__(self, api_settings: ApiSettings) -> None:
        self._settings = api_settings

    def get_root_info(self) -> ApiRootResponse:
        prefix = self._settings.api_v1_prefix
        return ApiRootResponse(
            service=self._settings.app_name,
            status="running",
            version=self._settings.app_version,
            api_version="v1",
            api_prefix=prefix,
            environment=self._settings.app_env,
            endpoints=ApiEndpointsSummary(
                health="/health",
                api_health=f"{prefix}/health",
                database_health=f"{prefix}/health/database",
                docs=self._settings.docs_url,
                redoc=self._settings.redoc_url,
            ),
        )

    def get_app_health(self) -> HealthResponse:
        return HealthResponse(
            status="ok",
            service=self._settings.service_slug,
            version=self._settings.app_version,
            environment=self._settings.app_env,
            timestamp_utc=datetime.now(timezone.utc),
        )

    def get_api_v1_health(self) -> ApiV1HealthResponse:
        return ApiV1HealthResponse(
            status="ok",
            api_version="v1",
            service=self._settings.service_slug,
            app_version=self._settings.app_version,
            timestamp_utc=datetime.now(timezone.utc),
        )

    def check_database_health(self, engine: Engine) -> DatabaseHealthResponse:
        repo = HealthRepository(engine)
        ping = repo.ping()
        return DatabaseHealthResponse(
            status="ok" if ping.connected else "degraded",
            api_version="v1",
            database=DatabaseStatusDetail(
                connected=ping.connected,
                engine=ping.engine_name,
                latency_ms=ping.latency_ms,
                error=None if ping.connected else "Veritabanı bağlantısı kurulamadı.",
            ),
            timestamp_utc=datetime.now(timezone.utc),
        )
