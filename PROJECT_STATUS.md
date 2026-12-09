# PROJECT_STATUS.md — Kamu Fırsat (Güncel Proje Durumu)

**Son Güncelleme:** 09.12.2026 (`Europe/Istanbul`)  
**Proje:** Kamu Fırsat (Mevcut Python KPSS Takip Backend'i &rarr; Üretim PostgreSQL/FastAPI + Gelecek Android Uygulaması)  
**Aktif Aşama:** **Aşama 3.3 — Mobil İlan Filtreleme, Detay, Meta, Favori ve Tercih REST API'si (TAMAMLANDI — Kullanıcı Onayı Bekliyor)**

---

## 1. Git, Branch ve Sürüm Durumu

| Alan | Güncel Durum |
| :--- | :--- |
| **GitHub Deposu** | `muhammedenesayhan/kpss-takip` (`private`) |
| **Kararlı Üretim Dalı (`main`)** | `main@b46ed727` — Git tag & GitHub Release: **`v1.0.0`** *(dokunulmadan korunuyor)* |
| **Entegrasyon Dalı (`develop`)** | `develop@bbe862b` — Doğrulanmış Aşama 2 Checkpoint: **`v2.0.0-alpha.2`** (CI `#48388144205`, *onay öncesi merge yapılmadı*) |
| **Tamamlanan Aşama 3.1–3.2 Dalları** | `feature/stage-3-distributed-lock@18a7b6b` (CI `#48389825444`) · `feature/stage-3-listings-schema-p94-shield@a2f22eb` (CI `#48393366476`) |
| **Aktif Aşama 3.3 Dalı** | `feature/stage-3-listings-and-bookmarks-api` *(Aşama 3.2 tabanından dallandı)* |

---

## 2. Aşama 3.3 Kapsamında Tamamlanan REST API Katmanı

1. **Opsiyonel Bearer Doğrulama & Güvenlik Başlıkları (`app/api/v1/dependencies.py`, `app/main.py`):**
   - `get_optional_auth`: `Authorization` başlığı yoksa `None` döner (kamuya açık erişim); başlık varsa geçersiz/süresi dolmuş/iptal edilmiş token'ı asla sessizce yok saymaz (`401 Unauthorized`).
   - `/api/v1/bookmarks/*` ve `/api/v1/preferences` uçları `Cache-Control: no-store` ve `Pragma: no-cache` + genel `/api/v1/*` rate limit korumasına alındı.
2. **İlan Listeleme, Detay ve Meta Uç Noktaları (`app/api/v1/endpoints/listings.py`, `meta.py`, `app/services/listing_service.py`, `app/repositories/listing_repository.py`, `app/schemas/listing.py`):**
   - `GET /api/v1/listings`: Yalnızca ana (`duplicate_of IS NULL`) ve uygun (`eligible`/`attention`, opsiyonel `include_uncertain=true`) ilanlar; `tab` (`active`/`new`/`approaching`/`urgent`/`nokpss`/`attention`/`past`/`all`), Türkçe karakter duyarlı `city` (`include_nationwide`), `institution`, `kpss_type`, `max_min_score`, `include_special`, `q`, Android delta sync `updated_since` (`last_seen_at` fallback), `sort` (`deadline_asc`/`newest`/`updated_desc`), sayfalama (`limit <= 50`), opsiyonel `is_bookmarked`, `days_remaining` ve bağımsız bilgilendirme `disclaimer`.
   - `GET /api/v1/listings/{listing_id}`: Tüm detay alanları, `positions[]`, `official_source_notice`, `disclaimer`, opsiyonel `include_raw_text=false/true`; olmayan veya `not_job`/`ineligible` ID için `404`.
   - `GET /api/v1/meta`: 81 il, KPSS puan türleri, aktif kurumlardan tekil liste, sekme sayaçları, dahili log sızdırmayan `last_scan` özeti, `sources_summary` ve `disclaimer`.
3. **Favoriler ve Tercihler Uç Noktaları (`app/api/v1/endpoints/bookmarks.py`, `preferences.py`, `app/services/bookmark_service.py`, `preference_service.py`):**
   - `GET/POST/PATCH/DELETE /api/v1/bookmarks*`: JWT zorunlu (`401`), IDOR korumalı (`user_id` kapsamlı), mükerrer ekleme `409`, olmayan/diğer kullanıcı kaydı `404`.
   - `GET/PUT /api/v1/preferences`: JWT zorunlu (`401`), kayıt yokken güvenli varsayılanlar, `PUT` üzerinde 81 il/`TÜRKİYE GENELİ`, `kpss_types` (>= 1), `user_kpss_score` (0–100), `digest_hour` (0–23), IANA `ZoneInfo` ve `extra="forbid"` doğrulamaları (`422`).
4. **Şema ve OpenAPI Bütünlüğü:**
   - Yeni Alembic migrasyonu gerekmedi (`0005_listings_structured_and_bookmarks`, `alembic check` = **`0` fark**).
   - OpenAPI şeması **23 yol** ile eksiksiz doğrulandı (eski SSR rotaları ve `password_hash`/`token_hash` sızıntısı sıfır).

---

## 3. Doğrulanmış Test ve Güvenlik Durumu

- **`pytest -v` (Yerel Windows + İzole PostgreSQL 16 `kpss_test` + SQLite):** **`72 / 72 PASSED`** (`0 failed`, `0 skipped`, `0 warnings`, `54.97s`):
  - `tests/test_database_stage1.py`: **12 / 12 PASSED**
  - `tests/test_distributed_lock_stage3_1.py`: **4 / 4 PASSED**
  - `tests/test_p94_shield_and_structured_stage3_2.py`: **9 / 9 PASSED**
  - `tests/test_listings_bookmarks_preferences_stage3_3.py`: **6 / 6 PASSED**
  - `tests/test_fastapi_core_stage2.py`: **7 / 7 PASSED**
  - `tests/test_user_auth_stage2_2.py`: **7 / 7 PASSED**
  - `tests/test_jwt_rbac_stage2_3.py`: **7 / 7 PASSED**
  - `tests/test_security_hardening_stage2_4.py`: **7 / 7 PASSED**
  - `tests/test_stage2_e2e_checkpoint.py`: **5 / 5 PASSED**
  - `tests/test_system.py`: **8 / 8 PASSED**
- **Gizli Dosya Taraması:** `0` eşleşme (`SECRET_SCAN_CLEAN`).

---

## 4. Risk ve Açık Madde Özeti

| Öncelik | Konu | Durum | Planlanan Aşama |
| :--- | :--- | :--- | :--- |
| **P0** | **Eski Paylaşılan Telegram Bot Token'ı** | **`KAPATILDI (MANUEL DOĞRULANDI)`** | Kapatıldı |
| **P0** | **Dağıtık Tarama Kilidi (`pg_try_advisory_lock`) ve Eski Bildirim İzolasyonu** | **`VERIFIED` (Aşama 3.1)** | Kapatıldı |
| **P1** | **Yapısal İlan Şeması (`0005`), Backfill, P94 Kalkanı ve Mobil İlan/Favori/Tercih API'si** | **`VERIFIED` (Aşama 3.2–3.3)** | Kapatıldı |
| **P0 (MANUEL)** | **Canlı Bulut PostgreSQL Kurulumu, İlk Veri Aktarımı + Backfill ve Üretim Ortam Değişkenleri** | **`OPEN (MANUEL)`** | Canlı dağıtım öncesi |
| **P0** | **`push_deliveries` UNIQUE Tablosu ve Claim-Before-Send Çift Bildirim Engeli** | **`PLANNED`** | **Aşama 4** |
| **P1** | **Çoklu Worker Paylaşımlı Redis `RateLimitStore` Adaptörü ve Aşama 3 Checkpoint'i** | **`PLANNED`** | **Aşama 3.4** |
| **P1** | **Şifre Sıfırlama / E-posta Doğrulama, KVKK (`DELETE /api/v1/devices/me`) ve Google Play Uyumu** | **`PLANNED`** | Aşama 4–5 |
