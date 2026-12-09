# NEXT_STEPS.md — Kamu Fırsat Aşamalı Geliştirme Yol Haritası

Her aşama **ayrı bir `feature/*` dalında** geliştirilir, tüm testleri geçmeden `develop` veya `main` ile birleştirilmez ve her doğrulanmış kararlı sürüm için geri alınabilir Git tag kaydı oluşturulur.

> **Önemli:** Her aşama sonunda kullanıcı onayı alınmadan bir sonraki aşamaya geçilmez.

---

## Aşama 0 & 0.5 — Mevcut Proje Analizi ve Teknik Güvenlik Denetimi *(TAMAMLANDI)*
- [x] `v1.0.0` kararlı taban etiketi (`main@b46ed727`) ve güvenlik risk raporu.

## Aşama 1 — GitHub + PostgreSQL + Alembic + Yedekleme Altyapısı *(TAMAMLANDI)*
**Branch:** `feature/stage-1-database-infrastructure` (`df8ac5a`, CI `#48300817879` yeşil)

---

## Aşama 2 — FastAPI Backend, Kimlik Doğrulama ve Güvenlik Katmanı (2.1–2.5 Alt Aşamaları)

### Aşama 2.1 — FastAPI Backend Temel Mimarisi *(TAMAMLANDI)*
**Branch:** `feature/stage-2-fastapi-core` (`3662829`, CI `#48324324741` yeşil)

### Aşama 2.2 — Kullanıcı Kayıt, Giriş, Çıkış ve Profil Sistemi (Argon2id) *(TAMAMLANDI)*
**Branch:** `feature/stage-2-user-auth` (`c701027`, CI `#48376182574` yeşil)

### Aşama 2.3 — JWT Access/Refresh Token Yönetimi ve RBAC *(TAMAMLANDI)*
**Branch:** `feature/stage-2-jwt-rbac` (`88ef311`, CI `#48378968344` yeşil)

### Aşama 2.4 — API Güvenliği, Rate Limiting, Brute-Force, IDOR/BOLA ve Üretim Sertleştirmesi *(TAMAMLANDI — Onay Bekliyor)*
**Branch:** `feature/stage-2-security-hardening`
- [x] `0004_security_hardening_and_audit_logs` migrasyonu (`users.failed_login_attempts`, `users.locked_until`, `security_audit_logs`; PostgreSQL `alembic_version` `VARCHAR(128)` genişletmesi; SQLite + PG 16 `alembic check` 0 fark).
- [x] Thread-safe sliding-window rate limiter (`429`, `Retry-After`, `X-RateLimit-*`, `TRUSTED_PROXIES` anti-spoofing, sağlık uçları muaf).
- [x] Brute-force hesap kilitleme (`LOGIN_MAX_FAILED_ATTEMPTS=5`, `LOGIN_LOCKOUT_MINUTES=15`, kilitliyken doğru parola reddi, süre sonu sıfırlama).
- [x] IDOR/BOLA sahiplik koruması (`ensure_resource_owner_or_admin`, `DELETE /api/v1/auth/sessions/{session_id}`, `GET /api/v1/admin/users/{user_id}`).
- [x] Üretimde P0 fail-closed `ADMIN_PASSWORD` & CORS wildcard engeli, HTTP güvenlik başlıkları (`nosniff`, `DENY`, `Referrer-Policy`, `Permissions-Policy`, `Cache-Control: no-store`, üretim HSTS) ve kalıcı `security_audit_logs` (`48/48 pytest PASSED`).

### Aşama 2.5 — Aşama 2 Kapanış Güvenlik Denetimi, API Dokümantasyonu ve Sürüm Checkpoint'i *(SIRADAKİ)*
**Planlanan Branch:** `feature/stage-2-release-verification` (veya onay sonrası `develop` entegrasyonu)
- Aşama 2.1–2.4 tümleşik güvenlik ve regresyon doğrulaması, kapsamlı API kullanım rehberi (`docs/API_GUIDE.md`), teknik borç temizliği ve doğrulanmış Aşama 2 sürüm checkpoint'i.

---

## Sonraki Aşamalar (Aşama 3+)
- **Aşama 3 — İlan Filtreleme REST API'si (`/api/v1/listings`), Dağıtık Kilit ve P94 Kalkanı:** `pg_try_advisory_lock`, eski Telegram/SMTP izolasyonu, yapısal ilan filtreleme sütunları + backfill, `/api/v1/listings`, `/api/v1/bookmarks/*`, `DELETE /api/v1/devices/me` (KVKK) ve P94 regresyon kalkanı.
- **Aşama 4 — Firebase Cloud Messaging (FCM):** `firebase-admin`, `push_deliveries` claim-before-send UNIQUE koruması, çoklu worker çift bildirim engelleme testleri.
- **Aşama 5 — Kamu Fırsat Android Uygulaması (Kotlin + Jetpack Compose + Room):** Offline-first Room, `/api/v1` Retrofit + JWT refresh interceptor, FCM push, Google Play bağımsız bilgilendirme feragatnamesi ve canlı bulut dağıtımı (`v2.0.0`).
