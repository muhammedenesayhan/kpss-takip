"""Parola güvenliği (OWASP Argon2id), e-posta normalizasyonu ve sunucu oturum token'ları.

- Parolalar asla düz metin saklanmaz; OWASP uyumlu Argon2id ile hashlenir.
- Bilinmeyen e-posta denemelerinde zamanlama farkını (user enumeration) azaltmak
  için aynı parametrelerle sahte (dummy) Argon2id doğrulaması yapılır.
- Oturum token'ları kriptografik olarak güvenli rastgele (256-bit) üretilir ve
  veritabanında yalnızca SHA-256 özeti saklanır (JWT bu aşamada kullanılmaz).
"""
from __future__ import annotations

import hashlib
import secrets
from functools import lru_cache

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

SESSION_TOKEN_PREFIX = "kf_sess_"

PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128

# OWASP Argon2id parametreleri (64 MiB bellek, 3 yineleme, 4 paralellik)
_ARGON2_HASHER = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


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
    """256-bit kriptografik rastgele sunucu oturum token'ı üretir (JWT değildir)."""
    return f"{SESSION_TOKEN_PREFIX}{secrets.token_urlsafe(32)}"


def hash_session_token(raw_token: str) -> str:
    """Ham oturum token'ının veritabanında saklanacak SHA-256 özetini hesaplar."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
