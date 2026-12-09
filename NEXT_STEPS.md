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

### Aşama 3 (3.1–3.4) — Dağıtık Kilit, Yapısal İlan Şeması, Mobil REST API, Redis Rate Limit & Checkpoint *(TAMAMLANDI)*
- [x] **Aşama 3.1:** `feature/stage-3-distributed-lock` (`18a7b6b`, CI `#48389825444`) — `pg_try_advisory_lock` + eski Telegram/SMTP izolasyonu (`57/57`).
- [x] **Aşama 3.2:** `feature/stage-3-listings-schema-p94-shield` (`a2f22eb`, CI `#48393366476`) — Alembic `0005`, `user_bookmarks`, `user_preferences`, idempotent backfill ve P94 kalkanı (`66/66`).
- [x] **Aşama 3.3:** `feature/stage-3-listings-and-bookmarks-api` (`b79f616`, CI `#48397981985`) — `/api/v1/listings`, `/api/v1/meta`, `/api/v1/bookmarks*`, `/api/v1/preferences` (`72/72`).
- [x] **Aşama 3.4:** `feature/stage-3-checkpoint` &rarr; `develop` (**`v2.0.0-alpha.3`**) — Opsiyonel atomik Lua `RedisSlidingWindowStore` + güvenli in-memory fallback + `rediss://` parola maskeleme, Aşama 3 E2E kapanış testleri (**78/78 PASSED, 0 uyarı**), Alembic `0001`–`0005` tam zincir ve OpenAPI 23-uç denetimi.

---

## Sıradaki Aşama — Aşama 4: Firebase Cloud Messaging (FCM), `push_deliveries` ve KVKK *(SIRADAKİ — Kullanıcı Onayı Bekliyor)*

1. **Veritabanı Şeması ve Alembic `0006`:**
   - `devices` tablosu (Android cihaz kaydı, FCM token SHA-256 / token yönetimi, aktiflik ve son görülme).
   - `push_deliveries` tablosu ve `UNIQUE(device_id, listing_id, event_type, event_key)` kısıtı ile çoklu worker ortamında bile çift bildirim engeli.
2. **Claim-Before-Send Bildirim Motoru & FCM Entegrasyonu:**
   - Gönderim öncesi atomik teslimat kaydı oluşturma (`claim-before-send`), yeniden deneme (retry/backoff) ve geçersiz/iptal edilmiş FCM token temizliği.
   - Firebase servis hesabı yalnızca gizli ortam değişkeni / dış yol üzerinden okunur; GitHub'a asla yüklenmez.
3. **KVKK ve Cihaz Yaşam Döngüsü Uç Noktaları:**
   - `POST /api/v1/devices/register` (JWT korumalı).
   - `DELETE /api/v1/devices/me` (yalnızca cihaz/FCM token silme; kullanıcı hesabını silmeden bildirimleri durdurma) ve hesap silme süreci ayrımı.
   - Şifre sıfırlama / e-posta doğrulama ve KVKK aydınlatma/veri saklama dokümantasyonu.

---

## Aşama 5 — Kamu Fırsat Android Uygulaması (Kotlin + Jetpack Compose + Room) ve Canlı Yayın (`v2.0.0`)

- Offline-first Room önbelleği + `updated_since` delta sync, Retrofit/OkHttp single-flight JWT refresh (`Authenticator`), FCM bildirimleri ve Google Play *Government Apps* / *User Data* uyumu.
- Canlı bulut PostgreSQL kurulumu, ilk SQLite&rarr;PostgreSQL aktarımı + backfill, üretim ortam değişkenleri ve açık kullanıcı onayıyla `main` merge + `v2.0.0` sürüm yayını.
