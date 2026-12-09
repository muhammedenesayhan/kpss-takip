"""Kullanıcı filtre ve bildirim tercihleri (/api/v1/preferences) Pydantic v2 şemaları."""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models import ALLOWED_KPSS_SCORE_TYPES
from app.services.listing_enrichment import TURKIYE_GENELI_LABEL
from app.utils import PROVINCES_81, tr_lower

_PROVINCE_CANONICAL_MAP: dict[str, str] = {tr_lower(p): p for p in PROVINCES_81}
_PROVINCE_CANONICAL_MAP[tr_lower(TURKIYE_GENELI_LABEL)] = TURKIYE_GENELI_LABEL
_PROVINCE_CANONICAL_MAP["turkiye geneli"] = TURKIYE_GENELI_LABEL
_ALLOWED_KPSS_SET = frozenset(ALLOWED_KPSS_SCORE_TYPES)


class UserPreferenceResponse(BaseModel):
    """GET / PUT /api/v1/preferences yanıt şeması."""

    cities: list[str]
    kpss_types: list[str]
    user_kpss_score: float | None = None
    include_special_conditions: bool
    notify_new_listings: bool
    notify_deadline_3d: bool
    notify_deadline_1d: bool
    notify_cancellations: bool
    digest_hour: int = Field(..., ge=0, le=23)
    timezone: str
    updated_at: datetime | None = None


class UserPreferenceUpdateRequest(BaseModel):
    """PUT /api/v1/preferences doğrulamalı güncelleme şeması."""

    model_config = ConfigDict(extra="forbid")

    cities: list[str] = Field(default_factory=list, max_length=82)
    kpss_types: list[str] = Field(..., min_length=1, max_length=4)
    user_kpss_score: float | None = Field(default=None, ge=0.0, le=100.0)
    include_special_conditions: bool = True
    notify_new_listings: bool = True
    notify_deadline_3d: bool = True
    notify_deadline_1d: bool = True
    notify_cancellations: bool = True
    digest_hour: int = Field(default=9, ge=0, le=23)
    timezone: str = Field(default="Europe/Istanbul", min_length=1, max_length=64)

    @field_validator("cities")
    @classmethod
    def _validate_cities(cls, value: list[str]) -> list[str]:
        normalized: list[str] = []
        for raw_city in value:
            if not isinstance(raw_city, str) or not raw_city.strip():
                raise ValueError("Şehir adı boş olamaz.")
            key = tr_lower(raw_city.strip())
            canonical = _PROVINCE_CANONICAL_MAP.get(key)
            if canonical is None:
                raise ValueError(
                    f"Geçersiz şehir adı: '{raw_city}'. 81 ilden biri veya 'TÜRKİYE GENELİ' girilmelidir."
                )
            if canonical not in normalized:
                normalized.append(canonical)
        return normalized

    @field_validator("kpss_types")
    @classmethod
    def _validate_kpss_types(cls, value: list[str]) -> list[str]:
        if not value:
            raise ValueError("En az bir KPSS puan türü seçilmelidir.")
        normalized: list[str] = []
        for raw_code in value:
            if not isinstance(raw_code, str) or not raw_code.strip():
                raise ValueError("KPSS puan türü boş olamaz.")
            code = raw_code.strip().upper()
            if code not in _ALLOWED_KPSS_SET:
                raise ValueError(
                    f"Geçersiz KPSS puan türü: '{raw_code}'. İzinli değerler: P94, P93, P3, NONE."
                )
            if code not in normalized:
                normalized.append(code)
        return normalized

    @field_validator("timezone")
    @classmethod
    def _validate_timezone(cls, value: str) -> str:
        cleaned = (value or "").strip()
        if not cleaned:
            raise ValueError("Zaman dilimi boş olamaz.")
        try:
            ZoneInfo(cleaned)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(
                f"Geçersiz IANA zaman dilimi: '{cleaned}' (ör. 'Europe/Istanbul')."
            ) from exc
        return cleaned
