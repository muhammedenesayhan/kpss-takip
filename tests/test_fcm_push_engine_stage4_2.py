"""Aşama 4.2 — FCM v1 Push Motoru, Tercih Eşleştirme, Atomik Claim-Before-Send ve Retry Testleri.

Kapsam:
1. Tercih eşleştirme: 81 il + TÜRKİYE GENELİ, KPSS türü, taban puan (max_min_score),
   include_special_conditions=False, ineligible/not_job/duplicate dışlama, notify_* bayrakları,
   Android channel_id ve deep link data (tüm değerler str) doğrulaması.
2. Claim-before-send & idempotency: aynı new_listing ve daily_digest (listing_id=NULL)
   2 kez tetiklendiğinde 2. turda 0 FCM çağrısı ve skipped_duplicate sayacı (SQLite + PG16).
3. GERÇEK POSTGRESQL 16 ÇOKLU WORKER ÇİFT BİLDİRİM ENGELLEME:
   2 ayrı iş parçacığı + 2 ayrı PG16 bağlantısı (threading.Barrier ile tam eşzamanlı) aynı
   ilan + günlük özet için çalıştırıldığında toplam YALNIZCA 1'er FCM çağrısı.
4. Geçersiz token temizliği: UNREGISTERED / INVALID_ARGUMENT / SENDER_ID_MISMATCH yanıtında
   retry yapılmadan status="token_invalid", devices.is_active=False, fcm_token=None,
   fcm_token_hash=None ve sonraki taramada 0 gönderim (SQLite + PG16).
5. Geçici hata retry/backoff: 2 transient_error + 3. denemede sent (attempt_count=3) ve tüm
   denemeler başarısızsa failed (attempt_count=max_retries, sıfır token/secret sızıntısı).
6. Pipeline entegrasyonu, ENABLE_FCM_NOTIFICATIONS=false varsayılan koruması,
   ENABLE_LEGACY_NOTIFICATIONS=false korunumu ve Firebase/FCM sır maskeleme.
"""
from __future__ import annotations

import base64
import json
import os
import threading
import uuid
from collections.abc import Sequence
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config as AlembicConfig
from sqlalchemy import select, text
from sqlalchemy.orm import sessionmaker

from app.config import FCM_DISABLED_CODE, FCM_NOT_CONFIGURED_CODE, get_settings
from app.core.config import clear_settings_cache, get_api_settings
from app.core.database import create_db_engine
from app.core.logging import mask_sensitive_text
from app.models import (
    ATTENTION,
    Device,
    ELIGIBLE,
    INELIGIBLE,
    Listing,
    NOT_JOB,
    PUSH_EVENT_CANCELLED,
    PUSH_EVENT_DAILY_DIGEST,
    PUSH_EVENT_DEADLINE_1D,
    PUSH_EVENT_DEADLINE_3D,
    PUSH_EVENT_NEW_LISTING,
    PUSH_STATUS_FAILED,
    PUSH_STATUS_SENT,
    PUSH_STATUS_TOKEN_INVALID,
    PushDelivery,
    ST_ACTIVE,
    ST_CANCELLED,
    User,
    UserPreference,
    utcnow_naive,
)
from app.notifications.fcm_client import (
    FcmMessage,
    FcmSendResult,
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
from app.notifications.fcm_service import FcmNotificationService
from app.notifications.matcher import build_push_candidates
from app.pipeline import run_full_scan
from app.scrapers.base import ScrapeOutcome
from app.schemas import RawListing

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ALEMBIC_INI = PROJECT_ROOT / "alembic.ini"


def _make_alembic_config(db_url: str) -> AlembicConfig:
    cfg = AlembicConfig(str(ALEMBIC_INI))
    cfg.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def _get_pg_test_url() -> str:
    url = os.getenv("TEST_POSTGRES_URL", "").strip()
    if not url:
        pytest.fail("TEST_POSTGRES_URL ortam değişkeni izole PostgreSQL 16 testleri için zorunludur.")
    return url


def _reset_pg_schema(pg_url: str) -> None:
    eng = create_db_engine(pg_url)
    try:
        with eng.begin() as conn:
            conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
            conn.execute(text("CREATE SCHEMA public"))
    finally:
        eng.dispose()


def _configure_env(monkeypatch: pytest.MonkeyPatch, db_url: str, **extra: str) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("RUN_SCHEDULER", "false")
    monkeypatch.setenv("CATCH_UP_MISSED_RUN", "false")
    monkeypatch.setenv("ENABLE_LEGACY_NOTIFICATIONS", "false")
    monkeypatch.setenv("ENABLE_FCM_NOTIFICATIONS", "false")
    monkeypatch.setenv("FIREBASE_CREDENTIALS_JSON", "")
    monkeypatch.setenv("FIREBASE_CREDENTIALS_FILE", "")
    monkeypatch.setenv("FCM_MAX_RETRIES", "3")
    monkeypatch.setenv("FCM_BATCH_SIZE", "500")
    for k, v in extra.items():
        monkeypatch.setenv(k, v)
    clear_settings_cache()


class _FakeFcmTransport:
    """Thread-safe, ağsız, senaryo tabanlı sahte FcmTransport."""

    def __init__(self, resolver=None) -> None:
        self._lock = threading.Lock()
        self.sent_messages: list[FcmMessage] = []
        self._resolver = resolver or self._default_ok
        self._counter = 0

    def _default_ok(self, msg: FcmMessage, call_index: int) -> FcmSendResult:
        return FcmSendResult(
            outcome=OUTCOME_SENT,
            fcm_message_id=f"projects/kamu-firsat/messages/mock-{call_index}",
        )

    def send_one(self, message: FcmMessage) -> FcmSendResult:
        with self._lock:
            self._counter += 1
            idx = self._counter
            self.sent_messages.append(message)
        return self._resolver(message, idx)

    def send_batch(self, messages: Sequence[FcmMessage]) -> list[FcmSendResult]:
        return [self.send_one(m) for m in messages]


def _make_user_and_device(
    session,
    *,
    email: str,
    install_id: str,
    fcm_token: str | None = "fcm_valid_token_0123456789abcdef",
    user_active: bool = True,
    device_active: bool = True,
    pref_kwargs: dict | None = None,
) -> tuple[User, Device]:
    user = User(
        email=email,
        password_hash="$argon2id$stub",
        full_name="Test Aday",
        role="user",
        is_active=user_active,
        is_verified=True,
    )
    session.add(user)
    session.flush()

    dev = Device(
        user_id=user.id,
        device_install_id=install_id,
        fcm_token=fcm_token,
        fcm_token_hash=("h" * 64) if fcm_token else None,
        platform="android",
        is_active=device_active,
    )
    session.add(dev)
    if pref_kwargs is not None:
        session.add(UserPreference(user_id=user.id, **pref_kwargs))
    session.flush()
    return user, dev


def _make_listing(
    session,
    *,
    uid: str,
    institution: str = "SAĞLIK BAKANLIĞI",
    title: str = "Ortaöğretim Destek Personeli Alımı",
    provinces: list[str] | None = None,
    kpss_codes: list[str] | None = None,
    min_score_numeric: float | None = 60.0,
    has_special_conditions: bool = False,
    eligibility: str = ELIGIBLE,
    status: str = ST_ACTIVE,
    duplicate_of: int | None = None,
    end_date: datetime | None = None,
) -> Listing:
    now_naive = utcnow_naive()
    provs = provinces if provinces is not None else ["Ankara"]
    codes = kpss_codes if kpss_codes is not None else ["P94"]
    lst = Listing(
        uid=uid,
        source="kariyerkapisi",
        external_id=f"ext-{uid}",
        duplicate_of=duplicate_of,
        institution=institution,
        title=title,
        locations=", ".join(provs),
        kpss_type="KPSS P94" if "P94" in codes else "KPSS Şartsız",
        min_score=str(min_score_numeric) if min_score_numeric is not None else "Belirtilmemiş",
        kpss_required="no" if codes == ["NONE"] else "yes",
        official_url=f"https://kariyerkapisi.gov.tr/{uid}",
        status=status,
        eligibility=eligibility,
        verified=True,
        first_seen_at=now_naive,
        last_seen_at=now_naive,
        end_date=end_date,
        provinces_json=json.dumps(provs, ensure_ascii=False),
        kpss_codes_json=json.dumps(codes, ensure_ascii=False),
        education_levels_json='["lise"]',
        min_score_numeric=min_score_numeric,
        has_special_conditions=has_special_conditions,
        updated_at=datetime.now(timezone.utc),
    )
    session.add(lst)
    session.flush()
    return lst


# ---------------------------------------------------------------------------
# 1. Tercih Eşleştirme, Kanal Eşlemesi, Deep Link ve Dışlama Testleri
# ---------------------------------------------------------------------------
def test_preference_matching_channels_deep_links_and_exclusions(tmp_path: Path):
    db_url = f"sqlite:///{(tmp_path / 'matcher_stage4_2.db').as_posix()}"
    command.upgrade(_make_alembic_config(db_url), "head")
    eng = create_db_engine(db_url)
    SessionLocal = sessionmaker(bind=eng, autoflush=False, autocommit=False, expire_on_commit=False)

    # Kanal eşlemesi ve FCM v1 data (tüm değerler str)
    assert resolve_android_channel_id(PUSH_EVENT_NEW_LISTING) == "new_listings"
    assert resolve_android_channel_id(PUSH_EVENT_DEADLINE_3D) == "deadline_urgent"
    assert resolve_android_channel_id(PUSH_EVENT_DEADLINE_1D) == "deadline_urgent"
    assert resolve_android_channel_id(PUSH_EVENT_DAILY_DIGEST) == "daily_digest"
    assert resolve_android_channel_id(PUSH_EVENT_CANCELLED) == "status_alerts"

    d_listing = build_fcm_data_payload(PUSH_EVENT_NEW_LISTING, listing_id=42)
    assert d_listing == {
        "type": "new_listing",
        "listing_id": "42",
        "screen": "detail",
        "deep_link": "kamufirsat://listing/42",
        "channel_id": "new_listings",
    }
    assert all(isinstance(v, str) for v in d_listing.values())

    d_digest = build_fcm_data_payload(PUSH_EVENT_DAILY_DIGEST, listing_id=None)
    assert d_digest == {
        "type": "daily_digest",
        "listing_id": "",
        "screen": "home",
        "deep_link": "kamufirsat://home",
        "channel_id": "daily_digest",
    }
    assert all(isinstance(v, str) for v in d_digest.values())

    try:
        with SessionLocal() as s:
            # Kullanıcı 1: Ankara, P94, puan=65.0, özel şart istemiyor, deadline_3d kapalı
            u1, dev1 = _make_user_and_device(
                s,
                email="pref-ankara@example.com",
                install_id="install-ankara-001",
                fcm_token="fcm_tok_u1_0123456789abcdef",
                pref_kwargs={
                    "cities_json": '["Ankara"]',
                    "kpss_types_json": '["P94"]',
                    "user_kpss_score": 65.0,
                    "include_special_conditions": False,
                    "notify_new_listings": True,
                    "notify_deadline_3d": False,
                    "notify_deadline_1d": True,
                    "notify_cancellations": True,
                    "timezone": "Europe/Istanbul",
                },
            )
            # Kullanıcı 2: Tercih satırı yok -> varsayılan (81 il, P94+NONE, tüm puanlar, özel şart dahil)
            u2, dev2 = _make_user_and_device(
                s,
                email="pref-default@example.com",
                install_id="install-default-002",
                fcm_token="fcm_tok_u2_0123456789abcdef",
                pref_kwargs=None,
            )
            # Pasif kullanıcı / pasif cihaz / tokensız cihaz -> ASLA aday üretilmez
            _make_user_and_device(
                s, email="inactive-u@example.com", install_id="install-inact-u", user_active=False
            )
            _make_user_and_device(
                s, email="inactive-d@example.com", install_id="install-inact-d", device_active=False
            )
            _make_user_and_device(
                s, email="notoken-d@example.com", install_id="install-notok-d", fcm_token=None
            )

            # İlanlar
            l_ankara_ok = _make_listing(
                s, uid="l-ankara-ok", provinces=["Ankara"], kpss_codes=["P94"], min_score_numeric=60.0
            )
            l_nationwide_none_score = _make_listing(
                s, uid="l-tr-geneli", provinces=["TÜRKİYE GENELİ"], kpss_codes=["P94"], min_score_numeric=None
            )
            l_izmir = _make_listing(
                s, uid="l-izmir", provinces=["İzmir"], kpss_codes=["P94"], min_score_numeric=60.0
            )
            l_high_score = _make_listing(
                s, uid="l-high-score", provinces=["Ankara"], kpss_codes=["P94"], min_score_numeric=80.0
            )
            l_nokpss = _make_listing(
                s, uid="l-nokpss", provinces=["Ankara"], kpss_codes=["NONE"], min_score_numeric=None
            )
            l_special = _make_listing(
                s,
                uid="l-special",
                provinces=["Ankara"],
                kpss_codes=["P94"],
                min_score_numeric=60.0,
                has_special_conditions=True,
                eligibility=ATTENTION,
            )
            l_ineligible = _make_listing(
                s, uid="l-p3-inelig", provinces=["Ankara"], kpss_codes=["P3"], eligibility=INELIGIBLE
            )
            l_not_job = _make_listing(
                s, uid="l-not-job", provinces=["Ankara"], kpss_codes=["P94"], eligibility=NOT_JOB
            )
            l_dup = _make_listing(
                s, uid="l-dup", provinces=["Ankara"], kpss_codes=["P94"], duplicate_of=l_ankara_ok.id
            )
            l_cancelled = _make_listing(
                s,
                uid="l-cancelled",
                provinces=["Ankara"],
                kpss_codes=["P94"],
                min_score_numeric=60.0,
                status=ST_CANCELLED,
            )
            s.commit()

            # UTC 21:30 -> Europe/Istanbul ertesi gün (2026-12-11 00:30)
            ref_utc = datetime(2026, 12, 10, 21, 30, tzinfo=timezone.utc)
            cands = build_push_candidates(
                s,
                new_listings=[
                    l_ankara_ok,
                    l_nationwide_none_score,
                    l_izmir,
                    l_high_score,
                    l_nokpss,
                    l_special,
                    l_ineligible,
                    l_not_job,
                    l_dup,
                ],
                deadline_3d_listings=[l_ankara_ok],
                deadline_1d_listings=[l_ankara_ok],
                cancelled_listings=[l_cancelled],
                include_daily_digest=True,
                now_utc=ref_utc,
            )

            # Pasif kullanıcı/cihaz veya ineligible/not_job/dup için 0 aday
            assert {c.user_id for c in cands} == {u1.id, u2.id}
            assert {l_ineligible.id, l_not_job.id, l_dup.id}.isdisjoint({c.listing_id for c in cands})

            # Kullanıcı 1 için eşleşen new_listing: sadece Ankara (60) + TÜRKİYE GENELİ (None)
            u1_new = {c.listing_id for c in cands if c.user_id == u1.id and c.event_type == PUSH_EVENT_NEW_LISTING}
            assert u1_new == {l_ankara_ok.id, l_nationwide_none_score.id}
            # notify_deadline_3d=False olduğu için deadline_3d yok; deadline_1d ve cancelled var
            assert not any(c.user_id == u1.id and c.event_type == PUSH_EVENT_DEADLINE_3D for c in cands)
            assert any(
                c.user_id == u1.id and c.event_type == PUSH_EVENT_DEADLINE_1D and c.channel_id == "deadline_urgent"
                for c in cands
            )
            assert any(
                c.user_id == u1.id and c.event_type == PUSH_EVENT_CANCELLED and c.channel_id == "status_alerts"
                for c in cands
            )

            # Kullanıcı 2 (varsayılan): tüm 6 uygun ana ilan eşleşir
            u2_new = {c.listing_id for c in cands if c.user_id == u2.id and c.event_type == PUSH_EVENT_NEW_LISTING}
            assert u2_new == {
                l_ankara_ok.id,
                l_nationwide_none_score.id,
                l_izmir.id,
                l_high_score.id,
                l_nokpss.id,
                l_special.id,
            }

            # daily_digest event_key Europe/Istanbul yerel tarihine göre 2026-12-11 ve listing_id=None
            digests = [c for c in cands if c.event_type == PUSH_EVENT_DAILY_DIGEST]
            assert len(digests) == 2
            for dg in digests:
                assert dg.listing_id is None
                assert dg.event_key == "2026-12-11"
                assert dg.channel_id == "daily_digest"
                assert dg.data["deep_link"] == "kamufirsat://home"
                assert dg.data["screen"] == "home"
                assert all(isinstance(v, str) for v in dg.data.values())
    finally:
        eng.dispose()


# ---------------------------------------------------------------------------
# 2. Claim-Before-Send & Idempotency (new_listing + daily_digest, SQLite + PG16)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("backend", ["sqlite", "postgres"])
def test_claim_before_send_idempotency_new_listing_and_daily_digest(
    backend: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    if backend == "sqlite":
        db_url = f"sqlite:///{(tmp_path / 'fcm_idem.db').as_posix()}"
    else:
        db_url = _get_pg_test_url()
        _reset_pg_schema(db_url)

    command.upgrade(_make_alembic_config(db_url), "head")
    _configure_env(monkeypatch, db_url, ENABLE_FCM_NOTIFICATIONS="true")
    eng = create_db_engine(db_url)
    SessionLocal = sessionmaker(bind=eng, autoflush=False, autocommit=False, expire_on_commit=False)
    transport = _FakeFcmTransport()

    try:
        with SessionLocal() as s:
            _make_user_and_device(s, email="idem@example.com", install_id="install-idem-001")
            lst = _make_listing(s, uid="idem-listing-1")
            s.commit()
            listing_obj = lst

        svc = FcmNotificationService(engine=eng, transport=transport, settings=get_settings(), sleep_fn=lambda _: None)
        ref_utc = datetime(2026, 12, 10, 6, 0, tzinfo=timezone.utc)

        # 1. Tur: hem new_listing hem daily_digest (listing_id=None) gönderilir
        r1 = svc.dispatch_scan_events(
            new_listings=[listing_obj],
            include_daily_digest=True,
            now_utc=ref_utc,
        )
        assert r1["status"] == "ok"
        assert r1["claimed"] == 2
        assert r1["sent"] == 2
        assert r1["skipped_duplicate"] == 0
        assert len(transport.sent_messages) == 2

        # 2. Tur: aynı olaylar tekrar tetiklenince 0 FCM çağrısı, 2 skipped_duplicate
        r2 = svc.dispatch_scan_events(
            new_listings=[listing_obj],
            include_daily_digest=True,
            now_utc=ref_utc,
        )
        assert r2["status"] == "ok"
        assert r2["claimed"] == 0
        assert r2["sent"] == 0
        assert r2["skipped_duplicate"] == 2
        assert len(transport.sent_messages) == 2  # artış yok!

        with SessionLocal() as s:
            deliveries = list(s.scalars(select(PushDelivery)).all())
            assert len(deliveries) == 2
            assert all(d.status == PUSH_STATUS_SENT for d in deliveries)
            assert all(d.fcm_message_id and d.sent_at is not None for d in deliveries)
    finally:
        eng.dispose()
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 3. GERÇEK POSTGRESQL 16 ÇOKLU WORKER EŞZAMANLI ÇİFT BİLDİRİM ENGELLEME TESTİ
# ---------------------------------------------------------------------------
def test_postgres_multi_worker_concurrent_dispatch_zero_duplicate_pushes(
    monkeypatch: pytest.MonkeyPatch,
):
    pg_url = _get_pg_test_url()
    _reset_pg_schema(pg_url)
    command.upgrade(_make_alembic_config(pg_url), "head")
    _configure_env(monkeypatch, pg_url, ENABLE_FCM_NOTIFICATIONS="true")

    eng_setup = create_db_engine(pg_url)
    eng_worker_1 = create_db_engine(pg_url)
    eng_worker_2 = create_db_engine(pg_url)
    shared_transport = _FakeFcmTransport()

    try:
        SessionSetup = sessionmaker(bind=eng_setup, autoflush=False, autocommit=False)
        with SessionSetup() as s:
            _make_user_and_device(
                s,
                email="pg-race@example.com",
                install_id="pg-race-install-001",
                fcm_token="fcm_pg_race_token_0123456789abcdef",
            )
            lst = _make_listing(s, uid="pg-race-listing-1")
            s.commit()
            listing_id = lst.id

        barrier = threading.Barrier(2)
        results: list[dict] = []
        errors: list[BaseException] = []
        res_lock = threading.Lock()
        ref_utc = datetime(2026, 12, 10, 6, 0, tzinfo=timezone.utc)
        cfg = get_settings()

        def _worker_run(worker_engine):
            try:
                SessionW = sessionmaker(bind=worker_engine, autoflush=False, autocommit=False)
                with SessionW() as ws:
                    w_listing = ws.get(Listing, listing_id)
                    assert w_listing is not None
                    # İki worker ayrı PG16 bağlantılarıyla aynı anda adayları hazırlayıp
                    # bariyerde buluşur ve tam eşzamanlı claim-before-send çalıştırır.
                    cands = build_push_candidates(
                        ws,
                        new_listings=[w_listing],
                        include_daily_digest=True,
                        now_utc=ref_utc,
                    )
                svc = FcmNotificationService(
                    engine=worker_engine,
                    transport=shared_transport,
                    settings=cfg,
                    sleep_fn=lambda _: None,
                )
                barrier.wait(timeout=10)
                out = svc.dispatch_candidates(cands, now_utc=ref_utc)
                with res_lock:
                    results.append(out)
            except BaseException as exc:  # pragma: no cover
                with res_lock:
                    errors.append(exc)

        t1 = threading.Thread(target=_worker_run, args=(eng_worker_1,))
        t2 = threading.Thread(target=_worker_run, args=(eng_worker_2,))
        t1.start()
        t2.start()
        t1.join(timeout=20)
        t2.join(timeout=20)

        assert not errors, f"Worker hatası: {errors!r}"
        assert len(results) == 2

        # 2 worker * 2 olay (new_listing + daily_digest) = 4 deneme -> toplam YALNIZCA 2 gönderim, 2 atlanan mükerrer!
        assert sum(r["sent"] for r in results) == 2
        assert sum(r["claimed"] for r in results) == 2
        assert sum(r["skipped_duplicate"] for r in results) == 2
        assert len(shared_transport.sent_messages) == 2
        sent_types = sorted(m.data["type"] for m in shared_transport.sent_messages)
        assert sent_types == [PUSH_EVENT_DAILY_DIGEST, PUSH_EVENT_NEW_LISTING]

        with SessionSetup() as s:
            rows = list(s.scalars(select(PushDelivery)).all())
            assert len(rows) == 2
            assert all(r.status == PUSH_STATUS_SENT for r in rows)
    finally:
        eng_worker_1.dispose()
        eng_worker_2.dispose()
        eng_setup.dispose()
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 4. Geçersiz FCM Token Otomatik Temizliği (SQLite + PostgreSQL 16)
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("backend", ["sqlite", "postgres"])
def test_invalid_fcm_token_disables_device_and_skips_future_sends(
    backend: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    if backend == "sqlite":
        db_url = f"sqlite:///{(tmp_path / 'fcm_invalid_tok.db').as_posix()}"
    else:
        db_url = _get_pg_test_url()
        _reset_pg_schema(db_url)

    command.upgrade(_make_alembic_config(db_url), "head")
    _configure_env(monkeypatch, db_url, ENABLE_FCM_NOTIFICATIONS="true", FCM_MAX_RETRIES="3")
    eng = create_db_engine(db_url)
    SessionLocal = sessionmaker(bind=eng, autoflush=False, autocommit=False, expire_on_commit=False)

    tok_unreg = "fcm_dead_token_unregistered_123456"
    tok_invalid = "fcm_dead_token_invalid_arg_123456"
    sleep_calls: list[float] = []

    def _resolver(msg: FcmMessage, _: int) -> FcmSendResult:
        if msg.token == tok_unreg:
            return FcmSendResult(
                outcome=OUTCOME_TOKEN_INVALID,
                error_code="UNREGISTERED",
                error_message="fcm_token_invalid",
            )
        return FcmSendResult(
            outcome=OUTCOME_TOKEN_INVALID,
            error_code="INVALID_ARGUMENT",
            error_message="fcm_token_invalid",
        )

    transport = _FakeFcmTransport(resolver=_resolver)

    try:
        with SessionLocal() as s:
            _, dev1 = _make_user_and_device(
                s, email="dead1@example.com", install_id="install-dead-001", fcm_token=tok_unreg
            )
            _, dev2 = _make_user_and_device(
                s, email="dead2@example.com", install_id="install-dead-002", fcm_token=tok_invalid
            )
            l1 = _make_listing(s, uid="dead-listing-1")
            l2 = _make_listing(s, uid="dead-listing-2")
            s.commit()
            d1_id, d2_id = dev1.id, dev2.id

        svc = FcmNotificationService(
            engine=eng,
            transport=transport,
            settings=get_settings(),
            sleep_fn=sleep_calls.append,
        )
        r1 = svc.dispatch_scan_events(new_listings=[l1])
        assert r1["status"] == "ok"
        assert r1["token_invalid"] == 2
        assert r1["disabled_devices"] == 2
        assert r1["sent"] == 0
        # Kalıcı token hatasında retry YAPILMAZ
        assert sleep_calls == []
        assert len(transport.sent_messages) == 2

        with SessionLocal() as s:
            for did in (d1_id, d2_id):
                dev = s.get(Device, did)
                assert dev is not None
                assert dev.is_active is False
                assert dev.fcm_token is None
                assert dev.fcm_token_hash is None

            pds = list(s.scalars(select(PushDelivery)).all())
            assert len(pds) == 2
            for pd in pds:
                assert pd.status == PUSH_STATUS_TOKEN_INVALID
                assert pd.attempt_count == 1
                assert pd.error == "fcm_token_invalid"
                assert tok_unreg not in pd.error
                assert tok_invalid not in pd.error

        # Sonraki taramada yeni ilan gelse bile pasife alınan cihazlara gönderim DENENMEZ
        r2 = svc.dispatch_scan_events(new_listings=[l2])
        assert r2["candidates"] == 0
        assert r2["sent"] == 0
        assert len(transport.sent_messages) == 2
    finally:
        eng.dispose()
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 5. Geçici Hata Retry / Üstel Backoff, Kalıcı Hata ve Sır Maskeleme
# ---------------------------------------------------------------------------
def test_transient_error_exponential_backoff_and_permanent_failure_masking(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_url = f"sqlite:///{(tmp_path / 'fcm_retry.db').as_posix()}"
    command.upgrade(_make_alembic_config(db_url), "head")
    _configure_env(monkeypatch, db_url, ENABLE_FCM_NOTIFICATIONS="true", FCM_MAX_RETRIES="3")
    eng = create_db_engine(db_url)
    SessionLocal = sessionmaker(bind=eng, autoflush=False, autocommit=False, expire_on_commit=False)

    # İstisna sınıflandırma ve ham / Base64 service account ayrıştırma birim testleri
    assert classify_fcm_exception(TimeoutError("fcm timeout")).outcome == OUTCOME_TRANSIENT_ERROR
    assert classify_fcm_exception(RuntimeError("SENDER_ID_MISMATCH")).outcome == OUTCOME_TOKEN_INVALID
    assert classify_fcm_exception(RuntimeError("UNKNOWN_PERMANENT")).outcome == OUTCOME_PERMANENT_ERROR

    fake_sa = {
        "type": "service_account",
        "project_id": "kamu-firsat-test",
        "private_key_id": "keyid_secret_123456",
        "private_key": "-----BEGIN PRIVATE KEY-----\nMIIEvTESTSECRETKEY\n-----END PRIVATE KEY-----\n",
        "client_email": "fcm-bot@kamu-firsat-test.iam.gserviceaccount.com",
    }
    raw_sa_str = json.dumps(fake_sa)
    b64_sa_str = base64.b64encode(raw_sa_str.encode("utf-8")).decode("ascii")
    assert parse_firebase_service_account(raw_sa_str)["project_id"] == "kamu-firsat-test"
    assert parse_firebase_service_account(b64_sa_str)["project_id"] == "kamu-firsat-test"

    tok_recover = "fcm_retry_recover_token_1234567890"
    tok_exhaust = "fcm_retry_exhaust_token_9876543210"
    tok_perm = "fcm_permanent_err_token_1112223334"

    attempts_by_token: dict[str, int] = {}
    sleep_delays: list[float] = []

    def _resolver(msg: FcmMessage, _: int) -> FcmSendResult:
        cnt = attempts_by_token.get(msg.token, 0) + 1
        attempts_by_token[msg.token] = cnt
        if msg.token == tok_recover:
            if cnt < 3:
                return FcmSendResult(
                    outcome=OUTCOME_TRANSIENT_ERROR,
                    error_code="UNAVAILABLE",
                    error_message="FCM geçici erişim hatası",
                )
            return FcmSendResult(outcome=OUTCOME_SENT, fcm_message_id="projects/kf/messages/recovered-3")
        if msg.token == tok_exhaust:
            # Ham token ve private_key içeren kasıtlı sızıntılı hata -> maskelenmeli!
            return FcmSendResult(
                outcome=OUTCOME_TRANSIENT_ERROR,
                error_code="QUOTA_EXCEEDED",
                error_message=(
                    f"QUOTA_EXCEEDED fcm_token={tok_exhaust} "
                    f"private_key={fake_sa['private_key']}"
                ),
            )
        return FcmSendResult(
            outcome=OUTCOME_PERMANENT_ERROR,
            error_code="PERMISSION_DENIED",
            error_message="FCM kalıcı yetki hatası",
        )

    transport = _FakeFcmTransport(resolver=_resolver)

    try:
        with SessionLocal() as s:
            _, dev_rec = _make_user_and_device(
                s, email="rec@example.com", install_id="install-rec-001", fcm_token=tok_recover
            )
            _, dev_exh = _make_user_and_device(
                s, email="exh@example.com", install_id="install-exh-002", fcm_token=tok_exhaust
            )
            _, dev_perm = _make_user_and_device(
                s, email="perm@example.com", install_id="install-perm-003", fcm_token=tok_perm
            )
            lst = _make_listing(s, uid="retry-listing-1")
            s.commit()
            id_rec, id_exh, id_perm = dev_rec.id, dev_exh.id, dev_perm.id

        svc = FcmNotificationService(
            engine=eng,
            transport=transport,
            settings=get_settings(),
            sleep_fn=sleep_delays.append,
            backoff_base_seconds=0.5,
        )
        res = svc.dispatch_scan_events(new_listings=[lst])
        assert res["status"] == "ok"
        assert res["sent"] == 1
        assert res["failed"] == 2
        assert res["token_invalid"] == 0

        # 2 geçici hata yaşayan 2 cihaz için [0.5, 1.0] üstel bekleme; kalıcı hata için 0 retry
        assert attempts_by_token[tok_recover] == 3
        assert attempts_by_token[tok_exhaust] == 3
        assert attempts_by_token[tok_perm] == 1
        assert sleep_delays == [0.5, 1.0, 0.5, 1.0]

        with SessionLocal() as s:
            pd_rec = s.scalars(select(PushDelivery).where(PushDelivery.device_id == id_rec)).one()
            assert pd_rec.status == PUSH_STATUS_SENT
            assert pd_rec.attempt_count == 3
            assert pd_rec.fcm_message_id == "projects/kf/messages/recovered-3"

            pd_exh = s.scalars(select(PushDelivery).where(PushDelivery.device_id == id_exh)).one()
            assert pd_exh.status == PUSH_STATUS_FAILED
            assert pd_exh.attempt_count == 3
            assert tok_exhaust not in pd_exh.error
            assert "MIIEvTESTSECRETKEY" not in pd_exh.error

            pd_perm = s.scalars(select(PushDelivery).where(PushDelivery.device_id == id_perm)).one()
            assert pd_perm.status == PUSH_STATUS_FAILED
            assert pd_perm.attempt_count == 1
    finally:
        eng.dispose()
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 6. Pipeline Entegrasyonu, Güvenli Varsayılanlar ve Sır Maskeleme
# ---------------------------------------------------------------------------
def test_pipeline_fcm_integration_disabled_default_and_secret_masking(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_url = f"sqlite:///{(tmp_path / 'pipeline_fcm.db').as_posix()}"
    command.upgrade(_make_alembic_config(db_url), "head")

    secret_sa_json = json.dumps(
        {
            "type": "service_account",
            "project_id": "kamu-firsat-prod",
            "private_key_id": "super_secret_pk_id_999",
            "private_key": "-----BEGIN PRIVATE KEY-----\nMIIEvSUPERSECRET999\n-----END PRIVATE KEY-----\n",
            "client_email": "fcm-prod@kamu-firsat-prod.iam.gserviceaccount.com",
        }
    )
    _configure_env(
        monkeypatch,
        db_url,
        ENABLE_FCM_NOTIFICATIONS="false",
        ENABLE_LEGACY_NOTIFICATIONS="false",
        FIREBASE_CREDENTIALS_JSON=secret_sa_json,
    )

    # repr() ve log maskeleme koruması
    assert "MIIEvSUPERSECRET999" not in repr(get_settings())
    assert "MIIEvSUPERSECRET999" not in repr(get_api_settings())
    masked_sa = mask_sensitive_text(f"err={secret_sa_json}")
    assert "MIIEvSUPERSECRET999" not in masked_sa
    assert "fcm-prod@kamu-firsat-prod.iam.gserviceaccount.com" not in masked_sa
    assert "super_secret_pk_id_999" not in masked_sa

    # ENABLE_FCM_NOTIFICATIONS=false -> build_fcm_transport fcm_disabled döner
    tr, reason = build_fcm_transport(get_settings())
    assert tr is None and reason == FCM_DISABLED_CODE

    eng = create_db_engine(db_url)
    SessionLocal = sessionmaker(bind=eng, autoflush=False, autocommit=False, expire_on_commit=False)
    spy_transport = _FakeFcmTransport()

    # Gerçek ağ tarayıcısı yerine tek bir temiz P94 ilanı döndüren sahte KariyerKapisiScraper
    today_tr = datetime.now(timezone.utc).date()

    def _fake_scrape(self, known_urls=None, first_run=False):
        return ScrapeOutcome(
            source_name="kariyerkapisi",
            display_name="Kariyer Kapısı",
            status="ok",
            listings=[
                RawListing(
                    source="kariyerkapisi",
                    external_id="pipe-fcm-001",
                    institution="ADALET BAKANLIĞI",
                    title="Ankara Sözleşmeli Büro Personeli Alımı",
                    official_url="https://kariyerkapisi.gov.tr/pipe-fcm-001",
                    published_date=today_tr,
                    end_date=datetime.combine(today_tr + timedelta(days=3), datetime.min.time()).replace(hour=17),
                    raw_text="Ortaöğretim mezunu. KPSS P94 en az 65 puan. Ankara.",
                )
            ],
        )

    monkeypatch.setattr("app.pipeline.KariyerKapisiScraper.scrape", _fake_scrape)

    try:
        with SessionLocal() as s:
            _make_user_and_device(
                s,
                email="pipe-user@example.com",
                install_id="install-pipe-001",
                fcm_token="fcm_pipeline_user_token_1234567890",
            )
            s.commit()

        # A) ENABLE_FCM_NOTIFICATIONS=false iken send_fcm=True olsa bile 0 FCM çağrısı
        res_off = run_full_scan(
            trigger="manual",
            send_email=True,
            send_telegram=True,
            send_fcm=True,
            fcm_transport=spy_transport,
            only_sources={"kariyerkapisi"},
            target_engine=eng,
        )
        assert res_off["status"] == "ok"
        assert res_off["fcm"]["status"] == FCM_DISABLED_CODE
        assert res_off["telegram"]["disabled"] is True
        assert res_off["email"]["disabled"] is True
        assert len(spy_transport.sent_messages) == 0

        # B) ENABLE_FCM_NOTIFICATIONS=true ama kimlik bilgisi yok -> çökmeden fcm_not_configured
        _configure_env(monkeypatch, db_url, ENABLE_FCM_NOTIFICATIONS="true")
        tr_missing, reason_missing = build_fcm_transport(get_settings())
        assert tr_missing is None and reason_missing == FCM_NOT_CONFIGURED_CODE

        # C) ENABLE_FCM_NOTIFICATIONS=true + enjekte transport ile pipeline FCM dağıtımı
        res_on_1 = run_full_scan(
            trigger="manual",
            send_email=False,
            send_telegram=False,
            send_fcm=True,
            include_fcm_daily_digest=True,
            fcm_transport=spy_transport,
            only_sources={"kariyerkapisi"},
            target_engine=eng,
        )
        assert res_on_1["status"] == "ok"
        assert res_on_1["fcm"]["status"] == "ok"
        # deadline_3d (+3 gün) + daily_digest gönderildi (new_listing önceki taramada eklendi)
        assert res_on_1["fcm"]["sent"] >= 1
        sent_after_first = len(spy_transport.sent_messages)

        # D) Aynı gün ikinci taramada claim-before-send sayesinde 0 yeni FCM gönderimi
        res_on_2 = run_full_scan(
            trigger="manual",
            send_email=False,
            send_telegram=False,
            send_fcm=True,
            include_fcm_daily_digest=True,
            fcm_transport=spy_transport,
            only_sources={"kariyerkapisi"},
            target_engine=eng,
        )
        assert res_on_2["status"] == "ok"
        assert res_on_2["fcm"]["sent"] == 0
        assert res_on_2["fcm"]["skipped_duplicate"] >= 1
        assert len(spy_transport.sent_messages) == sent_after_first
    finally:
        eng.dispose()
        clear_settings_cache()
