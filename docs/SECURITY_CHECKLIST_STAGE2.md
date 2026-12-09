# Aşama 2 Güvenlik ve Veri Bütünlüğü Denetim Kontrol Listesi

**Denetim Tarihi:** 09.12.2026 (`Europe/Istanbul`)  
**Kapsam:** Aşama 1 (PostgreSQL + Alembic + Yedekleme) ve Aşama 2.1–2.5 (FastAPI + Argon2id + JWT/RBAC + Güvenlik Sertleştirmesi)  
**Checkpoint Etiketi:** `v2.0.0-alpha.2` (`develop` dalı) — `main` (`v1.0.0`) değiştirilmeden korunmaktadır.

---

## Durum Etiketleri
- **`VERIFIED`**: Kod, migrasyon ve otomatik testlerle (yerel SQLite + PostgreSQL 16 ve GitHub Actions CI) doğrulandı.
- **`KAPATILDI (MANUEL DOĞRULANDI)`**: Dış servis/hesap üzerinde kullanıcı tarafından manuel tamamlanıp bildirildi ve depo temizliği doğrulandı.
- **`OPEN (MANUEL)`**: Canlı bulut açılışında kullanıcının/operatörün dış ortamda tamamlaması gereken operasyonel adım.
- **`PLANNED (AŞAMA 3+)`**: Bilinçli olarak Aşama 2 kapsamı dışında bırakılan ve Aşama 3–5 yol haritasında planlanan güvenlik/ürün özelliği.

---

## 1. Sırlar, Tokenlar ve Depo Hijyeni

| # | Kontrol Maddesi | Öncelik | Durum | Kanıt / Açıklama |
| :--- | :--- | :--- | :--- | :--- |
| 1.1 | Eski paylaşılan Telegram bot token'ının iptali ve temizliği | **P0** | **`KAPATILDI (MANUEL DOĞRULANDI)`** | Eski bot token'ı `@BotFather` üzerinden iptal edildi, GitHub Secrets ve yerel `.env` dosyasından temizlendi; `git ls-files` sır taramasında `0` eşleşme doğrulandı. |
| 1.2 | `.env`, `*.db`, `*.dump`, `backups/`, Firebase/Android imzalama anahtarlarının Git'e girmemesi | **P0** | **`VERIFIED`** | `.gitignore`, `tests/test_database_stage1.py` ve `.github/workflows/ci.yml` gizli dosya adımı her push'ta `0` eşleşme ile doğrulanır. |
| 1.3 | Log ve audit kayıtlarında parola, Argon2 hash, JWT (`eyJ...`), `JWT_SECRET_KEY` ve `DATABASE_URL` maskeleme | **P0** | **`VERIFIED`** | `app/core/logging.py` (`SecretMaskingFilter`), `app/services/audit_service.py`, `tests/test_user_auth_stage2_2.py`, `tests/test_jwt_rbac_stage2_3.py`, `tests/test_security_hardening_stage2_4.py`, `tests/test_stage2_e2e_checkpoint.py`. |
| 1.4 | Eski Telegram ve SMTP bildirim kanallarının yeni akışta kapalı tutulması | **P1** | **`VERIFIED`** | Varsayılan akışlarda devre dışıdır; yeni mobil bildirim hattından tamamen ayrıştırılması Aşama 3'te tamamlanacaktır. |

---

## 2. Veritabanı, Migrasyon ve Veri Bütünlüğü (Aşama 1 & 2)

| # | Kontrol Maddesi | Öncelik | Durum | Kanıt / Açıklama |
| :--- | :--- | :--- | :--- | :--- |
| 2.1 | GitHub Actions SQLite cache bağımlılığının kaldırılması (`daily_scan.yml`) | **P0** | **`VERIFIED`** | `actions/cache` kaldırıldı; `daily_scan.yml` `DATABASE_URL` (PostgreSQL) olmadan başlamaz (`tests/test_database_stage1.py`). |
| 2.2 | `APP_ENV=production` iken eksik veya SQLite `DATABASE_URL` fail-closed engeli & `create_all()` kapalılığı | **P0** | **`VERIFIED`** | `app/config.py`, `app/db.py`, `tests/test_database_stage1.py`, `tests/test_stage2_e2e_checkpoint.py`. |
| 2.3 | Alembic `0001`–`0004` tam zincir (`upgrade head`, `alembic check` = 0 fark, `downgrade -1`, `downgrade base`, re-upgrade) | **P0** | **`VERIFIED`** | Hem SQLite hem PostgreSQL 16 üzerinde doğrulandı (`tests/test_stage2_e2e_checkpoint.py` + CI). Mevcut 5 tarama tablosu ve verileri korunur. |
| 2.4 | SQLite &rarr; PostgreSQL idempotent veri aktarım aracı ve `pg_dump`/`pg_restore` geri yükleme testi | **P0** | **`VERIFIED`** | `scripts/migrate_sqlite_to_pg.py`, `scripts/backup_pg.py`, `scripts/restore_pg.py` yerel PostgreSQL 16 (`540/540` satır) ve CI üzerinde doğrulandı. |
| 2.5 | Canlı bulut PostgreSQL sunucusunun kurulması ve ilk üretim veri aktarımı + otomatik yedekleme | **P0** | **`OPEN (MANUEL)`** | Bulut sağlayıcı (VPS / Railway / Render / Cloud SQL) seçilip `DATABASE_URL`, `JWT_SECRET_KEY`, `ADMIN_PASSWORD`, `CORS_ALLOWED_ORIGINS` ve `TRUSTED_PROXIES` tanımlandıktan sonra çalıştırılacak. |

---

## 3. Kimlik Doğrulama, JWT, RBAC ve API Sertleştirmesi (Aşama 2.1–2.5)

| # | Kontrol Maddesi | Öncelik | Durum | Kanıt / Açıklama |
| :--- | :--- | :--- | :--- | :--- |
| 3.1 | OWASP Argon2id parola hashleme, otomatik rehash, güçlü parola politikası ve dummy timing koruması | **P0** | **`VERIFIED`** | `app/core/security.py`, `app/services/auth_service.py`, `tests/test_user_auth_stage2_2.py`. |
| 3.2 | Mass-assignment koruması (`extra="forbid"`, sunucu atamalı `role="user"`, yanıtlarda `password_hash`/`token_hash` yok) | **P0** | **`VERIFIED`** | `app/schemas/*`, `tests/test_user_auth_stage2_2.py`, `tests/test_stage2_e2e_checkpoint.py` (OpenAPI denetimi dahil). |
| 3.3 | `PyJWT` access/refresh ayrımı, `alg="none"` reddi ve üretimde fail-closed `JWT_SECRET_KEY` (`>= 32` karakter) | **P0** | **`VERIFIED`** | `app/core/config.py`, `app/core/security.py`, `tests/test_jwt_rbac_stage2_3.py`, `tests/test_stage2_e2e_checkpoint.py`. |
| 3.4 | Refresh Token Rotation + Reuse Detection (tekrar kullanımda tüm oturum ailesi iptali) + veritabanında yalnızca SHA-256 `token_hash` | **P0** | **`VERIFIED`** | `app/services/auth_service.py`, `tests/test_jwt_rbac_stage2_3.py`, `tests/test_stage2_e2e_checkpoint.py`. |
| 3.5 | RBAC (`require_roles`, `require_admin`), pasife almada anında token iptali ve kendi rolünü düşürme/pasife alma engeli | **P0** | **`VERIFIED`** | `app/api/v1/dependencies.py`, `app/api/v1/endpoints/admin.py`, `tests/test_jwt_rbac_stage2_3.py`. |
| 3.6 | Üretimde P0 `ADMIN_PASSWORD` fail-closed koruması (hem başlangıçta hem `verify_admin` içinde) | **P0** | **`VERIFIED`** | `app/core/config.py`, `app/web/legacy_routes.py`, `tests/test_security_hardening_stage2_4.py`, `tests/test_stage2_e2e_checkpoint.py`. |
| 3.7 | Rate Limiting (`429`, `Retry-After`, `X-RateLimit-*`) + `TRUSTED_PROXIES` anti-spoofing + sağlık uçları muafiyeti | **P0** | **`VERIFIED`** | `app/core/rate_limit.py`, `app/main.py`, `tests/test_security_hardening_stage2_4.py`. |
| 3.8 | Brute-force hesap kilitleme (`failed_login_attempts`, `locked_until`, kilitliyken doğru parolayla bile `429`) | **P0** | **`VERIFIED`** | `app/services/auth_service.py`, `tests/test_security_hardening_stage2_4.py`, `tests/test_stage2_e2e_checkpoint.py`. |
| 3.9 | IDOR / BOLA sahiplik koruması (`ensure_resource_owner_or_admin`, `DELETE /api/v1/auth/sessions/{session_id}`, `GET /api/v1/admin/users/{user_id}`) | **P0** | **`VERIFIED`** | `app/api/v1/dependencies.py`, `app/services/auth_service.py`, `tests/test_security_hardening_stage2_4.py`, `tests/test_stage2_e2e_checkpoint.py`. |
| 3.10 | Üretim CORS sertleştirmesi (wildcard `*` ve geçersiz origin fail-closed), güvenlik başlıkları, `Cache-Control: no-store`, üretim HSTS ve Swagger default-off | **P0** | **`VERIFIED`** | `app/core/config.py`, `app/main.py`, `tests/test_security_hardening_stage2_4.py`, `tests/test_stage2_e2e_checkpoint.py`. |
| 3.11 | Kalıcı güvenlik denetim günlüğü (`security_audit_logs`) — 9 kritik olayın gizli verisiz kaydı | **P1** | **`VERIFIED`** | `app/models.py`, `app/services/audit_service.py`, `tests/test_security_hardening_stage2_4.py`, `tests/test_stage2_e2e_checkpoint.py`. |
| 3.12 | Eski SSR rotalarının OpenAPI şemasına sızmaması (`include_in_schema=False`) | **P1** | **`VERIFIED`** | `app/web/legacy_routes.py`, `tests/test_stage2_e2e_checkpoint.py`. |

---

## 4. Aşama 3+ için Planlanan Açık Maddeler

| # | Konu | Öncelik | Durum | Planlanan Aşama |
| :--- | :--- | :--- | :--- | :--- |
| 4.1 | Dağıtık tarama kilidi (`pg_try_advisory_lock`) — `threading.Lock` yerine çoklu worker koruması | **P0** | **`PLANNED (AŞAMA 3+)`** | **Aşama 3** |
| 4.2 | İlan filtreleme REST API'si (`/api/v1/listings`), çoklu KPSS alanları + P94 geriye dönük uyumluluk kalkanı | **P1** | **`PLANNED (AŞAMA 3+)`** | **Aşama 3** |
| 4.3 | Çoklu Uvicorn worker / konteyner için paylaşımlı **Redis `RateLimitStore`** adaptörü | **P1** | **`PLANNED (AŞAMA 3+)`** | **Aşama 3** (veya yatay ölçekleme öncesi) |
| 4.4 | `push_deliveries` tablosu (`UNIQUE(device_id, listing_id, event_type, event_key)`) + claim-before-send FCM bildirim hattı | **P0** | **`PLANNED (AŞAMA 3+)`** | **Aşama 4** |
| 4.5 | Şifre sıfırlama ve e-posta doğrulama (`is_verified`) akışı | **P1** | **`PLANNED (AŞAMA 3+)`** | **Aşama 3–4** |
| 4.6 | KVKK (`DELETE /api/v1/devices/me`, hesap silme ile cihaz token silme ayrımı, aydınlatma metni) ve Google Play *Government Apps* / *User Data* uyumu | **P1** | **`PLANNED (AŞAMA 3+)`** | **Aşama 3–5** (yayın öncesi güncel politika doğrulaması zorunlu) |
