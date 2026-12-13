# Git, Branch ve GitHub Actions İş Akışı Rehberi (`GITHUB_WORKFLOW.md`)

Bu doküman, **Kamu Fırsat / KPSS Takip** deposunun (`muhammedenesayhan/kpss-takip`) sürüm güvenliği, branch yönetimi, gizli anahtar politikası ve GitHub Actions iş akışlarını tanımlar.

---

## 1. Branch Stratejisi

| Branch | Amaç | Kurallar |
| :--- | :--- | :--- |
| **`main`** | Kararlı, test edilmiş üretim sürümü | Doğrudan geliştirme **YAPILMAZ**. Yalnızca tüm testleri geçen doğrulanmış sürümler birleştirilir ve etiketlenir (`v1.0.0`, `v1.1.0`, ...). |
| **`develop`** | Entegrasyon ve birleştirme dalı | Özelliği tamamlanmış `feature/*` dalları test sonrası burada toplanır. |
| **`feature/*`** | Bağımsız aşama / özellik dalları | Her aşama kendi dalında yürütülür (ör. `feature/stage-1-database-infrastructure`). |

### Örnek Geliştirme Döngüsü

```powershell
# Yeni özellik dalı aç
git checkout develop
git pull origin develop
git checkout -b feature/stage-X-aciklama

# Testleri çalıştır ve commit et
python -m pytest -v
git status
git add <degisen_dosyalar>
git commit -m "feat(scope): aciklama"
git push -u origin feature/stage-X-aciklama
```

---

## 2. Commit Kuralları

- Anlamlı, kapsamlı Conventional Commits biçimi kullanılır (`feat(...)`, `fix(...)`, `chore(...)`, `docs(...)`, `test(...)`).
- Her aşama ayrı ve geri alınabilir commit(ler) olarak kaydedilir.
- Testleri başarısız olan değişiklikler için kararlı sürüm etiketi (`tag`) veya GitHub Release oluşturulmaz.

---

## 3. Gizli Anahtar ve `.gitignore` Politikası

Aşağıdaki dosya türleri `.gitignore` ile engellenmiştir ve **asla** GitHub'a gönderilmez:
- `.env`, `.env.*` *(yalnızca `.env.example` şablonu takip edilir)*
- `backups/`, `*.dump`, `*.sql`, `*.bak`, `data/*.db*`
- `*firebase*.json`, `*service-account*.json`, `google-services*.json`
- `*.jks`, `*.keystore`, `*.p12`, `*.pem`, `*.key`, `keystore.properties`, `local.properties`

CI iş akışı her push ve Pull Request'te `git ls-files` taraması yaparak gizli/yedek dosya sızıntısını otomatik engeller.

---

## 4. GitHub Actions İş Akışları

### A) `.github/workflows/daily_scan.yml` (Günlük Tarama — PostgreSQL Zorunlu)

Aşama 1 ile yapılan kritik güvenlik ve veri kalıcılığı iyileştirmeleri:
- **SQLite Cache Tamamen Kaldırıldı:** `data/kpss.db` dosyasının `actions/cache@v4` ile saklanması sonlandırıldı.
- **PostgreSQL Fail-Closed Ön Kontrol:** `secrets.DATABASE_URL` tanımlı değilse veya PostgreSQL adresi değilse iş akışı taramayı **hiç başlatmadan** açık hata ile durdurur.
- **Alembic Doğrulaması:** Tarama öncesi `alembic upgrade head` çalıştırılır.
- **Eski Bildirim Kanalları Kapalı:** Aşama 1 kapsamı gereği Telegram ve SMTP secret bağlamaları kaldırılmıştır; eski paylaşılmış Telegram token'ı yeniden kullanılmaz.

**Gerekli GitHub Repository Secret:**
- `DATABASE_URL` — Üretim PostgreSQL bağlantı dizesi (`postgresql+psycopg://...` veya `postgresql://...`).

### B) `.github/workflows/ci.yml` (Otomatik İzole Test İş Akışı)

Her `push` (`main`, `develop`, `feature/**`) ve `pull_request` üzerinde çalışır:
1. Gizli dosya / yedek sızıntı kontrolü (`git ls-files`)
2. İzole `postgres:16` servis konteyneri + ikinci `kpss_ci_restore_test` veritabanı oluşturma
3. `postgresql-client` (`pg_dump`, `pg_restore`) kurulumu
4. PostgreSQL üzerinde `alembic upgrade head` &rarr; `alembic check` &rarr; `alembic downgrade -1` &rarr; `alembic upgrade head`
5. Tam `pytest -v` test paketi (SQLite + PostgreSQL + Migrasyon + İdempotency + FK + UTF-8/JSON/Tarih + Yedek/Geri Yükleme + Eski Regresyon Testleri)

---

## 5. Geri Alma (Rollback) Rehberi

- **Önceki kararlı sürüme (`v1.0.0`) dönmek için:**
  ```powershell
  git checkout v1.0.0
  ```
- **Özellik dalındaki bir commit'i güvenli geri almak için:**
  ```powershell
  git revert <commit_hash>
  ```
- **Şema geri alma:**
  ```powershell
  alembic downgrade -1
  ```
