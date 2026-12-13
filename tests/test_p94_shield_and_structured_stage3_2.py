"""Aşama 3.2 — Yapısal İlan Alanları, Favori/Tercih Şeması (Alembic 0005), Backfill ve P94 Regresyon Kalkanı Testleri.

Kapsam:
1. Alembic 0005 upgrade / check (0 fark) / downgrade -1 / re-upgrade (SQLite + İzole PostgreSQL 16).
2. user_bookmarks UNIQUE(user_id, listing_id) & ON DELETE CASCADE (user ve listing) ve
   user_preferences FK + ON DELETE CASCADE (SQLite + İzole PostgreSQL 16).
3. Eski (0001 şemalı) SQLite -> 0005 PostgreSQL 16 aktarım uyumluluğu.
4. İdempotent backfill ve mevcut eski sütunların/satırların korunması (SQLite + PostgreSQL 16).
5. _upsert_listing ile yeni ve güncellenen ilanlarda yapısal sütunların + updated_at'in otomatik dolumu.
6. Kapsamlı P94 + Lise regresyon kalkanı (P3, P93, A Grubu, 2547 akademik, ihale, sonuç duyurusu dışlama;
   saf P94, karma P3+P93+P94, KPSS'siz lise/İŞKUR, özel şartlı lise ilanları).
7. Sayısal taban puan çıkarımı (55, 60, 65,5, 70, 85, taban puansız, geçersiz aralık reddi) ve
   Türkçe karakterli 81 il + TÜRKİYE GENELİ normalizasyonu.
"""
from __future__ import annotations

import json
import os
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config as AlembicConfig
from sqlalchemy import func, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.classifier import classify_listing
from app.db import CORE_TABLES, create_db_engine
from app.models import (
    ATTENTION,
    ELIGIBLE,
    INELIGIBLE,
    NOT_JOB,
    ST_ACTIVE,
    Listing,
    User,
    UserBookmark,
    UserPreference,
    utcnow_naive,
)
from app.pipeline import _upsert_listing
from app.schemas import RawListing, RawPosition
from app.services.listing_enrichment import (
    TURKIYE_GENELI_LABEL,
    extract_min_score_numeric,
    extract_provinces_structured,
    extract_structured_fields,
    extract_structured_fields_from_listing,
)
from app.utils import PROVINCES_81
from scripts.backfill_listings_structured import run_backfill
from scripts.migrate_sqlite_to_pg import migrate_sqlite_to_postgres

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ALEMBIC_INI = PROJECT_ROOT / "alembic.ini"
REV_0004 = "0004_security_hardening_and_audit_logs"
REV_0005 = "0005_listings_structured_and_bookmarks"
NEW_LISTING_COLS = {
    "provinces_json",
    "kpss_codes_json",
    "education_levels_json",
    "min_score_numeric",
    "has_special_conditions",
    "updated_at",
}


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


def _insert_legacy_listing_sql(conn, dialect_name: str, *, uid: str, title: str, locations: str, kpss_type: str, min_score: str) -> None:
    now_param = datetime(2026, 12, 9, 9, 0, 0) if dialect_name == "postgresql" else "2026-12-09 09:00:00"
    conn.execute(
        text(
            "INSERT INTO listings (uid, source, external_id, institution, title, positions_json, "
            "position_summary, total_count, locations, education_req, kpss_type, min_score, "
            "kpss_required, age_req, special_conditions, application_method, official_url, "
            "apply_url, discovered_via, status, eligibility, eligibility_reasons, verified, "
            "verification_note, content_hash, raw_text, first_seen_at, last_seen_at) "
            "VALUES (:uid, 'kariyerkapisi', :ext, 'TEST BAKANLIĞI', :title, '[]', 'Memur', '5', "
            ":locs, 'Ortaöğretim mezunu', :kpss, :mscore, 'yes', '35 yaş', "
            "'Genel başvuru şartları', 'e-Devlet', 'https://kariyerkapisi.gov.tr/1', "
            "'https://kariyerkapisi.gov.tr/1', '', 'aktif', 'eligible', 'P94 uygun', :ver, "
            "'', 'h1', 'Ortaöğretim mezunu KPSS P94 en az 65,5 puan', :ts, :ts)"
        ),
        {
            "uid": uid,
            "ext": f"ext-{uid}",
            "title": title,
            "locs": locations,
            "kpss": kpss_type,
            "mscore": min_score,
            "ver": True,
            "ts": now_param,
        },
    )


# ---------------------------------------------------------------------------
# 1. Alembic 0005 upgrade / check / downgrade -1 / re-upgrade (SQLite + PG 16)
# ---------------------------------------------------------------------------
def test_alembic_0005_upgrade_check_downgrade_reupgrade_sqlite_and_postgres(tmp_path: Path):
    sqlite_url = f"sqlite:///{(tmp_path / 'alembic_0005.db').as_posix()}"
    pg_url = _get_pg_test_url()
    _reset_pg_schema(pg_url)

    for db_url in (sqlite_url, pg_url):
        cfg = _make_alembic_config(db_url)
        command.upgrade(cfg, REV_0004)

        eng = create_db_engine(db_url)
        try:
            uid_user = uuid.uuid4()
            now_dt = datetime.now(timezone.utc)
            now_param = now_dt if eng.dialect.name == "postgresql" else now_dt.isoformat()
            with eng.begin() as conn:
                conn.execute(
                    text(
                        "INSERT INTO users (id, email, password_hash, full_name, role, is_active, "
                        "is_verified, failed_login_attempts, created_at, updated_at) "
                        "VALUES (:id, 'pre0005@example.com', '$argon2id$stub', 'Önceki Kullanıcı', "
                        "'user', :act, :ver, 0, :ts, :ts)"
                    ),
                    {
                        "id": uid_user if eng.dialect.name == "postgresql" else uid_user.hex,
                        "act": True,
                        "ver": False,
                        "ts": now_param,
                    },
                )
                _insert_legacy_listing_sql(
                    conn,
                    eng.dialect.name,
                    uid="pre-0005-listing",
                    title="Şanlıurfa Destek Personeli",
                    locations="Şanlıurfa",
                    kpss_type="KPSS P94",
                    min_score="65,5",
                )

            # Upgrade -> 0005 (mevcut 0004 kayıtları korunmalı)
            command.upgrade(cfg, REV_0005)

            insp = inspect(eng)
            tables = set(insp.get_table_names())
            assert set(CORE_TABLES).issubset(tables)
            assert {"users", "user_sessions", "security_audit_logs", "user_bookmarks", "user_preferences"}.issubset(tables)
            listing_cols = {c["name"] for c in insp.get_columns("listings")}
            assert NEW_LISTING_COLS.issubset(listing_cols)

            with eng.connect() as conn:
                assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar() == REV_0005
                row = conn.execute(
                    text(
                        "SELECT provinces_json, kpss_codes_json, education_levels_json, "
                        "min_score_numeric, has_special_conditions, updated_at "
                        "FROM listings WHERE uid='pre-0005-listing'"
                    )
                ).first()
                assert row is not None
                assert row[0] == "[]"
                assert row[1] == "[]"
                assert row[2] == "[]"
                assert row[3] is None
                assert bool(row[4]) is False
                assert row[5] is None

            # Downgrade -1 -> 0004 (mevcut 5 tablo ve Aşama 2 tabloları/verileri korunmalı)
            command.downgrade(cfg, "-1")
            insp_down = inspect(eng)
            tables_down = set(insp_down.get_table_names())
            assert "user_bookmarks" not in tables_down
            assert "user_preferences" not in tables_down
            assert set(CORE_TABLES).issubset(tables_down)
            assert {"users", "user_sessions", "security_audit_logs"}.issubset(tables_down)
            listing_cols_down = {c["name"] for c in insp_down.get_columns("listings")}
            assert NEW_LISTING_COLS.isdisjoint(listing_cols_down)

            with eng.connect() as conn:
                assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar() == REV_0004
                assert conn.execute(text("SELECT COUNT(*) FROM listings WHERE uid='pre-0005-listing'")).scalar() == 1
                assert conn.execute(text("SELECT COUNT(*) FROM users WHERE email='pre0005@example.com'")).scalar() == 1

            # Re-upgrade -> 0005 ve ardından head + alembic check (0 fark)
            command.upgrade(cfg, REV_0005)
            with eng.connect() as conn:
                assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar() == REV_0005
            command.upgrade(cfg, "head")
            command.check(cfg)
        finally:
            eng.dispose()


# ---------------------------------------------------------------------------
# 2. user_bookmarks UNIQUE & CASCADE + user_preferences FK & CASCADE
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("backend", ["sqlite", "postgres"])
def test_bookmarks_unique_and_cascade_and_preferences_fk_sqlite_and_postgres(
    backend: str,
    tmp_path: Path,
):
    if backend == "sqlite":
        db_url = f"sqlite:///{(tmp_path / 'bookmarks_fk.db').as_posix()}"
    else:
        db_url = _get_pg_test_url()
        _reset_pg_schema(db_url)

    command.upgrade(_make_alembic_config(db_url), "head")
    eng = create_db_engine(db_url)

    try:
        with Session(eng) as s:
            u1 = User(
                email="favori.kullanici@example.com",
                password_hash="$argon2id$placeholder",
                full_name="Favori Test Kullanıcısı",
            )
            l1 = Listing(uid="bm-list-1", source="kariyerkapisi", external_id="bm1", institution="A", title="İlan 1")
            l2 = Listing(uid="bm-list-2", source="kariyerkapisi", external_id="bm2", institution="B", title="İlan 2")
            s.add_all([u1, l1, l2])
            s.commit()
            u1_id, l1_id, l2_id = u1.id, l1.id, l2.id

        # A) user_bookmarks UNIQUE(user_id, listing_id) kısıtı
        with Session(eng) as s:
            s.add(UserBookmark(user_id=u1_id, listing_id=l1_id, note="İlk favorim"))
            s.add(UserBookmark(user_id=u1_id, listing_id=l2_id, note="İkinci favorim"))
            s.commit()

        with Session(eng) as s:
            s.add(UserBookmark(user_id=u1_id, listing_id=l1_id, note="Mükerrer favori"))
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()

        # B) user_preferences FK ihlali reddi ve geçerli kayıt varsayılanları
        with Session(eng) as s:
            s.add(UserPreference(user_id=uuid.uuid4()))
            with pytest.raises(IntegrityError):
                s.commit()
            s.rollback()

        with Session(eng) as s:
            pref = UserPreference(user_id=u1_id, user_kpss_score=78.5)
            s.add(pref)
            s.commit()
            s.refresh(pref)
            assert json.loads(pref.kpss_types_json) == ["P94", "NONE"]
            assert pref.digest_hour == 9
            assert pref.timezone == "Europe/Istanbul"
            assert pref.include_special_conditions is True

        # C) Listing silinince ilgili user_bookmarks kaydı ON DELETE CASCADE ile silinmeli
        with eng.begin() as conn:
            conn.execute(text("DELETE FROM listings WHERE id = :lid"), {"lid": l1_id})

        with Session(eng) as s:
            remaining_bms = s.scalars(select(UserBookmark).where(UserBookmark.user_id == u1_id)).all()
            assert len(remaining_bms) == 1
            assert remaining_bms[0].listing_id == l2_id

        # D) User silinince kalan user_bookmarks ve user_preferences ON DELETE CASCADE ile silinmeli
        with eng.begin() as conn:
            conn.execute(
                text("DELETE FROM users WHERE id = :uid"),
                {"uid": u1_id if eng.dialect.name == "postgresql" else u1_id.hex},
            )

        with Session(eng) as s:
            assert (s.scalar(select(func.count(UserBookmark.id))) or 0) == 0
            assert (s.scalar(select(func.count(UserPreference.user_id))) or 0) == 0
    finally:
        eng.dispose()


# ---------------------------------------------------------------------------
# 3. Eski 0001 SQLite -> 0005 PostgreSQL 16 aktarım geriye dönük uyumluluğu
# ---------------------------------------------------------------------------
def test_legacy_sqlite_without_0005_columns_migrates_cleanly_to_pg_0005(tmp_path: Path):
    old_sqlite_path = tmp_path / "legacy_0001.db"
    old_sqlite_url = f"sqlite:///{old_sqlite_path.as_posix()}"
    command.upgrade(_make_alembic_config(old_sqlite_url), "0001_initial_baseline")

    sq_eng = create_db_engine(old_sqlite_url)
    try:
        with sq_eng.begin() as conn:
            _insert_legacy_listing_sql(
                conn,
                "sqlite",
                uid="legacy-sq-1",
                title="Iğdır ve Düzce Sözleşmeli Büro Personeli",
                locations="Iğdır, Düzce",
                kpss_type="KPSS P94",
                min_score="en az 70 puan",
            )
    finally:
        sq_eng.dispose()

    pg_url = _get_pg_test_url()
    _reset_pg_schema(pg_url)
    command.upgrade(_make_alembic_config(pg_url), "head")

    mig = migrate_sqlite_to_postgres(
        old_sqlite_path,
        pg_url=pg_url,
        backup_dir=tmp_path / "backups",
    )
    assert mig["verification"]["all_ok"] is True
    assert mig["table_stats"]["listings"]["inserted"] == 1

    # Aktarım sonrası backfill çalıştır -> yapısal alanlar kayıpsız dolmalı
    bf = run_backfill(database_url=pg_url)
    assert bf["total_rows"] == 1
    assert bf["updated_rows"] == 1

    pg_eng = create_db_engine(pg_url)
    try:
        with Session(pg_eng) as s:
            row = s.scalar(select(Listing).where(Listing.uid == "legacy-sq-1"))
            assert row is not None
            assert row.provinces == ["Iğdır", "Düzce"]
            assert row.kpss_codes == ["P94"]
            assert row.education_levels == ["lise"]
            assert row.min_score_numeric == 70.0
            assert row.has_special_conditions is False
            assert row.updated_at is not None
    finally:
        pg_eng.dispose()


# ---------------------------------------------------------------------------
# 4. Backfill idempotency ve mevcut sütunların/kayıtların korunması
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("backend", ["sqlite", "postgres"])
def test_backfill_idempotency_and_legacy_column_preservation(backend: str, tmp_path: Path):
    if backend == "sqlite":
        db_url = f"sqlite:///{(tmp_path / 'backfill_idem.db').as_posix()}"
    else:
        db_url = _get_pg_test_url()
        _reset_pg_schema(db_url)

    command.upgrade(_make_alembic_config(db_url), "head")
    eng = create_db_engine(db_url)

    try:
        with Session(eng) as s:
            s.add_all(
                [
                    Listing(
                        uid="bf-p94",
                        source="kariyerkapisi",
                        external_id="bf1",
                        institution="SAĞLIK BAKANLIĞI",
                        title="İstanbul ve Şanlıurfa Destek Personeli Alımı",
                        locations="İstanbul, Şanlıurfa",
                        education_req="Ortaöğretim mezunu",
                        kpss_type="KPSS P94",
                        min_score="en az 65,5 puan",
                        kpss_required="yes",
                        special_conditions="Genel başvuru şartları",
                        status=ST_ACTIVE,
                        eligibility=ELIGIBLE,
                        raw_text="KPSS P94 65,5 puan ile ortaöğretim mezunu destek personeli.",
                    ),
                    Listing(
                        uid="bf-nokpss",
                        source="iskur",
                        external_id="bf2",
                        institution="DEVLET SU İŞLERİ",
                        title="Türkiye Geneli Sürekli İşçi Alımı",
                        locations="Türkiye Geneli (Merkez / Taşra)",
                        education_req="Lise mezunu",
                        kpss_type="KPSS şartı aranmamaktadır",
                        min_score="KPSS şartı aranmamaktadır",
                        kpss_required="no",
                        special_conditions="B sınıfı sürücü belgesi şartı",
                        status=ST_ACTIVE,
                        eligibility=ATTENTION,
                        raw_text="Noter kurası ile lise mezunu sürekli işçi alımı.",
                    ),
                ]
            )
            s.commit()

        # Dry-run hiçbir satırı değiştirmemeli
        dry = run_backfill(engine=eng, dry_run=True)
        assert dry["total_rows"] == 2
        assert dry["updated_rows"] == 2
        with Session(eng) as s:
            assert s.scalar(select(Listing).where(Listing.uid == "bf-p94")).updated_at is None

        # 1. çalıştırma: 2 satır güncellenir, eski sütunlar bire bir korunur
        run1 = run_backfill(engine=eng)
        assert run1["total_rows"] == 2
        assert run1["updated_rows"] == 2
        assert run1["unchanged_rows"] == 0

        with Session(eng) as s:
            r1 = s.scalar(select(Listing).where(Listing.uid == "bf-p94"))
            r2 = s.scalar(select(Listing).where(Listing.uid == "bf-nokpss"))
            assert r1 is not None and r2 is not None
            assert r1.eligibility == ELIGIBLE and r1.locations == "İstanbul, Şanlıurfa"
            assert r1.provinces == ["İstanbul", "Şanlıurfa"]
            assert r1.kpss_codes == ["P94"]
            assert r1.education_levels == ["lise"]
            assert r1.min_score_numeric == 65.5
            assert r1.has_special_conditions is False
            assert r1.updated_at is not None

            assert r2.eligibility == ATTENTION and r2.kpss_required == "no"
            assert r2.provinces == [TURKIYE_GENELI_LABEL]
            assert r2.kpss_codes == ["NONE"]
            assert r2.education_levels == ["lise"]
            assert r2.min_score_numeric is None
            assert r2.has_special_conditions is True
            snap_r1_ts = r1.updated_at

        # 2. çalıştırma (idempotent): 0 satır değişir, satır sayısı aynı kalır
        run2 = run_backfill(engine=eng)
        assert run2["total_rows"] == 2
        assert run2["updated_rows"] == 0
        assert run2["unchanged_rows"] == 2

        with Session(eng) as s:
            assert (s.scalar(select(func.count(Listing.id))) or 0) == 2
            assert s.scalar(select(Listing).where(Listing.uid == "bf-p94")).updated_at == snap_r1_ts
    finally:
        eng.dispose()


# ---------------------------------------------------------------------------
# 5. _upsert_listing otomatik yapısal alan & updated_at doldurma testi
# ---------------------------------------------------------------------------
def test_upsert_listing_auto_populates_structured_fields_and_updated_at(tmp_path: Path):
    db_url = f"sqlite:///{(tmp_path / 'upsert_structured.db').as_posix()}"
    command.upgrade(_make_alembic_config(db_url), "head")
    eng = create_db_engine(db_url)
    now_local = datetime(2026, 12, 9, 9, 0)
    today = date(2026, 12, 9)

    try:
        with Session(eng) as s:
            raw = RawListing(
                source="kariyerkapisi",
                external_id="upsert-1",
                institution="ADALET BAKANLIĞI",
                title="Düzce ve Şanlıurfa Sözleşmeli Teknisyen Alımı",
                official_url="https://kariyerkapisi.gov.tr/IlanDetay?i=up1",
                published_date=today,
                end_date=datetime.combine(today + timedelta(days=5), datetime.min.time()).replace(hour=17),
                raw_text=(
                    "Meslek lisesi elektrik-elektronik bölümünden mezun olmak. "
                    "KPSS P94 puan türünden en az 60 puan almış olmak. Düzce ve Şanlıurfa illerinde."
                ),
            )
            cls = classify_listing(raw, now_local=now_local)
            row, is_new = _upsert_listing(s, raw, cls, utcnow_naive())
            s.commit()

            assert is_new is True
            assert row.eligibility == ATTENTION
            assert set(row.provinces) == {"Düzce", "Şanlıurfa"}
            assert row.kpss_codes == ["P94"]
            assert row.education_levels == ["lise"]
            assert row.min_score_numeric == 60.0
            assert row.has_special_conditions is True
            assert row.updated_at is not None

            # İçerik değişince yapısal sütunlar da otomatik güncellenmeli
            raw_updated = RawListing(
                source="kariyerkapisi",
                external_id="upsert-1",
                institution="ADALET BAKANLIĞI",
                title="Iğdır Sözleşmeli Destek Personeli Alımı",
                official_url="https://kariyerkapisi.gov.tr/IlanDetay?i=up1",
                published_date=today,
                end_date=datetime.combine(today + timedelta(days=5), datetime.min.time()).replace(hour=17),
                raw_text="Ortaöğretim kurumlarının herhangi bir alanından mezun olmak. KPSS P94 en az 55 puan. Iğdır ili.",
            )
            cls_upd = classify_listing(raw_updated, now_local=now_local)
            row2, is_new2 = _upsert_listing(s, raw_updated, cls_upd, utcnow_naive())
            s.commit()

            assert is_new2 is False
            assert row2.id == row.id
            assert row2.provinces == ["Iğdır"]
            assert row2.min_score_numeric == 55.0
            assert row2.has_special_conditions is False
    finally:
        eng.dispose()


# ---------------------------------------------------------------------------
# 6. P94 + Lise Regresyon Kalkanı (P1 — Yanlış eşleşme ve kaçırma koruması)
# ---------------------------------------------------------------------------
def test_p94_regression_shield_strict_exclusions_and_inclusions():
    now = datetime(2026, 12, 9, 9, 0)

    # 1) Saf P3 (Lisans) -> ASLA eligible/attention olmamalı
    raw_p3 = RawListing(
        source="resmigazete",
        external_id="shield-p3",
        institution="Hazine ve Maliye Bakanlığı",
        title="Sözleşmeli Mühendis ve Büro Personeli Alımı",
        official_url="https://www.resmigazete.gov.tr/p3",
        raw_text="Üniversitelerin 4 yıllık lisans programlarından mezun olmak. 2024 KPSS P3 puan türünden en az 70 puan.",
    )
    cls_p3 = classify_listing(raw_p3, now_local=now)
    assert cls_p3.eligibility == INELIGIBLE
    f_p3 = extract_structured_fields(
        title=raw_p3.title,
        raw_text=raw_p3.raw_text,
        kpss_type=cls_p3.kpss_type,
        education_req=cls_p3.education_req,
        eligibility=cls_p3.eligibility,
        eligibility_reasons="; ".join(cls_p3.reasons),
    )
    assert "P3" in f_p3.kpss_codes and "P94" not in f_p3.kpss_codes
    assert "lisans" in f_p3.education_levels and "lise" not in f_p3.education_levels

    # 2) Saf P93 (Ön Lisans) -> ASLA eligible/attention olmamalı
    raw_p93 = RawListing(
        source="kariyerkapisi",
        external_id="shield-p93",
        institution="Tarım ve Orman Bakanlığı",
        title="Sözleşmeli Tekniker Alımı",
        official_url="https://kariyerkapisi.gov.tr/p93",
        raw_text="Meslek yüksekokullarının ön lisans programlarından mezun olmak. KPSS P93 en az 65 puan.",
    )
    cls_p93 = classify_listing(raw_p93, now_local=now)
    assert cls_p93.eligibility == INELIGIBLE
    f_p93 = extract_structured_fields(
        title=raw_p93.title,
        raw_text=raw_p93.raw_text,
        kpss_type=cls_p93.kpss_type,
        education_req=cls_p93.education_req,
        eligibility=cls_p93.eligibility,
        eligibility_reasons="; ".join(cls_p93.reasons),
    )
    assert "P93" in f_p93.kpss_codes and "P94" not in f_p93.kpss_codes
    assert "onlisans" in f_p93.education_levels and "lise" not in f_p93.education_levels

    # 3) A Grubu (P1-P48), 2547 Akademik, İhale ve Sınav Sonuç Duyurusu -> ASLA eligible olmamalı
    non_eligible_cases = [
        RawListing(
            source="resmigazete",
            external_id="shield-pa",
            institution="Ticaret Bakanlığı",
            title="Ticaret Uzman Yardımcılığı Giriş Sınavı",
            official_url="https://www.resmigazete.gov.tr/pa",
            raw_text="İktisadi ve İdari Bilimler Fakültesi mezunu olmak, KPSS P35 puan türünden en az 80 puan.",
        ),
        RawListing(
            source="resmigazete",
            external_id="shield-2547",
            institution="Ege Üniversitesi",
            title="Öğretim Üyesi Alım İlanı",
            official_url="https://www.resmigazete.gov.tr/2547",
            raw_text="2547 sayılı Yükseköğretim Kanunu uyarınca Profesör, Doçent ve Doktor Öğretim Üyesi alınacaktır.",
        ),
        RawListing(
            source="generic",
            external_id="shield-tender",
            institution="Bursa Belediyesi",
            title="Hizmet Alımı İhalesi",
            official_url="https://bursa.bel.tr/ihale",
            raw_text="4734 sayılı Kamu İhale Kanunu 19 uncu maddesi açık ihale usulü ile EKAP üzerinden ihale edilecektir.",
        ),
        RawListing(
            source="generic",
            external_id="shield-result",
            institution="Sağlık Bakanlığı",
            title="Sözleşmeli Destek Personeli Yerleştirme Sonuçları ve Evrak Teslim Duyurusu",
            official_url="https://saglik.gov.tr/sonuc",
            raw_text="Asil ve yedek kazananlar listesi açıklanmıştır. Ortaöğretim KPSS P94 yerleştirme sonuçları.",
        ),
    ]
    for case in non_eligible_cases:
        c = classify_listing(case, now_local=now)
        assert c.eligibility in (INELIGIBLE, NOT_JOB), f"Yanlış uygunluk ({case.external_id}): {c.eligibility}"

    # 4) Saf P94 / Ortaöğretim lise ilanı -> ELIGIBLE + P94 + lise
    raw_p94 = RawListing(
        source="kariyerkapisi",
        external_id="shield-p94",
        institution="Gelir İdaresi Başkanlığı",
        title="Sözleşmeli Destek Personeli (Hizmetli) Alımı",
        official_url="https://kariyerkapisi.gov.tr/p94",
        raw_text="Ortaöğretim kurumlarının herhangi bir alanından mezun olmak. KPSS P94 en az 70 puan. Ankara.",
    )
    cls_p94 = classify_listing(raw_p94, now_local=now)
    assert cls_p94.eligibility == ELIGIBLE
    f_p94 = extract_structured_fields(
        locations=cls_p94.locations,
        title=raw_p94.title,
        institution=raw_p94.institution,
        raw_text=raw_p94.raw_text,
        education_req=cls_p94.education_req,
        kpss_type=cls_p94.kpss_type,
        min_score=cls_p94.min_score,
        kpss_required=cls_p94.kpss_required,
        special_conditions=cls_p94.special_conditions,
        eligibility=cls_p94.eligibility,
    )
    assert f_p94.kpss_codes == ["P94"]
    assert f_p94.education_levels == ["lise"]
    assert f_p94.min_score_numeric == 70.0
    assert f_p94.has_special_conditions is False

    # 5) Karma ilan (Lisans P3 + Ön Lisans P93 + Lise P94 birlikte) -> Lise kadrosu KAÇIRILMAMALI!
    raw_mixed = RawListing(
        source="kariyerkapisi",
        external_id="shield-mixed",
        institution="Çevre, Şehircilik ve İklim Değişikliği Bakanlığı",
        title="Sözleşmeli Personel Alım İlanı",
        official_url="https://kariyerkapisi.gov.tr/mixed",
        positions=[
            RawPosition(title="Mühendis", education="Mühendislik Fakültesi Lisans mezunu", kpss_type="KPSS P3", min_score="75"),
            RawPosition(title="Tekniker", education="Ön lisans MYO mezunu", kpss_type="KPSS P93", min_score="70"),
            RawPosition(title="Destek Personeli (Temizlik)", education="Ortaöğretim mezunu", kpss_type="KPSS P94", min_score="55", locations=["Ankara"]),
        ],
    )
    cls_mixed = classify_listing(raw_mixed, now_local=now)
    assert cls_mixed.eligibility in (ELIGIBLE, ATTENTION)
    assert len(cls_mixed.positions_data) == 1
    f_mixed = extract_structured_fields(
        locations=cls_mixed.locations,
        title=raw_mixed.title,
        institution=raw_mixed.institution,
        education_req=cls_mixed.education_req,
        kpss_type=cls_mixed.kpss_type,
        min_score=cls_mixed.min_score,
        kpss_required=cls_mixed.kpss_required,
        special_conditions=cls_mixed.special_conditions,
        eligibility=cls_mixed.eligibility,
        positions_data=cls_mixed.positions_data,
    )
    assert "P94" in f_mixed.kpss_codes and "P3" not in f_mixed.kpss_codes and "P93" not in f_mixed.kpss_codes
    assert f_mixed.education_levels == ["lise"]
    assert f_mixed.min_score_numeric == 55.0

    # 6) KPSS şartsız lise / İŞKUR sürekli işçi -> NONE + min_score_numeric=None
    raw_iskur = RawListing(
        source="iskur",
        external_id="shield-iskur",
        institution="Karayolları Genel Müdürlüğü",
        title="Sürekli İşçi Alımı (Lise Mezunu)",
        official_url="https://esube.iskur.gov.tr/1",
        kpss_required_hint="no",
        raw_text="Lise ve dengi okul mezunu. KPSS şartı aranmamaktadır. Noter kurası ile İstanbul iline alınacaktır.",
    )
    cls_iskur = classify_listing(raw_iskur, now_local=now)
    assert cls_iskur.eligibility in (ELIGIBLE, ATTENTION)
    f_iskur = extract_structured_fields(
        locations=cls_iskur.locations,
        title=raw_iskur.title,
        raw_text=raw_iskur.raw_text,
        education_req=cls_iskur.education_req,
        kpss_type=cls_iskur.kpss_type,
        min_score=cls_iskur.min_score,
        kpss_required=cls_iskur.kpss_required,
        special_conditions=cls_iskur.special_conditions,
        eligibility=cls_iskur.eligibility,
    )
    assert f_iskur.kpss_codes == ["NONE"]
    assert f_iskur.min_score_numeric is None
    assert f_iskur.education_levels == ["lise"]

    # 7) Özel şartlı lise ilanları (ehliyet, ÖGG, boy-kilo, meslek lisesi bölümü) -> ATTENTION + has_special_conditions=True
    special_texts = [
        "Ortaöğretim mezunu. KPSS P94 en az 60 puan. D sınıfı sürücü belgesi (ehliyet) şartı.",
        "Lise mezunu. KPSS P94 en az 65 puan. 5188 sayılı Kanun kapsamında silahlı özel güvenlik görevlisi kimlik kartı ve boy ve kilo şartı.",
        "Meslek lisesi elektrik-elektronik teknolojisi alanından mezun olmak. KPSS P94 en az 70 puan.",
    ]
    for idx, txt in enumerate(special_texts):
        r_sp = RawListing(
            source="kariyerkapisi",
            external_id=f"shield-sp-{idx}",
            institution="Kamu Kurumu",
            title="Sözleşmeli Personel Alımı",
            official_url=f"https://kariyerkapisi.gov.tr/sp{idx}",
            raw_text=txt,
        )
        c_sp = classify_listing(r_sp, now_local=now)
        assert c_sp.eligibility == ATTENTION
        f_sp = extract_structured_fields(
            education_req=c_sp.education_req,
            kpss_type=c_sp.kpss_type,
            min_score=c_sp.min_score,
            kpss_required=c_sp.kpss_required,
            special_conditions=c_sp.special_conditions,
            eligibility=c_sp.eligibility,
        )
        assert f_sp.has_special_conditions is True
        assert "P94" in f_sp.kpss_codes
        assert "lise" in f_sp.education_levels


# ---------------------------------------------------------------------------
# 7. Taban puan çıkarımı ve Türkçe karakterli 81 il normalizasyonu
# ---------------------------------------------------------------------------
def test_min_score_numeric_and_turkish_81_provinces_normalization():
    # Taban puan testleri (55, 60, 65,5, 70, 85, taban puansız, geçersiz aralık)
    assert extract_min_score_numeric(min_score="En az 55 puan", kpss_required="yes") == 55.0
    assert extract_min_score_numeric(min_score="60", kpss_required="yes") == 60.0
    assert extract_min_score_numeric(min_score="KPSS P94 2024 en az 65,5 puan", kpss_required="yes") == 65.5
    assert extract_min_score_numeric(min_score="70 / 85", kpss_required="yes") == 70.0
    assert extract_min_score_numeric(min_score="85.00 puan ve üzeri", kpss_required="yes") == 85.0
    assert extract_min_score_numeric(min_score="Taban puan şartı aranmamaktadır", kpss_required="yes") is None
    assert extract_min_score_numeric(min_score="İlanda belirtilmemiş", kpss_required="yes") is None
    assert extract_min_score_numeric(min_score="65", kpss_required="no") is None
    assert extract_min_score_numeric(min_score="en az 150 puan", kpss_required="yes") is None

    # Türkçe karakterli il normalizasyonu + Türkiye Geneli
    assert extract_provinces_structured(locations="ŞANLIURFA, IĞDIR, DÜZCE, İSTANBUL") == [
        "Şanlıurfa",
        "Iğdır",
        "Düzce",
        "İstanbul",
    ]
    assert extract_provinces_structured(locations="Türkiye Geneli (Merkez / Taşra)") == [TURKIYE_GENELI_LABEL]
    assert extract_provinces_structured(locations="", title="81 İlde Görevlendirilmek Üzere Personel Alımı") == [
        TURKIYE_GENELI_LABEL
    ]

    # Tüm 81 ilin eksiksiz ve bire bir normalize edilmesi
    assert len(PROVINCES_81) == 81
    for prov in PROVINCES_81:
        normalized = extract_provinces_structured(locations=prov)
        assert normalized == [prov], f"İl normalizasyonu başarısız: {prov} -> {normalized}"
