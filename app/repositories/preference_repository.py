"""Kullanıcı filtre ve bildirim tercihleri (user_preferences) veri erişim katmanı."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models import UserPreference


class PreferenceRepository:
    """Tüm işlemler kesinlikle oturum açmış user_id ile sınırlandırılır."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_user_id(self, user_id: uuid.UUID) -> UserPreference | None:
        return self._db.get(UserPreference, user_id)

    def upsert(
        self,
        *,
        user_id: uuid.UUID,
        cities: list[str],
        kpss_types: list[str],
        user_kpss_score: float | None,
        include_special_conditions: bool,
        notify_new_listings: bool,
        notify_deadline_3d: bool,
        notify_deadline_1d: bool,
        notify_cancellations: bool,
        digest_hour: int,
        timezone_name: str,
    ) -> UserPreference:
        now = datetime.now(timezone.utc)
        pref = self._db.get(UserPreference, user_id)
        if pref is None:
            pref = UserPreference(user_id=user_id)
            self._db.add(pref)

        pref.cities_json = json.dumps(cities, ensure_ascii=False)
        pref.kpss_types_json = json.dumps(kpss_types, ensure_ascii=False)
        pref.user_kpss_score = user_kpss_score
        pref.include_special_conditions = include_special_conditions
        pref.notify_new_listings = notify_new_listings
        pref.notify_deadline_3d = notify_deadline_3d
        pref.notify_deadline_1d = notify_deadline_1d
        pref.notify_cancellations = notify_cancellations
        pref.digest_hour = digest_hour
        pref.timezone = timezone_name
        pref.updated_at = now
        self._db.flush()
        return pref
