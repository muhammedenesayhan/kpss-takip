# NEXT_STEPS.md — Kamu Fırsat Aşamalı Geliştirme Yol Haritası

Her aşama **ayrı bir `feature/*` dalında** geliştirilir, tüm testleri geçmeden `develop` veya `main` ile birleştirilmez ve her doğrulanmış kararlı sürüm için geri alınabilir Git tag kaydı oluşturulur.

> **Önemli:** Her aşama sonunda kullanıcı onayı alınmadan bir sonraki aşamaya geçilmez.

---

## Aşama 0 & 0.5 — Mevcut Proje Analizi ve Teknik Güvenlik Denetimi *(TAMAMLANDI)*
- [x] Mevcut Python mimarisi, 61 kaynak ve `data/kpss.db` gerçek verilerinin salt okunur incelenmesi.
- [x] `v1.0.0` kararlı taban etiketi ve GitHub Release'inin oluşturulması (`main@b46ed727`).
- [x] P0/P1 güvenlik ve geriye dönük uyumluluk denetimi (`PROJECT_STATUS.md`, `ARCHITECTURE.md`, `NEXT_STEPS.md`).

---

## Aşama 1 — GitHub + PostgreSQL + Alembic + Yedekleme Altyapısı *(TAMAMLANDI — Onay Bekliyor)*
**Branch:** `feature/stage-1-database-infrastructure`
- [x] `main` (`v1.0.0`), `develop` ve `feature/stage-1-database-infrastructure` branch yapısının kurulması.
- [x] `.gitignore` gizli anahtar, Firebase, Android keystore ve veritabanı yedeği kurallarının sıkılaştırılması.
- [x] SQLAlchemy 2.0 + `psycopg[binary]` PostgreSQL bağlantı havuzu ve `APP_ENV=production` fail-closed koruması (üretimde SQLite'a geri dönüş yok, `create_all()` kapalı).
- [x] Alembic entegrasyonu ve `0001_initial_baseline` migrasyonu (`upgrade`/`downgrade`/`check` SQLite ve PostgreSQL 16 üzerinde doğrulandı).
- [x] `listings.duplicate_of` self-referential foreign key (`fk_listings_duplicate_of_listings`) eklenmesi.
- [x] İdempotent SQLite &rarr; PostgreSQL aktarım ve ön/son doğrulama aracı (`scripts/migrate_sqlite_to_pg.py`) — canlı `data/kpss.db` (540 kayıt) 0 fark ve 0 mükerrer ile doğrulandı.
- [x] `pg_dump` / `pg_restore` yedekleme ve ayrı veritabanına (`kpss_restore_test`) canlı geri yükleme doğrulaması (`scripts/backup_pg.py`, `scripts/restore_pg.py`).
- [x] `.github/workflows/daily_scan.yml` içindeki SQLite cache'in kaldırılması, `DATABASE_URL` zorunluluğu ve izole `postgres:16` servisli `.github/workflows/ci.yml` eklenmesi.
- [x] `pytest -v` (`20/20 PASSED`) ve tam dokümantasyon (`README.md`, `CHANGELOG.md`, `docs/*.md`).

### Aşama 2 Öncesinde Kullanıcının Yapması Gereken Manuel Güvenlik Adımları
1. `@BotFather` üzerinden geçmişte paylaşılan Telegram bot token'ını iptal edin (`Revoke current token`), yerel `.env` ve GitHub Secrets içindeki eski `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` değerlerini kaldırın.
2. Üretim için yönetilen PostgreSQL (ör. Railway / Neon / Supabase / VPS) oluşturup bağlantı dizesini GitHub Repository Secret **`DATABASE_URL`** olarak ekleyin.
3. Aşama 1 checkpoint'ini inceleyip onay verin (onay sonrası `feature/stage-1-database-infrastructure` &rarr; `develop` entegrasyonu ve Aşama 2'ye geçiş).

---

## Aşama 2 — Üretim Güvenliği, Dağıtık Kilit, Eski Bildirim İzolasyonu ve P94 Kalkanı *(SIRADAKİ)*
**Planlanan Branch:** `feature/stage-2-security-locks-and-schema`
1. Üretimde boş/zayıf `ADMIN_PASSWORD` ile başlama engeli, log maskeleme ve audit logging.
2. `pipeline.py` içine PostgreSQL dağıtık kilidi (`pg_try_advisory_lock`) ve API / Worker süreç ayrımı.
3. Eski Telegram ve SMTP bildirim kodlarının yeni Android + FCM bildirim mimarisinden tam izolasyonu.
4. Yeni Alembic migrasyonu (`0002_...`):
   - `listings` tablosuna geriye dönük uyumlu yapısal filtreleme sütunları (`provinces_json`, `kpss_codes_json`, `education_levels_json`, `min_score_numeric`, `has_special_conditions`) + veri silmeden backfill.
   - Çok kullanıcılı tablolar: `devices`, `device_preferences`, `device_bookmarks`, `push_deliveries` (`UNIQUE(device_id, listing_id, event_type, event_key)`).
5. P94 + Lise geriye dönük uyumluluk regresyon test kalkanı.

---

## Aşama 3 — FastAPI Mobil JSON API (`/api/v1`), JWT/Token Yetkilendirme ve KVKK Uç Noktaları
**Planlanan Branch:** `feature/stage-3-mobile-api-and-auth`
1. Ortak `ListingService` sorgu/filtre katmanı (SSR panel ve `/api/v1` aynı mantığı kullanır).
2. Bearer / JWT access + refresh token rotation + iptal, IDOR/BOLA koruması, rate limiting.
3. `/api/v1/listings`, `/api/v1/listings/{id}`, `/api/v1/meta`, `/api/v1/devices/*`, `/api/v1/preferences`, `/api/v1/bookmarks/*`, `/api/v1/notifications`.
4. KVKK veri silme uç noktaları (`DELETE /api/v1/devices/me`, cihaz silme ve hesap silme ayrımı).

---

## Aşama 4 — Firebase Cloud Messaging (FCM) Push Bildirim Motoru
**Planlanan Branch:** `feature/stage-4-fcm-push-engine`
1. `firebase-admin` SDK entegrasyonu (servis hesabı yalnızca ortam değişkeni/Secret üzerinden).
2. `push_deliveries` claim-before-send tasarımı, yeniden deneme ve geçersiz FCM token temizliği.
3. Çoklu worker altında çift bildirim oluşmama entegrasyon testleri.

---

## Aşama 5 — Kamu Fırsat Android Uygulaması (Kotlin + Jetpack Compose + Room)
**Planlanan Branch:** `feature/stage-5-android-app-mvp`
1. `android/` altında Kotlin + Jetpack Compose + Material 3 + Hilt + Retrofit + Room projesi.
2. Offline-first Room önbelleği, delta senkronizasyon, 81 il/kurum/KPSS filtre ekranları, ilan detay (18 alan + resmî bağlantı) ve Google Play bağımsız bilgilendirme feragatnamesi.
3. `./gradlew testDebugUnitTest` + `./gradlew assembleDebug` doğrulaması.

---

## Aşama 6 — Android FCM Push, Deep Link, Canlı Bulut Dağıtımı ve Yayın Hazırlığı
**Planlanan Branch:** `feature/stage-6-fcm-and-release-prep`
1. Android `FirebaseMessagingService`, Android 13+ bildirim izinleri, deep link ve `WorkManager`.
2. Canlı HTTPS bulut dağıtımı (API + ayrı Worker + yönetilen PostgreSQL + günlük yedek).
3. Yayın öncesi güncel Google Play Government Apps & User Data politikalarının doğrulanması ve `v2.0.0` sürümü.
