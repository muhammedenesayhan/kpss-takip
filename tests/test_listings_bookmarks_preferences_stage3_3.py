"""Aşama 3.3 — Mobil İlan Filtreleme, Detay, Meta, Favoriler ve Tercihler REST API Testleri.

Tüm testler izole SQLite (tmp_path) ve izole PostgreSQL 16 (TEST_POSTGRES_URL)
üzerinde çalışır; üretim veritabanı asla kullanılmaz.
"""
from __future__ import annotations

import json
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from alembic import command
from alembic.config import Config as AlembicConfig
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import clear_settings_cache
from app.core.database import create_db_engine, get_db, get_db_engine
from app.main import create_app
from app.models import (
    ATTENTION,
    ELIGIBLE,
    INELIGIBLE,
    NOT_JOB,
    ST_ACTIVE,
    ST_EXPIRED,
    ST_UPCOMING,
    UNCERTAIN,
    Listing,
    ScanRun,
    SourceStatus,
    utcnow_naive,
)
from app.schemas.listing import INDEPENDENT_APP_DISCLAIMER
from app.services.listing_enrichment import TURKIYE_GENELI_LABEL

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ALEMBIC_INI = PROJECT_ROOT / "alembic.ini"
TEST_JWT_SECRET = "stage3-3-listings-bookmarks-preferences-jwt-secret-key-11223344"
_ISTANBUL_TZ = ZoneInfo("Europe/Istanbul")


def _make_alembic_config(db_url: str) -> AlembicConfig:
    cfg = AlembicConfig(str(ALEMBIC_INI))
    cfg.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def _get_pg_test_url() -> str:
    url = os.getenv("TEST_POSTGRES_URL", "").strip()
    if not url:
        pytest.fail("TEST_POSTGRES_URL ortam değişkeni PostgreSQL 16 testleri için zorunludur.")
    return url


def _reset_pg_schema(pg_url: str) -> None:
    eng = create_db_engine(pg_url)
    try:
        with eng.begin() as conn:
            conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
            conn.execute(text("CREATE SCHEMA public"))
    finally:
        eng.dispose()


def _make_app(monkeypatch: pytest.MonkeyPatch, db_url: str):
    clear_settings_cache()
    env = {
        "APP_ENV": "test",
        "DATABASE_URL": db_url,
        "RUN_SCHEDULER": "false",
        "CATCH_UP_MISSED_RUN": "false",
        "API_DOCS_ENABLED": "true",
        "JWT_SECRET_KEY": TEST_JWT_SECRET,
        "JWT_ALGORITHM": "HS256",
        "RATE_LIMIT_ENABLED": "true",
        "RATE_LIMIT_LOGIN_PER_MIN": "100",
        "RATE_LIMIT_REGISTER_PER_MIN": "100",
        "RATE_LIMIT_GENERAL_PER_MIN": "500",
        "ADMIN_PASSWORD": "",
    }
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    clear_settings_cache()

    eng = create_db_engine(db_url)
    SessionTesting = sessionmaker(bind=eng, expire_on_commit=False, future=True)
    app = create_app()

    def _override_get_db():
        s = SessionTesting()
        try:
            yield s
        except Exception:
            s.rollback()
            raise
        finally:
            s.close()

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_db_engine] = lambda: eng
    return app, eng, SessionTesting


def _register_and_login(client: TestClient, email: str, password: str, full_name: str) -> str:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": full_name},
    )
    assert reg.status_code == 201
    log = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert log.status_code == 200
    return log.json()["access_token"]


def _seed_sample_dataset(session: Session) -> dict[str, int]:
    now_utc = datetime.now(timezone.utc)
    now_naive = utcnow_naive()
    today_tr = now_utc.astimezone(_ISTANBUL_TZ).date()

    # 1) Aktif + Yeni (6 saat önce) + Urgent (1 gün kaldı) + P94 + 60 puan + Şanlıurfa/Düzce
    l_urgent = Listing(
        uid="s33-urgent",
        source="kariyerkapisi",
        external_id="u1",
        institution="SAĞLIK BAKANLIĞI",
        title="Şanlıurfa ve Düzce Sözleşmeli Destek Personeli (Hizmetli) Alımı",
        positions_json=json.dumps(
            [{"title": "Destek Personeli (Hizmetli)", "count": 15, "locations": ["Şanlıurfa", "Düzce"]}],
            ensure_ascii=False,
        ),
        position_summary="Destek Personeli (Hizmetli)",
        total_count="15",
        locations="Şanlıurfa, Düzce",
        education_req="Ortaöğretim mezunu",
        kpss_type="KPSS P94",
        min_score="60",
        kpss_required="yes",
        age_req="35 yaşını doldurmamış olmak",
        special_conditions="Genel başvuru şartları",
        application_method="Kariyer Kapısı (e-Devlet)",
        official_url="https://kariyerkapisi.gov.tr/ilan/u1",
        apply_url="https://kariyerkapisi.gov.tr/basvur/u1",
        published_date=today_tr,
        start_date=datetime.combine(today_tr - timedelta(days=2), datetime.min.time()),
        end_date=datetime.combine(today_tr + timedelta(days=1), datetime.min.time()).replace(hour=17),
        status=ST_ACTIVE,
        eligibility=ELIGIBLE,
        eligibility_reasons="Lise P94 uygun",
        verified=True,
        verification_note="Resmî Kariyer Kapısı API",
        raw_text="Ham ilan metni: Şanlıurfa ve Düzce hizmetli alımı.",
        first_seen_at=now_naive - timedelta(hours=6),
        last_seen_at=now_naive - timedelta(hours=1),
        provinces_json=json.dumps(["Şanlıurfa", "Düzce"], ensure_ascii=False),
        kpss_codes_json=json.dumps(["P94"]),
        education_levels_json=json.dumps(["lise"]),
        min_score_numeric=60.0,
        has_special_conditions=False,
        updated_at=now_utc - timedelta(hours=2),
    )

    # 2) Aktif + Approaching (3 gün kaldı) + Attention (özel şartlı) + P94 + 75 puan + İstanbul
    l_attention = Listing(
        uid="s33-attention",
        source="kariyerkapisi",
        external_id="a1",
        institution="ADALET BAKANLIĞI",
        title="İstanbul Sözleşmeli Şoför ve Güvenlik Alımı",
        positions_json="[]",
        position_summary="Şoför, Koruma ve Güvenlik Görevlisi",
        total_count="8",
        locations="İstanbul",
        education_req="Lise mezunu",
        kpss_type="KPSS P94",
        min_score="75",
        kpss_required="yes",
        age_req="30 yaş altı",
        special_conditions="D sınıfı sürücü belgesi ve ÖGG kimlik kartı şartı",
        application_method="e-Devlet",
        official_url="https://kariyerkapisi.gov.tr/ilan/a1",
        apply_url="https://kariyerkapisi.gov.tr/basvur/a1",
        published_date=today_tr - timedelta(days=5),
        start_date=datetime.combine(today_tr - timedelta(days=5), datetime.min.time()),
        end_date=datetime.combine(today_tr + timedelta(days=3), datetime.min.time()).replace(hour=17),
        status=ST_ACTIVE,
        eligibility=ATTENTION,
        eligibility_reasons="Özel şart var",
        verified=True,
        raw_text="İstanbul şoför özel şartlı ilan.",
        first_seen_at=now_naive - timedelta(days=5),
        last_seen_at=now_naive - timedelta(hours=12),
        provinces_json=json.dumps(["İstanbul"], ensure_ascii=False),
        kpss_codes_json=json.dumps(["P94"]),
        education_levels_json=json.dumps(["lise"]),
        min_score_numeric=75.0,
        has_special_conditions=True,
        updated_at=now_utc - timedelta(days=2),
    )

    # 3) Aktif (başvuru başlamadı) + KPSS şartsız + TÜRKİYE GENELİ + end_date=None + updated_at=None (fallback testi)
    l_nokpss = Listing(
        uid="s33-nokpss",
        source="iskur",
        external_id="n1",
        institution="DEVLET SU İŞLERİ",
        title="Türkiye Geneli Sürekli İşçi Alımı",
        positions_json="[]",
        position_summary="Sürekli İşçi",
        total_count="50",
        locations="Türkiye Geneli (Merkez / Taşra)",
        education_req="Lise mezunu",
        kpss_type="KPSS şartı aranmamaktadır",
        min_score="KPSS şartı aranmamaktadır",
        kpss_required="no",
        special_conditions="Genel başvuru şartları",
        application_method="İŞKUR e-Şube",
        official_url="https://esube.iskur.gov.tr/n1",
        apply_url="https://esube.iskur.gov.tr/n1",
        published_date=today_tr - timedelta(days=3),
        start_date=datetime.combine(today_tr + timedelta(days=1), datetime.min.time()),
        end_date=None,
        status=ST_UPCOMING,
        eligibility=ELIGIBLE,
        eligibility_reasons="KPSS şartsız lise",
        verified=True,
        raw_text="İŞKUR noter kurası sürekli işçi.",
        first_seen_at=now_naive - timedelta(days=3),
        last_seen_at=now_naive - timedelta(minutes=30),
        provinces_json=json.dumps([TURKIYE_GENELI_LABEL], ensure_ascii=False),
        kpss_codes_json=json.dumps(["NONE"]),
        education_levels_json=json.dumps(["lise"]),
        min_score_numeric=None,
        has_special_conditions=False,
        updated_at=None,  # updated_since fallback to last_seen_at test!
    )

    # 4) Geçmiş (süresi doldu) + Ankara
    l_past = Listing(
        uid="s33-past",
        source="resmigazete",
        external_id="p1",
        institution="MİLLÎ EĞİTİM BAKANLIĞI",
        title="Ankara Büro Personeli Alımı (Süresi Doldu)",
        positions_json="[]",
        position_summary="Büro Personeli",
        total_count="4",
        locations="Ankara",
        education_req="Lise mezunu",
        kpss_type="KPSS P94",
        min_score="70",
        kpss_required="yes",
        status=ST_EXPIRED,
        eligibility=ELIGIBLE,
        verified=True,
        end_date=datetime.combine(today_tr - timedelta(days=2), datetime.min.time()),
        first_seen_at=now_naive - timedelta(days=15),
        last_seen_at=now_naive - timedelta(days=3),
        provinces_json=json.dumps(["Ankara"], ensure_ascii=False),
        kpss_codes_json=json.dumps(["P94"]),
        education_levels_json=json.dumps(["lise"]),
        min_score_numeric=70.0,
        has_special_conditions=False,
        updated_at=now_utc - timedelta(days=3),
    )

    # 5) Manuel kontrol (uncertain)
    l_uncertain = Listing(
        uid="s33-uncertain",
        source="generic",
        external_id="unc1",
        institution="IĞDIR ÜNİVERSİTESİ",
        title="Iğdır Personel Duyurusu (Belirsiz)",
        locations="Iğdır",
        status=ST_ACTIVE,
        eligibility=UNCERTAIN,
        verified=True,
        first_seen_at=now_naive - timedelta(days=1),
        last_seen_at=now_naive - timedelta(days=1),
        provinces_json=json.dumps(["Iğdır"], ensure_ascii=False),
        kpss_codes_json="[]",
        education_levels_json="[]",
        has_special_conditions=False,
        updated_at=now_utc - timedelta(days=1),
    )

    # 6) Ineligible (Saf P3 Lisans) -> API listesinde ve detayda ASLA görünmemeli
    l_ineligible = Listing(
        uid="s33-ineligible",
        source="resmigazete",
        external_id="in1",
        institution="HAZİNE VE MALİYE BAKANLIĞI",
        title="Lisans Mühendis Alımı (KPSS P3)",
        status=ST_ACTIVE,
        eligibility=INELIGIBLE,
        verified=True,
        provinces_json=json.dumps(["Ankara"], ensure_ascii=False),
        kpss_codes_json=json.dumps(["P3"]),
        education_levels_json=json.dumps(["lisans"]),
        has_special_conditions=False,
        updated_at=now_utc,
    )

    # 7) Not a job (ihale) -> ASLA görünmemeli
    l_not_job = Listing(
        uid="s33-notjob",
        source="generic",
        external_id="nj1",
        institution="BELEDİYE",
        title="4734 İhale Duyurusu",
        status=ST_ACTIVE,
        eligibility=NOT_JOB,
        verified=True,
        updated_at=now_utc,
    )

    session.add_all([l_urgent, l_attention, l_nokpss, l_past, l_uncertain, l_ineligible, l_not_job])
    session.flush()

    # 8) Duplicate kayıt (duplicate_of = l_urgent.id) -> Ana listeden dışlanmalı
    l_dup = Listing(
        uid="s33-dup",
        source="resmigazete",
        external_id="dup1",
        duplicate_of=l_urgent.id,
        institution="SAĞLIK BAKANLIĞI",
        title="Şanlıurfa Destek Personeli (Mükerrer)",
        status=ST_ACTIVE,
        eligibility=ELIGIBLE,
        verified=True,
        provinces_json=json.dumps(["Şanlıurfa"], ensure_ascii=False),
        kpss_codes_json=json.dumps(["P94"]),
        education_levels_json=json.dumps(["lise"]),
        min_score_numeric=60.0,
        has_special_conditions=False,
        updated_at=now_utc,
    )
    session.add(l_dup)

    # ScanRun ve SourceStatus (meta testi için)
    session.add(
        ScanRun(
            trigger="schedule",
            started_at=now_naive - timedelta(minutes=15),
            finished_at=now_naive - timedelta(minutes=14),
            status="success",
            found_count=42,
            new_count=3,
            new_eligible_count=2,
            error_count=0,
            email_sent=False,
            log="INTERNAL_SENSITIVE_TRACE_DO_NOT_LEAK",
        )
    )
    session.add_all(
        [
            SourceStatus(name="kariyerkapisi", display_name="Kariyer Kapısı", last_status="ok", items_last_run=25),
            SourceStatus(name="iskur", display_name="İŞKUR", last_status="ok", items_last_run=10),
            SourceStatus(name="resmigazete", display_name="Resmî Gazete", last_status="error", last_error="timeout"),
            SourceStatus(name="ilangovtr", display_name="ilan.gov.tr", last_status="blocked", last_error="403"),
            SourceStatus(name="disabled_src", display_name="Pasif", last_status="disabled"),
        ]
    )
    session.commit()

    return {
        "urgent": l_urgent.id,
        "attention": l_attention.id,
        "nokpss": l_nokpss.id,
        "past": l_past.id,
        "uncertain": l_uncertain.id,
        "ineligible": l_ineligible.id,
        "not_job": l_not_job.id,
        "dup": l_dup.id,
    }


# ---------------------------------------------------------------------------
# 1. GET /api/v1/listings — Tüm sekmeler, filtreler, delta sync, sıralama, sayfalama
# ---------------------------------------------------------------------------
def test_listings_filtering_tabs_search_delta_sync_sort_and_pagination(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_url = f"sqlite:///{(tmp_path / 'stage33_listings.db').as_posix()}"
    command.upgrade(_make_alembic_config(db_url), "head")
    app, eng, SessionTesting = _make_app(monkeypatch, db_url)

    try:
        with SessionTesting() as s:
            ids = _seed_sample_dataset(s)

        with TestClient(app) as client:
            # Varsayılan tab=active -> urgent, attention, nokpss (3 ilan; dup, ineligible, not_job, uncertain, past hariç!)
            r_active = client.get("/api/v1/listings")
            assert r_active.status_code == 200
            body = r_active.json()
            assert body["total"] == 3
            assert body["disclaimer"] == INDEPENDENT_APP_DISCLAIMER
            assert "server_time_utc" in body
            returned_ids = [it["id"] for it in body["items"]]
            # deadline_asc sıralaması: urgent (1 gün) -> attention (3 gün) -> nokpss (end_date=None sonda!)
            assert returned_ids == [ids["urgent"], ids["attention"], ids["nokpss"]]
            assert body["items"][0]["days_remaining"] == 1
            assert body["items"][1]["days_remaining"] == 3
            assert body["items"][2]["days_remaining"] is None
            assert all(it["is_bookmarked"] is False for it in body["items"])

            # include_uncertain=true -> uncertain ilanı da gelir
            r_unc = client.get("/api/v1/listings?include_uncertain=true")
            assert r_unc.status_code == 200
            assert ids["uncertain"] in {it["id"] for it in r_unc.json()["items"]}

            # Sekmeler (new, approaching, urgent, nokpss, attention, past, all)
            assert [i["id"] for i in client.get("/api/v1/listings?tab=new").json()["items"]] == [ids["urgent"]]
            assert [i["id"] for i in client.get("/api/v1/listings?tab=approaching").json()["items"]] == [
                ids["urgent"],
                ids["attention"],
            ]
            assert [i["id"] for i in client.get("/api/v1/listings?tab=urgent").json()["items"]] == [ids["urgent"]]
            assert [i["id"] for i in client.get("/api/v1/listings?tab=nokpss").json()["items"]] == [ids["nokpss"]]
            assert [i["id"] for i in client.get("/api/v1/listings?tab=attention").json()["items"]] == [ids["attention"]]
            assert [i["id"] for i in client.get("/api/v1/listings?tab=past").json()["items"]] == [ids["past"]]
            assert client.get("/api/v1/listings?tab=all").json()["total"] == 4

            # Şehir filtresi (Türkçe karakterli + include_nationwide=true/false)
            r_city_inc = client.get("/api/v1/listings", params={"city": "şanlıurfa"})
            assert {i["id"] for i in r_city_inc.json()["items"]} == {ids["urgent"], ids["nokpss"]}

            r_city_only = client.get(
                "/api/v1/listings",
                params={"city": "ŞANLIURFA", "include_nationwide": "false"},
            )
            assert [i["id"] for i in r_city_only.json()["items"]] == [ids["urgent"]]

            # Kurum kısmi Türkçe araması
            r_inst = client.get("/api/v1/listings", params={"institution": "sağlık"})
            assert [i["id"] for i in r_inst.json()["items"]] == [ids["urgent"]]

            # KPSS puan türü filtresi
            assert {i["id"] for i in client.get("/api/v1/listings?kpss_type=P94").json()["items"]} == {
                ids["urgent"],
                ids["attention"],
            }
            assert [i["id"] for i in client.get("/api/v1/listings?kpss_type=NONE").json()["items"]] == [ids["nokpss"]]

            # max_min_score=65 -> 60.0 ve None dahil, 75.0 hariç
            assert {i["id"] for i in client.get("/api/v1/listings?max_min_score=65").json()["items"]} == {
                ids["urgent"],
                ids["nokpss"],
            }

            # include_special=false -> attention hariç
            assert {i["id"] for i in client.get("/api/v1/listings?include_special=false").json()["items"]} == {
                ids["urgent"],
                ids["nokpss"],
            }

            # q Türkçe metin araması (başlık/kurum/pozisyon/şehir)
            assert [i["id"] for i in client.get("/api/v1/listings", params={"q": "HİZMETLİ"}).json()["items"]] == [
                ids["urgent"]
            ]
            assert [i["id"] for i in client.get("/api/v1/listings", params={"q": "düzce"}).json()["items"]] == [
                ids["urgent"]
            ]

            # updated_since delta sync (updated_at NULL ise last_seen_at fallback!)
            since = (datetime.now(timezone.utc) - timedelta(hours=4)).isoformat()
            r_delta = client.get("/api/v1/listings", params={"tab": "all", "updated_since": since})
            assert r_delta.status_code == 200
            assert {i["id"] for i in r_delta.json()["items"]} == {ids["urgent"], ids["nokpss"]}

            # Sıralama: newest ve updated_desc
            r_newest = client.get("/api/v1/listings?sort=newest")
            assert [i["id"] for i in r_newest.json()["items"]] == [
                ids["urgent"],
                ids["nokpss"],
                ids["attention"],
            ]
            r_upd = client.get("/api/v1/listings?sort=updated_desc")
            assert r_upd.json()["items"][0]["id"] == ids["nokpss"]  # last_seen_at 30 dk önce

            # Sayfalama (limit=2, page=1 & page=2)
            p1 = client.get("/api/v1/listings?limit=2&page=1").json()
            assert len(p1["items"]) == 2
            assert p1["total"] == 3 and p1["pages"] == 2 and p1["has_next"] is True
            p2 = client.get("/api/v1/listings?limit=2&page=2").json()
            assert len(p2["items"]) == 1 and p2["has_next"] is False
    finally:
        eng.dispose()
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 2. GET /api/v1/listings/{id} + Opsiyonel Bearer + Geçersiz Token 401
# ---------------------------------------------------------------------------
def test_listing_detail_optional_auth_and_invalid_token_401(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_url = f"sqlite:///{(tmp_path / 'stage33_detail.db').as_posix()}"
    command.upgrade(_make_alembic_config(db_url), "head")
    app, eng, SessionTesting = _make_app(monkeypatch, db_url)

    try:
        with SessionTesting() as s:
            ids = _seed_sample_dataset(s)

        with TestClient(app) as client:
            # Girişsiz detay -> 200, raw_text varsayılan None, positions dolu, disclaimer var
            r_det = client.get(f"/api/v1/listings/{ids['urgent']}")
            assert r_det.status_code == 200
            d = r_det.json()
            assert d["id"] == ids["urgent"]
            assert d["is_bookmarked"] is False
            assert d["raw_text"] is None
            assert len(d["positions"]) == 1
            assert d["education_req"] == "Ortaöğretim mezunu"
            assert d["disclaimer"] == INDEPENDENT_APP_DISCLAIMER
            assert "doğrulanmıştır" in d["official_source_notice"]

            # include_raw_text=true -> raw_text dahil edilir
            r_raw = client.get(f"/api/v1/listings/{ids['urgent']}?include_raw_text=true")
            assert r_raw.status_code == 200
            assert "Şanlıurfa ve Düzce hizmetli alımı" in (r_raw.json()["raw_text"] or "")

            # Olmayan, ineligible ve not_job ID -> 404
            assert client.get("/api/v1/listings/999999").status_code == 404
            assert client.get(f"/api/v1/listings/{ids['ineligible']}").status_code == 404
            assert client.get(f"/api/v1/listings/{ids['not_job']}").status_code == 404

            # Geçersiz/bozuk Authorization başlığı sessizce yoksayılmamalı -> 401!
            assert client.get("/api/v1/listings", headers={"Authorization": "Bearer invalid.jwt.token"}).status_code == 401
            assert client.get(
                f"/api/v1/listings/{ids['urgent']}",
                headers={"Authorization": "Bearer invalid.jwt.token"},
            ).status_code == 401
            assert client.get("/api/v1/listings", headers={"Authorization": "Basic dXNlcjpwYXNz"}).status_code == 401

            # Geçerli Bearer token + favori ekleme -> hem listede hem detayda is_bookmarked=True
            token = _register_and_login(client, "aday.det@example.com", "GucluParola123", "Aday Detay")
            headers = {"Authorization": f"Bearer {token}"}
            assert client.post(f"/api/v1/bookmarks/{ids['urgent']}", headers=headers).status_code == 201

            r_det_auth = client.get(f"/api/v1/listings/{ids['urgent']}", headers=headers)
            assert r_det_auth.status_code == 200
            assert r_det_auth.json()["is_bookmarked"] is True

            r_list_auth = client.get("/api/v1/listings", headers=headers)
            by_id = {it["id"]: it["is_bookmarked"] for it in r_list_auth.json()["items"]}
            assert by_id[ids["urgent"]] is True
            assert by_id[ids["attention"]] is False
    finally:
        eng.dispose()
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 3. GET /api/v1/meta
# ---------------------------------------------------------------------------
def test_meta_endpoint_provinces_counts_last_scan_sources_and_disclaimer(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_url = f"sqlite:///{(tmp_path / 'stage33_meta.db').as_posix()}"
    command.upgrade(_make_alembic_config(db_url), "head")
    app, eng, SessionTesting = _make_app(monkeypatch, db_url)

    try:
        with SessionTesting() as s:
            _seed_sample_dataset(s)

        with TestClient(app) as client:
            r = client.get("/api/v1/meta")
            assert r.status_code == 200
            data = r.json()
            assert len(data["provinces"]) == 81
            assert "Şanlıurfa" in data["provinces"] and "Iğdır" in data["provinces"]
            assert data["kpss_types"] == ["P94", "P93", "P3", "NONE"]
            assert set(data["institutions"]) == {
                "ADALET BAKANLIĞI",
                "DEVLET SU İŞLERİ",
                "SAĞLIK BAKANLIĞI",
            }
            assert data["counts"] == {
                "active": 3,
                "new": 1,
                "approaching": 2,
                "urgent": 1,
                "nokpss": 1,
                "attention": 1,
                "past": 1,
            }
            assert data["last_scan"]["status"] == "success"
            assert data["last_scan"]["found_count"] == 42
            assert "INTERNAL_SENSITIVE_TRACE" not in r.text
            assert data["sources_summary"] == {"total": 5, "healthy": 2, "failing": 2, "other": 1}
            assert data["disclaimer"] == INDEPENDENT_APP_DISCLAIMER
    finally:
        eng.dispose()
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 4. /api/v1/bookmarks/* — CRUD, 401/404/409/422 ve IDOR İzolasyonu
# ---------------------------------------------------------------------------
def test_bookmarks_crud_and_idor_isolation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_url = f"sqlite:///{(tmp_path / 'stage33_bookmarks.db').as_posix()}"
    command.upgrade(_make_alembic_config(db_url), "head")
    app, eng, SessionTesting = _make_app(monkeypatch, db_url)

    try:
        with SessionTesting() as s:
            ids = _seed_sample_dataset(s)

        with TestClient(app) as client:
            # Kimliksiz istekler -> 401
            assert client.get("/api/v1/bookmarks").status_code == 401
            assert client.post(f"/api/v1/bookmarks/{ids['urgent']}").status_code == 401
            assert client.patch(f"/api/v1/bookmarks/{ids['urgent']}", json={"note": "x"}).status_code == 401
            assert client.delete(f"/api/v1/bookmarks/{ids['urgent']}").status_code == 401

            tok_a = _register_and_login(client, "usera.bm@example.com", "GucluParola123", "Kullanıcı A")
            tok_b = _register_and_login(client, "userb.bm@example.com", "GucluParola456", "Kullanıcı B")
            hdr_a = {"Authorization": f"Bearer {tok_a}"}
            hdr_b = {"Authorization": f"Bearer {tok_b}"}

            # Ekleme (201) + Cache-Control: no-store + X-RateLimit-Limit
            r_add = client.post(
                f"/api/v1/bookmarks/{ids['urgent']}",
                headers=hdr_a,
                json={"note": "Son başvuru tarihini kaçırma"},
            )
            assert r_add.status_code == 201
            assert "no-store" in r_add.headers.get("cache-control", "")
            assert "x-ratelimit-limit" in r_add.headers
            assert r_add.json()["note"] == "Son başvuru tarihini kaçırma"
            assert r_add.json()["listing"]["is_bookmarked"] is True

            # Mükerrer favori -> 409 Conflict
            assert client.post(f"/api/v1/bookmarks/{ids['urgent']}", headers=hdr_a).status_code == 409

            # Olmayan veya ineligible ilan -> 404
            assert client.post("/api/v1/bookmarks/999999", headers=hdr_a).status_code == 404
            assert client.post(f"/api/v1/bookmarks/{ids['ineligible']}", headers=hdr_a).status_code == 404

            # Fazla alan (extra="forbid") -> 422
            assert client.post(
                f"/api/v1/bookmarks/{ids['attention']}",
                headers=hdr_a,
                json={"note": "ok", "user_id": "forged"},
            ).status_code == 422

            # Listeleme (A görür, B görmez)
            r_list_a = client.get("/api/v1/bookmarks", headers=hdr_a)
            assert r_list_a.status_code == 200
            assert r_list_a.json()["total"] == 1
            assert client.get("/api/v1/bookmarks", headers=hdr_b).json()["total"] == 0

            # IDOR koruması: B, A'nın favorisini güncelleyemez veya silemez (404)
            assert client.patch(
                f"/api/v1/bookmarks/{ids['urgent']}",
                headers=hdr_b,
                json={"note": "Saldırı notu"},
            ).status_code == 404
            assert client.delete(f"/api/v1/bookmarks/{ids['urgent']}", headers=hdr_b).status_code == 404

            # A'nın favorisi bozulmamış ve A kendi notunu güncelleyebiliyor
            r_upd = client.patch(
                f"/api/v1/bookmarks/{ids['urgent']}",
                headers=hdr_a,
                json={"note": "Evraklar hazırlandı"},
            )
            assert r_upd.status_code == 200
            assert r_upd.json()["note"] == "Evraklar hazırlandı"

            # A kendi favorisini siler -> ikinci silme 404
            r_del = client.delete(f"/api/v1/bookmarks/{ids['urgent']}", headers=hdr_a)
            assert r_del.status_code == 200
            assert r_del.json()["listing_id"] == ids["urgent"]
            assert client.delete(f"/api/v1/bookmarks/{ids['urgent']}", headers=hdr_a).status_code == 404
            assert client.get("/api/v1/bookmarks", headers=hdr_a).json()["total"] == 0
    finally:
        eng.dispose()
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 5. /api/v1/preferences — Varsayılanlar, PUT, Doğrulama (422), İzolasyon, no-store
# ---------------------------------------------------------------------------
def test_preferences_defaults_put_validation_isolation_and_no_store(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_url = f"sqlite:///{(tmp_path / 'stage33_prefs.db').as_posix()}"
    command.upgrade(_make_alembic_config(db_url), "head")
    app, eng, _ = _make_app(monkeypatch, db_url)

    try:
        with TestClient(app) as client:
            assert client.get("/api/v1/preferences").status_code == 401
            assert client.put("/api/v1/preferences", json={"kpss_types": ["P94"]}).status_code == 401

            tok_a = _register_and_login(client, "usera.pref@example.com", "GucluParola123", "Tercih A")
            tok_b = _register_and_login(client, "userb.pref@example.com", "GucluParola456", "Tercih B")
            hdr_a = {"Authorization": f"Bearer {tok_a}"}
            hdr_b = {"Authorization": f"Bearer {tok_b}"}

            # İlk GET -> kayıt yokken güvenli varsayılanlar + Cache-Control: no-store
            r_def = client.get("/api/v1/preferences", headers=hdr_a)
            assert r_def.status_code == 200
            assert "no-store" in r_def.headers.get("cache-control", "")
            assert r_def.json() == {
                "cities": [],
                "kpss_types": ["P94", "NONE"],
                "user_kpss_score": None,
                "include_special_conditions": True,
                "notify_new_listings": True,
                "notify_deadline_3d": True,
                "notify_deadline_1d": True,
                "notify_cancellations": True,
                "digest_hour": 9,
                "timezone": "Europe/Istanbul",
                "updated_at": None,
            }

            # Geçerli PUT -> normalize edilir ve kalıcı kaydedilir
            r_put = client.put(
                "/api/v1/preferences",
                headers=hdr_a,
                json={
                    "cities": ["şanlıurfa", "İstanbul", "TÜRKİYE GENELİ", "Şanlıurfa"],
                    "kpss_types": ["p94", "none", "P94"],
                    "user_kpss_score": 81.75,
                    "include_special_conditions": False,
                    "notify_new_listings": True,
                    "notify_deadline_3d": True,
                    "notify_deadline_1d": False,
                    "notify_cancellations": True,
                    "digest_hour": 8,
                    "timezone": "Europe/Istanbul",
                },
            )
            assert r_put.status_code == 200
            p = r_put.json()
            assert p["cities"] == ["Şanlıurfa", "İstanbul", "TÜRKİYE GENELİ"]
            assert p["kpss_types"] == ["P94", "NONE"]
            assert p["user_kpss_score"] == 81.75
            assert p["include_special_conditions"] is False
            assert p["notify_deadline_1d"] is False
            assert p["digest_hour"] == 8
            assert p["updated_at"] is not None

            # Kalıcılık + Kullanıcı B izolasyonu
            assert client.get("/api/v1/preferences", headers=hdr_a).json()["cities"] == [
                "Şanlıurfa",
                "İstanbul",
                "TÜRKİYE GENELİ",
            ]
            assert client.get("/api/v1/preferences", headers=hdr_b).json()["cities"] == []

            # Doğrulama reddi (422): geçersiz şehir, boş/geçersiz KPSS, geçersiz timezone, saat, extra alan
            bad_payloads = [
                {"cities": ["Atlantis"], "kpss_types": ["P94"]},
                {"cities": [], "kpss_types": []},
                {"cities": [], "kpss_types": ["P99"]},
                {"cities": [], "kpss_types": ["P94"], "timezone": "Mars/Olympus"},
                {"cities": [], "kpss_types": ["P94"], "digest_hour": 24},
                {"cities": [], "kpss_types": ["P94"], "user_kpss_score": 105.0},
                {"cities": [], "kpss_types": ["P94"], "role": "admin"},
            ]
            for bad in bad_payloads:
                r_bad = client.put("/api/v1/preferences", headers=hdr_a, json=bad)
                assert r_bad.status_code == 422, f"422 bekleniyordu ({bad}): {r_bad.status_code}"
    finally:
        eng.dispose()
        clear_settings_cache()


# ---------------------------------------------------------------------------
# 6. PostgreSQL 16 Uçtan Uca Entegrasyon + OpenAPI Şema Doğrulaması
# ---------------------------------------------------------------------------
def test_stage3_3_postgres_e2e_listings_meta_bookmarks_preferences_and_openapi(
    monkeypatch: pytest.MonkeyPatch,
):
    pg_url = _get_pg_test_url()
    _reset_pg_schema(pg_url)
    command.upgrade(_make_alembic_config(pg_url), "head")

    app, eng, SessionTesting = _make_app(monkeypatch, pg_url)
    try:
        with SessionTesting() as s:
            ids = _seed_sample_dataset(s)

        with TestClient(app) as client:
            tok_a = _register_and_login(client, "pg.usera@example.com", "GucluParola123", "PG Aday A")
            tok_b = _register_and_login(client, "pg.userb@example.com", "GucluParola456", "PG Aday B")
            hdr_a = {"Authorization": f"Bearer {tok_a}"}
            hdr_b = {"Authorization": f"Bearer {tok_b}"}

            # PostgreSQL 16 üzerinde listings + meta + bookmarks + preferences uçtan uca akışı
            assert client.get("/api/v1/meta").json()["counts"]["active"] == 3

            r_bm = client.post(
                f"/api/v1/bookmarks/{ids['urgent']}",
                headers=hdr_a,
                json={"note": "PG16 favori testi"},
            )
            assert r_bm.status_code == 201

            r_list_a = client.get("/api/v1/listings?city=şanlıurfa", headers=hdr_a)
            assert r_list_a.status_code == 200
            by_id_a = {it["id"]: it["is_bookmarked"] for it in r_list_a.json()["items"]}
            assert by_id_a[ids["urgent"]] is True
            assert by_id_a[ids["nokpss"]] is False

            # User B için is_bookmarked False ve A'nın favorisini silemez (404)
            r_det_b = client.get(f"/api/v1/listings/{ids['urgent']}", headers=hdr_b)
            assert r_det_b.status_code == 200 and r_det_b.json()["is_bookmarked"] is False
            assert client.delete(f"/api/v1/bookmarks/{ids['urgent']}", headers=hdr_b).status_code == 404

            r_pref = client.put(
                "/api/v1/preferences",
                headers=hdr_a,
                json={
                    "cities": ["Düzce", "Iğdır"],
                    "kpss_types": ["P94", "NONE"],
                    "user_kpss_score": 72.5,
                    "digest_hour": 9,
                    "timezone": "Europe/Istanbul",
                },
            )
            assert r_pref.status_code == 200
            assert client.get("/api/v1/preferences", headers=hdr_a).json()["cities"] == ["Düzce", "Iğdır"]

            # OpenAPI şemasında tüm yeni uç noktalar temiz ve eksiksiz olmalı
            spec = client.get("/openapi.json").json()
            paths = spec["paths"]
            expected_new = {
                "/api/v1/listings": {"get"},
                "/api/v1/listings/{listing_id}": {"get"},
                "/api/v1/meta": {"get"},
                "/api/v1/bookmarks": {"get"},
                "/api/v1/bookmarks/{listing_id}": {"post", "patch", "delete"},
                "/api/v1/preferences": {"get", "put"},
            }
            for path, methods in expected_new.items():
                assert path in paths, f"OpenAPI'de eksik yol: {path}"
                assert methods.issubset({m.lower() for m in paths[path].keys()})
            assert "/dashboard" not in paths
            assert '"password_hash"' not in json.dumps(spec.get("components", {}).get("schemas", {}))
    finally:
        eng.dispose()
        clear_settings_cache()
