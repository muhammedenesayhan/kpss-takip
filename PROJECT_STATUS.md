# PROJECT_STATUS.md — Kamu Fırsat (Güncel Proje Durumu)

**Son Güncelleme:** 09.12.2026 (`Europe/Istanbul`)  
**Proje:** Kamu Fırsat (Mevcut Python KPSS Takip Backend'i &rarr; Üretim PostgreSQL/FastAPI + Gelecek Android Uygulaması)  
**Aktif Aşama:** **Aşama 2.4 — API Güvenliği, Rate Limiting, Brute-Force, IDOR/BOLA ve Üretim Sertleştirmesi (TAMAMLANDI — Kullanıcı Onayı Bekliyor)**

---

## 1. Git, Branch ve Sürüm Durumu

| Alan | Güncel Durum |
| :--- | :--- |
| **GitHub Deposu** | `muhammedenesayhan/kpss-takip` (`private`) |
| **Kararlı Sürüm (`main`)** | `main@b46ed727` — Git tag & GitHub Release: **`v1.0.0`** *(dokunulmadan korunuyor)* |
| **Entegrasyon Dalı (`develop`)** | `develop@b46ed727` *(onay öncesi merge yapılmadı)* |
| **Tamamlanan Feature Dalları** | `feature/stage-1-database-infrastructure@df8ac5a` (CI `#48300817879`) · `feature/stage-2-fastapi-core@3662829` (CI `#48324324741`) · `feature/stage-2-user-auth@c701027` (CI `#48376182574`) · `feature/stage-2-jwt-rbac@88ef311` (CI `#48378968344`) |
| **Aktif Aşama 2.4 Dalı** | `feature/stage-2-security-hardening` *(Aşama 2.3 tabanından dallandı)* |

---

## 2. Aşama 2.4 Kapsamında Tamamlanan Güvenlik Katmanları

1. **Veritabanı ve Alembic `0004_security_hardening_and_audit_logs` (`app/models.py`, `alembic/versions/0004_security_hardening_and_audit_logs.py`):**
   - `users` tablosuna `failed_login_attempts` (Integer, `0` backfill) ve `locked_until` (`DateTime(timezone=True)`) eklendi.
   - `security_audit_logs` tablosu (UUID PK, `event_type`, `actor_user_id`, `target_user_id`, `ip_address`, `request_id`, `status`, `detail_safe`, `created_at`) ve 5 indeks oluşturuldu.
   - PostgreSQL'de `alembic_version.version_num` sütunu `VARCHAR(128)` olarak güvenle genişletildi; hem SQLite hem PostgreSQL 16 üzerinde `upgrade head` &rarr; `alembic check` (`0` fark) &rarr; `downgrade -1` (mevcut 5 tarama tablosu + `users`/`user_sessions` korunarak) &rarr; `upgrade head` doğrulandı.
2. **Thread-Safe Rate Limiting ve Anti-Spoofing IP Çözümleme (`app/core/rate_limit.py`, `app/main.py`):**
   - İleride Redis mağazasına uyumlu `RateLimitStore` soyutlaması + `InMemorySlidingWindowStore`.
   - `X-Forwarded-For` yalnızca yapılandırılmış `TRUSTED_PROXIES` IP/CIDR listesinden gelen isteklerde dikkate alınır (IP spoofing koruması).
   - Ayrı limit politikaları (`login`: 10/dk, `register`: 5/dk, `refresh`: 20/dk, `password`: 5/dk, genel `/api/v1/*`: 120/dk; sağlık uçları `/health`, `/healthz`, `/api/v1/health`, `/api/v1/health/database` muaf).
   - Limit aşımında `429 Too Many Requests` (`RATE_LIMIT_EXCEEDED`), `Retry-After`, `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`.
3. **Brute-Force Giriş Koruması ve Hesap Kilitleme (`app/services/auth_service.py`):**
   - Yapılandırılabilir `LOGIN_MAX_FAILED_ATTEMPTS=5` ve `LOGIN_LOCKOUT_MINUTES=15`.
   - Eşik aşıldığında hesap geçici kilitlenir (`429 ACCOUNT_LOCKED` + `Retry-After`); kilitliyken doğru parolayla bile giriş reddedilir.
   - Kilit süresi bitiminde ve başarılı girişte sayaç sıfırlanır; bilinmeyen e-posta dummy Argon2id zamanlama koruması bozulmadı.
4. **IDOR / BOLA Sahiplik Koruması (`app/api/v1/dependencies.py`, `auth.py`, `admin.py`):**
   - Yeniden kullanılabilir `ensure_resource_owner_or_admin` yardımcısı.
   - `DELETE /api/v1/auth/sessions/{session_id}` (başka kullanıcının oturumuna erişim `403` ile engellenir, diğer oturuma dokunulmaz, `idor_denied` audit kaydı yazılır).
   - `GET /api/v1/admin/users/{user_id}` yalnızca `admin` rolüne açık (normal kullanıcı `403`).
5. **Üretim Sertleştirmesi (P0) ve Güvenlik Başlıkları (`app/core/config.py`, `app/main.py`, `app/web/legacy_routes.py`):**
   - **P0 `ADMIN_PASSWORD` Fail-Closed:** `APP_ENV=production` iken boş, `< 12` karakter veya yer tutucu/zayıf `ADMIN_PASSWORD` ile başlama `SecurityConfigurationError` ile engellenir; `verify_admin` de üretimde şifresiz geçişe kesinlikle izin vermez (`503`).
   - **CORS Sertleştirmesi:** Üretimde `*` (wildcard) ve `http(s)` dışı origin'ler `SecurityConfigurationError` ile reddedilir; `*` + `allow_credentials=true` her ortamda yasaktır.
   - **HTTP Güvenlik Başlıkları:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: geolocation=(), microphone=(), camera=()`; `/api/v1/auth/*`, `/users/*`, `/admin/*` uçlarında `Cache-Control: no-store` ve `Pragma: no-cache`; üretimde `Strict-Transport-Security`.
   - **Audit Logging (`app/services/audit_service.py`):** `login_success`, `login_failed`, `account_locked`, `token_reuse_detected`, `password_changed`, `role_changed`, `status_changed`, `session_revoked`, `idor_denied` olayları gizli bilgi maskeli biçimde kalıcı kaydedilir.

---

## 3. Doğrulanmış Test Durumu

- **`pytest -v` (Yerel Windows + İzole PostgreSQL 16 `kpss_test` + SQLite):** **`48 / 48 PASSED`** (`0 failed`, `0 skipped`, `35.00s`):
  - `tests/test_database_stage1.py`: **12 / 12 PASSED**
  - `tests/test_fastapi_core_stage2.py`: **7 / 7 PASSED**
  - `tests/test_user_auth_stage2_2.py`: **7 / 7 PASSED**
  - `tests/test_jwt_rbac_stage2_3.py`: **7 / 7 PASSED**
  - `tests/test_security_hardening_stage2_4.py`: **7 / 7 PASSED**
  - `tests/test_system.py`: **8 / 8 PASSED** *(mevcut tarama, P94/lise, tekilleştirme, web paneli ve CLI bozulmadı)*

---

## 4. Kalan Eksikler ve Sonraki Aşamalarda Ele Alınacaklar

| Öncelik | Konu | Durum | Planlanan Aşama |
| :--- | :--- | :--- | :--- |
| **P0 (MANUEL)** | **Paylaşılan Eski Telegram Bot Token'ı** | Dış Telegram hesabında (`@BotFather`) iptal + `.env` / GitHub Secrets temizliği kullanıcı aksiyonu bekliyor | Manuel kullanıcı işlemi |
| **P0 (MANUEL)** | **Üretim Bulut Ortamı Değişkenleri** | Canlı bulut açılışında `DATABASE_URL`, `JWT_SECRET_KEY`, `ADMIN_PASSWORD`, `CORS_ALLOWED_ORIGINS`, `TRUSTED_PROXIES` girilmelidir | Üretim ortamı açılışında |
| **P1** | **Aşama 2 Kapanış Güvenlik Denetimi, API Rehberi ve Sürüm Checkpoint'i** | 2.1–2.4 uçtan uca doğrulaması, entegrasyon ve sürüm etiketi | **Aşama 2.5** |
| **P1** | **Çoklu Worker Paylaşımlı Rate Limit Mağazası (Redis) & Dağıtık Tarama Kilidi (`pg_advisory_lock`)** | `RateLimitStore` arayüzü hazır; çoklu konteyner/worker ölçeğinde Redis adaptörü ve `pg_advisory_lock` eklenecek | Aşama 3+ |
| **P1** | **İlan Filtreleme REST API'si (`/api/v1/listings`), Eski Bildirim İzolasyonu, FCM & Android** | Sonraki aşamaların kapsamında | Aşama 3+ |
