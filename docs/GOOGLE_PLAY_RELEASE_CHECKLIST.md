# Kamu Fırsat `v2.0.0` — Google Play Store Yayın ve Release Kontrol Listesi

**Paket Adı (Application ID):** `com.kamufirsat.app`  
**Hedef SDK:** `minSdk = 26`, `compileSdk = 35`, `targetSdk = 35`  
**Sürüm Adayı:** `2.0.0-rc.1`

---

## 1. Android Release İmzalama Anahtarı (Keystore) Oluşturma

> **KRİTİK GÜVENLİK KURALI:** Oluşturulan `*.jks` dosyası ve `android/keystore.properties` **ASLA GitHub deposuna yüklenmez**. Yalnızca yerel makinenizde ve güvenli çevrimdışı yedekte (şifre yöneticisi / şifreli disk) saklanır.

1. JDK 17 `keytool` ile 2048/4096-bit RSA upload keystore oluşturun:
   ```powershell
   keytool -genkeypair -v `
     -keystore C:\Users\<KULLANICI>\kamu-firsat-upload.jks `
     -alias kamu-firsat-upload `
     -keyalg RSA -keysize 4096 -validity 10000
   ```
2. `android/keystore.properties.example` dosyasını `android/keystore.properties` adıyla kopyalayıp gerçek değerlerinizi yerel olarak doldurun:
   ```properties
   storeFile=C:\\Users\\<KULLANICI>\\kamu-firsat-upload.jks
   storePassword=<GÜÇLÜ_STORE_PAROLASI>
   keyAlias=kamu-firsat-upload
   keyPassword=<GÜÇLÜ_KEY_PAROLASI>
   ```
3. Firebase Console'dan indirdiğiniz gerçek `google-services.json` dosyasını yerel olarak şu yola koyun (`.gitignore` içindedir):
   ```text
   android/app/google-services.json
   ```

---

## 2. İmzalı Release `.aab` (Android App Bundle) Üretimi

```powershell
cd android

# 1) Birim testlerini son kez doğrula
.\gradlew.bat :app:testDebugUnitTest

# 2) Canlı HTTPS üretim API adresiyle imzalı release .aab oluştur
#    (Release derlemesinde HTTP yasaktır; https:// zorunlu + R8 minify & resource shrinking aktif)
.\gradlew.bat :app:bundleRelease -PKAMU_FIRSAT_RELEASE_API_URL=https://api.kamufirsat.app/
```

Üretilen Play Store paketi (Git'e eklenmez):
- `android/app/build/outputs/bundle/release/app-release.aab`

---

## 3. Google Play Console Zorunlu URL'ler ve Politika Kontrol Listesi

### A) Zorunlu Harici HTTPS Sayfaları (FastAPI `/legal/*` Üzerinden Yayında)
Canlı alan adınız (`https://api.kamufirsat.app`) yayına alındığında aşağıdaki üç HTTPS adresini Play Console'a girin:
- **Privacy Policy URL:** `https://api.kamufirsat.app/legal/privacy`
- **Account Deletion URL (Data Safety &rarr; Account Deletion):** `https://api.kamufirsat.app/legal/delete-account`
- **KVKK Aydınlatma Metni (Opsiyonel / Ek Bilgi):** `https://api.kamufirsat.app/legal/kvkk`

### B) Google Play *Government Apps* Politikası Doğrulaması
- [ ] Uygulama adı, paketi (`com.kamufirsat.app`), uygulama simgesi ve mağaza ekran görüntülerinde hiçbir bakanlık, ÖSYM, Kariyer Kapısı, İŞKUR veya kamu kurumunun resmî logosu/arması kullanılmadı.
- [ ] Mağaza açıklamasının ilk paragrafında ve uygulama içinde (Keşfet, İlan Detay, Ayarlar & Hakkında, `/legal/*`) açık feragatname yer alıyor:
  > *"Kamu Fırsat bağımsız bir bilgilendirme uygulamasıdır; hiçbir devlet kurumunu temsil etmez. Tüm ilanlar kamuya açık resmî kaynaklardan doğrulanır."*
- [ ] Her ilanda doğrulanmış resmî kaynak bağlantısı (`official_url`, `.gov.tr` / `.edu.tr` / `.bel.tr`) Chrome Custom Tabs ile açılıyor.
- [ ] Yayın gününde Google Play *Government Apps* politikasının en güncel sürümü son kez kontrol edildi.

### C) Google Play *Data Safety* ve *Account Deletion* Beyanı
- [ ] **Toplanan Veriler:** E-posta, Ad Soyad (hesap yönetimi, isteğe bağlı), Uygulama içi tercihler/favoriler (işlevsellik), Cihaz/Uygulama ID & FCM token (push bildirimleri).
- [ ] **Toplanmayan Veriler:** Konum (GPS), Rehber, Kamera/Mikrofon, Finans/Ödeme, Sağlık verisi = **Hayır**.
- [ ] **Veri Paylaşımı / Reklam:** Üçüncü taraflara veri satışı veya reklam amaçlı paylaşım = **Hayır** (yalnızca FCM bildirim iletimi).
- [ ] **Aktarım Şifrelemesi:** Evet (`cleartextTrafficPermitted="false"`, HTTPS + HSTS).
- [ ] **Hesap ve Veri Silme:** Hem uygulama içinde (**Ayarlar &rarr; Cihaz Verilerini Sil** ve **Ayarlar &rarr; Hesabımı Kalıcı Olarak Sil**) hem harici web URL'si (`/legal/delete-account`) ile desteklenir.

### D) Yayın Öncesi Cihaz / Emülatör Testi
- [ ] Gerçek Android 13+ cihazda `POST_NOTIFICATIONS` izin istemi ve reddedildiğinde uygulamanın çökmeden çalışması doğrulandı.
- [ ] 4 Android Bildirim Kanalı (`new_listings`, `deadline_urgent`, `daily_digest`, `status_alerts`) sistem bildirim ayarlarında görüntülendi.
- [ ] Deep link testleri çalıştırıldı:
  ```bash
  adb shell am start -W -a android.intent.action.VIEW -d "kamufirsat://listing/1" com.kamufirsat.app
  adb shell am start -W -a android.intent.action.VIEW -d "kamufirsat://home" com.kamufirsat.app
  ```
- [ ] Offline (uçak modu) Room önbellek okuması, giriş/çıkış, `DELETE /api/v1/devices/me` (oturum korunur) ve `DELETE /api/v1/users/me` (tam temizlik) doğrulandı.
