"""Parola güvenliği (OWASP Argon2id), JWT access/refresh üretimi ve katı doğrulama.

- Parolalar asla düz metin saklanmaz; OWASP uyumlu Argon2id ile hashlenir.
- Bilinmeyen e-posta denemelerinde zamanlama farkını (user enumeration) azaltmak
  için aynı parametrelerle sahte (dummy) Argon2id doğrulaması yapılır.
- Access ve Refresh token'ları PyJWT ile imzalanır; alg='none' kesinlikle reddedilir.
- Refresh token'ları veritabanında düz metin değil yalnızca SHA-256 özetiyle saklanır.
"""
from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Any, Literal

import jwt
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import ALLOWED_JWT_ALGORITHMS

SESSION_TOKEN_PREFIX = "kf_sess_"

PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128

TOKEN_TYPE_ACCESS = "access"
TOKEN_TYPE_REFRESH = "refresh"

# OWASP Argon2id parametreleri (64 MiB bellek, 3 yineleme, 4 paralellik)
_ARGON2_HASHER = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


class TokenDecodeError(ValueError):
    """JWT geçersiz, süresi dolmuş, imzası bozuk veya yanlış türde."""


def normalize_email(email: str) -> str:
    """E-posta adresini boşluklardan arındırıp küçük harfe normalize eder."""
    return (email or "").strip().lower()


def validate_password_strength(password: str) -> str:
    """Güçlü parola politikasını doğrular; hata mesajında parolayı asla tekrarlamaz."""
    if not isinstance(password, str):
        raise ValueError("Parola metin biçiminde olmalıdır.")
    if "\x00" in password:
        raise ValueError("Parola geçersiz kontrol karakteri içeremez.")
    if len(password) < PASSWORD_MIN_LENGTH:
        raise ValueError(f"Parola en az {PASSWORD_MIN_LENGTH} karakter olmalıdır.")
    if len(password) > PASSWORD_MAX_LENGTH:
        raise ValueError(f"Parola en fazla {PASSWORD_MAX_LENGTH} karakter olabilir.")
    if not any(ch.isupper() for ch in password):
        raise ValueError("Parola en az bir büyük harf içermelidir.")
    if not any(ch.islower() for ch in password):
        raise ValueError("Parola en az bir küçük harf içermelidir.")
    if not any(ch.isdigit() for ch in password):
        raise ValueError("Parola en az bir rakam içermelidir.")
    return password


def hash_password(plain_password: str) -> str:
    """Parolayı OWASP Argon2id algoritmasıyla hashler."""
    return _ARGON2_HASHER.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Parolayı sabit zamanlı Argon2id karşılaştırmasıyla doğrular."""
    if not plain_password or not password_hash:
        return False
    try:
        return bool(_ARGON2_HASHER.verify(password_hash, plain_password))
    except (VerifyMismatchError, InvalidHashError, VerificationError):
        return False


def needs_rehash(password_hash: str) -> bool:
    """Mevcut hash güncel Argon2id parametrelerinin altındaysa True döndürür."""
    try:
        return bool(_ARGON2_HASHER.check_needs_rehash(password_hash))
    except Exception:
        return False


@lru_cache(maxsize=1)
def _get_dummy_password_hash() -> str:
    return _ARGON2_HASHER.hash("DummyTimingProtection!2026")


def verify_dummy_password(plain_password: str) -> None:
    """Bilinmeyen e-posta denemelerinde zamanlama farkını azaltmak için sahte doğrulama yapar."""
    verify_password(plain_password or "x", _get_dummy_password_hash())


def generate_session_token() -> str:
    """256-bit kriptografik rastgele yardımcı belirteç üretir."""
    return f"{SESSION_TOKEN_PREFIX}{secrets.token_urlsafe(32)}"


def hash_session_token(raw_token: str) -> str:
    """Ham token'ın veritabanında saklanacak SHA-256 özetini hesaplar."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_access_token(
    *,
    user_id: uuid.UUID,
    role: str,
    family_id: uuid.UUID,
    secret_key: str,
    algorithm: str,
    issuer: str,
    audience: str,
    expire_minutes: int,
    jti: str | None = None,
    now_utc: datetime | None = None,
) -> tuple[str, str, datetime]:
    """Kısa ömürlü imzalı JWT access token üretir."""
    if algorithm not in ALLOWED_JWT_ALGORITHMS:
        raise ValueError(f"Desteklenmeyen JWT algoritması: {algorithm}")

    now = now_utc or datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=expire_minutes)
    token_jti = jti or uuid.uuid4().hex
    payload = {
        "sub": str(user_id),
        "role": role,
        "sid": str(family_id),
        "jti": token_jti,
        "type": TOKEN_TYPE_ACCESS,
        "iat": int(now.timestamp()),
        "nbf": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "iss": issuer,
        "aud": audience,
    }
    encoded = jwt.encode(payload, secret_key, algorithm=algorithm)
    return encoded, token_jti, expires_at


def create_refresh_token(
    *,
    user_id: uuid.UUID,
    family_id: uuid.UUID,
    secret_key: str,
    algorithm: str,
    issuer: str,
    audience: str,
    expire_days: int,
    jti: str | None = None,
    now_utc: datetime | None = None,
) -> tuple[str, str, datetime]:
    """Döndürülebilir (rotation destekli) imzalı JWT refresh token üretir."""
    if algorithm not in ALLOWED_JWT_ALGORITHMS:
        raise ValueError(f"Desteklenmeyen JWT algoritması: {algorithm}")

    now = now_utc or datetime.now(timezone.utc)
    expires_at = now + timedelta(days=expire_days)
    token_jti = jti or uuid.uuid4().hex
    payload = {
        "sub": str(user_id),
        "sid": str(family_id),
        "jti": token_jti,
        "type": TOKEN_TYPE_REFRESH,
        "iat": int(now.timestamp()),
        "nbf": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "iss": issuer,
        "aud": audience,
    }
    encoded = jwt.encode(payload, secret_key, algorithm=algorithm)
    return encoded, token_jti, expires_at


def decode_jwt_token(
    token: str,
    *,
    expected_type: Literal["access", "refresh"],
    secret_key: str,
    algorithm: str,
    issuer: str,
    audience: str,
) -> dict[str, Any]:
    """JWT imzasını, algoritmasını, süresini, iss/aud ve type alanlarını katı biçimde doğrular.

    - alg='none' veya izinli olmayan algoritmalar kesinlikle reddedilir.
    - Refresh token'lar access token yerine asla kabul edilmez.
    """
    raw = (token or "").strip()
    if not raw or algorithm not in ALLOWED_JWT_ALGORITHMS:
        raise TokenDecodeError("Geçersiz veya eksik JWT.")

    try:
        header = jwt.get_unverified_header(raw)
    except jwt.InvalidTokenError as exc:
        raise TokenDecodeError("Token başlığı geçersiz.") from exc

    token_alg = str(header.get("alg") or "").upper()
    if token_alg == "NONE" or token_alg != algorithm:
        raise TokenDecodeError("Token algoritması geçersiz veya desteklenmiyor.")

    required_claims = ["sub", "sid", "jti", "type", "iat", "nbf", "exp", "iss", "aud"]
    if expected_type == TOKEN_TYPE_ACCESS:
        required_claims.append("role")

    try:
        payload = jwt.decode(
            raw,
            secret_key,
            algorithms=[algorithm],
            issuer=issuer,
            audience=audience,
            options={
                "require": required_claims,
                "verify_signature": True,
                "verify_exp": True,
                "verify_nbf": True,
                "verify_iat": True,
                "verify_iss": True,
                "verify_aud": True,
            },
        )
    except jwt.ExpiredSignatureError as exc:
        raise TokenDecodeError("Oturum anahtarının süresi dolmuş.") from exc
    except jwt.InvalidTokenError as exc:
        raise TokenDecodeError("Geçersiz oturum anahtarı.") from exc

    if payload.get("type") != expected_type:
        raise TokenDecodeError("Token türü bu işlem için geçersiz.")

    return payload
