# PROJECT_STATUS.md — Kamu Fırsat (Güncel Proje Durumu)

**Son Güncelleme:** 10.12.2026 (`Europe/Istanbul`)  
**Proje:** Kamu Fırsat (Mevcut Python KPSS Takip Backend'i &rarr; Üretim PostgreSQL/FastAPI + Gelecek Android Uygulaması)  
**Aktif Aşama:** **Aşama 4.2 — Firebase Cloud Messaging (FCM v1) Push Motoru ve Atomik Claim-Before-Send Çift Bildirim Engeli (TAMAMLANDI — Kullanıcı Onayı Bekliyor)**

---

## 1. Git, Branch ve Sürüm Durumu

| Alan | Güncel Durum |
| :--- | :--- |
| **GitHub Deposu** | `muhammedenesayhan/kpss-takip` (`private`) |
| **Kararlı Üretim Dalı (`main`)** | `main@b46ed727` — Git tag & GitHub Release: **`v1.0.0`** *(dokunulmadan korunuyor)* |
| **Entegrasyon Dalı (`develop`)** | `develop@4620aa6` — Doğrulanmış Aşama 3 Checkpoint: **`v2.0.0-alpha.3`** (CI `#48401643718`, *onay öncesi merge yapılmadı*) |
| **Tamamlanan Aşama 4.1 Dalı** | `feature/stage-4-devices-and-kvkk@25b8b45` (CI `#48413842379` yeşil) |
| **Aktif Aşama 4.2 Dalı** | `feature/stage-4-fcm-push-engine` *(Aşama 4.1 tabanından dallandı)* |

---

## 2. Aşama 4.2 Kapsamında Tamamlanan FCM Push Motoru

1. **Bağımlılık ve Güvenli Firebase Yapılandırması (`requirements.txt`, `app/config.py`, `app/core/config.py`, `app/core/logging.py`, `.env.example`):**
   - `firebase-admin>=6.5` eklendi (yerelde `7.8.0` doğrulandı).
   - `ENABLE_FCM_NOTIFICATIONS` (varsayılan `false`), `FIREBASE_CREDENTIALS_JSON` (`repr=False`, ham veya Base64 JSON), `FIREBASE_CREDENTIALS_FILE`, `FCM_MAX_RETRIES` (`3`, aralık `1..5`), `FCM_BATCH_SIZE` (`500`, aralık `1..500`) eklendi.
   - Kapalı veya eksik yapılandırmada çökmeden güvenli `fcm_disabled` / `fcm_not_configured` sonucu döner; `SecretMaskingFilter` `private_key`, `private_key_id`, `client_email`, `FIREBASE_CREDENTIALS_JSON` env değeri ve ham `fcm_token`'ı maskeler.
2. **Soyutlanmış FCM v1 İstemcisi (`app/notifications/fcm_client.py`):**
   - `FcmTransport` protokolü ve 500'lük toplu `messaging.send_each` destekli `FirebaseAdminTransport`.
   - Kesin hata sınıflandırması: `sent`, `token_invalid` (`UNREGISTERED`, `INVALID_ARGUMENT`, `SENDER_ID_MISMATCH` — retry yapılmaz), `transient_error` (`UNAVAILABLE`, `INTERNAL`, `QUOTA_EXCEEDED`, ağ/timeout — sınırlı retry), `permanent_error` (retry yapılmaz).
   - `ARCHITECTURE.md` uyumlu Android kanalları (`new_listings`, `deadline_urgent`, `daily_digest`, `status_alerts`) ve tamamı `str` değerlerden oluşan `deep_link` (`kamufirsat://listing/{id}` / `kamufirsat://home`) veri yükü.
3. **Kullanıcı Tercih Eşleştirme Motoru (`app/notifications/matcher.py`):**
   - Yalnızca aktif kullanıcılar (`users.is_active=True`), aktif + `fcm_token` dolu cihazlar ve ana + uygun (`eligible`/`attention`) ilanlar için aday üretir; `ineligible`, `not_job` ve `duplicate` kayıtları asla bildirmez.
   - 81 il + `TÜRKİYE GENELİ`, KPSS türü kesişimi, `user_kpss_score` (`min_score_numeric` NULL ise tüm puanlar), `include_special_conditions`, `notify_*` bayrakları ve kullanıcının saat dilimine göre `daily_digest` (`listing_id=None`, `YYYY-MM-DD`).
4. **Atomik Claim-Before-Send Motoru & Pipeline/CLI Entegrasyonu (`app/notifications/fcm_service.py`, `app/pipeline.py`, `cli.py`):**
   - Her bildirim için FCM çağrısından ÖNCE ayrı atomik commit ile `push_deliveries` (`status="claimed"`, `ON CONFLICT DO NOTHING` + `IntegrityError`) kaydı açılır; çakışma durumunda 0 gönderimle atlanır (`skipped_duplicate`).
   - `token_invalid` yanıtında `devices.is_active=False`, `fcm_token=None`, `fcm_token_hash=None` otomatik temizlenir.
   - `run_full_scan(..., send_fcm=False)` ve `cli.py --notify-fcm` eklendi; eski Telegram/SMTP kanalları (`ENABLE_LEGACY_NOTIFICATIONS=false`) kapalı kalmaya devam eder.
   - Yeni Alembic migrasyonu gerekmedi (`0006_devices_and_push_deliveries`, `alembic check` = **`0` fark**).

---

## 3. Doğrulanmış Test ve Güvenlik Durumu

- **`pytest -v` (Yerel Windows + İzole PostgreSQL 16 `kpss_test` + SQLite):** **`96 / 96 PASSED`** (`0 failed`, `0 skipped`, `0 warnings`, `91.90s`):
  - `tests/test_fcm_push_engine_stage4_2.py`: **8 / 8 PASSED** *(gerçek PG16 2-thread / 2-bağlantı eşzamanlı bariyer testi dahil)*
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
- **Alembic `check` (SQLite + PG16):** `0006_devices_and_push_deliveries (head)` — **`0` fark**.
- **Gizli Dosya Taraması (`git ls-files`):** `0` eşleşme (`SECRET_SCAN_CLEAN`).

---

## 4. Risk ve Açık Madde Özeti

| Öncelik | Konu | Durum | Planlanan Aşama |
| :--- | :--- | :--- | :--- |
| **P0** | **Eski Paylaşılan Telegram Bot Token'ı** | **`KAPATILDI (MANUEL DOĞRULANDI)`** | Kapatıldı |
| **P0** | **Dağıtık Tarama Kilidi (`pg_try_advisory_lock`) ve Eski Bildirim İzolasyonu** | **`VERIFIED` (Aşama 3.1)** | Kapatıldı |
| **P0** | **`devices`, `push_deliveries` (`UNIQUE`), KVKK Silme Ayrımı ve Atomik Claim-Before-Send FCM Motoru** | **`VERIFIED` (Aşama 4.1–4.2)** | Kapatıldı |
| **P0 (MANUEL)** | **Canlı Bulut PostgreSQL, Firebase Servis Hesabı ve Üretim Ortam Değişkenleri** | **`OPEN (MANUEL)`** | Canlı dağıtım öncesi |
| **P1** | **KVKK Aydınlatma/Veri Saklama Belgeleri, Aşama 4 E2E Checkpoint (`develop` / `v2.0.0-alpha.4`)** | **`PLANNED`** | **Aşama 4.3** |
| **P1** | **Kamu Fırsat Android Uygulaması (Kotlin + Jetpack Compose + Room + FCM + Google Play)** | **`PLANNED`** | Aşama 5 |
