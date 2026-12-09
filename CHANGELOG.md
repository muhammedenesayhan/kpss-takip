# CHANGELOG.md — Sürüm Geçmişi ve Geri Alma Kayıtları

Bu proje [Keep a Changelog](https://keepachangelog.com/tr/1.1.0/) ve [Semantic Versioning](https://semver.org/) ilkelerini izler.

---

## [Unreleased] — Aşama 3.1: Dağıtık Tarama Kilidi (`pg_try_advisory_lock`) ve Eski Bildirim İzolasyonu (`feature/stage-3-distributed-lock`)

### Eklenenler
- **PostgreSQL Dağıtık Tarama Kilidi (`app/core/locks.py`, `app/pipeline.py`):**
  - Deterministik 64-bit anahtarla (`kamu_firsat:full_scan_lock`) `pg_try_advisory_lock` / `pg_advisory_unlock` (dedicated `AUTOCOMMIT` bağlantısı, `idle in transaction` oluşmaz) ve `pg_locks` çapraz bağlantı durum sorgusu.
  - Yerel SQLite geliştirme/test için veritabanı URL + kilit adına bağlı thread-safe `threading.Lock` fallback.
  - `run_full_scan()` kilit başka bir süreç/worker tarafından tutuluyorsa bloklamadan `status="skipped_locked"`, `already_running=True` döner; istisna durumunda da kilit `finally` bloğunda kesinlikle serbest bırakılır.
- **Eski Telegram/SMTP Bildirimlerinin Yapısal İzolasyonu (`app/config.py`, `app/core/config.py`, `app/pipeline.py`, `app/notifier.py`, `app/telegram_notifier.py`, `app/scheduler.py`, `cli.py`, `app/web/legacy_routes.py`, `.env.example`):**
  - `ENABLE_LEGACY_NOTIFICATIONS` ortam değişkeni eklendi (**varsayılan: `false`**).
  - Kapalıyken pipeline, scheduler, CLI ve eski web paneli aksiyonları hiçbir dış SMTP/Telegram isteği yapmadan güvenli `legacy_notifications_disabled` yanıtı döndürür; rapor payload üreticileri ve `tests/test_system.py` korunur.
- **Testler (`tests/test_distributed_lock_stage3_1.py`):**
  - Gerçek çift bağlantılı PostgreSQL 16 advisory lock çakışma & istisna sonrası serbest bırakma, SQLite fallback ve tüm giriş noktalarında Telegram/SMTP izolasyonu testleri — **57/57 pytest PASSED, 0 uyarı**, `alembic check` = `0` fark.

### Geri Alma (Rollback) Adımları
- Aşama 2 checkpoint'ine (`v2.0.0-alpha.2`) dönmek için: `git checkout v2.0.0-alpha.2` (bu aşamada şema/Alembic değişikliği yoktur).
- Kararlı üretim tabanına (`v1.0.0`) dönmek için: `git checkout v1.0.0`

---

## [2.0.0-alpha.2] — 2026-12-09 (Aşama 2 Doğrulanmış Backend Checkpoint'i — `develop` / `feature/stage-2-checkpoint`)

### Eklenenler
- **Uçtan Uca E2E, OpenAPI, Fail-Closed ve Alembic Tam Zincir Testleri (`tests/test_stage2_e2e_checkpoint.py`):**
  - Hem SQLite hem izole PostgreSQL 16 üzerinde tam Aşama 2 kullanıcı & admin yaşam döngüsü testi.
  - `/openapi.json` tam denetimi (17 uç nokta, `HTTPBearer` şeması, legacy SSR rotalarının sızmaması, sıfır `password_hash`/`token_hash` alanı).
  - `APP_ENV=production` fail-closed toplu doğrulama matrisi (`DATABASE_URL`, `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `ADMIN_PASSWORD`, `CORS_ALLOWED_ORIGINS`).
  - Alembic `0001`–`0004` tam zincir (`upgrade head` &rarr; `check` &rarr; `downgrade -1` &rarr; `downgrade base` &rarr; `upgrade head` &rarr; `check`) doğrulaması.
- **API ve Güvenlik Dokümantasyonu:**
  - `docs/API_V1_REFERENCE.md`: Tüm `/api/v1/*` uçları, hata zarfı/kodları, rate limitler ve Android (`Retrofit`/`OkHttp`) single-flight JWT yenileme rehberi.
  - `docs/SECURITY_CHECKLIST_STAGE2.md`: Aşama 1–2.5 güvenlik ve veri bütünlüğü denetim tablosu (eski Telegram bot token'ı **`KAPATILDI (MANUEL DOĞRULANDI)`** olarak kaydedildi).

### Değiştirilenler / Teknik Temizlik
- **Python 3.12 Deprecation Temizliği (Şema Değişikliği Yok):**
  - `app/models.py` içine naive UTC yardımcısı (`utcnow_naive()`) eklendi; `app/models.py`, `app/pipeline.py`, `app/notifier.py`, `app/telegram_notifier.py` ve `tests/test_system.py` içindeki tüm `datetime.utcnow()` çağrıları temizlendi (`alembic check` = `0` fark).
  - `tests/test_jwt_rbac_stage2_3.py` ve `tests/test_security_hardening_stage2_4.py` içindeki SQLite tarih adaptörü uyarıları giderildi (**53/53 pytest PASSED, 0 uyarı**).
- Varsayılan `APP_VERSION` etiketi `2.0.0-alpha.2` ile hizalandı (`app/core/config.py`, `app/schemas/health.py`, `.env.example`).

### Geri Alma (Rollback) Adımları
- Bir önceki Aşama 2.4 noktasına dönmek için: `git checkout feature/stage-2-security-hardening`
- Veritabanını adım adım geri almak için: `alembic downgrade -1` (veya `alembic downgrade 0001_initial_baseline`)
- Kararlı üretim tabanına (`v1.0.0`) dönmek için: `git checkout v1.0.0` (dokunulmamış `main@b46ed727`)

---

## [Aşama 2.4] — API Güvenliği, Rate Limiting, Brute-Force, IDOR/BOLA ve Üretim Sertleştirmesi (`feature/stage-2-security-hardening@d35f463`)
- Alembic `0004_security_hardening_and_audit_logs` (`users.failed_login_attempts`, `users.locked_until`, `security_audit_logs`, PG `alembic_version` `VARCHAR(128)`).
- Thread-safe sliding-window rate limiter (`RateLimitStore`, `TRUSTED_PROXIES` anti-spoofing, `429` + `Retry-After` + `X-RateLimit-*`).
- Brute-force hesap kilitleme, IDOR/BOLA sahiplik koruması (`DELETE /api/v1/auth/sessions/{session_id}`, `GET /api/v1/admin/users/{user_id}`), üretim fail-closed `ADMIN_PASSWORD` & CORS wildcard engeli, HTTP güvenlik başlıkları ve kalıcı `security_audit_logs` (CI `#48381694706`, 48/48 test yeşil).

## [Aşama 2.3] — JWT Access/Refresh Token Rotation ve RBAC (`feature/stage-2-jwt-rbac@88ef311`)
- `PyJWT>=2.9`, fail-closed `JWT_SECRET_KEY`, `0003_jwt_refresh_tokens_and_rbac`, refresh token rotation + reuse detection, `/api/v1/auth/sessions`, RBAC `require_roles`/`require_admin` ve `/api/v1/admin/users` (CI `#48378968344`, 41/41 test yeşil).

## [Aşama 2.2] — Kullanıcı Kayıt, Giriş, Çıkış ve Profil Sistemi (Argon2id) (`feature/stage-2-user-auth@c701027`)
- `users` & `user_sessions` modelleri, `0002_add_users_and_sessions`, OWASP Argon2id, dummy timing koruması, `/api/v1/auth/*` ve `/api/v1/users/*` (CI `#48376182574`, 34/34 test yeşil).

## [Aşama 2.1] — FastAPI Backend Temel Mimarisi (`feature/stage-2-fastapi-core@3662829`)
- `app/core/`, `app/api/v1/`, `app/schemas/`, `app/services/`, `app/repositories/`, `app/web/legacy_routes.py`, `/`, `/health`, `/api/v1/health`, `/api/v1/health/database`, ortam duyarlı Swagger (CI `#48324324741`, 27/27 test yeşil).

## [Aşama 1] — PostgreSQL, Alembic ve Yedekleme Altyapısı (`feature/stage-1-database-infrastructure@df8ac5a`)
- PostgreSQL 16 + bağlantı havuzu + `APP_ENV=production` fail-closed + Alembic `0001_initial_baseline`, SQLite&rarr;PG aktarım, `pg_dump`/`pg_restore`, izole `postgres:16` CI (CI `#48300817879`, 20/20 test yeşil).

## [1.0.0] — 2026-12-09 (Kararlı Taban Sürümü — `main@b46ed727`)
- KPSS Ortaöğretim (`P94`) + KPSS şartsız lise kamu ilanları tarama, sınıflandırma, tekilleştirme ve FastAPI web yönetim paneli ilk kararlı sürümü (`8/8 PASSED`).
