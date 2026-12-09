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

### Aşama 3.2 — Yapısal İlan Alanları, Favori/Tercih Şeması (`0005` + Backfill) ve P94 Kalkanı *(TAMAMLANDI)*
- [x] `feature/stage-3-listings-schema-p94-shield` (`a2f22eb`, CI `#48393366476` yeşil, `66/66` test, `0` uyarı).

### Aşama 3.3 — Mobil İlan Filtreleme, Detay, Meta, Favori ve Tercih REST API'si *(TAMAMLANDI — Onay Bekliyor)*
**Branch:** `feature/stage-3-listings-and-bookmarks-api`
- [x] `get_optional_auth` (başlık yoksa `None`, geçersiz token'da `401`) ve `/api/v1/bookmarks*` + `/api/v1/preferences` için `Cache-Control: no-store`.
- [x] `GET /api/v1/listings` (8 sekme, 81 il/`TÜRKİYE GENELİ`, kurum, KPSS, `max_min_score`, `include_special`, `q`, `updated_since` delta sync, 3 sıralama, sayfalama, `disclaimer`), `GET /api/v1/listings/{id}` ve `GET /api/v1/meta`.
- [x] JWT + IDOR korumalı `GET/POST/PATCH/DELETE /api/v1/bookmarks*` ve doğrulamalı `GET/PUT /api/v1/preferences`.
- [x] `tests/test_listings_bookmarks_preferences_stage3_3.py` (SQLite + PostgreSQL 16 — **72/72 pytest PASSED, 0 uyarı**, OpenAPI 23 yol, `alembic check` = `0` fark).

### Aşama 3.4 — Paylaşımlı Redis `RateLimitStore` Adaptörü ve Aşama 3 Checkpoint'i *(SIRADAKİ)*
**Planlanan Branch:** `feature/stage-3-redis-and-checkpoint`
- Çoklu Uvicorn worker / konteyner için `RateLimitStore` arayüzü üzerinden isteğe bağlı Redis adaptörü + Aşama 3 uçtan uca kapanış doğrulaması, `develop` entegrasyonu ve doğrulanmış Aşama 3 ön-sürüm etiketi (`v2.0.0-alpha.3`).

---

## Sonraki Aşamalar (Aşama 4–5)
- **Aşama 4 — Firebase Cloud Messaging (FCM), `push_deliveries` ve KVKK:** `devices` & `push_deliveries` (`UNIQUE(device_id, listing_id, event_type, event_key)`), claim-before-send çift bildirim engeli, `DELETE /api/v1/devices/me` (KVKK cihaz token silme ile hesap silme ayrımı) ve şifre sıfırlama/e-posta doğrulama değerlendirmesi.
- **Aşama 5 — Kamu Fırsat Android Uygulaması (Kotlin + Jetpack Compose + Room) ve Canlı Bulut Yayını (`v2.0.0`):** Offline-first Room, Retrofit/OkHttp single-flight JWT refresh, FCM, Google Play bağımsız bilgilendirme feragatnamesi, canlı bulut PostgreSQL + ilk veri aktarımı + backfill ve kullanıcı onayıyla `main` merge (`v2.0.0`).
