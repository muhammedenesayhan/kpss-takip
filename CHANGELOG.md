# CHANGELOG.md — Sürüm Geçmişi ve Geri Alma Kayıtları

Bu proje [Keep a Changelog](https://keepachangelog.com/tr/1.1.0/) ve [Semantic Versioning](https://semver.org/) ilkelerini izler.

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
  - `postgres:16` servis konteyneri, `postgresql-client`, gizli dosya kontrolü, Alembic döngüsü ve tam `pytest -v` testi.
- **Kapsamlı Test Paketi (`tests/test_database_stage1.py`):**
  - 12 yeni Aşama 1 testi (mevcut 8 testle toplam 20/20 test geçer).
- **Dokümantasyon:**
  - `docs/DATABASE_SETUP.md`, `docs/DATABASE_MIGRATION.md`, `docs/DATABASE_BACKUP_RESTORE.md`, `docs/GITHUB_WORKFLOW.md`, `PROJECT_STATUS.md`, `NEXT_STEPS.md`, `ARCHITECTURE.md`, `CHANGELOG.md`.

### Değiştirilenler
- **`.github/workflows/daily_scan.yml`:** `data/kpss.db` için `actions/cache@v4` kullanımı tamamen kaldırıldı; `APP_ENV=production`, `secrets.DATABASE_URL` ön kontrolü ve `alembic upgrade head` zorunlu kılındı; eski Telegram/SMTP secret bağlamaları kaldırıldı.
- **`.gitignore`:** `.env.*`, `backups/`, `*.dump`, `*.sql*`, Firebase servis hesapları, Android imzalama anahtarları ve `local.properties` kuralları eklendi.
- **`Dockerfile`, `docker-compose.yml`, `render.yaml`, `.env.example`:** PostgreSQL 16 + Alembic üretim düzenine uyarlandı.

### Geri Alma (Rollback) Adımları
1. **Kod geri alma (kararlı `v1.0.0` sürümüne dönüş):**
   ```powershell
   git checkout v1.0.0
   ```
   *(veya dal üzerinde tek commit geri almak için `git revert <commit_hash>`)*
2. **Veritabanı şeması geri alma:**
   ```powershell
   alembic downgrade -1
   ```
3. **Veri kurtarma:** Kaynak `data/kpss.db` aktarım boyunca hiç değiştirilmemiştir; PostgreSQL için alınan `.dump` yedeği `scripts/restore_pg.py` ile ayrı bir veritabanına geri yüklenebilir.

---

## [1.0.0] — 2026-12-09 (Kararlı Taban Sürümü — `main@b46ed727`)

### Özet
- KPSS Ortaöğretim (`P94`) + KPSS şartsız lise kamu ilanları tarama, sınıflandırma, tekilleştirme ve FastAPI web yönetim paneli ilk kararlı sürümü (`v1.0.0` Git tag & GitHub Release).
- 7 tarayıcı modülü (Kariyer Kapısı, İŞKUR, Resmî Gazete, ÖSYM, 55 resmî kurum, Basın İlan Kurumu, haber keşif + resmî doğrulama).
- `tests/test_system.py` (`8/8 PASSED`).
