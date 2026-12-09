# CHANGELOG.md — Sürüm Geçmişi ve Geri Alma Kayıtları

Bu proje [Keep a Changelog](https://keepachangelog.com/tr/1.1.0/) ve [Semantic Versioning](https://semver.org/) ilkelerini izler.

---

## [Unreleased] — Aşama 2.1: FastAPI Backend Temel Mimarisi (`feature/stage-2-fastapi-core`)

### Eklenenler
- **Çekirdek Altyapı (`app/core/`):**
  - `app/core/config.py`: Aşama 1 `app/config.py` üzerine `ApiSettings` (`APP_NAME`, `APP_VERSION`, `API_V1_PREFIX`, üretimde varsayılan kapalı `API_DOCS_ENABLED`, `CORS_ALLOWED_ORIGINS`, `LOG_JSON`).
  - `app/core/database.py`: FastAPI `Depends(get_db)` session ve `Depends(get_db_engine)` köprüsü.
  - `app/core/logging.py`: Merkezi loglama, `X-Request-ID` korelasyonu ve parola/DSN/Bearer/bot-token otomatik maskeleme filtresi (`SecretMaskingFilter`).
  - `app/core/exceptions.py`: `AppError` hiyerarşisi (`BadRequestError`, `NotFoundError`, `DatabaseUnavailableError`) ve güvenli global JSON hata yakalayıcıları.
- **Sürümlendirilmiş REST API (`/api/v1/`) ve Katmanlı Mimari:**
  - `app/api/v1/router.py` ve `app/api/v1/endpoints/health.py` (`GET /api/v1/health`, `GET /api/v1/health/database`).
  - `app/schemas/` paketi (`common.py`, `health.py`, geriye dönük uyumlu `scraping.py` & `__init__.py`).
  - `app/repositories/health_repository.py` ve `app/services/health_service.py`.
- **Uygulama Uç Noktaları ve Swagger Yapılandırması (`app/main.py`):**
  - `create_app()` fabrikası, `GET /` (API kök JSON + tarayıcı HTML geriye dönük uyumluluğu), `GET /health`, `/docs`, `/redoc`, `/openapi.json` (üretimde `API_DOCS_ENABLED` ile yapılandırılabilir).
- **Testler (`tests/test_fastapi_core_stage2.py`):**
  - 7 yeni test (başlatma, sağlık uçları, izole PostgreSQL sağlık testi, hatalı DB `503` + sıfır sızıntı, API sürümleme, geliştirme/üretim Swagger ayarları, merkezi hata yönetimi ve log maskeleme) — toplam **27/27 test** yeşil.

### Değiştirilenler
- **`app/schemas.py` &rarr; `app/schemas/scraping.py` + `app/schemas/__init__.py`:** Mevcut tüm `RawListing` / `RawPosition` importları kırılmadan paket yapısına geçirildi.
- **`app/web/legacy_routes.py`:** Mevcut Jinja2 SSR yönetim paneli ve `/healthz` rotaları REST API'den ayrılıp OpenAPI şeması dışına (`include_in_schema=False`) alındı.
- **`requirements.txt`, `.env.example`, `README.md`, `PROJECT_STATUS.md`, `NEXT_STEPS.md`:** Pydantic v2 ve FastAPI çalıştırma/Swagger güvenlik talimatları eklendi.

### Geri Alma (Rollback) Adımları
- Aşama 1 durumuna dönmek için: `git checkout feature/stage-1-database-infrastructure`
- Kararlı üretim tabanına (`v1.0.0`) dönmek için: `git checkout v1.0.0`
- Tek commit geri alma: `git revert <commit_hash>`

---

## [Unreleased] — Aşama 1: PostgreSQL, Alembic ve Yedekleme Altyapısı (`feature/stage-1-database-infrastructure`)

### Eklenenler
- **PostgreSQL 16 & Bağlantı Havuzu (`app/config.py`, `app/db.py`, `requirements.txt`):**
  - Windows ve Linux uyumlu `psycopg[binary]>=3.1` ve `alembic>=1.13` bağımlılıkları.
  - `APP_ENV` ortam ayrımı ve üretimde (`APP_ENV=production`) eksik/SQLite `DATABASE_URL` için fail-closed koruma (`DatabaseConfigurationError`).
  - `pool_size`, `max_overflow`, `pool_timeout`, `pool_recycle`, `pool_pre_ping=True` ve parola maskeleme (`mask_database_url`).
  - Üretimde `Base.metadata.create_all()` kullanımını engelleyen `init_db()` şema doğrulama mekanizması.
- **Alembic Migrasyon Altyapısı (`alembic.ini`, `alembic/env.py`, `alembic/versions/0001_initial_baseline.py`):**
  - Mevcut 5 tabloyu (`listings`, `processed_documents`, `scan_runs`, `source_status`, `email_logs`), 10 indeksi ve `listings.duplicate_of -> listings.id` self-referential foreign key kısıtını içeren `0001_initial_baseline` migrasyonu (`upgrade` + `downgrade`).
- **SQLite &rarr; PostgreSQL Aktarım ve Doğrulama Aracı (`scripts/migrate_sqlite_to_pg.py`):**
  - Değiştirilmeyen SHA-256 ön yedeği, salt okunur kaynak açılışı, ID + `setval` sequence koruması, `ON CONFLICT DO NOTHING` idempotency, kayıt bazlı hata raporu ve kapsamlı ön/son bütünlük doğrulaması.
- **PostgreSQL Yedekleme ve Geri Yükleme Araçları (`scripts/backup_pg.py`, `scripts/restore_pg.py`):**
  - `pg_dump --format=custom` + `.sha256` üretimi + 14–30 gün saklama temizliği.
  - `pg_restore` ayrı test veritabanı geri yükleme doğrulaması ve dolu veritabanı üzerine yazma koruması.
- **İzole CI Test İş Akışı (`.github/workflows/ci.yml`):**
  - `ubuntu-24.04`, `postgres:16` servis konteyneri, `postgresql-client-16`, gizli dosya kontrolü, Alembic döngüsü ve tam `pytest -v` testi.
- **Dokümantasyon:**
  - `docs/DATABASE_SETUP.md`, `docs/DATABASE_MIGRATION.md`, `docs/DATABASE_BACKUP_RESTORE.md`, `docs/GITHUB_WORKFLOW.md`, `PROJECT_STATUS.md`, `NEXT_STEPS.md`, `ARCHITECTURE.md`, `CHANGELOG.md`.

### Değiştirilenler
- **`.github/workflows/daily_scan.yml`:** `data/kpss.db` için `actions/cache@v4` kullanımı tamamen kaldırıldı; `APP_ENV=production`, `secrets.DATABASE_URL` ön kontrolü ve `alembic upgrade head` zorunlu kılındı; eski Telegram/SMTP secret bağlamaları kaldırıldı.
- **`.gitignore`:** `.env.*`, `backups/`, `*.dump`, `*.sql*`, Firebase servis hesapları, Android imzalama anahtarları ve `local.properties` kuralları eklendi.
- **`Dockerfile`, `docker-compose.yml`, `render.yaml`, `.env.example`:** PostgreSQL 16 + Alembic üretim düzenine uyarlandı.

---

## [1.0.0] — 2026-12-09 (Kararlı Taban Sürümü — `main@b46ed727`)

### Özet
- KPSS Ortaöğretim (`P94`) + KPSS şartsız lise kamu ilanları tarama, sınıflandırma, tekilleştirme ve FastAPI web yönetim paneli ilk kararlı sürümü (`v1.0.0` Git tag & GitHub Release).
- 7 tarayıcı modülü (Kariyer Kapısı, İŞKUR, Resmî Gazete, ÖSYM, 55 resmî kurum, Basın İlan Kurumu, haber keşif + resmî doğrulama).
- `tests/test_system.py` (`8/8 PASSED`).
