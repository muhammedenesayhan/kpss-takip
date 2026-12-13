"""PostgreSQL güvenli yedekleme betiği (pg_dump + SHA-256 + saklama politikası).

- Özel format (--format=custom --compress=6) ile pg_dump çalıştırır.
- Parolayı komut satırı argümanlarına yazmaz; yalnızca alt süreç PGPASSWORD ortam değişkenine verir.
- Yedeklerin yanına .sha256 doğrulama dosyası yazar.
- Başarısızlıkta yarım dosyayı temizler ve parolasız hata raporu üretir.
- Varsayılan saklama süresi: 14 gün (önerilen aralık: 14-30 gün).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy.engine.url import make_url

from app.config import mask_database_url, resolve_database_url


def find_pg_tool(tool_name: str, pg_bin_dir: str | Path | None = None) -> Path:
    """pg_dump / pg_restore ikili dosyasını Windows ve Linux ortamlarında bulur."""
    candidates: list[Path] = []
    exe_names = [f"{tool_name}.exe", tool_name] if os.name == "nt" else [tool_name]

    search_dirs: list[Path] = []
    if pg_bin_dir:
        search_dirs.append(Path(pg_bin_dir))
    env_bin = os.getenv("PG_BIN_DIR", "").strip()
    if env_bin:
        search_dirs.append(Path(env_bin))

    for d in search_dirs:
        for exe in exe_names:
            p = d / exe
            if p.is_file():
                return p

    which_hit = shutil.which(tool_name)
    if which_hit:
        return Path(which_hit)

    if os.name == "nt":
        local_app = os.getenv("LOCALAPPDATA", "")
        if local_app:
            candidates.append(Path(local_app) / "kpss-pg-tools" / "pgserver" / "pginstall" / "bin" / f"{tool_name}.exe")
            candidates.append(Path(local_app) / "kpss-pg16" / "bin" / f"{tool_name}.exe")
            candidates.append(Path(local_app) / "kpss-pg16" / "pgsql" / "bin" / f"{tool_name}.exe")
        for ver in ("17", "16", "15", "14"):
            candidates.append(Path(f"C:/Program Files/PostgreSQL/{ver}/bin/{tool_name}.exe"))

    for c in candidates:
        if c.is_file():
            return c

    raise FileNotFoundError(
        f"'{tool_name}' bulunamadı. PATH içine ekleyin veya PG_BIN_DIR / --pg-bin-dir belirtin."
    )


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def _pg_connection_args_and_env(pg_url: str, pg_bin_path: Path) -> tuple[list[str], dict[str, str], str]:
    normalized = resolve_database_url(pg_url, app_env="development")
    parsed = make_url(normalized)
    if not parsed.drivername.startswith("postgresql"):
        raise ValueError(
            f"Yedekleme yalnızca PostgreSQL veritabanı için desteklenir: {mask_database_url(normalized)}"
        )
    if not parsed.database:
        raise ValueError("DATABASE_URL içinde veritabanı adı bulunmalıdır.")

    args: list[str] = []
    if parsed.host:
        args.extend(["-h", parsed.host])
    if parsed.port:
        args.extend(["-p", str(parsed.port)])
    if parsed.username:
        args.extend(["-U", parsed.username])

    env = os.environ.copy()
    env["PATH"] = f"{pg_bin_path.parent}{os.pathsep}{env.get('PATH', '')}"
    env["LC_MESSAGES"] = "C"
    if parsed.password:
        env["PGPASSWORD"] = parsed.password
    if parsed.query.get("sslmode"):
        env["PGSSLMODE"] = str(parsed.query["sslmode"])

    return args, env, parsed.database


def prune_old_backups(backup_dir: Path, retention_days: int) -> list[str]:
    """Saklama süresinden (retention_days) eski .dump ve .sha256 dosyalarını temizler."""
    if retention_days <= 0 or not backup_dir.exists():
        return []
    cutoff = datetime.now() - timedelta(days=retention_days)
    removed: list[str] = []
    for dump_file in backup_dir.glob("*.dump"):
        mtime = datetime.fromtimestamp(dump_file.stat().st_mtime)
        if mtime < cutoff:
            dump_file.unlink(missing_ok=True)
            sha_file = dump_file.with_suffix(dump_file.suffix + ".sha256")
            sha_file.unlink(missing_ok=True)
            removed.append(dump_file.name)
    return removed


def create_pg_backup(
    pg_url: str,
    *,
    backup_dir: Path | None = None,
    prefix: str = "kpss_pg",
    retention_days: int = 14,
    pg_bin_dir: str | Path | None = None,
) -> dict[str, Any]:
    """pg_dump ile özel biçimli (.dump) PostgreSQL yedeği alır ve SHA-256 doğrular."""
    pg_dump = find_pg_tool("pg_dump", pg_bin_dir=pg_bin_dir)
    out_dir = Path(backup_dir or (PROJECT_ROOT / "backups")).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    conn_args, env, db_name = _pg_connection_args_and_env(pg_url, pg_dump)
    safe_url = mask_database_url(pg_url)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dump_path = out_dir / f"{prefix}_{db_name}_{ts}.dump"
    sha_path = out_dir / f"{dump_path.name}.sha256"

    cmd = [
        str(pg_dump),
        *conn_args,
        "--format=custom",
        "--compress=6",
        "--no-owner",
        "--no-privileges",
        "--file",
        str(dump_path),
        db_name,
    ]

    proc = subprocess.run(cmd, env=env, capture_output=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        dump_path.unlink(missing_ok=True)
        err_text = (proc.stderr or proc.stdout or "").strip()
        # Parolanın hata çıktısına sızma ihtimaline karşı temizle
        parsed_pwd = make_url(resolve_database_url(pg_url, app_env="development")).password
        if parsed_pwd:
            err_text = err_text.replace(parsed_pwd, "***")
        raise RuntimeError(
            f"pg_dump yedeklemesi başarısız oldu (kod={proc.returncode}, hedef={safe_url}): {err_text}"
        )

    if not dump_path.exists() or dump_path.stat().st_size == 0:
        dump_path.unlink(missing_ok=True)
        raise RuntimeError(f"pg_dump boş yedek dosyası üretti ({safe_url}).")

    checksum = _sha256_file(dump_path)
    sha_path.write_text(f"{checksum}  {dump_path.name}\n", encoding="utf-8")
    pruned = prune_old_backups(out_dir, retention_days=retention_days)

    return {
        "ok": True,
        "database": db_name,
        "target_url": safe_url,
        "backup_path": str(dump_path),
        "checksum_path": str(sha_path),
        "size_bytes": dump_path.stat().st_size,
        "sha256": checksum,
        "retention_days": retention_days,
        "pruned_old_backups": pruned,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="PostgreSQL günlük yedekleme (pg_dump)")
    parser.add_argument(
        "--pg-url",
        type=str,
        default="",
        help="PostgreSQL DATABASE_URL (boşsa ortam değişkeninden okunur)",
    )
    parser.add_argument(
        "--backup-dir",
        type=Path,
        default=Path(os.getenv("BACKUP_DIR", PROJECT_ROOT / "backups")),
        help="Yedek çıktı klasörü (varsayılan: backups/)",
    )
    parser.add_argument(
        "--prefix",
        type=str,
        default="kpss_pg",
        help="Yedek dosya adı öneki",
    )
    parser.add_argument(
        "--retention-days",
        type=int,
        default=14,
        help="Eski yedekleri saklama süresi (önerilen: 14-30 gün; 0 = silme kapalı)",
    )
    parser.add_argument(
        "--pg-bin-dir",
        type=str,
        default="",
        help="pg_dump içeren PostgreSQL bin dizini (opsiyonel)",
    )
    args = parser.parse_args()

    pg_url = args.pg_url.strip() or os.getenv("DATABASE_URL", "").strip()
    if not pg_url:
        print("HATA: --pg-url veya DATABASE_URL ortam değişkeni zorunludur.", file=sys.stderr)
        raise SystemExit(2)

    try:
        result = create_pg_backup(
            pg_url,
            backup_dir=args.backup_dir,
            prefix=args.prefix,
            retention_days=args.retention_days,
            pg_bin_dir=args.pg_bin_dir or None,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except Exception as exc:
        print(
            json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2),
            file=sys.stderr,
        )
        raise SystemExit(1)


if __name__ == "__main__":
    main()
