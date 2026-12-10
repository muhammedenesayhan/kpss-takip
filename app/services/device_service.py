"""Android cihaz kaydı, FCM token yönetimi ve KVKK cihaz silme servis katmanı."""
from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.exceptions import ForbiddenError, NotFoundError
from app.models import Device, User
from app.repositories.device_repository import DeviceRepository
from app.schemas.device import (
    DeviceDeleteResponse,
    DeviceFcmTokenUpdateRequest,
    DeviceListResponse,
    DevicePublicResponse,
    DeviceRegisterRequest,
)
from app.services.audit_service import AuditService

logger = logging.getLogger(__name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def hash_fcm_token(token: str) -> str:
    """FCM token çakışma kontrolü ve arama için SHA-256 özeti üretir."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def mask_fcm_token_preview(token: str | None) -> str | None:
    """Ham FCM token'ı asla döndürmeden güvenli maskeli özet üretir."""
    if not token:
        return None
    cleaned = token.strip()
    if len(cleaned) <= 8:
        return "***"
    return f"{cleaned[:4]}...{cleaned[-4:]}"


def to_device_public_response(device: Device) -> DevicePublicResponse:
    """Device ORM nesnesini ham fcm_token sızdırmayan güvenli yanıt şemasına dönüştürür."""
    return DevicePublicResponse(
        id=device.id,
        device_install_id=device.device_install_id,
        platform=device.platform,
        app_version=device.app_version,
        os_version=device.os_version,
        is_active=bool(device.is_active),
        has_fcm_token=bool(device.fcm_token),
        fcm_token_preview=mask_fcm_token_preview(device.fcm_token),
        created_at=device.created_at,
        updated_at=device.updated_at,
        last_seen_at=device.last_seen_at,
    )


class DeviceService:
    """Cihaz kaydı, idempotent güncelleme, hesap değişimi izolasyonu ve KVKK cihaz silme."""

    def __init__(self, db: Session) -> None:
        self._db = db
        self._repo = DeviceRepository(db)
        self._audit = AuditService(db)

    def register_device(
        self,
        user: User,
        payload: DeviceRegisterRequest,
        *,
        ip_address: str | None = None,
    ) -> tuple[DevicePublicResponse, bool]:
        """Cihazı kaydeder veya mevcut kullanıcıya aitse idempotent günceller.

        Aynı device_install_id başka bir kullanıcıya kayıtlıysa (ör. telefonda hesap
        değişikliği), önceki sahibin cihaz kaydı ve bağlı push_deliveries geçmişi
        ON DELETE CASCADE ile temizlenerek yeni kullanıcı adına sıfırdan kayıt açılır;
        böylece eski kullanıcının bildirim geçmişi yeni kullanıcıya asla sızmaz.

        Returns:
            (DevicePublicResponse, created_flag) — yeni kayıt ise True (201), güncelleme ise False (200).
        """
        now = _utcnow()
        token_hash = hash_fcm_token(payload.fcm_token) if payload.fcm_token else None
        existing = self._repo.get_by_install_id(payload.device_install_id)

        if existing is not None and existing.user_id == user.id:
            if token_hash is not None:
                self._repo.clear_fcm_token_hash_from_other_devices(
                    token_hash,
                    exclude_device_id=existing.id,
                )
                existing.fcm_token = payload.fcm_token
                existing.fcm_token_hash = token_hash
            existing.platform = payload.platform
            existing.app_version = payload.app_version
            existing.os_version = payload.os_version
            existing.is_active = True
            existing.updated_at = now
            existing.last_seen_at = now
            self._db.commit()
            self._db.refresh(existing)
            return to_device_public_response(existing), False

        if existing is not None and existing.user_id != user.id:
            old_owner_id = existing.user_id
            # Önceki sahibin cihaz kaydı + CASCADE push_deliveries geçmişi tamamen temizlenir
            self._repo.delete_device(existing)
            self._db.flush()
            self._audit.record(
                event_type="device_reassigned",
                status="success",
                actor_user_id=str(user.id),
                target_user_id=str(old_owner_id),
                ip_address=ip_address,
                detail_safe=(
                    "Cihaz kurulum kimliği yeni kullanıcıya bağlandı; önceki hesaba ait "
                    "cihaz kaydı, FCM token ve push geçmişi temizlendi."
                ),
            )

        if token_hash is not None:
            self._repo.clear_fcm_token_hash_from_other_devices(token_hash)

        new_device = Device(
            user_id=user.id,
            device_install_id=payload.device_install_id,
            fcm_token=payload.fcm_token,
            fcm_token_hash=token_hash,
            platform=payload.platform,
            app_version=payload.app_version,
            os_version=payload.os_version,
            is_active=True,
            created_at=now,
            updated_at=now,
            last_seen_at=now,
        )
        self._repo.add(new_device)
        self._db.commit()
        self._db.refresh(new_device)
        logger.info("Yeni cihaz kaydedildi (user_id=%s, device_id=%s).", user.id, new_device.id)
        return to_device_public_response(new_device), True

    def update_fcm_token(
        self,
        user: User,
        payload: DeviceFcmTokenUpdateRequest,
        *,
        ip_address: str | None = None,
    ) -> DevicePublicResponse:
        """Yalnızca kullanıcının kendi cihazının FCM token'ını günceller (IDOR korumalı)."""
        device = self._repo.get_by_install_id(payload.device_install_id)
        if device is None:
            raise NotFoundError("Belirtilen cihaz kaydı bulunamadı.")

        if device.user_id != user.id:
            self._audit.record(
                event_type="idor_denied",
                status="denied",
                actor_user_id=str(user.id),
                target_user_id=str(device.user_id),
                ip_address=ip_address,
                detail_safe="Başka kullanıcıya ait cihazın FCM token güncelleme denemesi engellendi.",
            )
            self._db.commit()
            raise ForbiddenError("Bu cihaz üzerinde işlem yapma yetkiniz bulunmamaktadır.")

        now = _utcnow()
        token_hash = hash_fcm_token(payload.fcm_token)
        self._repo.clear_fcm_token_hash_from_other_devices(
            token_hash,
            exclude_device_id=device.id,
        )
        device.fcm_token = payload.fcm_token
        device.fcm_token_hash = token_hash
        device.is_active = True
        device.updated_at = now
        device.last_seen_at = now
        self._db.commit()
        self._db.refresh(device)
        return to_device_public_response(device)

    def list_devices(self, user: User) -> DeviceListResponse:
        """Yalnızca oturum açmış kullanıcının cihazlarını döndürür (ham token yok)."""
        devices = self._repo.list_for_user(user.id)
        items = [to_device_public_response(d) for d in devices]
        return DeviceListResponse(items=items, total=len(items))

    def delete_my_devices(
        self,
        user: User,
        *,
        device_install_id: str | None = None,
        all_devices: bool = False,
        ip_address: str | None = None,
    ) -> DeviceDeleteResponse:
        """KVKK cihaz ve push verisi silme işlemi (kullanıcı hesabını SİLMEZ)."""
        cleaned_install_id = (device_install_id or "").strip() or None

        if cleaned_install_id is not None and not all_devices:
            device = self._repo.get_by_install_id(cleaned_install_id)
            if device is None:
                raise NotFoundError("Belirtilen cihaz kaydı bulunamadı.")
            if device.user_id != user.id:
                self._audit.record(
                    event_type="idor_denied",
                    status="denied",
                    actor_user_id=str(user.id),
                    target_user_id=str(device.user_id),
                    ip_address=ip_address,
                    detail_safe="Başka kullanıcıya ait cihazı silme denemesi engellendi.",
                )
                self._db.commit()
                raise ForbiddenError("Bu cihaz üzerinde işlem yapma yetkiniz bulunmamaktadır.")

            deliv_count = self._repo.count_deliveries_for_device(device.id)
            self._repo.delete_device(device)
            self._audit.record(
                event_type="device_deleted",
                status="success",
                actor_user_id=str(user.id),
                target_user_id=str(user.id),
                ip_address=ip_address,
                detail_safe=(
                    f"Kullanıcı tekil cihaz ve push verilerini sildi (cihaz=1, teslimat={deliv_count})."
                ),
            )
            self._db.commit()
            return DeviceDeleteResponse(
                deleted_devices=1,
                deleted_deliveries=deliv_count,
                account_preserved=True,
                message=(
                    "Cihaz kaydı, FCM token'ı ve bağlı bildirim geçmişi kalıcı olarak silindi. "
                    "Kullanıcı hesabınız korunmuştur."
                ),
            )

        dev_count, deliv_count = self._repo.delete_all_for_user(user.id)
        self._audit.record(
            event_type="device_deleted",
            status="success",
            actor_user_id=str(user.id),
            target_user_id=str(user.id),
            ip_address=ip_address,
            detail_safe=(
                f"Kullanıcı tüm cihaz ve push verilerini sildi "
                f"(cihaz={dev_count}, teslimat={deliv_count})."
            ),
        )
        self._db.commit()
        return DeviceDeleteResponse(
            deleted_devices=dev_count,
            deleted_deliveries=deliv_count,
            account_preserved=True,
            message=(
                "Tüm cihaz kayıtları, FCM token'ları ve bildirim geçmişi kalıcı olarak silindi. "
                "Kullanıcı hesabınız korunmuştur."
            ),
        )
