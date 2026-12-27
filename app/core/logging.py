"""Merkezi loglama altyapısı ve hassas bilgi maskeleme filtresi.

- Veritabanı parolaları, JWT token'ları (eyJ...), JWT_SECRET_KEY değerleri,
  Argon2 hash'leri, Bearer token'lar, oturum token'ları ve şifre parametreleri
  log kayıtlarına yazılmadan önce otomatik maskelenir.
- İstek bazlı request_id korelasyonu için ContextVar destekler.
"""
from __future__ import annotations

import json
import logging
import os
import re
from contextvars import ContextVar
from datetime import datetime, timezone

request_id_ctx: ContextVar[str] = ContextVar("request_id", default="-")

# Hassas kalıp maskeleme kuralları (parola/token/hash/JWT sızıntısını önler)
_MASK_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    # postgresql+psycopg://user:password@host veya postgres://user:password@host
    (re.compile(r"(postgres(?:ql)?(?:\+\w+)?://[^:\s/@]+:)([^@\s]+)(@)", re.IGNORECASE), r"\1***\3"),
    # redis://user:password@host, redis://:password@host veya rediss://...
    (re.compile(r"(rediss?://[^:\s/@]*:)([^@\s]+)(@)", re.IGNORECASE), r"\1***\3"),
    # Argon2id / Argon2i / Argon2d parola hash'leri
    (re.compile(r"\$argon2(?:id|i|d)\$[^\s'\",;]+", re.IGNORECASE), "***REDACTED_ARGON2_HASH***"),
    # JWT token'ları (imzalı veya alg=none 3 parçalı eyJ...)
    (re.compile(r"\beyJ[A-Za-z0-9_\-]{6,}\.[A-Za-z0-9_\-]{6,}\.[A-Za-z0-9_\-]*"), "***REDACTED_JWT***"),
    # Kamu Fırsat sunucu oturum token'ları
    (re.compile(r"\bkf_sess_[A-Za-z0-9_\-]{16,}\b"), "***REDACTED_SESSION_TOKEN***"),
    # Bearer <token> ve Basic <base64>
    (re.compile(r"(Bearer\s+)[A-Za-z0-9._\-+/=]+", re.IGNORECASE), r"\1***"),
    (re.compile(r"(Basic\s+)[A-Za-z0-9+/=]{4,}", re.IGNORECASE), r"\1***"),
    # PEM / Firebase Service Account private key blokları (çok satırlı veya tek satırlı \n)
    (
        re.compile(
            r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----",
            re.IGNORECASE,
        ),
        "***REDACTED_PRIVATE_KEY***",
    ),
    # JSON biçimli Firebase / FCM / gizli alanlar ("fcm_token", "private_key", "private_key_id", "client_email" vb.)
    (
        re.compile(
            r'("(?:private_key|private_key_id|client_email|fcm_token|firebase_credentials|firebase_service_account)"\s*:\s*")([^"]*)(")',
            re.IGNORECASE,
        ),
        r"\1***\3",
    ),
    # Telegram bot token biçimi (1234567890:AA...)
    (re.compile(r"\b\d{8,12}:[A-Za-z0-9_-]{20,}\b"), "***REDACTED_TOKEN***"),
    # password=..., secret=..., jwt_secret_key=..., refresh_token=..., fcm_token=..., private_key=..., client_email=..., token=...
    (
        re.compile(
            r"((?:password|passwd|password_hash|auth_smtp_password|jwt_secret_key|secret_key|secret|api[_-]?key|refresh_token|access_token|reset_token|verify_token|fcm_token|private_key_id|private_key|client_email|firebase_credentials_json|token)\s*[=:]\s*)([^\s,;'\"]+)",
            re.IGNORECASE,
        ),
        r"\1***",
    ),
)


def mask_sensitive_text(text: str) -> str:
    """Metin içindeki olası parola, DSN şifresi, JWT ve JWT_SECRET_KEY değerlerini maskeler."""
    if not text:
        return text
    masked = text
    env_jwt_secret = os.getenv("JWT_SECRET_KEY", "").strip()
    if len(env_jwt_secret) >= 16 and env_jwt_secret in masked:
        masked = masked.replace(env_jwt_secret, "***REDACTED_JWT_SECRET***")
    env_firebase_json = os.getenv("FIREBASE_CREDENTIALS_JSON", "").strip()
    if len(env_firebase_json) >= 16 and env_firebase_json in masked:
        masked = masked.replace(env_firebase_json, "***REDACTED_FIREBASE_CREDENTIALS***")
    env_auth_smtp_pw = os.getenv("AUTH_SMTP_PASSWORD", "").strip()
    if len(env_auth_smtp_pw) >= 6 and env_auth_smtp_pw in masked:
        masked = masked.replace(env_auth_smtp_pw, "***REDACTED_AUTH_SMTP_PASSWORD***")
    env_admin_pw = os.getenv("ADMIN_PASSWORD", "").strip()
    if len(env_admin_pw) >= 6 and env_admin_pw in masked:
        masked = masked.replace(env_admin_pw, "***REDACTED_ADMIN_PASSWORD***")
    for pattern, repl in _MASK_PATTERNS:
        masked = pattern.sub(repl, masked)
    return masked


class SecretMaskingFilter(logging.Filter):
    """Tüm log kayıtlarında gizli bilgileri maskeler ve request_id ekler."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_ctx.get("-")
        try:
            rendered = record.getMessage()
            masked = mask_sensitive_text(rendered)
            if masked != rendered:
                record.msg = masked
                record.args = ()
        except Exception:
            pass
        return True


class JsonLogFormatter(logging.Formatter):
    """Yapısal JSON log biçimlendiricisi (LOG_JSON=true için)."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "request_id": getattr(record, "request_id", "-"),
            "message": mask_sensitive_text(record.getMessage()),
        }
        if record.exc_info:
            payload["exception"] = mask_sensitive_text(self.formatException(record.exc_info))
        return json.dumps(payload, ensure_ascii=False)


class TextLogFormatter(logging.Formatter):
    """Okunabilir standart metin log biçimlendiricisi."""

    def __init__(self) -> None:
        super().__init__(
            fmt="%(asctime)s [%(levelname)s] [req=%(request_id)s] %(name)s: %(message)s"
        )

    def format(self, record: logging.LogRecord) -> str:
        if not hasattr(record, "request_id"):
            record.request_id = request_id_ctx.get("-")
        return mask_sensitive_text(super().format(record))


def configure_logging(level: str = "INFO", *, json_format: bool = False) -> None:
    """Kök logger'ı yinelenen handler üretmeden merkezi olarak yapılandırır."""
    numeric_level = getattr(logging, (level or "INFO").upper(), logging.INFO)
    root = logging.getLogger()
    root.setLevel(numeric_level)

    formatter: logging.Formatter = JsonLogFormatter() if json_format else TextLogFormatter()

    existing_stream = next(
        (h for h in root.handlers if getattr(h, "_kamu_firsat_handler", False)),
        None,
    )
    if existing_stream is None:
        handler = logging.StreamHandler()
        handler._kamu_firsat_handler = True  # type: ignore[attr-defined]
        handler.addFilter(SecretMaskingFilter())
        handler.setFormatter(formatter)
        root.addHandler(handler)
    else:
        existing_stream.setFormatter(formatter)
        existing_stream.setLevel(numeric_level)
