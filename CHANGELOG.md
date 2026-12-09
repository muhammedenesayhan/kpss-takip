# CHANGELOG.md — Sürüm Geçmişi ve Geri Alma Kayıtları

Bu proje [Keep a Changelog](https://keepachangelog.com/tr/1.1.0/) ve [Semantic Versioning](https://semver.org/) ilkelerini izler.

---

## [Unreleased] — Aşama 2.2: Kullanıcı Kayıt, Giriş, Çıkış ve Profil Sistemi (Argon2id) (`feature/stage-2-user-auth`)

### Eklenenler
- **Veritabanı Modelleri ve Migrasyon (`app/models.py`, `alembic/versions/0002_add_users_and_sessions.py`):**
  - `users` (UUID PK, unique/index `email`, `password_hash`, `full_name`, `role`, `kpss_score_type`, `kpss_score`, `preferred_city`, `is_active`, `is_verified`, `created_at`, `updated_at`, `last_login_at`) ve `user_sessions` (UUID PK, `user_id` FK `ON DELETE CASCADE`, unique/index SHA-256 `token_hash`, `is_revoked`, `expires_at`, `revoked_at`, `created_at`, `last_used_at`, `user_agent`, `ip_address`) tabloları.
  - PostgreSQL 16 ve SQLite uyumlu `0002_add_users_and_sessions` migrasyonu (`down_revision = 0001_initial_baseline`, mevcut 5 tabloya dokunmaz).
- **Argon2id Parola Güvenliği ve Oturum Token'ları (`app/core/security.py`):**
  - OWASP uyumlu Argon2id hashleme, sabit zamanlı doğrulama, otomatik rehash (`check_needs_rehash`), bilinmeyen e-posta denemeleri için sahte (dummy) zamanlama koruması ve güçlü parola politikası (8–128 karakter, büyük/küçük harf, rakam).
  - 256-bit kriptografik rastgele sunucu oturum token'ı (`kf_sess_...`) ve veritabanında yalnızca SHA-256 özeti saklama (`SESSION_TTL_HOURS`).
- **Auth & Profil Uç Noktaları (`app/schemas/auth.py`, `app/schemas/user.py`, `app/repositories/`, `app/services/`, `app/api/v1/`):**
  - `POST /api/v1/auth/register` (`201 Created`, `409 Conflict`, `extra="forbid"` mass-assignment koruması, sunucu taraflı `role="user"`).
  - `POST /api/v1/auth/login` (`200 OK`, birleşik güvenli `401` mesajı, pasif hesap `403`).
  - `POST /api/v1/auth/logout` (`200 OK`) ve `POST /api/v1/auth/logout-all` (`200 OK`).
  - `GET /api/v1/users/me`, `PATCH /api/v1/users/me` (yalnızca güvenli profil alanları) ve `POST /api/v1/users/me/password` (diğer oturumları otomatik sonlandırır).
- **Hata Sınıfları ve Log Maskeleme (`app/core/exceptions.py`, `app/core/logging.py`):**
  - `UnauthorizedError` (401), `ForbiddenError` (403), `ConflictError` (409).
  - `SecretMaskingFilter` içine Argon2 hash (`$argon2id$...`) ve oturum token (`kf_sess_...`) maskelemesi eklendi.
- **Testler (`tests/test_user_auth_stage2_2.py`):**
  - 7 kapsamlı test grubu (Alembic 0002 SQLite + PG 16, kayıt/normalizasyon/409/Argon2id, zayıf parola & mass-assignment reddi, giriş/401/403/rehash/SHA-256 oturum, logout/logout-all/süresi dolmuş oturum, profil GET/PATCH/parola değişikliği/CASCADE, log maskeleme) — toplam **34/34 pytest** yeşil.

### Değiştirilenler
- **`requirements.txt`:** `argon2-cffi>=23.1` ve `email-validator>=2.1` eklendi.
- **`app/core/config.py`, `.env.example`:** `SESSION_TTL_HOURS` ortam değişkeni eklendi.
- **`app/api/v1/router.py`, `app/schemas/__init__.py`:** `auth` ve `users` router/şemaları bağlandı.
- **`scripts/migrate_sqlite_to_pg.py`, `tests/test_database_stage1.py`:** `0002_add_users_and_sessions` sonrası eski 5 tablolu SQLite geçiş doğrulaması ve Alembic head/base testleri uyumlu hâle getirildi.

### Geri Alma (Rollback) Adımları
- Şemayı `0001_initial_baseline` sürümüne döndürmek için (mevcut 5 tablo ve verileri korunur): `alembic downgrade -1`
- Aşama 2.1 kod tabanına dönmek için: `git checkout feature/stage-2-fastapi-core`
- Kararlı üretim tabanına (`v1.0.0`) dönmek için: `git checkout v1.0.0`

---

## [Unreleased] — Aşama 2.1: FastAPI Backend Temel Mimarisi (`feature/stage-2-fastapi-core`)

### Eklenenler
- **Çekirdek Altyapı (`app/core/`):** `config.py`, `database.py`, `logging.py`, `exceptions.py`.
- **Sürümlendirilmiş REST API (`/api/v1/`) ve Katmanlı Mimari:** `app/api/v1/router.py`, `app/api/v1/endpoints/health.py`, `app/schemas/`, `app/repositories/health_repository.py`, `app/services/health_service.py`.
- **Uygulama Uç Noktaları ve Swagger Yapılandırması (`app/main.py`, `app/web/legacy_routes.py`):** `create_app()`, `GET /`, `GET /health`, `/api/v1/health`, `/api/v1/health/database`, ortam duyarlı `/docs`, `/redoc`, `/openapi.json`.
- **Testler (`tests/test_fastapi_core_stage2.py`):** 7 test (toplam 27/27 test yeşil, CI `#48324324741`).

---

## [Unreleased] — Aşama 1: PostgreSQL, Alembic ve Yedekleme Altyapısı (`feature/stage-1-database-infrastructure`)

### Eklenenler
- PostgreSQL 16 + `psycopg[binary]` bağlantı havuzu + `APP_ENV=production` fail-closed koruması + Alembic `0001_initial_baseline`.
- SQLite &rarr; PostgreSQL idempotent aktarım (`scripts/migrate_sqlite_to_pg.py`), `pg_dump` / `pg_restore` betikleri (`scripts/backup_pg.py`, `scripts/restore_pg.py`), izole `postgres:16` CI (`.github/workflows/ci.yml`), SQLite cache'siz `daily_scan.yml` ve `docs/*.md`.

---

## [1.0.0] — 2026-12-09 (Kararlı Taban Sürümü — `main@b46ed727`)

### Özet
- KPSS Ortaöğretim (`P94`) + KPSS şartsız lise kamu ilanları tarama, sınıflandırma, tekilleştirme ve FastAPI web yönetim paneli ilk kararlı sürümü (`v1.0.0` Git tag & GitHub Release).
- `tests/test_system.py` (`8/8 PASSED`).
