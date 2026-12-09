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

## Aşama 3 — Dağıtık Kilit, İlan Filtreleme API'si, P94 Kalkanı ve Ölçekleme

### Aşama 3.1 — Dağıtık Tarama Kilidi (`pg_try_advisory_lock`) ve Eski Bildirim İzolasyonu *(TAMAMLANDI — Onay Bekliyor)*
**Branch:** `feature/stage-3-distributed-lock`
- [x] `app/core/locks.py`: PostgreSQL `pg_try_advisory_lock` / `pg_advisory_unlock` (AUTOCOMMIT dedicated bağlantı + `pg_locks` durum sorgusu) ve SQLite thread-safe fallback.
- [x] `app/pipeline.py`: `run_full_scan()` dağıtık kilit entegrasyonu (`skipped_locked`, `already_running=True`, `finally` ile garantili serbest bırakma).
- [x] `ENABLE_LEGACY_NOTIFICATIONS=false` (varsayılan) yapısal izolasyonu: `config.py`, `core/config.py`, `pipeline.py`, `notifier.py`, `telegram_notifier.py`, `scheduler.py`, `cli.py`, `legacy_routes.py`, `.env.example`.
- [x] `tests/test_distributed_lock_stage3_1.py`: Gerçek çift bağlantılı PG16 kilit testi, istisna sonrası kilit bırakma, SQLite fallback ve bildirim izolasyon doğrulaması (**57/57 pytest PASSED, 0 uyarı**, `alembic check` = `0` fark).

### Aşama 3.2 — Yapısal İlan Filtreleme Şeması (Alembic `0005` + Backfill) ve P94 Kalkanı *(SIRADAKİ)*
**Planlanan Branch:** `feature/stage-3-listings-schema-and-p94-shield`
- `listings` tablosuna geriye dönük uyumlu yapısal KPSS/eğitim/şehir sütunları (Alembic `0005` + mevcut veriyi koruyan idempotent backfill).
- P94 + Lise sınıflandırma davranışının P3/P93/EKPSS eklemelerinden etkilenmediğini doğrulayan regresyon kalkanı.

### Aşama 3.3 — İlan Filtreleme, Detay, Favoriler ve Meta REST API (`/api/v1/listings`, `/api/v1/bookmarks`)
**Planlanan Branch:** `feature/stage-3-listings-rest-api`
- `GET /api/v1/listings` (şehir, kurum, KPSS puan türü, KPSS'siz, son başvuru, metin araması ve sayfalama), `GET /api/v1/listings/{id}`, `GET/POST/DELETE /api/v1/bookmarks/*`, doğrulanmış resmî kaynak bağlantısı alanları.

### Aşama 3.4 — Paylaşımlı Redis `RateLimitStore` Adaptörü ve Aşama 3 Checkpoint'i
**Planlanan Branch:** `feature/stage-3-redis-and-checkpoint`
- Çoklu Uvicorn worker / konteyner için `RateLimitStore` arayüzü üzerinden isteğe bağlı Redis adaptörü + Aşama 3 kapanış doğrulaması ve `develop` entegrasyonu.

---

## Sonraki Aşamalar (Aşama 4–5)
- **Aşama 4 — Firebase Cloud Messaging (FCM), `push_deliveries` ve KVKK:** `devices` & `push_deliveries` (`UNIQUE(device_id, listing_id, event_type, event_key)`), claim-before-send çift bildirim engeli, `DELETE /api/v1/devices/me` (KVKK cihaz token silme ile hesap silme ayrımı) ve şifre sıfırlama/e-posta doğrulama değerlendirmesi.
- **Aşama 5 — Kamu Fırsat Android Uygulaması (Kotlin + Jetpack Compose + Room) ve Canlı Bulut Yayını (`v2.0.0`):** Offline-first Room, Retrofit/OkHttp single-flight JWT refresh, FCM, Google Play bağımsız bilgilendirme feragatnamesi, canlı bulut PostgreSQL + ilk veri aktarımı ve kullanıcı onayıyla `main` merge (`v2.0.0`).
