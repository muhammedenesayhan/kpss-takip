"""Aşama 5.6 — Kurum Bazlı Gruplama ve Kurum Detay (Pozisyonlar & İller) API Testleri.

Kapsam (SQLite ve izole PostgreSQL 16):
1. GET /api/v1/institutions: kurum gruplama, duplicate/not_job/ineligible dışlama,
   pozisyon & kontenjan & il sayımı, şehir/KPSS/taban puan/özel şart/Türkçe arama,
   sıralama ve sayfalama (has_next).
2. GET /api/v1/institutions/detail?name=...: Türkçe ve '/' içeren kurum adları,
   ayrı positions[] ve provinces[] (TÜRKİYE GENELİ üstte + alfabetik), Bearer ile
   is_bookmarked doğruluğu ve bilinmeyen kurumda 404.
3. OpenAPI (34 yol, 0 sır sızıntısı) ve Alembic 0007 (0 fark) doğrulaması.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config as AlembicConfig
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from app.core.config import clear_settings_cache, get_api_settings
from app.core.database import get_db, get_db_engine
from app.db import create_db_engine
from app.main import create_app
from app.models import (
    ATTENTION,
    ELIGIBLE,
    INELIGIBLE,
    NOT_JOB,
    ST_ACTIVE,
    Listing,
    utcnow_naive,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ALEMBIC_INI = PROJECT_ROOT / "alembic.ini"
REV_0007 = "0007_add_auth_action_tokens"
TEST_JWT_SECRET = "stage5-6-institutions-api-jwt-secret-key-556677889900"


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


def _make_isolated_app(db_url: str, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("RUN_SCHEDULER", "false")
    monkeypatch.setenv("CATCH_UP_MISSED_RUN", "false")
    monkeypatch.setenv("ENABLE_LEGACY_NOTIFICATIONS", "false")
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_JWT_SECRET)
    monkeypatch.setenv("RATE_LIMIT_GENERAL_PER_MIN", "500")
    clear_settings_cache()

    eng = create_db_engine(db_url)
    SessionTesting = sessionmaker(bind=eng, autoflush=False, autocommit=False, expire_on_commit=False)
    app = create_app(get_api_settings())

    def _override_get_db():
        db = SessionTesting()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_db_engine] = lambda: eng
    return app, eng, SessionTesting


def _seed_sample_data(session) -> dict[str, int]:
    now = utcnow_naive()
    soon = now + timedelta(days=2)
    later = now + timedelta(days=12)

    saglik_1 = Listing(
        uid="inst-saglik-1",
        source="kariyer_kapisi",
        external_id="ext-saglik-1",
        fingerprint="fp-inst-saglik-1",
        institution="T.C. Sağlık Bakanlığı / Halk Sağlığı",
        title="2026 Sözleşmeli Destek ve Büro Personeli Alımı",
        positions_json=json.dumps(
            [
                {"title": "Büro Personeli", "count": "15", "location": "Ankara"},
                {"title": "Destek Personeli", "count": "10", "location": "İstanbul"},
            ],
            ensure_ascii=False,
        ),
        position_summary="Büro Personeli, Destek Personeli",
        total_count="25 kişi",
        locations="Ankara, İstanbul",
        provinces_json=json.dumps(["Ankara", "İstanbul"], ensure_ascii=False),
        kpss_type="KPSS P94",
        kpss_codes_json=json.dumps(["P94"]),
        education_levels_json=json.dumps(["lise"]),
        min_score="65",
        min_score_numeric=65.0,
        kpss_required="yes",
        has_special_conditions=False,
        status=ST_ACTIVE,
        eligibility=ELIGIBLE,
        verified=True,
        end_date=soon,
        official_url="https://kariyerkapisi.cbiko.gov.tr/ilan/saglik-1",
        updated_at=datetime.now(timezone.utc),
    )
    saglik_2 = Listing(
        uid="inst-saglik-2",
        source="kariyer_kapisi",
        external_id="ext-saglik-2",
        fingerprint="fp-inst-saglik-2",
        institution="T.C. Sağlık Bakanlığı / Halk Sağlığı",
        title="81 İl Sürekli İşçi ve Şoför Alımı",
        positions_json=json.dumps(
            [{"title": "Şoför (Özel Şartlı)", "count": "30"}],
            ensure_ascii=False,
        ),
        position_summary="Şoför",
        total_count="30 kişi",
        locations="Türkiye Geneli",
        provinces_json=json.dumps(["TÜRKİYE GENELİ"], ensure_ascii=False),
        kpss_type="KPSS Şartsız",
        kpss_codes_json=json.dumps(["NONE"]),
        education_levels_json=json.dumps(["lise"]),
        min_score="",
        min_score_numeric=None,
        kpss_required="no",
        has_special_conditions=True,
        status=ST_ACTIVE,
        eligibility=ATTENTION,
        verified=True,
        end_date=later,
        official_url="https://esube.iskur.gov.tr/ilan/saglik-2",
        updated_at=datetime.now(timezone.utc),
    )
    adalet = Listing(
        uid="inst-adalet-1",
        source="kariyer_kapisi",
        external_id="ext-adalet-1",
        fingerprint="fp-inst-adalet-1",
        institution="Adalet Bakanlığı",
        title="Zabıt Katibi Alımı",
        positions_json="[]",
        position_summary="Zabıt Katibi, Mübaşir",
        total_count="20 kişi",
        locations="İzmir, Bursa",
        provinces_json=json.dumps(["İzmir", "Bursa"], ensure_ascii=False),
        kpss_type="KPSS P94",
        kpss_codes_json=json.dumps(["P94"]),
        education_levels_json=json.dumps(["lise"]),
        min_score="70",
        min_score_numeric=70.0,
        kpss_required="yes",
        has_special_conditions=False,
        status=ST_ACTIVE,
        eligibility=ELIGIBLE,
        verified=True,
        end_date=later + timedelta(days=3),
        official_url="https://pgm.adalet.gov.tr/ilan/1",
        updated_at=datetime.now(timezone.utc),
    )
    dsi = Listing(
        uid="inst-dsi-1",
        source="iskur",
        external_id="ext-dsi-1",
        fingerprint="fp-inst-dsi-1",
        institution="DSİ Genel Müdürlüğü",
        title="KPSS Şartsız Teknisyen İşçi Alımı",
        positions_json="[]",
        position_summary="Elektrik Teknisyeni",
        total_count="5 kişi",
        locations="Konya",
        provinces_json=json.dumps(["Konya"], ensure_ascii=False),
        kpss_type="KPSS Şartsız",
        kpss_codes_json=json.dumps(["NONE"]),
        education_levels_json=json.dumps(["lise"]),
        min_score="",
        min_score_numeric=None,
        kpss_required="no",
        has_special_conditions=False,
        status=ST_ACTIVE,
        eligibility=ELIGIBLE,
        verified=True,
        end_date=later + timedelta(days=5),
        official_url="https://www.dsi.gov.tr/ilan/1",
        updated_at=datetime.now(timezone.utc),
    )
    # Dışlanması gereken kayıtlar (ineligible + not_job + duplicate)
    ineligible = Listing(
        uid="inst-ineligible",
        source="osym",
        external_id="ext-ineligible",
        fingerprint="fp-ineligible",
        institution="Lisans Kurumu",
        title="Yalnızca KPSS P3 Mühendis Alımı",
        provinces_json=json.dumps(["Ankara"]),
        kpss_codes_json=json.dumps(["P3"]),
        status=ST_ACTIVE,
        eligibility=INELIGIBLE,
        verified=True,
        official_url="https://example.gov.tr/p3",
    )
    not_job = Listing(
        uid="inst-notjob",
        source="resmi_gazete",
        external_id="ext-notjob",
        fingerprint="fp-notjob",
        institution="İhale Kurumu",
        title="Yapım İşi İhale İlanı",
        provinces_json=json.dumps(["Ankara"]),
        kpss_codes_json=json.dumps(["NONE"]),
        status=ST_ACTIVE,
        eligibility=NOT_JOB,
        verified=True,
        official_url="https://example.gov.tr/ihale",
    )

    session.add_all([saglik_1, saglik_2, adalet, dsi, ineligible, not_job])
    session.flush()

    duplicate = Listing(
        uid="inst-saglik-dup",
        source="resmi_gazete",
        external_id="ext-saglik-dup",
        fingerprint="fp-inst-saglik-dup",
        duplicate_of=saglik_1.id,
        institution="T.C. Sağlık Bakanlığı / Halk Sağlığı",
        title="Mükerrer Sağlık İlanı",
        provinces_json=json.dumps(["Ankara"]),
        kpss_codes_json=json.dumps(["P94"]),
        status=ST_ACTIVE,
        eligibility=ELIGIBLE,
        verified=True,
        official_url="https://www.resmigazete.gov.tr/dup",
    )
    session.add(duplicate)
    session.commit()
    return {
        "saglik_1": saglik_1.id,
        "saglik_2": saglik_2.id,
        "adalet": adalet.id,
        "dsi": dsi.id,
    }


@pytest.mark.parametrize("backend", ["sqlite", "postgres"])
def test_institutions_grouping_filters_sorting_pagination_and_detail(
    backend: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    if backend == "sqlite":
        db_url = f"sqlite:///{(tmp_path / 'institutions_5_6.db').as_posix()}"
    else:
        db_url = _get_pg_test_url()
        _reset_pg_schema(db_url)

    command.upgrade(_make_alembic_config(db_url), "head")
    app, eng, SessionTesting = _make_isolated_app(db_url, monkeypatch)

    try:
        with SessionTesting() as s:
            ids = _seed_sample_data(s)

        with TestClient(app) as client:
            # 1) Varsayılan kurum listesi: yalnızca 3 geçerli kurum (ineligible/not_job/duplicate hariç)
            r_list = client.get("/api/v1/institutions")
            assert r_list.status_code == 200
            body = r_list.json()
            assert body["total"] == 3
            assert body["has_next"] is False
            inst_names = [it["institution"] for it in body["items"]]
            assert inst_names == [
                "T.C. Sağlık Bakanlığı / Halk Sağlığı",
                "Adalet Bakanlığı",
                "DSİ Genel Müdürlüğü",
            ]

            saglik_card = body["items"][0]
            assert saglik_card["listing_count"] == 2
            assert saglik_card["position_count"] == 3  # Büro Personeli, Destek Personeli, Şoför
            assert saglik_card["total_quota_summary"] == "55 kişi"
            assert saglik_card["is_nationwide"] is True
            assert saglik_card["provinces"][0] == "TÜRKİYE GENELİ"
            assert set(saglik_card["provinces"]) == {"TÜRKİYE GENELİ", "Ankara", "İstanbul"}
            assert saglik_card["kpss_codes"] == ["P94", "NONE"]
            assert saglik_card["min_score_numeric"] == 65.0
            assert saglik_card["has_special_conditions"] is True
            assert saglik_card["verified_all"] is True

            # 2) Sayfalama (limit=2 -> sayfa 1 has_next=True, sayfa 2 kalan 1 kurum)
            r_p1 = client.get("/api/v1/institutions", params={"limit": 2, "page": 1, "sort": "name_asc"})
            assert r_p1.status_code == 200
            assert r_p1.json()["has_next"] is True
            assert len(r_p1.json()["items"]) == 2
            assert r_p1.json()["items"][0]["institution"] == "Adalet Bakanlığı"

            r_p2 = client.get("/api/v1/institutions", params={"limit": 2, "page": 2, "sort": "name_asc"})
            assert r_p2.status_code == 200
            assert r_p2.json()["has_next"] is False
            assert len(r_p2.json()["items"]) == 1

            # 3) Filtreler: şehir (include_nationwide=false), kpss_type=NONE, max_min_score=67, Türkçe q
            r_city = client.get(
                "/api/v1/institutions",
                params={"city": "Konya", "include_nationwide": "false"},
            )
            assert r_city.status_code == 200
            assert [x["institution"] for x in r_city.json()["items"]] == ["DSİ Genel Müdürlüğü"]

            r_nokpss = client.get("/api/v1/institutions", params={"kpss_type": "NONE"})
            assert r_nokpss.status_code == 200
            assert {x["institution"] for x in r_nokpss.json()["items"]} == {
                "T.C. Sağlık Bakanlığı / Halk Sağlığı",
                "DSİ Genel Müdürlüğü",
            }

            r_score = client.get("/api/v1/institutions", params={"max_min_score": 67.0})
            assert r_score.status_code == 200
            assert "Adalet Bakanlığı" not in {x["institution"] for x in r_score.json()["items"]}

            r_q = client.get("/api/v1/institutions", params={"q": "zabıt"})
            assert r_q.status_code == 200
            assert [x["institution"] for x in r_q.json()["items"]] == ["Adalet Bakanlığı"]

            r_nospecial = client.get("/api/v1/institutions", params={"include_special": "false"})
            assert r_nospecial.status_code == 200
            saglik_nospecial = next(
                x for x in r_nospecial.json()["items"] if "Sağlık" in x["institution"]
            )
            assert saglik_nospecial["listing_count"] == 1
            assert saglik_nospecial["has_special_conditions"] is False

            # 4) Kullanıcı kaydı + favori ekleme -> Kurum Detayında is_bookmarked + ayrı positions & provinces
            r_reg = client.post(
                "/api/v1/auth/register",
                json={
                    "email": "inst-user@example.com",
                    "password": "GucluParola2026!",
                    "full_name": "Kurum Adayı",
                },
            )
            assert r_reg.status_code == 201
            r_login = client.post(
                "/api/v1/auth/login",
                json={"email": "inst-user@example.com", "password": "GucluParola2026!"},
            )
            token = r_login.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}

            r_bm = client.post(f"/api/v1/bookmarks/{ids['saglik_1']}", headers=headers)
            assert r_bm.status_code == 201

            r_detail = client.get(
                "/api/v1/institutions/detail",
                params={"name": "T.C. Sağlık Bakanlığı / Halk Sağlığı"},
                headers=headers,
            )
            assert r_detail.status_code == 200
            detail = r_detail.json()
            assert detail["summary"]["institution"] == "T.C. Sağlık Bakanlığı / Halk Sağlığı"
            assert detail["summary"]["listing_count"] == 2
            assert detail["summary"]["position_count"] == 3

            # Ayrı pozisyonlar listesi
            pos_titles = [p["position_title"] for p in detail["positions"]]
            assert pos_titles == ["Büro Personeli", "Destek Personeli", "Şoför (Özel Şartlı)"]
            assert detail["positions"][0]["is_bookmarked"] is True
            assert detail["positions"][0]["listing_id"] == ids["saglik_1"]
            assert detail["positions"][2]["is_bookmarked"] is False
            assert detail["positions"][2]["listing_id"] == ids["saglik_2"]

            # Ayrı iller listesi (TÜRKİYE GENELİ en üstte, ardından alfabetik Ankara, İstanbul)
            provs = detail["provinces"]
            assert [p["province"] for p in provs] == ["TÜRKİYE GENELİ", "Ankara", "İstanbul"]
            assert provs[0]["is_nationwide"] is True
            assert provs[0]["position_count"] == 1
            assert provs[1]["position_count"] == 1
            assert provs[2]["position_count"] == 1

            # Adalet Bakanlığı (positions_json boş -> position_summary ayrıştırması)
            r_adalet = client.get("/api/v1/institutions/detail", params={"name": "Adalet Bakanlığı"})
            assert r_adalet.status_code == 200
            assert [p["position_title"] for p in r_adalet.json()["positions"]] == [
                "Zabıt Katibi",
                "Mübaşir",
            ]
            assert [p["province"] for p in r_adalet.json()["provinces"]] == ["Bursa", "İzmir"]

            # Bilinmeyen kurum -> 404
            r_404 = client.get("/api/v1/institutions/detail", params={"name": "Olmayan Kurum"})
            assert r_404.status_code == 404
    finally:
        eng.dispose()


def test_stage5_6_openapi_includes_institutions_and_alembic_0007_unchanged(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_url = f"sqlite:///{(tmp_path / 'openapi_5_6.db').as_posix()}"
    cfg = _make_alembic_config(db_url)
    command.upgrade(cfg, "head")
    command.check(cfg)

    eng_check = create_db_engine(db_url)
    try:
        with eng_check.connect() as conn:
            assert conn.execute(text("SELECT version_num FROM alembic_version")).scalar() == REV_0007
    finally:
        eng_check.dispose()

    app, eng, _ = _make_isolated_app(db_url, monkeypatch)
    try:
        with TestClient(app) as client:
            spec = client.get("/openapi.json").json()
            paths = set(spec["paths"].keys())
            assert "/api/v1/institutions" in paths
            assert "/api/v1/institutions/detail" in paths
            assert len(paths) == 34

            schemas = spec.get("components", {}).get("schemas", {})
            for schema_def in schemas.values():
                props = set(schema_def.get("properties", {}).keys())
                assert "password_hash" not in props
                assert "token_hash" not in props
            assert "/dashboard" not in paths
            assert "/legal/privacy" not in paths
    finally:
        eng.dispose()
