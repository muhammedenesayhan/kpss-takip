# PROJECT_STATUS.md — Kamu Fırsat (Güncel Proje Durumu)

**Son Güncelleme:** 09.12.2026 (`Europe/Istanbul`)  
**Proje:** Kamu Fırsat (Mevcut Python KPSS Takip Backend'i &rarr; Üretim PostgreSQL/FastAPI + Gelecek Android Uygulaması)  
**Aktif Aşama:** **Aşama 3 (3.1–3.4) — Dağıtık Kilit, Yapısal İlan Şeması, İlan/Favori/Tercih REST API'si ve Redis Rate Limit Checkpoint (TAMAMLANDI — `develop@v2.0.0-alpha.3`, Aşama 4 Onayı Bekliyor)**

---

## 1. Git, Branch ve Sürüm Durumu

| Alan | Güncel Durum |
| :--- | :--- |
| **GitHub Deposu** | `muhammedenesayhan/kpss-takip` (`private`) |
| **Kararlı Üretim Dalı (`main`)** | `main@b46ed727` — Git tag & GitHub Release: **`v1.0.0`** *(dokunulmadan korunuyor)* |
| **Entegrasyon Dalı (`develop`)** | **Aşama 3 Doğrulanmış Checkpoint:** Git tag **`v2.0.0-alpha.3`** *(önceki checkpoint: `v2.0.0-alpha.2`)* |
| **Tamamlanan Aşama 3 Dalları** | `feature/stage-3-distributed-lock@18a7b6b` (CI `#48389825444`) · `feature/stage-3-listings-schema-p94-shield@a2f22eb` (CI `#48393366476`) · `feature/stage-3-listings-and-bookmarks-api@b79f616` (CI `#48397981985`) · `feature/stage-3-checkpoint` |

---

## 2. Aşama 3 (3.1–3.4) Kapsamında Tamamlanan Altyapı ve API Katmanı

1. **PostgreSQL Dağıtık Tarama Kilidi ve Eski Bildirim İzolasyonu (Aşama 3.1):**
   - `app/core/locks.py`: Deterministik 64-bit anahtarla PostgreSQL `pg_try_advisory_lock` / `pg_advisory_unlock` (dedicated `AUTOCOMMIT` oturumu) + `pg_locks` durum sorgusu; yerel SQLite için `threading.Lock` fallback.
   - `ENABLE_LEGACY_NOTIFICATIONS=false` (varsayılan) ile pipeline, scheduler, CLI ve eski web paneli aksiyonlarından dış Telegram/SMTP gönderimi yapısal olarak izole edildi.
2. **Yapısal İlan Şeması (`0005`), Backfill ve P94 Kalkanı (Aşama 3.2):**
   - `alembic/versions/0005_listings_structured_and_bookmarks.py`: `listings` tablosuna 6 eklemeli yapısal sütun (`provinces_json`, `kpss_codes_json`, `education_levels_json`, `min_score_numeric`, `has_special_conditions`, `updated_at`), `user_bookmarks` (`UNIQUE(user_id, listing_id)`, `ON DELETE CASCADE`) ve `user_preferences` (`ON DELETE CASCADE`).
   - `app/services/listing_enrichment.py` ve idempotent `scripts/backfill_listings_structured.py`; P3/P93/A Grubu/2547 dışlama + P94/KPSS'siz lise koruma regresyon kalkanı.
3. **Mobil İlan Filtreleme, Detay, Meta, Favori ve Tercih REST API'si (Aşama 3.3):**
   - `get_optional_auth` (başlık yoksa kamuya açık, geçersiz Bearer token'da `401`).
   - `GET /api/v1/listings` (8 sekme, Türkçe 81 il + `TÜRKİYE GENELİ`, kurum, KPSS, `max_min_score`, `include_special`, `q`, Android delta sync `updated_since`, 3 sıralama, sayfalama, `disclaimer`), `GET /api/v1/listings/{listing_id}` ve `GET /api/v1/meta`.
   - JWT + IDOR korumalı `GET/POST/PATCH/DELETE /api/v1/bookmarks*` ve doğrulamalı `GET/PUT /api/v1/preferences` (`Cache-Control: no-store`).
4. **Opsiyonel Redis Rate Limit Adaptörü ve Aşama 3 Checkpoint'i (Aşama 3.4):**
   - `app/core/rate_limit.py`: Mevcut `RateLimitStore` protokolüne uyumlu atomik Lua sliding-window `RedisSlidingWindowStore`, `build_rate_limit_store()` fabrikası ve Redis bağlantı/zaman aşımı hatalarında servisi çökertmeden hız sınırını koruyan yerel `InMemorySlidingWindowStore` fallback'i.
   - `app/core/logging.py`: `redis://` ve `rediss://` URL parolalarını (`user:PASS@` ve `:PASS@`) otomatik maskeleyen kural eklendi.
   - `alembic/env.py`: `fileConfig(..., disable_existing_loggers=False)` ile programatik migrasyon sonrasında uygulama logger'larının sessize alınması engellendi.
   - `APP_VERSION` varsayılanı `2.0.0-alpha.3` olarak güncellendi; yeni şema/migrasyon gerekmedi (`0005_listings_structured_and_bookmarks`, `alembic check` = **`0` fark**).

---

## 3. Doğrulanmış Test ve Güvenlik Durumu

- **`pytest -v` (Yerel Windows + İzole PostgreSQL 16 `kpss_test` + SQLite):** **`78 / 78 PASSED`** (`0 failed`, `0 skipped`, `0 warnings`, `43.14s`):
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
- **Alembic Tam Zincir (SQLite + PostgreSQL 16):** `0001` &rarr; `0005` (`upgrade head` &rarr; `check` 0 fark &rarr; `downgrade -1` &rarr; `downgrade base` &rarr; `upgrade head` &rarr; `check` 0 fark) doğrulandı.
- **OpenAPI `/openapi.json` Denetimi:** 23 uç nokta, sürüm `2.0.0-alpha.3`, sıfır legacy SSR sızıntısı, sıfır `password_hash`/`token_hash` alanı.
- **Gizli Dosya Taraması (`git ls-files`):** `0` eşleşme (`SECRET_SCAN_CLEAN`).

---

## 4. Risk ve Açık Madde Özeti

| Öncelik | Konu | Durum | Planlanan Aşama |
| :--- | :--- | :--- | :--- |
| **P0** | **Eski Paylaşılan Telegram Bot Token'ı** | **`KAPATILDI (MANUEL DOĞRULANDI)`** | Kapatıldı |
| **P0** | **Dağıtık Tarama Kilidi (`pg_try_advisory_lock`) ve Eski Bildirim İzolasyonu** | **`VERIFIED` (Aşama 3.1)** | Kapatıldı |
| **P1** | **Yapısal İlan Şeması (`0005`), Backfill, P94 Kalkanı ve Mobil İlan/Favori/Tercih API'si** | **`VERIFIED` (Aşama 3.2–3.3)** | Kapatıldı |
| **P1** | **Çoklu Worker Paylaşımlı Redis `RateLimitStore` Adaptörü ve Aşama 3 Checkpoint'i** | **`VERIFIED` (Aşama 3.4 — `v2.0.0-alpha.3`)** | Kapatıldı |
| **P0 (MANUEL)** | **Canlı Bulut PostgreSQL Kurulumu, İlk Veri Aktarımı + Backfill ve Üretim Ortam Değişkenleri** | **`OPEN (MANUEL)`** | Canlı dağıtım öncesi |
| **P0** | **`devices`, `push_deliveries` (`UNIQUE`) ve Claim-Before-Send Çift Bildirim Engeli (FCM)** | **`PLANNED`** | **Aşama 4** |
| **P1** | **KVKK (`DELETE /api/v1/devices/me` ile Hesap Silme Ayrımı), Şifre Sıfırlama ve Google Play Uyumu** | **`PLANNED`** | Aşama 4–5 |
