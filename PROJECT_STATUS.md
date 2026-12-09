# PROJECT_STATUS.md — Kamu Fırsat (Güncel Proje Durumu)

**Son Güncelleme:** 09.12.2026 (`Europe/Istanbul`)  
**Proje:** Kamu Fırsat (Mevcut Python KPSS Takip Backend'i &rarr; Üretim PostgreSQL/FastAPI + Gelecek Android Uygulaması)  
**Aktif Aşama:** **Aşama 2 (2.1–2.5) TAMAMLANDI — `develop` Üzerinde Doğrulanmış Checkpoint (`v2.0.0-alpha.2`, Kullanıcı Onayı Bekliyor)**

---

## 1. Git, Branch ve Sürüm Durumu

| Alan | Güncel Durum |
| :--- | :--- |
| **GitHub Deposu** | `muhammedenesayhan/kpss-takip` (`private`) |
| **Kararlı Üretim Dalı (`main`)** | `main@b46ed727` — Git tag & GitHub Release: **`v1.0.0`** *(dokunulmadan korunuyor)* |
| **Entegrasyon Dalı (`develop`)** | Aşama 1 + Aşama 2.1–2.5 entegre edildi — ön-sürüm etiketi: **`v2.0.0-alpha.2`** |
| **Aşama 1–2.4 Dalları (CI Yeşil)** | `feature/stage-1-database-infrastructure@df8ac5a` (`#48300817879`) · `feature/stage-2-fastapi-core@3662829` (`#48324324741`) · `feature/stage-2-user-auth@c701027` (`#48376182574`) · `feature/stage-2-jwt-rbac@88ef311` (`#48378968344`) · `feature/stage-2-security-hardening@d35f463` (`#48381694706`) |
| **Aşama 2.5 Kapanış Dalı** | `feature/stage-2-checkpoint` *(Aşama 2.4 tabanından dallandı, `develop` dalına birleştirildi)* |

---

## 2. Aşama 2.5 Kapsamında Tamamlanan Kapanış Doğrulamaları

1. **Uçtan Uca E2E, OpenAPI, Fail-Closed ve Alembic Tam Zincir Testleri (`tests/test_stage2_e2e_checkpoint.py`):**
   - Hem **SQLite** hem izole **PostgreSQL 16** üzerinde tam Aşama 2 yaşam döngüsü doğrulandı: Kayıt &rarr; Giriş (JWT access + refresh) &rarr; `GET/PATCH /users/me` &rarr; `GET /auth/sessions` &rarr; Refresh Rotation &rarr; Reuse Detection (aile iptali) &rarr; Parola değişikliği (diğer oturum iptali) &rarr; IDOR/BOLA reddi + `security_audit_logs` &rarr; Admin RBAC (liste, detay, rol, pasife alma & anında token iptali) &rarr; Brute-force kilit & Rate limit (`429`) &rarr; Logout &rarr; Sır sızıntısız audit taraması.
   - `/openapi.json` şemasında tüm 17 uç nokta ve `HTTPBearer` şeması doğrulandı; eski SSR yönetim paneli rotalarının sızmadığı ve hiçbir şemada `password_hash`/`token_hash` bulunmadığı teyit edildi.
   - `APP_ENV=production` fail-closed matrisi (`DATABASE_URL`, `JWT_SECRET_KEY`, `JWT_ALGORITHM=none`, `ADMIN_PASSWORD`, `CORS_ALLOWED_ORIGINS`) topluca doğrulandı.
   - Alembic `0001`–`0004` tam zinciri (`upgrade head` &rarr; `alembic check` = `0` fark &rarr; `downgrade -1` &rarr; `downgrade base` &rarr; `upgrade head` &rarr; `alembic check`) hem SQLite hem PostgreSQL 16'da doğrulandı.
2. **Python 3.12 Deprecation Temizliği (Şema Değişikliği Olmadan):**
   - `app/models.py`, `app/pipeline.py`, `app/notifier.py`, `app/telegram_notifier.py` ve `tests/test_system.py` içindeki `datetime.utcnow()` çağrıları Python 3.12+ uyumlu `utcnow_naive()` yardımcısına geçirildi; `alembic check` `0` fark korundu.
   - SQLite ham SQL testlerindeki Python 3.12 tarih adaptörü uyarıları temizlendi.
3. **API v1 ve Güvenlik Denetim Dokümantasyonu:**
   - [docs/API_V1_REFERENCE.md](docs/API_V1_REFERENCE.md) — Tüm `/api/v1/*` uçları, hata kodları, hız sınırları ve Android (`Retrofit`/`OkHttp`) single-flight JWT refresh mimarisi.
   - [docs/SECURITY_CHECKLIST_STAGE2.md](docs/SECURITY_CHECKLIST_STAGE2.md) — Aşama 1–2.5 güvenlik & veri bütünlüğü denetim matrisi.

---

## 3. Doğrulanmış Test ve Güvenlik Durumu

- **`pytest -v` (Yerel Windows + İzole PostgreSQL 16 `kpss_test` + SQLite):** **`53 / 53 PASSED`** (`0 failed`, `0 skipped`, `0 warnings`)
  - `tests/test_database_stage1.py`: **12 / 12 PASSED**
  - `tests/test_fastapi_core_stage2.py`: **7 / 7 PASSED**
  - `tests/test_user_auth_stage2_2.py`: **7 / 7 PASSED**
  - `tests/test_jwt_rbac_stage2_3.py`: **7 / 7 PASSED**
  - `tests/test_security_hardening_stage2_4.py`: **7 / 7 PASSED**
  - `tests/test_stage2_e2e_checkpoint.py`: **5 / 5 PASSED**
  - `tests/test_system.py`: **8 / 8 PASSED** *(mevcut tarama, P94/lise, tekilleştirme, web paneli ve CLI bozulmadı)*
- **Gizli Dosya Taraması:** `.env`, `*.db`, `*.sqlite`, `*.dump`, `*.sql`, `backups/`, Firebase JSON, `*.jks`, `*.keystore`, `*.pem`, `*.key` = **`0` eşleşme**.
- **Telegram / SMTP:** Yeni akışta devre dışı kalmaya devam ediyor.

---

## 4. Risk ve Açık Madde Özeti (Ayrıntı: `docs/SECURITY_CHECKLIST_STAGE2.md`)

| Öncelik | Konu | Durum | Planlanan Aşama |
| :--- | :--- | :--- | :--- |
| **P0** | **Eski Paylaşılan Telegram Bot Token'ı** | **`KAPATILDI (MANUEL DOĞRULANDI)`** (`@BotFather` üzerinden iptal edildi, GitHub Secrets ve yerel `.env` dosyasından temizlendi; repoda 0 eşleşme) | Kapatıldı |
| **P0 (MANUEL)** | **Canlı Bulut PostgreSQL Kurulumu, İlk Veri Aktarımı ve Üretim Ortam Değişkenleri** | **`OPEN (MANUEL)`** — Canlı bulut açılışında `DATABASE_URL`, `JWT_SECRET_KEY`, `ADMIN_PASSWORD`, `CORS_ALLOWED_ORIGINS`, `TRUSTED_PROXIES` girilip ilk `migrate_sqlite_to_pg.py` + yedekleme kurulacak | Canlı dağıtım öncesi |
| **P0** | **Dağıtık Tarama Kilidi (`pg_try_advisory_lock`) ve `push_deliveries` UNIQUE Çift Bildirim Engeli** | **`PLANNED (AŞAMA 3+)`** — Şu an tarama kilidi tek süreç `threading.Lock` | Aşama 3–4 |
| **P1** | **Çoklu Worker Paylaşımlı Rate Limit Mağazası (Redis)** | **`PLANNED (AŞAMA 3+)`** — `RateLimitStore` soyutlaması hazır; çoklu konteyner/worker ölçeğinde eklenecek | Aşama 3+ |
| **P1** | **İlan Filtreleme REST API'si (`/api/v1/listings`), Çoklu KPSS + P94 Kalkanı ve Eski Kanal İzolasyonu** | **`PLANNED (AŞAMA 3+)`** | **Aşama 3** |
| **P1** | **Şifre Sıfırlama / E-posta Doğrulama, KVKK (`DELETE /api/v1/devices/me`) ve Google Play Uyumu** | **`PLANNED (AŞAMA 3+)`** | Aşama 3–5 |
