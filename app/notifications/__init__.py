"""Kamu Fırsat Firebase Cloud Messaging (FCM v1) bildirim paketi."""
from __future__ import annotations

from .fcm_client import (
    ANDROID_CHANNEL_MAP,
    FcmMessage,
    FcmSendResult,
    FcmTransport,
    FirebaseAdminTransport,
    OUTCOME_PERMANENT_ERROR,
    OUTCOME_SENT,
    OUTCOME_TOKEN_INVALID,
    OUTCOME_TRANSIENT_ERROR,
    build_fcm_data_payload,
    build_fcm_transport,
    classify_fcm_exception,
    parse_firebase_service_account,
    resolve_android_channel_id,
)
from .fcm_service import FcmNotificationService
from .matcher import (
    EffectivePreference,
    PushCandidate,
    build_push_candidates,
    effective_preference_from_row,
    listing_matches_preference,
)

__all__ = [
    "ANDROID_CHANNEL_MAP",
    "EffectivePreference",
    "FcmMessage",
    "FcmNotificationService",
    "FcmSendResult",
    "FcmTransport",
    "FirebaseAdminTransport",
    "OUTCOME_PERMANENT_ERROR",
    "OUTCOME_SENT",
    "OUTCOME_TOKEN_INVALID",
    "OUTCOME_TRANSIENT_ERROR",
    "PushCandidate",
    "build_fcm_data_payload",
    "build_fcm_transport",
    "build_push_candidates",
    "classify_fcm_exception",
    "effective_preference_from_row",
    "listing_matches_preference",
    "parse_firebase_service_account",
    "resolve_android_channel_id",
]
