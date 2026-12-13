"""Kamu Fırsat — Canlı Scraper & Tarama Sağlık Kontrolü CLI Betiği.

Veritabanındaki `source_status` ve `scan_runs` tablolarını okuyarak:
- Sağlıklı / hatalı kaynak sayılarını ve hata oranını (fail_ratio),
- Son taramanın yaşını (saat cinsinden) ve durumunu,
- Hata veren kaynak adlarını

raporlar. Eşik aşıldığında veya son tarama bayatladığında sıfır dışı (1) çıkış kodu verir.

GÜVENLİK: Çıktıda (düz metin veya JSON) ve hata mesajlarında ASLA veritabanı URL'si,
parola, kullanıcı adı veya gizli anahtar yazdırılmaz.

Kullanım:
    python scripts/check_scrapers_health.py
    python scripts/check_scrapers_health.py --max-age-hours 36 --max-fail-ratio 0.30
    python scripts/check_scrapers_health.py --database-url sqlite:///data/kpss.db --json
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.config import resolve_database_url
from app.core.database import create_db_engine
from app.core.logging import mask_sensitive_text
from app.models import ScanRun, SourceStatus

_URL_SCHEME_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9+.\-]*://\S+")


def _scrub_urls_and_secrets(text: str) -> str:
    cleaned = mask_sensitive_text(text or "")
    cleaned = _URL_SCHEME_RE.sub("<redacted-url>", cleaned)
    return cleaned


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


@dataclass(frozen=True)
class ScraperHealthReport:
    ok: bool
    status: str  # healthy | unhealthy
    total_sources: int
    active_sources: int
    healthy_count: int
    failing_count: int
    disabled_count: int
    other_count: int
    fail_ratio: float
    max_fail_ratio: float
    last_scan_id: int | None
    last_scan_status: str | None
    last_scan_at_utc: str | None
    last_scan_age_hours: float | None
    max_age_hours: float
    failing_sources: list[str]
    reasons: list[str]


def evaluate_scrapers_health(
    database_url: str | None = None,
    *,
    max_age_hours: float = 36.0,
    max_fail_ratio: float = 0.30,
    now_utc: datetime | None = None,
) -> ScraperHealthReport:
    """SourceStatus ve ScanRun tablolarını okuyarak scraper sağlığını değerlendirir."""
    ref_now = now_utc or datetime.now(timezone.utc)
    if ref_now.tzinfo is None:
        ref_now = ref_now.replace(tzinfo=timezone.utc)

    raw_url = (database_url or "").strip() or os.getenv("DATABASE_URL")
    app_env = os.getenv("APP_ENV", "development")

    engine = None
    try:
        resolved_url = resolve_database_url(raw_url, app_env=app_env)
        engine = create_db_engine(resolved_url)
        SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
        with SessionLocal() as db:
            sources = list(
                db.scalars(select(SourceStatus).order_by(SourceStatus.name.asc())).all()
            )
            latest_scan = db.scalars(
                select(ScanRun).order_by(ScanRun.id.desc()).limit(1)
            ).first()
    except Exception as exc:
        safe_err = _scrub_urls_and_secrets(str(exc))
        return ScraperHealthReport(
            ok=False,
            status="unhealthy",
            total_sources=0,
            active_sources=0,
            healthy_count=0,
            failing_count=0,
            disabled_count=0,
            other_count=0,
            fail_ratio=1.0,
            max_fail_ratio=max_fail_ratio,
            last_scan_id=None,
            last_scan_status=None,
            last_scan_at_utc=None,
            last_scan_age_hours=None,
            max_age_hours=max_age_hours,
            failing_sources=[],
            reasons=[f"Veritabanı okunamadı ({exc.__class__.__name__}: {safe_err})."],
        )
    finally:
        if engine is not None:
            engine.dispose()

    disabled_sources = [s for s in sources if (s.last_status or "").strip().lower() == "disabled"]
    active_sources = [s for s in sources if (s.last_status or "").strip().lower() != "disabled"]

    healthy_sources = [s for s in active_sources if (s.last_status or "").strip().lower() == "ok"]
    failing_sources = [
        s
        for s in active_sources
        if (s.last_status or "").strip().lower() in {"error", "blocked"}
        or ((s.consecutive_failures or 0) > 0 and (s.last_status or "").strip().lower() != "ok")
    ]
    failing_names = [s.name for s in failing_sources]
    other_count = len(active_sources) - len(healthy_sources) - len(failing_sources)

    active_count = len(active_sources)
    fail_ratio = (len(failing_sources) / active_count) if active_count > 0 else 1.0

    last_scan_id: int | None = None
    last_scan_status: str | None = None
    last_scan_at: datetime | None = None
    last_scan_age_hours: float | None = None

    if latest_scan is not None:
        last_scan_id = latest_scan.id
        last_scan_status = latest_scan.status
        last_scan_at = _as_utc(latest_scan.finished_at) or _as_utc(latest_scan.started_at)
        if last_scan_at is not None:
            age_sec = max(0.0, (ref_now - last_scan_at).total_seconds())
            last_scan_age_hours = round(age_sec / 3600.0, 2)

    reasons: list[str] = []
    if active_count == 0:
        reasons.append("Hiç aktif kaynak kaydı (source_status) bulunamadı.")
    elif fail_ratio > max_fail_ratio:
        reasons.append(
            f"Hatalı kaynak oranı eşiği aştı: {fail_ratio:.2%} > {max_fail_ratio:.2%} "
            f"({len(failing_sources)}/{active_count})."
        )

    if latest_scan is None or last_scan_age_hours is None:
        reasons.append("Hiç tarama kaydı (scan_runs) bulunamadı.")
    elif last_scan_age_hours > max_age_hours:
        reasons.append(
            f"Son tarama bayatladı: {last_scan_age_hours:.2f} saat > {max_age_hours:.2f} saat."
        )

    ok = len(reasons) == 0
    return ScraperHealthReport(
        ok=ok,
        status="healthy" if ok else "unhealthy",
        total_sources=len(sources),
        active_sources=active_count,
        healthy_count=len(healthy_sources),
        failing_count=len(failing_sources),
        disabled_count=len(disabled_sources),
        other_count=max(0, other_count),
        fail_ratio=round(fail_ratio, 4),
        max_fail_ratio=max_fail_ratio,
        last_scan_id=last_scan_id,
        last_scan_status=last_scan_status,
        last_scan_at_utc=last_scan_at.isoformat() if last_scan_at is not None else None,
        last_scan_age_hours=last_scan_age_hours,
        max_age_hours=max_age_hours,
        failing_sources=failing_names,
        reasons=reasons,
    )


def format_health_report(report: ScraperHealthReport) -> str:
    """İnsan okunabilir ve gizli bilgiden tamamen arındırılmış sağlık özeti üretir."""
    age_text = (
        f"{report.last_scan_age_hours:.2f} saat"
        if report.last_scan_age_hours is not None
        else "yok"
    )
    failing_text = ", ".join(report.failing_sources) if report.failing_sources else "-"
    lines = [
        "=== KAMU FIRSAT — SCRAPER SAĞLIK KONTROLÜ ===",
        f"Durum           : {'SAĞLIKLI (OK)' if report.ok else 'SORUNLU (UNHEALTHY)'}",
        f"Kaynaklar       : sağlıklı={report.healthy_count} | hatalı={report.failing_count} "
        f"| pasif={report.disabled_count} | toplam={report.total_sources}",
        f"Hata Oranı      : {report.fail_ratio:.2%} (eşik: {report.max_fail_ratio:.2%})",
        f"Son Tarama Yaşı : {age_text} (eşik: {report.max_age_hours:.2f} saat, "
        f"durum: {report.last_scan_status or 'yok'})",
        f"Hatalı Kaynaklar: {failing_text}",
    ]
    if report.reasons:
        lines.append("Uyarılar:")
        for reason in report.reasons:
            lines.append(f"  - {reason}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Kamu Fırsat canlı scraper (source_status & scan_runs) sağlık kontrolü."
    )
    parser.add_argument(
        "--database-url",
        default=None,
        help="Veritabanı bağlantı adresi (boş bırakılırsa DATABASE_URL ortam değişkeni kullanılır).",
    )
    parser.add_argument(
        "--max-age-hours",
        type=float,
        default=36.0,
        help="Son tarama için izin verilen maksimum yaş (saat, varsayılan: 36).",
    )
    parser.add_argument(
        "--max-fail-ratio",
        type=float,
        default=0.30,
        help="İzin verilen maksimum hatalı kaynak oranı (0.0-1.0, varsayılan: 0.30).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Çıktıyı JSON biçiminde yazdır.",
    )
    args = parser.parse_args(argv)

    if args.max_age_hours <= 0:
        print("Hata: --max-age-hours 0'dan büyük olmalıdır.", file=sys.stderr)
        return 2
    if not (0.0 <= args.max_fail_ratio <= 1.0):
        print("Hata: --max-fail-ratio 0.0 ile 1.0 arasında olmalıdır.", file=sys.stderr)
        return 2

    report = evaluate_scrapers_health(
        database_url=args.database_url,
        max_age_hours=args.max_age_hours,
        max_fail_ratio=args.max_fail_ratio,
    )
    if args.json:
        print(json.dumps(asdict(report), ensure_ascii=False, indent=2))
    else:
        print(format_health_report(report))
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
