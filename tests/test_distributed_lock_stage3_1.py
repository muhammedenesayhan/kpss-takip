"""Aşama 3.1 — PostgreSQL Dağıtık Tarama Kilidi (pg_try_advisory_lock) ve Eski Bildirim İzolasyonu Testleri.

Tüm testler izole SQLite (tmp_path) ve izole PostgreSQL 16 (TEST_POSTGRES_URL)
üzerinde çalışır; üretim veritabanı ve gerçek dış ağ/SMTP/Telegram kullanılmaz.
"""
from __future__ import annotations

import os
import smtplib
import threading
from pathlib import Path
from urllib.parse import unquote

import pytest
import requests
from alembic import command
from alembic.config import Config as AlembicConfig
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.config import LEGACY_NOTIFICATIONS_DISABLED_CODE, get_settings
from app.core.config import clear_settings_cache, get_api_settings
from app.core.locks import (
    DEFAULT_SCAN_LOCK_KEY,
    DEFAULT_SCAN_LOCK_NAME,
    DistributedScanLock,
    acquire_scan_lock,
    compute_advisory_lock_key,
    is_scan_lock_held,
)
from app.db import create_db_engine
from app.main import create_app
from app.models import EmailLog, ScanRun
from app.notifier import (
    build_daily_report_payload,
    send_and_record_daily_report,
    send_smtp_email,
)
from app.pipeline import is_scan_running, run_full_scan
from app.scheduler import _scheduled_job
from app.telegram_notifier import (
    build_telegram_chunks,
    send_and_record_telegram_report,
    send_telegram_messages,
    send_telegram_test_ping,
)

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
        pytest.fail("TEST_POSTGRES_URL ortam değişkeni PostgreSQL 16 dağıtık kilit testleri için zorunludur.")
    return url


def _reset_pg_schema(pg_url: str) -> None:
    eng = create_db_engine(pg_url)
    try:
        with eng.begin() as conn:
            conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
            conn.execute(text("CREATE SCHEMA public"))
    finally:
        eng.dispose()


# ---------------------------------------------------------------------------
# 1. PostgreSQL 16 gerçek iki ayrı bağlantı (Connection 1 & 2) eşzamanlılık testi
# ---------------------------------------------------------------------------
def test_postgres_advisory_lock_two_real_connections_and_pipeline_skip():
    pg_url = _get_pg_test_url()
    _reset_pg_schema(pg_url)
    command.upgrade(_make_alembic_config(pg_url), "head")

    # Deterministik 64-bit signed bigint anahtar kontrolü
    key_a = compute_advisory_lock_key(DEFAULT_SCAN_LOCK_NAME)
    key_b = compute_advisory_lock_key(DEFAULT_SCAN_LOCK_NAME)
    assert key_a == key_b == DEFAULT_SCAN_LOCK_KEY
    assert -(2**63) <= key_a <= (2**63 - 1)

    eng_worker_1 = create_db_engine(pg_url)
    eng_worker_2 = create_db_engine(pg_url)
    try:
        assert is_scan_running(target_engine=eng_worker_1) is False
        assert is_scan_running(target_engine=eng_worker_2) is False

        # Connection 1 (Worker 1) kilidi alır
        with acquire_scan_lock(engine=eng_worker_1) as lock_1:
            assert lock_1.acquired is True
            assert lock_1.backend == "postgresql"

            # Connection 2 (Worker 2) pg_locks üzerinden kilidin aktif olduğunu görür
            assert is_scan_lock_held(engine=eng_worker_2) is True
            assert is_scan_running(target_engine=eng_worker_2) is True

            # Connection 2 aynı kilidi bloklamadan almaya çalışır -> False dönmeli
            lock_2 = DistributedScanLock(engine=eng_worker_2)
            assert lock_2.acquire() is False
            assert lock_2.acquired is False
            assert lock_2.backend == "postgresql"

            # Worker 2 üzerinde run_full_scan() çakışmadan skipped_locked dönmeli ve ScanRun oluşturmamalı
            skip_res = run_full_scan(
                trigger="schedule",
                send_email=False,
                send_telegram=False,
                only_sources={"nonexistent_source"},
                target_engine=eng_worker_2,
            )
            assert skip_res["status"] == "skipped_locked"
            assert skip_res["already_running"] is True
            assert skip_res["lock_backend"] == "postgresql"

            with Session(eng_worker_2) as s:
                assert (s.scalar(select(func.count(ScanRun.id))) or 0) == 0

        # Connection 1 kilidi bıraktı -> Connection 2 artık kilidi başarıyla alabilmeli
        assert is_scan_running(target_engine=eng_worker_2) is False
        with acquire_scan_lock(engine=eng_worker_2) as lock_2_after:
            assert lock_2_after.acquired is True
            assert lock_2_after.backend == "postgresql"
            assert is_scan_running(target_engine=eng_worker_1) is True

        assert is_scan_running(target_engine=eng_worker_1) is False
    finally:
        eng_worker_1.dispose()
        eng_worker_2.dispose()


# ---------------------------------------------------------------------------
# 2. PostgreSQL 16 hata/istisna durumunda advisory lock kesin serbest bırakma testi
# ---------------------------------------------------------------------------
def test_postgres_advisory_lock_released_on_exception(monkeypatch: pytest.MonkeyPatch):
    pg_url = _get_pg_test_url()
    _reset_pg_schema(pg_url)
    command.upgrade(_make_alembic_config(pg_url), "head")

    eng_worker_1 = create_db_engine(pg_url)
    eng_worker_2 = create_db_engine(pg_url)
    try:
        # A) Context manager içinde beklenmeyen istisna -> finally bloğu kilidi bırakmalı
        with pytest.raises(RuntimeError, match="simule-tarama-hatasi"):
            with acquire_scan_lock(engine=eng_worker_1) as lock_1:
                assert lock_1.acquired is True
                assert is_scan_running(target_engine=eng_worker_2) is True
                raise RuntimeError("simule-tarama-hatasi")

        assert is_scan_running(target_engine=eng_worker_2) is False
        with acquire_scan_lock(engine=eng_worker_2) as lock_2:
            assert lock_2.acquired is True

        # B) run_full_scan içinde beklenmeyen istisna -> kilit asla takılı kalmamalı
        import app.pipeline as pipeline_mod

        def _boom(*args, **kwargs):
            raise RuntimeError("beklenmeyen-pipeline-hatasi")

        monkeypatch.setattr(pipeline_mod, "KariyerKapisiScraper", _boom)

        with pytest.raises(RuntimeError, match="beklenmeyen-pipeline-hatasi"):
            run_full_scan(
                trigger="manual",
                send_email=False,
                send_telegram=False,
                only_sources={"kariyerkapisi"},
                target_engine=eng_worker_1,
            )

        assert is_scan_running(target_engine=eng_worker_2) is False
        with acquire_scan_lock(engine=eng_worker_2) as lock_2_after:
            assert lock_2_after.acquired is True
    finally:
        eng_worker_1.dispose()
        eng_worker_2.dispose()


# ---------------------------------------------------------------------------
# 3. SQLite yerel geliştirme/test fallback kilidi (eşzamanlılık + istisna sonrası serbest)
# ---------------------------------------------------------------------------
def test_sqlite_fallback_lock_concurrency_and_exception_release(tmp_path: Path):
    sqlite_url = f"sqlite:///{(tmp_path / 'sqlite_lock_test.db').as_posix()}"
    command.upgrade(_make_alembic_config(sqlite_url), "head")
    eng = create_db_engine(sqlite_url)

    try:
        assert is_scan_running(target_engine=eng) is False

        with acquire_scan_lock(engine=eng) as lock_1:
            assert lock_1.acquired is True
            assert lock_1.backend == "sqlite"
            assert is_scan_running(target_engine=eng) is True

            # Başka bir iş parçacığından eşzamanlı çağrı -> çakışmadan skipped_locked dönmeli
            thread_result: dict = {}

            def _second_worker():
                thread_result["res"] = run_full_scan(
                    trigger="manual",
                    send_email=False,
                    send_telegram=False,
                    only_sources={"nonexistent_source"},
                    target_engine=eng,
                )

            t = threading.Thread(target=_second_worker)
            t.start()
            t.join(timeout=10)
            assert not t.is_alive()
            assert thread_result["res"]["status"] == "skipped_locked"
            assert thread_result["res"]["already_running"] is True
            assert thread_result["res"]["lock_backend"] == "sqlite"

        assert is_scan_running(target_engine=eng) is False

        # İstisna sonrası fallback kilidi takılı kalmamalı
        with pytest.raises(ValueError, match="sqlite-hata"):
            with acquire_scan_lock(engine=eng) as lock_err:
                assert lock_err.acquired is True
                raise ValueError("sqlite-hata")

        assert is_scan_running(target_engine=eng) is False
        with acquire_scan_lock(engine=eng) as lock_ok:
            assert lock_ok.acquired is True
    finally:
        eng.dispose()


# ---------------------------------------------------------------------------
# 4. Eski Telegram ve SMTP bildirimlerinin yapısal izolasyonu (ENABLE_LEGACY_NOTIFICATIONS=false)
# ---------------------------------------------------------------------------
def test_legacy_notifications_isolated_by_default_across_all_entrypoints(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    sqlite_url = f"sqlite:///{(tmp_path / 'legacy_isolation.db').as_posix()}"
    command.upgrade(_make_alembic_config(sqlite_url), "head")

    # Ortamda eski SMTP/Telegram değerleri kalsa bile ENABLE_LEGACY_NOTIFICATIONS=false (varsayılan)
    # hiçbir dış ağ/SMTP çağrısına izin vermemelidir!
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", sqlite_url)
    monkeypatch.delenv("ENABLE_LEGACY_NOTIFICATIONS", raising=False)
    monkeypatch.setenv("SMTP_USER", "eski.gonderici@ornek.net")
    monkeypatch.setenv("SMTP_PASSWORD", "sahte-uygulama-sifresi")
    monkeypatch.setenv("MAIL_TO", "alici@ornek.net")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "000000:SAHTE_TEST_TOKEN")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "123456789")
    monkeypatch.setenv("RUN_SCHEDULER", "false")
    monkeypatch.setenv("CATCH_UP_MISSED_RUN", "false")
    monkeypatch.setenv("ADMIN_PASSWORD", "")
    clear_settings_cache()

    def _forbid_network(*args, **kwargs):
        raise AssertionError("ENABLE_LEGACY_NOTIFICATIONS=false iken dış SMTP/Telegram çağrısı yapılamaz!")

    monkeypatch.setattr(smtplib, "SMTP", _forbid_network)
    monkeypatch.setattr(smtplib, "SMTP_SSL", _forbid_network)
    monkeypatch.setattr(requests, "post", _forbid_network)

    settings = get_settings()
    api_settings = get_api_settings()
    assert settings.enable_legacy_notifications is False
    assert api_settings.enable_legacy_notifications is False
    assert settings.legacy_email_active is False
    assert settings.legacy_telegram_active is False

    # 1) Doğrudan send_smtp_email / send_telegram_messages / send_telegram_test_ping engelli olmalı
    ok_smtp, err_smtp = send_smtp_email("Test", "<p>Hi</p>", "Hi")
    assert ok_smtp is False
    assert LEGACY_NOTIFICATIONS_DISABLED_CODE in err_smtp

    ok_tg, err_tg = send_telegram_messages(["Test mesaj"])
    assert ok_tg is False
    assert LEGACY_NOTIFICATIONS_DISABLED_CODE in err_tg

    ok_ping, err_ping = send_telegram_test_ping()
    assert ok_ping is False
    assert LEGACY_NOTIFICATIONS_DISABLED_CODE in err_ping

    eng = create_db_engine(sqlite_url)
    try:
        # 2) send_and_record_* fonksiyonları EmailLog yazmadan ve ağ çağrısı yapmadan devre dışı dönmeli
        with Session(eng) as s:
            email_res = send_and_record_daily_report(s, kind="daily", mark_notified=True)
            tg_res = send_and_record_telegram_report(s, kind="telegram", mark_notified=True)
            assert email_res["sent"] is False
            assert email_res["disabled"] is True
            assert email_res["reason"] == LEGACY_NOTIFICATIONS_DISABLED_CODE
            assert tg_res["sent"] is False
            assert tg_res["disabled"] is True
            assert tg_res["reason"] == LEGACY_NOTIFICATIONS_DISABLED_CODE

            # Eski rapor payload üretimi (geriye dönük uyumluluk) hâlâ sorunsuz çalışmalı
            payload = build_daily_report_payload(s)
            assert "subject" in payload and "html_body" in payload and "text_body" in payload
            chunks = build_telegram_chunks(payload)
            assert len(chunks) >= 1

            assert (s.scalar(select(func.count(EmailLog.id))) or 0) == 0

        # 3) run_full_scan send_email=True, send_telegram=True istense bile dış gönderim yapmamalı
        scan_res = run_full_scan(
            trigger="schedule",
            send_email=True,
            send_telegram=True,
            only_sources={"nonexistent_source"},
            target_engine=eng,
        )
        assert scan_res["status"] == "ok"
        assert scan_res["email"]["sent"] is False
        assert scan_res["email"]["disabled"] is True
        assert scan_res["email"]["reason"] == LEGACY_NOTIFICATIONS_DISABLED_CODE
        assert scan_res["telegram"]["sent"] is False
        assert scan_res["telegram"]["disabled"] is True
        assert scan_res["telegram"]["reason"] == LEGACY_NOTIFICATIONS_DISABLED_CODE

        # 4) scheduler._scheduled_job() legacy kapalıyken send_email=False, send_telegram=False geçmeli
        captured_calls: list[dict] = []
        import app.scheduler as scheduler_mod

        def _fake_scan(**kwargs):
            captured_calls.append(kwargs)
            return {"status": "ok"}

        monkeypatch.setattr(scheduler_mod, "run_full_scan", _fake_scan)
        _scheduled_job()
        assert len(captured_calls) == 1
        assert captured_calls[0]["send_email"] is False
        assert captured_calls[0]["send_telegram"] is False

        # 5) Legacy web paneli /actions/send-telegram ve /actions/send-email uçları ağ çağrısı yapmamalı
        app = create_app()
        with TestClient(app, follow_redirects=False) as client:
            r_tg = client.post("/actions/send-telegram")
            assert r_tg.status_code == 303
            assert LEGACY_NOTIFICATIONS_DISABLED_CODE in unquote(r_tg.headers["location"])

            r_em = client.post("/actions/send-email")
            assert r_em.status_code == 303
            assert LEGACY_NOTIFICATIONS_DISABLED_CODE in unquote(r_em.headers["location"])
    finally:
        eng.dispose()
        clear_settings_cache()
