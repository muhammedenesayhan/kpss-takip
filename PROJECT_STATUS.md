# PROJECT_STATUS.md — Kamu Fırsat (Güncel Proje Durumu)

**Son Güncelleme:** 09.12.2026 (`Europe/Istanbul`)  
**Proje:** Kamu Fırsat (Mevcut Python KPSS Takip Backend'i &rarr; Üretim PostgreSQL/FastAPI + Gelecek Android Uygulaması)  
**Aktif Aşama:** **Aşama 3.2 — Yapısal İlan Alanları, Favori/Tercih Şeması (`0005` + Backfill) ve P94 Regresyon Kalkanı (TAMAMLANDI — Kullanıcı Onayı Bekliyor)**

---

## 1. Git, Branch ve Sürüm Durumu

| Alan | Güncel Durum |
| :--- | :--- |
| **GitHub Deposu** | `muhammedenesayhan/kpss-takip` (`private`) |
| **Kararlı Üretim Dalı (`main`)** | `main@b46ed727` — Git tag & GitHub Release: **`v1.0.0`** *(dokunulmadan korunuyor)* |
| **Entegrasyon Dalı (`develop`)** | `develop@bbe862b` — Doğrulanmış Aşama 2 Checkpoint: **`v2.0.0-alpha.2`** (CI `#48388144205`, *onay öncesi merge yapılmadı*) |
| **Tamamlanan Aşama 3.1 Dalı** | `feature/stage-3-distributed-lock@18a7b6b` (CI `#48389825444` yeşil) |
| **Aktif Aşama 3.2 Dalı** | `feature/stage-3-listings-schema-p94-shield` *(Aşama 3.1 tabanından dallandı)* |

---

## 2. Aşama 3.2 Kapsamında Tamamlananlar

1. **Veritabanı Şeması ve Alembic `0005_listings_structured_and_bookmarks` (`app/models.py`, `alembic/versions/0005_listings_structured_and_bookmarks.py`):**
   - Mevcut `listings` tablosuna hiçbir eski sütunu silmeden/yeniden adlandırmadan 6 eklemeli yapısal sütun eklendi: `provinces_json`, `kpss_codes_json`, `education_levels_json`, `min_score_numeric` (index), `has_special_conditions` (index) ve `updated_at` (`DateTime(timezone=True)`, index — Android delta sync `?updated_since=` için).
   - `user_bookmarks` (`id` UUID PK, `user_id` FK &rarr; `users.id` CASCADE, `listing_id` FK &rarr; `listings.id` CASCADE, `note`, `created_at`, `UNIQUE(user_id, listing_id)` `uq_user_bookmarks_user_listing`) ve `user_preferences` (`user_id` UUID PK/FK &rarr; `users.id` CASCADE, şehir/KPSS/puan/bildirim tercihleri, `digest_hour`, `timezone`, `updated_at`) tabloları oluşturuldu.
   - `user_bookmarks.user_id` ve `user_preferences.user_id` sütunlarında `users.id` ile PostgreSQL 16 FK tip uyumluluğunu sağlamak için aynı `sa.Uuid()` / `Uuid(as_uuid=True)` tipi kullanıldı.
   - Hem SQLite hem PostgreSQL 16 üzerinde `alembic upgrade head` &rarr; `alembic check` (`0` fark) &rarr; `alembic downgrade -1` (mevcut 5 tablo + Aşama 2 tabloları ve verileri korunarak) &rarr; `alembic upgrade head` doğrulandı.
   - `scripts/migrate_sqlite_to_pg.py` aracı `Float` dönüşümü ve eski (0001 şemalı) SQLite dosyalarındaki eksik `NOT NULL` eklemeli sütunlar için güvenli varsayılan desteğiyle geriye dönük uyumlu hâle getirildi.
2. **Yapısal Alan Çıkarımı, Otomatik Zenginleştirme ve İdempotent Backfill (`app/services/listing_enrichment.py`, `app/pipeline.py`, `scripts/backfill_listings_structured.py`):**
   - 81 il normalizasyonu (Türkçe karakter duyarlı + `["TÜRKİYE GENELİ"]`), `kpss_codes` (`P94`/`P93`/`P3`/`NONE`), `education_levels` (`lise`/`onlisans`/`lisans`), `min_score_numeric` (`0.0–100.0`, KPSS kodu/yıl hariç) ve `has_special_conditions` çıkarımı eklendi.
   - `app/pipeline.py` içindeki `_upsert_listing`, `_handle_cancellation_notice` ve `_refresh_lifecycle_statuses` yeni/güncellenen ilanlarda yapısal sütunları ve `updated_at` değerini otomatik doldurur.
   - `scripts/backfill_listings_structured.py` mevcut kayıtları silmeden, eski sütunlara dokunmadan ve tekrar çalıştırıldığında `0` satır değiştirecek şekilde idempotent olarak doğrulanmıştır.
3. **P94 + Lise Regresyon Kalkanı (`tests/test_p94_shield_and_structured_stage3_2.py`):**
   - `classifier.py` karar mantığı korunarak saf P3, saf P93, A Grubu (`P1`–`P48`), 2547 akademik, 4734 ihale ve sınav sonuç duyurularının kesin dışlandığı; saf P94, karma P3+P93+P94, KPSS'siz lise/İŞKUR ve özel şartlı lise ilanlarının kaçırılmadığı kanıtlandı.

---

## 3. Doğrulanmış Test ve Güvenlik Durumu

- **`pytest -v` (Yerel Windows + İzole PostgreSQL 16 `kpss_test` + SQLite):** **`66 / 66 PASSED`** (`0 failed`, `0 skipped`, `0 warnings`, `36.02s`):
  - `tests/test_database_stage1.py`: **12 / 12 PASSED**
  - `tests/test_distributed_lock_stage3_1.py`: **4 / 4 PASSED**
  - `tests/test_p94_shield_and_structured_stage3_2.py`: **9 / 9 PASSED**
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
| **P1** | **Yapısal İlan Şeması (`0005`), Backfill ve P94 Regresyon Kalkanı** | **`VERIFIED` (Aşama 3.2)** | Kapatıldı |
| **P0 (MANUEL)** | **Canlı Bulut PostgreSQL Kurulumu, İlk Veri Aktarımı + Backfill ve Üretim Ortam Değişkenleri** | **`OPEN (MANUEL)`** | Canlı dağıtım öncesi |
| **P0** | **`push_deliveries` UNIQUE Tablosu ve Claim-Before-Send Çift Bildirim Engeli** | **`PLANNED`** | **Aşama 4** |
| **P1** | **İlan Filtreleme, Meta, Favori ve Tercih REST API (`/api/v1/listings`, `/api/v1/meta`, `/api/v1/bookmarks/*`, `/api/v1/preferences`)** | **`PLANNED`** | **Aşama 3.3** |
| **P1** | **Çoklu Worker Paylaşımlı Redis `RateLimitStore` Adaptörü ve Aşama 3 Checkpoint'i** | **`PLANNED`** | **Aşama 3.4** |
| **P1** | **Şifre Sıfırlama / E-posta Doğrulama, KVKK (`DELETE /api/v1/devices/me`) ve Google Play Uyumu** | **`PLANNED`** | Aşama 4–5 |
