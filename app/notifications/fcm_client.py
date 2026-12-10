"""Firebase Cloud Messaging (FCM v1) istemci soyutlaması ve payload üreticisi.

- FcmTransport protokolü ile üretim (FirebaseAdminTransport) ve deterministik testler
  temiz biçimde ayrılır.
- Android Notification Channel ve Deep Link sözleşmesi ARCHITECTURE.md ile birebir uyumludur.
- Hiçbir log veya hata mesajında private_key, client_email, service account JSON veya
  ham fcm_token yer almaz.
"""
from __future__ import annotations

import base64
import hashlib
import json
import logging
import threading
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from app.config import (
    FCM_DISABLED_CODE,
    FCM_NOT_CONFIGURED_CODE,
    Settings,
)
from app.core.config import ApiSettings
from app.core.logging import mask_sensitive_text
from app.models import (
    PUSH_EVENT_CANCELLED,
    PUSH_EVENT_DAILY_DIGEST,
    PUSH_EVENT_DEADLINE_1D,
    PUSH_EVENT_DEADLINE_3D,
    PUSH_EVENT_NEW_LISTING,
)

logger = logging.getLogger(__name__)

OUTCOME_SENT = "sent"
OUTCOME_TOKEN_INVALID = "token_invalid"
OUTCOME_TRANSIENT_ERROR = "transient_error"
OUTCOME_PERMANENT_ERROR = "permanent_error"

ANDROID_CHANNEL_MAP: dict[str, str] = {
    PUSH_EVENT_NEW_LISTING: "new_listings",
    PUSH_EVENT_DEADLINE_3D: "deadline_urgent",
    PUSH_EVENT_DEADLINE_1D: "deadline_urgent",
    PUSH_EVENT_DAILY_DIGEST: "daily_digest",
    PUSH_EVENT_CANCELLED: "status_alerts",
}

_TOKEN_INVALID_CODES: frozenset[str] = frozenset(
    {
        "UNREGISTERED",
        "INVALID_ARGUMENT",
        "SENDER_ID_MISMATCH",
        "REGISTRATION_TOKEN_NOT_REGISTERED",
        "INVALID_REGISTRATION_TOKEN",
    }
)
_TOKEN_INVALID_CLASS_NAMES: frozenset[str] = frozenset(
    {
        "UnregisteredError",
        "SenderIdMismatchError",
        "InvalidArgumentError",
    }
)
_TRANSIENT_CODES: frozenset[str] = frozenset(
    {
        "UNAVAILABLE",
        "INTERNAL",
        "QUOTA_EXCEEDED",
        "DEADLINE_EXCEEDED",
        "RESOURCE_EXHAUSTED",
    }
)
_TRANSIENT_CLASS_NAMES: frozenset[str] = frozenset(
    {
        "UnavailableError",
        "InternalError",
        "QuotaExceededError",
        "DeadlineExceededError",
    }
)

_FIREBASE_APP_LOCK = threading.Lock()


def resolve_android_channel_id(event_type: str) -> str:
    """Olay türüne göre ARCHITECTURE.md uyumlu Android Notification Channel ID döndürür."""
    return ANDROID_CHANNEL_MAP.get(event_type, "new_listings")


def build_fcm_data_payload(event_type: str, listing_id: int | None = None) -> dict[str, str]:
    """FCM v1 uyumlu (tüm değerleri str olan) deep-link ve kanal veri yükü üretir."""
    channel_id = resolve_android_channel_id(event_type)
    has_listing = listing_id is not None
    return {
        "type": str(event_type),
        "listing_id": str(listing_id) if has_listing else "",
        "screen": "detail" if has_listing else "home",
        "deep_link": (
            f"kamufirsat://listing/{listing_id}" if has_listing else "kamufirsat://home"
        ),
        "channel_id": channel_id,
    }


@dataclass(frozen=True)
class FcmMessage:
    """Tekil FCM v1 gönderim mesajı (token repr çıktısında gizlenir)."""

    token: str = field(repr=False)
    title: str = ""
    body: str = ""
    data: dict[str, str] = field(default_factory=dict)
    channel_id: str = "new_listings"


@dataclass(frozen=True)
class FcmSendResult:
    """FCM gönderim sonucunun sınıflandırılmış özeti."""

    outcome: str
    fcm_message_id: str | None = None
    error_code: str = ""
    error_message: str = ""


class FcmTransport(Protocol):
    """Test edilebilir FCM gönderim arayüzü."""

    def send_one(self, message: FcmMessage) -> FcmSendResult:
        """Tek bir FCM mesajı gönderir."""
        ...

    def send_batch(self, messages: Sequence[FcmMessage]) -> list[FcmSendResult]:
        """Mesaj listesini en fazla 500'lük FCM paketleri halinde gönderir."""
        ...


def parse_firebase_service_account(raw_value: str) -> dict[str, Any]:
    """Ham veya Base64 kodlu Firebase Service Account JSON metnini güvenli biçimde çözer."""
    cleaned = (raw_value or "").strip()
    if not cleaned:
        raise ValueError("Firebase servis hesabı JSON içeriği boş.")

    candidates: list[str] = []
    if cleaned.startswith("{"):
        candidates.append(cleaned)
    else:
        try:
            decoded = base64.b64decode(cleaned, validate=True).decode("utf-8").strip()
            if decoded:
                candidates.append(decoded)
        except Exception:
            pass
        candidates.append(cleaned)

    parsed: Any = None
    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
            break
        except Exception:
            continue

    if not isinstance(parsed, dict):
        raise ValueError("Firebase servis hesabı geçerli bir JSON nesnesi değil.")

    required_keys = {"type", "project_id", "private_key", "client_email"}
    if not required_keys.issubset(parsed.keys()):
        raise ValueError("Firebase servis hesabı zorunlu alanları eksik.")

    return parsed


def classify_fcm_exception(exc: BaseException) -> FcmSendResult:
    """Firebase / ağ istisnalarını sent dışındaki 3 güvenli kategoriye ayırır."""
    cls_name = exc.__class__.__name__
    raw_code = str(getattr(exc, "code", "") or "").strip().upper()
    safe_msg = mask_sensitive_text(str(exc) or cls_name).strip()[:200]

    # Hata metninde FCM v1 hata kodu geçiyorsa yakala
    upper_msg = safe_msg.upper()
    detected_code = raw_code
    if not detected_code:
        for code in _TOKEN_INVALID_CODES | _TRANSIENT_CODES:
            if code in upper_msg:
                detected_code = code
                break

    if cls_name in _TOKEN_INVALID_CLASS_NAMES or detected_code in _TOKEN_INVALID_CODES:
        return FcmSendResult(
            outcome=OUTCOME_TOKEN_INVALID,
            error_code=detected_code or cls_name.upper(),
            error_message="fcm_token_invalid",
        )

    if (
        isinstance(exc, (TimeoutError, ConnectionError, OSError))
        or cls_name in _TRANSIENT_CLASS_NAMES
        or detected_code in _TRANSIENT_CODES
    ):
        return FcmSendResult(
            outcome=OUTCOME_TRANSIENT_ERROR,
            error_code=detected_code or cls_name.upper(),
            error_message=safe_msg[:255],
        )

    return FcmSendResult(
        outcome=OUTCOME_PERMANENT_ERROR,
        error_code=detected_code or cls_name.upper(),
        error_message=safe_msg[:255],
    )


class FirebaseAdminTransport:
    """Gerçek firebase-admin SDK (FCM v1) taşıma katmanı (500'lük toplu send_each destekli)."""

    def __init__(
        self,
        *,
        credentials_json: str = "",
        credentials_file: str = "",
        batch_size: int = 500,
    ) -> None:
        self._credentials_json = (credentials_json or "").strip()
        self._credentials_file = (credentials_file or "").strip()
        self._batch_size = max(1, min(int(batch_size or 500), 500))
        self._app: Any | None = None

        if not self._credentials_json and not self._credentials_file:
            raise ValueError("Firebase kimlik bilgisi (JSON veya dosya yolu) zorunludur.")

    def _get_or_init_app(self) -> Any:
        if self._app is not None:
            return self._app

        with _FIREBASE_APP_LOCK:
            if self._app is not None:
                return self._app

            import firebase_admin
            from firebase_admin import credentials

            if self._credentials_json:
                info = parse_firebase_service_account(self._credentials_json)
                fp = hashlib.sha256(
                    f"json:{info.get('project_id','')}:{info.get('private_key_id','')}".encode("utf-8")
                ).hexdigest()[:12]
                cred = credentials.Certificate(info)
            else:
                file_path = Path(self._credentials_file)
                if not file_path.is_file():
                    raise FileNotFoundError("FIREBASE_CREDENTIALS_FILE dosyası bulunamadı.")
                fp = hashlib.sha256(str(file_path.resolve()).encode("utf-8")).hexdigest()[:12]
                cred = credentials.Certificate(str(file_path))

            app_name = f"kamu-firsat-fcm-{fp}"
            try:
                self._app = firebase_admin.get_app(app_name)
            except ValueError:
                self._app = firebase_admin.initialize_app(cred, name=app_name)
            return self._app

    @staticmethod
    def _to_sdk_message(msg: FcmMessage) -> Any:
        from firebase_admin import messaging

        str_data = {str(k): str(v) for k, v in (msg.data or {}).items()}
        return messaging.Message(
            token=msg.token,
            notification=messaging.Notification(
                title=msg.title[:200],
                body=msg.body[:500],
            ),
            data=str_data,
            android=messaging.AndroidConfig(
                priority="high",
                notification=messaging.AndroidNotification(
                    channel_id=msg.channel_id,
                ),
            ),
        )

    def send_one(self, message: FcmMessage) -> FcmSendResult:
        from firebase_admin import messaging

        try:
            app = self._get_or_init_app()
            sdk_msg = self._to_sdk_message(message)
            msg_id = messaging.send(sdk_msg, app=app)
            return FcmSendResult(outcome=OUTCOME_SENT, fcm_message_id=str(msg_id))
        except Exception as exc:
            return classify_fcm_exception(exc)

    def send_batch(self, messages: Sequence[FcmMessage]) -> list[FcmSendResult]:
        if not messages:
            return []

        from firebase_admin import messaging

        results: list[FcmSendResult] = []
        try:
            app = self._get_or_init_app()
        except Exception as exc:
            err_res = classify_fcm_exception(exc)
            return [err_res for _ in messages]

        for start in range(0, len(messages), self._batch_size):
            chunk = messages[start : start + self._batch_size]
            sdk_chunk = [self._to_sdk_message(m) for m in chunk]
            try:
                batch_resp = messaging.send_each(sdk_chunk, app=app)
                for resp in batch_resp.responses:
                    if resp.success:
                        results.append(
                            FcmSendResult(
                                outcome=OUTCOME_SENT,
                                fcm_message_id=str(resp.message_id) if resp.message_id else None,
                            )
                        )
                    elif resp.exception is not None:
                        results.append(classify_fcm_exception(resp.exception))
                    else:
                        results.append(
                            FcmSendResult(
                                outcome=OUTCOME_PERMANENT_ERROR,
                                error_code="UNKNOWN",
                                error_message="Bilinmeyen FCM gönderim hatası.",
                            )
                        )
            except Exception as exc:
                err_res = classify_fcm_exception(exc)
                results.extend([err_res for _ in chunk])
        return results


def build_fcm_transport(
    settings: Settings | ApiSettings,
) -> tuple[FcmTransport | None, str | None]:
    """Yapılandırmaya göre güvenli FCM taşıyıcısı üretir (kapalıysa/eksikse çökmez)."""
    if not getattr(settings, "enable_fcm_notifications", False):
        return None, FCM_DISABLED_CODE

    cred_json = (getattr(settings, "firebase_credentials_json", "") or "").strip()
    cred_file = (getattr(settings, "firebase_credentials_file", "") or "").strip()
    batch_size = int(getattr(settings, "fcm_batch_size", 500) or 500)

    if not cred_json and not cred_file:
        return None, FCM_NOT_CONFIGURED_CODE

    if cred_json:
        try:
            parse_firebase_service_account(cred_json)
        except Exception as exc:
            logger.warning(
                "FIREBASE_CREDENTIALS_JSON doğrulanamadı (%s); FCM gönderimi atlanıyor.",
                mask_sensitive_text(str(exc)),
            )
            return None, FCM_NOT_CONFIGURED_CODE
    elif cred_file and not Path(cred_file).is_file():
        logger.warning("FIREBASE_CREDENTIALS_FILE dosyası mevcut değil; FCM gönderimi atlanıyor.")
        return None, FCM_NOT_CONFIGURED_CODE

    return (
        FirebaseAdminTransport(
            credentials_json=cred_json,
            credentials_file=cred_file,
            batch_size=batch_size,
        ),
        None,
    )
