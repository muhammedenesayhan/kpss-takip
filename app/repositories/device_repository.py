"""Android cihaz (devices) tablosu veritabanı erişim katmanı."""
from __future__ import annotations

import uuid

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.models import Device, PushDelivery


class DeviceRepository:
    """Device ORM modeli üzerinde salt veri erişimi işlemlerini yürütür."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_id(self, device_id: uuid.UUID) -> Device | None:
        return self._db.get(Device, device_id)

    def get_by_install_id(self, device_install_id: str) -> Device | None:
        stmt = select(Device).where(Device.device_install_id == device_install_id)
        return self._db.scalars(stmt).first()

    def list_for_user(self, user_id: uuid.UUID) -> list[Device]:
        stmt = (
            select(Device)
            .where(Device.user_id == user_id)
            .order_by(Device.last_seen_at.desc(), Device.created_at.desc())
        )
        return list(self._db.scalars(stmt).all())

    def add(self, device: Device) -> Device:
        self._db.add(device)
        return device

    def delete_device(self, device: Device) -> None:
        self._db.delete(device)

    def clear_fcm_token_hash_from_other_devices(
        self,
        fcm_token_hash: str,
        *,
        exclude_device_id: uuid.UUID | None = None,
    ) -> int:
        """Aynı FCM token'ı eski/başka cihaz kaydında kalmışsa temizleyerek yanlış hedeflemeyi önler."""
        stmt = (
            update(Device)
            .where(Device.fcm_token_hash == fcm_token_hash)
            .values(fcm_token=None, fcm_token_hash=None)
        )
        if exclude_device_id is not None:
            stmt = stmt.where(Device.id != exclude_device_id)
        result = self._db.execute(stmt)
        return int(result.rowcount or 0)

    def count_deliveries_for_device(self, device_id: uuid.UUID) -> int:
        stmt = select(func.count(PushDelivery.id)).where(PushDelivery.device_id == device_id)
        return int(self._db.execute(stmt).scalar_one())

    def delete_all_for_user(self, user_id: uuid.UUID) -> tuple[int, int]:
        """Kullanıcıya ait tüm push_deliveries ve devices kayıtlarını kalıcı siler."""
        deliv_res = self._db.execute(
            delete(PushDelivery).where(PushDelivery.user_id == user_id)
        )
        dev_res = self._db.execute(
            delete(Device).where(Device.user_id == user_id)
        )
        return int(dev_res.rowcount or 0), int(deliv_res.rowcount or 0)
