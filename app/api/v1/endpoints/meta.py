"""API v1 kamuya açık meta veriler uç noktası (/api/v1/meta)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas.listing import MetaResponse
from app.services.listing_service import ListingService

router = APIRouter(prefix="/meta", tags=["Meta"])


@router.get(
    "",
    response_model=MetaResponse,
    status_code=status.HTTP_200_OK,
    summary="Uygulama Meta Verileri (81 İl, Kurumlar, Sayaçlar, Kaynak Özeti)",
    description=(
        "81 il listesi, desteklenen KPSS puan türleri, aktif kurumlardan tekil liste, "
        "sekme bazlı ilan sayaçları, son tarama özeti, kaynak sağlık özeti ve "
        "bağımsız bilgilendirme feragatnamesini döndürür."
    ),
)
def get_meta(db: Session = Depends(get_db)) -> MetaResponse:
    return ListingService(db).get_meta()
