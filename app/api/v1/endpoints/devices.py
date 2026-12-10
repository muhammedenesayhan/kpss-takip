"""API v1 Android cihaz kaydı, FCM token güncelleme ve KVKK cihaz silme uç noktaları (/api/v1/devices*)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.api.v1.dependencies import AuthenticatedContext, get_current_auth
from app.core.config import ApiSettings, get_api_settings
from app.core.database import get_db
from app.core.rate_limit import resolve_client_ip
from app.schemas.device import (
    DeviceDeleteResponse,
    DeviceFcmTokenUpdateRequest,
    DeviceListResponse,
    DevicePublicResponse,
    DeviceRegisterRequest,
)
from app.services.device_service import DeviceService

router = APIRouter(prefix="/devices", tags=["Devices"])


@router.post(
    "/register",
    response_model=DevicePublicResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        200: {"model": DevicePublicResponse, "description": "Mevcut cihaz idempotent güncellendi"},
        201: {"model": DevicePublicResponse, "description": "Yeni cihaz kaydedildi"},
    },
    summary="Android Cihazı Kaydet veya Güncelle",
    description=(
        "Oturum açmış kullanıcı için Android cihazını kaydeder (201) veya aynı "
        "device_install_id mevcut kullanıcıya aitse idempotent günceller (200). "
        "Başka kullanıcıya ait kurulum kimliği devralınırken önceki sahibin cihaz ve "
        "bildirim geçmişi temizlenir. Yanıtta ham fcm_token döndürülmez."
    ),
)
def register_device(
    payload: DeviceRegisterRequest,
    request: Request,
    response: Response,
    auth: AuthenticatedContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
    api_settings: ApiSettings = Depends(get_api_settings),
) -> DevicePublicResponse:
    client_ip = resolve_client_ip(request, api_settings.trusted_proxies)
    device_resp, created = DeviceService(db).register_device(
        auth.user,
        payload,
        ip_address=client_ip,
    )
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return device_resp


@router.put(
    "/fcm-token",
    response_model=DevicePublicResponse,
    status_code=status.HTTP_200_OK,
    summary="Cihaz FCM Token'ını Yenile",
    description=(
        "Yalnızca oturum açmış kullanıcıya ait cihazın FCM token'ını günceller ve "
        "cihazı aktif işaretler. Başka kullanıcıya ait cihazda 403 Forbidden döner (IDOR korumalı)."
    ),
)
def update_device_fcm_token(
    payload: DeviceFcmTokenUpdateRequest,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
    api_settings: ApiSettings = Depends(get_api_settings),
) -> DevicePublicResponse:
    client_ip = resolve_client_ip(request, api_settings.trusted_proxies)
    return DeviceService(db).update_fcm_token(
        auth.user,
        payload,
        ip_address=client_ip,
    )


@router.get(
    "",
    response_model=DeviceListResponse,
    status_code=status.HTTP_200_OK,
    summary="Kayıtlı Cihazlarımı Listele",
    description="Yalnızca oturum açmış kullanıcıya ait cihazları döndürür (ham fcm_token sızdırmaz).",
)
def list_my_devices(
    auth: AuthenticatedContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
) -> DeviceListResponse:
    return DeviceService(db).list_devices(auth.user)


@router.delete(
    "/me",
    response_model=DeviceDeleteResponse,
    status_code=status.HTTP_200_OK,
    summary="KVKK Cihaz ve Push Verilerini Sil",
    description=(
        "device_install_id verilirse yalnızca ilgili cihazı ve bağlı push_deliveries kayıtlarını; "
        "verilmezse (veya all_devices=true ise) kullanıcının tüm cihaz ve push verilerini kalıcı siler. "
        "Kullanıcı hesabı ve oturumları SİLİNMEZ."
    ),
)
def delete_my_devices(
    request: Request,
    device_install_id: str | None = Query(default=None, max_length=128),
    all_devices: bool = Query(default=False),
    auth: AuthenticatedContext = Depends(get_current_auth),
    db: Session = Depends(get_db),
    api_settings: ApiSettings = Depends(get_api_settings),
) -> DeviceDeleteResponse:
    client_ip = resolve_client_ip(request, api_settings.trusted_proxies)
    return DeviceService(db).delete_my_devices(
        auth.user,
        device_install_id=device_install_id,
        all_devices=all_devices,
        ip_address=client_ip,
    )
