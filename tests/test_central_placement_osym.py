"""ÖSYM KPSS-2026/2 Merkezi Yerleştirme (11 PDF -> JSON + /api/v1/central-placement/*) Testleri."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import clear_settings_cache, get_api_settings
from app.main import create_app
from app.services.central_placement_service import load_central_placement_bundle
from scripts.parse_osym_central_placement import (
    ALLOWED_CATEGORIES,
    DEFAULT_ANDROID_OUTPUT,
    DEFAULT_BACKEND_OUTPUT,
    verify_bundle_integrity,
)


def _build_client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("API_DOCS_ENABLED", "true")
    monkeypatch.setenv("RUN_SCHEDULER", "false")
    monkeypatch.setenv("CATCH_UP_MISSED_RUN", "false")
    monkeypatch.setenv("ENABLE_LEGACY_NOTIFICATIONS", "false")
    monkeypatch.setenv("RATE_LIMIT_GENERAL_PER_MIN", "500")
    clear_settings_cache()
    app = create_app(get_api_settings())
    return TestClient(app)


def test_compiled_central_placement_json_integrity_and_android_asset_parity():
    assert DEFAULT_BACKEND_OUTPUT.is_file(), "Backend JSON veri seti eksik"
    assert DEFAULT_ANDROID_OUTPUT.is_file(), "Android offline asset JSON veri seti eksik"

    backend_bytes = DEFAULT_BACKEND_OUTPUT.read_bytes()
    android_bytes = DEFAULT_ANDROID_OUTPUT.read_bytes()
    assert backend_bytes == android_bytes, "Backend ve Android JSON dosyaları bire bir aynı olmalıdır"

    bundle = json.loads(backend_bytes.decode("utf-8"))
    assert verify_bundle_integrity(bundle) == []

    assert bundle["schema_version"] == 1
    assert bundle["period_code"] == "KPSS-2026/2"
    assert bundle["start_date"] == "2026-12-17"
    assert bundle["end_date"] == "2026-12-24"
    assert bundle["end_time"] == "23:59"
    assert bundle["max_preferences"] == 30
    assert bundle["apply_url"] == "https://ais.osym.gov.tr"

    levels_by_code = {lv["code"]: lv for lv in bundle["levels"]}
    assert levels_by_code["ortaogretim"]["position_count"] == 184
    assert levels_by_code["ortaogretim"]["kpss_score_type"] == "P94"
    assert levels_by_code["onlisans"]["position_count"] == 656
    assert levels_by_code["onlisans"]["kpss_score_type"] == "P93"
    assert levels_by_code["lisans"]["position_count"] == 982
    assert levels_by_code["lisans"]["kpss_score_type"] == "P3"
    assert len(bundle["positions"]) == 1822
    assert sum(lv["total_quota"] for lv in bundle["levels"]) == 3778

    # Tüm 81 il kapsanmış olmalı
    assert len({p["province"] for p in bundle["positions"]}) == 81

    # Düz memurluk & çok satırlı eğitim nitelik kodları doğruluğu
    quals = bundle["qualifications"]
    assert "Herhangi bir ortaöğretim" in quals["2001"]["summary"] or "Ortaöğretim Kurumlarının herhangi bir" in quals["2001"]["summary"]
    assert "önlisans" in quals["3001"]["summary"].lower()
    assert "lisans" in quals["4001"]["summary"].lower()
    assert quals["3005"]["summary"].startswith("Acil Bakım Teknikerliği")
    assert len(quals["3005"]["related_programs"]) >= 5

    # Genel Bilgiler 2.1..2.24 ve 3.7..3.9 extended_detail zenginleştirmeleri
    for rich_code in ("7348", "7303", "7304", "7368", "6225", "7327", "7328", "7376", "7377", "7324", "7374"):
        assert rich_code in quals, f"{rich_code} sözlükte eksik"
        assert len(quals[rich_code]["extended_detail"]) >= 100, f"{rich_code} extended_detail eksik"

    # Aktif kullanılan hiçbir "Bakınız:" özel şartı extended_detail'siz kalmamalı
    for code, qobj in quals.items():
        assert qobj["category"] in ALLOWED_CATEGORIES
        if qobj["position_count"] > 0 and "bakınız" in qobj["summary"].lower():
            assert qobj["extended_detail"], f"Aktif kod {code} için extended_detail boş!"


def test_central_placement_api_v1_endpoints(monkeypatch: pytest.MonkeyPatch):
    load_central_placement_bundle.cache_clear()
    try:
        with _build_client(monkeypatch) as client:
            # 1) GET /api/v1/central-placement/overview
            r_ov = client.get("/api/v1/central-placement/overview")
            assert r_ov.status_code == 200
            ov = r_ov.json()
            assert ov["period_code"] == "KPSS-2026/2"
            assert ov["total_positions"] == 1822
            assert ov["total_quota"] == 3778
            assert ov["total_institutions"] == 101
            assert ov["active_qualifications"] == 240
            assert len(ov["levels"]) == 3
            assert len(ov["required_documents"]) >= 5
            assert len(ov["guide_sections"]) == 3
            assert len(ov["provinces"]) == 81

            # 2) GET /api/v1/central-placement/institutions
            r_inst = client.get(
                "/api/v1/central-placement/institutions",
                params={"level": "ortaogretim", "page": 1, "page_size": 10},
            )
            assert r_inst.status_code == 200
            inst_body = r_inst.json()
            assert inst_body["total"] == 43
            assert inst_body["has_next"] is True
            assert len(inst_body["items"]) == 10
            # Toplam kontenjana göre azalan sıralı olmalı
            quotas = [it["total_quota"] for it in inst_body["items"]]
            assert quotas == sorted(quotas, reverse=True)
            assert any(it["logo_url"].startswith("https://") for it in inst_body["items"])
            assert all(it["institution_category"] for it in inst_body["items"])

            # 3) GET /api/v1/central-placement/positions (hydrated qualifications + required_documents)
            r_pos = client.get(
                "/api/v1/central-placement/positions",
                params={"level": "onlisans", "code": "6551", "page": 1, "page_size": 5},
            )
            assert r_pos.status_code == 200
            pos_body = r_pos.json()
            assert pos_body["total"] > 0
            first_pos = pos_body["items"][0]
            assert first_pos["level"] == "onlisans"
            assert first_pos["kpss_score_type"] == "P93"
            assert "6551" in first_pos["qualification_codes"]
            assert len(first_pos["qualifications"]) == len(first_pos["qualification_codes"])
            # 7303 varsa extended_detail dolu olmalı ve required_documents içinde Özel Güvenlik + Diploma olmalı
            docs_joined = " ".join(first_pos["required_documents"]).lower()
            assert "diploma" in docs_joined
            assert "özel güvenlik" in docs_joined

            # general_only + no_special filtre testi
            r_clean = client.get(
                "/api/v1/central-placement/positions",
                params={"level": "lisans", "general_only": "true", "no_special": "true"},
            )
            assert r_clean.status_code == 200
            assert r_clean.json()["total"] > 0
            for item in r_clean.json()["items"]:
                assert item["is_general_education"] is True
                assert item["has_special_conditions"] is False

            # Türkçe duyarlı arama (nitelik kodu veya kurum/ünvan üzerinden)
            r_q = client.get(
                "/api/v1/central-placement/positions",
                params={"q": "bilgisayar işletmenliği"},
            )
            assert r_q.status_code == 200
            assert r_q.json()["total"] > 0
            assert any("6225" in it["qualification_codes"] for it in r_q.json()["items"])

            # 4) GET /api/v1/central-placement/qualifications
            r_quals = client.get(
                "/api/v1/central-placement/qualifications",
                params={"only_used": "true", "category": "security"},
            )
            assert r_quals.status_code == 200
            q_body = r_quals.json()
            assert q_body["total"] >= 3
            codes_returned = {it["code"] for it in q_body["items"]}
            assert {"6551", "7303", "7304"}.issubset(codes_returned)
            q_7303 = next(it for it in q_body["items"] if it["code"] == "7303")
            assert "5188" in q_7303["extended_detail"]

            # 5) OpenAPI şemasında 4 yeni yol dahil (toplam 41 yol)
            spec = client.get("/openapi.json").json()
            paths = set(spec["paths"].keys())
            assert len(paths) == 41
            assert {
                "/api/v1/central-placement/overview",
                "/api/v1/central-placement/institutions",
                "/api/v1/central-placement/positions",
                "/api/v1/central-placement/qualifications",
            }.issubset(paths)
    finally:
        clear_settings_cache()
