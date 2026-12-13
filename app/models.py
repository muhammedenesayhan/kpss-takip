"""Veritabanı modelleri."""
from __future__ import annotations

import json
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def utcnow_naive() -> datetime:
    """Eski TIMESTAMP WITHOUT TIME ZONE kolonları için Python 3.12+ uyumlu naive UTC zamanı."""
    return datetime.now(timezone.utc).replace(tzinfo=None)

# Uygunluk durumları
ELIGIBLE = "eligible"        # Lise mezunu başvurabilir, özel şart yok/standart
ATTENTION = "attention"      # Lise mezunu başvurabilir ama özel şart(lar) var
UNCERTAIN = "uncertain"      # Personel ilanı; eğitim şartı otomatik doğrulanamadı
INELIGIBLE = "ineligible"    # Ön lisans/lisans zorunlu, P3/P93 vb.
NOT_JOB = "not_job"          # Personel alım ilanı değil

ELIGIBILITY_LABELS = {
    ELIGIBLE: "Uygun",
    ATTENTION: "Uygun – özel şart var",
    UNCERTAIN: "Manuel kontrol gerekli",
    INELIGIBLE: "Uygun değil",
    NOT_JOB: "Personel ilanı değil",
}

# İlan durumları
ST_ACTIVE = "aktif"
ST_UPCOMING = "başvuru başlamadı"
ST_EXPIRED = "süresi doldu"
ST_CANCELLED = "iptal edildi"
ST_REMOVED = "yayından kaldırıldı"
ST_UNKNOWN = "belirsiz"


class Listing(Base):
    __tablename__ = "listings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    uid: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    source: Mapped[str] = mapped_column(String(50), index=True)
    external_id: Mapped[str] = mapped_column(String(500))
    fingerprint: Mapped[str | None] = mapped_column(String(200), index=True)
    duplicate_of: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("listings.id", ondelete="SET NULL", name="fk_listings_duplicate_of_listings"),
        nullable=True,
        index=True,
    )

    institution: Mapped[str] = mapped_column(String(500), default="")
    title: Mapped[str] = mapped_column(Text, default="")
    positions_json: Mapped[str] = mapped_column(Text, default="[]")
    position_summary: Mapped[str] = mapped_column(Text, default="")
    total_count: Mapped[str] = mapped_column(String(100), default="")
    locations: Mapped[str] = mapped_column(Text, default="")
    education_req: Mapped[str] = mapped_column(Text, default="")
    kpss_type: Mapped[str] = mapped_column(String(100), default="")
    min_score: Mapped[str] = mapped_column(String(100), default="")
    kpss_required: Mapped[str] = mapped_column(String(20), default="unknown")  # yes/no/unknown
    age_req: Mapped[str] = mapped_column(Text, default="")
    special_conditions: Mapped[str] = mapped_column(Text, default="")
    application_method: Mapped[str] = mapped_column(Text, default="")
    official_url: Mapped[str] = mapped_column(Text, default="")
    apply_url: Mapped[str] = mapped_column(Text, default="")
    discovered_via: Mapped[str] = mapped_column(Text, default="")

    published_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    start_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    end_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)

    status: Mapped[str] = mapped_column(String(40), default=ST_UNKNOWN, index=True)
    eligibility: Mapped[str] = mapped_column(String(20), default=UNCERTAIN, index=True)
    eligibility_reasons: Mapped[str] = mapped_column(Text, default="")
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    verification_note: Mapped[str] = mapped_column(Text, default="")

    content_hash: Mapped[str] = mapped_column(String(64), default="")
    raw_text: Mapped[str] = mapped_column(Text, default="")

    first_seen_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_content_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    notified_new_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    reminder3_sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    reminder1_sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status_notified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # Aşama 3.2 — Geriye dönük uyumlu yapısal filtreleme & delta sync alanları
    provinces_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    kpss_codes_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    education_levels_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    min_score_numeric: Mapped[float | None] = mapped_column(Float, nullable=True, index=True)
    has_special_conditions: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)

    __table_args__ = (Index("ix_listing_elig_status", "eligibility", "status"),)

    @property
    def positions(self) -> list[dict]:
        try:
            return json.loads(self.positions_json or "[]")
        except Exception:
            return []

    @property
    def provinces(self) -> list[str]:
        try:
            return json.loads(self.provinces_json or "[]")
        except Exception:
            return []

    @property
    def kpss_codes(self) -> list[str]:
        try:
            return json.loads(self.kpss_codes_json or "[]")
        except Exception:
            return []

    @property
    def education_levels(self) -> list[str]:
        try:
            return json.loads(self.education_levels_json or "[]")
        except Exception:
            return []

    @property
    def eligibility_label(self) -> str:
        return ELIGIBILITY_LABELS.get(self.eligibility, self.eligibility)


class ProcessedDocument(Base):
    """İndirilip işlenmiş belge/sayfa (tekrar indirmeyi önler)."""
    __tablename__ = "processed_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    url: Mapped[str] = mapped_column(String(1000), unique=True, index=True)
    source: Mapped[str] = mapped_column(String(50))
    relevant: Mapped[bool] = mapped_column(Boolean, default=False)
    note: Mapped[str] = mapped_column(Text, default="")
    processed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)


class ScanRun(Base):
    __tablename__ = "scan_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    trigger: Mapped[str] = mapped_column(String(30), default="schedule")  # schedule/manual/catchup/cli
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="running")  # running/success/partial/failed
    found_count: Mapped[int] = mapped_column(Integer, default=0)
    new_count: Mapped[int] = mapped_column(Integer, default=0)
    new_eligible_count: Mapped[int] = mapped_column(Integer, default=0)
    error_count: Mapped[int] = mapped_column(Integer, default=0)
    email_sent: Mapped[bool] = mapped_column(Boolean, default=False)
    log: Mapped[str] = mapped_column(Text, default="")


class SourceStatus(Base):
    __tablename__ = "source_status"

    name: Mapped[str] = mapped_column(String(80), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(200), default="")
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_status: Mapped[str] = mapped_column(String(30), default="")  # ok/error/blocked/disabled
    last_error: Mapped[str] = mapped_column(Text, default="")
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0)
    items_last_run: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)


class EmailLog(Base):
    __tablename__ = "email_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sent_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)
    kind: Mapped[str] = mapped_column(String(30), default="daily")  # daily/test
    recipients: Mapped[str] = mapped_column(Text, default="")
    subject: Mapped[str] = mapped_column(Text, default="")
    success: Mapped[bool] = mapped_column(Boolean, default=False)
    error: Mapped[str] = mapped_column(Text, default="")
    counts_json: Mapped[str] = mapped_column(Text, default="{}")
    report_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)


# ---------------------------------------------------------------------------
# Aşama 2.2 — Kullanıcılar ve Sunucu Oturumları (Mevcut 5 tabloya dokunulmaz)
# ---------------------------------------------------------------------------

ROLE_USER = "user"
ROLE_ADMIN = "admin"
ALLOWED_ROLES = (ROLE_USER, ROLE_ADMIN)
ALLOWED_KPSS_SCORE_TYPES = ("P94", "P93", "P3", "NONE")

REVOKE_REASON_LOGOUT = "logout"
REVOKE_REASON_LOGOUT_ALL = "logout_all"
REVOKE_REASON_ROTATED = "rotated"
REVOKE_REASON_REUSE_DETECTED = "reuse_detected"
REVOKE_REASON_PASSWORD_CHANGED = "password_changed"
REVOKE_REASON_USER_DEACTIVATED = "user_deactivated"
REVOKE_REASON_EXPIRED = "expired"


class User(Base):
    """Kamu Fırsat uygulama kullanıcısı."""

    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    role: Mapped[str] = mapped_column(String(30), index=True, nullable=False, default=ROLE_USER)

    kpss_score_type: Mapped[str | None] = mapped_column(String(10), nullable=True)
    kpss_score: Mapped[Decimal | None] = mapped_column(Numeric(precision=5, scale=2), nullable=True)
    preferred_city: Mapped[str | None] = mapped_column(String(80), nullable=True)

    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    failed_login_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    sessions: Mapped[list[UserSession]] = relationship(
        "UserSession",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    bookmarks: Mapped[list[UserBookmark]] = relationship(
        "UserBookmark",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    preferences: Mapped[UserPreference | None] = relationship(
        "UserPreference",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    devices: Mapped[list[Device]] = relationship(
        "Device",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    push_deliveries: Mapped[list[PushDelivery]] = relationship(
        "PushDelivery",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    action_tokens: Mapped[list[AuthActionToken]] = relationship(
        "AuthActionToken",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class UserSession(Base):
    """JWT refresh token ailesi ve oturum kaydı (yalnızca SHA-256 özeti saklanır)."""

    __tablename__ = "user_sessions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE", name="fk_user_sessions_user_id_users"),
        index=True,
        nullable=False,
    )
    jti: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    family_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), index=True, nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)

    is_revoked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    replaced_by_jti: Mapped[str | None] = mapped_column(String(64), nullable=True)
    revoked_reason: Mapped[str | None] = mapped_column(String(40), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(512), nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)

    __table_args__ = (
        Index("ix_user_sessions_user_active", "user_id", "is_revoked"),
        Index("ix_user_sessions_family_active", "family_id", "is_revoked"),
    )

    user: Mapped[User] = relationship("User", back_populates="sessions")


class SecurityAuditLog(Base):
    """Kritik güvenlik olayları için kalıcı ve gizli bilgiden arındırılmış denetim kaydı."""

    __tablename__ = "security_audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    event_type: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    actor_user_id: Mapped[str | None] = mapped_column(String(36), index=True, nullable=True)
    target_user_id: Mapped[str | None] = mapped_column(String(36), index=True, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    detail_safe: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), index=True, nullable=False, default=_utcnow
    )


# ---------------------------------------------------------------------------
# Aşama 3.2 — Kullanıcı Favorileri (user_bookmarks) ve Tercihleri (user_preferences)
# ---------------------------------------------------------------------------


class UserBookmark(Base):
    """Kullanıcının kaydettiği / favorilediği kamu ilanları."""

    __tablename__ = "user_bookmarks"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE", name="fk_user_bookmarks_user_id_users"),
        index=True,
        nullable=False,
    )
    listing_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("listings.id", ondelete="CASCADE", name="fk_user_bookmarks_listing_id_listings"),
        index=True,
        nullable=False,
    )
    note: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    __table_args__ = (
        UniqueConstraint("user_id", "listing_id", name="uq_user_bookmarks_user_listing"),
    )

    user: Mapped[User] = relationship("User", back_populates="bookmarks")
    listing: Mapped[Listing] = relationship("Listing")


class UserPreference(Base):
    """Kullanıcının şehir, KPSS puan türü ve bildirim filtre tercihleri."""

    __tablename__ = "user_preferences"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE", name="fk_user_preferences_user_id_users"),
        primary_key=True,
        nullable=False,
    )
    cities_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    kpss_types_json: Mapped[str] = mapped_column(Text, nullable=False, default='["P94", "NONE"]')
    user_kpss_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    include_special_conditions: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_new_listings: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_deadline_3d: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_deadline_1d: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    notify_cancellations: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    digest_hour: Mapped[int] = mapped_column(Integer, nullable=False, default=9)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="Europe/Istanbul")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    user: Mapped[User] = relationship("User", back_populates="preferences")


# ---------------------------------------------------------------------------
# Aşama 4.1 — Android Cihazları (devices) ve Push Teslimatları (push_deliveries)
# ---------------------------------------------------------------------------

PUSH_EVENT_NEW_LISTING = "new_listing"
PUSH_EVENT_DAILY_DIGEST = "daily_digest"
PUSH_EVENT_DEADLINE_3D = "deadline_3d"
PUSH_EVENT_DEADLINE_1D = "deadline_1d"
PUSH_EVENT_CANCELLED = "cancelled"
ALLOWED_PUSH_EVENT_TYPES = (
    PUSH_EVENT_NEW_LISTING,
    PUSH_EVENT_DAILY_DIGEST,
    PUSH_EVENT_DEADLINE_3D,
    PUSH_EVENT_DEADLINE_1D,
    PUSH_EVENT_CANCELLED,
)

PUSH_STATUS_CLAIMED = "claimed"
PUSH_STATUS_SENT = "sent"
PUSH_STATUS_FAILED = "failed"
PUSH_STATUS_TOKEN_INVALID = "token_invalid"
ALLOWED_PUSH_STATUSES = (
    PUSH_STATUS_CLAIMED,
    PUSH_STATUS_SENT,
    PUSH_STATUS_FAILED,
    PUSH_STATUS_TOKEN_INVALID,
)


def build_push_dedup_key(
    device_id: uuid.UUID | str,
    listing_id: int | None,
    event_type: str,
    event_key: str,
) -> str:
    """listing_id NULL olsa dahi PG ve SQLite üzerinde %100 benzersiz teslimat anahtarı üretir."""
    return f"{device_id}:{listing_id or 0}:{event_type}:{event_key}"


class Device(Base):
    """Android istemcisinin kayıtlı cihaz ve FCM token bilgisi."""

    __tablename__ = "devices"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE", name="fk_devices_user_id_users"),
        index=True,
        nullable=False,
    )
    device_install_id: Mapped[str] = mapped_column(
        String(128), unique=True, index=True, nullable=False
    )
    fcm_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    fcm_token_hash: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    platform: Mapped[str] = mapped_column(String(20), nullable=False, default="android")
    app_version: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    os_version: Mapped[str] = mapped_column(String(40), nullable=False, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, index=True, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    __table_args__ = (Index("ix_devices_user_active", "user_id", "is_active"),)

    user: Mapped[User] = relationship("User", back_populates="devices")
    push_deliveries: Mapped[list[PushDelivery]] = relationship(
        "PushDelivery",
        back_populates="device",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class PushDelivery(Base):
    """Çift bildirim engelleme (UNIQUE dedup_key + event) ve uygulama içi bildirim geçmişi."""

    __tablename__ = "push_deliveries"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    device_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("devices.id", ondelete="CASCADE", name="fk_push_deliveries_device_id_devices"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE", name="fk_push_deliveries_user_id_users"),
        index=True,
        nullable=False,
    )
    listing_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("listings.id", ondelete="CASCADE", name="fk_push_deliveries_listing_id_listings"),
        index=True,
        nullable=True,
    )
    event_type: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    event_key: Mapped[str] = mapped_column(String(80), nullable=False)
    dedup_key: Mapped[str] = mapped_column(String(180), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    body: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    fcm_message_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(
        String(24), index=True, nullable=False, default=PUSH_STATUS_CLAIMED
    )
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    error: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    claimed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        UniqueConstraint(
            "device_id",
            "listing_id",
            "event_type",
            "event_key",
            name="uq_push_deliveries_event",
        ),
        Index("ix_push_deliveries_user_claimed", "user_id", "claimed_at"),
    )

    device: Mapped[Device] = relationship("Device", back_populates="push_deliveries")
    user: Mapped[User] = relationship("User", back_populates="push_deliveries")
    listing: Mapped[Listing | None] = relationship("Listing")


# ---------------------------------------------------------------------------
# Aşama 5.5 — Hesap Kurtarma ve E-posta Doğrulama Tokenları (auth_action_tokens)
# ---------------------------------------------------------------------------

AUTH_ACTION_PASSWORD_RESET = "password_reset"
AUTH_ACTION_EMAIL_VERIFY = "email_verify"
ALLOWED_AUTH_ACTION_PURPOSES = (
    AUTH_ACTION_PASSWORD_RESET,
    AUTH_ACTION_EMAIL_VERIFY,
)
REVOKE_REASON_PASSWORD_RESET = "password_reset"


class AuthActionToken(Base):
    """Şifre sıfırlama ve e-posta doğrulama için tek kullanımlık SHA-256 token kaydı.

    GÜVENLİK: Ham token/kod veritabanında ASLA düz metin saklanmaz; yalnızca
    SHA-256 özeti (token_hash) tutulur.
    """

    __tablename__ = "auth_action_tokens"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE", name="fk_auth_action_tokens_user_id_users"),
        index=True,
        nullable=False,
    )
    purpose: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), index=True, nullable=False
    )
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    request_ip: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    __table_args__ = (
        Index("ix_auth_action_tokens_user_purpose", "user_id", "purpose"),
    )

    user: Mapped[User] = relationship("User", back_populates="action_tokens")


# ---------------------------------------------------------------------------
# Aşama 5.7 — Hatalı İlan Bildirimleri (listing_reports)
# ---------------------------------------------------------------------------

REPORT_REASON_BROKEN_LINK = "broken_link"
REPORT_REASON_WRONG_DEADLINE = "wrong_deadline"
REPORT_REASON_WRONG_KPSS = "wrong_kpss"
REPORT_REASON_CANCELLED = "cancelled"
REPORT_REASON_OTHER = "other"
ALLOWED_REPORT_REASONS = (
    REPORT_REASON_BROKEN_LINK,
    REPORT_REASON_WRONG_DEADLINE,
    REPORT_REASON_WRONG_KPSS,
    REPORT_REASON_CANCELLED,
    REPORT_REASON_OTHER,
)

REPORT_STATUS_OPEN = "open"
REPORT_STATUS_REVIEWED = "reviewed"
REPORT_STATUS_RESOLVED = "resolved"
REPORT_STATUS_DISMISSED = "dismissed"
ALLOWED_REPORT_STATUSES = (
    REPORT_STATUS_OPEN,
    REPORT_STATUS_REVIEWED,
    REPORT_STATUS_RESOLVED,
    REPORT_STATUS_DISMISSED,
)
ADMIN_UPDATABLE_REPORT_STATUSES = (
    REPORT_STATUS_REVIEWED,
    REPORT_STATUS_RESOLVED,
    REPORT_STATUS_DISMISSED,
)


class ListingReport(Base):
    """Kullanıcıların hatalı/kırık/iptal edilmiş ilan bildirimleri.

    GÜVENLİK / KVKK: Ham istemci IP adresi veritabanında ASLA saklanmaz;
    yalnızca SHA-256 özeti (ip_hash) tutulur ve API yanıtlarında döndürülmez.
    """

    __tablename__ = "listing_reports"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    listing_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("listings.id", ondelete="CASCADE", name="fk_listing_reports_listing_id_listings"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL", name="fk_listing_reports_user_id_users"),
        index=True,
        nullable=True,
    )
    reason: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    note: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    ip_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24), index=True, nullable=False, default=REPORT_STATUS_OPEN
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), index=True, nullable=False, default=_utcnow
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    listing: Mapped[Listing] = relationship("Listing")
    user: Mapped[User | None] = relationship("User")
