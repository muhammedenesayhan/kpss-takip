"""Atomik Claim-Before-Send Firebase Cloud Messaging (FCM v1) Push Bildirim Motoru.

Çift bildirimi veritabanı düzeyinde imkânsız kılan 4 aşamalı akış:
1. CLAIM: FCM ağ çağrısı yapmadan ÖNCE, ayrı atomik işlem/commit ile push_deliveries
   tablosuna status="claimed", dedup_key=..., attempt_count=1 satırını eklemeye çalışır
   (PostgreSQL ve SQLite'ta ON CONFLICT DO NOTHING + IntegrityError yakalama ile yarış güvenli).
2. ÇAKIŞMA = ATLA: Aynı dedup_key zaten başka bir worker veya önceki koşu tarafından
   alınmışsa KESİNLİKLE FCM gönderimi yapmadan atlar (skipped_duplicate += 1).
3. GÖNDERİM + SINIRLI RETRY: Yalnızca claim hakkını kazanan worker FCM gönderimi yapar.
   transient_error durumunda en fazla FCM_MAX_RETRIES kez üstel bekleme (enjekte edilebilir
   sleep_fn) ile dener; token_invalid ve permanent_error durumlarında retry YAPMAZ.
4. SONUÇLANDIRMA:
   - sent -> status="sent", fcm_message_id, sent_at, error=""
   - token_invalid -> status="token_invalid", error="fcm_token_invalid" VE
     devices.is_active=False, devices.fcm_token=None, devices.fcm_token_hash=None
   - failed / permanent_error -> status="failed", maskeli kısa error.
"""
from __future__ import annotations

import logging
import time
import uuid
from collections.abc import Callable, Sequence
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.config import (
    FCM_DISABLED_CODE,
    FCM_NOT_CONFIGURED_CODE,
    Settings,
    get_settings,
)
from app.core.config import ApiSettings
from app.core.logging import mask_sensitive_text
from app.core.database import get_db_engine
from app.models import (
    ATTENTION,
    Device,
    ELIGIBLE,
    Listing,
    PUSH_STATUS_CLAIMED,
    PUSH_STATUS_FAILED,
    PUSH_STATUS_SENT,
    PUSH_STATUS_TOKEN_INVALID,
    PushDelivery,
    ST_ACTIVE,
    ST_CANCELLED,
    ST_REMOVED,
    ST_UPCOMING,
)
from app.notifications.fcm_client import (
    FcmMessage,
    FcmSendResult,
    FcmTransport,
    OUTCOME_SENT,
    OUTCOME_TOKEN_INVALID,
    OUTCOME_TRANSIENT_ERROR,
    build_fcm_transport,
)
from app.notifications.matcher import PushCandidate, build_push_candidates

logger = logging.getLogger(__name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _candidate_to_fcm_message(candidate: PushCandidate) -> FcmMessage:
    return FcmMessage(
        token=candidate.fcm_token,
        title=candidate.title,
        body=candidate.body,
        data=dict(candidate.data),
        channel_id=candidate.channel_id,
    )


class FcmNotificationService:
    """Atomik claim-before-send, sınırlı retry/backoff ve otomatik token temizliği motoru."""

    def __init__(
        self,
        *,
        engine: Engine | None = None,
        session_factory: sessionmaker[Session] | None = None,
        transport: FcmTransport | None = None,
        settings: Settings | ApiSettings | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        backoff_base_seconds: float = 0.5,
    ) -> None:
        self._settings = settings or get_settings()
        if session_factory is not None:
            self._session_factory = session_factory
            self._engine = engine or session_factory.kw.get("bind")
        else:
            self._engine = engine or get_db_engine()
            self._session_factory = sessionmaker(
                bind=self._engine,
                autoflush=False,
                autocommit=False,
                expire_on_commit=False,
            )
        self._injected_transport = transport
        self._sleep = sleep_fn
        self._backoff_base = max(0.0, float(backoff_base_seconds))
        self._max_retries = max(1, min(int(getattr(self._settings, "fcm_max_retries", 3) or 3), 5))
        self._batch_size = max(1, min(int(getattr(self._settings, "fcm_batch_size", 500) or 500), 500))

    def _resolve_transport(self) -> tuple[FcmTransport | None, str | None]:
        if not getattr(self._settings, "enable_fcm_notifications", False):
            return None, FCM_DISABLED_CODE
        if self._injected_transport is not None:
            return self._injected_transport, None
        return build_fcm_transport(self._settings)

    def claim_delivery(self, candidate: PushCandidate, *, now_utc: datetime | None = None) -> uuid.UUID | None:
        """FCM'ye ağ çağrısı yapmadan ÖNCE atomik commit ile teslimat hakkını sahiplenir.

        Başka bir worker veya önceki koşu aynı dedup_key / event için kayıt açtıysa
        None döndürür (KESİNLİKLE FCM gönderilmez).
        """
        claimed_at = now_utc or _utcnow()
        delivery_id = uuid.uuid4()
        values = {
            "id": delivery_id,
            "device_id": candidate.device_id,
            "user_id": candidate.user_id,
            "listing_id": candidate.listing_id,
            "event_type": candidate.event_type,
            "event_key": candidate.event_key,
            "dedup_key": candidate.dedup_key,
            "title": candidate.title[:200],
            "body": candidate.body[:500],
            "fcm_message_id": None,
            "status": PUSH_STATUS_CLAIMED,
            "attempt_count": 1,
            "error": "",
            "claimed_at": claimed_at,
            "sent_at": None,
        }

        with self._session_factory() as session:
            dialect = session.bind.dialect.name if session.bind is not None else ""
            try:
                if dialect == "postgresql":
                    stmt = (
                        pg_insert(PushDelivery)
                        .values(**values)
                        .on_conflict_do_nothing()
                        .returning(PushDelivery.id)
                    )
                    inserted_id = session.execute(stmt).scalar_one_or_none()
                    session.commit()
                    return inserted_id

                if dialect == "sqlite":
                    stmt = (
                        sqlite_insert(PushDelivery)
                        .values(**values)
                        .on_conflict_do_nothing()
                        .returning(PushDelivery.id)
                    )
                    inserted_id = session.execute(stmt).scalar_one_or_none()
                    session.commit()
                    return inserted_id

                session.add(PushDelivery(**values))
                session.commit()
                return delivery_id
            except IntegrityError:
                session.rollback()
                return None

    def _finalize_delivery(
        self,
        delivery_id: uuid.UUID,
        device_id: uuid.UUID,
        result: FcmSendResult,
        attempt_count: int,
    ) -> bool:
        """Gönderim sonucunu push_deliveries tablosuna işler; token_invalid ise cihazı temizler.

        Returns:
            device_disabled (bool)
        """
        now = _utcnow()
        device_disabled = False

        with self._session_factory() as session:
            row = session.get(PushDelivery, delivery_id)
            if row is None:
                return False

            row.attempt_count = max(1, int(attempt_count))

            if result.outcome == OUTCOME_SENT:
                row.status = PUSH_STATUS_SENT
                row.fcm_message_id = (result.fcm_message_id or "")[:255] or None
                row.sent_at = now
                row.error = ""
            elif result.outcome == OUTCOME_TOKEN_INVALID:
                row.status = PUSH_STATUS_TOKEN_INVALID
                row.error = "fcm_token_invalid"
                res = session.execute(
                    update(Device)
                    .where(Device.id == device_id)
                    .values(
                        is_active=False,
                        fcm_token=None,
                        fcm_token_hash=None,
                        updated_at=now,
                    )
                )
                device_disabled = bool(res.rowcount and res.rowcount > 0)
            else:
                row.status = PUSH_STATUS_FAILED
                safe_err = mask_sensitive_text(
                    result.error_message or result.error_code or "fcm_send_failed"
                ).strip()[:255]
                row.error = safe_err or "fcm_send_failed"

            session.commit()

        return device_disabled

    def _retry_transient(
        self,
        transport: FcmTransport,
        message: FcmMessage,
        initial_result: FcmSendResult,
    ) -> tuple[FcmSendResult, int]:
        """Yalnızca transient_error için en fazla FCM_MAX_RETRIES kez üstel bekleme ile tekrar dener."""
        result = initial_result
        attempt = 1

        while result.outcome == OUTCOME_TRANSIENT_ERROR and attempt < self._max_retries:
            delay = self._backoff_base * (2 ** (attempt - 1))
            if delay > 0:
                self._sleep(delay)
            attempt += 1
            try:
                result = transport.send_one(message)
            except Exception as exc:
                from app.notifications.fcm_client import classify_fcm_exception

                result = classify_fcm_exception(exc)

        return result, attempt

    def dispatch_candidates(
        self,
        candidates: Sequence[PushCandidate],
        *,
        now_utc: datetime | None = None,
    ) -> dict[str, Any]:
        """Verilen push adaylarını atomik claim-before-send + 500'lük toplu gönderim ile işler."""
        transport, disabled_reason = self._resolve_transport()
        if transport is None:
            return {
                "status": disabled_reason or FCM_DISABLED_CODE,
                "candidates": len(candidates),
                "claimed": 0,
                "sent": 0,
                "skipped_duplicate": 0,
                "token_invalid": 0,
                "failed": 0,
                "disabled_devices": 0,
            }

        if not candidates:
            return {
                "status": "ok",
                "candidates": 0,
                "claimed": 0,
                "sent": 0,
                "skipped_duplicate": 0,
                "token_invalid": 0,
                "failed": 0,
                "disabled_devices": 0,
            }

        # 1) ATOMİK CLAIM (FCM çağrısından ÖNCE)
        claimed_items: list[tuple[uuid.UUID, PushCandidate]] = []
        skipped_duplicate = 0
        for cand in candidates:
            delivery_id = self.claim_delivery(cand, now_utc=now_utc)
            if delivery_id is None:
                skipped_duplicate += 1
                continue
            claimed_items.append((delivery_id, cand))

        sent_count = 0
        token_invalid_count = 0
        failed_count = 0
        disabled_devices = 0

        # 2) YALNIZCA CLAIM KAZANANLAR İÇİN TOPLU GÖNDERİM + SINIRLI RETRY + SONUÇLANDIRMA
        for start in range(0, len(claimed_items), self._batch_size):
            chunk = claimed_items[start : start + self._batch_size]
            messages = [_candidate_to_fcm_message(c) for _, c in chunk]

            try:
                initial_results = transport.send_batch(messages)
            except Exception as exc:
                from app.notifications.fcm_client import classify_fcm_exception

                err_res = classify_fcm_exception(exc)
                initial_results = [err_res for _ in chunk]

            for (delivery_id, cand), msg, init_res in zip(chunk, messages, initial_results):
                final_res, attempts = self._retry_transient(transport, msg, init_res)
                dev_disabled = self._finalize_delivery(
                    delivery_id=delivery_id,
                    device_id=cand.device_id,
                    result=final_res,
                    attempt_count=attempts,
                )
                if final_res.outcome == OUTCOME_SENT:
                    sent_count += 1
                elif final_res.outcome == OUTCOME_TOKEN_INVALID:
                    token_invalid_count += 1
                    if dev_disabled:
                        disabled_devices += 1
                else:
                    failed_count += 1

        logger.info(
            "FCM dağıtımı tamamlandı (candidates=%d, claimed=%d, sent=%d, skipped_dup=%d, token_invalid=%d, failed=%d).",
            len(candidates),
            len(claimed_items),
            sent_count,
            skipped_duplicate,
            token_invalid_count,
            failed_count,
        )
        return {
            "status": "ok",
            "candidates": len(candidates),
            "claimed": len(claimed_items),
            "sent": sent_count,
            "skipped_duplicate": skipped_duplicate,
            "token_invalid": token_invalid_count,
            "failed": failed_count,
            "disabled_devices": disabled_devices,
        }

    def dispatch_scan_events(
        self,
        *,
        new_listings: Sequence[Listing] = (),
        deadline_3d_listings: Sequence[Listing] = (),
        deadline_1d_listings: Sequence[Listing] = (),
        cancelled_listings: Sequence[Listing] = (),
        digest_listings: Sequence[Listing] | None = None,
        include_daily_digest: bool = False,
        now_utc: datetime | None = None,
    ) -> dict[str, Any]:
        """Tarama/olay ilanlarını kullanıcı tercihlerine göre eşleştirip güvenli biçimde gönderir."""
        transport, disabled_reason = self._resolve_transport()
        if transport is None:
            return {
                "status": disabled_reason or FCM_DISABLED_CODE,
                "candidates": 0,
                "claimed": 0,
                "sent": 0,
                "skipped_duplicate": 0,
                "token_invalid": 0,
                "failed": 0,
                "disabled_devices": 0,
            }

        with self._session_factory() as session:
            candidates = build_push_candidates(
                session,
                new_listings=new_listings,
                deadline_3d_listings=deadline_3d_listings,
                deadline_1d_listings=deadline_1d_listings,
                cancelled_listings=cancelled_listings,
                digest_listings=digest_listings,
                include_daily_digest=include_daily_digest,
                now_utc=now_utc,
            )

        return self.dispatch_candidates(candidates, now_utc=now_utc)

    def dispatch_from_database(
        self,
        *,
        new_listing_ids: Sequence[int] | None = None,
        include_daily_digest: bool = True,
        consolidate_per_device: bool | None = None,
        now_utc: datetime | None = None,
    ) -> dict[str, Any]:
        """Veritabanındaki güncel uygun ilanlardan yeni/yaklaşan/iptal/günlük özet push dağıtır."""
        transport, disabled_reason = self._resolve_transport()
        if transport is None:
            return {
                "status": disabled_reason or FCM_DISABLED_CODE,
                "candidates": 0,
                "claimed": 0,
                "sent": 0,
                "skipped_duplicate": 0,
                "token_invalid": 0,
                "failed": 0,
                "disabled_devices": 0,
            }

        ref_utc = now_utc or _utcnow()
        tz = getattr(self._settings, "tz", None)
        if tz is None:
            from zoneinfo import ZoneInfo

            tz = ZoneInfo("Europe/Istanbul")
        today_local = ref_utc.astimezone(tz).date()
        rem3_days = set(getattr(self._settings, "reminder_three_day", [2, 3]) or [2, 3])
        rem1_days = set(getattr(self._settings, "reminder_one_day", [0, 1]) or [0, 1])

        with self._session_factory() as session:
            master_eligible = list(
                session.scalars(
                    select(Listing).where(
                        Listing.duplicate_of.is_(None),
                        Listing.eligibility.in_([ELIGIBLE, ATTENTION]),
                    )
                ).all()
            )

            new_id_set = set(new_listing_ids) if new_listing_ids is not None else None
            recent_cutoff = ref_utc.replace(tzinfo=None) - timedelta(hours=24)

            new_listings: list[Listing] = []
            deadline_3d: list[Listing] = []
            deadline_1d: list[Listing] = []
            cancelled: list[Listing] = []
            active_pool: list[Listing] = []

            for lst in master_eligible:
                if lst.status in {ST_CANCELLED, ST_REMOVED}:
                    cancelled.append(lst)
                    continue

                if lst.status in {ST_ACTIVE, ST_UPCOMING}:
                    active_pool.append(lst)
                    if new_id_set is not None:
                        if lst.id in new_id_set:
                            new_listings.append(lst)
                    elif lst.first_seen_at is not None and lst.first_seen_at >= recent_cutoff:
                        new_listings.append(lst)

                    if lst.end_date is not None:
                        days_left = (lst.end_date.date() - today_local).days
                        if days_left in rem1_days:
                            deadline_1d.append(lst)
                        elif days_left in rem3_days:
                            deadline_3d.append(lst)

            use_consolidated = (
                bool(consolidate_per_device)
                if consolidate_per_device is not None
                else bool(getattr(self._settings, "fcm_consolidated_digest", True))
            )

            candidates = build_push_candidates(
                session,
                new_listings=new_listings,
                deadline_3d_listings=deadline_3d,
                deadline_1d_listings=deadline_1d,
                cancelled_listings=cancelled,
                digest_listings=active_pool,
                include_daily_digest=include_daily_digest,
                consolidate_per_device=use_consolidated,
                now_utc=ref_utc,
            )

        return self.dispatch_candidates(candidates, now_utc=ref_utc)
