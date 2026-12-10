# Aşama 4 Güvenlik, Veri Bütünlüğü ve Uyumluluk Denetim Kontrol Listesi

**Denetim Tarihi:** 10.12.2026 (`Europe/Istanbul`)  
**Kapsam:** Aşama 1–4 Tam Backend Altyapısı (PostgreSQL 16 + Alembic `0001`–`0006` + FastAPI + Argon2id + JWT/RBAC + Sertleştirme + Dağıtık Kilit + İlan/Favori/Tercih API + Redis Rate Limit + Cihaz/KVKK API + Atomik Claim-Before-Send FCM Motoru)  
**Checkpoint Etiketi:** `v2.0.0-alpha.4` (`develop` dalı) — `main` (`v1.0.0`) değiştirilmeden korunmaktadır.

---

## Durum Etiketleri
- **`VERIFIED`**: Kod, migrasyon ve otomatik testlerle (yerel SQLite + PostgreSQL 16 ve GitHub Actions CI) doğrulandı.
- **`KAPATILDI (MANUEL DOĞRULANDI)`**: Dış servis üzerinde kullanıcı tarafından tamamlandı ve depo temizliği doğrulandı.
- **`OPEN (MANUEL - CANLI DAĞITIM)`**: Canlı bulut açılışında operatör tarafından dış ortamda tamamlanması gereken adım.
- **`PLANNED (AŞAMA 5)`**: Android uygulaması ve canlı yayın aşamasında uygulanacak istemci/mağaza maddesi.

---

## 1. Sırlar, Tokenlar ve Bildirim Kanalı İzolasyonu

| # | Kontrol Maddesi | Öncelik | Durum | Kanıt / Açıklama |
| :--- | :--- | :--- | :--- | :--- |
| 1.1 | Eski paylaşılan Telegram bot token'ının iptali ve temizliği | **P0** | **`KAPATILDI (MANUEL DOĞRULANDI)`** | `@BotFather` üzerinden iptal edildi, GitHub Secrets ve yerel `.env` dosyasından temizlendi. |
| 1.2 | Eski Telegram ve SMTP bildirimlerinin yeni sistemden yapısal izolasyonu | **P0** | **`VERIFIED`** | `ENABLE_LEGACY_NOTIFICATIONS=false` (varsayılan) — pipeline, scheduler, CLI ve eski panelde 0 dış ağ çağrısı (`tests/test_distributed_lock_stage3_1.py`). |
| 1.3 | Firebase / FCM bildirimlerinin varsayılan kapalı ve güvenli yapılandırması | **P0** | **`VERIFIED`** | `ENABLE_FCM_NOTIFICATIONS=false`, `FIREBASE_CREDENTIALS_JSON` (`repr=False`), eksik bilgide çökmeden `fcm_disabled`/`fcm_not_configured` (`tests/test_fcm_push_engine_stage4_2.py`). |
| 1.4 | Log ve audit maskeleme (PostgreSQL/Redis parolaları, JWT, `JWT_SECRET_KEY`, Argon2 hash, `fcm_token`, PEM `private_key`, `private_key_id`, `client_email`, `FIREBASE_CREDENTIALS_JSON`) | **P0** | **`VERIFIED`** | `app/core/logging.py`, `app/services/audit_service.py`, Aşama 2–4 testleri. |
| 1.5 | Depo gizli dosya taraması (`.env`, `*.db`, `*.dump`, `*.sql`, `backups/`, Firebase JSON, `*.jks`, `*.keystore`, `*.pem`, `*.key`) | **P0** | **`VERIFIED`** | `.gitignore` + `git ls-files` sır taraması = **`0` eşleşme** (yerel + CI). |

---

## 2. Veritabanı, Alembic (`0001`–`0006`) ve Dağıtık Eşzamanlılık

| # | Kontrol Maddesi | Öncelik | Durum | Kanıt / Açıklama |
| :--- | :--- | :--- | :--- | :--- |
| 2.1 | GitHub Actions SQLite cache bağımlılığının kaldırılması ve üretimde PostgreSQL zorunluluğu (`create_all()` kapalı) | **P0** | **`VERIFIED`** | `.github/workflows/daily_scan.yml`, `app/config.py`, `app/db.py`, `tests/test_database_stage1.py`. |
| 2.2 | Alembic `0001`–`0006` tam zincir (`upgrade head` &rarr; `check` 0 fark &rarr; `downgrade -1` &rarr; `downgrade base` &rarr; `upgrade head` &rarr; `check` 0 fark) | **P0** | **`VERIFIED`** | Hem SQLite hem PostgreSQL 16 üzerinde doğrulandı (`tests/test_stage4_e2e_checkpoint.py` + CLI). |
| 2.3 | SQLite &rarr; PostgreSQL kayıpsız/idempotent veri aktarımı, yapısal backfill ve `pg_dump`/`pg_restore` testi | **P0** | **`VERIFIED`** | `scripts/migrate_sqlite_to_pg.py`, `scripts/backfill_listings_structured.py`, `scripts/backup_pg.py`, `scripts/restore_pg.py`. |
| 2.4 | PostgreSQL dağıtık tarama kilidi (`pg_try_advisory_lock` + SQLite fallback) | **P0** | **`VERIFIED`** | `app/core/locks.py`, gerçek çift bağlantılı PG16 testi (`tests/test_distributed_lock_stage3_1.py`). |
| 2.5 | `push_deliveries` çift bildirim engeli (`UNIQUE(dedup_key)` + `UNIQUE(device_id, listing_id, event_type, event_key)`) ve atomik `claim-before-send` | **P0** | **`VERIFIED`** | Hem `listing_id` dolu hem `listing_id=NULL` (`daily_digest`) için doğrulandı; gerçek 2-thread / 2-bağlantı PG16 eşzamanlı bariyer testi `0` çift bildirim (`tests/test_devices_and_kvkk_stage4_1.py`, `tests/test_fcm_push_engine_stage4_2.py`). |
| 2.6 | Geçersiz FCM token otomatik temizliği ve sınırlı üstel retry/backoff | **P1** | **`VERIFIED`** | `UNREGISTERED`/`INVALID_ARGUMENT`/`SENDER_ID_MISMATCH` &rarr; `is_active=False`, `fcm_token=None`, retry yok; geçici hatalarda `FCM_MAX_RETRIES` sınırlı üstel bekleme. |

---

## 3. Kimlik Doğrulama, Yetkilendirme, API Güvenliği ve P94 Kalkanı

| # | Kontrol Maddesi | Öncelik | Durum | Kanıt / Açıklama |
| :--- | :--- | :--- | :--- | :--- |
| 3.1 | OWASP Argon2id, dummy timing koruması, güçlü parola politikası ve `extra="forbid"` mass-assignment engeli | **P0** | **`VERIFIED`** | `app/core/security.py`, `app/schemas/*`, Aşama 2 testleri. |
| 3.2 | `PyJWT` access/refresh rotation + reuse detection + üretimde fail-closed `JWT_SECRET_KEY`, `ADMIN_PASSWORD`, CORS wildcard ve Swagger default-off | **P0** | **`VERIFIED`** | `app/core/config.py`, `app/services/auth_service.py`, `tests/test_stage2_e2e_checkpoint.py`. |
| 3.3 | RBAC (`require_admin`), IDOR/BOLA sahiplik koruması (`sessions`, `bookmarks`, `devices`, `admin/users`), brute-force kilitleme ve `security_audit_logs` | **P0** | **`VERIFIED`** | Aşama 2.3–2.4, 3.3 ve 4.1–4.3 testleri. |
| 3.4 | Sliding-window Rate Limiting (InMemory + opsiyonel atomik Lua `RedisSlidingWindowStore` + güvenli fallback, `TRUSTED_PROXIES`, `DELETE /users/me` sıkı `5/dk`) | **P1** | **`VERIFIED`** | `app/core/rate_limit.py`, `tests/test_stage3_e2e_checkpoint.py`, `tests/test_devices_and_kvkk_stage4_1.py`. |
| 3.5 | P94 + Lise geriye dönük uyumluluk kalkanı (saf P3/P93/A Grubu/2547 kesin dışlama, karma ilanda yalnızca lise kadrosu, KPSS şartsız lise dahil) | **P1** | **`VERIFIED`** | `app/classifier.py`, `tests/test_p94_shield_and_structured_stage3_2.py`, `tests/test_system.py`. |
| 3.6 | OpenAPI `/openapi.json` hijyeni (28 yol, sürüm `2.0.0-alpha.4`, sıfır legacy SSR, yanıtlarda sıfır `password_hash`/`token_hash`/`fcm_token`) | **P1** | **`VERIFIED`** | `tests/test_stage4_e2e_checkpoint.py`. |

---

## 4. KVKK, Google Play Uyumu ve Aşama 5 / Canlı Dağıtım Maddeleri

| # | Kontrol Maddesi | Öncelik | Durum | Açıklama / Hedef Aşama |
| :--- | :--- | :--- | :--- | :--- |
| 4.1 | KVKK cihaz/push silme (`DELETE /api/v1/devices/me`) ile kalıcı hesap silme (`DELETE /api/v1/users/me` + Argon2id + CASCADE) ayrımı ve PII'siz `account_deleted` audit | **P0** | **`VERIFIED`** | `app/services/device_service.py`, `app/services/user_service.py`, `tests/test_devices_and_kvkk_stage4_1.py`, `tests/test_stage4_e2e_checkpoint.py`. |
| 4.2 | KVKK veri envanteri, saklama politikası ve Google Play *Government Apps* / *Data Safety* uyum dokümantasyonu + API yanıtlarında `disclaimer` | **P1** | **`VERIFIED`** | `docs/KVKK_AND_PLAY_STORE_COMPLIANCE.md`, `app/schemas/listing.py`. |
| 4.3 | Canlı bulut PostgreSQL kurulumu, ilk SQLite&rarr;PG veri aktarımı + backfill, otomatik `pg_dump` yedeklemesi, canlı Redis (çoklu worker ise) ve üretim env tanımları | **P0** | **`OPEN (MANUEL - CANLI DAĞITIM)`** | Canlı sunucu seçildiğinde `DATABASE_URL`, `JWT_SECRET_KEY`, `ADMIN_PASSWORD`, `CORS_ALLOWED_ORIGINS`, `TRUSTED_PROXIES` tanımlanacak. |
| 4.4 | Firebase projesi oluşturma, `FIREBASE_CREDENTIALS_JSON` / `FILE` sunucu sırrı yükleme ve `ENABLE_FCM_NOTIFICATIONS=true` aktivasyonu | **P0** | **`OPEN (MANUEL - CANLI DAĞITIM)`** | Servis hesabı anahtarı yalnızca bulut secret yöneticisine yüklenecek (Git'e asla eklenmez). |
| 4.5 | Kamu Fırsat Android uygulaması (Kotlin + Jetpack Compose + Room + OkHttp single-flight refresh + FCM kanalları/deep link + HTTPS pinning/network security) | **P1** | **`PLANNED (AŞAMA 5)`** | Aşama 5 — Android istemci geliştirme ve debug/release derleme. |
| 4.6 | Harici web hesap silme/gizlilik URL'si, şifre sıfırlama/e-posta doğrulama değerlendirmesi ve yayın günü Google Play *Government Apps* & *User Data* politika son doğrulaması | **P1** | **`PLANNED (AŞAMA 5)`** | Aşama 5 — Google Play yayını öncesi zorunlu kontrol. |
