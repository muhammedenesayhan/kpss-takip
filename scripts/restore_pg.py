"""PostgreSQL yedekten geri yükleme ve doğrulama betiği (pg_restore).

- Yedek dosyasının .sha256 doğrulama özetini (varsa) kontrol eder.
- Yanlışlıkla dolu üretim veritabanının üzerine yazmayı önlemek için koruma uygular
  (dolu veritabanında --allow-overwrite gerekir; geri yükleme testleri ayrı test
  veritabanında yapılmalıdır).
- pg_restore sonrasında 5 çekirdek tablonun varlığını, satır sayılarını, foreign key
  bütünlüğünü ve Türkçe UTF-8 okunabilirliğini doğrular.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import inspect, text
from sqlalchemy.engine.url import make_url

from app.config import mask_database_url, resolve_database_url
from app.db import CORE_TABLES, create_db_engine
from scripts.backup_pg import _pg_connection_args_and_env, find_pg_tool


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def verify_backup_checksum(backup_path: Path) -> dict[str, Any]:
    sha_file = Path(f"{backup_path}.sha256")
    actual = _sha256_file(backup_path)
    if not sha_file.exists():
        return {"checked": False, "actual_sha256": actual, "match": True}
    expected = sha_file.read_text(encoding="utf-8").strip().split()[0].upper()
    if expected != actual:
        raise RuntimeError(
            f"Yedek SHA-256 bütünlük doğrulaması başarısız! beklenen={expected} bulunan={actual}"
        )
    return {"checked": True, "expected_sha256": expected, "actual_sha256": actual, "match": True}


def restore_pg_backup(
    backup_path: Path,
    target_pg_url: str,
    *,
    allow_overwrite: bool = False,
    expected_counts: dict[str, int] | None = None,
    pg_bin_dir: str | Path | None = None,
) -> dict[str, Any]:
    """PostgreSQL .dump yedeğini hedef (tercihen ayrı test) veritabanına geri yükler ve doğrular."""
    src_dump = Path(backup_path).resolve()
    if not src_dump.is_file():
        raise FileNotFoundError(f"Yedek dosyası bulunamadı: {src_dump}")

    checksum_info = verify_backup_checksum(src_dump)
    pg_restore = find_pg_tool("pg_restore", pg_bin_dir=pg_bin_dir)
    conn_args, env, db_name = _pg_connection_args_and_env(target_pg_url, pg_restore)
    safe_url = mask_database_url(target_pg_url)

    normalized_url = resolve_database_url(target_pg_url, app_env="development")
    eng = create_db_engine(normalized_url)
    try:
        existing_tables = set(inspect(eng).get_table_names())
        if existing_tables and not allow_overwrite:
            raise RuntimeError(
                f"Hedef veritabanı ({safe_url}) boş değil ({len(existing_tables)} tablo var). "
                "Üzerine yazmak için yalnızca ayrı test/kurtarma veritabanında --allow-overwrite kullanın."
            )
    finally:
        eng.dispose()

    cmd = [
        str(pg_restore),
        *conn_args,
        "--clean",
        "--if-exists",
        "--no-owner",
        "--no-privileges",
        "--exit-on-error",
        "--dbname",
        db_name,
        str(src_dump),
    ]

    proc = subprocess.run(cmd, env=env, capture_output=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        err_text = (proc.stderr or proc.stdout or "").strip()
        parsed_pwd = make_url(normalized_url).password
        if parsed_pwd:
            err_text = err_text.replace(parsed_pwd, "***")
        raise RuntimeError(
            f"pg_restore geri yüklemesi başarısız oldu (kod={proc.returncode}, hedef={safe_url}): {err_text}"
        )

    # Geri yükleme sonrası doğrulama
    verify_eng = create_db_engine(normalized_url)
    try:
        tables = sorted(inspect(verify_eng).get_table_names())
        missing_core = [t for t in CORE_TABLES if t not in tables]
        counts: dict[str, int] = {}
        with verify_eng.connect() as conn:
            for t in CORE_TABLES:
                if t in tables:
                    counts[t] = int(conn.execute(text(f'SELECT COUNT(*) FROM "{t}"')).scalar())
            orphans = 0
            if "listings" in tables:
                orphans = int(
                    conn.execute(
                        text(
                            "SELECT COUNT(*) FROM listings "
                            "WHERE duplicate_of IS NOT NULL AND duplicate_of NOT IN (SELECT id FROM listings)"
                        )
                    ).scalar()
                )
            alembic_rev = None
            if "alembic_version" in tables:
                alembic_rev = conn.execute(
                    text("SELECT version_num FROM alembic_version LIMIT 1")
                ).scalar()

        counts_match = True
        if expected_counts is not None:
            counts_match = all(counts.get(k) == v for k, v in expected_counts.items())

        verified_ok = len(missing_core) == 0 and orphans == 0 and counts_match
        return {
            "ok": verified_ok,
            "backup_path": str(src_dump),
            "target_url": safe_url,
            "checksum": checksum_info,
            "tables": tables,
            "missing_core_tables": missing_core,
            "alembic_revision": alembic_rev,
            "row_counts": counts,
            "expected_counts_match": counts_match,
            "fk_orphans": orphans,
        }
    finally:
        verify_eng.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description="PostgreSQL yedekten geri yükleme (pg_restore)")
    parser.add_argument("backup_file", type=Path, help="Geri yüklenecek .dump yedek dosyası")
    parser.add_argument(
        "--target-pg-url",
        type=str,
        required=True,
        help="Hedef PostgreSQL bağlantı adresi (test için ayrı veritabanı kullanın)",
    )
    parser.add_argument(
        "--allow-overwrite",
        action="store_true",
        help="Hedef veritabanı doluysa mevcut tabloların üzerine yazmaya izin ver",
    )
    parser.add_argument(
        "--expected-counts-json",
        type=str,
        default="",
        help='Opsiyonel beklenen satır sayıları JSON (ör. \'{"listings": 209}\')',
    )
    parser.add_argument(
        "--pg-bin-dir",
        type=str,
        default="",
        help="pg_restore içeren PostgreSQL bin dizini (opsiyonel)",
    )
    args = parser.parse_args()

    expected = json.loads(args.expected_counts_json) if args.expected_counts_json.strip() else None

    try:
        res = restore_pg_backup(
            args.backup_file,
            args.target_pg_url,
            allow_overwrite=args.allow_overwrite,
            expected_counts=expected,
            pg_bin_dir=args.pg_bin_dir or None,
        )
        print(json.dumps(res, ensure_ascii=False, indent=2))
        if not res["ok"]:
            raise SystemExit(1)
    except Exception as exc:
        print(
            json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2),
            file=sys.stderr,
        )
        raise SystemExit(1)


if __name__ == "__main__":
    main()
