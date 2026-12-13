# PROJECT_STATUS.md — Kamu Fırsat (Güncel Proje Durumu)

**Son Güncelleme:** 13.12.2026 (`Europe/Istanbul`)  
**Proje:** Kamu Fırsat (Python FastAPI/PostgreSQL Backend + Native Android Kotlin/Jetpack Compose Uygulaması)  
**Aktif Aşama:** **Aşama 5.6 — `DESIGN.md` Tasarım Sistemi & Kurum Odaklı Ana Sayfa / Kurum Detay (`feature/stage-5-institution-hub-design` — Doğrulandı, `develop` Birleştirme Onayı Bekliyor)**

---

## 1. Git, Branch ve Sürüm Durumu

| Alan | Güncel Durum |
| :--- | :--- |
| **GitHub Deposu** | `muhammedenesayhan/kpss-takip` (`private`) |
| **Kararlı Üretim Dalı (`main`)** | `main@b46ed727` — Git tag & GitHub Release: **`v1.0.0`** *(dokunulmadan korunuyor; final `v2.0.0` yalnızca canlı bulut doğrulaması ve açık onay ile birleştirilecek)* |
| **Entegrasyon Dalı (`develop`)** | `develop@e31364d` — **`v2.0.0-rc.1`** Release Candidate *(henüz dokunulmadı; Aşama 5.5 + 5.6 birleştirme onayı bekliyor)* |
| **Aktif Aşama 5.6 Dalı** | `feature/stage-5-institution-hub-design` *(Aşama 5.5 `feature/stage-5-ux-auth-recovery@0a8fd10` tabanından dallandı; Python CI + Android CI yeşil)* |

---

## 2. Aşama 5.6 Kapsamında Tamamlanan Tasarım Sistemi ve Kurum Odaklı Mimari

1. **`DESIGN.md` Tasarım Sistemi & Android Tema Token'ları (`DESIGN.md`, `ui/theme/Color.kt`, `Type.kt`, `DesignTokens.kt`, `Theme.kt`):**
   - `VoltAgent/awesome-design-md` iki katmanlı formatında YAML front matter token'ları ve 9 kanonik tasarım bölümü oluşturuldu.
   - Açık/koyu tema WCAG AA renkleri, `tnum` tipografi ölçeği, `4dp` boşluk ölçeği ve `1dp` border-first kart stili Android Compose temasına aktarıldı.
2. **Backend Kurum Gruplama ve Kurum Detay API'si (Yeni Migrasyon Gerektirmeden):**
   - `GET /api/v1/institutions`: Ana ilanları kurum bazında gruplar, ilan/pozisyon/kontenjan/il özetini döndürür (filtre, sıralama ve sayfalama destekli).
   - `GET /api/v1/institutions/detail?name=...`: Türkçe ve `/` içeren kurum adlarında güvenli eşleşmeyle özet, ayrı `positions[]`, ayrı `provinces[]` (`TÜRKİYE GENELİ` üstte + alfabetik) ve `listings[]` döndürür (OpenAPI toplam **34** yol).
3. **Android Yenilenmiş Ana Sayfa & Yeni Kurum Detay Ekranı (`InstitutionGrouper.kt`, `DiscoverScreen.kt`, `InstitutionDetailScreen.kt`):**
   - Ana sayfa varsayılan **Kurumlar** görünümünde her kurumu sade 3 satırlı `InstitutionCard` ile listeler (`Kurumlar | Tüm İlanlar` seçicisi + Infinite Scroll + çevrimdışı Room `InstitutionGrouper`).
   - Kuruma girildiğinde açılan `InstitutionDetailScreen` üzerinde **Pozisyonlar (N)** ve **İller (M)** ayrı sekmelerde listelenir; bir ile dokunulduğunda pozisyonlar o ile göre süzülür, pozisyona dokunulduğunda 18 alanlı `ListingDetailScreen` açılır.

---

## 3. Doğrulanmış Test, Derleme ve Güvenlik Durumu

- **Python Backend Testleri (`python -m pytest -v`, SQLite + PG16):** **`111 / 111 PASSED`** (`0 failed`, `0 skipped`, `0 warnings`).
- **Alembic Doğrulaması (`SQLite` & `PostgreSQL 16`):** **`0007_add_auth_action_tokens (head)`** (`alembic check` = **0 fark**; yeni migrasyon eklenmedi).
- **Android Birim Testleri (`.\gradlew.bat :app:testDebugUnitTest`):** **`34 / 34 PASSED`** (`0 failures`, `0 errors`, `0 skipped`, `0` Kotlin uyarısı).
- **Android Debug Derlemesi (`.\gradlew.bat :app:assembleDebug`):** **`BUILD SUCCESSFUL`** (`app-debug.apk`, `19.77 MB`).
- **Gizli Dosya & Artifakt Taraması (`git ls-files`):** **`0` yasaklı dosya**.

---

## 4. Sonraki Adımlar (Kullanıcı Onayı Bekleniyor)

1. Onayınızla `feature/stage-5-institution-hub-design` (Aşama 5.5 + 5.6) dalı `develop` dalına birleştirilip **`v2.0.0-rc.2`** etiketi oluşturulabilir.
2. Canlı bulut PostgreSQL 16 sunucusu + Firebase (`google-services.json`, `FIREBASE_CREDENTIALS_JSON`) + opsiyonel işlemsel SMTP (`AUTH_MAIL_ENABLED=true`) + yerel upload keystore (`android/keystore.properties`) kurulumunun ardından `develop` &rarr; `main` birleştirilip final **`v2.0.0`** yayını yapılacaktır.
