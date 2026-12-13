"""Veri şemaları paketi.

Mevcut tarama sisteminin geriye dönük uyumluluğu için RawListing ve RawPosition
doğrudan paket kökünden dışa aktarılır (from app.schemas import RawListing, RawPosition).
"""
from __future__ import annotations

from .admin import (
    AdminRoleUpdateRequest,
    AdminStatusUpdateRequest,
    AdminStatusUpdateResponse,
    AdminUserListResponse,
)
from .auth import (
    LoginRequest,
    LoginResponse,
    LogoutResponse,
    RefreshTokenRequest,
    RegisterRequest,
    RegisterResponse,
    SessionItemResponse,
    SessionListResponse,
)
from .bookmark import (
    BookmarkCreateRequest,
    BookmarkDeleteResponse,
    BookmarkItemResponse,
    BookmarkListResponse,
    BookmarkUpdateRequest,
)
from .common import ApiEndpointsSummary, ApiRootResponse, ErrorDetail, ErrorResponse
from .device import (
    DeviceDeleteResponse,
    DeviceFcmTokenUpdateRequest,
    DeviceListResponse,
    DevicePublicResponse,
    DeviceRegisterRequest,
)
from .health import (
    ApiV1HealthResponse,
    DatabaseHealthResponse,
    DatabaseStatusDetail,
    HealthResponse,
)
from .listing import (
    INDEPENDENT_APP_DISCLAIMER,
    ListingDetailResponse,
    ListingListResponse,
    ListingSummaryResponse,
    MetaCountsResponse,
    MetaLastScanResponse,
    MetaResponse,
    MetaSourcesSummaryResponse,
)
from .notification import NotificationItemResponse, NotificationListResponse
from .preference import UserPreferenceResponse, UserPreferenceUpdateRequest
from .scraping import RawListing, RawPosition
from .user import (
    AccountDeleteRequest,
    AccountDeleteResponse,
    KpssScoreType,
    PasswordChangeRequest,
    PasswordChangeResponse,
    UserProfileUpdateRequest,
    UserPublicResponse,
)

__all__ = [
    "AccountDeleteRequest",
    "AccountDeleteResponse",
    "AdminRoleUpdateRequest",
    "AdminStatusUpdateRequest",
    "AdminStatusUpdateResponse",
    "AdminUserListResponse",
    "ApiEndpointsSummary",
    "ApiRootResponse",
    "ApiV1HealthResponse",
    "BookmarkCreateRequest",
    "BookmarkDeleteResponse",
    "BookmarkItemResponse",
    "BookmarkListResponse",
    "BookmarkUpdateRequest",
    "DatabaseHealthResponse",
    "DatabaseStatusDetail",
    "DeviceDeleteResponse",
    "DeviceFcmTokenUpdateRequest",
    "DeviceListResponse",
    "DevicePublicResponse",
    "DeviceRegisterRequest",
    "ErrorDetail",
    "ErrorResponse",
    "HealthResponse",
    "INDEPENDENT_APP_DISCLAIMER",
    "KpssScoreType",
    "ListingDetailResponse",
    "ListingListResponse",
    "ListingSummaryResponse",
    "LoginRequest",
    "LoginResponse",
    "LogoutResponse",
    "MetaCountsResponse",
    "MetaLastScanResponse",
    "MetaResponse",
    "MetaSourcesSummaryResponse",
    "NotificationItemResponse",
    "NotificationListResponse",
    "PasswordChangeRequest",
    "PasswordChangeResponse",
    "RawListing",
    "RawPosition",
    "RefreshTokenRequest",
    "RegisterRequest",
    "RegisterResponse",
    "SessionItemResponse",
    "SessionListResponse",
    "UserPreferenceResponse",
    "UserPreferenceUpdateRequest",
    "UserProfileUpdateRequest",
    "UserPublicResponse",
]
