# PROJECT_STATUS.md — Kamu Fırsat (Güncel Proje Durumu)

**Son Güncelleme:** 09.12.2026 (`Europe/Istanbul`)  
**Proje:** Kamu Fırsat (Mevcut Python KPSS Takip Backend'i &rarr; Üretim PostgreSQL/FastAPI + Gelecek Android Uygulaması)  
**Aktif Aşama:** **Aşama 2.1 — FastAPI Backend Temel Mimarisi (TAMAMLANDI — Kullanıcı Onayı Bekliyor)**

---

## 1. Git, Branch ve Sürüm Durumu

| Alan | Güncel Durum |
| :--- | :--- |
| **GitHub Deposu** | `muhammedenesayhan/kpss-takip` (`private`) |
| **Kararlı Sürüm (`main`)** | `main@b46ed727` — Git tag & GitHub Release: **`v1.0.0`** *(dokunulmadan korunuyor)* |
| **Entegrasyon Dalı (`develop`)** | `develop@b46ed727` |
| **Aşama 1 Dalı (Tamamlandı)** | `feature/stage-1-database-infrastructure@df8ac5a` *(GitHub Actions CI `#48300817879` yeşil)* |
| **Aktif Aşama 2.1 Dalı** | `feature/stage-2-fastapi-core` *(Aşama 1 tabanından dallandı)* |
| **Yerel Araç Zinciri** | Python `3.12.10`, FastAPI `0.165.2`, Uvicorn `0.56.0`, Pydantic `2.14.4`, SQLAlchemy `2.1.10`, `psycopg[binary] 3.3.10`, Alembic `1.20.1`, PostgreSQL `16.16` |

---

## 2. Aşama 2.1 Kapsamında Tamamlanan Bileşenler

1. **Modüler FastAPI Çekirdek Katmanı (`app/core/`):**
   - `app/core/config.py`: Aşama 1 `app/config.py` yapısını yeniden yazmadan sarar; `APP_NAME`, `APP_VERSION`, `API_V1_PREFIX`, üretimde varsayılan kapalı `API_DOCS_ENABLED`, `CORS_ALLOWED_ORIGINS` ve `LOG_JSON` ayarlarını yönetir.
   - `app/core/database.py`: Aşama 1 `app/db.py` üzerine FastAPI `Depends(get_db)` session ve `Depends(get_db_engine)` bağımlılıklarını sağlar.
   - `app/core/logging.py`: Tekrarlanmayan handler kurulumu, `X-Request-ID` korelasyonu ve `SecretMaskingFilter` (PostgreSQL DSN şifreleri, Bearer token, bot token ve `password=`/`token=` otomatik maskeleme).
   - `app/core/exceptions.py`: `AppError` hiyerarşisi (`BadRequestError`, `NotFoundError`, `DatabaseUnavailableError`) ve global FastAPI hata yakalayıcıları (istemciye asla stack trace, parola veya ham DSN sızdırmaz).
2. **Katmanlı Mimari (`app/schemas/`, `app/repositories/`, `app/services/`, `app/api/v1/`):**
   - `app/schemas.py` sıfır kırılmayla `app/schemas/` paketine (`scraping.py`, `common.py`, `health.py`, `__init__.py`) dönüştürüldü; mevcut tüm `from app.schemas import RawListing, RawPosition` çağrıları aynen çalışır.
   - `app/repositories/health_repository.py` + `app/services/health_service.py`: Veritabanı `SELECT 1` yoklamasını ve API yanıt üretimini ayırır.
   - `app/api/v1/router.py` + `app/api/v1/endpoints/health.py`: `/api/v1/` temel yolu altında `GET /api/v1/health` ve `GET /api/v1/health/database` (`200` / `503`, sıfır gizli bilgi) uç noktaları oluşturuldu.
3. **Uygulama Fabrikası ve Eski Sistemin İzolasyonu (`app/main.py`, `app/web/legacy_routes.py`):**
   - `create_app()` fabrikası: `GET /` (API istemcileri için JSON kök bilgisi; tarayıcı `Accept: text/html` için mevcut yönetim paneli), `GET /health`, `/api/v1/*`, Swagger (`/docs`, `/redoc`, `/openapi.json`) ortam tabanlı görünürlük ve `X-Request-ID` / `X-API-Version: v1` başlıkları.
   - Mevcut SSR yönetim paneli rotaları (`/dashboard`, `/listing/{id}`, `/sources`, `/email-preview`, `/actions/*`, `/healthz`) `app/web/legacy_routes.py` içine ayrıldı (`include_in_schema=False`).
   - Tarama (`app/scrapers/`, `app/pipeline.py`), P94 + Lise sınıflandırma (`app/classifier.py`), zamanlayıcı (`app/scheduler.py`) ve `cli.py` **değiştirilmeden korundu**; Telegram/SMTP yeniden etkinleştirilmedi.

---

## 3. Doğrulanmış Veritabanı ve Test Durumu

- **Canlı Veritabanı Bütünlüğü (Aşama 1'de doğrulanmış kayıt sayıları değişmedi):**
  `listings: 209` *(202 ana + 7 kopya)*, `processed_documents: 268`, `scan_runs: 1`, `source_status: 61`, `email_logs: 1` (toplam `540` satır; kaynak `data/kpss.db` dokunulmamış).
- **`pytest -v` Sonucu (Yerel Windows + İzole PostgreSQL 16 `kpss_test`):** **`27 / 27 PASSED`** (`0 failed`, `0 skipped`, `10.84s`):
  - `tests/test_database_stage1.py`: **12 / 12 PASSED**
  - `tests/test_fastapi_core_stage2.py`: **7 / 7 PASSED**
  - `tests/test_system.py`: **8 / 8 PASSED** *(eski testlerde 0 değişiklik)*
- **Canlı Uvicorn + PostgreSQL 16 Duman Testi:** `GET /`, `/health`, `/api/v1/health`, `/api/v1/health/database` (`0.94 ms`, `engine: postgresql`), `/docs`, `/redoc`, `/openapi.json`, `/healthz` tümü HTTP `200 OK`; `python cli.py --help` sorunsuz.

---

## 4. Kalan Sorunlar ve Sonraki Aşamalarda Ele Alınacak Riskler

| Öncelik | Konu | Durum | Planlanan Aşama |
| :--- | :--- | :--- | :--- |
| **P0 (MANUEL)** | **Paylaşılan Eski Telegram Bot Token'ı** | Dış Telegram hesabında (`@BotFather`) iptal ve `.env` / GitHub Secrets temizliği kullanıcı aksiyonu bekliyor | Manuel kullanıcı işlemi |
| **P0 (MANUEL)** | **Üretim Bulut PostgreSQL & `DATABASE_URL` Secret** | Yerel PG 16 ve CI `postgres:16` üzerinde doğrulandı; canlı bulut DB henüz bağlanmadı | Üretim ortamı açılışında |
| **P0** | **Yönetim Paneli Boş `ADMIN_PASSWORD` Koruması & API Kimlik Doğrulaması** | `verify_admin` üretim zorunlu şifre kontrolü, kullanıcı/cihaz JWT/Bearer auth, rate limiting, IDOR koruması bu aşamanın kapsamı dışındaydı | Aşama 2.2+ |
| **P0** | **Dağıtık Tarama Kilidi (`pg_advisory_lock`) & `push_deliveries`** | `pipeline.py` hâlâ tek proses `threading.Lock` kullanıyor | Aşama 2.2+ |
| **P1** | **İlan Listeleme/Filtreleme REST API'si (`/api/v1/listings`) & Yapısal Sütunlar** | Bu aşamanın kapsamı dışındaydı | Sonraki Aşama 2.x |
| **P2** | **`datetime.utcnow()` Deprecation Uyarıları** | Mevcut `models.py` ve `test_system.py` kaynaklı 19 pytest uyarısı (işlevsel hata yok) | Aşama 2.x temizliği |
