"""Kullanıcı filtre ve bildirim tercihleri (/api/v1/preferences) servisi."""
from __future__ import annotations

import json
import uuid

from sqlalchemy.orm import Session

from app.repositories.preference_repository import PreferenceRepository
from app.schemas.preference import UserPreferenceResponse, UserPreferenceUpdateRequest

DEFAULT_KPSS_TYPES = ["P94", "NONE"]
DEFAULT_DIGEST_HOUR = 9
DEFAULT_TIMEZONE = "Europe/Istanbul"


def _parse_json_list(raw: str | None, fallback: list[str]) -> list[str]:
    try:
        parsed = json.loads(raw or "")
        if isinstance(parsed, list):
            return [str(x) for x in parsed]
    except Exception:
        pass
    return list(fallback)


class PreferenceService:
    """Yalnızca oturum açmış kullanıcının kendi tercihlerini okur ve günceller."""

    def __init__(self, db: Session) -> None:
        self._db = db
        self._repo = PreferenceRepository(db)

    def get_preferences(self, *, user_id: uuid.UUID) -> UserPreferenceResponse:
        pref = self._repo.get_by_user_id(user_id)
        if pref is None:
            return UserPreferenceResponse(
                cities=[],
                kpss_types=list(DEFAULT_KPSS_TYPES),
                user_kpss_score=None,
                include_special_conditions=True,
                notify_new_listings=True,
                notify_deadline_3d=True,
                notify_deadline_1d=True,
                notify_cancellations=True,
                digest_hour=DEFAULT_DIGEST_HOUR,
                timezone=DEFAULT_TIMEZONE,
                updated_at=None,
            )

        return UserPreferenceResponse(
            cities=_parse_json_list(pref.cities_json, []),
            kpss_types=_parse_json_list(pref.kpss_types_json, DEFAULT_KPSS_TYPES),
            user_kpss_score=pref.user_kpss_score,
            include_special_conditions=bool(pref.include_special_conditions),
            notify_new_listings=bool(pref.notify_new_listings),
            notify_deadline_3d=bool(pref.notify_deadline_3d),
            notify_deadline_1d=bool(pref.notify_deadline_1d),
            notify_cancellations=bool(pref.notify_cancellations),
            digest_hour=pref.digest_hour,
            timezone=pref.timezone,
            updated_at=pref.updated_at,
        )

    def update_preferences(
        self,
        *,
        user_id: uuid.UUID,
        payload: UserPreferenceUpdateRequest,
    ) -> UserPreferenceResponse:
        pref = self._repo.upsert(
            user_id=user_id,
            cities=payload.cities,
            kpss_types=payload.kpss_types,
            user_kpss_score=payload.user_kpss_score,
            include_special_conditions=payload.include_special_conditions,
            notify_new_listings=payload.notify_new_listings,
            notify_deadline_3d=payload.notify_deadline_3d,
            notify_deadline_1d=payload.notify_deadline_1d,
            notify_cancellations=payload.notify_cancellations,
            digest_hour=payload.digest_hour,
            timezone_name=payload.timezone,
        )
        self._db.commit()
        return UserPreferenceResponse(
            cities=list(payload.cities),
            kpss_types=list(payload.kpss_types),
            user_kpss_score=pref.user_kpss_score,
            include_special_conditions=bool(pref.include_special_conditions),
            notify_new_listings=bool(pref.notify_new_listings),
            notify_deadline_3d=bool(pref.notify_deadline_3d),
            notify_deadline_1d=bool(pref.notify_deadline_1d),
            notify_cancellations=bool(pref.notify_cancellations),
            digest_hour=pref.digest_hour,
            timezone=pref.timezone,
            updated_at=pref.updated_at,
        )
