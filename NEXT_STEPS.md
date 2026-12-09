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

## Aşama 2 — FastAPI Backend, Kimlik Doğrulama ve Güvenlik Katmanı (2.1–2.5 Alt Aşamaları)

### Aşama 2.1 — FastAPI Backend Temel Mimarisi *(TAMAMLANDI)*
**Branch:** `feature/stage-2-fastapi-core` (`3662829`, CI `#48324324741` yeşil)
- [x] `app/core/`, `app/api/v1/`, `app/schemas/`, `app/services/`, `app/repositories/`, `app/web/legacy_routes.py`.
- [x] `/api/v1/` sürümleme, `GET /`, `GET /health`, `GET /api/v1/health`, `GET /api/v1/health/database` ve ortam duyarlı Swagger.

### Aşama 2.2 — Kullanıcı Kayıt, Giriş, Çıkış ve Profil Sistemi (Argon2id) *(TAMAMLANDI)*
**Branch:** `feature/stage-2-user-auth` (`c701027`, CI `#48376182574` yeşil)
- [x] `users` & `user_sessions` modelleri, `0002_add_users_and_sessions` migrasyonu, OWASP Argon2id, dummy timing koruması, mass-assignment korumalı kayıt/profil/parola uç noktaları.

### Aşama 2.3 — JWT Access/Refresh Token Yönetimi ve RBAC *(TAMAMLANDI — Onay Bekliyor)*
**Branch:** `feature/stage-2-jwt-rbac`
- [x] `PyJWT>=2.9`, `APP_ENV=production` fail-closed `JWT_SECRET_KEY`, `alg="none"` reddi ve JWT/secret log maskelemesi.
- [x] `0003_jwt_refresh_tokens_and_rbac` migrasyonu (`jti`, `family_id`, `replaced_by_jti`, `revoked_reason`; SQLite + PG 16 `alembic check` 0 fark).
- [x] Access/Refresh JWT çifti, `POST /api/v1/auth/refresh` rotation + reuse detection (aile iptali), `GET /api/v1/auth/sessions`.
- [x] `require_roles` / `require_admin` RBAC koruması ve `/api/v1/admin/users`, `/role`, `/status` uç noktaları (`41/41 pytest PASSED`).

### Aşama 2.4 — Rate Limiting, Brute-Force Koruması, IDOR, CORS ve Üretim Sertleştirmesi *(SIRADAKİ)*
**Planlanan Branch:** `feature/stage-2-security-hardening`
- Rate limiting ve brute-force giriş/hesap kilitleme koruması.
- IDOR/BOLA çoklu kaynak sahiplik kontrolleri, güvenlik HTTP başlıkları ve gelişmiş CORS sertleştirmesi.
- Üretimde boş/zayıf `ADMIN_PASSWORD` ile başlama engeli ve hassas işlemler için yapısal audit logging.

### Aşama 2.5 — Aşama 2 Güvenlik Denetimi, Entegrasyon ve Kararlı Sürüm Checkpoint'i
- Tüm Aşama 2 (2.1–2.4) güvenlik ve regresyon testlerinin kapsamlı doğrulaması, `develop` entegrasyonu ve doğrulanmış sürüm etiketi.

---

## Sonraki Aşamalar (Aşama 3+)
- **İlan API'si, Dağıtık Kilit ve P94 Kalkanı:** `pg_try_advisory_lock`, eski Telegram/SMTP izolasyonu, `/api/v1/listings` (81 il, kurum, KPSS, taban puan, arama, sayfalama, delta sync), `DELETE /api/v1/devices/me` (KVKK) ve P94 regresyon kalkanı.
- **Firebase Cloud Messaging (FCM):** `firebase-admin`, `push_deliveries` claim-before-send UNIQUE koruması, çoklu worker çift bildirim testi.
- **Kamu Fırsat Android Uygulaması (Kotlin + Jetpack Compose + Room):** Offline-first Room, `/api/v1` Retrofit + JWT refresh interceptor, FCM push, Google Play bağımsız bilgilendirme feragatnamesi ve canlı bulut dağıtımı (`v2.0.0`).
