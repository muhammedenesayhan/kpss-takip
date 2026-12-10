# Kamu Fırsat `v2.0.0` — Canlı Bulut Dağıtım ve İşletim Rehberi (Runbook)

**Sürüm:** `v2.0.0-rc.1` (Release Candidate — Canlıya çıkış öncesi doğrulama kılavuzu)  
**Hedef Yığın:** PostgreSQL 16 + Python 3.12 FastAPI + Alembic (`0006`) + Opsiyonel Redis + Firebase Cloud Messaging (FCM v1) + GitHub Actions Günlük Tarama (`09.00 Europe/Istanbul`)

---

## 1. Ön Gereksinimler ve Üretim Güvenlik Kuralları

Üretim ortamı (`APP_ENV=production`) **fail-closed** çalışır; aşağıdaki değerlerden herhangi biri eksik veya zayıfsa API başlamaz:

| Ortam Değişkeni | Zorunluluk | Örnek / Üretim Kuralı |
| :--- | :--- | :--- |
| `APP_ENV` | Zorunlu | `production` |
| `DATABASE_URL` | Zorunlu | `postgresql+psycopg://<kullanici>:<parola>@<host>:5432/<veritabani>?sslmode=require` *(SQLite yasak)* |
| `JWT_SECRET_KEY` | Zorunlu | En az 32 karakter, yüksek entropili rastgele değer: `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `ADMIN_PASSWORD` | Zorunlu | En az 12 karakter, varsayılan/sözlük dışı güçlü parola |
| `AUTO_CREATE_TABLES` | Zorunlu | `false` *(şema yalnızca Alembic ile yönetilir)* |
| `ENABLE_LEGACY_NOTIFICATIONS` | Zorunlu | `false` *(eski Telegram/SMTP kapalı kalır)* |
| `RUN_SCHEDULER` | Önerilen | `false` *(web/API konteyneri stateless; tarama ayrı worker/GitHub Actions ile yürütülür)* |
| `API_DOCS_ENABLED` | Önerilen | `false` *(Swagger üretimde kapalı; yalnızca VPN/IP korumasıyla açılır)* |
| `CORS_ALLOWED_ORIGINS` | Opsiyonel | Mobil uygulama için boş bırakılabilir; web istemcisi varsa yalnızca açık `https://` alan adı (wildcard `*` yasak) |
| `TRUSTED_PROXIES` | Opsiyonel | Ters vekil / load balancer IP veya CIDR listesi (X-Forwarded-For spoofing koruması) |
| `ENABLE_FCM_NOTIFICATIONS` | Opsiyonel | Firebase bağlandığında `true`, öncesinde `false` |
| `FIREBASE_CREDENTIALS_JSON` | FCM açıksa | Firebase Service Account JSON içeriği (ham veya Base64) — **asla Git'e eklenmez** |
| `RATE_LIMIT_REDIS_URL` | Çoklu worker | `rediss://default:<parola>@<redis-host>:6379/0` *(tek worker'da boş bırakılabilir)* |

---

## 2. Adım Adım Canlı Bulut Kurulumu

### Adım 2.1 — Bulut PostgreSQL 16 Veritabanı Oluşturma
1. Render PostgreSQL, Railway PostgreSQL, Neon, Supabase veya yönetilen VPS PostgreSQL 16 örneğini **UTF-8** kodlaması ve **TLS (`sslmode=require`)** ile açın.
2. En az ayrıcalıklı uygulama veritabanı kullanıcısını oluşturun ve `DATABASE_URL` değerini güvenli kasa / bulut Secrets paneline kaydedin.

### Adım 2.2 — İlk Alembic Şema Kurulumu (`0001` &rarr; `0006`)
```bash
export APP_ENV=production
export DATABASE_URL="postgresql+psycopg://<USER>:<PASS>@<HOST>:5432/<DB>?sslmode=require"

# 1) Tüm migrasyonları uygula (0006_devices_and_push_deliveries)
alembic upgrade head

# 2) Şema ve ORM modellerinin 0 farkla eşleştiğini doğrula
alembic current
alembic check
```

### Adım 2.3 — Mevcut SQLite (`data/kpss.db`) Verisinin Kayıpsız Aktarımı ve Backfill
Eski `v1.0.0` veritabanındaki ilanları ve kaynak geçmişini PostgreSQL 16'ya idempotent aktarmak için:
```bash
# 1) SQLite -> PostgreSQL idempotent aktarım + satır sayısı & FK doğrulaması
python scripts/migrate_sqlite_to_pg.py --source data/kpss.db --target "$DATABASE_URL"

# 2) Mevcut listings kayıtları için yapısal filtre alanlarını (provinces_json, kpss_codes_json, min_score_numeric vb.) doldur
python scripts/backfill_listings_structured.py
```

### Adım 2.4 — Üretim Ön-Kontrol Betiği (`check_production_readiness.py`)
Sunucuyu canlı trafiğe açmadan önce tüm ortam değişkenlerini, güvenlik politikalarını, PostgreSQL bağlantısını ve Alembic head (`0006`) durumunu sıfır sır sızıntısıyla doğrulayın:
```bash
python scripts/check_production_readiness.py
```
Beklenen çıktı: **`SONUÇ: HAZIR (PASS)`** ve çıkış kodu **`0`**. Herhangi bir `FAIL` satırı varsa canlıya geçmeden düzeltin.

### Adım 2.5 — Web / API Dağıtımı (Render / Railway / VPS Docker)
- **Render:** Repodaki `render.yaml` dosyasını bağlayın; `sync: false` olarak işaretli tüm gizli ortam değişkenlerini Render Dashboard'dan girin. Sağlık ucu: `/health`.
- **Railway:** Repodaki `railway.toml` + `Dockerfile` ile dağıtın; üretim ortam değişkenlerini Railway Variables üzerinden tanımlayın.
- **VPS / Docker Compose:**
  ```bash
  cp .env.example .env
  # .env içinde APP_ENV=production, POSTGRES_PASSWORD, JWT_SECRET_KEY, ADMIN_PASSWORD doldurun
  docker compose up -d --build
  docker compose exec kpss-takip alembic upgrade head
  docker compose exec kpss-takip python scripts/check_production_readiness.py
  ```

### Adım 2.6 — Günlük 09.00 Tarama (GitHub Actions) ve Firebase FCM Kurulumu
1. GitHub deposu **Settings &rarr; Secrets and variables &rarr; Actions** altında şu gizli anahtarları tanımlayın:
   - `DATABASE_URL` *(zorunlu — canlı PostgreSQL 16 URL'si)*
   - `ENABLE_FCM_NOTIFICATIONS` *(opsiyonel: `"true"`)*
   - `FIREBASE_CREDENTIALS_JSON` *(opsiyonel: Firebase Console &rarr; Project Settings &rarr; Service Accounts &rarr; Generate new private key JSON içeriği)*
2. `.github/workflows/daily_scan.yml` iş akışını önce `workflow_dispatch` ile `mode=db_check`, ardından `mode=scan` olarak test edin.
   - `ENABLE_LEGACY_NOTIFICATIONS="false"` sabitlendiği için eski Telegram/SMTP kanalları asla çalışmaz.
   - PostgreSQL `pg_try_advisory_lock` eşzamanlı çift taramayı engeller; `push_deliveries` üzerindeki `UNIQUE` kısıtı ve claim-before-send çift push bildirimini engeller.

### Adım 2.7 — Otomatik Şifreli Yedekleme ve Geri Yükleme Tatbikatı
```bash
# 1) Günlük özel biçimli (custom format) pg_dump + SHA-256 + 14 gün saklama temizliği
python scripts/backup_pg.py --database-url "$DATABASE_URL" --output-dir backups --retention-days 14

# 2) Ayrı bir test veritabanında geri yükleme tatbikatı (canlı DB'ye DOKUNMADAN)
python scripts/restore_pg.py --backup-file backups/<dosya>.dump --target-url "$RESTORE_TEST_DATABASE_URL"
```

---

## 3. Canlıya Çıkış Sonrası Smoke Testleri

```bash
BASE="https://api.kamufirsat.app"

# 1) Sağlık kontrolleri
curl -fsS "$BASE/health"
curl -fsS "$BASE/api/v1/health"
curl -fsS "$BASE/api/v1/health/database"

# 2) Swagger'ın üretimde kapalı olduğunu doğrula (404 dönmeli)
curl -i "$BASE/docs"

# 3) Kamuya açık meta & ilan uçları
curl -fsS "$BASE/api/v1/meta"
curl -fsS "$BASE/api/v1/listings?tab=active&limit=5"

# 4) Google Play zorunlu yasal HTML sayfaları (200 OK + güvenlik başlıkları)
curl -fsSI "$BASE/legal/privacy"
curl -fsSI "$BASE/legal/kvkk"
curl -fsSI "$BASE/legal/delete-account"
```

---

## 4. Geri Alma (Rollback) Planı

- Önceki uygulama sürümüne dönmek için: `git checkout v2.0.0-beta.1` (veya eski `v1.0.0` tabanı için `git checkout v1.0.0`).
- Veritabanı şema geri alımı gerekirse önce `scripts/backup_pg.py` ile anlık yedek alın, ardından yalnızca gerekli revizyona `alembic downgrade <rev>` uygulayın.
