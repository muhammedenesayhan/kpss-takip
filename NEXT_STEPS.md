# NEXT_STEPS.md — Kamu Fırsat Aşamalı Geliştirme Yol Haritası

Her aşama **ayrı bir `feature/*` dalında** geliştirilir, tüm testleri geçmeden `develop` veya `main` ile birleştirilmez ve her doğrulanmış sürüm için geri alınabilir Git tag kaydı oluşturulur.

> **Önemli:** Her aşama sonunda kullanıcı onayı alınmadan bir sonraki aşamaya geçilmez. `main` (`v1.0.0`) yalnızca canlı üretim açılışında ve açık onay ile güncellenir.

---

## Tamamlanan Aşamalar

### Aşama 0 & 0.5 — Mevcut Proje Analizi ve Teknik Güvenlik Denetimi *(TAMAMLANDI)*
- [x] `v1.0.0` kararlı taban etiketi (`main@b46ed727`) ve güvenlik risk raporu.

### Aşama 1 — GitHub + PostgreSQL + Alembic + Yedekleme Altyapısı *(TAMAMLANDI)*
- [x] `feature/stage-1-database-infrastructure` (`df8ac5a`, CI `#48300817879` yeşil).

### Aşama 2 (2.1–2.5) — FastAPI Backend, Argon2id, JWT/RBAC, Güvenlik Sertleştirmesi & Checkpoint *(TAMAMLANDI)*
- [x] `develop@bbe862b` — **`v2.0.0-alpha.2`** (CI `#48388144205` yeşil, `53/53` test, `0` uyarı).

---

## Aşama 3 — Dağıtık Kilit, Yapısal İlan Şeması, İlan REST API ve Ölçekleme

### Aşama 3.1 — Dağıtık Tarama Kilidi (`pg_try_advisory_lock`) ve Eski Bildirim İzolasyonu *(TAMAMLANDI)*
- [x] `feature/stage-3-distributed-lock` (`18a7b6b`, CI `#48389825444` yeşil, `57/57` test, `0` uyarı).

### Aşama 3.2 — Yapısal İlan Alanları, Favori/Tercih Şeması (`0005` + Backfill) ve P94 Kalkanı *(TAMAMLANDI — Onay Bekliyor)*
**Branch:** `feature/stage-3-listings-schema-p94-shield`
- [x] `listings` 6 eklemeli yapısal sütun + `user_bookmarks` (`UNIQUE(user_id, listing_id)`, `ON DELETE CASCADE`) + `user_preferences` (`ON DELETE CASCADE`) — Alembic `0005_listings_structured_and_bookmarks` (SQLite + PG 16 `alembic check` = `0` fark).
- [x] `scripts/migrate_sqlite_to_pg.py` eski (0001 şemalı) SQLite aktarım uyumluluğu.
- [x] `app/services/listing_enrichment.py`, `app/pipeline.py` otomatik zenginleştirme ve idempotent `scripts/backfill_listings_structured.py`.
- [x] `tests/test_p94_shield_and_structured_stage3_2.py`: P94 + Lise regresyon kalkanı, 81 il/taban puan normalizasyonu, backfill idempotency ve FK/UNIQUE/CASCADE doğrulaması (**66/66 pytest PASSED, 0 uyarı**).

### Aşama 3.3 — İlan Filtreleme, Detay, Meta, Favori ve Tercih REST API'si *(SIRADAKİ)*
**Planlanan Branch:** `feature/stage-3-listings-rest-api`
- `GET /api/v1/listings` (şehir, kurum, KPSS puan türü, KPSS'siz, maksimum/minimum puan, özel şart, son başvuru, metin araması, `?updated_since=` delta sync ve sayfalama), `GET /api/v1/listings/{id}` (doğrulanmış resmî kaynak bağlantısıyla).
- `GET /api/v1/meta` (81 il, kurumlar, desteklenen KPSS puan türleri, son tarama durumu).
- IDOR korumalı `GET/POST/DELETE /api/v1/bookmarks/*` ve `GET/PUT /api/v1/preferences`.

### Aşama 3.4 — Paylaşımlı Redis `RateLimitStore` Adaptörü ve Aşama 3 Checkpoint'i
**Planlanan Branch:** `feature/stage-3-redis-and-checkpoint`
- Çoklu Uvicorn worker / konteyner için `RateLimitStore` arayüzü üzerinden isteğe bağlı Redis adaptörü + Aşama 3 E2E kapanış doğrulaması, API v1 dokümantasyon güncellemesi ve `develop` entegrasyonu.

---

## Sonraki Aşamalar (Aşama 4–5)
- **Aşama 4 — Firebase Cloud Messaging (FCM), `push_deliveries` ve KVKK:** `devices` & `push_deliveries` (`UNIQUE(device_id, listing_id, event_type, event_key)`), claim-before-send çift bildirim engeli, `DELETE /api/v1/devices/me` (KVKK cihaz token silme ile hesap silme ayrımı) ve şifre sıfırlama/e-posta doğrulama değerlendirmesi.
- **Aşama 5 — Kamu Fırsat Android Uygulaması (Kotlin + Jetpack Compose + Room) ve Canlı Bulut Yayını (`v2.0.0`):** Offline-first Room, Retrofit/OkHttp single-flight JWT refresh, FCM, Google Play bağımsız bilgilendirme feragatnamesi, canlı bulut PostgreSQL + ilk veri aktarımı + backfill ve kullanıcı onayıyla `main` merge (`v2.0.0`).
