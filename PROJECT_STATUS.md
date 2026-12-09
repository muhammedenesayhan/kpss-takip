# PROJECT_STATUS.md — Kamu Fırsat (Güncel Proje Durumu)

**Son Güncelleme:** 10.12.2026 (`Europe/Istanbul`)  
**Proje:** Kamu Fırsat (Mevcut Python KPSS Takip Backend'i &rarr; Üretim PostgreSQL/FastAPI + Gelecek Android Uygulaması)  
**Aktif Aşama:** **Aşama 4.1 — Cihaz Kayıt, `push_deliveries` (`UNIQUE`) Şeması (Alembic `0006`) ve KVKK Veri Silme API'si (TAMAMLANDI — Kullanıcı Onayı Bekliyor)**

---

## 1. Git, Branch ve Sürüm Durumu

| Alan | Güncel Durum |
| :--- | :--- |
| **GitHub Deposu** | `muhammedenesayhan/kpss-takip` (`private`) |
| **Kararlı Üretim Dalı (`main`)** | `main@b46ed727` — Git tag & GitHub Release: **`v1.0.0`** *(dokunulmadan korunuyor)* |
| **Entegrasyon Dalı (`develop`)** | `develop@4620aa6` — Doğrulanmış Aşama 3 Checkpoint: **`v2.0.0-alpha.3`** (CI `#48401643718`, *onay öncesi merge yapılmadı*) |
| **Aktif Aşama 4.1 Dalı** | `feature/stage-4-devices-and-kvkk` *(Aşama 3 `develop` tabanından dallandı)* |

---

## 2. Aşama 4.1 Kapsamında Tamamlanan Altyapı ve API Katmanı

1. **Veritabanı Modelleri ve Alembic `0006_devices_and_push_deliveries` (`app/models.py`, `alembic/versions/0006_devices_and_push_deliveries.py`):**
   - `devices` tablosu: `Uuid` PK, `user_id` (`ON DELETE CASCADE`), benzersiz `device_install_id`, `fcm_token` + `fcm_token_hash` (SHA-256), `platform`/`app_version`/`os_version`/`is_active` ve `ix_devices_user_active` bileşik indeksi.
   - `push_deliveries` tablosu: `device_id`/`user_id`/`listing_id` (`ON DELETE CASCADE`, `listing_id` `daily_digest` için nullable), deterministik benzersiz `dedup_key` (`"{device_id}:{listing_id or 0}:{event_type}:{event_key}"`), `UNIQUE(device_id, listing_id, event_type, event_key)` (`uq_push_deliveries_event`) ve `ix_push_deliveries_user_claimed`. Hem `listing_id` dolu hem `listing_id=NULL` için çift bildirim engeli SQLite ve PostgreSQL 16 düzeyinde doğrulandı.
   - `alembic upgrade head` &rarr; `alembic check` (`0` fark) &rarr; `alembic downgrade -1` &rarr; `alembic upgrade head` hem SQLite hem PostgreSQL 16 üzerinde doğrulandı.
2. **Cihaz, Bildirim Geçmişi ve KVKK Veri Silme Uç Noktaları (`app/api/v1/endpoints/devices.py`, `notifications.py`, `users.py`):**
   - `POST /api/v1/devices/register` (`201`/`200` idempotent; cihaz el değiştirdiğinde eski sahibin cihaz/push geçmişi temizlenir + `device_reassigned` audit; ham token dönmez).
   - `PUT /api/v1/devices/fcm-token` (`200`, IDOR korumalı — başka kullanıcıda `403` + `idor_denied` audit).
   - `GET /api/v1/devices` (`200`, yalnızca maskeli önizleme).
   - `DELETE /api/v1/devices/me` (`200`, KVKK cihaz & push silme — kullanıcı hesabını ve oturumunu korur, `device_deleted` audit).
   - `DELETE /api/v1/users/me` (`200`, KVKK kalıcı hesap silme — Argon2id parola doğrulama + sıkı `5/dk` hız sınırı + önce kişisel verisiz `account_deleted` audit + `ON DELETE CASCADE` ile tüm çocuk verilerin silinmesi + eski JWT anında `401`).
   - `GET /api/v1/notifications` (`200`, sayfalanmış kullanıcı bildirim geçmişi; `fcm_token`, `fcm_message_id`, `dedup_key` ve dahili `error` sızdırmaz).
3. **Güvenlik Sertleştirmesi (`app/core/logging.py`, `app/core/rate_limit.py`, `app/main.py`):**
   - `SecretMaskingFilter` içine PEM / Firebase `private_key`, `private_key_id` ve `fcm_token` (key=value ve JSON) maskelemesi eklendi.
   - `/api/v1/devices/*` ve `/api/v1/notifications` için `Cache-Control: no-store` ve `Pragma: no-cache`, `DELETE /api/v1/users/me` için sıkı `users_delete` hız sınırı eklendi.

---

## 3. Doğrulanmış Test ve Güvenlik Durumu

- **`pytest -v` (Yerel Windows + İzole PostgreSQL 16 `kpss_test` + SQLite):** **`88 / 88 PASSED`** (`0 failed`, `0 skipped`, `0 warnings`, `91.94s`):
  - `tests/test_devices_and_kvkk_stage4_1.py`: **10 / 10 PASSED**
  - `tests/test_database_stage1.py`: **12 / 12 PASSED**
  - `tests/test_distributed_lock_stage3_1.py`: **4 / 4 PASSED**
  - `tests/test_p94_shield_and_structured_stage3_2.py`: **9 / 9 PASSED**
  - `tests/test_listings_bookmarks_preferences_stage3_3.py`: **6 / 6 PASSED**
  - `tests/test_stage3_e2e_checkpoint.py`: **6 / 6 PASSED**
  - `tests/test_fastapi_core_stage2.py`: **7 / 7 PASSED**
  - `tests/test_user_auth_stage2_2.py`: **7 / 7 PASSED**
  - `tests/test_jwt_rbac_stage2_3.py`: **7 / 7 PASSED**
  - `tests/test_security_hardening_stage2_4.py`: **7 / 7 PASSED**
  - `tests/test_stage2_e2e_checkpoint.py`: **5 / 5 PASSED**
  - `tests/test_system.py`: **8 / 8 PASSED**
- **OpenAPI Şeması:** **28 yol**, yanıt şemalarında `password_hash`, `token_hash` ve ham `fcm_token` sızıntısı sıfır.
- **Gizli Dosya Taraması (`git ls-files`):** `0` eşleşme (`SECRET_SCAN_CLEAN`).

---

## 4. Risk ve Açık Madde Özeti

| Öncelik | Konu | Durum | Planlanan Aşama |
| :--- | :--- | :--- | :--- |
| **P0** | **Eski Paylaşılan Telegram Bot Token'ı** | **`KAPATILDI (MANUEL DOĞRULANDI)`** | Kapatıldı |
| **P0** | **Dağıtık Tarama Kilidi (`pg_try_advisory_lock`) ve Eski Bildirim İzolasyonu** | **`VERIFIED` (Aşama 3.1)** | Kapatıldı |
| **P0** | **`devices` & `push_deliveries` (`UNIQUE` `dedup_key` + `event`) ve KVKK Veri Silme Ayrımı** | **`VERIFIED` (Aşama 4.1)** | Kapatıldı |
| **P0** | **FCM Gönderim Motoru (`firebase-admin`) ve Claim-Before-Send Worker Entegrasyonu** | **`PLANNED`** | **Aşama 4.2** |
| **P0 (MANUEL)** | **Canlı Bulut PostgreSQL, Firebase Servis Hesabı ve Üretim Ortam Değişkenleri** | **`OPEN (MANUEL)`** | Canlı dağıtım öncesi |
| **P1** | **Aşama 4 Kapanış E2E Checkpoint (`develop` / `v2.0.0-alpha.4`) ve Android Uygulaması** | **`PLANNED`** | Aşama 4.3–5 |
