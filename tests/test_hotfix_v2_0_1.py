"""v2.0.1 Hotfix regresyon testleri:
- Tek akıllı konsolide FCM bildirimi (bildirim sürüsü engeli + 2. çağrıda 0 tekrar)
- Kurum adlarındaki Resmî Gazete ayrılma eki (-nden/-ndan) temizliği ve birleştirme
- Yeni doğrulanmış resmî logolar (sivas.edu.tr, artuklu.edu.tr, tccb.gov.tr)
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Sequence

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.orm import sessionmaker

from app.core.config import clear_settings_cache, get_settings
from app.core.security import hash_password
from app.db import create_db_engine
from app.models import (
    Device,
    ELIGIBLE,
    Listing,
    PUSH_EVENT_DAILY_DIGEST,
    PUSH_EVENT_NEW_LISTING,
    User,
    UserPreference,
)
from app.notifications.fcm_client import FcmMessage, FcmSendResult, OUTCOME_SENT
from app.notifications.fcm_service import FcmNotificationService
from app.notifications.matcher import build_push_candidates
from app.services.institution_service import (
    normalize_institution_name,
    resolve_institution_domain_and_logo,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _make_alembic_config(db_url: str) -> Config:
    cfg = Config(str(PROJECT_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


class _RecordingFcmTransport:
    def __init__(self) -> None:
        self.sent_messages: list[FcmMessage] = []

    def send_one(self, message: FcmMessage) -> FcmSendResult:
        self.sent_messages.append(message)
        return FcmSendResult(
            outcome=OUTCOME_SENT,
            fcm_message_id=f"projects/kamu-firsat/messages/hotfix-{len(self.sent_messages)}",
        )

    def send_batch(self, messages: Sequence[FcmMessage]) -> list[FcmSendResult]:
        return [self.send_one(m) for m in messages]


def test_consolidated_fcm_sends_single_smart_notification_for_many_events(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    """15 yeni TCDD ilanı + 16 son 3 gün uyarısı + günlük özet aynı sabah yalnızca 1 bildirim üretmeli."""
    db_url = f"sqlite:///{(tmp_path / 'hotfix_consolidated.db').as_posix()}"
    command.upgrade(_make_alembic_config(db_url), "head")

    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("ENABLE_FCM_NOTIFICATIONS", "true")
    monkeypatch.setenv("ENABLE_LEGACY_NOTIFICATIONS", "false")
    monkeypatch.setenv("FCM_CONSOLIDATED_DIGEST", "true")
    clear_settings_cache()

    eng = create_db_engine(db_url)
    SessionLocal = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    ref_utc = datetime(2026, 12, 16, 6, 35, tzinfo=timezone.utc)

    try:
        with SessionLocal() as s:
            user = User(
                email="tek-bildirim@example.com",
                password_hash=hash_password("StrongPass123!"),
                full_name="Tek Bildirim Kullanıcısı",
                role="user",
                is_active=True,
                is_verified=True,
            )
            s.add(user)
            s.flush()

            s.add(
                UserPreference(
                    user_id=user.id,
                    cities_json="[]",
                    kpss_types_json='["P94", "NONE"]',
                    user_kpss_score=None,
                    include_special_conditions=True,
                    notify_new_listings=True,
                    notify_deadline_3d=True,
                    notify_deadline_1d=True,
                    notify_cancellations=True,
                )
            )
            s.add(
                Device(
                    user_id=user.id,
                    device_install_id="hotfix-device-001",
                    fcm_token="fcm_hotfix_token_0123456789abcdef",
                    fcm_token_hash="a" * 64,
                    platform="android",
                    app_version="2.0.1",
                    is_active=True,
                )
            )

            # 15 adet yeni TCDD ilanı (aynı zamanda 2 gün sonra biten)
            new_listings: list[Listing] = []
            for idx in range(1, 16):
                lst = Listing(
                    uid=f"tcdd-hotfix-{idx}",
                    source="iskur",
                    external_id=f"ext-tcdd-{idx}",
                    title=f"TCDD Beden İşçisi #{idx}",
                    institution="TCDD İŞLETMESİ GENEL MÜDÜRLÜĞÜ",
                    status="aktif",
                    eligibility=ELIGIBLE,
                    kpss_required="no",
                    kpss_type="KPSS Şartsız",
                    kpss_codes_json='["NONE"]',
                    provinces_json='["TÜRKİYE GENELİ"]',
                    locations="TÜRKİYE GENELİ",
                    official_url=f"https://esube.iskur.gov.tr/ilan/{idx}",
                    verified=True,
                    first_seen_at=ref_utc - timedelta(minutes=20),
                    end_date=ref_utc + timedelta(days=2),
                )
                s.add(lst)
                new_listings.append(lst)

            # 1 adet HSK yaklaşan ilanı (yeni değil, son 3 gün içinde)
            hsk = Listing(
                uid="hsk-hotfix-1",
                source="kariyerkapisi",
                external_id="ext-hsk-1",
                title="HSK Destek Personeli Alımı",
                institution="HAKİMLER VE SAVCILAR KURULU BAŞKANLIĞI",
                status="aktif",
                eligibility=ELIGIBLE,
                kpss_required="yes",
                kpss_type="KPSS P94",
                kpss_codes_json='["P94"]',
                provinces_json='["Ankara"]',
                locations="Ankara",
                official_url="https://www.hsk.gov.tr/ilan/1",
                verified=True,
                first_seen_at=ref_utc - timedelta(days=5),
                end_date=ref_utc + timedelta(days=2),
            )
            s.add(hsk)
            s.commit()

        transport = _RecordingFcmTransport()
        svc = FcmNotificationService(
            engine=eng,
            transport=transport,
            settings=get_settings(),
            sleep_fn=lambda _: None,
        )

        # 1. Tarama dağıtımı -> 30+ olay yerine cihaz başına YALNIZCA 1 akıllı özet bildirim!
        res1 = svc.dispatch_from_database(
            include_daily_digest=True,
            now_utc=ref_utc,
        )
        assert res1["status"] == "ok"
        assert res1["candidates"] == 1
        assert res1["sent"] == 1
        assert len(transport.sent_messages) == 1

        msg = transport.sent_messages[0]
        assert "15 Yeni" in msg.title
        assert "16 Yaklaşan" in msg.title
        assert "TCDD" in msg.body
        assert msg.data["type"] == PUSH_EVENT_DAILY_DIGEST
        assert msg.data["deep_link"] == "kamufirsat://home"

        # 2. Aynı gün tekrar çağrılırsa -> 0 yeni gönderim, 1 skipped_duplicate!
        res2 = svc.dispatch_from_database(
            include_daily_digest=True,
            now_utc=ref_utc + timedelta(hours=1),
        )
        assert res2["status"] == "ok"
        assert res2["sent"] == 0
        assert res2["skipped_duplicate"] == 1
        assert len(transport.sent_messages) == 1
    finally:
        eng.dispose()
        clear_settings_cache()


def test_consolidated_fcm_single_new_listing_keeps_direct_deep_link(
    tmp_path: Path,
):
    """Yalnızca 1 tek yeni ilan varsa doğrudan ilan detay deep-link'i korunmalı."""
    db_url = f"sqlite:///{(tmp_path / 'hotfix_single.db').as_posix()}"
    command.upgrade(_make_alembic_config(db_url), "head")

    eng = create_db_engine(db_url)
    SessionLocal = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    ref_utc = datetime(2026, 12, 16, 6, 35, tzinfo=timezone.utc)

    try:
        with SessionLocal() as s:
            user = User(
                email="tek-ilan@example.com",
                password_hash=hash_password("StrongPass123!"),
                full_name="Tek İlan",
                role="user",
                is_active=True,
                is_verified=True,
            )
            s.add(user)
            s.flush()
            s.add(
                UserPreference(
                    user_id=user.id,
                    cities_json="[]",
                    kpss_types_json='["P94"]',
                    include_special_conditions=True,
                    notify_new_listings=True,
                    notify_deadline_3d=False,
                    notify_deadline_1d=False,
                    notify_cancellations=False,
                )
            )
            s.add(
                Device(
                    user_id=user.id,
                    device_install_id="hotfix-single-dev",
                    fcm_token="fcm_single_token_0123456789abcdef",
                    fcm_token_hash="b" * 64,
                    platform="android",
                    is_active=True,
                )
            )
            lst = Listing(
                uid="tek-yeni-ilan-1",
                source="kariyerkapisi",
                external_id="ext-tek-1",
                title="Sağlık Bakanlığı Büro Personeli",
                institution="SAĞLIK BAKANLIĞI",
                status="aktif",
                eligibility=ELIGIBLE,
                kpss_required="yes",
                kpss_type="KPSS P94",
                kpss_codes_json='["P94"]',
                provinces_json='["Ankara"]',
                locations="Ankara",
                official_url="https://www.saglik.gov.tr/ilan/1",
                verified=True,
                first_seen_at=ref_utc - timedelta(minutes=10),
                end_date=ref_utc + timedelta(days=10),
            )
            s.add(lst)
            s.commit()

            cands = build_push_candidates(
                s,
                new_listings=[lst],
                include_daily_digest=True,
                now_utc=ref_utc,
                consolidate_per_device=True,
            )
            assert len(cands) == 1
            assert cands[0].event_type == PUSH_EVENT_NEW_LISTING
            assert cands[0].listing_id == lst.id
    finally:
        eng.dispose()


def test_institution_ablative_normalization_and_verified_logos():
    """Resmî Gazete ayrılma ekleri (-nden/-ndan) temizlenmeli ve eksik kurumların logoları dönmeli."""
    assert (
        normalize_institution_name("Mardin Artuklu Üniversitesi Rektörlüğünden")
        == "Mardin Artuklu Üniversitesi Rektörlüğü"
    )
    assert (
        normalize_institution_name("Cumhurbaşkanlığı Siber Güvenlik Başkanlığından:")
        == "Cumhurbaşkanlığı Siber Güvenlik Başkanlığı"
    )
    assert (
        normalize_institution_name("ORMAN GENEL MÜDÜRLÜĞÜNDEN")
        == "ORMAN GENEL MÜDÜRLÜĞÜ"
    )

    for inst_name, expected_domain in (
        ("SİVAS BİLİM VE TEKNOLOJİ ÜNİVERSİTESİ", "sivas.edu.tr"),
        ("Mardin Artuklu Üniversitesi Rektörlüğünden", "artuklu.edu.tr"),
        ("Cumhurbaşkanlığı Siber Güvenlik Başkanlığından", "tccb.gov.tr"),
    ):
        domain, logo_url = resolve_institution_domain_and_logo(inst_name, [])
        assert domain == expected_domain
        assert logo_url.startswith("https://upload.wikimedia.org/")
        assert "s2/favicons" not in logo_url
