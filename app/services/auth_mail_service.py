"""Hesap kurtarma (Şifremi Unuttum) ve e-posta doğrulama için izole işlemsel e-posta soyutlaması.

GÜVENLİK:
- Eski ilan bildirimleri (ENABLE_LEGACY_NOTIFICATIONS / Telegram & ilan SMTP) ile hiçbir bağı yoktur.
- Varsayılan DisabledAuthMailTransport (AUTH_MAIL_ENABLED=false) hiçbir dış ağ çağrısı yapmaz
  ve ham sıfırlama/doğrulama kodunu ASLA loglara yazmaz.
- SmtpAuthMailTransport yalnızca AUTH_MAIL_ENABLED=true ve geçerli AUTH_SMTP_* ayarları
  tanımlandığında TLS/STARTTLS ile tek kullanımlık doğrulama/sıfırlama kodunu gönderir.
"""
from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage
from typing import Protocol

from app.core.config import ApiSettings
from app.core.logging import mask_sensitive_text

logger = logging.getLogger(__name__)


class AuthMailTransport(Protocol):
    """Test edilebilir hesap kurtarma ve e-posta doğrulama gönderim sözleşmesi."""

    def send_password_reset(
        self,
        *,
        to_email: str,
        full_name: str,
        token: str,
        expire_minutes: int,
    ) -> bool: ...

    def send_email_verification(
        self,
        *,
        to_email: str,
        full_name: str,
        token: str,
        expire_hours: int,
    ) -> bool: ...


class DisabledAuthMailTransport:
    """AUTH_MAIL_ENABLED=false veya yapılandırma eksikliğinde güvenli no-op adaptör."""

    def send_password_reset(
        self,
        *,
        to_email: str,
        full_name: str,
        token: str,
        expire_minutes: int,
    ) -> bool:
        logger.info(
            "AUTH_MAIL_ENABLED=false; şifre sıfırlama e-postası dışa gönderilmedi (süre=%d dk).",
            expire_minutes,
        )
        return False

    def send_email_verification(
        self,
        *,
        to_email: str,
        full_name: str,
        token: str,
        expire_hours: int,
    ) -> bool:
        logger.info(
            "AUTH_MAIL_ENABLED=false; e-posta doğrulama iletisi dışa gönderilmedi (süre=%d saat).",
            expire_hours,
        )
        return False


class SmtpAuthMailTransport:
    """TLS/STARTTLS destekli işlemsel hesap güvenliği e-posta adaptörü."""

    def __init__(
        self,
        *,
        host: str,
        port: int,
        username: str,
        password: str,
        mail_from: str,
        timeout_seconds: int = 15,
    ) -> None:
        self._host = host
        self._port = port
        self._username = username
        self._password = password
        self._mail_from = mail_from
        self._timeout = timeout_seconds

    def _send(self, *, to_email: str, subject: str, body: str) -> bool:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = self._mail_from
        msg["To"] = to_email
        msg.set_content(body)
        try:
            if self._port == 465:
                with smtplib.SMTP_SSL(self._host, self._port, timeout=self._timeout) as client:
                    if self._username:
                        client.login(self._username, self._password)
                    client.send_message(msg)
            else:
                with smtplib.SMTP(self._host, self._port, timeout=self._timeout) as client:
                    client.ehlo()
                    client.starttls()
                    client.ehlo()
                    if self._username:
                        client.login(self._username, self._password)
                    client.send_message(msg)
            return True
        except Exception as exc:
            logger.warning(
                "İşlemsel güvenlik e-postası gönderilemedi (%s: %s).",
                exc.__class__.__name__,
                mask_sensitive_text(str(exc)),
            )
            return False

    def send_password_reset(
        self,
        *,
        to_email: str,
        full_name: str,
        token: str,
        expire_minutes: int,
    ) -> bool:
        body = (
            f"Merhaba {full_name},\n\n"
            "Kamu Fırsat hesabınız için şifre sıfırlama talebi alındı.\n"
            f"Tek kullanımlık sıfırlama kodunuz: {token}\n\n"
            f"Bu kod {expire_minutes} dakika boyunca geçerlidir ve yalnızca bir kez kullanılabilir.\n"
            "Bu talebi siz oluşturmadıysanız bu e-postayı güvenle yoksayabilirsiniz.\n\n"
            "Kamu Fırsat — Bağımsız Kamu İlanı Bilgilendirme Uygulaması"
        )
        return self._send(
            to_email=to_email,
            subject="Kamu Fırsat — Şifre Sıfırlama Kodu",
            body=body,
        )

    def send_email_verification(
        self,
        *,
        to_email: str,
        full_name: str,
        token: str,
        expire_hours: int,
    ) -> bool:
        body = (
            f"Merhaba {full_name},\n\n"
            "Kamu Fırsat hesabınızın e-posta adresini doğrulamak için aşağıdaki kodu uygulamaya girin:\n"
            f"Doğrulama kodunuz: {token}\n\n"
            f"Bu kod {expire_hours} saat boyunca geçerlidir.\n\n"
            "Kamu Fırsat — Bağımsız Kamu İlanı Bilgilendirme Uygulaması"
        )
        return self._send(
            to_email=to_email,
            subject="Kamu Fırsat — E-posta Doğrulama Kodu",
            body=body,
        )


def build_auth_mail_transport(api_settings: ApiSettings) -> AuthMailTransport:
    """Yapılandırmaya göre Disabled veya SMTP işlemsel e-posta adaptörü döndürür."""
    if (
        api_settings.auth_mail_enabled
        and api_settings.auth_smtp_host
        and api_settings.auth_mail_from
    ):
        return SmtpAuthMailTransport(
            host=api_settings.auth_smtp_host,
            port=api_settings.auth_smtp_port,
            username=api_settings.auth_smtp_user,
            password=api_settings.auth_smtp_password,
            mail_from=api_settings.auth_mail_from,
        )
    return DisabledAuthMailTransport()
