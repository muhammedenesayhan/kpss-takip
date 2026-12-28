"""Resmî ÖSYM KPSS-2026/2 yerleştirme sonuçları (28 Aralık 2026 — 121 bölüm, 3.778 kadro)
ve önceki dönemlere (KPSS-2023/2 – KPSS-2026/1) ait çok yıllı taban-tavan puan servisi.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

DATA_FILE_PATH = Path(__file__).resolve().parent.parent / "data" / "central_min_scores_kpss_2026_2.json"

PERIOD_OPTIONS: list[tuple[str, str]] = [
    ("2026/2", "KPSS-2026/2 (28 Aralık 2026 · Resmî)"),
    ("all", "Tüm Dönemler (2023/2 – 2026/2)"),
    ("2026/1", "KPSS-2026/1 (Temmuz 2026)"),
    ("2025/2", "KPSS-2025/2 (Aralık 2025)"),
    ("2025/1", "KPSS-2025/1 (Temmuz 2025)"),
    ("2024/2", "KPSS-2024/2 (Aralık 2024)"),
    ("2024/1", "KPSS-2024/1 (Temmuz 2024)"),
    ("2023/2", "KPSS-2023/2 (Aralık 2023)"),
]
PERIOD_KEYS: list[str] = ["2026/2", "2026/1", "2025/2", "2025/1", "2024/2", "2024/1", "2023/2"]

CATEGORY_OPTIONS: list[tuple[str, str]] = [
    ("all", "Tüm Alanlar"),
    ("saglik", "Sağlık Bölümleri"),
    ("diger", "Diğer Bölümler"),
]

LATEST_PUBLISHED_PERIODS = "KPSS-2023/2 – KPSS-2026/2"
RESULTS_URL = "https://sonuc.osym.gov.tr"
RESULTS_ANNOUNCED_NOTE = (
    "ÖSYM KPSS-2026/2 merkezi yerleştirme sonuçları 28 Aralık 2026 tarihinde açıklandı. "
    "1.519.251 aday tercih yaptı, 3.778 kadronun tamamı doldu (boş kontenjan: 0). "
    "Aşağıda 121 bölümün tamamı için 5 ondalık hassasiyetli resmî KPSS-2026/2 en küçük ve "
    "en büyük puanları ile önceki yıllara (2023/2 – 2026/1) ait karşılaştırma verileri yer alır."
)
# Geriye dönük uyumluluk takma adı
ARCHIVE_PENDING_NOTE = RESULTS_ANNOUNCED_NOTE

_LEVEL_LABELS: dict[str, str] = {
    "ortaogretim": "Ortaöğretim (P94)",
    "onlisans": "Ön Lisans (P93)",
    "lisans": "Lisans (P3)",
}
_GENERAL_CODES = frozenset({"2001", "3001", "4001"})


@lru_cache(maxsize=1)
def _load_bundle() -> dict[str, Any]:
    with DATA_FILE_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


_BUNDLE = _load_bundle()
KPSS_2026_2_SUMMARY: dict[str, Any] = _BUNDLE["summary"]

# Her kayda en güncel resmî dönemden (2026/2) min_score, max_score ve period ekle
CENTRAL_MIN_SCORE_RECORDS: list[dict[str, Any]] = [
    {
        **rec,
        "min_score": float(rec["history"]["2026/2"]["min"]),
        "max_score": float(rec["history"]["2026/2"]["max"]),
        "period": "KPSS-2026/2",
    }
    for rec in _BUNDLE["records"]
]


def _fmt_score(value: float, period_key: str) -> str:
    return f"{float(value):.5f}" if period_key == "2026/2" else f"{float(value):.2f}"


def _tr_lower(value: str) -> str:
    return (value or "").replace("İ", "i").replace("I", "ı").lower()


def _tr_sort_key(value: str) -> str:
    s = _tr_lower(value)
    return (
        s.replace("ç", "cz")
        .replace("ğ", "gz")
        .replace("ı", "h9")
        .replace("ö", "oz")
        .replace("ş", "sz")
        .replace("ü", "uz")
    )


def parse_optional_score(raw: str | None) -> float | None:
    """Kullanıcının girdiği puan metnini güvenli biçimde 0 < score <= 100 aralığında ayrıştırır."""
    text = (raw or "").strip().replace(",", ".")
    if not text:
        return None
    try:
        val = float(text)
    except ValueError:
        return None
    if val <= 0.0 or val > 100.0:
        return None
    return round(val, 5)


def list_central_min_scores(
    *,
    level: str = "all",
    department: str = "",
    period: str = "2026/2",
    category: str = "all",
    q: str = "",
    my_score: float | None = None,
    only_eligible: bool = False,
) -> dict[str, Any]:
    """KPSS-2026/2 resmî sonuçları ve 2023/2–2026/1 geçmişini düzey, alan, bölüm ve dönemle filtreler."""
    norm_level = (level or "all").strip().lower()
    if norm_level not in {"ortaogretim", "onlisans", "lisans", "all"}:
        norm_level = "all"

    norm_cat = (category or "all").strip().lower()
    if norm_cat not in {"all", "saglik", "diger"}:
        norm_cat = "all"

    raw_period = (period or "2026/2").strip()
    if raw_period == "all":
        selected_period = "all"
        active_key = "2026/2"
    elif raw_period in PERIOD_KEYS:
        selected_period = raw_period
        active_key = raw_period
    else:
        selected_period = "2026/2"
        active_key = "2026/2"
    active_period_label = f"KPSS-{active_key}"

    # Dönem filtreli havuz: geçmiş dönem seçildiğinde yalnızca o dönemde kaydı olan bölümleri göster
    level_records = [
        rec
        for rec in CENTRAL_MIN_SCORE_RECORDS
        if (norm_level == "all" or rec["level"] == norm_level)
        and active_key in rec["history"]
    ]
    all_level_total = len(level_records)

    scoped_for_opts = [
        rec
        for rec in level_records
        if norm_cat == "all" or rec.get("category") == norm_cat
    ]

    sorted_opts_src = sorted(
        scoped_for_opts,
        key=lambda r: (
            0 if r["qual_code"] in _GENERAL_CODES else 1,
            _tr_sort_key(r["department"]),
            _tr_sort_key(r["title"]),
        ),
    )
    department_options: list[dict[str, Any]] = [
        {
            "id": r["id"],
            "label": f'{r["department"]} ({r["quota"]} kadro · {r["qual_code"]})',
            "qual_code": r["qual_code"],
            "level": r["level"],
            "quota": r["quota"],
        }
        for r in sorted_opts_src
    ]
    valid_dept_ids = {opt["id"] for opt in department_options}
    raw_dept = (department or "").strip()
    selected_department = raw_dept if raw_dept in valid_dept_ids else ""

    q_norm = _tr_lower(q.strip())
    matched: list[dict[str, Any]] = []
    eligible_count = 0

    for rec in scoped_for_opts:
        if selected_department and rec["id"] != selected_department:
            continue
        if q_norm:
            haystack = _tr_lower(
                " ".join(
                    [
                        rec["qual_code"],
                        rec["department"],
                        rec["title"],
                        rec.get("note", ""),
                        rec["kpss_type"],
                        active_period_label,
                    ]
                )
            )
            if q_norm not in haystack:
                continue

        hist = rec["history"]
        active_scores = hist[active_key]
        active_min = float(active_scores["min"])
        active_max = float(active_scores["max"])
        history_list = [
            {
                "period": pk,
                "label": f"KPSS-{pk}",
                "min": float(hist[pk]["min"]),
                "max": float(hist[pk]["max"]),
                "min_fmt": _fmt_score(hist[pk]["min"], pk),
                "max_fmt": _fmt_score(hist[pk]["max"], pk),
                "is_selected": (pk == active_key),
            }
            for pk in PERIOD_KEYS
            if pk in hist
        ]

        match_status: str | None = None
        score_diff: float | None = None
        if my_score is not None:
            score_diff = round(my_score - active_min, 2)
            if my_score >= active_min:
                match_status = "eligible"
                eligible_count += 1
            elif my_score >= active_min - 3.0:
                match_status = "close"
            else:
                match_status = "below"

        item = {
            **rec,
            "period": active_period_label,
            "active_period_label": active_period_label,
            "is_official_2026_2": (active_key == "2026/2"),
            "min_score": active_min,
            "max_score": active_max,
            "min_score_fmt": _fmt_score(active_min, active_key),
            "max_score_fmt": _fmt_score(active_max, active_key),
            "history_list": history_list,
            "level_label": _LEVEL_LABELS.get(rec["level"], rec["level"]),
            "category_label": "Sağlık" if rec.get("category") == "saglik" else "Diğer",
            "match_status": match_status,
            "score_diff": score_diff,
        }
        matched.append(item)

    if only_eligible and my_score is not None:
        items = [it for it in matched if it["match_status"] == "eligible"]
    else:
        items = matched

    items.sort(key=lambda r: (float(r["min_score"]), r["qual_code"]))

    lowest = min((float(it["min_score"]) for it in items), default=None)
    highest = max((float(it["min_score"]) for it in items), default=None)

    by_level_stats = KPSS_2026_2_SUMMARY["by_level"]
    if norm_level in by_level_stats:
        ls = by_level_stats[norm_level]
        summary_scoped = {
            "applicants": ls["applicants"],
            "placed": ls["placed"],
            "departments": ls["departments"],
            "lowest_score": ls["lowest_score"],
            "lowest_label": ls["lowest_label"],
            "announcement_date": KPSS_2026_2_SUMMARY["announcement_date"],
            "empty_quotas": 0,
        }
    else:
        summary_scoped = {
            "applicants": KPSS_2026_2_SUMMARY["total_applicants"],
            "placed": KPSS_2026_2_SUMMARY["total_placed"],
            "departments": KPSS_2026_2_SUMMARY["total_departments"],
            "lowest_score": by_level_stats["lisans"]["lowest_score"],
            "lowest_label": by_level_stats["lisans"]["lowest_label"],
            "announcement_date": KPSS_2026_2_SUMMARY["announcement_date"],
            "empty_quotas": 0,
        }

    return {
        "items": items,
        "total": len(items),
        "all_level_total": all_level_total,
        "eligible_count": eligible_count,
        "lowest_min_score": lowest,
        "highest_min_score": highest,
        "lowest_min_score_fmt": _fmt_score(lowest, active_key) if lowest is not None else None,
        "highest_min_score_fmt": _fmt_score(highest, active_key) if highest is not None else None,
        "periods_label": LATEST_PUBLISHED_PERIODS,
        "pending_note": RESULTS_ANNOUNCED_NOTE,
        "results_url": RESULTS_URL,
        "summary_2026_2": summary_scoped,
        "selected_category": norm_cat,
        "category_options": [{"key": k, "label": lbl} for k, lbl in CATEGORY_OPTIONS],
        "department_options": department_options,
        "period_options": [{"key": k, "label": lbl} for k, lbl in PERIOD_OPTIONS],
        "selected_period": selected_period,
        "selected_department": selected_department,
        "active_period_label": active_period_label,
    }
