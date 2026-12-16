# Google AdMob Kurulum ve Yayın Rehberi — Kamu Fırsat (Android)

Bu rehber, **Kamu Fırsat** Android uygulamasında Google AdMob banner/geçiş (interstitial) reklamlarını ve `app-ads.txt` doğrulamasını güvenli biçimde etkinleştirmek için gereken adımları özetler.

> **KRİTİK POLİTİKA UYARISI (KENDİ REKLAMINA TIKLAMA YASAĞI):**  
> Canlı (release) AdMob reklam birimlerini ekledikten sonra **kendi canlı reklamlarınıza ASLA tıklamayın** ve canlı kimliklerle test yapmayın — bu durum AdMob hesabının askıya alınmasına yol açar.  
> Uygulamanın `debug` derlemesi güvenlik gereği **her zaman Google'ın resmî test kimliklerini** kullanır (`ca-app-pub-3940256099942544~3347511713` vb.); geliştirme ve testlerinizi yalnızca `debug` sürümde veya AdMob test cihazı tanımlayarak yürütün.

---

## 1. Ücretsiz Google AdMob Hesabı Oluşturma ve Uygulama Ekleme

1. [https://admob.google.com](https://admob.google.com) adresinden Google hesabınızla ücretsiz AdMob hesabı oluşturun (ödeme profili ve ülke bilgisi olarak Türkiye seçilebilir).
2. Sol menüden **Uygulamalar > Uygulama Ekle** adımına tıklayın:
   - **Platform:** Android
   - **Uygulama Google Play'de destekleniyor mu?:** Henüz yayında değilse *Hayır* (yayınlandıktan sonra Play Store bağlantısı eşleştirilir).
   - **Uygulama Adı:** `Kamu Fırsat (Android)`
3. Uygulama oluşturulduğunda size verilen **Uygulama Kimliğini** (`ca-app-pub-XXXXXXXXXXXXXXXX~YYYYYYYYYY`) ve hesap ayarlarındaki **Yayıncı Kimliğini** (`pub-XXXXXXXXXXXXXXXX`) not alın.
4. **Reklam Birimleri > Başlayın** ekranından iki reklam birimi oluşturun:
   - **Banner (Uyarlanabilir / Adaptive Banner):** Adı `KamuFirsat_Banner` → kimliği (`ca-app-pub-XXXXXXXXXXXXXXXX/BBBBBBBBBB`) not alın.
   - **Geçiş Reklamı (Interstitial):** Adı `KamuFirsat_Interstitial` → kimliği (`ca-app-pub-XXXXXXXXXXXXXXXX/IIIIIIIIII`) not alın.
5. **Gizlilik ve Mesajlaşma (Privacy & messaging)** sekmesinden Avrupa/AET ve Türkiye kullanıcıları için **GDPR / Kullanıcı Rızası (Google UMP)** mesajını oluşturup yayımlayın. Uygulama Google UMP SDK ile otomatik entegredir.

---

## 2. Android Release Kimliklerini Tanımlama (Gizli — Git'e Eklenmez)

Gerçek AdMob kimlikleri **asla Git deposuna commit edilmez**. Release derlemeleri için iki güvenli yöntemden birini kullanın:

### Yöntem A — Yerel Release Derlemesi (`android/local.properties`)
`android/local.properties` dosyası `.gitignore` içindedir. Dosyanın sonuna aşağıdaki satırları ekleyin:

```properties
KAMU_FIRSAT_ADMOB_ENABLED=true
KAMU_FIRSAT_ADMOB_APP_ID=ca-app-pub-XXXXXXXXXXXXXXXX~YYYYYYYYYY
KAMU_FIRSAT_ADMOB_BANNER_ID=ca-app-pub-XXXXXXXXXXXXXXXX/BBBBBBBBBB
KAMU_FIRSAT_ADMOB_INTERSTITIAL_ID=ca-app-pub-XXXXXXXXXXXXXXXX/IIIIIIIIII
```

> Not: Bu değerler tanımlı değilse `release` derlemesi kırılmaz; geçici olarak Google'ın resmî test kimliklerine düşer.

### Yöntem B — GitHub Actions CI / Release Secrets
GitHub deposunda **Settings > Secrets and variables > Actions** altına aynı isimlerle gizli değişkenleri ekleyin:
- `KAMU_FIRSAT_ADMOB_APP_ID`
- `KAMU_FIRSAT_ADMOB_BANNER_ID`
- `KAMU_FIRSAT_ADMOB_INTERSTITIAL_ID`

Release derlemesi çalışırken Gradle bunları `-PKAMU_FIRSAT_ADMOB_...` veya ortam değişkeni olarak otomatik okur.

---

## 3. Render Üzerinde `app-ads.txt` Aktivasyonu

Google AdMob, uygulamanızın Google Play mağaza sayfasındaki geliştirici web sitesinin kökünde `/app-ads.txt` dosyasını doğrular.

1. Render kontrol panelinde **kamu-firsat-api** servisini açın ve **Environment** sekmesine gidin.
2. Yeni ortam değişkeni ekleyin:
   - **Key:** `ADMOB_PUBLISHER_ID`
   - **Value:** `pub-XXXXXXXXXXXXXXXX` (yalnızca `pub-` ile başlayan 10–20 haneli yayıncı kimliği; `ca-app-` öneki **olmadan**)
3. Değişikliği kaydedip servisin yeniden başlamasını bekleyin.
4. Tarayıcı veya `curl` ile doğrulayın:
   ```bash
   curl -i https://kamu-firsat-api.onrender.com/app-ads.txt
   ```
   Beklenen çıktı (`HTTP 200`, `Cache-Control: public, max-age=3600`):
   ```text
   google.com, pub-XXXXXXXXXXXXXXXX, DIRECT, f08c47fec0942fa0
   ```
5. Google Play Console > **Mağaza ayarları** içinde geliştirici web sitesi olarak `https://kamu-firsat-api.onrender.com` adresini tanımlayın; AdMob 24 saat içinde `app-ads.txt` kaydını doğrular.

---

## 4. Test ve Yayına Alım Kontrol Listesi

- [ ] `debug` derlemesinde yalnızca Google test reklamları görünür (ekranda *"Test Ad"* etiketi).
- [ ] İlk açılışta Google UMP rıza akışı hatasız çalışır; **Ayarlar** ekranından reklam gizlilik tercihleri güncellenebilir.
- [ ] `https://kamu-firsat-api.onrender.com/app-ads.txt` kendi `pub-...` kimliğinizle `DIRECT, f08c47fec0942fa0` döndürür.
- [ ] `https://kamu-firsat-api.onrender.com/legal/privacy` ve `/legal/kvkk` sayfaları Google AdMob & UMP açıklamasını içerir.
- [ ] Google Play Console **Data Safety (Veri Güvenliği)** formunda `Advertising ID (AD_ID)` beyanı işaretlenmiştir (bkz. [KVKK_AND_PLAY_STORE_COMPLIANCE.md](KVKK_AND_PLAY_STORE_COMPLIANCE.md)).
