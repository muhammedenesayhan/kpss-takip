# SQLite → PostgreSQL Veri Aktarım Rehberi (`DATABASE_MIGRATION.md`)

Bu doküman, mevcut `data/kpss.db` SQLite veritabanındaki tüm kayıtların **sıfır veri kaybı**, **idempotent (tekrar çalıştırılabilir)** davranış ve **otomatik ön/son doğrulama** ile PostgreSQL'e aktarılmasını açıklar.

---

## 1. Aktarım Güvenlik Kuralları

`scripts/migrate_sqlite_to_pg.py` aracı şu kuralları zorunlu olarak uygular:

1. **Önce Değiştirilmeyen Yedek:** Aktarıma başlamadan önce kaynak `data/kpss.db` dosyasını `backups/<ad>_pre_migration_YYYYMMDD_HHMMSS.db` olarak kopyalar ve **SHA-256** özetini kaynakla bire bir doğrular.
2. **Salt Okunur Kaynak (`mode=ro`):** Kaynak SQLite dosyası yalnızca salt okunur URI (`file:...?mode=ro`) ile açılır; asla silinmez veya değiştirilmez.
3. **Tablo & FK Sırası:**
   - 5 tablo (`listings`, `processed_documents`, `scan_runs`, `source_status`, `email_logs`) güvenli sırada aktarılır.
   - `listings` tablosunda self-referential foreign key (`duplicate_of -> listings.id`) bütünlüğü için önce `duplicate_of IS NULL` (ana kayıtlar), ardından `duplicate_of IS NOT NULL` (kopya kayıtlar) topolojik sırayla aktarılır.
4. **Primary Key ve Sequence Korunması:** Mevcut tüm `id` değerleri bire bir korunur; aktarım sonunda PostgreSQL `SERIAL` sayaçları (`setval(pg_get_serial_sequence(...))`) `MAX(id)` değerine hizalanır.
5. **Tip ve UTF-8 Dönüşümü:** `DATE`, `DATETIME`, `BOOLEAN`, `JSON` (`positions_json`, `counts_json`), `NULL` alanları ve Türkçe UTF-8 karakterler (`İıĞğÜüŞşÖöÇç`) bozulmadan aktarılır.
6. **İdempotent Çalışma:** `INSERT ... ON CONFLICT DO NOTHING RETURNING <pk>` kullanılır; araç ikinci kez çalıştırıldığında **0 mükerrer kayıt** oluşur ve tüm mevcut kayıtlar `skipped` olarak raporlanır.
7. **Kayıt Bazlı Hata Raporu:** Herhangi bir satırda hata çıkarsa `MigrationRecordError` tam **tablo adını** ve **birincil anahtarı (`id`/`name`)** raporlayarak işlemi güvenli biçimde geri alır (`rollback`).

---

## 2. Adım Adım Çalıştırma

### Adım 1 — Hedef PostgreSQL Şemasını Hazırla

```powershell
$env:DATABASE_URL = "postgresql+psycopg://kullanici:parola@host:5432/hedef_db"
alembic upgrade head
alembic current
```

### Adım 2 — Veri Aktarımını ve Doğrulamayı Çalıştır

```powershell
python scripts/migrate_sqlite_to_pg.py `
  --sqlite data/kpss.db `
  --pg-url $env:DATABASE_URL `
  --backup-dir backups
```

### Adım 3 — Yapısal İlan Alanları İçin İdempotent Backfill (Aşama 3.2 / `0005+`)

Eski (`0001`–`0004`) SQLite kaynağından `0005_listings_structured_and_bookmarks` ve sonrası PostgreSQL hedefine yapılan aktarımlarda `scripts/migrate_sqlite_to_pg.py`, kaynakta henüz bulunmayan yeni `NOT NULL` yapısal sütunları (`provinces_json`, `kpss_codes_json`, `education_levels_json`, `has_special_conditions`) güvenli varsayılanlarla (`"[]"`, `false`) doldurur.

Aktarım doğrulandıktan sonra mevcut tüm ilanların yapısal filtre alanlarını (`provinces_json`, `kpss_codes_json`, `education_levels_json`, `min_score_numeric`, `has_special_conditions`, `updated_at`) doldurmak için idempotent backfill aracını çalıştırın:

```powershell
# Önce salt okunur önizleme (veritabanını değiştirmez)
python scripts/backfill_listings_structured.py --database-url $env:DATABASE_URL --dry-run

# Gerçek backfill (mevcut hiçbir kaydı silmez, eski sütunları değiştirmez; tekrar çalıştırılabilir)
python scripts/backfill_listings_structured.py --database-url $env:DATABASE_URL
```

### Adım 4 — Yalnızca Doğrulama (Salt Okunur Karşılaştırma)

```powershell
python scripts/migrate_sqlite_to_pg.py `
  --sqlite data/kpss.db `
  --pg-url $env:DATABASE_URL `
  --verify-only
```

---

## 3. Gerçek `data/kpss.db` Doğrulanmış Kayıt Sayıları

Önceki teknik risk raporunda belirtilen tahmini sayılar doğrudan kaynak `data/kpss.db` üzerinden doğrulanmış ve yerel PostgreSQL 16 (`kpss_dev`) aktarımıyla karşılaştırılmıştır:

| Tablo | SQLite Kayıt | PostgreSQL Kayıt | Primary Key | FK / Özel Alan Kontrolü |
| :--- | :---: | :---: | :---: | :--- |
| `listings` | **209** *(202 ana + 7 kopya)* | **209** | `id` (bire bir) | 7 `duplicate_of` bağı doğrulandı, 0 yetim kayıt, `positions_json` ve tarihler 0 fark |
| `processed_documents` | **268** | **268** | `id` (bire bir) | `url` unique indeksi ve `processed_at` doğrulandı |
| `scan_runs` | **1** | **1** | `id` (bire bir) | `"trigger"` sütunu ve zaman damgaları doğrulandı |
| `source_status` | **61** | **61** | `name` (bire bir) | 59 `ok`, 1 `error` (`resmigazete`), 1 `blocked` (`ilangovtr`) |
| `email_logs` | **1** | **1** | `id` (bire bir) | `counts_json`, `report_date` (`2026-12-09`) doğrulandı |

Doğrulama kontrolleri:
- Tablo listesi eşitliği (`tables_match: true`)
- Satır sayısı eşitliği (5/5 tablo)
- Primary key kümesi eşitliği (0 eksik, 0 fazla)
- Foreign key bütünlüğü (0 yetim `duplicate_of`)
- Kritik `NULL` sütun sayıları (bire bir eşit)
- Tarih/saat alanları (0 fark)
- JSON alanları (`positions_json`, `counts_json` — 0 fark)
- Türkçe UTF-8 metin alanları (0 fark)

---

## 4. Geri Dönüş (Rollback) Prosedürü

1. Kaynak `data/kpss.db` dosyası aktarım boyunca **hiç değiştirilmediği** ve ek olarak `backups/` altında SHA-256 doğrulamalı kopyası tutulduğu için veri kaybı riski yoktur.
2. PostgreSQL şemasını geri almak için:
   ```powershell
   alembic downgrade -1
   ```
3. Üretim PostgreSQL veritabanını eski durumuna döndürmek için `docs/DATABASE_BACKUP_RESTORE.md` belgesindeki `pg_restore` prosedürünü uygulayın.
4. Aktarım ve yedekten geri yükleme uçtan uca doğrulanmadan eski SQLite veritabanı kullanımdan kaldırılmaz.
