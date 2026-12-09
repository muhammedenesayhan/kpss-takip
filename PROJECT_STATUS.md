# PROJECT_STATUS.md — Kamu Fırsat (Güncel Proje Durumu)

**Son Güncelleme:** 09.12.2026 (`Europe/Istanbul`)  
**Proje:** Kamu Fırsat (Mevcut Python KPSS Takip Backend'i &rarr; Üretim PostgreSQL/FastAPI + Gelecek Android Uygulaması)  
**Aktif Aşama:** **Aşama 2.3 — JWT Access/Refresh Token Yönetimi ve Kullanıcı Rolleri (RBAC) (TAMAMLANDI — Kullanıcı Onayı Bekliyor)**

---

## 1. Git, Branch ve Sürüm Durumu

| Alan | Güncel Durum |
| :--- | :--- |
| **GitHub Deposu** | `muhammedenesayhan/kpss-takip` (`private`) |
| **Kararlı Sürüm (`main`)** | `main@b46ed727` — Git tag & GitHub Release: **`v1.0.0`** *(dokunulmadan korunuyor)* |
| **Entegrasyon Dalı (`develop`)** | `develop@b46ed727` *(onay öncesi merge yapılmadı)* |
| **Aşama 1 Dalı (Tamamlandı)** | `feature/stage-1-database-infrastructure@df8ac5a` *(CI `#48300817879` yeşil)* |
| **Aşama 2.1 Dalı (Tamamlandı)** | `feature/stage-2-fastapi-core@3662829` *(CI `#48324324741` yeşil)* |
| **Aşama 2.2 Dalı (Tamamlandı)** | `feature/stage-2-user-auth@c701027` *(CI `#48376182574` yeşil)* |
| **Aktif Aşama 2.3 Dalı** | `feature/stage-2-jwt-rbac` *(Aşama 2.2 tabanından dallandı)* |
| **Yerel Araç Zinciri** | Python `3.12.10`, FastAPI `0.165.2`, Uvicorn `0.56.0`, Pydantic `2.14.4`, `PyJWT 2.15.1`, `argon2-cffi 25.1.0`, `email-validator 2.4.0`, SQLAlchemy `2.1.10`, `psycopg[binary] 3.3.10`, Alembic `1.20.1`, PostgreSQL `16.16` |

---

## 2. Aşama 2.3 Kapsamında Tamamlanan Bileşenler

1. **JWT Yapılandırması ve Fail-Closed Koruma (`app/core/config.py`, `app/core/security.py`, `app/core/logging.py`, `requirements.txt`):**
   - `PyJWT>=2.9` (`2.15.1`) eklendi; `alg="none"` ve izinli olmayan algoritmalar kesinlikle reddedilir (`HS256`/`HS384`/`HS512`).
   - `APP_ENV=production` iken eksik, yer tutucu, düşük entropili veya 32 karakterden kısa `JWT_SECRET_KEY` ile uygulama `SecurityConfigurationError` fırlatarak fail-closed durur.
   - `SecretMaskingFilter` içine JWT (`eyJ...`) ve `JWT_SECRET_KEY` otomatik maskelemesi eklendi.
2. **Alembic `0003_jwt_refresh_tokens_and_rbac` Migrasyonu (`app/models.py`, `alembic/versions/0003_jwt_refresh_tokens_and_rbac.py`):**
   - `user_sessions` tablosuna `jti` (unique, index), `family_id` (index), `replaced_by_jti` (nullable), `revoked_reason` (nullable) ve `ix_user_sessions_family_active` indeksi eklendi; mevcut 0002 satırları için veri kayıpsız backfill uygulanır.
   - Hem SQLite hem PostgreSQL 16 üzerinde `upgrade head` &rarr; `alembic check` (`0` fark) &rarr; `downgrade -1` (mevcut 5 tarama tablosu + `users` korunarak) &rarr; `upgrade head` doğrulandı.
3. **JWT Access/Refresh Rotation, Reuse Detection ve Oturum Listeleme:**
   - Kısa ömürlü Access JWT (`sub`, `role`, `sid`, `jti`, `type="access"`, `iat`, `nbf`, `exp`, `iss`, `aud`) ve Refresh JWT (`type="refresh"`, DB'de yalnızca SHA-256 `token_hash`).
   - `POST /api/v1/auth/login` (access + refresh çifti), `POST /api/v1/auth/refresh` (rotation + tekrar kullanımda tüm `family_id` iptali), `POST /api/v1/auth/logout`, `POST /api/v1/auth/logout-all`, `GET /api/v1/auth/sessions` (`token_hash`/ham token asla dönmez) ve `POST /api/v1/users/me/password` (diğer oturum ailelerini iptal eder).
4. **RBAC ve Yönetici Uç Noktaları (`app/api/v1/dependencies.py`, `app/services/admin_service.py`, `app/api/v1/endpoints/admin.py`):**
   - `require_roles(*allowed_roles)` ve `require_admin` bağımlılıkları (kimliksiz `401`, yetkisiz rol `403`).
   - `GET /api/v1/admin/users` (sayfalanmış, `password_hash` hariç), `PATCH /api/v1/admin/users/{user_id}/role` (kendi rolünü düşürme `400` engelli) ve `PATCH /api/v1/admin/users/{user_id}/status` (kendini pasife alma `400` engelli; pasife alınan kullanıcının tüm oturum/token'ları anında `user_deactivated` ile iptal edilir).
   - Açık HTTP üzerinden yetkisiz admin oluşturma arka kapısı yoktur.

---

## 3. Doğrulanmış Test Durumu

- **`pytest -v` (Yerel Windows + İzole PostgreSQL 16 `kpss_test` + SQLite):** **`41 / 41 PASSED`** (`0 failed`, `0 skipped`, `19.31s`):
  - `tests/test_database_stage1.py`: **12 / 12 PASSED**
  - `tests/test_fastapi_core_stage2.py`: **7 / 7 PASSED**
  - `tests/test_user_auth_stage2_2.py`: **7 / 7 PASSED**
  - `tests/test_jwt_rbac_stage2_3.py`: **7 / 7 PASSED**
  - `tests/test_system.py`: **8 / 8 PASSED** *(mevcut tarama, P94/lise sınıflandırma, tekilleştirme, panel ve CLI bozulmadı)*

---

## 4. Kalan Eksikler ve Sonraki Alt Aşamalarda Ele Alınacaklar

| Öncelik | Konu | Durum | Planlanan Aşama |
| :--- | :--- | :--- | :--- |
| **P0 (MANUEL)** | **Paylaşılan Eski Telegram Bot Token'ı** | Dış Telegram hesabında (`@BotFather`) iptal + `.env` / GitHub Secrets temizliği kullanıcı aksiyonu bekliyor | Manuel kullanıcı işlemi |
| **P0 (MANUEL)** | **Üretim Bulut PostgreSQL & Gizli Anahtarlar (`DATABASE_URL`, `JWT_SECRET_KEY`)** | Yerel PG 16 ve CI `postgres:16` üzerinde doğrulandı; canlı bulut ortamı henüz açılmadı | Üretim ortamı açılışında |
| **P0** | **Rate Limiting, Brute-Force Kilitleme, IDOR/BOLA, Güvenlik Başlıkları, CORS Sertleştirmesi ve Üretim `ADMIN_PASSWORD` Zorunluluğu** | Bu aşamanın kapsamı dışındaydı | **Aşama 2.4** |
| **P0 / P1** | **Kapsamlı Güvenlik Denetimi ve Aşama 2 Sürüm Checkpoint'i** | 2.4 sonrası yürütülecek | **Aşama 2.5** |
| **P1** | **Dağıtık Tarama Kilidi (`pg_advisory_lock`), İlan Filtreleme API'si (`/api/v1/listings`), Eski Bildirim İzolasyonu, FCM & Android** | Sonraki aşamalarda ele alınacak | Aşama 3+ |
