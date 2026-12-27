"""Aşama 6.3 testleri: Merkezi Atama sona erdi/arşiv durumu, çok yıllı KPSS puan hesaplama ve KPSS konuları."""
from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app.core.config import clear_settings_cache
from app.core.database import configure_database, get_db, init_db
from app.main import create_app
from app.services.central_placement_service import RESULTS_URL, compute_central_period_status
from app.services.kpss_curriculum_service import get_kpss_curriculum
from app.services.kpss_score_service import (
    OABT_BRANCHES,
    SCORE_TYPES,
    calculate_kpss_scores,
    compute_net,
    export_calculator_config_json,
)


def test_compute_central_period_status_states():
    tz = ZoneInfo("Europe/Istanbul")

    ended = compute_central_period_status(
        "2026-12-17",
        "2026-12-24",
        "23:59",
        now_istanbul=datetime(2026, 12, 27, 20, 0, tzinfo=tz),
    )
    assert ended["period_state"] == "ended"
    assert ended["is_period_ended"] is True
    assert ended["period_status_label"] == "Tercih Süreci Sona Erdi"
    assert ended["days_since_ended"] == 3
    assert ended["results_url"] == RESULTS_URL

    active = compute_central_period_status(
        "2026-12-17",
        "2026-12-24",
        "23:59",
        now_istanbul=datetime(2026, 12, 20, 12, 0, tzinfo=tz),
    )
    assert active["period_state"] == "active"
    assert active["is_period_ended"] is False

    upcoming = compute_central_period_status(
        "2026-12-17",
        "2026-12-24",
        "23:59",
        now_istanbul=datetime(2026, 12, 10, 9, 0, tzinfo=tz),
    )
    assert upcoming["period_state"] == "upcoming"
    assert upcoming["is_period_ended"] is False


def test_kpss_score_engine_all_types_and_bounds():
    assert compute_net(40, 8, 60) == 38.0
    assert compute_net(0, 0, 60) == 0.0
    with pytest.raises(ValueError):
        compute_net(50, 15, 60)
    with pytest.raises(ValueError):
        compute_net(-1, 0, 60)

    # P94 (Ortaöğretim): 0.5 net altı uyarısı, monoton artış ve tam puanda 100.000
    invalid = calculate_kpss_scores("ortaogretim", {"gy": {"correct": 0, "wrong": 0}, "gk": {"correct": 40, "wrong": 0}})
    assert invalid["is_valid_minimum_net"] is False
    assert invalid["scores"][0]["latest_score"] == 0.0

    mid = calculate_kpss_scores("ortaogretim", {"gy": {"correct": 30, "wrong": 0}, "gk": {"correct": 30, "wrong": 0}})
    high = calculate_kpss_scores("ortaogretim", {"gy": {"correct": 50, "wrong": 0}, "gk": {"correct": 50, "wrong": 0}})
    full = calculate_kpss_scores("ortaogretim", {"gy": {"correct": 60, "wrong": 0}, "gk": {"correct": 60, "wrong": 0}})
    assert mid["is_valid_minimum_net"] is True
    assert 70.0 < mid["scores"][0]["avg_score"] < 80.0
    assert mid["scores"][0]["avg_score"] < high["scores"][0]["avg_score"] < full["scores"][0]["avg_score"]
    assert all(val == 100.0 for val in full["scores"][0]["by_year"].values())
    assert set(full["scores"][0]["by_year"].keys()) == {"2020", "2022", "2024", "2026"}

    # P93 (Ön Lisans)
    p93 = calculate_kpss_scores("onlisans", {"gy": {"correct": 40, "wrong": 4}, "gk": {"correct": 40, "wrong": 4}})
    assert p93["scores"][0]["code"] == "P93"
    assert 80.0 < p93["scores"][0]["avg_score"] < 90.0

    # Lisans A Grubu: P1..P48 eksiksiz kapsanmalı (P10 Eğitim Bilimleri ayrıca doğrulandı)
    a_inputs = {
        "gy": {"correct": 40, "wrong": 6},
        "gk": {"correct": 38, "wrong": 8},
        "hukuk": {"correct": 26, "wrong": 6},
        "iktisat": {"correct": 25, "wrong": 7},
        "isletme": {"correct": 24, "wrong": 6},
        "maliye": {"correct": 27, "wrong": 5},
        "muhasebe": {"correct": 23, "wrong": 7},
        "ceko": {"correct": 22, "wrong": 6},
        "istatistik": {"correct": 18, "wrong": 6},
        "kamu": {"correct": 25, "wrong": 6},
        "uluslararasi": {"correct": 22, "wrong": 6},
    }
    res_a = calculate_kpss_scores("lisans_a", a_inputs)
    a_codes = {s["code"] for s in res_a["scores"]}
    expected_p1_48_no_p10 = {f"P{i}" for i in range(1, 49) if i != 10}
    assert expected_p1_48_no_p10.issubset(a_codes)
    assert len(res_a["years"]) == 5

    # Eğitim Bilimleri (P10) ve ÖABT (P121 - 17 branş)
    eb = calculate_kpss_scores("egitim", {"gy": {"correct": 38, "wrong": 8}, "gk": {"correct": 36, "wrong": 10}, "eb": {"correct": 58, "wrong": 12}})
    assert any(s["code"] == "P10" for s in eb["scores"])

    assert len(OABT_BRANCHES) == 17
    oabt_fizik = calculate_kpss_scores(
        "oabt",
        {"gy": {"correct": 38, "wrong": 8}, "gk": {"correct": 36, "wrong": 10}, "eb": {"correct": 58, "wrong": 12}, "oabt": {"correct": 50, "wrong": 12}},
        oabt_branch="fizik",
    )
    oabt_okul = calculate_kpss_scores(
        "oabt",
        {"gy": {"correct": 38, "wrong": 8}, "gk": {"correct": 36, "wrong": 10}, "eb": {"correct": 58, "wrong": 12}, "oabt": {"correct": 50, "wrong": 12}},
        oabt_branch="okul_oncesi",
    )
    p121_fizik = next(s for s in oabt_fizik["scores"] if s["code"] == "P121")["latest_score"]
    p121_okul = next(s for s in oabt_okul["scores"] if s["code"] == "P121")["latest_score"]
    assert p121_fizik > p121_okul

    # EKPSS (EKPSSP1, P2, P3)
    ekpss = calculate_kpss_scores("ekpss", {"ekpss_gy": {"correct": 20, "wrong": 4}, "ekpss_gk": {"correct": 22, "wrong": 3}})
    assert {s["code"] for s in ekpss["scores"]} == {"EKPSSP1", "EKPSSP2", "EKPSSP3"}

    # Her puan türü ağırlıkları toplamı tam 100 olmalı
    for score_def in SCORE_TYPES:
        assert sum(score_def["weights"].values()) == 100

    cfg = export_calculator_config_json()
    assert len(cfg["exam_groups"]) == 7


def test_kpss_curriculum_structure_and_unique_ids():
    curr = get_kpss_curriculum()
    group_ids = [g["id"] for g in curr["groups"]]
    assert group_ids == ["gy", "gk", "egitim", "alan"]
    assert len(curr["levels_overview"]) == 7

    seen_ids: set[str] = set()
    for grp in curr["groups"]:
        for subj in grp["subjects"]:
            for topic in subj["topics"]:
                assert topic["id"] not in seen_ids, f"Duplicate topic id: {topic['id']}"
                seen_ids.add(topic["id"])
    assert len(seen_ids) == curr["total_topics"]
    assert curr["total_topics"] >= 70


def test_stage6_3_ssr_routes_archive_calculator_curriculum_and_seo(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    db_file = tmp_path / "test_stage6_3.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("RUN_SCHEDULER", "false")
    monkeypatch.setenv("CATCH_UP_MISSED_RUN", "false")
    monkeypatch.setenv("AUTO_CREATE_TABLES", "true")
    monkeypatch.setenv("ENABLE_LEGACY_NOTIFICATIONS", "false")
    monkeypatch.setenv("ENABLE_FCM_NOTIFICATIONS", "false")
    clear_settings_cache()

    eng = configure_database(db_url)
    init_db()
    app = create_app()
    try:
        with TestClient(app) as client:
            # 1) Merkezi Atama & Ana Sayfa & Rehber sona erdi/arşiv bildirimi (bugün > 24 Aralık 2026)
            for path in ("/", "/merkezi-atama", "/merkezi-atama/rehber"):
                resp = client.get(path, headers={"Accept": "text/html"})
                assert resp.status_code == 200
                assert "Sona Erdi" in resp.text
                assert "sonuc.osym.gov.tr" in resp.text
                assert 'data-theme="light" data-palette="crimson"' in resp.text
                assert "onerror=" not in resp.text.lower()
                assert "onclick=" not in resp.text.lower()

            # 2) KPSS Puan Hesaplama
            r_calc = client.get("/kpss-puan-hesaplama?exam=lisans_a", headers={"Accept": "text/html"})
            assert r_calc.status_code == 200
            assert "pagead2.googlesyndication.com" in r_calc.headers["content-security-policy"]
            assert "onclick=" not in r_calc.text.lower()
            assert "onchange=" not in r_calc.text.lower()
            assert "onerror=" not in r_calc.text.lower()
            m = re.search(
                r'<script id="kf-calc-config" type="application/json">(.*?)</script>',
                r_calc.text,
                re.S,
            )
            assert m is not None
            parsed_cfg = json.loads(m.group(1))
            assert any(s["code"] == "P48" for s in parsed_cfg["score_types"])
            assert any(s["code"] == "P94" for s in parsed_cfg["score_types"])
            assert any(s["code"] == "P121" for s in parsed_cfg["score_types"])

            # 3) KPSS Konuları ve Müfredatı
            r_curr = client.get("/kpss-konulari", headers={"Accept": "text/html"})
            assert r_curr.status_code == 200
            assert "pagead2.googlesyndication.com" in r_curr.headers["content-security-policy"]
            for section in ("Genel Yetenek", "Genel Kültür", "Eğitim Bilimleri", "Alan Bilgisi"):
                assert section in r_curr.text
            assert 'class="topic-checkbox"' in r_curr.text
            assert 'data-curr-group="b_grubu"' in r_curr.text
            r_css = client.get("/static/css/kamufirsat.css")
            assert r_css.status_code == 200
            assert "[hidden]" in r_css.text and "display: none !important;" in r_css.text
            assert "onclick=" not in r_curr.text.lower()
            assert "onchange=" not in r_curr.text.lower()
            assert "onerror=" not in r_curr.text.lower()

            # 4) Statik araç JS ve SW v3
            r_js = client.get("/static/js/kpss_tools.js")
            assert r_js.status_code == 200
            assert "kf_kpss_progress_v1" in r_js.text
            r_sw = client.get("/sw.js")
            assert r_sw.status_code == 200
            assert "kamu-firsat-web-v5" in r_sw.text
            assert "/static/js/kpss_tools.js" in r_sw.text

            # 5) Sitemap yeni URL'leri içermeli, OpenAPI tam 41 yol kalmalı
            r_map = client.get("/sitemap.xml")
            assert r_map.status_code == 200
            root_xml = ET.fromstring(r_map.content)
            locs = [el.text for el in root_xml.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
            assert "https://kamu-firsat-api.onrender.com/kpss-puan-hesaplama" in locs
            assert "https://kamu-firsat-api.onrender.com/kpss-konulari" in locs

            spec = client.get("/openapi.json").json()
            assert len(spec["paths"]) == 41
            assert "/kpss-puan-hesaplama" not in spec["paths"]
            assert "/kpss-konulari" not in spec["paths"]
    finally:
        eng.dispose()
        clear_settings_cache()
        configure_database()
