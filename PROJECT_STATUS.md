# PROJECT_STATUS.md — Kamu Fırsat (Güncel Proje Durumu)

**Son Güncelleme:** 13.12.2026 (`Europe/Istanbul`)  
**Proje:** Kamu Fırsat (Python FastAPI/PostgreSQL Backend + Native Android Kotlin/Jetpack Compose Uygulaması)  
**Aktif Aşama:** **Aşama 5.5 — Kritik UX ve Hesap İyileştirmeleri (`feature/stage-5-ux-auth-recovery` — Doğrulandı, `develop` Birleştirme Onayı Bekliyor)**

---

## 1. Git, Branch ve Sürüm Durumu

| Alan | Güncel Durum |
| :--- | :--- |
| **GitHub Deposu** | `muhammedenesayhan/kpss-takip` (`private`) |
| **Kararlı Üretim Dalı (`main`)** | `main@b46ed727` — Git tag & GitHub Release: **`v1.0.0`** *(dokunulmadan korunuyor; final `v2.0.0` yalnızca canlı bulut doğrulaması ve açık onay ile birleştirilecek)* |
| **Entegrasyon Dalı (`develop`)** | `develop@e31364d` — **`v2.0.0-rc.1`** Release Candidate *(henüz dokunulmadı; Aşama 5.5 birleştirme onayı bekliyor)* |
| **Aktif Aşama 5.5 Dalı** | `feature/stage-5-ux-auth-recovery` *(Aşama 5.4 `develop@v2.0.0-rc.1` tabanından dallandı; Python CI + Android CI yeşil)* |

---

## 2. Aşama 5.5 Kapsamında Tamamlanan Kritik UX ve Hesap İyileştirmeleri

1. **Modül A — Güvenli Parola Sıfırlama ("Şifremi Unuttum") ve E-posta Doğrulama (Backend + Alembic `0007` + Android):**
   - `auth_action_tokens` tablosu ve **`0007_add_auth_action_tokens`** Alembic migrasyonu (`token_hash` benzersiz SHA-256, `ON DELETE CASCADE`; hem PostgreSQL 16 hem SQLite üzerinde `alembic check` = **0 fark**).
   - İzole işlemsel e-posta katmanı (`app/services/auth_mail_service.py`, `AUTH_MAIL_ENABLED=false` varsayılan; eski `ENABLE_LEGACY_NOTIFICATIONS=false` bayrağına dokunulmadı; `AUTH_SMTP_PASSWORD` maskeli).
   - 4 yeni API ucu (toplam **32** OpenAPI yolu): `POST /api/v1/auth/password-reset/request` (`3/dk`, user-enumeration korumalı), `POST /api/v1/auth/password-reset/confirm` (`5/dk`, Argon2id + tüm oturum iptali + brute-force kilit sıfırlama), `POST /api/v1/auth/email-verification/request` (`3/dk`, Bearer), `POST /api/v1/auth/email-verification/confirm` (`5/dk`).
   - Android: `AuthScreen` / `AuthViewModel` üzerinde 2 adımlı "Şifremi Unuttum" akışı ve canlı parola doğrulayıcı; `SettingsScreen` / `SettingsViewModel` üzerinde e-posta doğrulama durumu etiketi, kod isteme ve kod doğrulama diyaloğu.
2. **Modül B — Android Keşfet Ekranı Infinite Scroll Sayfalama (`DiscoverViewModel` + `DiscoverScreen`):**
   - `currentPage`, `hasNext`, `isLoadingMore`, `loadMoreErrorMessage` durumları ve tek-uçuşlu `loadNextPage()`.
   - `distinctBy { it.id }` ile sayfa sınırında sıfır tekrar; 2. sayfa ağ hatasında 1. sayfa ilanları korunur ve alt kısımda "Tekrar Dene" kartı gösterilir.
   - `LazyListState` ile listenin son 4 öğesine gelindiğinde otomatik sonraki sayfa yüklenir; son sayfada "Tüm ilanlar görüntülendi" bilgisi sunulur.
3. **Modül C — Özgün Adaptive Uygulama İkonu ve Android 12+ Splash Screen:**
   - Google Play *Government Apps* uyumlu (devlet arması içermeyen) vektör Adaptive İkon (`ic_launcher_background`, `ic_launcher_foreground`, `ic_launcher_monochrome`, `mipmap-anydpi-v26/ic_launcher*.xml`).
   - `androidx.core:core-splashscreen:1.0.1` + `Theme.KamuFirsat.Starting` (açık/koyu tema) + `MainActivity.installSplashScreen()`.

---

## 3. Doğrulanmış Test, Derleme ve Güvenlik Durumu

- **Python Backend & Aşama 5.5 Testleri (`python -m pytest -v`, SQLite + PG16):** **`108 / 108 PASSED`** (`0 failed`, `0 skipped`, `0 warnings`).
- **Alembic Doğrulaması (`SQLite` & `PostgreSQL 16`):** **`0007_add_auth_action_tokens (head)`** (`alembic check` = **0 fark**).
- **Android Birim Testleri (`.\gradlew.bat :app:testDebugUnitTest`):** **`28 / 28 PASSED`** (`0 failures`, `0 errors`, `0 skipped`, `0` Kotlin uyarısı).
- **Android Debug Derlemesi (`.\gradlew.bat :app:assembleDebug`):** **`BUILD SUCCESSFUL`** (`app-debug.apk`, `19.44 MB`).
- **Gizli Dosya & Artifakt Taraması (`git ls-files`):** **`0` yasaklı dosya**.

---

## 4. Sonraki Adımlar (Kullanıcı Onayı Bekleniyor)

1. Onayınızla `feature/stage-5-ux-auth-recovery` dalı `develop` dalına birleştirilip **`v2.0.0-rc.2`** etiketi oluşturulabilir.
2. Canlı bulut PostgreSQL 16 sunucusu + Firebase (`google-services.json`, `FIREBASE_CREDENTIALS_JSON`) + opsiyonel işlemsel SMTP (`AUTH_MAIL_ENABLED=true`) + yerel upload keystore (`android/keystore.properties`) kurulumunun ardından `develop` &rarr; `main` birleştirilip final **`v2.0.0`** yayını yapılacaktır.
