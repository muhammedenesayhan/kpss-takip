# CHANGELOG.md — Sürüm Geçmişi ve Geri Alma Kayıtları

Bu proje [Keep a Changelog](https://keepachangelog.com/tr/1.1.0/) ve [Semantic Versioning](https://semver.org/) ilkelerini izler.

---

## [Unreleased] — Aşama 2.4: API Güvenliği, Rate Limiting, Brute-Force, IDOR/BOLA ve Üretim Sertleştirmesi (`feature/stage-2-security-hardening`)

### Eklenenler
- **Alembic `0004_security_hardening_and_audit_logs` (`app/models.py`, `alembic/versions/0004_security_hardening_and_audit_logs.py`):**
  - `users` tablosuna `failed_login_attempts` (`0` backfill) ve `locked_until` (`DateTime(timezone=True)`) sütunları eklendi.
  - Kalıcı `security_audit_logs` tablosu ve 5 sorgu indeksi oluşturuldu.
  - PostgreSQL'de `alembic_version.version_num` `VARCHAR(128)` olarak güvenle genişletildi.
- **Rate Limiting & Anti-Spoofing IP Çözümleme (`app/core/rate_limit.py`, `app/core/exceptions.py`, `app/main.py`):**
  - `RateLimitStore` soyutlaması + thread-safe `InMemorySlidingWindowStore`.
  - `TRUSTED_PROXIES` (IP/CIDR) dışındaki sahte `X-Forwarded-For` başlıklarını yok sayan `resolve_client_ip`.
  - Uç nokta bazlı limitler (`login` 10/dk, `register` 5/dk, `refresh` 20/dk, `password` 5/dk, genel `/api/v1/*` 120/dk; sağlık uçları muaf), `TooManyRequestsError` (`429`), `Retry-After` ve `X-RateLimit-*` başlıkları.
- **Brute-Force Hesap Kilitleme (`app/services/auth_service.py`):**
  - `LOGIN_MAX_FAILED_ATTEMPTS=5` / `LOGIN_LOCKOUT_MINUTES=15`; eşik aşımında geçici kilit (`429 ACCOUNT_LOCKED` + `Retry-After`), kilitliyken doğru parolayla bile giriş reddi, başarılı girişte ve süre sonu sıfırlama.
- **IDOR / BOLA Sahiplik Koruması (`app/api/v1/dependencies.py`, `app/api/v1/endpoints/auth.py`, `app/api/v1/endpoints/admin.py`):**
  - `ensure_resource_owner_or_admin` yardımcısı.
  - `DELETE /api/v1/auth/sessions/{session_id}` (başka kullanıcı oturumunda `403` + `idor_denied` audit kaydı).
  - `GET /api/v1/admin/users/{user_id}` (yalnızca admin rolüne açık, normal kullanıcı `403`).
- **Üretim Sertleştirmesi ve Güvenlik Başlıkları (`app/core/config.py`, `app/main.py`, `app/web/legacy_routes.py`):**
  - Üretimde boş/zayıf/yer tutucu `ADMIN_PASSWORD` (P0) ve wildcard/geçersiz `CORS_ALLOWED_ORIGINS` fail-closed engeli (`SecurityConfigurationError` + `verify_admin` `503` koruması).
  - Tüm yanıtlarda `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`; hassas uçlarda `Cache-Control: no-store` & `Pragma: no-cache`; üretimde `Strict-Transport-Security` (HSTS).
- **Kalıcı Güvenlik Denetim Günlüğü (`app/repositories/audit_repository.py`, `app/services/audit_service.py`):**
  - `login_success`, `login_failed`, `account_locked`, `token_reuse_detected`, `password_changed`, `role_changed`, `status_changed`, `session_revoked`, `idor_denied` olaylarının gizli bilgi maskeli kaydı.
- **Testler (`tests/test_security_hardening_stage2_4.py`):**
  - 7 yeni Aşama 2.4 testi — toplam **48/48 pytest** yeşil.

### Geri Alma (Rollback) Adımları
- Veritabanı şemasını `0003_jwt_refresh_tokens_and_rbac` sürümüne döndürmek için: `alembic downgrade -1`
- Aşama 2.3 kod tabanına dönmek için: `git checkout feature/stage-2-jwt-rbac`
- Kararlı üretim tabanına (`v1.0.0`) dönmek için: `git checkout v1.0.0`

---

## [Unreleased] — Aşama 2.3: JWT Access/Refresh Token Rotation ve RBAC (`feature/stage-2-jwt-rbac`)
- `PyJWT>=2.9`, fail-closed `JWT_SECRET_KEY`, `0003_jwt_refresh_tokens_and_rbac`, refresh token rotation + reuse detection, `/api/v1/auth/sessions`, RBAC `require_roles`/`require_admin` ve `/api/v1/admin/users` (CI `#48378968344`, 41/41 test yeşil).

## [Unreleased] — Aşama 2.2: Kullanıcı Kayıt, Giriş, Çıkış ve Profil Sistemi (Argon2id) (`feature/stage-2-user-auth`)
- `users` & `user_sessions` modelleri, `0002_add_users_and_sessions`, OWASP Argon2id, dummy timing koruması, `/api/v1/auth/*` ve `/api/v1/users/*` (CI `#48376182574`, 34/34 test yeşil).

## [Unreleased] — Aşama 2.1: FastAPI Backend Temel Mimarisi (`feature/stage-2-fastapi-core`)
- `app/core/`, `app/api/v1/`, `app/schemas/`, `app/services/`, `app/repositories/`, `app/web/legacy_routes.py`, `/`, `/health`, `/api/v1/health`, `/api/v1/health/database`, ortam duyarlı Swagger (CI `#48324324741`, 27/27 test yeşil).

## [Unreleased] — Aşama 1: PostgreSQL, Alembic ve Yedekleme Altyapısı (`feature/stage-1-database-infrastructure`)
- PostgreSQL 16 + bağlantı havuzu + `APP_ENV=production` fail-closed + Alembic `0001_initial_baseline`, SQLite&rarr;PG aktarım, `pg_dump`/`pg_restore`, izole `postgres:16` CI (CI `#48300817879`, 20/20 test yeşil).

## [1.0.0] — 2026-12-09 (Kararlı Taban Sürümü — `main@b46ed727`)
- KPSS Ortaöğretim (`P94`) + KPSS şartsız lise kamu ilanları tarama, sınıflandırma, tekilleştirme ve FastAPI web yönetim paneli ilk kararlı sürümü (`8/8 PASSED`).
