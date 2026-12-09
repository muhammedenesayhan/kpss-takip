# Kamu Fırsat / KPSS Ortaöğretim Kamu İlanları Takip Sistemi

Türkiye'nin **81 ilinde** yayımlanan kamu personeli, sözleşmeli personel (4/B), memur, sürekli işçi (4/D) ve geçici işçi alım ilanlarını resmî kaynaklardan otomatik tarayan; **lise / ortaöğretim mezunlarının** başvurabileceği (**KPSS P94 — taban puan sınırı olmaksızın** ve **KPSS şartı aranmayan**) kadroları ayıklayan modüler Python + FastAPI + PostgreSQL + Alembic backend sistemi.

> **Sürüm & Mimari Durumu:** Proje, mevcut çalışan `v1.0.0` Python tabanını koruyarak üretim sınıfı **PostgreSQL + Alembic + Yedekleme** altyapısına (Aşama 1) yükseltilmiştir. İlerleyen aşamalarda `/api/v1` mobil API, Firebase Cloud Messaging (FCM) ve Kotlin + Jetpack Compose Android uygulaması eklenecektir.

---

## 1. Proje Yapısı

```text
kpss-takip/
├── alembic.ini                      # Alembic yapılandırması (URL hardcoded değildir)
├── alembic/
│   ├── env.py                       # DATABASE_URL + app.db.Base.metadata bağlantısı
│   └── versions/
│       └── 0001_initial_baseline.py # 5 çekirdek tablo + indeksler + self-FK baseline
├── app/
│   ├── config.py                    # Ortam ayarları + APP_ENV=production fail-closed koruması
│   ├── db.py                        # SQLAlchemy 2.0 (PostgreSQL havuz + SQLite dev/test)
│   ├── models.py                    # Listing, ProcessedDocument, ScanRun, SourceStatus, EmailLog
│   ├── schemas.py                   # Standart RawListing / RawPosition modelleri
│   ├── utils.py                     # Türkçe normalizasyon, 81 il, tarih, PDF, robots.txt HTTP istemcisi
│   ├── classifier.py                # KPSS P94 / Lise / KPSS'siz filtreleme ve P3/P93 dışlama
│   ├── dedup.py                     # Kaynak içi ve kaynaklar arası mükerrer ilan tekilleştirme
│   ├── pipeline.py                  # Tarama, doğrulama, iptal algılama orkestratörü
│   ├── scheduler.py                 # APScheduler (09.00 Europe/Istanbul)
│   ├── main.py                      # FastAPI web yönetim paneli + /healthz
│   ├── scrapers/                    # Kariyer Kapısı, İŞKUR, Resmî Gazete, ÖSYM, 55 kurum, keşif
│   └── templates/                   # Web yönetim paneli HTML şablonları
├── scripts/
│   ├── migrate_sqlite_to_pg.py      # SQLite -> PostgreSQL idempotent aktarım + doğrulama aracı
│   ├── backup_pg.py                 # pg_dump özel biçimli yedekleme + SHA-256 + saklama temizliği
│   └── restore_pg.py                # pg_restore ayrı veritabanına geri yükleme + bütünlük kontrolü
├── docs/
│   ├── DATABASE_SETUP.md            # Yerel/üretim PostgreSQL ve Alembic kurulum rehberi
│   ├── DATABASE_MIGRATION.md        # SQLite -> PostgreSQL veri aktarım ve doğrulama rehberi
│   ├── DATABASE_BACKUP_RESTORE.md   # Yedekleme, şifreleme, saklama (14-30 gün) ve geri yükleme
│   └── GITHUB_WORKFLOW.md           # Branch düzeni, commit kuralları, CI ve Secrets politikası
├── .github/workflows/
│   ├── ci.yml                       # İzole PostgreSQL 16 servisi ile otomatik test iş akışı
│   └── daily_scan.yml               # Günlük 09.00 TR taraması (PostgreSQL zorunlu, SQLite cache yok)
├── tests/
│   ├── test_system.py               # Sınıflandırma, tekilleştirme ve web paneli regresyon testleri
│   └── test_database_stage1.py      # PostgreSQL, Alembic, aktarım, FK, UTF-8 ve yedek/geri yükleme testleri
├── config/                          # settings.yaml ve 55 doğrulanmış resmî kurum listesi
├── Dockerfile & docker-compose.yml  # PostgreSQL 16 + uygulama konteyner dağıtımı
├── .env.example                     # Gizli yapılandırma şablonu (gerçek .env Git'e eklenmez)
└── cli.py                           # Komut satırı yönetim aracı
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
BACKUP_DIR=backups
ADMIN_USERNAME=admin
ADMIN_PASSWORD=guclu-bir-sifre
RUN_SCHEDULER=false
CATCH_UP_MISSED_RUN=false
```

> **Üretim Davranışı (`APP_ENV=production`):**
> - `DATABASE_URL` eksikse veya `sqlite://...` gösteriyorsa uygulama **başlamadan `DatabaseConfigurationError` ile durur**; SQLite'a sessizce geri dönüş yapılmaz.
> - Üretimde `Base.metadata.create_all()` kapalıdır; tüm şema güncellemeleri yalnızca **Alembic** ile yapılır.

Ayrıntılı PostgreSQL kurulumu (Docker Compose, Windows yerel kurulum ve bulut PostgreSQL) için: [docs/DATABASE_SETUP.md](docs/DATABASE_SETUP.md)

---

## 3. Alembic Veritabanı Migrasyon Komutları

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

Ek olarak model ve veritabanı arasında şema farkı olmadığını doğrulamak için `alembic check` kullanılabilir.

---

## 4. SQLite → PostgreSQL Veri Aktarımı

Mevcut `data/kpss.db` verilerini kaynak dosyaya dokunmadan PostgreSQL'e aktarmak ve ön/son bütünlüğü doğrulamak için:

```powershell
# 1) Hedef PostgreSQL şemasını oluştur
alembic upgrade head

# 2) İdempotent veri aktarımını ve doğrulamayı çalıştır (önce backups/ altına SHA-256 yedek alır)
python scripts/migrate_sqlite_to_pg.py --sqlite data/kpss.db --pg-url $env:DATABASE_URL --backup-dir backups

# 3) Yalnızca salt okunur doğrulama karşılaştırması yap
python scripts/migrate_sqlite_to_pg.py --sqlite data/kpss.db --pg-url $env:DATABASE_URL --verify-only
```

Ayrıntılı tablo karşılaştırması ve geri dönüş adımları için: [docs/DATABASE_MIGRATION.md](docs/DATABASE_MIGRATION.md)

---

## 5. PostgreSQL Yedekleme ve Geri Yükleme

```powershell
# Günlük özel biçimli (.dump) + SHA-256 yedek alma (14-30 gün saklama önerilir)
python scripts/backup_pg.py --pg-url $env:DATABASE_URL --backup-dir backups --retention-days 14

# Yedekten ayrı bir test veritabanına geri yükleme ve bütünlük doğrulaması
python scripts/restore_pg.py backups/<yedek_dosyasi>.dump --target-pg-url "postgresql+psycopg://kullanici:parola@127.0.0.1:5432/kpss_restore_test"
```

> **Güvenlik:** Yedek dosyaları (`backups/`, `*.dump`, `*.sql`) `.gitignore` ile engellenmiştir ve asla GitHub'a gönderilmez. Şifreli saklama (`age` / `gpg`) ve zamanlanmış günlük yedek kurulumu için: [docs/DATABASE_BACKUP_RESTORE.md](docs/DATABASE_BACKUP_RESTORE.md)

---

## 6. Test Komutları

```powershell
# Tüm testler (SQLite + PostgreSQL + Alembic + Migrasyon + İdempotency + FK + UTF-8 + Yedek/Geri Yükleme + Eski Sistem Testleri)
$env:TEST_POSTGRES_URL="postgresql+psycopg://postgres@127.0.0.1:5433/kpss_test"
$env:TEST_POSTGRES_RESTORE_URL="postgresql+psycopg://postgres@127.0.0.1:5433/kpss_restore_test"
python -m pytest -v

# Yalnızca çekirdek sınıflandırma/tekilleştirme/panel regresyon testleri
python -m pytest tests/test_system.py -v
```

---

## 7. Git Branch Düzeni ve Güvenlik Kuralları

- **`main`**: Kararlı ve test edilmiş sürümler (`v1.0.0` korunmaktadır). Doğrudan `main` üzerinde geliştirme yapılmaz.
- **`develop`**: Özelliklerin entegrasyon dalı.
- **`feature/*`**: Her aşama ayrı özellik dalında geliştirilir (ör. `feature/stage-1-database-infrastructure`).
- `.env`, API anahtarları, Firebase servis hesapları, Android imzalama anahtarları ve veritabanı yedekleri asla GitHub'a gönderilmez.
- GitHub Actions `daily_scan.yml` içinde SQLite cache kaldırılmıştır; üretim taraması yalnızca `secrets.DATABASE_URL` ile tanımlı PostgreSQL bağlantısıyla çalışır.

Detaylı Git/CI kuralları için: [docs/GITHUB_WORKFLOW.md](docs/GITHUB_WORKFLOW.md)

---

## 8. İlgili Proje Belgeleri

- [PROJECT_STATUS.md](PROJECT_STATUS.md) — Güncel proje durumu, doğrulanmış kayıt sayıları ve güvenlik risk takibi
- [NEXT_STEPS.md](NEXT_STEPS.md) — Aşamalı geliştirme yol haritası
- [ARCHITECTURE.md](ARCHITECTURE.md) — Hedef Kamu Fırsat Android + FastAPI + PostgreSQL + FCM mimarisi
- [CHANGELOG.md](CHANGELOG.md) — Sürüm geçmişi ve geri alma (rollback) kayıtları
