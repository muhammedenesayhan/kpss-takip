# Kamu Fırsat Web Sitesi — Google AdSense Kurulum Kılavuzu

Bu kılavuz, **Kamu Fırsat** halka açık web sitesinde (`https://kamu-firsat-api.onrender.com` veya özel alan adınız) Google AdSense reklamlarını güvenli, KVKK/çerez rızasına uygun ve ücretsiz biçimde etkinleştirme adımlarını özetler.

---

## 1. Google AdSense Başvurusu ve Site Doğrulaması

1. [adsense.google.com](https://www.google.com/adsense) adresinden ücretsiz hesabınızı açın.
2. **Siteler → Yeni site** bölümüne canlı web adresinizi (`https://kamu-firsat-api.onrender.com` veya bağladığınız özel alan adınızı) ekleyin.
   - Sitenizdeki `/legal/privacy`, `/legal/kvkk`, `/merkezi-atama`, `/ilanlar`, `/nitelik-kodlari`, `/sitemap.xml` ve `/ads.txt` sayfaları AdSense inceleme politikalarına hazır durumdadır.
3. Size verilen yayıncı kimliğini (`ca-pub-XXXXXXXXXXXXXXXX`) not alın.

---

## 2. Reklam Birimlerini Oluşturma

AdSense panelinde **Reklamlar → Reklam birimine göre → Görüntülü reklamlar (Display Ads)** altından **Duyarlı (Responsive)** 3 reklam birimi oluşturabilirsiniz:

| Render Ortam Değişkeni | Önerilen Yerleşim | Açıklama |
| :--- | :--- | :--- |
| `ADSENSE_CLIENT_ID` | Genel | `ca-pub-1234567890123456` biçimindeki yayıncı kimliği |
| `ADSENSE_SLOT_HOME` | Ana Sayfa & İlan Listesi | Vitrin kartları arasındaki duyarlı banner (`data-ad-slot`) |
| `ADSENSE_SLOT_CENTRAL` | Merkezi Atama & Nitelik Kodları | Kadro/sözlük üst bölümündeki duyarlı banner |
| `ADSENSE_SLOT_DETAIL` | İlan Detayı, Nitelik Kodu & Rehber | İçerik altındaki duyarlı banner (başvuru butonundan uzak!) |

*(İsteğe bağlı olarak mevcut `SITE_BASE_URL` değerini özel alan adınızla güncelleyebilirsiniz; `canonical`, `/sitemap.xml` ve `/robots.txt` otomatik güncellenir.)*

---

## 3. Render Dashboard Üzerinden Etkinleştirme (Kod Değişikliği Gerektirmez)

1. Render Dashboard → **kamu-firsat-api → Environment** sekmesine girin.
2. Yukarıdaki `ADSENSE_CLIENT_ID` ve `ADSENSE_SLOT_*` değişkenlerini ekleyin (**Add Environment Variable**) ve **Save Changes**'e tıklayın.
3. Sunucu yeniden başladığında:
   - `https://kamu-firsat-api.onrender.com/ads.txt` otomatik olarak şu satırı yayınlar:
     ```text
     google.com, pub-XXXXXXXXXXXXXXXX, DIRECT, f08c47fec0942fa0
     ```
   - `ADSENSE_CLIENT_ID` boşken sayfalarda hiçbir boş reklam kutusu veya hatalı AdSense betiği görünmez; kimlik girildiğinde KVKK çerez rızası barıyla uyumlu biçimde otomatik etkinleşir.

> [!CAUTION]
> **Politika Uyarısı:** Kendi canlı sitenizde çıkan AdSense reklamlarına asla tıklamayın; kendi reklamlarına tıklamak AdSense hesabının kalıcı olarak kapatılmasına yol açar.
