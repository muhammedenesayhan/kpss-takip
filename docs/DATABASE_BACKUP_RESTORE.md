# PostgreSQL Yedekleme ve Geri Yükleme Rehberi (`DATABASE_BACKUP_RESTORE.md`)

Bu doküman, üretim ve geliştirme PostgreSQL veritabanlarının `pg_dump` ile güvenli biçimde yedeklenmesini, şifrelenerek saklanmasını ve `pg_restore` ile ayrı bir test veritabanına geri yüklenerek doğrulanmasını açıklar.

---

## 1. Yedek Alma (`scripts/backup_pg.py`)

Betik, `pg_dump --format=custom --compress=6 --no-owner --no-privileges` komutunu çalıştırır, parolayı yalnızca alt süreç `PGPASSWORD` ortam değişkenine geçirir (komut satırı geçmişinde görünmez), `.sha256` bütünlük dosyası üretir ve eski yedekleri saklama süresine göre temizler.

```powershell
# Günlük yedek alma (varsayılan saklama: 14 gün; önerilen: 14-30 gün)
python scripts/backup_pg.py `
  --pg-url $env:DATABASE_URL `
  --backup-dir backups `
  --retention-days 14
```

Başarısızlık durumunda:
- Yarım veya 0 baytlık `.dump` dosyası otomatik silinir.
- Standart hata (`stderr`) akışına parolası maskelenmiş JSON hata raporu (`{"ok": false, "error": "..."}`) yazılır ve çıkış kodu `1` döndürülür.

---

## 2. Ayrı Test Veritabanına Geri Yükleme ve Doğrulama (`scripts/restore_pg.py`)

> **Sürüm Eşleştirme Kuralı:** `pg_dump` ve `pg_restore` istemcisinin ana sürümü hedef PostgreSQL sunucu ana sürümüyle eşleşmelidir (ör. PostgreSQL 16 sunucusu için `postgresql-client-16` / `PG_BIN_DIR=/usr/lib/postgresql/16/bin`). PostgreSQL 17+ `pg_dump` ile üretilen dökümler `SET transaction_timeout = 0;` içerdiği için PostgreSQL 16 sunucusunda `--exit-on-error` ile geri yüklenirken hata verir.

> **Altın Kural:** Yedek doğrulama testlerini **asla canlı üretim veritabanı üzerinde yapmayın**. Daima `kpss_restore_test` gibi ayrı, izole bir test veritabanı kullanın.

```powershell
# 1) Boş test veritabanına güvenli geri yükleme (SHA-256 + tablo + satır + FK doğrulaması dahil)
python scripts/restore_pg.py backups/kpss_pg_kpss_dev_YYYYMMDD_HHMMSS.dump `
  --target-pg-url "postgresql+psycopg://postgres@127.0.0.1:5433/kpss_restore_test"

# 2) Daha önce doldurulmuş bir test veritabanının üzerine yazmak için açık onay bayrağı:
python scripts/restore_pg.py backups/kpss_pg_kpss_dev_YYYYMMDD_HHMMSS.dump `
  --target-pg-url "postgresql+psycopg://postgres@127.0.0.1:5433/kpss_restore_test" `
  --allow-overwrite `
  --expected-counts-json '{"listings":209,"processed_documents":268,"scan_runs":1,"source_status":61,"email_logs":1}'
```

Betik geri yükleme sonrasında şunları otomatik doğrular:
- `.sha256` dosya bütünlüğü
- 5 çekirdek tablonun (`listings`, `processed_documents`, `scan_runs`, `source_status`, `email_logs`) eksiksiz varlığı
- `alembic_version` sürümü (`0001_initial_baseline`)
- Tablo bazlı kayıt sayıları
- `listings.duplicate_of` foreign key yetim kayıt sayısı (`0`)

---

## 3. Günlük Otomatik Yedekleme Zamanlaması

### Linux VPS (`cron`)

```cron
# Her gün 03:30 (Europe/Istanbul) PostgreSQL yedeği al ve sonucu günlüğe yaz
30 3 * * * cd /opt/kpss-takip && set -a && . ./.env && set +a && /opt/kpss-takip/.venv/bin/python scripts/backup_pg.py --backup-dir /var/backups/kpss-takip --retention-days 30 >> /var/log/kpss-backup.log 2>&1
```

### Windows Görev Zamanlayıcı (PowerShell)

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -Command "Set-Location 'c:\Users\enes1\OneDrive\Desktop\kpss-takip'; python scripts/backup_pg.py --backup-dir backups --retention-days 14"
```

---

## 4. Saklama Süresi, Şifreleme ve Güvenlik Politikası

- **GitHub Koruması:** `backups/`, `*.dump`, `*.sql`, `*.sql.gz`, `*.sql.gpg`, `*.sql.age`, `*.bak` kuralları `.gitignore` içindedir; yedekler **asla** Git deposuna eklenmez.
- **Saklama Süresi:** Önerilen yerel/bulut saklama süresi **14–30 gün** (`--retention-days 14` ile `30` arası). Ayda bir kez geri yükleme tatbikatı ayrı test veritabanında tekrarlanmalıdır.
- **Şifreli Saklama (At-Rest Encryption):** Yedek dosyalarını dış nesne depolamaya (S3, Cloudflare R2, Backblaze B2, Google Cloud Storage) göndermeden önce mutlaka şifreleyin:
  - **`age` ile modern şifreleme (önerilen):**
    ```bash
    age -r age1<genel_anahtariniz> -o backup.dump.age backups/kpss_pg_20261209.dump
    # Geri açma:
    age -d -i ~/.config/age/kpss-backup.key -o restore.dump backup.dump.age
    ```
  - **veya `gpg` ile simetrik/asimetrik şifreleme:**
    ```bash
    gpg --batch --yes --cipher-algo AES256 --symmetric --output backup.dump.gpg backups/kpss_pg_20261209.dump
    ```
- **Anahtar Ayrımı:** Şifreleme anahtarlarını veritabanı sunucusundan ve GitHub deposundan **ayrı** bir parola yöneticisinde saklayın.
- **Erişim İzni (Linux):** Yedek klasörüne `chmod 700 /var/backups/kpss-takip` ve yedek dosyalarına `chmod 600` uygulayın.
