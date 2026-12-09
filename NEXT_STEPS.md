# NEXT_STEPS.md — Kamu Fırsat Aşamalı Geliştirme Yol Haritası

Her aşama **ayrı bir `feature/*` dalında** geliştirilir, tüm testleri geçmeden `develop` veya `main` ile birleştirilmez ve her doğrulanmış kararlı sürüm için geri alınabilir Git tag kaydı oluşturulur.

> **Önemli:** Her aşama sonunda kullanıcı onayı alınmadan bir sonraki aşamaya geçilmez.

---

## Aşama 0 & 0.5 — Mevcut Proje Analizi ve Teknik Güvenlik Denetimi *(TAMAMLANDI)*
- [x] `v1.0.0` kararlı taban etiketi (`main@b46ed727`) ve güvenlik risk raporu.

---

## Aşama 1 — GitHub + PostgreSQL + Alembic + Yedekleme Altyapısı *(TAMAMLANDI)*
**Branch:** `feature/stage-1-database-infrastructure` (`df8ac5a`, CI `#48300817879` yeşil)
- [x] `main`/`develop`/`feature/*` branch düzeni ve `.gitignore` sertleştirmesi.
- [x] PostgreSQL 16 + bağlantı havuzu + `APP_ENV=production` fail-closed + Alembic `0001_initial_baseline`.
- [x] SQLite &rarr; PostgreSQL idempotent aktarım (`540/540` satır, 0 fark, 0 mükerrer) ve `pg_dump`/`pg_restore` ayrı DB doğrulaması.
- [x] GitHub Actions SQLite cache kaldırımı ve izole `postgres:16` CI iş akışı.

---

## Aşama 2.1 — FastAPI Backend Temel Mimarisi *(TAMAMLANDI — Onay Bekliyor)*
**Branch:** `feature/stage-2-fastapi-core`
- [x] Modüler klasör yapısı: `app/core/` (`config.py`, `database.py`, `logging.py`, `exceptions.py`), `app/api/v1/`, `app/schemas/`, `app/services/`, `app/repositories/`, `app/web/legacy_routes.py`.
- [x] API sürümleme temeli (`/api/v1/`) ve `X-Request-ID` / `X-API-Version` başlıkları.
- [x] Çekirdek uç noktalar: `GET /`, `GET /health`, `GET /api/v1/health`, `GET /api/v1/health/database` (parola/URL sızdırmaz, `200`/`503`).
- [x] Swagger (`/docs`, `/redoc`, `/openapi.json`) geliştirmede açık, üretimde varsayılan kapalı (`API_DOCS_ENABLED` ile yapılandırılabilir).
- [x] Mevcut tarama, P94 sınıflandırma, zamanlayıcı, web paneli ve `cli.py` geriye dönük uyumluluğu korundu (`27/27 pytest PASSED`).

---

## Sonraki Planlanan Aşamalar *(Kullanıcı Onayı Bekliyor)*

### Aşama 2.2 — Güvenlik Sertleştirmesi, Kimlik Doğrulama, Dağıtık Kilit ve Şema Genişletme
- Üretimde zorunlu `ADMIN_PASSWORD` koruması, JWT access/refresh token rotation + iptal, rate limiting, IDOR koruması ve audit logging.
- `pipeline.py` için PostgreSQL dağıtık kilidi (`pg_try_advisory_lock`) ve eski Telegram/SMTP kodlarının tam izolasyonu.
- Yeni Alembic migrasyonu (`0002_...`): `listings` yapısal filtreleme sütunları + backfill, çok kullanıcılı tablolar (`users`/`devices`, `preferences`, `bookmarks`, `push_deliveries` UNIQUE) ve P94 regresyon kalkanı.

### Aşama 2.3 — İlan Listeleme, Filtreleme ve Kullanıcı Tercih REST API'si (`/api/v1/*`)
- `/api/v1/listings` (81 il, kurum, KPSS türü, taban puan, arama, sayfalama, `updated_since` delta sync), `/api/v1/listings/{id}`, `/api/v1/meta`, `/api/v1/bookmarks/*`, `/api/v1/preferences`, `/api/v1/devices/me` (`DELETE` KVKK veri silme).

### Aşama 3 — Firebase Cloud Messaging (FCM) Push Bildirim Motoru
- `firebase-admin` SDK, `push_deliveries` claim-before-send, geçersiz token temizliği ve çoklu worker çift bildirim engelleme testleri.

### Aşama 4 — Kamu Fırsat Android Uygulaması (Kotlin + Jetpack Compose + Room)
- Offline-first Room önbelleği, `/api/v1` Retrofit entegrasyonu, ilan listesi/detay/favori/ayarlar ekranları ve Google Play bağımsız bilgilendirme feragatnamesi.

### Aşama 5 — Android FCM Push, Deep Link, Bulut Dağıtımı ve Yayın Hazırlığı
- Canlı HTTPS bulut backend + yönetilen PostgreSQL + günlük yedek + Android FCM + Play Store politika doğrulaması (`v2.0.0`).
