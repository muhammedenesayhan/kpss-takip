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
from app.services.central_min_scores_service import (
    CENTRAL_MIN_SCORE_RECORDS,
    PERIOD_KEYS,
    list_central_min_scores,
    parse_optional_score,
)
from app.services.central_placement_service import RESULTS_URL, compute_central_period_status
from app.services.kpss_curriculum_service import get_kpss_curriculum
from app.services.kpss_score_service import (
    EXAM_GROUPS,
    OABT_BRANCHES,
    SCORE_TYPES,
    calculate_kpss_scores,
    compute_net,
    estimate_kpss_rank,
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
            assert "kamu-firsat-web-v9" in r_sw.text
            assert "/static/js/kpss_tools.js" in r_sw.text

            # 4a) Sadeleştirilmiş alt bilgi (footer): Android APK ve Veri Silme kaldırıldı; Gizlilik & KVKK korundu
            r_home_footer = client.get("/", headers={"Accept": "text/html"})
            assert r_home_footer.status_code == 200
            footer_part = r_home_footer.text.split('<footer class="site-footer">')[1].split("</footer>")[0]
            assert "Android APK" not in footer_part
            assert "/legal/delete-account" not in footer_part
            assert "/legal/privacy" in footer_part
            assert "/legal/kvkk" in footer_part
            # /legal/delete-account arka uç rotası Play Store uyumu için erişilebilir kalmalı
            assert client.get("/legal/delete-account").status_code == 200

            # 4b) KPSS Puan Hesaplama rank_distributions & taban puan linki
            r_calc_p94 = client.get("/kpss-puan-hesaplama", headers={"Accept": "text/html"})
            assert r_calc_p94.status_code == 200
            assert "view=min_scores" in r_calc_p94.text
            m_p94 = re.search(
                r'<script id="kf-calc-config" type="application/json">(.*?)</script>',
                r_calc_p94.text,
                re.S,
            )
            assert m_p94 is not None
            parsed_p94 = json.loads(m_p94.group(1))
            assert "rank_distributions" in parsed_p94
            assert set(parsed_p94["rank_distributions"].keys()) >= {
                "ortaogretim",
                "onlisans",
                "lisans_b",
                "egitim",
                "oabt",
                "lisans_a",
                "ekpss_p1",
                "ekpss_p2",
                "ekpss_p3",
            }

            # 4c) Merkezi Atama Taban Puanları sekmesi (Resmî KPSS-2026/2 + 2023/2–2026/1 geçmiş + alan filtresi)
            r_ms_def = client.get("/merkezi-atama?view=min_scores&level=lisans", headers={"Accept": "text/html"})
            assert r_ms_def.status_code == 200
            assert "KPSS-2026/2" in r_ms_def.text
            assert "68.50280" in r_ms_def.text
            assert "93.40889" in r_ms_def.text
            assert "28 Aralık 2026" in r_ms_def.text
            assert "1.519.251" in r_ms_def.text
            assert 'id="kf-ms-dept" name="department"' in r_ms_def.text
            assert 'id="kf-ms-period" name="period"' in r_ms_def.text
            assert 'id="kf-ms-cat" name="category"' in r_ms_def.text
            assert 'id="kf-ms-q"' not in r_ms_def.text
            assert "sonuc.osym.gov.tr" in r_ms_def.text
            assert "onclick=" not in r_ms_def.text.lower()
            assert "onchange=" not in r_ms_def.text.lower()
            assert "onerror=" not in r_ms_def.text.lower()

            r_ms_saglik = client.get(
                "/merkezi-atama?view=min_scores&level=lisans&category=saglik",
                headers={"Accept": "text/html"},
            )
            assert r_ms_saglik.status_code == 200
            assert "68.50280" in r_ms_saglik.text
            assert "76.89085" in r_ms_saglik.text
            assert 'href="/nitelik-kodu/4001"' not in r_ms_saglik.text

            r_ms = client.get("/merkezi-atama?view=min_scores&level=lisans&period=2024/2", headers={"Accept": "text/html"})
            assert r_ms.status_code == 200
            assert "4001" in r_ms.text
            assert "KPSS-2024/2" in r_ms.text
            assert "2023/2" in r_ms.text

            r_ms_dept = client.get(
                "/merkezi-atama?view=min_scores&level=lisans&department=p3-4531-bilgisayar-muh",
                headers={"Accept": "text/html"},
            )
            assert r_ms_dept.status_code == 200
            assert "Bilgisayar ve yazılım müh." in r_ms_dept.text
            assert "90.09671" in r_ms_dept.text
            assert 'href="/nitelik-kodu/4531"' in r_ms_dept.text
            assert 'href="/nitelik-kodu/4001"' not in r_ms_dept.text

            r_ms_elig = client.get(
                "/merkezi-atama?view=min_scores&level=all&my_score=86,5&only_eligible=1",
                headers={"Accept": "text/html"},
            )
            assert r_ms_elig.status_code == 200
            assert "Puanınız Yeterli" in r_ms_elig.text
            assert 'href="/nitelik-kodu/4001"' not in r_ms_elig.text

            r_ms_bad = client.get(
                "/merkezi-atama?view=min_scores&my_score=invalid_xyz",
                headers={"Accept": "text/html"},
            )
            assert r_ms_bad.status_code == 200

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


def test_kpss_estimated_ranking_monotonicity_and_bounds():
    assert estimate_kpss_rank(0.0, "ortaogretim", "P94") is None
    assert estimate_kpss_rank(-5.0, "onlisans", "P93") is None

    top = estimate_kpss_rank(100.0, "ortaogretim", "P94")
    assert top is not None
    assert top["estimated_rank"] == 1
    assert top["rank_min"] == 1
    assert top["rank_max"] == 1
    assert top["percentile"] == 0.01

    r90 = estimate_kpss_rank(90.0, "lisans_b", "P3")
    r80 = estimate_kpss_rank(80.0, "lisans_b", "P3")
    r70 = estimate_kpss_rank(70.0, "lisans_b", "P3")
    assert r90 is not None and r80 is not None and r70 is not None
    assert r90["estimated_rank"] < r80["estimated_rank"] < r70["estimated_rank"]
    assert r90["percentile"] < r80["percentile"] < r70["percentile"]
    for r in (r90, r80, r70):
        assert 1 <= r["rank_min"] <= r["estimated_rank"] <= r["rank_max"] <= r["total_candidates"]

    # Tüm 7 sınav grubunda calculate_kpss_scores rank_by_year ve latest_rank döndürmeli
    for grp in EXAM_GROUPS:
        inputs = {tk: {"correct": pair[0], "wrong": pair[1]} for tk, pair in grp["sample"].items()}
        res = calculate_kpss_scores(grp["id"], inputs)
        for s in res["scores"]:
            assert "rank_by_year" in s and "latest_rank" in s
            assert s["latest_rank"] is not None
            assert 1 <= s["latest_rank"]["rank_min"] <= s["latest_rank"]["estimated_rank"] <= s["latest_rank"]["rank_max"]

    # 17 ÖABT branşının tamamında candidate sayısı ve farklı sıralama havuzları
    assert len(OABT_BRANCHES) == 17
    for br in OABT_BRANCHES:
        assert br["candidates"] > 0
        rk = estimate_kpss_rank(82.0, "oabt", "P121", oabt_branch=br["code"])
        assert rk is not None and rk["total_candidates"] == br["candidates"]
    rk_okul = estimate_kpss_rank(82.0, "oabt", "P121", oabt_branch="okul_oncesi")
    rk_fizik = estimate_kpss_rank(82.0, "oabt", "P121", oabt_branch="fizik")
    assert rk_okul is not None and rk_fizik is not None
    assert rk_okul["estimated_rank"] > rk_fizik["estimated_rank"]

    # 0.5 net kuralı başarısızsa rank_by_year None olmalı
    invalid = calculate_kpss_scores("ortaogretim", {"gy": {"correct": 0, "wrong": 0}, "gk": {"correct": 40, "wrong": 0}})
    assert invalid["scores"][0]["latest_rank"] is None
    assert all(v is None for v in invalid["scores"][0]["rank_by_year"].values())

    cfg = export_calculator_config_json()
    assert "rank_distributions" in cfg


def test_central_min_scores_service_coverage_and_filtering():
    assert len(CENTRAL_MIN_SCORE_RECORDS) == 121
    by_lvl_counts = {"ortaogretim": 0, "onlisans": 0, "lisans": 0}
    by_lvl_quotas = {"ortaogretim": 0, "onlisans": 0, "lisans": 0}
    seen_ids: set[str] = set()
    by_id = {}
    for rec in CENTRAL_MIN_SCORE_RECORDS:
        assert rec["id"] not in seen_ids
        seen_ids.add(rec["id"])
        by_id[rec["id"]] = rec
        by_lvl_counts[rec["level"]] += 1
        by_lvl_quotas[rec["level"]] += int(rec["quota"])
        assert 0.0 < rec["min_score"] <= rec["max_score"] <= 100.0
        assert rec["qual_code"].isdigit()
        assert rec["period"] == "KPSS-2026/2"
        assert "2026/2" in rec["history"]
        for pk, h in rec["history"].items():
            assert pk in PERIOD_KEYS
            assert 0.0 < h["min"] <= h["max"] <= 100.0

    assert by_lvl_counts == {"ortaogretim": 19, "onlisans": 45, "lisans": 57}
    assert by_lvl_quotas == {"ortaogretim": 568, "onlisans": 1030, "lisans": 2180}
    assert sum(by_lvl_quotas.values()) == 3778

    # Resmî KPSS-2026/2 5 ondalık taban puan doğrulaması
    assert by_id["p3-4555-saglik-fizikcisi"]["min_score"] == 68.50280
    assert by_id["p3-4605-hemsirelik"]["min_score"] == 76.89085
    assert by_id["p3-4001-duz-memur"]["min_score"] == 93.40889
    assert by_id["p3-4531-bilgisayar-muh"]["min_score"] == 90.09671
    assert by_id["p93-3290-sofor"]["min_score"] == 70.32664
    assert by_id["p93-3001-duz-memur"]["min_score"] == 85.52049
    assert by_id["p93-3375-tapu-kadastro"]["min_score"] == 78.04154
    assert by_id["p94-2085-hasta-yasli"]["min_score"] == 70.27064
    assert by_id["p94-2001-her-lise"]["min_score"] == 87.94529

    assert parse_optional_score("84,50") == 84.5
    assert parse_optional_score("100") == 100.0
    assert parse_optional_score("0") is None
    assert parse_optional_score("101") is None
    assert parse_optional_score("abc") is None
    assert parse_optional_score("") is None

    all_res = list_central_min_scores(level="all")
    assert all_res["total"] == 121
    assert all_res["lowest_min_score_fmt"] == "68.50280"
    assert all_res["highest_min_score"] is not None
    assert len(all_res["department_options"]) == 121

    saglik_lisans = list_central_min_scores(level="lisans", category="saglik")
    assert saglik_lisans["total"] == 14
    assert all(it["category"] == "saglik" for it in saglik_lisans["items"])

    p24 = list_central_min_scores(level="lisans", period="2024/2")
    assert p24["selected_period"] == "2024/2"
    assert p24["active_period_label"] == "KPSS-2024/2"
    item_4001 = next(it for it in p24["items"] if it["id"] == "p3-4001-duz-memur")
    assert item_4001["min_score"] == item_4001["history"]["2024/2"]["min"]
    assert any(h["period"] == "2024/2" and h["is_selected"] for h in item_4001["history_list"])

    dept_res = list_central_min_scores(level="lisans", department="p3-4531-bilgisayar-muh")
    assert dept_res["total"] == 1
    assert dept_res["selected_department"] == "p3-4531-bilgisayar-muh"

    q_res = list_central_min_scores(level="lisans", q="hemşire")
    assert q_res["total"] >= 1
    assert all("hemşire" in (it["department"] + " " + it["title"]).lower() for it in q_res["items"])

    elig = list_central_min_scores(level="all", my_score=86.5, only_eligible=True)
    assert elig["total"] == elig["eligible_count"]
    assert all(it["match_status"] == "eligible" and it["min_score"] <= 86.5 for it in elig["items"])
    assert not any(it["qual_code"] == "4001" for it in elig["items"])
