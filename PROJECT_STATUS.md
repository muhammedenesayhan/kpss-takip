# PROJECT_STATUS.md — Kamu Fırsat (Güncel Proje Durumu)

**Son Güncelleme:** 13.12.2026 (`Europe/Istanbul`)  
**Proje:** Kamu Fırsat (Python FastAPI/PostgreSQL Backend + Native Android Kotlin/Jetpack Compose Uygulaması)  
**Aktif Aşama:** **Release Candidate `v2.0.0-rc.2` (`develop`) — Aşama 5.5–5.9 Birleştirildi, Canlı Bulut Render + PostgreSQL (`0008`) & İmzalı Android Release APK Doğrulanıyor**

---

## 1. Git, Branch ve Sürüm Durumu

| Alan | Güncel Durum |
| :--- | :--- |
| **GitHub Deposu** | `muhammedenesayhan/kpss-takip` (`private`) |
| **Kararlı Üretim Dalı (`main`)** | `main@b46ed727` — Git tag & GitHub Release: **`v1.0.0`** *(dokunulmadan korunuyor; final `v2.0.0` yalnızca canlı bulut doğrulaması ve açık onay ile birleştirilecek)* |
| **Entegrasyon Dalı (`develop`)** | `develop` — **`v2.0.0-rc.2`** Release Candidate *(Aşama 5.5 + 5.6 + 5.7 + 5.8 + 5.9 birleştirildi; Python CI + Android CI + Render canlı dağıtımı doğrulanıyor)* |
| **Son Özellik Dalı** | `feature/stage-5-institution-logos` *(`develop@v2.0.0-rc.2` içine `--no-ff` ile birleştirildi)* |

---

## 2. Aşama 5.9 Kapsamında Tamamlanan Resmî Kurum Logoları (Backend + Android Coil)

1. **Backend Kurum Alan Adı, Kategori & Doğrulanmış Yüksek Çözünürlüklü Logo Çözümleyici (`app/schemas/institution.py`, `app/services/institution_service.py` — Yeni Migrasyon Yok):**
   - `InstitutionSummaryResponse` şemasına geriye dönük uyumlu `official_domain: str = ""`, `logo_url: str = ""` ve `institution_category: str = "public"` (10 kategori) alanları eklendi (`GET /api/v1/institutions` ve `GET /api/v1/institutions/detail`).
   - 50+ Türk kamu kurumu/üniversite için Türkçe duyarlı (`tr_lower`) alan adı eşlemesi + `kariyerkapisi.gov.tr`/`turkiye.gov.tr`/`resmigazete`/`ilan.gov.tr`/`esube.iskur` toplayıcı filtrelemesi + 40 canlı doğrulanmış yüksek çözünürlüklü SVG/PNG (`>=250px`) kurum logosu kataloğu (sıfır bulanık favicon).
2. **Android Coil Compose + Coil SVG & `InstitutionLogoBadge` (`libs.versions.toml`, `KamuFirsatApplication.kt`, `InstitutionDtos.kt`, `InstitutionGrouper.kt`, `InstitutionLogoBadge.kt`, `DiscoverScreen.kt`, `InstitutionDetailScreen.kt`, `CommonComponents.kt`):**
   - `coil-compose:2.7.0` + `coil-svg:2.7.0` (`SvgDecoder.Factory()`) eklendi; `InstitutionLogoBadge` katı `https://` kontrolü + `<64px` anti-blur kapısıyla keskin logoyu `#FFFFFF` iç zemin + `1dp` `hairline` içinde sunar (Açık, Koyu ve AMOLED `#000000` okunaklılığı), aksi durumda kategoriye özel keskin Material vektör amblemine veya monograma düşer.
   - `InstitutionCard` (`44dp`), `InstitutionHeroCard` (`52dp`) ve `ListingSummaryCard` (`32dp`) bileşenlerine sol kurum logosu eklendi; `InstitutionGrouper` çevrimdışı Room kayıtları için de kategori/alan adı/logo çözümü yapar.

---

## 3. Doğrulanmış Test, Derleme ve Güvenlik Durumu

- **Python Backend Testleri (`SQLite + PG16`):** Hedefli Aşama 5.9 + regresyon (`tests/test_institutions_api_stage5_6.py`, `tests/test_system.py`) **`12 / 12 PASSED`** (`0` uyarı) + tam CI paketi **`118 / 118 PASSED`**.
- **Alembic Doğrulaması (`SQLite` & `PostgreSQL 16`):** **`0008_add_listing_reports (head)`** (`alembic check` = **0 fark**; yeni migrasyon yok).
- **Android Birim Testleri (`.\gradlew.bat :app:testDebugUnitTest --rerun-tasks`):** **`47 / 47 PASSED`** (`0 failures`, `0 errors`, `0 skipped`, `0` Kotlin uyarısı).
- **Android Debug Derlemesi (`.\gradlew.bat :app:assembleDebug`):** **`BUILD SUCCESSFUL`** (`app-debug.apk`, `20.94 MB`).
- **Gizli Dosya & Artifakt Taraması (`git ls-files`):** **`0` yasaklı dosya**.

---

## 4. Sonraki Adımlar (Final `v2.0.0` Yayını İçin Kullanıcı Onayı Bekleniyor)

1. `develop@v2.0.0-rc.2` üzerinde canlı bulut API (`https://kamu-firsat-api.onrender.com`), Alembic `0008` ve imzalı Android Release APK saha testlerinin tamamlanması.
2. Google Play Console dahili/kapalı test doğrulamasının ardından açık kullanıcı onayıyla `develop` &rarr; `main` birleştirilip final **`v2.0.0`** yayını yapılacaktır (`main@b46ed727` / `v1.0.0` dokunulmadan korunur).
