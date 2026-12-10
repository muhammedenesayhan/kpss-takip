# NEXT_STEPS.md — Kamu Fırsat Aşamalı Geliştirme Yol Haritası

Her aşama **ayrı bir `feature/*` dalında** geliştirilir, tüm testleri geçmeden `develop` veya `main` ile birleştirilmez ve her doğrulanmış sürüm için geri alınabilir Git tag kaydı oluşturulur.

> **Önemli:** Her aşama sonunda kullanıcı onayı alınmadan bir sonraki aşamaya geçilmez. `main` (`v1.0.0`) yalnızca canlı üretim açılışında ve açık onay ile güncellenir.

---

## Tamamlanan Backend Aşamaları (Aşama 0–4)

### Aşama 0 & 0.5 — Mevcut Proje Analizi ve Teknik Güvenlik Denetimi *(TAMAMLANDI)*
- [x] `v1.0.0` kararlı taban etiketi (`main@b46ed727`) ve güvenlik risk raporu.

### Aşama 1 — GitHub + PostgreSQL + Alembic + Yedekleme Altyapısı *(TAMAMLANDI)*
- [x] `feature/stage-1-database-infrastructure` (`df8ac5a`, CI `#48300817879` yeşil).

### Aşama 2 (2.1–2.5) — FastAPI Backend, Argon2id, JWT/RBAC, Güvenlik Sertleştirmesi & Checkpoint *(TAMAMLANDI)*
- [x] `develop@bbe862b` — **`v2.0.0-alpha.2`** (CI `#48388144205` yeşil, `53/53` test, `0` uyarı).

### Aşama 3 (3.1–3.4) — Dağıtık Kilit, Yapısal İlan Şeması, Mobil REST API, Redis Rate Limit & Checkpoint *(TAMAMLANDI)*
- [x] `develop@4620aa6` — **`v2.0.0-alpha.3`** (CI `#48401643718` yeşil, `78/78` test, `0` uyarı).

### Aşama 4 (4.1–4.3) — Cihaz Kaydı, KVKK Veri Silme, Atomik FCM Motoru & Uyum Checkpoint'i *(TAMAMLANDI)*
- [x] **Aşama 4.1:** `feature/stage-4-devices-and-kvkk` (`25b8b45`, CI `#48413842379`) — `devices` & `push_deliveries` (`0006`), IDOR & KVKK silme API'leri (`88/88`).
- [x] **Aşama 4.2:** `feature/stage-4-fcm-push-engine` (`9a42e09`, CI `#48490081092`) — `app/notifications/` FCM v1 motoru, tercih eşleştirme, gerçek PG16 çoklu worker claim-before-send, retry & token temizliği (`96/96`).
- [x] **Aşama 4.3:** `feature/stage-4-checkpoint` &rarr; `develop` (**`v2.0.0-alpha.4`**) — Aşama 4 kapanış E2E testleri (**100/100 PASSED, 0 uyarı**), Alembic `0001`–`0006` tam zincir, 28 yollu OpenAPI `2.0.0-alpha.4` denetimi, `docs/KVKK_AND_PLAY_STORE_COMPLIANCE.md` ve `docs/SECURITY_CHECKLIST_STAGE4.md`.

---

## Sıradaki Aşama — Aşama 5: Kamu Fırsat Android Uygulaması ve Canlı Bulut Yayını (`v2.0.0`) *(SIRADAKİ — Kullanıcı Onayı Bekliyor)*

1. **Aşama 5.1 — Android Proje İskeleti, Ağ Katmanı ve Güvenli JWT Oturumu:**
   - Kotlin 2.x + Jetpack Compose + Material 3 + Hilt/Koin + Room + Retrofit/OkHttp (`ignoreUnknownKeys = true`).
   - Android Keystore şifreli token deposu, tek uçuşlu (`single-flight`) `OkHttp Authenticator` JWT refresh akışı ve `network_security_config.xml` (üretimde `cleartextTrafficPermitted="false"`).
2. **Aşama 5.2 — Offline-First Room Önbelleği, İlan Keşif, Detay (18 Alan) ve Favoriler:**
   - `GET /api/v1/meta`, `GET /api/v1/listings?updated_since=...` delta sync, 81 il/KPSS/puan filtreleri, 18 alanlı detay ekranı + Chrome Custom Tabs resmî kaynak bağlantısı ve açık bağımsız bilgilendirme feragatnamesi.
3. **Aşama 5.3 — FCM Push Kanalları, Deep Linkler, Tercihler ve KVKK Ekranları:**
   - `new_listings`, `deadline_urgent`, `daily_digest`, `status_alerts` Android bildirim kanalları ve `kamufirsat://listing/{id}` / `kamufirsat://home` deep linkleri.
   - Ayarlar ekranında tercihler (`PUT /api/v1/preferences`), bildirim geçmişi (`GET /api/v1/notifications`), cihaz/push silme (`DELETE /api/v1/devices/me`) ve kalıcı hesap silme (`DELETE /api/v1/users/me`).
4. **Aşama 5.4 — Canlı Bulut PostgreSQL + Firebase Kurulumu ve Google Play Yayını (`v2.0.0`):**
   - Canlı bulut PostgreSQL kurulumu, ilk SQLite&rarr;PostgreSQL aktarımı + backfill + otomatik `pg_dump` yedeklemesi, Firebase servis hesabı (`ENABLE_FCM_NOTIFICATIONS=true`), harici web hesap silme/gizlilik URL'si, Google Play *Government Apps* & *Data Safety* son doğrulaması ve açık kullanıcı onayıyla `main` merge + `v2.0.0` sürüm yayını.
