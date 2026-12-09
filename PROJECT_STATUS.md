# PROJECT_STATUS.md — Kamu Fırsat (Güncel Proje Durumu)

**Son Güncelleme:** 09.12.2026 (`Europe/Istanbul`)  
**Proje:** Kamu Fırsat (Mevcut Python KPSS Takip Backend'i &rarr; Üretim PostgreSQL/FastAPI + Gelecek Android Uygulaması)  
**Aktif Aşama:** **Aşama 2.2 — Kullanıcı Kayıt, Giriş, Çıkış ve Profil Sistemi (Argon2id) (TAMAMLANDI — Kullanıcı Onayı Bekliyor)**

---

## 1. Git, Branch ve Sürüm Durumu

| Alan | Güncel Durum |
| :--- | :--- |
| **GitHub Deposu** | `muhammedenesayhan/kpss-takip` (`private`) |
| **Kararlı Sürüm (`main`)** | `main@b46ed727` — Git tag & GitHub Release: **`v1.0.0`** *(dokunulmadan korunuyor)* |
| **Entegrasyon Dalı (`develop`)** | `develop@b46ed727` *(onay öncesi merge yapılmadı)* |
| **Aşama 1 Dalı (Tamamlandı)** | `feature/stage-1-database-infrastructure@df8ac5a` *(CI `#48300817879` yeşil)* |
| **Aşama 2.1 Dalı (Tamamlandı)** | `feature/stage-2-fastapi-core@3662829` *(CI `#48324324741` yeşil)* |
| **Aktif Aşama 2.2 Dalı** | `feature/stage-2-user-auth` *(Aşama 2.1 tabanından dallandı)* |
| **Yerel Araç Zinciri** | Python `3.12.10`, FastAPI `0.165.2`, Uvicorn `0.56.0`, Pydantic `2.14.4`, `argon2-cffi 25.1.0`, `email-validator 2.4.0`, SQLAlchemy `2.1.10`, `psycopg[binary] 3.3.10`, Alembic `1.20.1`, PostgreSQL `16.16` |

---

## 2. Aşama 2.2 Kapsamında Tamamlanan Bileşenler

1. **Veritabanı Modelleri ve Alembic Migrasyonu (`app/models.py`, `alembic/versions/0002_add_users_and_sessions.py`):**
   - Mevcut 5 tabloya (`listings`, `processed_documents`, `scan_runs`, `source_status`, `email_logs`) ve verilerine **hiç dokunulmadan** `users` (UUID PK, unique/index `email`, `password_hash`, `full_name`, `role`, `kpss_score_type`, `kpss_score`, `preferred_city`, `is_active`, `is_verified`, zaman damgaları) ve `user_sessions` (UUID PK, `user_id` FK `ON DELETE CASCADE`, unique/index SHA-256 `token_hash`, `is_revoked`, `expires_at`, `revoked_at`, `created_at`, `last_used_at`, `user_agent`, `ip_address`) tabloları eklendi.
   - `0002_add_users_and_sessions` (`down_revision = "0001_initial_baseline"`) hem **SQLite** hem **PostgreSQL 16** üzerinde `upgrade head` &rarr; `alembic check` (`No new upgrade operations detected.`) &rarr; `downgrade -1` (mevcut 5 tablo ve verileri korunarak) &rarr; `upgrade head` akışıyla doğrulandı.
   - Üretimde (`APP_ENV=production`) `create_all()` kapalı kalmaya devam ediyor.
2. **Parola Güvenliği ve Oturum Token Altyapısı (`app/core/security.py`, `app/core/exceptions.py`, `app/core/logging.py`):**
   - OWASP uyumlu **Argon2id** (`time_cost=3`, `memory_cost=65536`, `parallelism=4`) hashleme, sabit zamanlı doğrulama, girişte otomatik `check_needs_rehash` ve bilinmeyen e-posta denemelerinde zamanlama farkını azaltan sahte (`dummy`) Argon2id doğrulaması eklendi.
   - Güçlü parola politikası zorunlu kılındı (8–128 karakter, en az 1 büyük harf, 1 küçük harf, 1 rakam).
   - 256-bit kriptografik rastgele sunucu oturum token'ı (`kf_sess_...`, JWT değil) ve DB'de yalnızca SHA-256 özeti saklama uygulandı; `SESSION_TTL_HOURS` yapılandırılabilir (`168` saat varsayılan).
   - `UnauthorizedError` (401), `ForbiddenError` (403), `ConflictError` (409) hata sınıfları ve `SecretMaskingFilter` içine Argon2 hash + oturum token maskelemesi eklendi.
3. **Katmanlı Auth & Profil Uç Noktaları (`app/schemas/`, `app/repositories/`, `app/services/`, `app/api/v1/`):**
   - `POST /api/v1/auth/register` (`201`, e-posta küçük harfe normalize, tekrarlı e-posta `409`, `extra="forbid"` mass-assignment reddi, sunucu taraflı `role="user"`).
   - `POST /api/v1/auth/login` (`200`, hatalı e-posta/parola için aynı `401: "E-posta veya parola hatalı."`, pasif hesap `403`, SHA-256 oturum kaydı).
   - `POST /api/v1/auth/logout` (`200`) ve `POST /api/v1/auth/logout-all` (`200`).
   - `GET /api/v1/users/me` (`200`, `password_hash` hariç), `PATCH /api/v1/users/me` (`200`, yalnızca güvenli profil alanları; hassas alanlar `422` ile reddedilir) ve `POST /api/v1/users/me/password` (`200`, mevcut parola doğrulama + Argon2id güncelleme + diğer oturumları sonlandırma).

---

## 3. Doğrulanmış Test Durumu

- **`pytest -v` (Yerel Windows + İzole PostgreSQL 16 `kpss_test` + SQLite):** **`34 / 34 PASSED`** (`0 failed`, `0 skipped`, `16.56s`):
  - `tests/test_database_stage1.py`: **12 / 12 PASSED**
  - `tests/test_fastapi_core_stage2.py`: **7 / 7 PASSED**
  - `tests/test_user_auth_stage2_2.py`: **7 / 7 PASSED**
  - `tests/test_system.py`: **8 / 8 PASSED** *(mevcut P94/lise, tekilleştirme ve web paneli testleri bozulmadı)*

---

## 4. Kalan Eksikler ve Sonraki Alt Aşamalarda Ele Alınacaklar

| Öncelik | Konu | Durum | Planlanan Alt Aşama |
| :--- | :--- | :--- | :--- |
| **P0 (MANUEL)** | **Paylaşılan Eski Telegram Bot Token'ı** | Dış Telegram hesabında (`@BotFather`) iptal ve `.env` / GitHub Secrets temizliği kullanıcı aksiyonu bekliyor | Manuel kullanıcı işlemi |
| **P0 (MANUEL)** | **Üretim Bulut PostgreSQL & `DATABASE_URL` Secret** | Yerel PG 16 ve CI `postgres:16` üzerinde doğrulandı; canlı bulut DB henüz bağlanmadı | Üretim ortamı açılışında |
| **P0** | **JWT Access/Refresh Token Rotation & RBAC Yönetim Uç Noktaları** | Bu aşamada bilinçli olarak sunucu oturum token'ı kullanıldı; JWT ve rol tabanlı yönetim uçları eklenmedi | **Aşama 2.3** |
| **P0** | **Rate Limiting, Brute-Force Kilitleme, IDOR, Üretim `ADMIN_PASSWORD` Zorunluluğu ve CORS Sertleştirmesi** | Temel auth tamamlandı; ileri güvenlik kalkanları sonraki alt aşamada eklenecek | **Aşama 2.4** |
| **P0 / P1** | **Dağıtık Kilit (`pg_advisory_lock`), Eski Bildirim İzolasyonu, Yapısal İlan Filtreleme API'si & P94 Kalkanı** | Mevcut tarama ve P94 mantığı dokunulmadan çalışıyor | **Aşama 2.5** |
| **P2** | **`datetime.utcnow()` Deprecation Uyarıları** | Mevcut Aşama 1 `models.py` (eski 5 tablo) ve `test_system.py` kaynaklı 23 pytest uyarısı (yeni `users`/`user_sessions` timezone-aware UTC kullanır) | Bakım temizliği |
