"""Kamu Fırsat v2.0.0 — Üretim Canlıya Geçiş Ön-Kontrol CLI Betiği.

Canlı sunucu başlatılmadan önce:
- APP_ENV=production
- PostgreSQL DATABASE_URL (SQLite yasak)
- JWT_SECRET_KEY (uzunluk, entropi, zayıf kalıp reddi) ve JWT_ALGORITHM
- ADMIN_PASSWORD (uzunluk ve varsayılan/zayıf parola reddi)
- CORS_ALLOWED_ORIGINS (wildcard ve geçersiz şema reddi)
- ENABLE_LEGACY_NOTIFICATIONS=false (eski Telegram/SMTP izolasyonu)
- Güvenli üretim varsayılanları (AUTO_CREATE_TABLES=false, API_DOCS_ENABLED=false)
- İsteğe bağlı FCM (Firebase Service Account JSON) ve Redis URL biçimi
- Canlı PostgreSQL bağlantısı (SELECT 1) ve Alembic head (0006) durumu

kontrollerini yürütür ve HİÇBİR gizli anahtarı, parolayı veya token'ı ekrana basmadan
PASS / WARN / FAIL raporu üretir. Herhangi bir FAIL varsa 1 çıkış kodu döndürür.

Kullanım:
    python scripts/check_production_readiness.py
    python scripts/check_production_readiness.py --skip-db
    python scripts/check_production_readiness.py --json
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Mapping
from urllib.parse import urlparse

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from alembic.config import Config as AlembicConfig
from alembic.script import ScriptDirectory
from sqlalchemy import text

from app.config import (
    PRODUCTION_ENVS,
    DatabaseConfigurationError,
    mask_database_url,
    resolve_database_url,
)
from app.core.config import (
    SecurityConfigurationError,
    resolve_cors_origins,
    resolve_jwt_algorithm,
    resolve_jwt_secret_key,
    validate_production_admin_password,
)
from app.core.database import create_db_engine
from app.core.logging import mask_sensitive_text


@dataclass(frozen=True)
class CheckResult:
    name: str
    status: str  # PASS | WARN | FAIL
    detail: str


@dataclass(frozen=True)
class ReadinessReport:
    ok: bool
    passed: int
    warned: int
    failed: int
    checks: list[CheckResult]


def _parse_bool_env(raw: str | None, default: bool) -> bool:
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in {"1", "true", "yes", "evet", "on"}


def _validate_firebase_credentials(raw_json: str, file_path: str) -> tuple[bool, str]:
    """Firebase Service Account JSON yapısını hiçbir sırrı sızdırmadan doğrular."""
    content = raw_json.strip()
    source_desc = "FIREBASE_CREDENTIALS_JSON"
    if not content and file_path.strip():
        source_desc = "FIREBASE_CREDENTIALS_FILE"
        p = Path(file_path.strip())
        if not p.is_file():
            return False, "FIREBASE_CREDENTIALS_FILE yolu bulunamadı."
        try:
            content = p.read_text(encoding="utf-8").strip()
        except OSError:
            return False, "FIREBASE_CREDENTIALS_FILE okunamadı."

    if not content:
        return False, "ENABLE_FCM_NOTIFICATIONS=true ancak FIREBASE_CREDENTIALS_JSON veya FIREBASE_CREDENTIALS_FILE tanımlı değil."

    parsed = None
    for candidate in (content,):
        try:
            parsed = json.loads(candidate)
            break
        except json.JSONDecodeError:
            try:
                decoded = base64.b64decode(candidate).decode("utf-8")
                parsed = json.loads(decoded)
                break
            except Exception:
                parsed = None

    if not isinstance(parsed, dict):
        return False, f"{source_desc} geçerli JSON veya Base64 JSON biçiminde değil."

    required = ("type", "project_id", "private_key", "client_email")
    missing = [k for k in required if not str(parsed.get(k) or "").strip()]
    if missing:
        return False, f"{source_desc} içinde eksik alanlar var: {', '.join(missing)}."
    if str(parsed.get("type")).strip() != "service_account":
        return False, f"{source_desc} 'service_account' tipinde değil."

    return True, f"{source_desc} servis hesabı şeması doğrulandı (kimlik bilgileri gizli tutulur)."


def _mask_redis_url(raw_url: str) -> str:
    parsed = urlparse(raw_url)
    host = parsed.hostname or "?"
    port = f":{parsed.port}" if parsed.port else ""
    path = parsed.path or ""
    return f"{parsed.scheme}://{host}{port}{path}"


def _expected_alembic_head() -> str:
    cfg = AlembicConfig(str(PROJECT_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    script = ScriptDirectory.from_config(cfg)
    heads = script.get_heads()
    return heads[0] if heads else ""


def run_readiness_checks(
    env: Mapping[str, str] | None = None,
    *,
    check_db: bool = True,
) -> ReadinessReport:
    """Üretim hazırlık kontrollerini yürütür (sıfır sır sızıntısı)."""
    source = env if env is not None else os.environ
    checks: list[CheckResult] = []

    # 1. APP_ENV
    app_env = (source.get("APP_ENV") or "").strip().lower()
    if app_env in PRODUCTION_ENVS:
        checks.append(CheckResult("APP_ENV", "PASS", f"Üretim ortamı etkin ({app_env})."))
    else:
        checks.append(
            CheckResult(
                "APP_ENV",
                "FAIL",
                f"APP_ENV='production' olmalıdır (mevcut: {app_env or 'boş'}).",
            )
        )

    # 2. DATABASE_URL (PostgreSQL zorunlu)
    resolved_db_url: str | None = None
    try:
        resolved_db_url = resolve_database_url(source.get("DATABASE_URL"), app_env="production")
        checks.append(
            CheckResult(
                "DATABASE_URL",
                "PASS",
                f"PostgreSQL bağlantısı doğrulandı ({mask_database_url(resolved_db_url)}).",
            )
        )
    except DatabaseConfigurationError as exc:
        checks.append(CheckResult("DATABASE_URL", "FAIL", mask_sensitive_text(str(exc))))

    # 3. JWT_SECRET_KEY & JWT_ALGORITHM
    try:
        jwt_secret = resolve_jwt_secret_key(source.get("JWT_SECRET_KEY"), app_env="production")
        jwt_alg = resolve_jwt_algorithm(source.get("JWT_ALGORITHM"))
        unique_chars = len(set(jwt_secret))
        if unique_chars < 10:
            checks.append(
                CheckResult(
                    "JWT_SECRET_KEY",
                    "FAIL",
                    f"JWT_SECRET_KEY entropisi çok düşük (benzersiz karakter sayısı: {unique_chars}, en az 10 önerilir).",
                )
            )
        else:
            checks.append(
                CheckResult(
                    "JWT_SECRET_KEY",
                    "PASS",
                    f"Uzunluk ({len(jwt_secret)} karakter), entropi ve algoritma ({jwt_alg}) doğrulandı.",
                )
            )
    except SecurityConfigurationError as exc:
        checks.append(CheckResult("JWT_SECRET_KEY", "FAIL", mask_sensitive_text(str(exc))))

    # 4. ADMIN_PASSWORD
    try:
        admin_pw = (source.get("ADMIN_PASSWORD") or "").strip()
        validate_production_admin_password(admin_pw, app_env="production")
        checks.append(
            CheckResult(
                "ADMIN_PASSWORD",
                "PASS",
                f"Güçlü yönetici parolası doğrulandı ({len(admin_pw)} karakter).",
            )
        )
    except SecurityConfigurationError as exc:
        checks.append(CheckResult("ADMIN_PASSWORD", "FAIL", mask_sensitive_text(str(exc))))

    # 5. CORS
    try:
        allow_creds = _parse_bool_env(source.get("CORS_ALLOW_CREDENTIALS"), default=False)
        origins = resolve_cors_origins(
            source.get("CORS_ALLOWED_ORIGINS"),
            app_env="production",
            allow_credentials=allow_creds,
        )
        detail = (
            f"İzinli origin sayısı: {len(origins)} (wildcard yok)."
            if origins
            else "Tarayıcı CORS kapalı (mobil istemci için güvenli varsayılan)."
        )
        checks.append(CheckResult("CORS_POLICY", "PASS", detail))
    except SecurityConfigurationError as exc:
        checks.append(CheckResult("CORS_POLICY", "FAIL", mask_sensitive_text(str(exc))))

    # 6. Legacy bildirim izolasyonu (Telegram/SMTP kapalı olmalı)
    legacy_enabled = _parse_bool_env(source.get("ENABLE_LEGACY_NOTIFICATIONS"), default=False)
    if not legacy_enabled:
        checks.append(
            CheckResult(
                "ENABLE_LEGACY_NOTIFICATIONS",
                "PASS",
                "Eski Telegram/SMTP kanalları yapısal olarak devre dışı (false).",
            )
        )
    else:
        checks.append(
            CheckResult(
                "ENABLE_LEGACY_NOTIFICATIONS",
                "FAIL",
                "Üretimde ENABLE_LEGACY_NOTIFICATIONS=false olmalıdır (yalnızca Android FCM kullanılır).",
            )
        )

    # 7. Güvenli üretim bayrakları (AUTO_CREATE_TABLES, API_DOCS_ENABLED, RUN_SCHEDULER)
    auto_create = _parse_bool_env(source.get("AUTO_CREATE_TABLES"), default=False)
    if auto_create:
        checks.append(
            CheckResult(
                "AUTO_CREATE_TABLES",
                "FAIL",
                "Üretimde AUTO_CREATE_TABLES=false olmalıdır (şema yalnızca Alembic ile yönetilir).",
            )
        )
    else:
        checks.append(
            CheckResult("AUTO_CREATE_TABLES", "PASS", "Kapalı (Alembic zorunlu).")
        )

    docs_enabled = _parse_bool_env(source.get("API_DOCS_ENABLED"), default=False)
    if docs_enabled:
        checks.append(
            CheckResult(
                "API_DOCS_ENABLED",
                "WARN",
                "Üretimde Swagger (/docs) açık; yalnızca VPN/IP koruması varsa etkinleştirin.",
            )
        )
    else:
        checks.append(
            CheckResult("API_DOCS_ENABLED", "PASS", "Üretimde Swagger/OpenAPI kapalı.")
        )

    run_scheduler = _parse_bool_env(source.get("RUN_SCHEDULER"), default=False)
    if run_scheduler:
        checks.append(
            CheckResult(
                "RUN_SCHEDULER",
                "WARN",
                "API konteynerinde RUN_SCHEDULER=true; çoklu worker ortamında false yapıp taramayı ayrı worker/GitHub Actions ile yürütün.",
            )
        )
    else:
        checks.append(
            CheckResult("RUN_SCHEDULER", "PASS", "API süreci stateless (tarama worker'dan ayrılmış).")
        )

    # 8. Opsiyonel Firebase Cloud Messaging (FCM)
    fcm_enabled = _parse_bool_env(source.get("ENABLE_FCM_NOTIFICATIONS"), default=False)
    if fcm_enabled:
        fcm_ok, fcm_detail = _validate_firebase_credentials(
            source.get("FIREBASE_CREDENTIALS_JSON") or "",
            source.get("FIREBASE_CREDENTIALS_FILE") or "",
        )
        checks.append(CheckResult("FCM_PUSH", "PASS" if fcm_ok else "FAIL", fcm_detail))
    else:
        checks.append(
            CheckResult(
                "FCM_PUSH",
                "PASS",
                "ENABLE_FCM_NOTIFICATIONS=false (Firebase bağlandığında true yapılabilir).",
            )
        )

    # 9. Opsiyonel Redis Rate Limit Store
    redis_url = (source.get("RATE_LIMIT_REDIS_URL") or source.get("REDIS_URL") or "").strip()
    if redis_url:
        parsed_redis = urlparse(redis_url)
        if parsed_redis.scheme in {"redis", "rediss"} and parsed_redis.hostname:
            checks.append(
                CheckResult(
                    "RATE_LIMIT_REDIS",
                    "PASS",
                    f"Paylaşımlı Redis hız sınırı yapılandırıldı ({_mask_redis_url(redis_url)}).",
                )
            )
        else:
            checks.append(
                CheckResult(
                    "RATE_LIMIT_REDIS",
                    "FAIL",
                    "RATE_LIMIT_REDIS_URL geçerli redis:// veya rediss:// biçiminde değil.",
                )
            )
    else:
        checks.append(
            CheckResult(
                "RATE_LIMIT_REDIS",
                "PASS",
                "Tanımlı değil (tek worker InMemorySlidingWindowStore kullanılacak).",
            )
        )

    # 10. Canlı PostgreSQL Bağlantısı ve Alembic Head Doğrulaması
    if check_db:
        if not resolved_db_url:
            checks.append(
                CheckResult(
                    "DATABASE_AND_ALEMBIC",
                    "FAIL",
                    "Geçerli PostgreSQL DATABASE_URL olmadığı için bağlantı ve Alembic head kontrolü yapılamadı.",
                )
            )
        else:
            expected_head = _expected_alembic_head()
            engine = None
            try:
                engine = create_db_engine(resolved_db_url)
                with engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                    current_rev = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
                if current_rev == expected_head:
                    checks.append(
                        CheckResult(
                            "DATABASE_AND_ALEMBIC",
                            "PASS",
                            f"PostgreSQL bağlantısı sağlıklı ve Alembic head güncel ({current_rev}).",
                        )
                    )
                else:
                    checks.append(
                        CheckResult(
                            "DATABASE_AND_ALEMBIC",
                            "FAIL",
                            f"Alembic sürümü güncel değil (mevcut: {current_rev!r}, beklenen head: {expected_head!r}). 'alembic upgrade head' çalıştırın.",
                        )
                    )
            except Exception as exc:
                checks.append(
                    CheckResult(
                        "DATABASE_AND_ALEMBIC",
                        "FAIL",
                        f"Veritabanı veya alembic_version doğrulaması başarısız: {mask_sensitive_text(str(exc))}",
                    )
                )
            finally:
                if engine is not None:
                    engine.dispose()

    passed = sum(1 for c in checks if c.status == "PASS")
    warned = sum(1 for c in checks if c.status == "WARN")
    failed = sum(1 for c in checks if c.status == "FAIL")
    return ReadinessReport(
        ok=(failed == 0),
        passed=passed,
        warned=warned,
        failed=failed,
        checks=checks,
    )


def format_report_table(report: ReadinessReport) -> str:
    lines = [
        "=== KAMU FIRSAT — ÜRETİM HAZIRLIK ÖN-KONTROL RAPORU ===",
        f"{'KONTROL':<30} | {'DURUM':<6} | AYRINTI",
        "-" * 96,
    ]
    for item in report.checks:
        lines.append(f"{item.name:<30} | {item.status:<6} | {item.detail}")
    lines.append("-" * 96)
    overall = "HAZIR (PASS)" if report.ok else "ENGEL VAR (FAIL)"
    lines.append(
        f"SONUÇ: {overall} — PASS: {report.passed} | WARN: {report.warned} | FAIL: {report.failed}"
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Kamu Fırsat v2.0.0 üretim ortamı ve PostgreSQL/Alembic ön-kontrol aracı."
    )
    parser.add_argument(
        "--skip-db",
        action="store_true",
        help="Yalnızca ortam değişkenlerini denetle, veritabanına bağlanma",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Çıktıyı JSON biçiminde yazdır",
    )
    args = parser.parse_args(argv)

    report = run_readiness_checks(check_db=not args.skip_db)
    if args.json:
        print(json.dumps(asdict(report), ensure_ascii=False, indent=2))
    else:
        print(format_report_table(report))
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
