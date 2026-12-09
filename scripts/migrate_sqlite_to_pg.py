"""SQLite -> PostgreSQL sıfır veri kayıplı, idempotent veri aktarım ve doğrulama aracı.

Özellikler:
1. Aktarımdan önce kaynak SQLite veritabanının değiştirilmemiş SHA-256 doğrulamalı yedeğini alır.
2. Kaynak SQLite veritabanını SALT OKUNUR (mode=ro) açar; asla silmez veya değiştirmez.
3. Tüm tabloları, primary key değerlerini, self-referential foreign key (listings.duplicate_of)
   ilişkilerini, tarih/saat, boolean, JSON, NULL ve Türkçe UTF-8 verilerini korur.
4. PostgreSQL sequence değerlerini (setval) aktarır, sonraki eklemelerde ID çakışmasını önler.
5. Tekrar çalıştırıldığında mükerrer kayıt oluşturmaz (ON CONFLICT DO NOTHING).
6. Herhangi bir kayıt hatasında tablo adı ve birincil anahtar ile ayrıntılı hata raporu üretir.
7. Aktarım öncesi/sonrası karşılaştırma (tablo, satır sayısı, PK, FK, NULL, tarih, JSON, UTF-8) yapar.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sqlite3
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any

# Proje kökünü sys.path'e ekle (doğrudan `python scripts/...` çağrıları için)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import Date, DateTime, Boolean, Float, Integer, Table, inspect, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import Engine

from app import models  # noqa: F401
from app.config import mask_database_url, resolve_database_url
from app.db import Base, create_db_engine

# Aktarım sırası (FK ve bağımlılık açısından güvenli sıra)
MIGRATION_TABLES: tuple[str, ...] = (
    "listings",
    "processed_documents",
    "scan_runs",
    "source_status",
    "email_logs",
)

SERIAL_ID_TABLES: tuple[str, ...] = (
    "listings",
    "processed_documents",
    "scan_runs",
    "email_logs",
)

TABLE_PK_COLUMN: dict[str, str] = {
    "listings": "id",
    "processed_documents": "id",
    "scan_runs": "id",
    "source_status": "name",
    "email_logs": "id",
}

CRITICAL_NULL_CHECKS: dict[str, tuple[str, ...]] = {
    "listings": (
        "fingerprint",
        "duplicate_of",
        "published_date",
        "start_date",
        "end_date",
        "notified_new_at",
    ),
    "scan_runs": ("finished_at",),
    "source_status": ("last_run_at", "last_success_at"),
    "email_logs": ("report_date",),
}

DATE_COLUMNS_BY_TABLE: dict[str, tuple[str, ...]] = {
    "listings": ("published_date", "start_date", "end_date", "first_seen_at", "last_seen_at"),
    "processed_documents": ("processed_at",),
    "scan_runs": ("started_at", "finished_at"),
    "source_status": ("last_run_at", "last_success_at"),
    "email_logs": ("sent_at", "report_date"),
}

JSON_COLUMNS_BY_TABLE: dict[str, tuple[str, ...]] = {
    "listings": ("positions_json",),
    "email_logs": ("counts_json",),
}


class MigrationRecordError(RuntimeError):
    """Belirli bir tablo ve kayıtta oluşan aktarım hatası."""

    def __init__(self, table: str, record_pk: Any, cause: Exception) -> None:
        self.table = table
        self.record_pk = record_pk
        self.cause = cause
        super().__init__(
            f"Aktarım hatası -> tablo='{table}', kayıt PK={record_pk!r}: "
            f"{cause.__class__.__name__}: {cause}"
        )


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def backup_sqlite_file(sqlite_path: Path, backup_dir: Path) -> dict[str, Any]:
    """Kaynak SQLite dosyasının dokunulmamış, SHA-256 doğrulamalı kopyasını oluşturur."""
    src = Path(sqlite_path).resolve()
    if not src.exists():
        raise FileNotFoundError(f"Kaynak SQLite veritabanı bulunamadı: {src}")

    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = backup_dir / f"{src.stem}_pre_migration_{ts}.db"

    shutil.copy2(src, dst)
    src_hash = sha256_file(src)
    dst_hash = sha256_file(dst)
    if src_hash != dst_hash:
        raise RuntimeError(f"Yedek SHA-256 doğrulaması başarısız! kaynak={src_hash} yedek={dst_hash}")

    return {
        "source": str(src),
        "backup_path": str(dst),
        "size_bytes": dst.stat().st_size,
        "sha256": dst_hash,
        "verified": True,
    }


def _open_sqlite_readonly(sqlite_path: Path) -> sqlite3.Connection:
    src = Path(sqlite_path).resolve()
    uri = f"file:{src.as_posix()}?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    con.row_factory = sqlite3.Row
    return con


def _parse_date(val: Any) -> date | None:
    if val is None or val == "":
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    s = str(val).strip()
    if not s:
        return None
    # YYYY-MM-DD veya YYYY-MM-DDTHH:MM:SS...
    return date.fromisoformat(s[:10])


def _parse_datetime(val: Any) -> datetime | None:
    if val is None or val == "":
        return None
    if isinstance(val, datetime):
        return val
    if isinstance(val, date):
        return datetime(val.year, val.month, val.day)
    s = str(val).strip()
    if not s:
        return None
    # Python 3.11+ fromisoformat hem ' ' hem 'T' hem mikrosaniye destekler
    if s.endswith("Z"):
        s = s[:-1]
    return datetime.fromisoformat(s)


def _parse_bool(val: Any) -> bool | None:
    if val is None:
        return None
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return bool(val)
    s = str(val).strip().lower()
    if s in {"1", "true", "t", "yes"}:
        return True
    if s in {"0", "false", "f", "no"}:
        return False
    return bool(val)


def _convert_row_for_table(table: Table, raw_row: dict[str, Any]) -> dict[str, Any]:
    converted: dict[str, Any] = {}
    for col in table.columns:
        name = col.name
        if name not in raw_row:
            # Eski SQLite şemasında henüz bulunmayan yeni eklemeli NOT NULL sütunlar için güvenli varsayılan
            if not col.nullable and col.default is not None and getattr(col.default, "is_scalar", False):
                converted[name] = col.default.arg
            continue
        val = raw_row[name]
        if val is None:
            if not col.nullable and col.default is not None and getattr(col.default, "is_scalar", False):
                converted[name] = col.default.arg
            else:
                converted[name] = None
            continue

        col_type = col.type
        if isinstance(col_type, Boolean):
            converted[name] = _parse_bool(val)
        elif isinstance(col_type, DateTime):
            converted[name] = _parse_datetime(val)
        elif isinstance(col_type, Date):
            converted[name] = _parse_date(val)
        elif isinstance(col_type, Integer):
            converted[name] = int(val)
        elif isinstance(col_type, Float):
            converted[name] = float(val)
        else:
            # Metin / JSON sütunları: UTF-8 string koru, NUL baytı varsa temizlemeden yakala
            s = str(val)
            if "\x00" in s:
                raise ValueError(f"Sütun '{name}' geçersiz NUL (\\x00) karakteri içeriyor.")
            converted[name] = s
    return converted


def _order_listings_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Self-referential FK (duplicate_of -> listings.id) için ebeveynleri önce sıralar."""
    by_id = {r["id"]: r for r in rows}
    ordered: list[dict[str, Any]] = []
    placed: set[int] = set()

    # Önce duplicate_of IS NULL (ana kayıtlar)
    for r in sorted(rows, key=lambda x: x["id"]):
        if r.get("duplicate_of") is None:
            ordered.append(r)
            placed.add(r["id"])

    # Ardından kopya kayıtlar (çok katmanlı zincir olsa bile çözülür)
    remaining = [r for r in sorted(rows, key=lambda x: x["id"]) if r["id"] not in placed]
    while remaining:
        progressed = False
        next_remaining: list[dict[str, Any]] = []
        for r in remaining:
            parent_id = r.get("duplicate_of")
            if parent_id in placed or parent_id not in by_id:
                ordered.append(r)
                placed.add(r["id"])
                progressed = True
            else:
                next_remaining.append(r)
        if not progressed:
            # Döngüsel referans varsa hata oluşsun diye olduğu gibi ekle
            ordered.extend(next_remaining)
            break
        remaining = next_remaining

    return ordered


def inspect_sqlite_summary(sqlite_path: Path) -> dict[str, Any]:
    """Kaynak SQLite veritabanındaki tüm tabloları, kayıt sayılarını ve FK ilişkilerini inceler."""
    con = _open_sqlite_readonly(sqlite_path)
    try:
        tables = [
            r[0]
            for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
        ]
        counts: dict[str, int] = {}
        for t in tables:
            counts[t] = con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]

        fk_info: dict[str, list[dict[str, Any]]] = {}
        for t in tables:
            fks = [dict(r) for r in con.execute(f'PRAGMA foreign_key_list("{t}")').fetchall()]
            if fks:
                fk_info[t] = fks

        orphan_dups = 0
        if "listings" in tables:
            orphan_dups = con.execute(
                "SELECT COUNT(*) FROM listings "
                "WHERE duplicate_of IS NOT NULL AND duplicate_of NOT IN (SELECT id FROM listings)"
            ).fetchone()[0]

        return {
            "sqlite_path": str(Path(sqlite_path).resolve()),
            "tables": tables,
            "row_counts": counts,
            "declared_foreign_keys": fk_info,
            "logical_fk_listings_duplicate_of_orphans": orphan_dups,
        }
    finally:
        con.close()


def _reset_postgres_sequences(conn) -> dict[str, int]:
    """PostgreSQL SERIAL sequence değerlerini tablodaki MAX(id) değerine hizalar."""
    seq_values: dict[str, int] = {}
    for tbl in SERIAL_ID_TABLES:
        max_id = conn.execute(text(f'SELECT MAX(id) FROM "{tbl}"')).scalar()
        if max_id is not None:
            new_val = conn.execute(
                text(
                    "SELECT setval(pg_get_serial_sequence(:tbl, 'id'), :val, true)"
                ),
                {"tbl": tbl, "val": int(max_id)},
            ).scalar()
            seq_values[tbl] = int(new_val)
        else:
            new_val = conn.execute(
                text("SELECT setval(pg_get_serial_sequence(:tbl, 'id'), 1, false)"),
                {"tbl": tbl},
            ).scalar()
            seq_values[tbl] = int(new_val)
    return seq_values


def migrate_sqlite_to_postgres(
    sqlite_path: Path,
    pg_url: str | None = None,
    *,
    pg_engine: Engine | None = None,
    backup_dir: Path | None = None,
    skip_backup: bool = False,
) -> dict[str, Any]:
    """SQLite veritabanındaki 5 çekirdek tabloyu PostgreSQL'e idempotent olarak aktarır."""
    src_path = Path(sqlite_path).resolve()
    if not src_path.exists():
        raise FileNotFoundError(f"Kaynak SQLite bulunamadı: {src_path}")

    backup_info: dict[str, Any] | None = None
    if not skip_backup:
        backup_info = backup_sqlite_file(src_path, backup_dir or (PROJECT_ROOT / "backups"))

    source_summary = inspect_sqlite_summary(src_path)

    owns_engine = pg_engine is None
    if pg_engine is None:
        if not pg_url:
            raise ValueError("pg_url veya pg_engine zorunludur.")
        normalized_url = resolve_database_url(pg_url, app_env="development")
        if not normalized_url.startswith("postgresql"):
            raise ValueError(
                f"Hedef veritabanı PostgreSQL olmalıdır: {mask_database_url(normalized_url)}"
            )
        pg_engine = create_db_engine(normalized_url)

    try:
        # Hedef şema kontrolü (tablolar Alembic ile oluşturulmuş olmalıdır)
        existing_pg_tables = set(inspect(pg_engine).get_table_names())
        missing_pg_tables = [t for t in MIGRATION_TABLES if t not in existing_pg_tables]
        if missing_pg_tables:
            raise RuntimeError(
                "Hedef PostgreSQL veritabanında eksik tablolar var: "
                + ", ".join(missing_pg_tables)
                + ". Lütfen önce 'alembic upgrade head' çalıştırın."
            )

        con = _open_sqlite_readonly(src_path)
        table_stats: dict[str, dict[str, int]] = {}
        try:
            with pg_engine.begin() as conn:
                for tbl_name in MIGRATION_TABLES:
                    if tbl_name not in source_summary["tables"]:
                        table_stats[tbl_name] = {"source": 0, "inserted": 0, "skipped": 0}
                        continue

                    sa_table: Table = Base.metadata.tables[tbl_name]
                    pk_col = TABLE_PK_COLUMN[tbl_name]
                    raw_rows = [
                        dict(r)
                        for r in con.execute(f'SELECT * FROM "{tbl_name}"').fetchall()
                    ]
                    if tbl_name == "listings":
                        raw_rows = _order_listings_rows(raw_rows)

                    inserted = 0
                    skipped = 0
                    for raw_row in raw_rows:
                        pk_val = raw_row.get(pk_col)
                        try:
                            converted = _convert_row_for_table(sa_table, raw_row)
                            stmt = (
                                pg_insert(sa_table)
                                .values(**converted)
                                .on_conflict_do_nothing()
                                .returning(sa_table.c[pk_col])
                            )
                            with conn.begin_nested():
                                inserted_pk = conn.execute(stmt).scalar_one_or_none()
                            if inserted_pk is not None:
                                inserted += 1
                            else:
                                skipped += 1
                        except Exception as exc:
                            raise MigrationRecordError(tbl_name, pk_val, exc) from exc

                    table_stats[tbl_name] = {
                        "source": len(raw_rows),
                        "inserted": inserted,
                        "skipped": skipped,
                    }

                sequences = _reset_postgres_sequences(conn)
        finally:
            con.close()

        verification = verify_migration(src_path, pg_engine=pg_engine)
        return {
            "backup": backup_info,
            "source_summary": source_summary,
            "target_url": mask_database_url(str(pg_engine.url)),
            "table_stats": table_stats,
            "sequences": sequences,
            "verification": verification,
        }
    finally:
        if owns_engine:
            pg_engine.dispose()


def _normalize_dt_for_compare(val: Any) -> str | None:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.replace(tzinfo=None).isoformat(sep=" ", timespec="microseconds")
    if isinstance(val, date):
        return val.isoformat()
    s = str(val).strip()
    if not s:
        return None
    if len(s) == 10:
        return date.fromisoformat(s).isoformat()
    return _parse_datetime(s).replace(tzinfo=None).isoformat(sep=" ", timespec="microseconds")


def verify_migration(
    sqlite_path: Path,
    pg_url: str | None = None,
    *,
    pg_engine: Engine | None = None,
) -> dict[str, Any]:
    """SQLite ve PostgreSQL arasında kapsamlı veri bütünlüğü karşılaştırması yapar."""
    src_path = Path(sqlite_path).resolve()
    owns_engine = pg_engine is None
    if pg_engine is None:
        if not pg_url:
            raise ValueError("pg_url veya pg_engine zorunludur.")
        pg_engine = create_db_engine(resolve_database_url(pg_url, app_env="development"))

    con = _open_sqlite_readonly(src_path)
    try:
        sqlite_tables = sorted(
            r[0]
            for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
            if r[0] != "alembic_version"
        )
        pg_tables_all = set(inspect(pg_engine).get_table_names())
        pg_tables = sorted(t for t in pg_tables_all if t != "alembic_version")

        row_counts: dict[str, dict[str, Any]] = {}
        pk_integrity: dict[str, dict[str, Any]] = {}
        null_counts: dict[str, dict[str, dict[str, Any]]] = {}
        date_integrity: dict[str, dict[str, Any]] = {}
        json_integrity: dict[str, dict[str, Any]] = {}
        utf8_mismatches = 0

        with pg_engine.connect() as conn:
            for tbl_name in MIGRATION_TABLES:
                pk_col = TABLE_PK_COLUMN[tbl_name]
                sa_table = Base.metadata.tables[tbl_name]

                sq_count = con.execute(f'SELECT COUNT(*) FROM "{tbl_name}"').fetchone()[0]
                pg_count = conn.execute(text(f'SELECT COUNT(*) FROM "{tbl_name}"')).scalar()
                row_counts[tbl_name] = {
                    "sqlite": int(sq_count),
                    "postgres": int(pg_count),
                    "match": int(sq_count) == int(pg_count),
                }

                # Primary key bütünlüğü
                sq_pks = {r[0] for r in con.execute(f'SELECT "{pk_col}" FROM "{tbl_name}"').fetchall()}
                pg_pks = {r[0] for r in conn.execute(select(sa_table.c[pk_col])).fetchall()}
                missing_in_pg = sorted(sq_pks - pg_pks)
                extra_in_pg = sorted(pg_pks - sq_pks)
                pk_integrity[tbl_name] = {
                    "match": len(missing_in_pg) == 0 and len(extra_in_pg) == 0,
                    "missing_in_pg_count": len(missing_in_pg),
                    "extra_in_pg_count": len(extra_in_pg),
                }

                # NULL değer sayıları
                if tbl_name in CRITICAL_NULL_CHECKS:
                    null_counts[tbl_name] = {}
                    for col_name in CRITICAL_NULL_CHECKS[tbl_name]:
                        sq_n = con.execute(
                            f'SELECT COUNT(*) FROM "{tbl_name}" WHERE "{col_name}" IS NULL'
                        ).fetchone()[0]
                        pg_n = conn.execute(
                            text(f'SELECT COUNT(*) FROM "{tbl_name}" WHERE "{col_name}" IS NULL')
                        ).scalar()
                        null_counts[tbl_name][col_name] = {
                            "sqlite": int(sq_n),
                            "postgres": int(pg_n),
                            "match": int(sq_n) == int(pg_n),
                        }

                # Tarih/saat alanları karşılaştırması
                if tbl_name in DATE_COLUMNS_BY_TABLE:
                    cols = DATE_COLUMNS_BY_TABLE[tbl_name]
                    cols_sql = ", ".join(f'"{c}"' for c in (pk_col, *cols))
                    sq_map = {
                        r[0]: tuple(_normalize_dt_for_compare(r[i + 1]) for i in range(len(cols)))
                        for r in con.execute(f'SELECT {cols_sql} FROM "{tbl_name}"').fetchall()
                    }
                    pg_rows = conn.execute(
                        select(sa_table.c[pk_col], *(sa_table.c[c] for c in cols))
                    ).fetchall()
                    pg_map = {
                        r[0]: tuple(_normalize_dt_for_compare(r[i + 1]) for i in range(len(cols)))
                        for r in pg_rows
                    }
                    mismatches = [pk for pk, val in sq_map.items() if pg_map.get(pk) != val]
                    date_integrity[tbl_name] = {
                        "checked_columns": list(cols),
                        "mismatch_count": len(mismatches),
                        "match": len(mismatches) == 0,
                    }

                # JSON alanları karşılaştırması
                if tbl_name in JSON_COLUMNS_BY_TABLE:
                    jcols = JSON_COLUMNS_BY_TABLE[tbl_name]
                    cols_sql = ", ".join(f'"{c}"' for c in (pk_col, *jcols))
                    sq_jmap = {
                        r[0]: tuple(json.loads(r[i + 1]) if r[i + 1] else None for i in range(len(jcols)))
                        for r in con.execute(f'SELECT {cols_sql} FROM "{tbl_name}"').fetchall()
                    }
                    pg_jrows = conn.execute(
                        select(sa_table.c[pk_col], *(sa_table.c[c] for c in jcols))
                    ).fetchall()
                    pg_jmap = {
                        r[0]: tuple(json.loads(r[i + 1]) if r[i + 1] else None for i in range(len(jcols)))
                        for r in pg_jrows
                    }
                    jmismatches = [pk for pk, val in sq_jmap.items() if pg_jmap.get(pk) != val]
                    json_integrity[tbl_name] = {
                        "checked_columns": list(jcols),
                        "mismatch_count": len(jmismatches),
                        "match": len(jmismatches) == 0,
                    }

            # Foreign key (listings.duplicate_of -> listings.id) bütünlüğü
            sq_dups = {
                (r[0], r[1])
                for r in con.execute(
                    "SELECT id, duplicate_of FROM listings WHERE duplicate_of IS NOT NULL"
                ).fetchall()
            }
            pg_dups = {
                (r[0], r[1])
                for r in conn.execute(
                    text("SELECT id, duplicate_of FROM listings WHERE duplicate_of IS NOT NULL")
                ).fetchall()
            }
            pg_orphans = conn.execute(
                text(
                    "SELECT COUNT(*) FROM listings "
                    "WHERE duplicate_of IS NOT NULL AND duplicate_of NOT IN (SELECT id FROM listings)"
                )
            ).scalar()
            fk_integrity = {
                "sqlite_duplicate_links": len(sq_dups),
                "postgres_duplicate_links": len(pg_dups),
                "postgres_orphans": int(pg_orphans),
                "links_exact_match": sq_dups == pg_dups and int(pg_orphans) == 0,
            }

            # Türkçe UTF-8 metin alanları bire bir karşılaştırma
            sq_texts = {
                r[0]: (r[1], r[2], r[3])
                for r in con.execute(
                    "SELECT id, institution, title, locations FROM listings"
                ).fetchall()
            }
            pg_texts = {
                r[0]: (r[1], r[2], r[3])
                for r in conn.execute(
                    text("SELECT id, institution, title, locations FROM listings")
                ).fetchall()
            }
            for pk, vals in sq_texts.items():
                if pg_texts.get(pk) != vals:
                    utf8_mismatches += 1

        tables_match = set(sqlite_tables).issubset(set(pg_tables))

        all_ok = (
            tables_match
            and all(v["match"] for v in row_counts.values())
            and all(v["match"] for v in pk_integrity.values())
            and all(
                col_info["match"]
                for tbl_nulls in null_counts.values()
                for col_info in tbl_nulls.values()
            )
            and all(v["match"] for v in date_integrity.values())
            and all(v["match"] for v in json_integrity.values())
            and fk_integrity["links_exact_match"]
            and utf8_mismatches == 0
        )

        return {
            "all_ok": all_ok,
            "tables_match": tables_match,
            "sqlite_tables": sqlite_tables,
            "postgres_tables": pg_tables,
            "row_counts": row_counts,
            "pk_integrity": pk_integrity,
            "fk_integrity": fk_integrity,
            "null_counts": null_counts,
            "date_integrity": date_integrity,
            "json_integrity": json_integrity,
            "utf8_mismatches": utf8_mismatches,
        }
    finally:
        con.close()
        if owns_engine:
            pg_engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="SQLite -> PostgreSQL idempotent veri aktarımı ve doğrulama"
    )
    parser.add_argument(
        "--sqlite",
        type=Path,
        default=PROJECT_ROOT / "data" / "kpss.db",
        help="Kaynak SQLite veritabanı yolu (varsayılan: data/kpss.db)",
    )
    parser.add_argument(
        "--pg-url",
        type=str,
        default="",
        help="Hedef PostgreSQL DATABASE_URL (boşsa ortam değişkeninden okunur)",
    )
    parser.add_argument(
        "--backup-dir",
        type=Path,
        default=PROJECT_ROOT / "backups",
        help="Aktarım öncesi SQLite yedek dizini (varsayılan: backups/)",
    )
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Aktarım yapmadan sadece SQLite vs PostgreSQL doğrulaması çalıştır",
    )
    args = parser.parse_args()

    import os
    pg_url = args.pg_url.strip() or os.getenv("DATABASE_URL", "").strip()
    if not pg_url:
        print("HATA: --pg-url veya DATABASE_URL ortam değişkeni zorunludur.", file=sys.stderr)
        raise SystemExit(2)

    if args.verify_only:
        report = verify_migration(args.sqlite, pg_url)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        if not report["all_ok"]:
            raise SystemExit(1)
        return

    report = migrate_sqlite_to_postgres(
        args.sqlite,
        pg_url,
        backup_dir=args.backup_dir,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report["verification"]["all_ok"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
