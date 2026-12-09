# PROJECT_STATUS.md — Kamu Fırsat (Güncel Proje Durumu)

**Son Güncelleme:** 09.12.2026 (`Europe/Istanbul`)  
**Proje:** Kamu Fırsat (Mevcut Python KPSS Takip Backend'i &rarr; Üretim PostgreSQL/FastAPI + Gelecek Android Uygulaması)  
**Aktif Aşama:** **Aşama 1 — GitHub + PostgreSQL + Alembic + Yedekleme Altyapısı (TAMAMLANDI — Kullanıcı Onayı Bekliyor)**

---

## 1. Git, Branch ve Sürüm Durumu

| Alan | Güncel Durum |
| :--- | :--- |
| **GitHub Deposu** | `muhammedenesayhan/kpss-takip` (`private`) |
| **Kararlı Sürüm (`main`)** | `main@b46ed727` — Git tag & GitHub Release: **`v1.0.0`** *(hiç değiştirilmeden korunuyor)* |
| **Entegrasyon Dalı (`develop`)** | `develop@b46ed727` (`origin/develop` oluşturuldu) |
| **Aktif Geliştirme Dalı** | `feature/stage-1-database-infrastructure` |
| **Yerel Araç Zinciri** | MinGit `2.56.1`, GitHub CLI (`gh`) `2.106.1`, Python `3.12.10`, SQLAlchemy `2.1.10`, `psycopg[binary] 3.3.10`, Alembic `1.20.1`, yerel test PostgreSQL `16.16` + `pg_dump`/`pg_restore 16.2` |
| **Gizli Dosya Koruması** | `.gitignore` sıkılaştırıldı (`.env*`, `backups/`, `*.dump`, `data/*.db*`, Firebase JSON, Android `.jks`/`.keystore`, `local.properties`); CI + `pytest` içinde otomatik `git check-ignore` / `git ls-files` kontrolü aktif |

---

## 2. Aşama 1 Kapsamında Tamamlanan Altyapı Bileşenleri

1. **PostgreSQL Üretim Altyapısı (`app/config.py`, `app/db.py`, `app/models.py`, `requirements.txt`):**
   - `psycopg[binary]>=3.1` Windows ve Linux üzerinde aktif edildi.
   - `APP_ENV=production` iken **fail-closed** politika eklendi: `DATABASE_URL` eksikse veya `sqlite://` gösteriyorsa uygulama başlamadan `DatabaseConfigurationError` fırlatır (SQLite'a sessiz geri dönüş yok).
   - PostgreSQL bağlantı havuzu (`pool_size`, `max_overflow`, `pool_timeout`, `pool_recycle`, `pool_pre_ping=True`, `connect_timeout`) yapılandırıldı; tüm log/hata mesajlarında `mask_database_url()` ile parola maskelenir.
   - Üretimde `Base.metadata.create_all()` devre dışı bırakıldı; `init_db()` yalnızca bağlantıyı ve `alembic_version` dahil şema hazır oluşunu doğrular.
   - `listings.duplicate_of` sütununa veritabanı düzeyinde self-referential foreign key (`fk_listings_duplicate_of_listings`, `ON DELETE SET NULL`) eklendi.
2. **Alembic Migrasyon Sistemi (`alembic.ini`, `alembic/env.py`, `alembic/versions/0001_initial_baseline.py`):**
   - `alembic.ini` içine kimlik bilgisi yazılmadı; URL çalışma anında ortam değişkeninden okunur.
   - İlk baseline migrasyonu **`0001_initial_baseline`** oluşturuldu (`upgrade()` ve tam `downgrade()` destekli).
   - Hem SQLite hem PostgreSQL 16 üzerinde `upgrade head` &rarr; `check` (`No new upgrade operations detected.`) &rarr; `downgrade -1` &rarr; `upgrade head` doğrulandı.
3. **SQLite &rarr; PostgreSQL İdempotent Aktarım ve Doğrulama Aracı (`scripts/migrate_sqlite_to_pg.py`):**
   - Kaynak SQLite'ı salt okunur (`mode=ro`) açar, öncesinde `backups/` içine SHA-256 doğrulamalı kopya alır.
   - ID'leri, PostgreSQL `SERIAL` sequence'lerini (`setval`), self-FK sırasını, tarih/saat/boolean/JSON/NULL/Türkçe UTF-8 verilerini korur.
   - Tekrarlı çalıştırmada `ON CONFLICT DO NOTHING RETURNING` ile 0 mükerrer kayıt oluşturur.
4. **PostgreSQL Yedekleme ve Geri Yükleme (`scripts/backup_pg.py`, `scripts/restore_pg.py`):**
   - `pg_dump --format=custom --compress=6` + `.sha256` bütünlük dosyası + 14–30 gün saklama politikası.
   - `pg_restore` ayrı test veritabanında (`kpss_restore_test`) canlı doğrulandı; dolu DB üzerine kazara yazma koruması (`--allow-overwrite`) eklendi.
5. **GitHub Actions Güvenlik ve Kalıcılık Güncellemesi (`.github/workflows/daily_scan.yml`, `.github/workflows/ci.yml`):**
   - `daily_scan.yml` içindeki `data/kpss.db` `actions/cache@v4` kullanımı tamamen kaldırıldı; `APP_ENV=production` ve `secrets.DATABASE_URL` ön doğrulaması + `alembic upgrade head` zorunlu kılındı; eski Telegram/SMTP secret bağlamaları kaldırıldı.
   - İzole `postgres:16` servis konteynerli `.github/workflows/ci.yml` eklendi.

---

## 3. Gerçek Veritabanı Kayıt Sayıları ve Canlı Aktarım Doğrulaması

Önceki teknik risk raporunda geçen tahmini sayılar doğrudan kaynak `data/kpss.db` (boyut: `2,113,536` bayt, SHA-256: `CBB07DB4EEE868D4DA8F3499E71D4A2C0BC4165B37EC2366363F2359894B49F9`) üzerinden doğrulanmış ve canlı PostgreSQL 16 (`kpss_dev`) ile yedekten geri yüklenen ayrı veritabanında (`kpss_restore_test`) bire bir teyit edilmiştir:

| Tablo | Kaynak SQLite (`data/kpss.db`) | Aktarılan PostgreSQL (`kpss_dev`) | Yedekten Geri Yüklenen (`kpss_restore_test`) | Durum |
| :--- | :---: | :---: | :---: | :--- |
| `listings` | **209** *(202 ana + 7 kopya)* | **209** | **209** | Tam Eşleşme (0 fark) |
| `processed_documents` | **268** | **268** | **268** | Tam Eşleşme (0 fark) |
| `scan_runs` | **1** | **1** | **1** | Tam Eşleşme (0 fark) |
| `source_status` | **61** *(59 `ok`, 1 `error`, 1 `blocked`)* | **61** | **61** | Tam Eşleşme (0 fark) |
| `email_logs` | **1** | **1** | **1** | Tam Eşleşme (0 fark) |
| **Toplam** | **540** | **540** | **540** | **`all_ok = True`** |

*`listings` ana kayıt (`duplicate_of IS NULL`, toplam `202`) kesin dağılımı (önceki rapordaki `99 ineligible` değeri `100` olarak düzeltildi):*
- `eligible`: **8** *(7 aktif, 1 süresi dolmuş)*
- `attention`: **18** *(17 aktif, 1 başvuru başlamadı)*
- `uncertain`: **76**
- `ineligible`: **100**
- Kopya kayıtlar (`duplicate_of IS NOT NULL`): **7** *(0 yetim kayıt)*

---

## 4. Test ve Doğrulama Özeti

- **`pytest -v` Sonucu:** **`20 / 20 PASSED`** (`0 failed`, `0 skipped`)
  - `tests/test_database_stage1.py`: **12/12 PASSED** (SQLite & PostgreSQL bağlantısı, pooling, parola maskeleme, üretim fail-closed & `create_all()` engeli, SQLite & PostgreSQL Alembic `upgrade`/`downgrade`/`re-upgrade`, SQLite&rarr;PG aktarım, tekrarlı aktarım idempotency, FK enforcement, UTF-8/JSON/Tarih/NULL bütünlüğü, kayıt bazlı hata raporu, `pg_dump` + ayrı DB `pg_restore`, `.gitignore` + workflow güvenlik kontrolü)
  - `tests/test_system.py`: **8/8 PASSED** (mevcut P94 sınıflandırma, P3/P93 dışlama, karma ilan, KPSS'siz, ihale/sonuç eleme, tekilleştirme ve FastAPI web paneli regresyon testleri)
- **Canlı İdempotency Testi:** `data/kpss.db` &rarr; `kpss_dev` ikinci çalıştırmada `inserted=0`, `skipped=540`, `verification.all_ok=true`.
- **Kaynak Koruma Doğrulaması:** `data/kpss.db` SHA-256 değeri aktarım öncesi ve sonrası bire bir aynı kaldı (`UNTOUCHED_MATCH=True`).

---

## 5. Kalan Güvenlik Riskleri ve Sonraki Aşamalarda Ele Alınacaklar

| Öncelik | Risk / Açık Madde | Durum | Planlanan Aksiyon |
| :--- | :--- | :--- | :--- |
| **P0 (MANUEL)** | **Geçmişte Paylaşılan Telegram Bot Token'ı** | Yerel `.env` ve dış Telegram hesabında hâlâ manuel iptal bekliyor | Kullanıcı `@BotFather` üzerinden `Revoke current token` yapmalı, yerel `.env` ve GitHub Actions Secrets içindeki `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` değerlerini silmelidir. *(Otomatik yapılamaz.)* |
| **P0 (MANUEL)** | **Üretim PostgreSQL Sağlayıcısı & `DATABASE_URL` Secret'ı** | Yerel PostgreSQL 16 ile doğrulandı; bulut üretim DB henüz bağlanmadı | Yönetilen PostgreSQL (Railway / Neon / Supabase / VPS) oluşturulup GitHub Repository Secret `DATABASE_URL` tanımlanmalıdır. |
| **P0 (Aşama 2)** | **Yönetim Paneli `ADMIN_PASSWORD` & API Kimlik Doğrulaması** | `app/main.py` içinde boş şifre bypass'ı ve JWT/rate limiting henüz Aşama 2 kapsamında | Aşama 2'de üretimde zorunlu `ADMIN_PASSWORD`, JWT access/refresh token, IDOR koruması, rate limiting ve maskeli audit log uygulanacak. |
| **P0 (Aşama 2)** | **Çoklu Worker Kilidi (`pg_advisory_lock`) & `push_deliveries`** | `pipeline.py` şu an tek proses `threading.Lock` kullanıyor | Aşama 2'de PostgreSQL advisory lock, ayrı worker süreci ve `push_deliveries` UNIQUE (claim-before-send) tablosu eklenecek. |
| **P1 (Aşama 2+)** | **Eski Bildirim Modüllerinin Tam İzolasyonu & P94 Geriye Dönük Uyumluluk** | Aşama 1'de `daily_scan.yml` içinden Telegram/SMTP çıkarıldı; modüller kodda korunuyor | Aşama 2'de eski Telegram/SMTP akışları yeni FCM mimarisinden tamamen izole edilecek, yapısal KPSS/il alanları ve P94 regresyon kalkanı eklenecek. |
| **P1 (Aşama 3+)** | **KVKK (`DELETE /api/v1/devices/me`) ve Google Play Uyumluluğu** | Dokümante edildi; API uç noktaları Aşama 3'te eklenecek | Bağımsız bilgilendirme feragatnamesi, cihaz/hesap silme ayrımı ve yayın öncesi güncel Google Play politika doğrulaması. |
