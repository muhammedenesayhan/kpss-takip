"""Aşama 1 veritabanı altyapısı testleri.

Kapsam:
- PostgreSQL bağlantı ve havuz testi
- SQLite bağlantı ve PRAGMA testi
- Eksik / SQLite DATABASE_URL üretimde fail-closed testi + create_all() engeli
- Alembic upgrade / downgrade / re-upgrade testleri (SQLite ve PostgreSQL)
- SQLite -> PostgreSQL aktarım testi (tüm 5 tablo)
- Tekrarlı aktarımda mükerrer kayıt oluşmama (idempotency) testi
- Foreign key bütünlük ve reddetme testi (SQLite ve PostgreSQL)
- Türkçe UTF-8 karakter, JSON, tarih/saat ve NULL alan aktarım testi
- Hatalı kayıt raporlama testi (tablo + PK)
- pg_dump yedekleme ve ayrı test veritabanına pg_restore geri yükleme testi
- Gizli dosyaların Git tarafından engellenmesi ve workflow güvenlik kontrolü
"""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
from datetime import date, datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import (
    BASE_DIR,
    DatabaseConfigurationError,
    Settings,
    get_settings,
    mask_database_url,
    resolve_database_url,
)
from app.db import (
    CORE_TABLES,
    Base,
    check_db_connection,
    create_db_engine,
    init_db,
)
from app.models import (
    ELIGIBLE,
    ST_ACTIVE,
    EmailLog,
    Listing,
    ProcessedDocument,
    ScanRun,
    SourceStatus,
)
from scripts.backup_pg import create_pg_backup
from scripts.migrate_sqlite_to_pg import (
    MigrationRecordError,
    migrate_sqlite_to_postgres,
    sha256_file,
    verify_migration,
)
from scripts.restore_pg import restore_pg_backup

DEFAULT_LOCAL_PG_TEST = "postgresql+psycopg://postgres@127.0.0.1:5433/kpss_test"
DEFAULT_LOCAL_PG_RESTORE = "postgresql+psycopg://postgres@127.0.0.1:5433/kpss_restore_test"


def _get_pg_test_urls() -> tuple[str, str]:
    pg_url = os.getenv("TEST_POSTGRES_URL", DEFAULT_LOCAL_PG_TEST).strip()
    restore_url = os.getenv("TEST_POSTGRES_RESTORE_URL", DEFAULT_LOCAL_PG_RESTORE).strip()
    return pg_url, restore_url


def _make_alembic_config(db_url: str) -> Config:
    cfg = Config(str(BASE_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BASE_DIR / "alembic"))
    # ConfigParser '%' kaçışı
    cfg.set_main_option("sqlalchemy.url", db_url.replace("%", "%%"))
    return cfg


def _reset_postgres_public_schema(pg_url: str) -> None:
    eng = create_db_engine(pg_url)
    try:
        with eng.begin() as conn:
            conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
            conn.execute(text("CREATE SCHEMA public"))
    finally:
        eng.dispose()


def _build_synthetic_sqlite_db(sqlite_path: Path) -> Path:
    """Üretim verisi kopyalamadan 5 tablolu zengin test SQLite veritabanı oluşturur."""
    eng = create_db_engine(f"sqlite:///{sqlite_path.as_posix()}")
    Base.metadata.create_all(eng)
    try:
        with Session(eng) as s:
            positions = [
                {
                    "title": "Destek Personeli (Hizmetli — Şanlıurfa / Iğdır)",
                    "count": 12,
                    "locations": ["ŞANLIURFA (7)", "IĞDIR (5)"],
                    "education": "Ortaöğretim (Lise ve dengi)",
                    "kpss": "KPSS P94",
                    "min_score": "60",
                }
            ]
            master = Listing(
                id=10,
                uid="uid-master-tr-001",
                source="kariyerkapisi",
                external_id="KK-2026-001",
                fingerprint="fp-sanliurfa-hizmetli",
                duplicate_of=None,
                institution="ŞANLIURFA İL SAĞLIK MÜDÜRLÜĞÜ",
                title="Sözleşmeli Destek Personeli — Öğrenci & Çağrı Merkezi Görevlisi (İıĞğÜüŞşÖöÇç)",
                positions_json=json.dumps(positions, ensure_ascii=False),
                position_summary="Destek Personeli (Hizmetli)",
                total_count="12",
                locations="Şanlıurfa, Iğdır, Düzce, Çorum",
                education_req="Ortaöğretim (Lise) mezunu",
                kpss_type="KPSS P94",
                min_score="60",
                kpss_required="yes",
                age_req="İlanda belirtilmemiş",
                special_conditions="İlanda belirtilmemiş",
                application_method="Kariyer Kapısı (e-Devlet)",
                official_url="https://kariyerkapisi.gov.tr/IlanDetay?i=test-10",
                apply_url="https://isealimkariyerkapisi.cbiko.gov.tr",
                discovered_via="",
                published_date=date(2026, 12, 5),
                start_date=datetime(2026, 12, 6, 9, 0, 0),
                end_date=datetime(2026, 12, 20, 17, 30, 0),
                status=ST_ACTIVE,
                eligibility=ELIGIBLE,
                eligibility_reasons="Ortaöğretim + KPSS P94 doğrulandı",
                verified=True,
                verification_note="Resmî kaynak doğrulandı",
                content_hash="a" * 64,
                raw_text="Türkçe karakter testi: İıĞğÜüŞşÖöÇç — 2026 KPSS P94 en az 60 puan.",
                first_seen_at=datetime(2026, 12, 6, 9, 15, 22),
                last_seen_at=datetime(2026, 12, 9, 8, 55, 10),
                last_checked_at=None,
                updated_content_at=None,
                notified_new_at=None,
                reminder3_sent_at=None,
                reminder1_sent_at=None,
                status_notified_at=None,
            )
            child_dup = Listing(
                id=25,
                uid="uid-dup-tr-002",
                source="news_discovery",
                external_id="NEWS-2026-002",
                fingerprint=None,
                duplicate_of=10,
                institution="Şanlıurfa İl Sağlık Müdürlüğü",
                title="Şanlıurfa Sözleşmeli Hizmetli Alımı (Kopya Kayıt)",
                positions_json="[]",
                position_summary="Destek Personeli",
                total_count="12",
                locations="Şanlıurfa",
                education_req="Lise mezunu",
                kpss_type="KPSS P94",
                min_score="",
                kpss_required="no",
                age_req="İlanda belirtilmemiş",
                special_conditions="İlanda belirtilmemiş",
                application_method="e-Devlet",
                official_url="https://kariyerkapisi.gov.tr/IlanDetay?i=test-10",
                apply_url="",
                discovered_via="https://ilan.memurlar.net/ornek",
                published_date=None,
                start_date=None,
                end_date=None,
                status=ST_ACTIVE,
                eligibility=ELIGIBLE,
                eligibility_reasons="Ana kayıt ile eşleşti",
                verified=False,
                verification_note="",
                content_hash="b" * 64,
                raw_text="Kopya ilan metni (NULL tarih alanlarını doğrular).",
                first_seen_at=datetime(2026, 12, 7, 10, 0, 0),
                last_seen_at=datetime(2026, 12, 9, 9, 0, 0),
            )
            s.add_all([master, child_dup])
            s.flush()

            s.add(
                ProcessedDocument(
                    id=5,
                    url="https://www.resmigazete.gov.tr/ilanlar/eskiilanlar/2026/12/20261205-4.htm",
                    source="resmigazete",
                    relevant=True,
                    note="Türkçe içerik işlendi (ĞÜŞİÖÇ)",
                    processed_at=datetime(2026, 12, 5, 6, 30, 0),
                )
            )
            s.add(
                ScanRun(
                    id=3,
                    trigger="cli",
                    started_at=datetime(2026, 12, 9, 6, 0, 0),
                    finished_at=None,
                    status="success",
                    found_count=42,
                    new_count=2,
                    new_eligible_count=1,
                    error_count=0,
                    email_sent=False,
                    log="Örnek tarama kaydı — Türkçe log.",
                )
            )
            s.add(
                SourceStatus(
                    name="kariyerkapisi",
                    display_name="Cumhurbaşkanlığı Kariyer Kapısı",
                    last_run_at=datetime(2026, 12, 9, 6, 1, 0),
                    last_success_at=datetime(2026, 12, 9, 6, 1, 0),
                    last_status="ok",
                    last_error="",
                    consecutive_failures=0,
                    items_last_run=35,
                    duration_ms=1450,
                )
            )
            s.add(
                EmailLog(
                    id=7,
                    sent_at=datetime(2026, 12, 9, 6, 5, 0),
                    kind="daily",
                    recipients="test@example.invalid",
                    subject="KPSS ORTAÖĞRETİM | Günlük Kamu İlanları | 09.12.2026",
                    success=True,
                    error="",
                    counts_json=json.dumps({"A": 1, "B": 0, "açıklama": "Türkçe JSON"}, ensure_ascii=False),
                    report_date=date(2026, 12, 9),
                )
            )
            s.commit()
    finally:
        eng.dispose()
    return sqlite_path


# ---------------------------------------------------------------------------
# 1. SQLite ve PostgreSQL Bağlantı Testleri
# ---------------------------------------------------------------------------

def test_sqlite_connection_and_pragmas(tmp_path: Path):
    db_file = tmp_path / "conn_test.db"
    eng = create_db_engine(f"sqlite:///{db_file.as_posix()}")
    try:
        ok, dialect = check_db_connection(eng)
        assert ok is True
        assert dialect == "sqlite"
        with eng.connect() as conn:
            fk_on = conn.execute(text("PRAGMA foreign_keys")).scalar()
            assert fk_on == 1
    finally:
        eng.dispose()


def test_postgres_connection_and_pooling():
    pg_url, _ = _get_pg_test_urls()
    eng = create_db_engine(pg_url)
    try:
        ok, dialect = check_db_connection(eng)
        assert ok is True, f"PostgreSQL bağlantısı başarısız: {dialect}"
        assert dialect == "postgresql"
        assert eng.pool._pre_ping is True
        assert eng.pool.size() >= 1
    finally:
        eng.dispose()

    # Parola maskeleme güvenliği
    masked = mask_database_url("postgresql+psycopg://kpss_user:SUPER_SECRET_123@db.internal:5432/kpss_prod")
    assert "SUPER_SECRET_123" not in masked
    assert "kpss_user" in masked
    assert "kpss_prod" in masked


# ---------------------------------------------------------------------------
# 2. Eksik / Hatalı DATABASE_URL ve Üretimde Fail-Closed Testleri
# ---------------------------------------------------------------------------

def test_missing_or_sqlite_database_url_in_production_fails_closed(monkeypatch):
    # Üretimde boş DATABASE_URL -> SQLite'a sessiz geri dönüş ASLA olmamalı
    with pytest.raises(DatabaseConfigurationError):
        resolve_database_url("", app_env="production")

    with pytest.raises(DatabaseConfigurationError):
        resolve_database_url(None, app_env="production")

    # Üretimde SQLite URL -> kesin reddet
    with pytest.raises(DatabaseConfigurationError):
        resolve_database_url("sqlite:///data/kpss.db", app_env="production")

    # Üretimde postgres:// ve postgresql:// otomatik normalize edilir
    norm1 = resolve_database_url("postgres://u:p@host:5432/mydb", app_env="production")
    norm2 = resolve_database_url("postgresql://u:p@host:5432/mydb", app_env="production")
    assert norm1 == "postgresql+psycopg://u:p@host:5432/mydb"
    assert norm2 == "postgresql+psycopg://u:p@host:5432/mydb"

    # get_settings() üzerinden ortam değişkeni testi
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    get_settings.cache_clear()
    try:
        with pytest.raises(DatabaseConfigurationError):
            get_settings()
    finally:
        get_settings.cache_clear()


def test_production_init_db_never_calls_create_all():
    pg_url, _ = _get_pg_test_urls()
    _reset_postgres_public_schema(pg_url)

    eng = create_db_engine(pg_url)
    try:
        prod_settings = Settings(
            app_env="production",
            database_url=pg_url,
            auto_create_tables=False,
        )
        # Boş üretim şemasında init_db() create_all() YAPMAMALI, hata vermeli
        with pytest.raises(RuntimeError, match="alembic upgrade head"):
            init_db(target_engine=eng, settings=prod_settings)

        # Tabloların oluşturulmadığını doğrula
        assert inspect(eng).get_table_names() == []
    finally:
        eng.dispose()


# ---------------------------------------------------------------------------
# 3. Alembic Upgrade / Downgrade / Re-Upgrade Testleri (SQLite & PostgreSQL)
# ---------------------------------------------------------------------------

def test_alembic_upgrade_downgrade_reupgrade_sqlite(tmp_path: Path):
    db_file = tmp_path / "alembic_sqlite.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    cfg = _make_alembic_config(db_url)

    # Upgrade
    command.upgrade(cfg, "head")
    eng = create_db_engine(db_url)
    try:
        tables = set(inspect(eng).get_table_names())
        assert set(CORE_TABLES).issubset(tables)
        assert "alembic_version" in tables
        with eng.connect() as conn:
            rev = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
            assert rev == "0005_listings_structured_and_bookmarks"

        # Downgrade tamamen base'e
        command.downgrade(cfg, "base")
        tables_after_down = set(inspect(eng).get_table_names())
        for t in CORE_TABLES:
            assert t not in tables_after_down

        # Re-Upgrade
        command.upgrade(cfg, "head")
        tables_after_reup = set(inspect(eng).get_table_names())
        assert set(CORE_TABLES).issubset(tables_after_reup)
    finally:
        eng.dispose()


def test_alembic_upgrade_downgrade_reupgrade_postgres():
    pg_url, _ = _get_pg_test_urls()
    _reset_postgres_public_schema(pg_url)
    cfg = _make_alembic_config(pg_url)

    command.upgrade(cfg, "head")
    eng = create_db_engine(pg_url)
    try:
        insp = inspect(eng)
        tables = set(insp.get_table_names())
        assert set(CORE_TABLES).issubset(tables)
        assert "alembic_version" in tables

        # Self-referential FK'nın PostgreSQL'de oluştuğunu doğrula
        fks = insp.get_foreign_keys("listings")
        assert any(
            fk["referred_table"] == "listings" and fk["constrained_columns"] == ["duplicate_of"]
            for fk in fks
        )

        # Downgrade tamamen base'e
        command.downgrade(cfg, "base")
        tables_down = set(inspect(eng).get_table_names())
        for t in CORE_TABLES:
            assert t not in tables_down

        # Re-Upgrade
        command.upgrade(cfg, "head")
        tables_reup = set(inspect(eng).get_table_names())
        assert set(CORE_TABLES).issubset(tables_reup)
    finally:
        eng.dispose()


# ---------------------------------------------------------------------------
# 4. SQLite -> PostgreSQL Aktarım, Idempotency, FK, UTF-8, JSON, Tarih Testleri
# ---------------------------------------------------------------------------

def test_sqlite_to_postgres_migration_idempotency_utf8_json_dates_and_fk(tmp_path: Path):
    pg_url, _ = _get_pg_test_urls()
    _reset_postgres_public_schema(pg_url)
    command.upgrade(_make_alembic_config(pg_url), "head")

    src_sqlite = _build_synthetic_sqlite_db(tmp_path / "synthetic_source.db")
    src_hash_before = sha256_file(src_sqlite)
    backup_dir = tmp_path / "sqlite_backups"

    # 1) İlk aktarım
    report1 = migrate_sqlite_to_postgres(
        src_sqlite,
        pg_url,
        backup_dir=backup_dir,
    )
    assert report1["backup"]["verified"] is True
    assert Path(report1["backup"]["backup_path"]).exists()
    # Kaynak SQLite asla değiştirilmemiş olmalı
    assert sha256_file(src_sqlite) == src_hash_before

    # Tüm 5 tablo aktarıldı
    assert report1["table_stats"]["listings"] == {"source": 2, "inserted": 2, "skipped": 0}
    assert report1["table_stats"]["processed_documents"] == {"source": 1, "inserted": 1, "skipped": 0}
    assert report1["table_stats"]["scan_runs"] == {"source": 1, "inserted": 1, "skipped": 0}
    assert report1["table_stats"]["source_status"] == {"source": 1, "inserted": 1, "skipped": 0}
    assert report1["table_stats"]["email_logs"] == {"source": 1, "inserted": 1, "skipped": 0}

    # Kapsamlı ön/son doğrulama (tablo, satır, PK, FK, NULL, tarih, JSON, UTF-8)
    v1 = report1["verification"]
    assert v1["all_ok"] is True
    assert v1["tables_match"] is True
    assert v1["utf8_mismatches"] == 0
    assert v1["fk_integrity"]["links_exact_match"] is True
    assert v1["fk_integrity"]["postgres_orphans"] == 0

    # Türkçe UTF-8, JSON, Tarih ve NULL değerlerini PostgreSQL'den doğrudan okuyarak doğrula
    eng = create_db_engine(pg_url)
    try:
        with Session(eng) as s:
            m = s.get(Listing, 10)
            c = s.get(Listing, 25)
            assert m is not None and c is not None
            assert m.institution == "ŞANLIURFA İL SAĞLIK MÜDÜRLÜĞÜ"
            assert "İıĞğÜüŞşÖöÇç" in m.title
            assert m.published_date == date(2026, 12, 5)
            assert m.end_date == datetime(2026, 12, 20, 17, 30, 0)
            assert m.notified_new_at is None
            assert m.positions[0]["locations"] == ["ŞANLIURFA (7)", "IĞDIR (5)"]
            assert c.duplicate_of == 10
            assert c.published_date is None
            assert c.verified is False

            mail = s.get(EmailLog, 7)
            assert mail is not None
            assert json.loads(mail.counts_json)["açıklama"] == "Türkçe JSON"
            assert mail.report_date == date(2026, 12, 9)

            # Sequence hizalama testi: yeni kayıt ID'si > 25 olmalı
            new_row = Listing(
                uid="uid-after-migration-seq-test",
                source="osym",
                external_id="OSYM-SEQ-1",
                institution="ÖSYM BAŞKANLIĞI",
                title="Sequence Doğrulama İlanı",
            )
            s.add(new_row)
            s.commit()
            assert new_row.id > 25
            # İdempotency testi için geçici kaydı sil
            s.delete(new_row)
            s.commit()
    finally:
        eng.dispose()

    # 2) İkinci kez aktarım -> MÜKERRER KAYIT OLUŞMAMALI!
    report2 = migrate_sqlite_to_postgres(
        src_sqlite,
        pg_url,
        skip_backup=True,
    )
    for tbl, st in report2["table_stats"].items():
        assert st["inserted"] == 0, f"Tekrarlı aktarımda {tbl} tablosuna mükerrer eklendi!"
        assert st["skipped"] == st["source"]
    assert report2["verification"]["all_ok"] is True


def test_foreign_key_integrity_enforcement(tmp_path: Path):
    pg_url, _ = _get_pg_test_urls()
    _reset_postgres_public_schema(pg_url)
    command.upgrade(_make_alembic_config(pg_url), "head")

    sqlite_url = f"sqlite:///{(tmp_path / 'fk_test.db').as_posix()}"
    command.upgrade(_make_alembic_config(sqlite_url), "head")

    for url in (sqlite_url, pg_url):
        eng = create_db_engine(url)
        try:
            # 1) Geçersiz duplicate_of (olmayan ebeveyn) -> IntegrityError fırlatmalı
            with Session(eng) as s:
                orphan = Listing(
                    uid="uid-orphan-fk-test",
                    source="generic",
                    external_id="orphan-1",
                    duplicate_of=999999,
                    institution="TEST KURUMU",
                    title="Geçersiz FK İlanı",
                )
                s.add(orphan)
                with pytest.raises(IntegrityError):
                    s.commit()
                s.rollback()

            # 2) Geçerli ebeveyn -> çocuk eklenmeli; ebeveyn silinince duplicate_of NULL olmalı
            with Session(eng) as s:
                parent = Listing(
                    uid="uid-fk-parent",
                    source="kariyerkapisi",
                    external_id="p-1",
                    institution="ANA KURUM",
                    title="Ana İlan",
                )
                s.add(parent)
                s.flush()
                child = Listing(
                    uid="uid-fk-child",
                    source="news_discovery",
                    external_id="c-1",
                    duplicate_of=parent.id,
                    institution="ANA KURUM",
                    title="Kopya İlan",
                )
                s.add(child)
                s.commit()
                child_id = child.id

                s.delete(parent)
                s.commit()

                refreshed_child = s.get(Listing, child_id)
                assert refreshed_child is not None
                assert refreshed_child.duplicate_of is None
        finally:
            eng.dispose()


def test_migration_error_reports_exact_table_and_pk(tmp_path: Path):
    pg_url, _ = _get_pg_test_urls()
    _reset_postgres_public_schema(pg_url)
    command.upgrade(_make_alembic_config(pg_url), "head")

    bad_sqlite = _build_synthetic_sqlite_db(tmp_path / "bad_source.db")
    # Kaynakta id=25 kaydına PostgreSQL UTF-8'in reddedeceği NUL karakteri enjekte et
    con = sqlite3.connect(bad_sqlite)
    con.execute("UPDATE listings SET title = 'Bozuk' || CHAR(0) || 'Başlık' WHERE id = 25")
    con.commit()
    con.close()

    with pytest.raises(MigrationRecordError) as exc_info:
        migrate_sqlite_to_postgres(bad_sqlite, pg_url, skip_backup=True)

    assert exc_info.value.table == "listings"
    assert exc_info.value.record_pk == 25


# ---------------------------------------------------------------------------
# 5. PostgreSQL Yedekleme (pg_dump) ve Ayrı DB'ye Geri Yükleme (pg_restore)
# ---------------------------------------------------------------------------

def test_postgres_backup_and_restore_to_separate_db(tmp_path: Path):
    pg_url, restore_url = _get_pg_test_urls()
    _reset_postgres_public_schema(pg_url)
    _reset_postgres_public_schema(restore_url)

    command.upgrade(_make_alembic_config(pg_url), "head")
    src_sqlite = _build_synthetic_sqlite_db(tmp_path / "for_backup.db")
    mig = migrate_sqlite_to_postgres(src_sqlite, pg_url, skip_backup=True)
    assert mig["verification"]["all_ok"] is True

    # 1) pg_dump yedek alma testi
    bkp_dir = tmp_path / "pg_backups"
    bkp = create_pg_backup(pg_url, backup_dir=bkp_dir, prefix="test_bkp", retention_days=14)
    assert bkp["ok"] is True
    dump_file = Path(bkp["backup_path"])
    sha_file = Path(bkp["checksum_path"])
    assert dump_file.exists() and dump_file.stat().st_size > 0
    assert sha_file.exists()

    # 2) Ayrı test veritabanına pg_restore geri yükleme testi
    expected = {
        "listings": 2,
        "processed_documents": 1,
        "scan_runs": 1,
        "source_status": 1,
        "email_logs": 1,
    }
    res = restore_pg_backup(
        dump_file,
        restore_url,
        allow_overwrite=False,  # Boş ayrı DB olduğu için koruma geçer
        expected_counts=expected,
    )
    assert res["ok"] is True
    assert res["expected_counts_match"] is True
    assert res["alembic_revision"] == "0005_listings_structured_and_bookmarks"
    assert res["fk_orphans"] == 0
    assert res["checksum"]["match"] is True

    # Geri yüklenen ayrı veritabanının kaynak SQLite ile bire bir tuttuğunu doğrula
    restored_verify = verify_migration(src_sqlite, restore_url)
    assert restored_verify["all_ok"] is True

    # 3) Dolu veritabanı koruma testi (allow_overwrite=False ise reddetmeli)
    with pytest.raises(RuntimeError, match="allow-overwrite"):
        restore_pg_backup(dump_file, restore_url, allow_overwrite=False)

    # 4) Hatalı/ulaşılamayan PG yedeğinde parola maskeleme testi
    bad_url = "postgresql+psycopg://baduser:TOP_SECRET_PWD@127.0.0.1:59999/nonexistent"
    with pytest.raises(RuntimeError) as err:
        create_pg_backup(bad_url, backup_dir=bkp_dir)
    assert "TOP_SECRET_PWD" not in str(err.value)


# ---------------------------------------------------------------------------
# 6. Gizli Dosya / .gitignore ve Workflow Güvenlik Kontrolleri
# ---------------------------------------------------------------------------

def test_git_ignores_secret_and_backup_files():
    gitignore_text = (BASE_DIR / ".gitignore").read_text(encoding="utf-8")
    for pattern in (".env", "!.env.example", "backups/", "*.dump", "*firebase*.json", "*.jks", "*.keystore", "local.properties"):
        assert pattern in gitignore_text, f".gitignore içinde zorunlu kural eksik: {pattern}"

    # git varsa gerçek `git check-ignore` ve `git ls-files` ile doğrula
    git_exe = shutil.which("git")
    if not git_exe and os.name == "nt":
        candidate = (
            Path(os.getenv("LOCALAPPDATA", ""))
            / "Microsoft/WinGet/Packages/Git.MinGit_Microsoft.Winget.Source_8wekyb3d8bbwe/cmd/git.exe"
        )
        if candidate.is_file():
            git_exe = str(candidate)

    if git_exe and (BASE_DIR / ".git").exists():
        must_be_ignored = [
            ".env",
            ".env.production",
            "backups/kpss_pg_20261209.dump",
            "data/kpss.db",
            "firebase-service-account.json",
            "google-services.json",
            "release.jks",
            "android/keystore.properties",
            "local.properties",
            "private.pem",
        ]
        for rel in must_be_ignored:
            p = subprocess.run(
                [git_exe, "check-ignore", "-q", rel],
                cwd=BASE_DIR,
                capture_output=True,
            )
            assert p.returncode == 0, f"Gizli/yedek dosya Git tarafından yoksayılmıyor: {rel}"

        # .env.example yoksayılmamalı
        p_ex = subprocess.run(
            [git_exe, "check-ignore", "-q", ".env.example"],
            cwd=BASE_DIR,
            capture_output=True,
        )
        assert p_ex.returncode != 0, ".env.example şablonu .gitignore ile engellenmemeli!"

        # Takip edilen dosyalarda gizli/yedek bulunmamalı
        tracked = subprocess.run(
            [git_exe, "ls-files"],
            cwd=BASE_DIR,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.splitlines()
        forbidden_exact = {".env", "data/kpss.db", "google-services.json"}
        for f in tracked:
            assert f not in forbidden_exact, f"Takip edilen gizli dosya tespit edildi: {f}"
            assert not f.startswith("backups/"), f"Takip edilen yedek dosya tespit edildi: {f}"
            assert not f.endswith((".dump", ".db", ".jks", ".keystore", ".pem", ".key")), f"Yasaklı dosya: {f}"


def test_daily_scan_workflow_has_no_sqlite_cache_and_requires_postgres():
    wf = (BASE_DIR / ".github" / "workflows" / "daily_scan.yml").read_text(encoding="utf-8")
    assert "actions/cache" not in wf
    assert "data/kpss.db" not in wf
    assert "secrets.DATABASE_URL" in wf
    assert "alembic upgrade head" in wf
    assert "TELEGRAM_BOT_TOKEN" not in wf
    assert "SMTP_PASSWORD" not in wf
