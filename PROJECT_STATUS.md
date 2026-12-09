# PROJECT_STATUS.md — Kamu Fırsat (Güncel Proje Durumu)

**Son Güncelleme:** 09.12.2026 (`Europe/Istanbul`)  
**Proje:** Kamu Fırsat (Mevcut Python KPSS Takip Backend'i &rarr; Üretim PostgreSQL/FastAPI + Gelecek Android Uygulaması)  
**Aktif Aşama:** **Aşama 3.1 — Dağıtık Tarama Kilidi (`pg_try_advisory_lock`) ve Eski Bildirim İzolasyonu (TAMAMLANDI — Kullanıcı Onayı Bekliyor)**

---

## 1. Git, Branch ve Sürüm Durumu

| Alan | Güncel Durum |
| :--- | :--- |
| **GitHub Deposu** | `muhammedenesayhan/kpss-takip` (`private`) |
| **Kararlı Üretim Dalı (`main`)** | `main@b46ed727` — Git tag & GitHub Release: **`v1.0.0`** *(dokunulmadan korunuyor)* |
| **Entegrasyon Dalı (`develop`)** | `develop@bbe862b` — Doğrulanmış Aşama 2 Checkpoint: **`v2.0.0-alpha.2`** (CI `#48388144205`, *onay öncesi merge yapılmadı*) |
| **Aktif Aşama 3.1 Dalı** | `feature/stage-3-distributed-lock` *(`develop@bbe862b` tabanından dallandı)* |

---

## 2. Aşama 3.1 Kapsamında Tamamlananlar

1. **PostgreSQL Dağıtık Tarama Kilidi (`app/core/locks.py`, `app/pipeline.py`):**
   - Çoklu Uvicorn worker, birden fazla sunucu konteyneri ve eşzamanlı GitHub Actions + APScheduler çakışmasını önlemek için deterministik 64-bit anahtarlı (`kamu_firsat:full_scan_lock`) `pg_try_advisory_lock` / `pg_advisory_unlock` kilidi oluşturuldu.
   - Dedicated `AUTOCOMMIT` bağlantısı ile `idle in transaction` riski olmadan kilit tutulur; işlem sonunda veya beklenmeyen herhangi bir istisnada `finally` bloğunda kilit mutlaka serbest bırakılır ve bağlantı kapatılır.
   - `SQLite` geliştirme/test ortamlarında thread-safe `threading.Lock` fallback korunur.
   - `run_full_scan()` kilit başka süreçte tutuluyorsa bloklamadan ve çakışma üretmeden `status="skipped_locked"`, `already_running=True` döner; `is_scan_running()` PostgreSQL `pg_locks` üzerinden çapraz bağlantı kilit durumunu doğru raporlar.
2. **Eski Telegram ve SMTP Bildirimlerinin Yapısal İzolasyonu (`app/config.py`, `app/core/config.py`, `app/pipeline.py`, `app/notifier.py`, `app/telegram_notifier.py`, `app/scheduler.py`, `cli.py`, `app/web/legacy_routes.py`, `.env.example`):**
   - `ENABLE_LEGACY_NOTIFICATIONS` bayrağı eklendi (**varsayılan: `false`**).
   - Varsayılan kapalı durumda pipeline, scheduler, CLI (`--notify`, `--test-telegram`, `--send-telegram`, `--send-email`) ve eski web paneli (`/actions/send-telegram`, `/actions/send-email`) hiçbir dış SMTP veya Telegram isteği yapmaz; güvenli `legacy_notifications_disabled` sonucu döndürür.
   - `notifier.py` ve `telegram_notifier.py` içindeki rapor payload üreticileri ve `tests/test_system.py` geriye dönük uyumlu olarak korunmuştur.
3. **Şema Bütünlüğü:**
   - Mevcut 5 tarama tablosu ve Aşama 2 tablolarında hiçbir şema değişikliği yapılmadı; hem SQLite hem PostgreSQL 16 üzerinde `alembic check` = **`0` fark** doğrulandı.

---

## 3. Doğrulanmış Test ve Güvenlik Durumu

- **`pytest -v` (Yerel Windows + İzole PostgreSQL 16 `kpss_test` + SQLite):** **`57 / 57 PASSED`** (`0 failed`, `0 skipped`, `0 warnings`, `30.12s`):
  - `tests/test_database_stage1.py`: **12 / 12 PASSED**
  - `tests/test_distributed_lock_stage3_1.py`: **4 / 4 PASSED** *(gerçek çift bağlantılı PG16 advisory lock, istisna sonrası serbest bırakma, SQLite fallback, tüm giriş noktalarında Telegram/SMTP izolasyonu)*
  - `tests/test_fastapi_core_stage2.py`: **7 / 7 PASSED**
  - `tests/test_user_auth_stage2_2.py`: **7 / 7 PASSED**
  - `tests/test_jwt_rbac_stage2_3.py`: **7 / 7 PASSED**
  - `tests/test_security_hardening_stage2_4.py`: **7 / 7 PASSED**
  - `tests/test_stage2_e2e_checkpoint.py`: **5 / 5 PASSED**
  - `tests/test_system.py`: **8 / 8 PASSED** *(P94/lise, tekilleştirme, panel ve CLI bozulmadı)*
- **Gizli Dosya Taraması:** `0` eşleşme (`SECRET_SCAN_CLEAN`).

---

## 4. Risk ve Açık Madde Özeti

| Öncelik | Konu | Durum | Planlanan Aşama |
| :--- | :--- | :--- | :--- |
| **P0** | **Eski Paylaşılan Telegram Bot Token'ı** | **`KAPATILDI (MANUEL DOĞRULANDI)`** | Kapatıldı |
| **P0** | **Dağıtık Tarama Kilidi (`pg_try_advisory_lock`) ve Eski Bildirim İzolasyonu** | **`VERIFIED` (Aşama 3.1)** | Kapatıldı |
| **P0 (MANUEL)** | **Canlı Bulut PostgreSQL Kurulumu, İlk Veri Aktarımı ve Üretim Ortam Değişkenleri** | **`OPEN (MANUEL)`** | Canlı dağıtım öncesi |
| **P0** | **`push_deliveries` UNIQUE Tablosu ve Claim-Before-Send Çift Bildirim Engeli** | **`PLANNED`** | **Aşama 4** |
| **P1** | **İlan Filtreleme REST API'si (`/api/v1/listings`), Yapısal KPSS Alanları + Backfill ve P94 Kalkanı** | **`PLANNED`** | **Aşama 3.2–3.3** |
| **P1** | **Çoklu Worker Paylaşımlı Redis `RateLimitStore` Adaptörü** | **`PLANNED`** | **Aşama 3.4** |
| **P1** | **Şifre Sıfırlama / E-posta Doğrulama, KVKK (`DELETE /api/v1/devices/me`) ve Google Play Uyumu** | **`PLANNED`** | Aşama 3–5 |
