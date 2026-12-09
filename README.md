# Türkiye Geneli KPSS Ortaöğretim (P94 & Lise) Kamu İlanları Otomatik Takip Sistemi

Türkiye'nin **81 ilinde** yayımlanan kamu personeli, sözleşmeli personel (4/B), memur, sürekli işçi (4/D) ve geçici işçi alım ilanlarını resmî kaynaklardan otomatik tarayan; **lise / ortaöğretim mezunlarının** başvurabileceği (**KPSS P94 — taban puan sınırı olmaksızın** ve **KPSS şartı aranmayan**) tüm kadroları ayıklayan ve her gün saat **09.00'da (`Europe/Istanbul`)** HTML + düz metin e-posta raporu gönderen modüler otomasyon sistemi ve web yönetim paneli.

---

## 1. Sistem Mimarisi

```text
kpss-takip/
├── app/
│   ├── config.py              # .env (gizli) + config/settings.yaml yapılandırma yöneticisi
│   ├── db.py                  # SQLAlchemy 2.0 (SQLite WAL veya PostgreSQL) bağlantısı
│   ├── models.py              # Listing, ProcessedDocument, ScanRun, SourceStatus, EmailLog
│   ├── schemas.py             # Standart RawListing / RawPosition veri modelleri
│   ├── utils.py               # Türkçe karakter (İ/I) normalizasyonu, 81 il, tarih, PDF, robots.txt HTTP istemcisi
│   ├── classifier.py          # KPSS P94 / Lise / KPSS'siz filtreleme, P3-P93 dışlama, 18 alan çıkarımı
│   ├── dedup.py               # Kaynak içi ve kaynaklar arası mükerrer ilan birleştirme
│   ├── notifier.py            # Günlük A..F kategorili HTML + metin e-posta oluşturucu & Gmail/SMTP gönderici
│   ├── pipeline.py            # 11 adımlı tarama, doğrulama, iptal algılama ve raporlama orkestratörü
│   ├── scheduler.py           # APScheduler (09.00 Europe/Istanbul) + sunucu yeniden başlatma telafisi
│   ├── main.py                # FastAPI mobil uyumlu Web Yönetim Paneli + /healthz
│   ├── scrapers/
│   │   ├── kariyerkapisi.py   # Cumhurbaşkanlığı Kariyer Kapısı Kamu İşe Alım API (alt kadro & il kontenjanlı)
│   │   ├── iskur.py           # İŞKUR e-Şube Kamu + Ortaöğretim Açık İş İlanları (81 il)
│   │   ├── resmigazete.py     # T.C. Resmî Gazete Çeşitli İlanlar (PDF/HTML + İptal İlanı algılama)
│   │   ├── osym.py            # ÖSYM KPSS Merkezi Yerleştirme & Tercih Kılavuzları (Tablo-1)
│   │   ├── generic_official.py# 55 doğrulanmış bakanlık, EGM, Jandarma, MSB, Adalet, Sağlık, üniversite, valilik, belediye
│   │   ├── ilangovtr.py       # Basın İlan Kurumu (robots.txt ve erişim kısıtlarına tam uyumlu)
│   │   └── news_discovery.py  # İlan keşif & canlı resmî kaynak (*.gov.tr/*.edu.tr/*.bel.tr) doğrulayıcı
│   └── templates/             # E-posta (email_daily.html) ve Web Paneli şablonları
├── config/
│   ├── settings.yaml          # Alıcı e-posta, saat (09:00), hatırlatma eşikleri, isteğe bağlı kişisel profil
│   └── sources_generic.yaml   # 55 doğrulanmış resmî kamu kurumu duyuru kaynağı (kolayca genişletilebilir)
├── deploy/systemd/            # Linux VPS 7/24 systemd servis birimi (Restart=always)
├── tests/test_system.py       # Birim ve entegrasyon testleri (pytest)
├── Dockerfile                 # Bulut / Docker dağıtım imajı (TZ=Europe/Istanbul)
├── docker-compose.yml         # Tek komutla kalıcı diskli 7/24 kurulum
├── railway.toml               # Railway bulut dağıtım tanımı
├── render.yaml                # Render bulut dağıtım tanımı
├── .env.example               # Gizli ortam değişkenleri şablonu
└── cli.py                     # Komut satırı yönetim aracı
```

---

## 2. %100 Ücretsiz 7/24 Kurulum: Telegram Bot + GitHub Actions (Önerilen)

Kredi kartı gerekmeden, bilgisayarınız kapalıyken de her gün **09.00 (`Europe/Istanbul`)**'da telefonunuza Telegram bildirimi gelmesi için 3 adımlık kurulum:

### Adım 1 — 30 Saniyede Telegram Botu ve Chat ID Alma
1. Telegram'da arama çubuğuna **`@BotFather`** yazın ve sohbeti başlatın.
2. `/newbot` yazın &rarr; Botunuza bir isim (ör. `KPSS İlan Takip`) ve `bot` ile biten kullanıcı adı (ör. `kpss_ilan_takip_bot`) verin.
3. `@BotFather` size **`1234567890:AAF...`** şeklinde bir **`TELEGRAM_BOT_TOKEN`** verecek; bunu kopyalayın.
4. Yeni oluşturduğunuz botun linkine tıklayıp **`BAŞLAT (Start)`** düğmesine basın *(bot size mesaj atabilmesi için ilk mesajı sizin başlatmanız gerekir)*.
5. Kendi **`TELEGRAM_CHAT_ID`** numaranızı öğrenmek için Telegram'da **`@userinfobot`** (veya **`@raw_data_bot`**) sohbetini başlatın; ekranda çıkan **`Id`** sayısını (ör. `987654321`) kopyalayın.

### Adım 2 — GitHub Deposu Oluşturma ve Secret Ekleme
1. [github.com](https://github.com) üzerinde **Private (Özel)** bir depo oluşturun (ör. `kpss-takip`) ve bu klasördeki dosyaları yükleyin.
2. Depoda **Settings &rarr; Secrets and variables &rarr; Actions &rarr; New repository secret** yoluna gidip şu iki gizli anahtarı ekleyin:
   - `TELEGRAM_BOT_TOKEN` &rarr; `@BotFather`'dan aldığınız token
   - `TELEGRAM_CHAT_ID` &rarr; Kendi sayısal Chat ID'niz
3. *(İsteğe bağlı)* Aynı anda e-posta da almak isterseniz `SMTP_USER`, `SMTP_PASSWORD` ve `MAIL_TO` secret'larını ekleyebilirsiniz.

### Adım 3 — İlk Canlı Testi Başlatma
1. GitHub deponuzda üst menüden **Actions** sekmesine tıklayın.
2. Sol taraftan **Gunluk KPSS Ortaogretim Kamu Ilanlari (09.00 TR)** iş akışını seçin.
3. Sağ üstteki **Run workflow** düğmesine basıp önce `test` (bağlantı testi), ardından `full` (gerçek tarama + günlük rapor) ile anında telefonunuzda bildirimi doğrulayın!

Bundan sonra bilgisayarınız kapalı olsa bile her sabah **09.00** civarında telefonunuza otomatik bildirim gelecektir.

---

## 2B. İsteğe Bağlı Yerel Çalıştırma ve Gmail E-posta Bağlantısı

### Adım 1 — Gmail Uygulama Şifresi Alma (İsteğe Bağlı)
Gmail hesabınızın normal şifresini **kullanmayınız**. Google hesabınızda:
1. **Google Hesabım &rarr; Güvenlik** sayfasına gidin ve **2 Adımlı Doğrulama**'nın açık olduğundan emin olun.
2. Arama kutusuna **Uygulama Şifreleri (App Passwords)** yazın.
3. Uygulama adına `KPSS İlan Takip` yazıp **Oluştur**'a tıklayın.
4. Ekranda çıkan **16 haneli şifreyi** kopyalayın.

### Adım 2 — `.env` Dosyasını Oluşturma
Proje klasöründeki `.env.example` dosyasını `.env` adıyla kopyalayıp kendi bilgilerinizle doldurun:

```ini
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_SECURITY=starttls
SMTP_USER=gonderici.hesabiniz@gmail.com
SMTP_PASSWORD=abcdabcdabcdabcd

ADMIN_USERNAME=admin
ADMIN_PASSWORD=guclu-panel-sifreniz

DATABASE_URL=sqlite:///data/kpss.db
RUN_SCHEDULER=true
CATCH_UP_MISSED_RUN=true
```

### Adım 3 — Alıcı E-posta Adresini Tanımlama
`config/settings.yaml` dosyasındaki `notification.recipients` alanına raporun gelmesini istediğiniz e-posta adresinizi yazın (veya `.env` içine `MAIL_TO=sizin.adresiniz@gmail.com` ekleyin):

```yaml
notification:
  recipients:
    - sizin.adresiniz@gmail.com
```

### Adım 4 — Çalıştırma ve Test Komutları

```powershell
# Bağımlılıkları kurun
pip install -r requirements.txt

# Birim ve entegrasyon testlerini çalıştırın
python -m pytest -v

# Canlı tarama yapın ve e-posta HTML önizlemesi üretin
python cli.py --scan --preview-email

# Canlı test e-postası gönderin
python cli.py --send-email

# Web yönetim panelini ve 09.00 otomatik zamanlayıcısını başlatın (http://localhost:8000)
python cli.py --serve
```

---

## 3. 7/24 Bulut Sunucusu Seçenekleri ve Maliyet Karşılaştırması

Bilgisayarınız kapalıyken de sistemin her sabah **09.00 (`Europe/Istanbul`)**'da aksamadan çalışması ve yönetim paneline her yerden erişilebilmesi için başlıca bulut seçeneklerinin karşılaştırması:

| Platform | Önerilen Plan | Yaklaşık Aylık Maliyet | Kalıcı Veritabanı | 7/24 Kesintisiz Zamanlayıcı | Kurulum Kolaylığı | Değerlendirme |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1. Linux VPS** *(Hetzner CX22 / Netcup / DigitalOcean)* | 2 vCPU, 4 GB RAM, 40 GB SSD | **~3.80 € – 4.50 € / ay** *(~140–170 TL)* | Tam yerel SSD (`SQLite` veya `PostgreSQL`) | **Tam 7/24** (`docker compose` / `systemd`, uyku modu yok) | Orta (10 dk SSH + `docker compose up -d`) | **En Ekonomik & En Güvenilir Uzun Vadeli Seçenek** |
| **2. Railway** (`railway.toml` hazır) | Hobby Plan + 1 GB Volume | **~$5.00 / ay** *(sabit taban kredi dahil)* | Kalıcı Volume (`/app/data`) veya Railway Postgres | **Tam 7/24** (konteyner uyumaz, yeniden başlatmada otomatik devam) | **Çok Kolay** (GitHub bağla &rarr; Env gir &rarr; Deploy) | **Sunucu Yönetmek İstemeyenler İçin En Pratik Seçenek** |
| **3. Render** (`render.yaml` hazır) | Starter Web Service + 1 GB Disk | **~$7.25 / ay** *($7 servis + $0.25 disk)* *(Not: Free plan 15 dk sonra uyuduğu için 09.00 zamanlayıcısına uygun değildir)* | Kalıcı Disk (`/app/data`) | Starter planda 7/24 | Çok Kolay | Kolay ama Railway ve VPS'ten daha pahalı |
| **4. Google Cloud** | Cloud Run + Cloud Scheduler + Cloud SQL / GCE `e2-micro` | **$0 – $9 / ay** (`e2-micro` ABD bölgesinde Free Tier; TR/AB bölgesinde ~$7–9) | GCE diskinde kalıcı; Cloud Run'da harici DB gerekir | Evet (Cloud Scheduler veya GCE VM) | Orta–Zor (IAM, faturalama, ağ ayarları) | Kurumsal seviye ama başlangıç kurulumu karmaşık |
| **5. AWS** | Lightsail ($5) veya EC2 `t4g.micro` | **$5.00 – $8.50 / ay** (12 ay yeni hesap ücretsiz katmanı sonrası) | Kalıcı EBS/Lightsail diski | Tam 7/24 | Orta–Zor | Lightsail $5 iyi bir alternatif, standart EC2 kurulumu daha zahmetli |

### Başlangıç İçin Net Öneri
- **En kolay kurulum (kod/sunucu bakımı olmadan 5 dakikada 7/24):** **Railway Hobby (~$5/ay)** — projedeki `railway.toml` ve `Dockerfile` ile doğrudan çalışır; `/app/data` dizinine bir Volume bağlayıp `.env` değişkenlerini girmeniz yeterlidir.
- **En düşük maliyet + tam kontrol (7/24):** **Hetzner Cloud VPS (~3.8–4.5 €/ay, Ubuntu 24.04)** — sunucuya bağlanıp tek komutla ayağa kaldırabilirsiniz:
  ```bash
  docker compose up -d --build
  ```
  `restart: unless-stopped` ve `CATCH_UP_MISSED_RUN=true` sayesinde sunucu yeniden başlasa bile konteyner kendiliğinden açılır ve kaçırılmış 09.00 çalışması varsa otomatik telafi eder.
