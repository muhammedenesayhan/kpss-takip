"""API v1 ortak kimlik doğrulama bağımlılıkları (Bearer oturum doğrulaması)."""
from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import ApiSettings, get_api_settings
from app.core.database import get_db
from app.core.exceptions import UnauthorizedError
from app.models import User, UserSession
from app.services.auth_service import AuthService

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedContext:
    """Doğrulanmış kullanıcı ve aktif sunucu oturumu bilgisi."""

    user: User
    session: UserSession


def get_current_auth(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
    api_settings: ApiSettings = Depends(get_api_settings),
) -> AuthenticatedContext:
    """Authorization: Bearer <token> başlığını veritabanı SHA-256 oturumuyla doğrular."""
    if credentials is None or (credentials.scheme or "").lower() != "bearer":
        raise UnauthorizedError("Geçerli bir Bearer oturum anahtarı gereklidir.")

    service = AuthService(db, api_settings)
    user, session_obj = service.authenticate_token(credentials.credentials)
    return AuthenticatedContext(user=user, session=session_obj)
