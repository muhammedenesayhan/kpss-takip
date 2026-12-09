"""Veri şemaları paketi.

Mevcut tarama sisteminin geriye dönük uyumluluğu için RawListing ve RawPosition
doğrudan paket kökünden dışa aktarılır (from app.schemas import RawListing, RawPosition).
"""
from __future__ import annotations

from .auth import LoginRequest, LoginResponse, LogoutResponse, RegisterRequest, RegisterResponse
from .common import ApiEndpointsSummary, ApiRootResponse, ErrorDetail, ErrorResponse
from .health import (
    ApiV1HealthResponse,
    DatabaseHealthResponse,
    DatabaseStatusDetail,
    HealthResponse,
)
from .scraping import RawListing, RawPosition
from .user import (
    KpssScoreType,
    PasswordChangeRequest,
    PasswordChangeResponse,
    UserProfileUpdateRequest,
    UserPublicResponse,
)

__all__ = [
    "ApiEndpointsSummary",
    "ApiRootResponse",
    "ApiV1HealthResponse",
    "DatabaseHealthResponse",
    "DatabaseStatusDetail",
    "ErrorDetail",
    "ErrorResponse",
    "HealthResponse",
    "KpssScoreType",
    "LoginRequest",
    "LoginResponse",
    "LogoutResponse",
    "PasswordChangeRequest",
    "PasswordChangeResponse",
    "RawListing",
    "RawPosition",
    "RegisterRequest",
    "RegisterResponse",
    "UserProfileUpdateRequest",
    "UserPublicResponse",
]
