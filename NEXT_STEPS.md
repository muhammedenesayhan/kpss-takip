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

### Aşama 4.1 — Cihaz Kayıt, `push_deliveries` (`UNIQUE`) Şeması (`0006`) ve KVKK Veri Silme API'si *(TAMAMLANDI)*
- [x] `feature/stage-4-devices-and-kvkk` (`25b8b45`, CI `#48413842379` yeşil, `88/88` test, `0` uyarı).

### Aşama 4.2 — Firebase Cloud Messaging (FCM v1) Push Motoru ve Atomik Claim-Before-Send *(TAMAMLANDI — Onay Bekliyor)*
**Branch:** `feature/stage-4-fcm-push-engine`
- [x] `firebase-admin>=6.5` bağımlılığı ve güvenli varsayılan kapalı FCM yapılandırması (`ENABLE_FCM_NOTIFICATIONS=false`, `FIREBASE_CREDENTIALS_JSON`/`FILE`, `FCM_MAX_RETRIES`, `FCM_BATCH_SIZE`).
- [x] `app/notifications/fcm_client.py` (`FcmTransport` protokolü, `FirebaseAdminTransport`, kanal eşlemesi, `deep_link` veri yükü, hata sınıflandırması).
- [x] `app/notifications/matcher.py` (81 il + `TÜRKİYE GENELİ`, KPSS, puan, özel şart, `notify_*` bayrakları, yerel saat dilimli `daily_digest`).
- [x] `app/notifications/fcm_service.py` (atomik `claim-before-send`, sınırlı üstel retry/backoff, `token_invalid` otomatik cihaz temizliği) + `pipeline.py` & `cli.py --notify-fcm`.
- [x] `tests/test_fcm_push_engine_stage4_2.py` (**96/96 pytest PASSED, 0 uyarı**, gerçek PG16 2-worker eşzamanlı bariyer testi dahil, `alembic check` = `0` fark).

### Aşama 4.3 — Aşama 4 Kapanış E2E Checkpoint, KVKK Dokümantasyonu ve `develop` Entegrasyonu (`v2.0.0-alpha.4`) *(SIRADAKİ)*
- KVKK aydınlatma / veri saklama ve Google Play *Government Apps* / *User Data* uyum belgeleri, uçtan uca Aşama 4 E2E kapanış testleri, `develop` birleştirmesi ve doğrulanmış `v2.0.0-alpha.4` etiketi.

---

## Aşama 5 — Kamu Fırsat Android Uygulaması (Kotlin + Jetpack Compose + Room) ve Canlı Yayın (`v2.0.0`)

- Offline-first Room önbelleği + `updated_since` delta sync, Retrofit/OkHttp single-flight JWT refresh (`Authenticator`), FCM bildirim kanalları/deep linkler ve Google Play uyumu.
- Canlı bulut PostgreSQL + Firebase servis hesabı kurulumu, ilk SQLite&rarr;PostgreSQL aktarımı + backfill ve açık kullanıcı onayıyla `main` merge + `v2.0.0` sürüm yayını.
