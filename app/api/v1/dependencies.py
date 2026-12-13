"""API v1 kimlik doğrulama, RBAC ve nesne düzeyi (IDOR/BOLA) yetkilendirme bağımlılıkları."""
from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import ApiSettings, get_api_settings
from app.core.database import get_db
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.models import ROLE_ADMIN, User, UserSession
from app.services.auth_service import AuthService

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthenticatedContext:
    """Doğrulanmış kullanıcı ve aktif JWT oturum ailesi bilgisi."""

    user: User
    session: UserSession


def get_current_auth(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
    api_settings: ApiSettings = Depends(get_api_settings),
) -> AuthenticatedContext:
    """Authorization: Bearer <access_jwt> başlığını ve oturum ailesini doğrular."""
    if credentials is None or (credentials.scheme or "").lower() != "bearer":
        raise UnauthorizedError("Geçerli bir Bearer erişim anahtarı gereklidir.")

    service = AuthService(db, api_settings)
    user, session_obj = service.authenticate_access_token(credentials.credentials)
    return AuthenticatedContext(user=user, session=session_obj)


def get_optional_auth(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
    api_settings: ApiSettings = Depends(get_api_settings),
) -> AuthenticatedContext | None:
    """Kamuya açık uçlarda opsiyonel Bearer doğrulaması.

    - Authorization başlığı hiç yoksa None döndürür.
    - Authorization başlığı gönderilmişse katı biçimde doğrular; geçersiz, süresi dolmuş
      veya iptal edilmiş token asla sessizce yok sayılmaz (401 Unauthorized).
    """
    raw_auth = (request.headers.get("authorization") or "").strip()
    if not raw_auth:
        return None

    if credentials is None or (credentials.scheme or "").lower() != "bearer" or not credentials.credentials:
        raise UnauthorizedError("Geçerli bir Bearer erişim anahtarı gereklidir.")

    service = AuthService(db, api_settings)
    user, session_obj = service.authenticate_access_token(credentials.credentials)
    return AuthenticatedContext(user=user, session=session_obj)


def require_roles(*allowed_roles: str) -> Callable[..., AuthenticatedContext]:
    """Belirtilen rollerden birine sahip kimliği doğrulanmış kullanıcı zorunlu kılar.

    - Kimlik doğrulaması yoksa 401 Unauthorized (get_current_auth üzerinden)
    - Giriş yapılmış ancak yetkisiz rolse 403 Forbidden döndürür.
    """
    allowed = frozenset(allowed_roles)

    def _role_guard(
        auth: AuthenticatedContext = Depends(get_current_auth),
    ) -> AuthenticatedContext:
        if auth.user.role not in allowed:
            raise ForbiddenError("Bu işlem için yeterli yetkiniz bulunmamaktadır.")
        return auth

    return _role_guard


def ensure_resource_owner_or_admin(
    auth: AuthenticatedContext,
    owner_user_id: uuid.UUID,
    *,
    allow_admin: bool = True,
    message: str = "Bu kaynağa erişim yetkiniz bulunmamaktadır.",
) -> None:
    """IDOR/BOLA koruması: kaynak sahibi veya (izin verildiyse) admin değilse 403 fırlatır."""
    if auth.user.id == owner_user_id:
        return
    if allow_admin and auth.user.role == ROLE_ADMIN:
        return
    raise ForbiddenError(message)


require_admin = require_roles(ROLE_ADMIN)
