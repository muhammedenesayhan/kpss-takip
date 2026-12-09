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
- [x] `develop@4620aa6` — **`v2.0.0-alpha.3`** (CI `#48401643718` yeşil, `78/78` test, `0` uyarı).

---

## Aşama 4 — Cihaz Kaydı, `push_deliveries`, FCM Motoru ve KVKK

### Aşama 4.1 — Cihaz Kayıt, `push_deliveries` (`UNIQUE`) Şeması (`0006`) ve KVKK Veri Silme API'si *(TAMAMLANDI — Onay Bekliyor)*
**Branch:** `feature/stage-4-devices-and-kvkk`
- [x] `devices` ve `push_deliveries` (hem `dedup_key` `UNIQUE` hem `uq_push_deliveries_event`, `ON DELETE CASCADE`) + Alembic `0006_devices_and_push_deliveries` (SQLite + PostgreSQL 16 `alembic check` = `0` fark).
- [x] JWT + `Cache-Control: no-store` + IDOR korumalı `POST /api/v1/devices/register`, `PUT /api/v1/devices/fcm-token`, `GET /api/v1/devices`, `DELETE /api/v1/devices/me`, `DELETE /api/v1/users/me` (sıkı rate limit + Argon2id + CASCADE) ve `GET /api/v1/notifications`.
- [x] `SecretMaskingFilter` içine PEM / Firebase `private_key` ve `fcm_token` maskeleme kuralları.
- [x] `tests/test_devices_and_kvkk_stage4_1.py` (**88/88 pytest PASSED, 0 uyarı**, OpenAPI 28 yol, 0 gizli dosya).

### Aşama 4.2 — Firebase Cloud Messaging (FCM) Gönderim Motoru & Claim-Before-Send Worker *(SIRADAKİ)*
- `firebase-admin` SDK entegrasyonu (servis hesabı yalnızca güvenli ortam değişkeni/dış yoldan okunur, GitHub'a yüklenmez).
- Atomik `claim-before-send` teslimat akışı (çoklu worker yarışında sıfır çift bildirim), kullanıcı filtre eşleştirmesi (`user_preferences`), retry/backoff ve geçersiz (`UNREGISTERED`) FCM token'larının otomatik pasife alınması.
- Tarama hattı (`pipeline.py`) ile yeni ilan / son 3 gün / son 1 gün / iptal / günlük özet push tetikleme bağlantısı.

### Aşama 4.3 — Aşama 4 Kapanış E2E Checkpoint ve `develop` Entegrasyonu (`v2.0.0-alpha.4`)
- KVKK aydınlatma / veri saklama belgeleri, Aşama 4 E2E kapanış testleri, `develop` birleştirmesi ve `v2.0.0-alpha.4` etiketi.

---

## Aşama 5 — Kamu Fırsat Android Uygulaması (Kotlin + Jetpack Compose + Room) ve Canlı Yayın (`v2.0.0`)

- Offline-first Room önbelleği + `updated_since` delta sync, Retrofit/OkHttp single-flight JWT refresh (`Authenticator`), FCM bildirimleri ve Google Play *Government Apps* / *User Data* uyumu.
- Canlı bulut PostgreSQL kurulumu, ilk SQLite&rarr;PostgreSQL aktarımı + backfill, üretim ortam değişkenleri ve açık kullanıcı onayıyla `main` merge + `v2.0.0` sürüm yayını.
