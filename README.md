# Kamu Fırsat / KPSS Ortaöğretim Kamu İlanları Takip Sistemi

Türkiye'nin **81 ilinde** yayımlanan kamu personeli, sözleşmeli personel (4/B), memur, sürekli işçi (4/D) ve geçici işçi alım ilanlarını resmî kaynaklardan otomatik tarayan; **lise / ortaöğretim mezunlarının** başvurabileceği (**KPSS P94 — taban puan sınırı olmaksızın** ve **KPSS şartı aranmayan**) kadroları ayıklayan modüler Python + FastAPI + PostgreSQL + Alembic backend sistemi.

> **Sürüm & Mimari Durumu:** Mevcut çalışan `v1.0.0` Python tarama ve sınıflandırma tabanı (`main`) dokunulmadan korunarak; **Aşama 1–5.4** (`develop@v2.0.0-rc.1`) üzerine **Aşama 5.5** (Parola Sıfırlama + E-posta Doğrulama, Alembic `0007`, Infinite Scroll, Adaptive İkon, Splash Screen), **Aşama 5.6** (`DESIGN.md` Tasarım Sistemi, Kurum Odaklı Ana Sayfa ve Kurum Detay Ekranı), **Aşama 5.7** (Onboarding, `Bana Uygun` Filtre, Paylaş/Takvim, Shimmer, Hatalı İlan Bildirimi `0008` & Scraper Sağlık CLI) ve **Aşama 5.8** (`DESIGN.md` v3.0 Benchmark, Çevrimdışı `Plus Jakarta Sans` + `Inter` Yazı Tipleri, 4 Canlı Renk Paleti & Gerçek AMOLED Saf Siyah Modu) **`feature/stage-5-design-language-oled`** dalında doğrulanmıştır (**117/117** Python testi, **46/46** Android JVM testi, Python CI & Android CI yeşil). Final `v2.0.0` (`main`) yayını canlı bulut PostgreSQL + Firebase kurulumu ve açık kullanıcı onayı sonrası yapılacaktır.

---

## 1. Proje Yapısı

```text
kpss-takip/
├── DESIGN.md                        # Kamu Fırsat Tasarım Sistemi v3.0 (awesome-design-md/InspoAI/Figma benchmark, 4 mod & 4 palet)
├── alembic.ini                      # Alembic yapılandırması (URL hardcoded değildir)
├── android/                         # Native Android uygulaması (Kotlin + Compose Material 3 + Room + FCM + WorkManager)
│   ├── README.md                    # Android kurulum, Firebase, ADB deep link, birim test ve APK derleme talimatları
│   ├── gradle/libs.versions.toml    # Merkezi bağımlılık kataloğu (AGP 8.7.3, Kotlin 2.0.21, Compose, Room, FCM, WorkManager)
│   └── app/src/                     # core/ (security, network, push, sync, navigation, util), data/, ui/, test/
├── alembic/
│   ├── env.py                        # DATABASE_URL + app.db.Base.metadata bağlantısı
│   └── versions/
│       ├── 0001_initial_baseline.py             # 5 çekirdek tablo + indeksler + self-FK baseline
│       ├── 0002_add_users_and_sessions.py       # users + user_sessions (UUID, FK CASCADE, SHA-256 token_hash)
│       ├── 0003_jwt_refresh_tokens_and_rbac.py  # jti, family_id, replaced_by_jti, revoked_reason
│       ├── 0004_security_hardening_and_audit_logs.py # failed_login_attempts, locked_until, security_audit_logs
│       ├── 0005_listings_structured_and_bookmarks.py # listings yapısal alanları, user_bookmarks, user_preferences
│       ├── 0006_devices_and_push_deliveries.py # Android cihazları (devices) ve UNIQUE push_deliveries tablosu
│       ├── 0007_add_auth_action_tokens.py       # Tek kullanımlık SHA-256 parola sıfırlama ve e-posta doğrulama tokenları
│       └── 0008_add_listing_reports.py          # Kullanıcı hatalı ilan bildirimleri (listing_reports, SHA-256 ip_hash)
├── app/
│   ├── main.py                       # FastAPI uygulama fabrikası (create_app), rate limit, güvenlik başlıkları, /api/v1
│   ├── core/
│   │   ├── config.py                 # Merkezi API & fail-closed JWT/ADMIN_PASSWORD/CORS + rate limit yapılandırması
│   │   ├── database.py               # FastAPI Depends(get_db / get_db_engine) köprüsü (app.db üzerine)
│   │   ├── exceptions.py             # Merkezi hata sınıfları (400/401/403/404/409/429/503) ve güvenli JSON yakalayıcılar
│   │   ├── locks.py                  # PostgreSQL pg_try_advisory_lock dağıtık tarama kilidi + SQLite fallback
│   │   ├── logging.py                # Merkezi loglama, request_id korelasyonu ve parola/JWT/Argon2/secret maskeleme
│   │   ├── rate_limit.py             # Thread-safe sliding-window rate limiter (InMemory + opsiyonel Redis Lua + fallback)
│   │   └── security.py               # OWASP Argon2id + PyJWT access/refresh üretimi & katı doğrulama
│   ├── api/
│   │   └── v1/
│   │       ├── dependencies.py       # Bearer JWT oturumu + require_roles / require_admin + ensure_resource_owner_or_admin
│   │       ├── router.py             # /api/v1 ana yönlendiricisi
│   │       └── endpoints/
│   │           ├── health.py         # GET /api/v1/health, GET /api/v1/health/database
│   │           ├── auth.py           # POST /register, /login, /refresh, /logout, /logout-all; GET/DELETE /sessions
│   │           ├── users.py          # GET/PATCH /api/v1/users/me, POST /api/v1/users/me/password
│   │           ├── admin.py          # GET/PATCH /api/v1/admin/users*, GET/PATCH /api/v1/admin/reports*
│   │           ├── listings.py       # GET /api/v1/listings, GET /api/v1/listings/{id}, POST /api/v1/listings/{id}/report
│   │           ├── institutions.py   # GET /api/v1/institutions, GET /api/v1/institutions/detail
│   │           ├── meta.py           # GET /api/v1/meta (81 il, kurumlar, sayaçlar, kaynak özeti)
│   │           ├── bookmarks.py      # GET/POST/PATCH/DELETE /api/v1/bookmarks* (JWT + IDOR korumalı)
│   │           ├── preferences.py    # GET/PUT /api/v1/preferences (JWT + 81 il/KPSS/ZoneInfo doğrulamalı)
│   │           ├── devices.py        # POST /register, PUT /fcm-token, GET /, DELETE /me (JWT + IDOR + KVKK)
│   │           └── notifications.py  # GET /api/v1/notifications (sayfalanmış bildirim geçmişi, JWT)
│   ├── schemas/                      # scraping, common, health, auth, user, admin, listing, bookmark, preference, device, notification
│   ├── services/                     # health, auth, user, admin, audit, listing_enrichment, listing, bookmark, preference, device, notification
│   ├── repositories/                 # health, user, session, audit, listing, bookmark, preference, device, notification
│   ├── notifications/                # FCM v1 push motoru (fcm_client.py, matcher.py, fcm_service.py)
│   ├── web/
│   │   ├── legal_routes.py          # Google Play / KVKK yasal HTML sayfaları (/legal/privacy, /kvkk, /delete-account)
│   │   └── legacy_routes.py         # Mevcut SSR yönetim paneli rotaları (API'den ayrılmış, OpenAPI dışı)
│   ├── config.py                    # Aşama 1 ortam ayarları + APP_ENV=production fail-closed koruması
│   ├── db.py                        # Aşama 1 SQLAlchemy 2.0 (PostgreSQL havuz + SQLite dev/test)
│   ├── models.py                    # Listing, ProcessedDocument, ScanRun, SourceStatus, EmailLog
│   ├── classifier.py                # KPSS P94 / Lise / KPSS'siz filtreleme ve P3/P93 dışlama
│   ├── dedup.py                     # Kaynak içi ve kaynaklar arası mükerrer ilan tekilleştirme
│   ├── pipeline.py                  # Tarama, doğrulama, iptal algılama orkestratörü
│   ├── scheduler.py                 # APScheduler (09.00 Europe/Istanbul)
│   ├── scrapers/                    # Kariyer Kapısı, İŞKUR, Resmî Gazete, ÖSYM, 55 kurum, keşif
│   └── templates/                   # Web yönetim paneli HTML şablonları
├── scripts/
│   ├── check_production_readiness.py # Üretim ortam değişkeni, PostgreSQL ve Alembic head (0008) ön-kontrol aracı
│   ├── check_scrapers_health.py      # Canlı scraper (source_status & scan_runs) sağlık kontrolü CLI (--json, sıfır sır)
│   ├── migrate_sqlite_to_pg.py      # SQLite -> PostgreSQL idempotent aktarım + doğrulama aracı
│   ├── backfill_listings_structured.py # Mevcut listings kayıtları için idempotent yapısal alan backfill aracı
│   ├── backup_pg.py                 # pg_dump özel biçimli yedekleme + SHA-256 + saklama temizliği
│   └── restore_pg.py                # pg_restore ayrı veritabanına geri yükleme + bütünlük kontrolü
├── docs/
│   ├── PRODUCTION_DEPLOYMENT_RUNBOOK.md # Canlı bulut PostgreSQL, Docker/Render/Railway, Firebase ve yedekleme kılavuzu
│   ├── GOOGLE_PLAY_RELEASE_CHECKLIST.md # Android release imzalama (.aab) ve Play Console yayın kontrol listesi
│   ├── API_V1_REFERENCE.md          # Tüm 37 /api/v1/* ucu, ilan bildirimleri, kurum gruplama, parola sıfırlama, hata kodları ve Android JWT refresh akışı
│   ├── KVKK_AND_PLAY_STORE_COMPLIANCE.md # KVKK veri envanteri, silme politikası ve Google Play uyum rehberi
│   ├── SECURITY_CHECKLIST_STAGE4.md # Aşama 1-4 güvenlik, veri bütünlüğü, FCM ve KVKK denetim listesi
│   ├── SECURITY_CHECKLIST_STAGE2.md # Aşama 1-2.5 tarihsel güvenlik denetim kontrol listesi
│   ├── DATABASE_SETUP.md            # Yerel/üretim PostgreSQL ve Alembic kurulum rehberi
│   ├── DATABASE_MIGRATION.md        # SQLite -> PostgreSQL veri aktarım ve doğrulama rehberi
│   ├── DATABASE_BACKUP_RESTORE.md   # Yedekleme, şifreleme, saklama (14-30 gün) ve geri yükleme
│   └── GITHUB_WORKFLOW.md           # Branch düzeni, commit kuralları, CI ve Secrets politikası
├── .github/workflows/
│   ├── ci.yml                       # İzole PostgreSQL 16 servisi ile Python backend & Alembic CI iş akışı
│   ├── android-ci.yml               # Android gizli dosya kontrolü, :app:testDebugUnitTest ve :app:assembleDebug CI iş akışı
│   └── daily_scan.yml               # Günlük 09.00 TR taraması (PostgreSQL zorunlu, SQLite cache yok)
├── tests/
│   ├── test_system.py               # Mevcut sınıflandırma, tekilleştirme ve panel regresyon testleri
│   ├── test_database_stage1.py      # Aşama 1 PostgreSQL, Alembic, aktarım ve yedek/geri yükleme testleri
│   ├── test_distributed_lock_stage3_1.py # Aşama 3.1 PG16 advisory lock, SQLite fallback ve eski bildirim izolasyonu testleri
│   ├── test_p94_shield_and_structured_stage3_2.py # Aşama 3.2 Alembic 0005, backfill, UNIQUE/CASCADE ve P94 kalkanı testleri
│   ├── test_listings_bookmarks_preferences_stage3_3.py # Aşama 3.3 ilan filtreleme, meta, favoriler ve tercihler REST API testleri
│   ├── test_fastapi_core_stage2.py  # Aşama 2.1 FastAPI, sağlık uçları, sürümleme, Swagger ve hata testleri
│   ├── test_user_auth_stage2_2.py   # Aşama 2.2 kullanıcı kayıt, Argon2id, oturum, profil ve maskeleme testleri
│   ├── test_jwt_rbac_stage2_3.py    # Aşama 2.3 JWT access/refresh rotation, reuse detection ve RBAC admin testleri
│   ├── test_security_hardening_stage2_4.py # Aşama 2.4 rate limit, brute-force, IDOR, CORS, başlıklar, ADMIN_PASSWORD ve audit log testleri
│   ├── test_stage2_e2e_checkpoint.py       # Aşama 2.5 uçtan uca E2E, OpenAPI, fail-closed ve Alembic tam zincir testleri
│   ├── test_stage3_e2e_checkpoint.py       # Aşama 3.4 tam yaşam döngüsü E2E, paylaşımlı Redis rate limit ve Alembic 0001-0005 testleri
│   ├── test_devices_and_kvkk_stage4_1.py   # Aşama 4.1 Alembic 0006, UNIQUE push_deliveries, cihaz/IDOR ve KVKK silme testleri
│   ├── test_fcm_push_engine_stage4_2.py    # Aşama 4.2 FCM v1 push motoru, PG16 eşzamanlı claim-before-send, retry ve token temizliği testleri
│   ├── test_stage4_e2e_checkpoint.py       # Aşama 4.3 tam yaşam döngüsü E2E, Alembic 0001-0006 tam zincir ve OpenAPI testleri
│   ├── test_production_readiness_stage5_4.py # Aşama 5.4 üretim ön-kontrol, yasal sayfalar ve manifest testleri
│   ├── test_auth_recovery_stage5_5.py      # Aşama 5.5 Alembic 0007, parola sıfırlama & e-posta doğrulama testleri
│   ├── test_institutions_api_stage5_6.py   # Aşama 5.6 kurum gruplama & kurum detay API testleri
│   └── test_listing_reports_and_health_stage5_7.py # Aşama 5.7 Alembic 0008, ilan bildirimleri, admin moderasyon & scraper sağlık CLI testleri
├── config/                          # settings.yaml ve 55 doğrulanmış resmî kurum listesi
├── Dockerfile & docker-compose.yml  # PostgreSQL 16 + uygulama konteyner dağıtımı
├── .env.example                     # Gizli yapılandırma şablonu (gerçek .env Git'e eklenmez)
└── cli.py                           # Komut satırı yönetim aracı (geriye dönük uyumlu)
```

---

## 2. Yerel Kurulum (Windows & Linux)

### 2.1 Bağımlılıkları Kurma

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 2.2 Ortam Değişkenlerini Ayarlama (`.env`)

`.env.example` dosyasını `.env` adıyla kopyalayın (`.env` dosyası `.gitignore` içindedir ve asla GitHub'a yüklenmez):

```ini
APP_ENV=development
DATABASE_URL=postgresql+psycopg://postgres:PAROLA@127.0.0.1:5432/kpss_dev
DB_POOL_SIZE=5
DB_MAX_OVERFLOW=10
DB_POOL_TIMEOUT=30
DB_POOL_RECYCLE=1800

# FastAPI REST API ayarları
APP_NAME=Kamu Fırsat API (KPSS Ortaöğretim)
APP_VERSION=2.0.0-alpha.4
API_V1_PREFIX=/api/v1
API_DOCS_ENABLED=true
CORS_ALLOWED_ORIGINS=
RATE_LIMIT_REDIS_URL=
RATE_LIMIT_REDIS_PREFIX=kamu_firsat:rl
LOG_JSON=false
JWT_SECRET_KEY=
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=15
JWT_REFRESH_TOKEN_EXPIRE_DAYS=14
JWT_ISSUER=kamu-firsat-api
JWT_AUDIENCE=kamu-firsat-clients
SESSION_TTL_HOURS=168

BACKUP_DIR=backups
ADMIN_USERNAME=admin
ADMIN_PASSWORD=guclu-bir-sifre
RUN_SCHEDULER=false
CATCH_UP_MISSED_RUN=false
ENABLE_LEGACY_NOTIFICATIONS=false
ENABLE_FCM_NOTIFICATIONS=false
FIREBASE_CREDENTIALS_JSON=
FIREBASE_CREDENTIALS_FILE=
FCM_MAX_RETRIES=3
FCM_BATCH_SIZE=500
```

> **Üretim Davranışı (`APP_ENV=production`):**
> - `DATABASE_URL` eksikse veya `sqlite://...` gösteriyorsa uygulama **başlamadan `DatabaseConfigurationError` ile durur**; SQLite'a sessizce geri dönüş yapılmaz.
> - Üretimde `Base.metadata.create_all()` kapalıdır; tüm şema güncellemeleri yalnızca **Alembic** ile yapılır.

---

## 3. FastAPI Sunucusunu Çalıştırma ve Uç Noktalar

### 3.1 Geliştirme Sunucusu (Uvicorn)

```powershell
# Otomatik yenilemeli geliştirme modu
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# veya mevcut CLI ile (geriye dönük uyumlu)
python cli.py --serve --host 127.0.0.1 --port 8000
```

### 3.2 Üretim Sunucusu (Örnek)

```bash
# Önce Alembic migrasyonlarını uygula
alembic upgrade head

# Ardından API sunucusunu (zamanlayıcı ayrı worker'da olacak şekilde) başlat
APP_ENV=production RUN_SCHEDULER=false API_DOCS_ENABLED=false \
  uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2
```

### 3.3 Mevcut Çekirdek API Uç Noktaları

| Yöntem & Yol | Açıklama | Not |
| :--- | :--- | :--- |
| `GET /` | API'nin çalıştığını gösteren kök JSON yanıtı | Tarayıcı (`Accept: text/html`) isteklerinde mevcut yönetim panelini açar; panel `/dashboard` adresinde de erişilebilirdir |
| `GET /health` | Uygulama canlılık kontrolü (`status: "ok"`) | Gizli bilgi içermez |
| `GET /api/v1/health` | API v1 sürüm sağlık kontrolü | Tüm mobil uç noktalar `/api/v1/` altında sürümlenir |
| `GET /api/v1/health/database` | PostgreSQL / aktif veritabanı `SELECT 1` kontrolü | Sağlıklıysa `200`, erişilemiyorsa `503`; parola/URL/host asla döndürmez |
| `POST /api/v1/auth/register` | Yeni kullanıcı kaydı (`201 Created`) | E-posta normalize, Argon2id hash, tekrarlı e-posta `409`, `role="user"` sunucu atamalı |
| `POST /api/v1/auth/login` | Kullanıcı girişi (`200 OK`) | Argon2id doğrulama, JWT access (15 dk) + refresh (14 gün, DB'de SHA-256), pasif hesap `403` |
| `POST /api/v1/auth/refresh` | JWT token yenileme (`200 OK`) | Refresh token rotation + tekrar kullanımda (reuse detection) tüm oturum ailesi iptali (`401`) |
| `POST /api/v1/auth/logout` | Mevcut oturumdan çıkış (`200 OK`) | Mevcut oturum ailesini iptal eder (hem access hem refresh geçersizleşir) |
| `POST /api/v1/auth/logout-all` | Tüm oturumlardan çıkış (`200 OK`) | Kullanıcının tüm oturum ve refresh token ailelerini iptal eder |
| `GET /api/v1/auth/sessions` | Aktif oturumları listele (`200 OK`) | Cihaz/IP/tarih ve `is_current` özeti (`token_hash`/ham token döndürmez) |
| `DELETE /api/v1/auth/sessions/{session_id}` | Tekil oturumu sonlandır (`200 OK`) | IDOR korumalı; başka kullanıcının oturumu `403` ile reddedilir ve audit günlüğüne yazılır |
| `GET /api/v1/users/me` | Oturum açmış kullanıcı profili (`200 OK`) | `password_hash` hariç güvenli profil alanları |
| `PATCH /api/v1/users/me` | Güvenli profil güncelleme (`200 OK`) | Yalnızca `full_name`, `kpss_score_type`, `kpss_score`, `preferred_city` |
| `POST /api/v1/users/me/password` | Parola değiştirme (`200 OK`) | Mevcut parolayı doğrular, Argon2id ile günceller ve diğer tüm oturum ailelerini sonlandırır |
| `DELETE /api/v1/users/me` | KVKK kalıcı hesap silme (`200 OK`) | Argon2id doğrulama + sıkı `5/dk` hız sınırı; önce `account_deleted` audit, ardından tüm ilişkili veriler CASCADE silinir |
| `POST /api/v1/devices/register` | Android cihaz kaydı (`201`/`200`) | İdempotent kayıt/güncelleme, hesap değişiminde eski geçmiş temizliği, ham `fcm_token` döndürmez (`no-store`) |
| `PUT /api/v1/devices/fcm-token` | FCM token yenileme (`200 OK`) | IDOR korumalı; başka kullanıcıya ait cihazda `403` + `idor_denied` audit (`no-store`) |
| `GET /api/v1/devices` | Kayıtlı cihazlarım (`200 OK`) | Yalnızca maskeli önizleme (`has_fcm_token`, `fcm_token_preview`) |
| `DELETE /api/v1/devices/me` | KVKK cihaz & push silme (`200 OK`) | Tekil (`?device_install_id=...`) veya tüm cihaz & `push_deliveries` silinir; kullanıcı hesabı korunur |
| `GET /api/v1/notifications` | Bildirim geçmişim (`200 OK`) | Sayfalanmış kullanıcı bildirim geçmişi; ham token ve dahili hata detayı sızdırmaz (`no-store`) |
| `GET /api/v1/listings` | İlan listeleme ve filtreleme (`200 OK`) | Kamuya açık + opsiyonel Bearer (`is_bookmarked`); 8 sekme, 81 il, KPSS, puan, `q`, `updated_since` delta sync |
| `GET /api/v1/listings/{listing_id}` | İlan detayı (`200 OK` / `404`) | Tüm 18 alan, `positions[]`, resmî kaynak bildirimi, opsiyonel `include_raw_text=true` |
| `POST /api/v1/listings/{listing_id}/report` | Hatalı ilan bildirimi (`201 Created`) | Herkese açık + opsiyonel Bearer, sıkı `5/dk` hız sınırı, SHA-256 `ip_hash` (yanıtta dönmez) |
| `GET /api/v1/institutions` | Kurum bazlı özetler (`200 OK`) | Ana ilanları kurumlara göre gruplar (ilan/pozisyon/il özeti, sayfalama) |
| `GET /api/v1/institutions/detail` | Kurum detayı (`200 OK` / `404`) | Seçilen kurum için ayrı `positions[]`, `provinces[]` ve `listings[]` |
| `GET /api/v1/meta` | Uygulama meta verileri (`200 OK`) | 81 il, KPSS türleri, aktif kurumlar, sekme sayaçları, son tarama ve kaynak özeti |
| `GET/POST/PATCH/DELETE /api/v1/bookmarks*` | Kullanıcı favorileri (JWT + IDOR) | Kişisel favori ekleme (`201`/mükerrer `409`), not güncelleme, listeleme ve silme (`no-store`) |
| `GET/PUT /api/v1/preferences` | Filtre & bildirim tercihleri (JWT) | 81 il/`TÜRKİYE GENELİ`, KPSS, puan, bildirim bayrakları, özet saati ve IANA zaman dilimi (`no-store`) |
| `GET /api/v1/admin/users` | Kullanıcıları listele (`200 OK`, Admin) | RBAC `admin` zorunlu (`401`/`403`), sayfalanmış, `password_hash` hariç |
| `GET /api/v1/admin/users/{user_id}` | Tekil kullanıcı detayı (`200 OK`, Admin) | RBAC `admin` zorunlu (normal kullanıcı `403`), `password_hash` hariç |
| `PATCH /api/v1/admin/users/{user_id}/role` | Kullanıcı rolü güncelle (`200 OK`, Admin) | `user`/`admin`; yönetici kendi rolünü düşüremez (`400`) |
| `PATCH /api/v1/admin/users/{user_id}/status` | Hesap aktif/pasif (`200 OK`, Admin) | Pasife almada tüm oturum/token'lar anında iptal edilir; kendini pasife alamaz (`400`) |
| `GET /api/v1/admin/reports` | Hatalı ilan bildirimleri (`200 OK`, Admin) | RBAC `admin`, sayfalanmış, `status`/`reason` filtreli (`ip_hash`/IP hariç) |
| `PATCH /api/v1/admin/reports/{report_id}` | Bildirim durumu güncelle (`200 OK`, Admin) | `reviewed`/`resolved`/`dismissed` + `reviewed_at` + `listing_report_updated` audit |
| `GET /docs` | Swagger UI etkileşimli API dokümantasyonu | Geliştirmede açık; üretimde varsayılan kapalı |
| `GET /redoc` | ReDoc API dokümantasyonu | Geliştirmede açık; üretimde varsayılan kapalı |
| `GET /openapi.json` | OpenAPI 3.1 şeması | Geliştirmede açık; üretimde varsayılan kapalı |
| `GET /healthz` | Geriye dönük uyumlu Docker/Render sağlık ucu | OpenAPI şemasının dışında tutulur |

### 3.4 Üretim Ortamında Swagger Güvenlik Ayarları

- `APP_ENV=production` ayarlandığında `/docs`, `/redoc` ve `/openapi.json` **varsayılan olarak devre dışıdır** (`404` döner) ve API saldırı yüzeyini daraltır.
- Üretimde dokümantasyonu geçici olarak açmanız gerekirse ortam değişkeni olarak `API_DOCS_ENABLED=true` tanımlayabilirsiniz; bu durumda `/docs`, `/redoc` ve `/openapi.json` yollarını ters vekil (Nginx/Caddy/Cloudflare Access) üzerinden **VPN / IP kısıtlaması veya ek kimlik doğrulaması** arkasına almanız zorunludur.
- Tarayıcı erişimi gerekiyorsa `CORS_ALLOWED_ORIGINS` yalnızca güvenilir alan adlarıyla (ör. `https://panel.alanadiniz.com`) sınırlandırılmalıdır; wildcard (`*`) + credential kombinasyonu kullanılmaz.

---

## 4. Alembic Veritabanı Migrasyon Komutları

Alembic, hedef veritabanı adresini `DATABASE_URL` ortam değişkeninden okur (`alembic.ini` içine parola yazılmaz):

```powershell
# Şemayı en güncel sürüme yükselt (0001_initial_baseline ve sonrası)
alembic upgrade head

# Son migrasyonu bir adım geri al
alembic downgrade -1

# Model değişikliklerinden otomatik yeni migrasyon oluştur
alembic revision --autogenerate -m "description"

# Veritabanındaki mevcut migrasyon sürümünü göster
alembic current

# Tüm migrasyon geçmişini listele
alembic history
```

Ayrıntılar için: [docs/DATABASE_SETUP.md](docs/DATABASE_SETUP.md)

---

## 5. SQLite → PostgreSQL Veri Aktarımı ve Yedekleme

```powershell
# SQLite -> PostgreSQL idempotent aktarım ve doğrulama
python scripts/migrate_sqlite_to_pg.py --sqlite data/kpss.db --pg-url $env:DATABASE_URL --backup-dir backups

# Günlük özel biçimli (.dump) + SHA-256 yedek alma (14-30 gün saklama önerilir)
python scripts/backup_pg.py --pg-url $env:DATABASE_URL --backup-dir backups --retention-days 14

# Ayrı test veritabanına geri yükleme ve doğrulama
python scripts/restore_pg.py backups/<yedek_dosyasi>.dump --target-pg-url "postgresql+psycopg://kullanici:parola@127.0.0.1:5432/kpss_restore_test"
```

Detaylar için: [docs/DATABASE_MIGRATION.md](docs/DATABASE_MIGRATION.md) ve [docs/DATABASE_BACKUP_RESTORE.md](docs/DATABASE_BACKUP_RESTORE.md)

---

## 6. Test Komutları

> **Önemli:** Test ortamı **asla** üretim veritabanını kullanmamalıdır. Yalnızca izole test veritabanı (`TEST_POSTGRES_URL`, `TEST_POSTGRES_RESTORE_URL`) kullanın.

```powershell
# Tüm testler (Aşama 1 – Aşama 5.7 + Mevcut Regresyon Testleri — 117 test)
$env:APP_ENV="test"
$env:TEST_POSTGRES_URL="postgresql+psycopg://postgres@127.0.0.1:5433/kpss_test"
$env:TEST_POSTGRES_RESTORE_URL="postgresql+psycopg://postgres@127.0.0.1:5433/kpss_restore_test"
python -m pytest -v

# Sadece Aşama 5.7 ilan bildirimleri, Alembic 0008, scraper sağlık CLI ve 37-yol OpenAPI testleri
python -m pytest tests/test_listing_reports_and_health_stage5_7.py -v

# Canlı scraper sağlık kontrolü CLI (veritabanı URL/parola sızdırmaz)
python scripts/check_scrapers_health.py --max-age-hours 36 --max-fail-ratio 0.30
```

---

## 7. Git Branch Düzeni ve İlgili Belgeler

- **`main`**: Kararlı ve test edilmiş sürümler (`v1.0.0` korunmaktadır). Doğrudan geliştirme yapılmaz.
- **`develop`**: Doğrulanmış entegrasyon dalı (**`v2.0.0-alpha.4`** Aşama 4 checkpoint'i; önceki checkpoint'ler: `v2.0.0-alpha.3`, `v2.0.0-alpha.2`).
- **`feature/*`**: Her aşama ayrı özellik dalında yürütülür (`feature/stage-1-*`, `feature/stage-2-*`, `feature/stage-3-*`, `feature/stage-4-*`, `feature/stage-5-*`).
- Belgeler: [android/README.md](android/README.md) · [docs/API_V1_REFERENCE.md](docs/API_V1_REFERENCE.md) · [docs/KVKK_AND_PLAY_STORE_COMPLIANCE.md](docs/KVKK_AND_PLAY_STORE_COMPLIANCE.md) · [docs/SECURITY_CHECKLIST_STAGE4.md](docs/SECURITY_CHECKLIST_STAGE4.md) · [PROJECT_STATUS.md](PROJECT_STATUS.md) · [NEXT_STEPS.md](NEXT_STEPS.md) · [ARCHITECTURE.md](ARCHITECTURE.md) · [CHANGELOG.md](CHANGELOG.md) · [docs/GITHUB_WORKFLOW.md](docs/GITHUB_WORKFLOW.md)
