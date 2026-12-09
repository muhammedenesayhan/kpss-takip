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

## Aşama 2 — FastAPI Backend, Güvenlik ve Mobil API Katmanı (2.1–2.5 Alt Aşamaları)

### Aşama 2.1 — FastAPI Backend Temel Mimarisi *(TAMAMLANDI)*
**Branch:** `feature/stage-2-fastapi-core` (`3662829`, CI `#48324324741` yeşil)
- [x] `app/core/` (`config.py`, `database.py`, `logging.py`, `exceptions.py`), `app/api/v1/`, `app/schemas/`, `app/services/`, `app/repositories/`, `app/web/legacy_routes.py`.
- [x] `/api/v1/` sürümleme, `GET /`, `GET /health`, `GET /api/v1/health`, `GET /api/v1/health/database` (`200`/`503`, sıfır gizli bilgi) ve ortam duyarlı Swagger (`/docs`, `/redoc`, `/openapi.json`).

### Aşama 2.2 — Kullanıcı Kayıt, Giriş, Çıkış ve Profil Sistemi (Argon2id) *(TAMAMLANDI — Onay Bekliyor)*
**Branch:** `feature/stage-2-user-auth`
- [x] `users` & `user_sessions` modelleri ve `0002_add_users_and_sessions` Alembic migrasyonu (SQLite + PostgreSQL 16 `alembic check` 0 fark, `downgrade -1` mevcut 5 tabloyu korur).
- [x] `app/core/security.py`: OWASP Argon2id hashleme, sabit zamanlı doğrulama, otomatik rehash, dummy timing koruması, güçlü parola politikası ve SHA-256 özetli 256-bit oturum token'ları.
- [x] `/api/v1/auth/register`, `/login`, `/logout`, `/logout-all` ve `/api/v1/users/me` (`GET`/`PATCH`), `/api/v1/users/me/password` (mass-assignment korumalı).
- [x] `401/403/409` hata sınıfları, genişletilmiş log maskeleme ve `34/34 pytest PASSED`.

### Aşama 2.3 — JWT Access/Refresh Token Rotation ve RBAC Yönetim Yetkilendirmesi *(SIRADAKİ)*
**Planlanan Branch:** `feature/stage-2-jwt-rbac`
- Kısa ömürlü JWT access token + döndürülebilir (rotation) ve iptal edilebilir refresh token altyapısı (`refresh_tokens` / `user_sessions` entegrasyonu).
- Rol tabanlı erişim kontrolü (RBAC: `user` vs. `admin`), yönetici uç noktaları ve güvenli token yenileme/iptal testleri.

### Aşama 2.4 — İleri Güvenlik Sertleştirmesi, Rate Limiting ve Audit Logging
**Planlanan Branch:** `feature/stage-2-security-hardening`
- Üretimde boş/zayıf `ADMIN_PASSWORD` ile başlama engeli.
- Rate limiting ve brute-force giriş koruması / hesap kilitleme politikası.
- IDOR/BOLA çoklu kaynak sahiplik kontrolleri, gelişmiş CORS/güvenlik başlıkları ve hassas işlem audit logging.

### Aşama 2.5 — İlan API'si (`/api/v1/listings`), Dağıtık Kilit, Eski Bildirim İzolasyonu ve P94 Kalkanı
**Planlanan Branch:** `feature/stage-2-listings-api-and-locks`
- `pipeline.py` için PostgreSQL dağıtık kilidi (`pg_try_advisory_lock`) ve eski Telegram/SMTP kodlarının tam izolasyonu.
- Yeni Alembic migrasyonu: `listings` yapısal filtreleme alanları + veri kayıpsız backfill, kullanıcı tercih/favori/cihaz/bildirim tabloları (`push_deliveries` UNIQUE).
- `/api/v1/listings` (81 il, kurum, KPSS türü, taban puan, arama, sayfalama, `updated_since`), `/api/v1/listings/{id}`, `/api/v1/meta`, `/api/v1/bookmarks/*`, `DELETE /api/v1/devices/me` (KVKK) ve P94 geriye dönük uyumluluk regresyon kalkanı.

---

## Aşama 3 — Firebase Cloud Messaging (FCM) Push Bildirim Motoru
- `firebase-admin` SDK, `push_deliveries` claim-before-send, geçersiz token temizliği ve çoklu worker çift bildirim engelleme testleri.

## Aşama 4 — Kamu Fırsat Android Uygulaması (Kotlin + Jetpack Compose + Room)
- Offline-first Room önbelleği, `/api/v1` Retrofit entegrasyonu, ilan listesi/detay/favori/ayarlar ekranları ve Google Play bağımsız bilgilendirme feragatnamesi.

## Aşama 5 — Android FCM Push, Deep Link, Bulut Dağıtımı ve Yayın Hazırlığı
- Canlı HTTPS bulut backend + yönetilen PostgreSQL + günlük yedek + Android FCM + Play Store güncel politika doğrulaması (`v2.0.0`).
