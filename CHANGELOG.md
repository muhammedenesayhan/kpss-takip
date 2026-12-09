# CHANGELOG.md — Sürüm Geçmişi ve Geri Alma Kayıtları

Bu proje [Keep a Changelog](https://keepachangelog.com/tr/1.1.0/) ve [Semantic Versioning](https://semver.org/) ilkelerini izler.

---

## [Unreleased] — Aşama 2.3: JWT Access/Refresh Token Rotation ve RBAC (`feature/stage-2-jwt-rbac`)

### Eklenenler
- **JWT Yapılandırması ve PyJWT Güvenliği (`app/core/config.py`, `app/core/security.py`, `requirements.txt`):**
  - `PyJWT>=2.9` bağımlılığı eklendi.
  - `JWT_SECRET_KEY` (üretimde `APP_ENV=production` iken eksik, yer tutucu veya 32 karakterden kısa ise fail-closed `SecurityConfigurationError`), `JWT_ALGORITHM` (yalnızca `HS256`/`HS384`/`HS512`; `alg="none"` reddi), `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` (15 dk), `JWT_REFRESH_TOKEN_EXPIRE_DAYS` (14 gün), `JWT_ISSUER`, `JWT_AUDIENCE`.
  - Kısa ömürlü Access JWT (`sub`, `role`, `sid`, `jti`, `type="access"`, `iat`, `nbf`, `exp`, `iss`, `aud`) ve Refresh JWT (`type="refresh"`) üretimi ve katı doğrulaması.
- **Alembic `0003_jwt_refresh_tokens_and_rbac` (`app/models.py`, `alembic/versions/0003_jwt_refresh_tokens_and_rbac.py`):**
  - `user_sessions` tablosuna `jti` (unique, index), `family_id` (index), `replaced_by_jti`, `revoked_reason` sütunları ve `ix_user_sessions_family_active` indeksi eklendi (mevcut 0002 satırları için veri kayıpsız backfill; mevcut 5 tarama tablosuna dokunulmaz).
- **Refresh Token Rotation, Reuse Detection ve Oturum Yönetimi (`app/services/auth_service.py`, `app/api/v1/endpoints/auth.py`):**
  - `POST /api/v1/auth/refresh` (rotation + tekrar kullanımda tüm `family_id` iptali) ve `GET /api/v1/auth/sessions` (`token_hash`/ham token döndürmez).
  - `POST /api/v1/auth/login` artık `token_type="Bearer"`, `access_token`, `refresh_token`, `access_token_expires_in`, `access_expires_at`, `refresh_expires_at` ve `user` döndürür; `logout`, `logout-all` ve parola değişikliği hem access hem refresh token'ları iptal eder.
- **RBAC ve Admin Uç Noktaları (`app/api/v1/dependencies.py`, `app/services/admin_service.py`, `app/api/v1/endpoints/admin.py`, `app/schemas/admin.py`):**
  - `require_roles(*allowed_roles)` ve `require_admin` bağımlılıkları (`401` / `403`).
  - `GET /api/v1/admin/users` (sayfalanmış, `password_hash` hariç), `PATCH /api/v1/admin/users/{user_id}/role` (kendi rolünü düşürme `400` engelli) ve `PATCH /api/v1/admin/users/{user_id}/status` (kendini pasife alma `400` engelli; pasife almada tüm oturum/token'lar anında iptal edilir).
- **Log Maskeleme (`app/core/logging.py`) ve Testler (`tests/test_jwt_rbac_stage2_3.py`):**
  - `SecretMaskingFilter` içine JWT (`eyJ...`) ve `JWT_SECRET_KEY` maskelemesi eklendi.
  - 7 yeni Aşama 2.3 testi eklendi — toplam **41/41 pytest** yeşil.

### Geri Alma (Rollback) Adımları
- Veritabanı şemasını `0002_add_users_and_sessions` sürümüne döndürmek için: `alembic downgrade -1`
- Aşama 2.2 kod tabanına dönmek için: `git checkout feature/stage-2-user-auth`
- Kararlı üretim tabanına (`v1.0.0`) dönmek için: `git checkout v1.0.0`

---

## [Unreleased] — Aşama 2.2: Kullanıcı Kayıt, Giriş, Çıkış ve Profil Sistemi (Argon2id) (`feature/stage-2-user-auth`)
- `users` & `user_sessions` modelleri, `0002_add_users_and_sessions` migrasyonu, OWASP Argon2id, dummy timing koruması, `/api/v1/auth/register`, `/login`, `/logout`, `/logout-all`, `/api/v1/users/me` (`GET`/`PATCH`), `/api/v1/users/me/password` (CI `#48376182574`, 34/34 test yeşil).

## [Unreleased] — Aşama 2.1: FastAPI Backend Temel Mimarisi (`feature/stage-2-fastapi-core`)
- `app/core/`, `app/api/v1/`, `app/schemas/`, `app/services/`, `app/repositories/`, `app/web/legacy_routes.py`, `/`, `/health`, `/api/v1/health`, `/api/v1/health/database`, ortam duyarlı Swagger (CI `#48324324741`, 27/27 test yeşil).

## [Unreleased] — Aşama 1: PostgreSQL, Alembic ve Yedekleme Altyapısı (`feature/stage-1-database-infrastructure`)
- PostgreSQL 16 + bağlantı havuzu + `APP_ENV=production` fail-closed + Alembic `0001_initial_baseline`, SQLite&rarr;PG aktarım, `pg_dump`/`pg_restore`, izole `postgres:16` CI (CI `#48300817879`, 20/20 test yeşil).

## [1.0.0] — 2026-12-09 (Kararlı Taban Sürümü — `main@b46ed727`)
- KPSS Ortaöğretim (`P94`) + KPSS şartsız lise kamu ilanları tarama, sınıflandırma, tekilleştirme ve FastAPI web yönetim paneli ilk kararlı sürümü (`8/8 PASSED`).
