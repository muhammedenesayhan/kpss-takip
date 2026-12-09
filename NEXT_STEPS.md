# NEXT_STEPS.md — Kamu Fırsat Aşamalı Geliştirme Yol Haritası

Her aşama **ayrı bir `feature/*` dalında** geliştirilir, tüm testleri geçmeden `develop` veya `main` ile birleştirilmez ve her doğrulanmış sürüm için geri alınabilir Git tag kaydı oluşturulur.

> **Önemli:** Her aşama sonunda kullanıcı onayı alınmadan bir sonraki aşamaya geçilmez. `main` (`v1.0.0`) yalnızca canlı üretim açılışında ve açık onay ile güncellenir.

---

## Tamamlanan Aşamalar

### Aşama 0 & 0.5 — Mevcut Proje Analizi ve Teknik Güvenlik Denetimi *(TAMAMLANDI)*
- [x] `v1.0.0` kararlı taban etiketi (`main@b46ed727`) ve güvenlik risk raporu.

### Aşama 1 — GitHub + PostgreSQL + Alembic + Yedekleme Altyapısı *(TAMAMLANDI)*
- [x] `feature/stage-1-database-infrastructure` (`df8ac5a`, CI `#48300817879` yeşil).

### Aşama 2 — FastAPI Backend, Kimlik Doğrulama ve Güvenlik Katmanı *(TAMAMLANDI — `v2.0.0-alpha.2`)*
- [x] **Aşama 2.1:** FastAPI temel mimari ve sağlık uçları (`feature/stage-2-fastapi-core@3662829`, CI `#48324324741`).
- [x] **Aşama 2.2:** Kullanıcı kayıt, Argon2id parola güvenliği ve profil API'si (`feature/stage-2-user-auth@c701027`, CI `#48376182574`).
- [x] **Aşama 2.3:** JWT access/refresh rotation, reuse detection ve RBAC (`feature/stage-2-jwt-rbac@88ef311`, CI `#48378968344`).
- [x] **Aşama 2.4:** Rate limiting, brute-force hesap kilitleme, IDOR/BOLA, CORS/başlık/ADMIN_PASSWORD üretim sertleştirmesi ve `security_audit_logs` (`feature/stage-2-security-hardening@d35f463`, CI `#48381694706`).
- [x] **Aşama 2.5:** Uçtan uca E2E checkpoint testleri, OpenAPI ve fail-closed denetimi, Python 3.12 deprecation temizliği (`0` uyarı), [docs/API_V1_REFERENCE.md](docs/API_V1_REFERENCE.md), [docs/SECURITY_CHECKLIST_STAGE2.md](docs/SECURITY_CHECKLIST_STAGE2.md), `develop` entegrasyonu ve **`v2.0.0-alpha.2`** etiketi.

---

## Sıradaki Aşamalar (Aşama 3–5 Yol Haritası)

### Aşama 3 — İlan Filtreleme REST API'si, Dağıtık Tarama Kilidi ve P94 Kalkanı *(SIRADAKİ)*
**Planlanan Branch:** `feature/stage-3-listings-api-and-locks`
- PostgreSQL dağıtık tarama kilidi (`pg_try_advisory_lock`) ile çoklu worker / eşzamanlı tarama çakışmasının engellenmesi (mevcut `threading.Lock` yerine).
- Eski Telegram/SMTP bildirim modüllerinin yeni mobil bildirim hattından yapısal olarak izole edilmesi.
- `listings` tablosuna geriye dönük uyumlu yapısal KPSS/eğitim/şehir alanlarının eklenmesi (Alembic `0005` + veri silmeden backfill) ve P94 + Lise regresyon kalkanı.
- Mobil REST API ilan uçları: `GET /api/v1/listings` (şehir, kurum, KPSS puan türü, KPSS'siz, son başvuru ve metin filtreleme + sayfalama), `GET /api/v1/listings/{id}`, `GET/POST/DELETE /api/v1/bookmarks/*`.
- KVKK temel cihaz/veri uç hazırlığı (`DELETE /api/v1/devices/me` tasarım/tablo hazırlığı) ve çoklu worker ortamı için isteğe bağlı Redis `RateLimitStore` adaptörü.

### Aşama 4 — Firebase Cloud Messaging (FCM) ve Çift Bildirim Engelleme
**Planlanan Branch:** `feature/stage-4-fcm-push-notifications`
- `devices` ve `push_deliveries` tabloları (`UNIQUE(device_id, listing_id, event_type, event_key)`).
- Claim-before-send tasarım deseni, yeniden deneme ve geçersiz FCM token temizliği, çoklu worker çift bildirim engelleme testleri.
- KVKK `DELETE /api/v1/devices/me` (cihaz token silme) ile hesap silme süreçlerinin ayrıştırılması; şifre sıfırlama / e-posta doğrulama akışlarının değerlendirilmesi.

### Aşama 5 — Kamu Fırsat Android Uygulaması ve Canlı Bulut Yayını (`v2.0.0`)
**Planlanan Branch:** `feature/stage-5-android-app`
- Kotlin + Jetpack Compose + Room (offline-first önbellek) + Retrofit/OkHttp (single-flight JWT refresh `Authenticator`) + FCM push istemcisi.
- Google Play *Government Apps* ve *User Data* politikalarına uygun bağımsız bilgilendirme feragatnamesi, her ilanda doğrulanmış resmî kaynak bağlantısı ve KVKK aydınlatma belgeleri.
- Canlı bulut PostgreSQL + FastAPI sunucu dağıtımı, SQLite &rarr; canlı PG veri aktarımı, otomatik `pg_dump` yedeklemesi, kapsamlı son doğrulama ve kullanıcı onayıyla `main` merge + `v2.0.0` yayını.
