# Veritabanı Kurulumu ve Yapılandırma Rehberi (`DATABASE_SETUP.md`)

Bu doküman, **Kamu Fırsat / KPSS Takip** Python backend'inin yerel geliştirme ortamında (Windows ve Linux) ve üretim ortamında **PostgreSQL 16 + SQLAlchemy 2.0 + Alembic** ile kurulumunu anlatır.

---

## 1. Mimari İlke: Geliştirme vs. Üretim

| Ortam (`APP_ENV`) | Varsayılan Veritabanı | `DATABASE_URL` Eksik / SQLite Olursa | Şema Yönetimi |
| :--- | :--- | :--- | :--- |
| `development` / `test` | SQLite (`data/kpss.db`) veya yerel PostgreSQL | Yerel SQLite kullanılır (geliştirme kolaylığı) | Tercihen `alembic upgrade head` (`AUTO_CREATE_TABLES=true` yalnızca dev/test uyumluluğu içindir) |
| **`production`** | **Yalnızca PostgreSQL** | **Uygulama başlarken `DatabaseConfigurationError` ile durur (Fail-Closed)** — SQLite'a sessizce geri dönüş YAPILMAZ | **Yalnızca `alembic upgrade head`** (`Base.metadata.create_all()` kesinlikle kapalıdır) |

---

## 2. Python Bağımlılıkları (Windows + Linux)

`requirements.txt` dosyası Windows ve Linux için doğrudan uyumludur (`psycopg[binary]>=3.1` ve `alembic>=1.13` dahildir):

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Doğrulama:

```powershell
python -c "import psycopg, alembic, sqlalchemy; print(psycopg.__version__, alembic.__version__, sqlalchemy.__version__)"
```

---

## 3. Ortam Değişkenleri (`.env`)

`.env.example` dosyasını `.env` olarak kopyalayın. **`.env` dosyası `.gitignore` içindedir ve asla GitHub'a gönderilmez.**

```ini
# Çalışma modu: development | test | staging | production
APP_ENV=development

# PostgreSQL bağlantı adresi (önerilen sürücü: postgresql+psycopg)
# postgres:// ve postgresql:// önekleri otomatik olarak postgresql+psycopg:// biçimine dönüştürülür.
DATABASE_URL=postgresql+psycopg://kpss_user:GUCLU_PAROLA@127.0.0.1:5432/kpss_dev

# Bağlantı havuzu (Connection Pooling) ayarları
DB_POOL_SIZE=5
DB_MAX_OVERFLOW=10
DB_POOL_TIMEOUT=30
DB_POOL_RECYCLE=1800
DB_CONNECT_TIMEOUT=10
DB_ECHO=false

# Üretimde (APP_ENV=production) daima otomatik olarak false zorlanır:
AUTO_CREATE_TABLES=false

# Yedekleme ayarları
BACKUP_DIR=backups
# Windows'ta pg_dump / pg_restore PATH içinde değilse:
# PG_BIN_DIR=C:\Program Files\PostgreSQL\16\bin
```

> **Güvenlik:** Bağlantı bilgileri asla kaynak koda veya `alembic.ini` dosyasına yazılmaz. Hata ve log kayıtlarında parola `mask_database_url()` ile otomatik gizlenir.

---

## 4. PostgreSQL Kurulumu

### Seçenek A — Docker Compose (Önerilen Hızlı Kurulum)

```powershell
# .env içine POSTGRES_PASSWORD tanımlayın, ardından:
docker compose up -d postgres
```

### Seçenek B — Windows Yerel Kurulum

1. [PostgreSQL 16 Windows Installer](https://www.postgresql.org/download/windows/) ile kurulum yapın (veya kurulumsuz kullanıcı alanı ikilileriyle `initdb` + `postgres` çalıştırın).
2. UTF-8 kodlamalı veritabanlarını oluşturun:

```sql
CREATE DATABASE kpss_dev ENCODING 'UTF8' TEMPLATE template0;
CREATE DATABASE kpss_test ENCODING 'UTF8' TEMPLATE template0;
CREATE DATABASE kpss_restore_test ENCODING 'UTF8' TEMPLATE template0;
```

3. `pg_dump` ve `pg_restore` araçlarının bulunduğu klasörü `PATH` veya `.env` içindeki `PG_BIN_DIR` değişkenine ekleyin.

### Seçenek C — Yönetilen Bulut PostgreSQL (Üretim)

Railway PostgreSQL, Neon, Supabase PostgreSQL, Render PostgreSQL veya AWS RDS / Google Cloud SQL üzerinde oluşturduğunuz bağlantı dizesini yalnızca ortam değişkeni (`DATABASE_URL`) / GitHub Secret olarak tanımlayın. SSL zorunlu sağlayıcılarda URL sonuna `?sslmode=require` ekleyin.

---

## 5. Alembic Migrasyon Komutları

Alembic `alembic/env.py` üzerinden `DATABASE_URL` ortam değişkenini ve `app.db.Base.metadata` tanımlarını otomatik okur.

```powershell
# 1) Şemayı en güncel sürüme yükselt (0001_initial_baseline ve sonrası)
alembic upgrade head

# 2) Bir önceki migrasyon sürümüne geri dön
alembic downgrade -1

# 3) ORM modellerindeki değişiklikten yeni migrasyon dosyası üret
alembic revision --autogenerate -m "description"

# 4) Veritabanının mevcut migrasyon sürümünü gör
alembic current

# 5) Tüm migrasyon geçmişini listele
alembic history

# 6) Model ile canlı veritabanı şeması arasında fark olup olmadığını kontrol et
alembic check
```

> **Üretim Kuralı:** Üretimde yeni sürüm devreye alınırken uygulama başlamadan önce mutlaka `alembic upgrade head` çalıştırılır. `init_db()` üretim ortamında eksik tablo veya eksik `alembic_version` tespit ederse `Base.metadata.create_all()` çağırmadan güvenli şekilde hata verir.

---

## 6. Bağlantı ve Altyapı Testleri

```powershell
# Bağlantı doğrulaması (parola maskeli çıktı)
python -c "from app.db import check_db_connection; print(check_db_connection())"

# Tüm veritabanı, Alembic, aktarım, yedek/geri yükleme ve regresyon testleri
$env:TEST_POSTGRES_URL="postgresql+psycopg://postgres@127.0.0.1:5433/kpss_test"
$env:TEST_POSTGRES_RESTORE_URL="postgresql+psycopg://postgres@127.0.0.1:5433/kpss_restore_test"
python -m pytest -v
```
