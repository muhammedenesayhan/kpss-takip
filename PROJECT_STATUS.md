# PROJECT_STATUS.md — Kamu Fırsat (Güncel Proje Durumu)

**Son Güncelleme:** 10.12.2026 (`Europe/Istanbul`)  
**Proje:** Kamu Fırsat (Mevcut Python KPSS Takip Backend'i &rarr; Üretim PostgreSQL/FastAPI + Gelecek Android Uygulaması)  
**Aktif Aşama:** **Aşama 4 (4.1–4.3) — Cihaz Kaydı, KVKK Veri Silme Ayrımı, Atomik Claim-Before-Send FCM Motoru ve Uyum Checkpoint'i (TAMAMLANDI — `develop@v2.0.0-alpha.4`, Aşama 5 Onayı Bekliyor)**

---

## 1. Git, Branch ve Sürüm Durumu

| Alan | Güncel Durum |
| :--- | :--- |
| **GitHub Deposu** | `muhammedenesayhan/kpss-takip` (`private`) |
| **Kararlı Üretim Dalı (`main`)** | `main@b46ed727` — Git tag & GitHub Release: **`v1.0.0`** *(dokunulmadan korunuyor)* |
| **Entegrasyon Dalı (`develop`)** | **Aşama 4 Doğrulanmış Checkpoint:** Git tag **`v2.0.0-alpha.4`** *(önceki checkpoint'ler: `v2.0.0-alpha.3`, `v2.0.0-alpha.2`)* |
| **Tamamlanan Aşama 4 Dalları** | `feature/stage-4-devices-and-kvkk@25b8b45` (CI `#48413842379`) · `feature/stage-4-fcm-push-engine@9a42e09` (CI `#48490081092`) · `feature/stage-4-checkpoint` |

---

## 2. Aşama 4 (4.1–4.3) Kapsamında Tamamlanan Altyapı, Push ve Uyum Katmanı

1. **Cihazlar, `push_deliveries` (`UNIQUE`) ve KVKK Veri Silme Ayrımı (Aşama 4.1):**
   - `alembic/versions/0006_devices_and_push_deliveries.py`: `devices` ve `push_deliveries` (`UNIQUE(dedup_key)` + `uq_push_deliveries_event`, `ON DELETE CASCADE`) tabloları; hem `listing_id` dolu hem `listing_id=NULL` (`daily_digest`) için çift kayıt engeli.
   - `POST /api/v1/devices/register`, `PUT /api/v1/devices/fcm-token`, `GET /api/v1/devices`, `DELETE /api/v1/devices/me` (hesabı korur), `DELETE /api/v1/users/me` (Argon2id + sıkı `5/dk` hız sınırı + PII'siz `account_deleted` audit + `ON DELETE CASCADE`) ve `GET /api/v1/notifications`.
2. **Firebase Cloud Messaging (FCM v1) Push Motoru ve Atomik Claim-Before-Send (Aşama 4.2):**
   - `app/notifications/` (`fcm_client.py`, `matcher.py`, `fcm_service.py`): `firebase-admin>=6.5`, `ENABLE_FCM_NOTIFICATIONS=false` (varsayılan kapalı), Android kanalları (`new_listings`, `deadline_urgent`, `daily_digest`, `status_alerts`) ve `kamufirsat://` deep linkleri.
   - Veritabanı düzeyinde atomik `claim-before-send` (`ON CONFLICT DO NOTHING` + `IntegrityError`), gerçek 2-thread / 2-bağlantı PostgreSQL 16 eşzamanlı bariyer testi ile `0` çift bildirim doğrulaması, sınırlı üstel retry/backoff ve `token_invalid` otomatik cihaz temizliği.
   - `run_full_scan(..., send_fcm=False)` ve `cli.py --notify-fcm`; eski Telegram/SMTP izolasyonu (`ENABLE_LEGACY_NOTIFICATIONS=false`) korunur.
3. **Aşama 4 Kapanış E2E, KVKK/Google Play Uyum Belgeleri ve `v2.0.0-alpha.4` Checkpoint'i (Aşama 4.3):**
   - `APP_VERSION` varsayılanı `2.0.0-alpha.4` ile hizalandı; yeni Alembic migrasyonu gerekmedi (`0006_devices_and_push_deliveries`, `alembic check` = **`0` fark**).
   - `docs/KVKK_AND_PLAY_STORE_COMPLIANCE.md` ve `docs/SECURITY_CHECKLIST_STAGE4.md` oluşturuldu; `docs/API_V1_REFERENCE.md`, `PROJECT_STATUS.md`, `NEXT_STEPS.md`, `CHANGELOG.md` ve `README.md` güncellendi.
   - `tests/test_stage4_e2e_checkpoint.py` ile SQLite + PostgreSQL 16 tam Aşama 4 E2E yaşam döngüsü, Alembic `0001`–`0006` tam zincir ve 28 yollu OpenAPI `2.0.0-alpha.4` denetimi doğrulandı.

---

## 3. Doğrulanmış Test ve Güvenlik Durumu

- **`pytest -v` (Yerel Windows + İzole PostgreSQL 16 `kpss_test` + SQLite):** **`100 / 100 PASSED`** (`0 failed`, `0 skipped`, `0 warnings`):
  - `tests/test_stage4_e2e_checkpoint.py`: **4 / 4 PASSED**
  - `tests/test_fcm_push_engine_stage4_2.py`: **8 / 8 PASSED**
  - `tests/test_devices_and_kvkk_stage4_1.py`: **10 / 10 PASSED**
  - `tests/test_stage3_e2e_checkpoint.py`: **6 / 6 PASSED**
  - `tests/test_listings_bookmarks_preferences_stage3_3.py`: **6 / 6 PASSED**
  - `tests/test_p94_shield_and_structured_stage3_2.py`: **9 / 9 PASSED**
  - `tests/test_distributed_lock_stage3_1.py`: **4 / 4 PASSED**
  - `tests/test_stage2_e2e_checkpoint.py`: **5 / 5 PASSED**
  - `tests/test_security_hardening_stage2_4.py`: **7 / 7 PASSED**
  - `tests/test_jwt_rbac_stage2_3.py`: **7 / 7 PASSED**
  - `tests/test_user_auth_stage2_2.py`: **7 / 7 PASSED**
  - `tests/test_fastapi_core_stage2.py`: **7 / 7 PASSED**
  - `tests/test_database_stage1.py`: **12 / 12 PASSED**
  - `tests/test_system.py`: **8 / 8 PASSED**
- **Alembic Tam Zincir (SQLite + PostgreSQL 16):** `0001` &rarr; `0006` (`upgrade head` &rarr; `check` 0 fark &rarr; `downgrade -1` &rarr; `downgrade base` &rarr; `upgrade head` &rarr; `check` 0 fark) doğrulandı.
- **OpenAPI `/openapi.json` Denetimi:** Sürüm `2.0.0-alpha.4`, **28 yol**, sıfır legacy SSR, yanıt şemalarında sıfır `password_hash`/`token_hash`/`fcm_token`.
- **Gizli Dosya Taraması (`git ls-files`):** `0` eşleşme (`SECRET_SCAN_CLEAN`).

---

## 4. Aşama 5 (Android + Canlı Bulut) Öncesi Kalan Açık Maddeler

| Öncelik | Konu | Durum | Hedef |
| :--- | :--- | :--- | :--- |
| **P0 (MANUEL)** | **Canlı Bulut PostgreSQL Kurulumu, İlk Veri Aktarımı + Backfill, Otomatik Yedekleme ve Üretim Ortam Değişkenleri** | **`OPEN (MANUEL - CANLI DAĞITIM)`** | Canlı açılış öncesi |
| **P0 (MANUEL)** | **Firebase Projesi ve `FIREBASE_CREDENTIALS_JSON` / `FILE` Sunucu Sırrı Kurulumu** | **`OPEN (MANUEL - CANLI DAĞITIM)`** | Canlı açılış öncesi |
| **P1** | **Kamu Fırsat Android Uygulaması (Kotlin + Jetpack Compose + Room + OkHttp Single-Flight Refresh + FCM)** | **`PLANNED (AŞAMA 5)`** | **Aşama 5** |
| **P1** | **Harici Web Hesap Silme / Gizlilik Sayfası ve Yayın Günü Google Play *Government Apps* & *User Data* Son Kontrolü** | **`PLANNED (AŞAMA 5)`** | **Aşama 5** |
