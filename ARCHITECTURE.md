# ARCHITECTURE.md — Kamu Fırsat Hedef Sistem Mimarisi ve Entegrasyon Planı

**Hedef Yığın:**
- **Android:** Kotlin + Jetpack Compose + Material 3 + Room + Retrofit/OkHttp + Hilt + WorkManager + Firebase Cloud Messaging (FCM)
- **Backend:** Mevcut Python 3.12 tarama/filtreleme motoru (`app/`) + FastAPI JSON REST API (`/api/v1`)
- **Veritabanı:** PostgreSQL 16 + Alembic Migration (mevcut `listings` verisi korunarak)
- **Push Bildirim:** Firebase Cloud Messaging (FCM v1 HTTP API, `firebase-admin`)
- **Geriye Dönük Uyumluluk:** Mevcut Web Yönetim Paneli (Jinja2), CLI, Telegram Bot (`@ogmkpss_bot`) ve SMTP E-posta kanalları çalışmaya devam eder.

---

## 1. Yüksek Seviye Sistem Mimarisi

```mermaid
flowchart LR
    subgraph Sources["Resmî Kamu Kaynakları (61 Kaynak)"]
        KK["Kariyer Kapısı API"]
        ISK["İŞKUR e-Şube"]
        RG["Resmî Gazete"]
        OSYM["ÖSYM"]
        GEN["55 Kurum Duyuru Sayfası"]
        NEWS["Keşif + Resmî Doğrulama"]
    end

    subgraph Backend["Mevcut Python Motoru + FastAPI"]
        WRK["Tarama Worker / Cron\n(pipeline.py + classifier.py + dedup.py)"]
        API["FastAPI Uygulaması (app/main.py)\n• Mevcut SSR Panel (/)\n• Yeni Mobil API (/api/v1/*)"]
        NOTIF["Çok Kanallı Bildirim\n• FCM Push (Android)\n• Telegram Bot (Mevcut)\n• SMTP E-posta (Mevcut)"]
    end

    subgraph Storage["Veri & Mesajlaşma"]
        PG[("PostgreSQL\n(Alembic Migrations)")]
        FCM["Firebase Cloud Messaging"]
    end

    subgraph Mobile["Kamu Fırsat Android (Kotlin + Compose)"]
        UI["Jetpack Compose UI\n(Keşfet, Filtre, Detay, Kayıtlılar, Ayarlar)"]
        REPO["Offline-First Repository\n(Retrofit + Room Cache)"]
        ROOM[("Room Yerel DB")]
    end

    Sources --> WRK
    WRK --> PG
    WRK --> NOTIF
    NOTIF --> FCM
    FCM --> Mobile
    API <--> PG
    Mobile <-->|"HTTPS JSON /api/v1"| API
    UI <--> REPO
    REPO <--> ROOM
```

---

## 2. Mevcut Python Kodunun FastAPI ile Yeniden Yazmadan Entegrasyonu

Mevcut sistemin `app/main.py` dosyası zaten bir **FastAPI** uygulamasıdır. Mevcut tarayıcılar, filtreleyici ve tekilleştirici olduğu gibi korunarak yalnızca katmanlı bir genişletme yapılır:

```text
kpss-takip/
├── app/
│   ├── scrapers/             # KORUNUR (Kariyer Kapısı, İŞKUR, RG, ÖSYM, 55 kurum, Keşif)
│   ├── classifier.py         # KORUNUR (+ yapısal alan çıkarımı eklentisi: provinces[], kpss_codes[], min_score_numeric)
│   ├── dedup.py              # KORUNUR
│   ├── pipeline.py           # KORUNUR (+ PostgreSQL advisory lock + FCM bildirim kancası)
│   ├── notifier.py           # KORUNUR (E-posta)
│   ├── telegram_notifier.py  # KORUNUR (Telegram)
│   ├── notifications/        # YENİ: fcm_notifier.py (kişiselleştirilmiş push + teslimat kaydı)
│   ├── services/             # YENİ: listing_service.py (SSR panel + /api/v1 ortak sorgu katmanı)
│   ├── api/                  # YENİ: FastAPI JSON REST API katmanı
│   │   ├── deps.py           # DB oturumu, cihaz kimlik doğrulama, rate limit
│   │   └── v1/
│   │       ├── router.py     # /api/v1 kök yönlendiricisi
│   │       ├── schemas.py    # Pydantic v2 Request/Response DTO'ları
│   │       ├── listings.py   # İlan listeleme, filtreleme, detay, delta sync
│   │       ├── meta.py       # 81 il, kurumlar, KPSS türleri, kaynak durumu
│   │       ├── devices.py    # Cihaz kaydı, FCM token güncelleme, silme (KVKK)
│   │       ├── preferences.py# Kullanıcı/cihaz filtre ve bildirim tercihleri
│   │       └── bookmarks.py  # Favori / takip edilen ilanlar
│   ├── main.py               # Mevcut SSR route'ları korunur + app.include_router(api_v1_router, prefix="/api/v1")
│   └── migrations/           # YENİ: Alembic şema sürümleri (SQLite -> PostgreSQL uyumlu)
└── android/                  # YENİ (Ayrı klasör / Gradle projesi): Kamu Fırsat Android (Kotlin + Compose)
```

### API ve Worker Ayrımı (Üretim Güvenliği)
- **Web/API Süreci (`RUN_SCHEDULER=false`):** Yalnızca HTTP isteklerini karşılar (yatay ölçeklenebilir, stateless).
- **Worker/Tarayıcı Süreci (`cli.py --scan --notify` veya tek scheduler örneği):** Tarama + sınıflandırma + FCM/Telegram/E-posta dağıtımını yürütür. Eşzamanlı çift çalışmayı önlemek için PostgreSQL `pg_try_advisory_lock` kullanılır.

---

## 3. Veritabanı Mimarisi (PostgreSQL + Geriye Dönük Uyumlu Migration)

### 3.1. Mevcut Tabloların Korunması (`listings`, `processed_documents`, `scan_runs`, `source_status`, `email_logs`)
Mevcut 5 tablodaki hiçbir sütun silinmez veya yeniden adlandırılmaz. `listings` tablosuna yalnızca **eklemeli (nullable/default)** yapısal sütunlar eklenir:

| Yeni Sütun (`listings`) | Tip (PostgreSQL) | Amaç |
| :--- | :--- | :--- |
| `provinces_json` | `JSONB` (default `'[]'`) | 81 il normalize dizisi (ör. `["Ankara", "İstanbul"]` veya `["TÜRKİYE GENELİ"]`) — GIN indeks ile hızlı il filtresi |
| `kpss_codes_json` | `JSONB` (default `'[]'`) | Desteklenen KPSS kodları (ör. `["P94"]`, `["NONE"]`, ileride `["P93", "P3"]`) |
| `education_levels_json` | `JSONB` (default `'[]'`) | Eğitim düzeyleri (`["lise"]`, ileride `["onlisans", "lisans"]`) |
| `min_score_numeric` | `DOUBLE PRECISION` (nullable) | Sayısal taban puan (ör. `70.0`) — "Puanım 68, başvurabileceklerimi göster" filtresi için |
| `has_special_conditions` | `BOOLEAN` (default `false`) | `ATTENTION` ilanlarını hızlı ayırma |
| `updated_at` | `TIMESTAMPTZ` (index) | Android Room delta senkronizasyonu (`?updated_since=...`) için sunucu güncelleme zamanı |

### 3.2. Yeni Çok Kullanıcılı / Android Tabloları

1. **`devices`:**
   - `id` (UUID PK), `device_install_id` (UNIQUE), `auth_token_hash` (SHA-256), `fcm_token` (TEXT, index), `platform` (`android`), `app_version`, `os_version`, `is_active`, `created_at`, `last_seen_at`.
   - *(Opsiyonel sonraki sürüm: Google Sign-In / Firebase Auth eklenirse `user_id` nullable FK olarak bağlanır; ilk sürümde hesap açma zorunluluğu olmadan anında kullanım sağlanır.)*
2. **`device_preferences`:**
   - `device_id` (UUID PK/FK -> `devices.id` ON DELETE CASCADE)
   - `cities_json` (`JSONB`, boş = 81 il Türkiye geneli)
   - `kpss_types_json` (`JSONB`, varsayılan `["P94", "NONE"]`)
   - `user_kpss_score` (`DOUBLE PRECISION`, nullable — puan kısıtı yoksa tümü)
   - `include_special_conditions` (`BOOLEAN`, varsayılan `true`)
   - `notify_new_listings` (`BOOLEAN`, varsayılan `true`)
   - `notify_deadline_3d` (`BOOLEAN`, varsayılan `true`)
   - `notify_deadline_1d` (`BOOLEAN`, varsayılan `true`)
   - `notify_cancellations` (`BOOLEAN`, varsayılan `true`)
   - `digest_hour` (`SMALLINT`, varsayılan `9`), `timezone` (`VARCHAR(64)`, varsayılan `'Europe/Istanbul'`).
3. **`device_bookmarks`:**
   - `device_id` (UUID FK), `listing_id` (INT FK -> `listings.id`), `note` (`TEXT`), `created_at` (`TIMESTAMPTZ`), `PRIMARY KEY (device_id, listing_id)`.
4. **`push_deliveries` (Idempotency & Gönderim Geçmişi):**
   - `id` (`BIGSERIAL PK`), `device_id` (UUID FK), `listing_id` (INT FK, nullable — günlük özet push'ı için), `event_type` (`new_listing` | `daily_digest` | `deadline_3d` | `deadline_1d` | `cancelled`), `event_key` (`VARCHAR(80)` — ör. `2026-12-09`), `fcm_message_id`, `status` (`sent` | `failed` | `token_invalid`), `error`, `sent_at` (`TIMESTAMPTZ`).
   - **Benzersiz Kısıt:** `UNIQUE(device_id, listing_id, event_type, event_key)` — aynı cihaza aynı ilan için çift push gönderilmesini veritabanı düzeyinde imkânsız kılar.

### 3.3. SQLite'tan PostgreSQL'e Sıfır Veri Kayıplı Geçiş
- Aşama 1'de `alembic upgrade head` ile PostgreSQL şeması kurulur.
- Tek seferlik, idempotent `scripts/migrate_sqlite_to_pg.py` betiği `data/kpss.db` içindeki mevcut 209 ilanı, 268 işlenmiş belgeyi, 61 kaynak durumunu ve çalışma/bildirim geçmişini eksiksiz PostgreSQL'e kopyalar; `data/kpss.db` yedeği silinmeden korunur.

---

## 4. Android Uygulaması İçin REST API Sözleşmesi (`/api/v1`)

Tüm yanıtlar UTF-8 JSON döner; tarih/saatler ISO-8601 UTC (`2026-12-09T09:00:00Z`) formatındadır. Hatalar standart `{"error": {"code": "...", "message": "..."}}` yapısındadır.

| Metot & Uç Nokta | Yetki | Amaç |
| :--- | :--- | :--- |
| `GET /api/v1/health` | Açık | Sağlık kontrolü, son tarama zamanı, `min_supported_android_version` |
| `GET /api/v1/meta` | Açık / Cihaz | 81 il listesi, aktif kurumlar, KPSS puan türleri, kategori sayaçları (`A..F`), kaynak sağlık özeti |
| `GET /api/v1/listings` | Açık / Cihaz | Sayfalanmış & filtrelenmiş ilan listesi. Parametreler: `tab` (`active`/`new`/`approaching`/`nokpss`/`attention`/`past`), `city`, `institution`, `kpss_type`, `max_min_score`, `q`, `updated_since` (ISO-8601 delta sync), `sort` (`deadline_asc`/`newest`), `page`, `limit` (max 50) |
| `GET /api/v1/listings/{id}` | Açık / Cihaz | 18 zorunlu alan + `positions[]` (alt kadrolar ve il kontenjanları) + `verification_note` + opsiyonel `raw_text` |
| `POST /api/v1/devices/register` | Açık (Rate-Limited) | `device_install_id` + `fcm_token` kaydeder; imzalı cihaz Bearer token döndürür |
| `PUT /api/v1/devices/fcm-token` | Bearer (Cihaz) | FCM token yenilendiğinde (`onNewToken`) günceller |
| `DELETE /api/v1/devices/me` | Bearer (Cihaz) | Cihaz kaydını, FCM token'ını, tercih ve favorilerini kalıcı siler (KVKK / Play Store veri silme kuralı) |
| `GET / PUT /api/v1/preferences` | Bearer (Cihaz) | İl, KPSS türü, puan ve bildirim tercihlerini okur/günceller |
| `GET /api/v1/bookmarks` | Bearer (Cihaz) | Kullanıcının takip ettiği ilanları listeler |
| `POST / DELETE /api/v1/bookmarks/{listing_id}` | Bearer (Cihaz) | İlanı takibe alır / çıkarır |
| `GET /api/v1/notifications` | Bearer (Cihaz) | Cihaza gönderilen son bildirim geçmişi (uygulama içi bildirim merkezi) |

---

## 5. Android Uygulama Mimarisi (`Kamu Fırsat`)

### Teknoloji ve Katmanlar (MVVM + Clean Architecture + Offline-First)
- **Dil & UI:** Kotlin 2.x, Jetpack Compose, Material 3, Navigation Compose, Pull-to-Refresh, Koyu/Açık tema.
- **Ağ Katmanı:** Retrofit 2 + OkHttp 4 + Kotlinx Serialization (`ignoreUnknownKeys = true` — API geriye dönük uyumluluğu için zorunlu!).
- **Yerel Veritabanı (Room):**
  - `ListingEntity` (sunucudan gelen ilanların çevrimdışı önbelleği; tüm 18 alan + `updatedAt`)
  - `BookmarkEntity` (yerel anında kaydetme + sunucuyla senkron bayrağı `syncState`)
  - `PreferenceEntity` (kullanıcı filtreleri)
  - `SyncMetadataEntity` (`lastSyncedAt` -> `GET /api/v1/listings?updated_since=...` ile düşük veri tüketimli artımlı senkronizasyon)
- **Push Bildirim (FCM):**
  - `KamuFirsatMessagingService`: Yeni ilan, 09.00 günlük özet, son 3 gün / son 1 gün hatırlatma ve iptal bildirimleri için ayrı **Android Notification Channel**'ları (`new_listings`, `deadline_urgent`, `daily_digest`, `status_alerts`).
  - Bildirime tıklanınca **Deep Link** (`kamufirsat://listing/{id}`) ile doğrudan ilgili ilanın 18 alanlı detay ekranı açılır.
- **Arka Plan Senkronizasyonu:** `WorkManager` periyodik önbellek tazeleme (pil dostu, yalnızca ağ bağlıyken).
- **Ekranlar:**
  1. **Ana Sayfa (Keşfet):** Özet kategori çipleri (Tümü, Yeni, Son 3 Gün, Son 1 Gün, KPSS Şartsız, Özel Şartlı, Geçmiş), anlık arama + Kurum / 81 İl / KPSS filtresi.
  2. **İlan Detay Ekranı:** 18 zorunlu alanın tamamı, alt kadro & il kontenjan tablosu, özel şart uyarı kutusu, **"Resmî İlanı Aç"** (Chrome Custom Tabs) ve **"Doğrudan Başvur"** butonları, Favoriye Ekle & Paylaş.
  3. **Takip Ettiklerim (Favoriler):** Kaydedilen ilanlar ve kalan gün geri sayımı (çevrimdışı erişilebilir).
  4. **Ayarlar & Kaynak Durumu:** İl/KPSS/Bildirim tercihleri, taranan resmî kaynakların güncel erişim durumu, açık **Resmî Kaynak Feragatnamesi** (Play Store uyumu) ve veri silme seçeneği.

---

## 6. Push Bildirim Stratejisi (FCM)

- **Günlük 09.00 (`Europe/Istanbul`) Akışı:** Tarama tamamlandığında her aktif cihazın `device_preferences` tercihlerine göre eşleşen yeni ilanlar + son 1/3 gün yaklaşanlar + iptaller hesaplanır; `firebase-admin` `send_each_for_multicast` (500'lük toplu paketler) ile gönderilir.
- **Geçersiz Token Temizliği:** FCM `UNREGISTERED` / `INVALID_ARGUMENT` hatası döndüren cihaz token'ları otomatik olarak `is_active = false` işaretlenir.
- **Veri + Bildirim Yükü:** Deep link için `data: { "type": "listing"|"daily_digest", "listing_id": "123", "screen": "detail" }` alanı her push mesajında bulunur.

---

## 7. Güvenlik ve Uyumluluk Kontrolleri

1. **TLS Zorunluluğu:** Android `network_security_config.xml` yalnızca HTTPS trafiğine izin verir (`cleartextTrafficPermitted="false"`, yalnızca `debug` derlemede yerel `10.0.2.2` emülatörüne izin verilir).
2. **Gizli Anahtar İzolasyonu:** `FIREBASE_CREDENTIALS_JSON` (base64 veya dosya yolu), `DATABASE_URL`, `TELEGRAM_BOT_TOKEN`, `ADMIN_PASSWORD`, `JWT_SECRET` yalnızca sunucu ortam değişkenlerinde saklanır; GitHub'a asla girmez.
3. **Play Store Government Apps Uyumu:** Uygulama adı/açıklaması ve her ekranın alt bilgisinde *"Kamu Fırsat bağımsız bir bilgilendirme uygulamasıdır; hiçbir devlet kurumunu temsil etmez. Tüm ilanlar kamuya açık resmî kaynaklardan doğrulanır"* ibaresi ve tıklanabilir resmî `.gov.tr`/`.edu.tr`/`.bel.tr` linki bulunur.
