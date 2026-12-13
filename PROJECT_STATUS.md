# PROJECT_STATUS.md — Kamu Fırsat (Güncel Proje Durumu)

**Son Güncelleme:** 13.12.2026 (`Europe/Istanbul`)  
**Proje:** Kamu Fırsat (Python FastAPI/PostgreSQL Backend + Native Android Kotlin/Jetpack Compose Uygulaması)  
**Aktif Aşama:** **Aşama 5.8 — `DESIGN.md` v3.0 Benchmark, Çevrimdışı Font Eşleştirmesi (`Plus Jakarta Sans` + `Inter`), 4 Renk Paleti & Gerçek AMOLED Saf Siyah Modu (`feature/stage-5-design-language-oled` — Doğrulandı, `develop` Birleştirme Onayı Bekliyor)**

---

## 1. Git, Branch ve Sürüm Durumu

| Alan | Güncel Durum |
| :--- | :--- |
| **GitHub Deposu** | `muhammedenesayhan/kpss-takip` (`private`) |
| **Kararlı Üretim Dalı (`main`)** | `main@b46ed727` — Git tag & GitHub Release: **`v1.0.0`** *(dokunulmadan korunuyor; final `v2.0.0` yalnızca canlı bulut doğrulaması ve açık onay ile birleştirilecek)* |
| **Entegrasyon Dalı (`develop`)** | `develop@e31364d` — **`v2.0.0-rc.1`** Release Candidate *(henüz dokunulmadı; Aşama 5.5 + 5.6 + 5.7 + 5.8 birleştirme onayı bekliyor)* |
| **Aktif Aşama 5.8 Dalı** | `feature/stage-5-design-language-oled` *(Aşama 5.7 `feature/stage-5-ux-polish-and-reports@89827d2` tabanından dallandı; Python CI + Android CI yeşil)* |

---

## 2. Aşama 5.8 Kapsamında Tamamlanan Tasarım Dili v3.0, Font Eşleştirmesi, 4 Palet ve AMOLED Saf Siyah

1. **`DESIGN.md` v3.0 Gerçek Sistem Kıyaslaması (`DESIGN.md`):**
   - `VoltAgent/awesome-design-md` (Linear, Vercel, Stripe, Apple, Raycast, Supabase, Notion), InspoAI mobil renk oranları (80/15/5) ve Figma Font Pairings ilkeleriyle karşılaştırmalı v3.0 tasarım sistemi yazıldı.
2. **Çevrimdışı Gömülü Yazı Tipleri (`android/app/src/main/res/font/*.ttf`):**
   - SIL OFL 1.1 lisanslı 6 statik `.ttf` dosyası eklendi ve doğrulandı (`Plus Jakarta Sans` 500/600/700 Display + `Inter` 400/500/600 UI gövde & `tnum`, 12/12 Türkçe Latin-Extended glif doğrulamalı).
3. **4 Tema Modu (AMOLED Saf Siyah Dahil) & 4 Canlı Renk Paleti (`AppPreferencesStore.kt`, `Color.kt`, `DesignTokens.kt`, `Type.kt`, `Theme.kt`, `MainActivity.kt`, `SettingsScreen.kt` + 8 ekran cilası):**
   - `ThemeMode`: **`Sistem`**, **`Açık`**, **`Koyu`** (`#0B111E` Linear Slate) ve **`Saf Siyah`** (`AMOLED_BLACK`: gerçek `#000000` zemin, `#0A0A0D` kart, `#131318` alt yüzey, `#1F1F26` hairline, dinamik `#000000` edge-to-edge sistem çubukları).
   - `AccentPalette`: **`Kurumsal Kobalt`** *(varsayılan)*, **`Zümrüt Yeşil`**, **`Editoryal Grafit`** ve **`Anadolu Bakır`** *(sıcak `#FAF8F5` açık zemin)* — Ayarlar ekranında 2×2 canlı önizlemeli kartlardan tek dokunuşla anında geçiş.

---

## 3. Doğrulanmış Test, Derleme ve Güvenlik Durumu

- **Python Backend Testleri (`SQLite + PG16`):** Aşama 5.7 tam paket **`117 / 117 PASSED`** (`0` uyarı) + Aşama 5.8 regresyon kontrolü (`tests/test_system.py`, `tests/test_institutions_api_stage5_6.py`) **`11 / 11 PASSED`** (backend şema/API değişikliği yok).
- **Alembic Doğrulaması (`SQLite` & `PostgreSQL 16`):** **`0008_add_listing_reports (head)`** (`alembic check` = **0 fark**).
- **Android Birim Testleri (`.\gradlew.bat :app:testDebugUnitTest --rerun-tasks`):** **`46 / 46 PASSED`** (`0 failures`, `0 errors`, `0 skipped`, `0` Kotlin uyarısı).
- **Android Debug Derlemesi (`.\gradlew.bat :app:assembleDebug`):** **`BUILD SUCCESSFUL`** (`app-debug.apk`, `20.60 MB`).
- **Gizli Dosya & Artifakt Taraması (`git ls-files`):** **`0` yasaklı dosya**.

---

## 4. Sonraki Adımlar (Kullanıcı Onayı Bekleniyor)

1. Onayınızla `feature/stage-5-design-language-oled` (Aşama 5.5 + 5.6 + 5.7 + 5.8) dalı `develop` dalına birleştirilip **`v2.0.0-rc.2`** etiketi oluşturulabilir.
2. Canlı bulut PostgreSQL 16 sunucusu + Firebase (`google-services.json`, `FIREBASE_CREDENTIALS_JSON`) + opsiyonel işlemsel SMTP (`AUTH_MAIL_ENABLED=true`) + yerel upload keystore (`android/keystore.properties`) kurulumunun ardından `develop` &rarr; `main` birleştirilip final **`v2.0.0`** yayını yapılacaktır.
