"""API v1 sağlık kontrolü uç noktaları (/api/v1/health, /api/v1/health/database)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.engine import Engine

from app.core.config import ApiSettings, get_api_settings
from app.core.database import get_db_engine
from app.schemas.health import ApiV1HealthResponse, DatabaseHealthResponse
from app.services.health_service import HealthService

router = APIRouter(prefix="/health", tags=["Health"])


@router.get(
    "",
    response_model=ApiV1HealthResponse,
    summary="API v1 Sağlık Kontrolü",
    description="API v1 katmanının ayakta olduğunu doğrular; gizli bilgi döndürmez.",
)
def api_v1_health(
    api_settings: ApiSettings = Depends(get_api_settings),
) -> ApiV1HealthResponse:
    return HealthService(api_settings).get_api_v1_health()


@router.get(
    "/database",
    response_model=DatabaseHealthResponse,
    responses={
        200: {"description": "Veritabanı bağlantısı sağlıklı"},
        503: {"description": "Veritabanına erişilemiyor"},
    },
    summary="PostgreSQL / Veritabanı Sağlık Kontrolü",
    description=(
        "Aktif veritabanına SELECT 1 sorgusu ile bağlantı doğrulaması yapar. "
        "Parola, bağlantı URL'si veya sunucu kimlik bilgileri asla döndürülmez."
    ),
)
def api_v1_database_health(
    response: Response,
    api_settings: ApiSettings = Depends(get_api_settings),
    engine: Engine = Depends(get_db_engine),
) -> DatabaseHealthResponse:
    result = HealthService(api_settings).check_database_health(engine)
    if not result.database.connected:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return result
