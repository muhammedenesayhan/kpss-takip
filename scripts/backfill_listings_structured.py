"""Mevcut listings kayıtları için veri kayıpsız, idempotent yapısal alan backfill aracı.

Kullanım:
    python scripts/backfill_listings_structured.py
    python scripts/backfill_listings_structured.py --dry-run
    python scripts/backfill_listings_structured.py --database-url postgresql+psycopg://...

Kurallar:
- Hiçbir ilanı silmez; eski eligibility, status, locations, kpss_type, min_score, raw_text
  alanlarına dokunmaz.
- Yalnızca Aşama 3.2 yapısal sütunlarını (provinces_json, kpss_codes_json,
  education_levels_json, min_score_numeric, has_special_conditions, updated_at) doldurur.
- Tekrar çalıştırıldığında (idempotent) 0 satır değiştirir ve satır sayısını korur.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.config import mask_database_url, resolve_database_url
from app.db import create_db_engine
from app.services.listing_enrichment import backfill_listings_structured


def run_backfill(
    database_url: str | None = None,
    *,
    engine: Engine | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Hedef veritabanında yapısal ilan backfill işlemini çalıştırır."""
    owns_engine = engine is None
    if engine is None:
        raw_url = database_url or os.getenv("DATABASE_URL")
        app_env = os.getenv("APP_ENV", "development")
        resolved = resolve_database_url(raw_url, app_env=app_env)
        engine = create_db_engine(resolved)

    try:
        with Session(engine) as session:
            stats = backfill_listings_structured(session, dry_run=dry_run)
            if not dry_run:
                session.commit()
        stats["target_url"] = mask_database_url(str(engine.url))
        return stats
    finally:
        if owns_engine:
            engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Mevcut listings kayıtlarını Aşama 3.2 yapısal filtre sütunlarıyla idempotent doldurur."
    )
    parser.add_argument(
        "--database-url",
        type=str,
        default=None,
        help="Hedef veritabanı URL'si (belirtilmezse DATABASE_URL ortam değişkeni kullanılır).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Veritabanını değiştirmeden kaç satırın güncelleneceğini raporlar.",
    )
    args = parser.parse_args()

    result = run_backfill(database_url=args.database_url, dry_run=args.dry_run)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
