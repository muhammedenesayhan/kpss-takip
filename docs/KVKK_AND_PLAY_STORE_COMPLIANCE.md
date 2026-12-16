# KVKK (6698 Sayılı Kanun) ve Google Play Uyum Rehberi — Kamu Fırsat (`v2.0.0-alpha.4`)

**Son Güncelleme:** 10.12.2026 (`Europe/Istanbul`)  
**Kapsam:** Kamu Fırsat REST API Backend (`v2.0.0-alpha.4`) ve gelecek Kamu Fırsat Android Uygulaması (Aşama 5)

> **Hukuki ve Operasyonel Not:** Bu belge teknik veri mimarisini, veri minimizasyonunu ve API düzeyindeki silme/koruma mekanizmalarını tanımlar. Google Play mağaza yayını öncesinde **Google Play Government Apps**, **User Data / Data Safety** ve **Account Deletion** politikalarının yayın tarihindeki en güncel metinleri ayrıca doğrulanmalı; uygulama içi Aydınlatma Metni ile Açık Rıza / Gizlilik Politikası metinleri son hukuki kontrolden geçirilmelidir.

---

## 1. Kişisel Veri Envanteri ve Veri Minimizasyonu

Sistem **yalnızca kamu ilanı takibi ve bildirim eşleştirmesi için zorunlu minimum veriyi** işler; T.C. kimlik numarası, telefon numarası, tam konum (GPS), rehber veya ödeme bilgisi **toplanmaz**.

| Tablo | Tutulan Alanlar | İşleme Amacı | Güvenlik & Minimizasyon Önlemi |
| :--- | :--- | :--- | :--- |
| `users` | `id` (UUID), `email`, `password_hash`, `full_name`, `role`, opsiyonel `kpss_score_type`, `kpss_score`, `preferred_city`, `failed_login_attempts`, `locked_until`, tarihler | Hesap yönetimi, kimlik doğrulama ve kişiselleştirilmiş ilan eşleştirmesi | Parola asla düz metin saklanmaz (**OWASP Argon2id** hash). API yanıtlarında `password_hash` asla dönmez. |
| `user_sessions` | `id`, `user_id`, `jti`, `family_id`, `token_hash`, `is_revoked`, `expires_at`, `user_agent`, `ip_address` | JWT refresh token rotation, tekrar kullanım (reuse) tespiti ve aktif oturum yönetimi | Ham refresh token **asla saklanmaz**; yalnızca **SHA-256** özeti (`token_hash`) tutulur. |
| `user_bookmarks` | `id`, `user_id`, `listing_id`, `note` (<= 500 karakter), `created_at` | Kullanıcının takip ettiği ilanlar ve kişisel notları | IDOR korumalı (`user_id` kapsamlı), hesap silmede `ON DELETE CASCADE`. |
| `user_preferences` | `user_id`, `cities_json`, `kpss_types_json`, `user_kpss_score`, `include_special_conditions`, `notify_*`, `digest_hour`, `timezone` | Bildirim ve ilan listesi filtreleme tercihleri | `Cache-Control: no-store`; hesap silmede `ON DELETE CASCADE`. |
| `devices` | `id`, `user_id`, `device_install_id`, `fcm_token`, `fcm_token_hash`, `platform`, `app_version`, `os_version`, `is_active`, `last_seen_at` | Android cihazlara FCM v1 push bildirimi teslimatı | API yanıtlarında ham `fcm_token` **asla dönmez** (yalnızca `has_fcm_token` ve maskeli `fcm_token_preview`). Geçersiz token'lar (`UNREGISTERED`/`INVALID_ARGUMENT`) otomatik silinir. |
| `push_deliveries` | `id`, `device_id`, `user_id`, `listing_id`, `event_type`, `event_key`, `dedup_key`, `title`, `body`, `status`, `attempt_count`, `claimed_at`, `sent_at` | Çift bildirim engelleme (`UNIQUE`) ve uygulama içi bildirim geçmişi | `GET /api/v1/notifications` yanıtında `fcm_token`, `fcm_message_id`, `dedup_key` ve dahili `error` dönmez. |
| `security_audit_logs` | `id`, `event_type`, `actor_user_id` (UUID metni, FK yok), `target_user_id`, `ip_address`, `request_id`, `status`, `detail_safe`, `created_at` | Bilgi güvenliği denetimi, IDOR/brute-force izleme ve yasal yükümlülük | **PII'siz tasarım:** E-posta, ad soyad, parola, Argon2 hash, JWT, FCM token veya Firebase private key **asla yazılmaz** (`SecretMaskingFilter` ile çift koruma). |

---

## 2. Veri Saklama (Retention) ve KVKK Veri Silme Politikası

Kullanıcıların 6698 sayılı KVKK Madde 7 ve Madde 11 kapsamındaki **silme / yok etme** hakları teknik olarak iki ayrı uç noktayla birbirinden ayrıştırılmıştır:

### 2.1 Cihaz ve Push Verilerinin Silinmesi — `DELETE /api/v1/devices/me`
- **Kapsam:** `?device_install_id=...` verilirse yalnızca ilgili cihaz ve bağlı `push_deliveries` kayıtları; verilmezse (veya `?all_devices=true` ise) kullanıcının **tüm `devices` kayıtları, FCM token'ları ve `push_deliveries` geçmişi** kalıcı olarak silinir.
- **Hesap Korunur (`account_preserved: true`):** Kullanıcının hesabı (`users`), aktif oturumları, favorileri (`user_bookmarks`) ve tercihleri (`user_preferences`) **silinmez**. Kullanıcı yalnızca push bildirimlerinden ve cihaz verilerinden çıkmak istediğinde bu ucu kullanır.
- **IDOR Koruması:** Başka bir kullanıcıya ait `device_install_id` gönderilirse `403 Forbidden` döner ve `idor_denied` denetim kaydı oluşturulur.
- **Cihaz El Değiştirme (Hesap Değişimi):** Aynı fiziksel cihazda başka bir hesapla `POST /api/v1/devices/register` çağrıldığında, önceki sahibin cihaz kaydı ve bağlı `push_deliveries` geçmişi `ON DELETE CASCADE` ile temizlenir (`device_reassigned` audit); önceki kullanıcının bildirim geçmişi yeni kullanıcıya asla görünmez.

### 2.2 Kalıcı Hesap Silme — `DELETE /api/v1/users/me`
- **Doğrulama ve Hız Sınırı:** İstek gövdesinde `{"current_password": "..."}` zorunludur (Argon2id doğrulama; yanlış parola `401`) ve sıkı `5 istek / dakika` hız sınırına tabidir.
- **Atomik Silme ve `ON DELETE CASCADE` Kapsamı:**
  1. Önce `security_audit_logs` tablosuna e-posta/parola/token içermeyen kalıcı `account_deleted` kaydı yazılır (`actor_user_id` yalnızca anonim UUID olarak kalır).
  2. Ardından `users` satırı silinir; veritabanı `ON DELETE CASCADE` kısıtları sayesinde aşağıdaki **tüm kişisel tablolar** tek işlemde kalıcı olarak silinir:
     - `user_sessions` (tüm access/refresh oturum aileleri — eski JWT'ler anında `401` döner)
     - `user_bookmarks` (tüm favori kayıtları ve notlar)
     - `user_preferences` (tüm filtre ve bildirim tercihleri)
     - `devices` (tüm cihaz kurulum kimlikleri ve FCM token'ları)
     - `push_deliveries` (tüm teslimat geçmişi)

### 2.3 Önerilen Saklama Süreleri (Canlı İşletim — Aşama 5)
| Veri Grubu | Önerilen Saklama Süresi | Temizlik Yöntemi |
| :--- | :--- | :--- |
| Aktif kullanıcı hesabı, favoriler, tercihler | Kullanıcı hesabını silene kadar | `DELETE /api/v1/users/me` (anında `ON DELETE CASCADE`) |
| Süresi dolmuş / iptal edilmiş `user_sessions` | `30–90 gün` | Periyodik temizlik görevi (Aşama 5) |
| Pasif / geçersiz `devices` (`is_active=false`) | Token anında silinir; pasif cihaz kaydı `90 gün` | Otomatik token temizliği (aktif) + periyodik temizlik |
| `push_deliveries` teslimat geçmişi | `90–180 gün` (veya cihaz/hesap silinene kadar) | `DELETE /api/v1/devices/me` veya `DELETE /api/v1/users/me` |
| `security_audit_logs` (PII'siz güvenlik kaydı) | `180–365 gün` (yasal güvenlik izi) | Arşivleme / süre sonu silme |
| Şifreli PostgreSQL veritabanı yedekleri | `14–30 gün` (`--retention-days 14`) | `scripts/backup_pg.py` otomatik saklama temizliği |

---

## 3. Google Play *Government Apps* Politikası Uyumu

Kamu Fırsat **resmî bir devlet uygulaması değildir**; kamuya açık resmî kurum duyurularını tek yerden takip etmeyi kolaylaştıran **bağımsız bir bilgilendirme uygulamasıdır**.

1. **Bağımsız Bilgilendirme Feragatnamesi (Disclaimer):**
   - `GET /api/v1/meta`, `GET /api/v1/listings` ve `GET /api/v1/listings/{listing_id}` yanıtlarının tamamı `INDEPENDENT_APP_DISCLAIMER` metnini içerir:
     > *"Kamu Fırsat bağımsız bir bilgilendirme uygulamasıdır; hiçbir devlet kurumunu temsil etmez. Tüm ilanlar kamuya açık resmî kaynaklardan derlenir; başvuru öncesi ilanı mutlaka resmî kaynağından doğrulayınız."*
   - Android uygulamasında (Aşama 5) bu metin **uygulama açılışında, ilan listesi/detayında, Ayarlar > Hakkında ekranında ve Google Play mağaza açıklamasında** açıkça gösterilmelidir.
2. **Doğrulanmış Resmî Kaynak Bağlantısı Zorunluluğu:**
   - Her ilanda `official_url` (`.gov.tr`, `.edu.tr`, `.bel.tr`, `kariyerkapisi.cbiko.gov.tr`, `esube.iskur.gov.tr`, `resmigazete.gov.tr`, `osym.gov.tr` vb.) ve `verified` alanı bulunur.
   - `GET /api/v1/listings/{listing_id}` yanıtındaki `official_source_notice` alanı, doğrulanmamış veya resmî linki eksik ilanları kullanıcıya açık uyarı ile işaretler.
3. **Resmî Kurum Taklidi Yasağı:**
   - Uygulama adı, paketi, simgesi ve mağaza görsellerinde Türkiye Cumhuriyeti Bakanlıkları, ÖSYM, Kariyer Kapısı, İŞKUR veya herhangi bir kamu kurumunun resmî logosu/arması **kullanılmaz**.

---

## 4. Google Play *Data Safety* ve *Account Deletion* Beyan Kontrol Listesi (Aşama 5)

| # | Google Play Gereksinimi | Backend Hazırlık Durumu | Android / Yayın Aksiyonu (Aşama 5) |
| :--- | :--- | :--- | :--- |
| 1 | **Uygulama İçi Hesap Silme** | **HAZIR** (`DELETE /api/v1/users/me` + Argon2id + CASCADE) | Ayarlar > Hesabı Kalıcı Sil ekranı bağlanacak |
| 2 | **Hesap Silmeden Cihaz/Push Verisi Silme** | **HAZIR** (`DELETE /api/v1/devices/me`) | Ayarlar > Cihaz ve Bildirim Verilerini Sil seçeneği bağlanacak |
| 3 | **Harici Web Hesap Silme Sayfası (Play Console URL)** | **PLANLANDI (Aşama 5)** | Play Store *Account Deletion* politikası gereği web üzerinden de hesap silme talebi bağlantısı yayınlanacak |
| 4 | **Aktarım Sırasında Şifreleme (Encryption in Transit)** | **HAZIR** (Üretimde HTTPS + HSTS + TLS `rediss://`) | Android `network_security_config.xml` (`cleartextTrafficPermitted="false"`) |
| 5 | **Toplanan Veri Türleri Beyanı (*Data Safety*)** | **BELGELENDİ** (E-posta, ad, opsiyonel KPSS puanı/şehir, cihaz kurulum ID, FCM token, Google AdMob `AD_ID` + UMP rızası) | Play Console *Data Safety* formuna birebir girilecek |
| 6 | **Gizlilik Politikası ve KVKK Aydınlatma URL'si** | **TASLAK HAZIR** (Bu belge temel alınır) | Canlı alan adında HTTPS Gizlilik Politikası & KVKK Aydınlatma sayfası yayımlanacak |
| 7 | **Güncel Politika Son Kontrolü** | **MANUEL KONTROL ZORUNLU** | Mağaza yayını gününde Google Play *Government Apps* ve *User Data* politikaları son kez doğrulanacak |

---

## 5. Google AdMob, `AD_ID` ve Google Play *Data Safety* (Veri Güvenliği) Uyumu

Kamu Fırsat Android uygulaması, **Google AdMob** ve **Google User Messaging Platform (UMP)** altyapısını veri minimizasyonu ve kullanıcı kontrolü ilkeleriyle uygular:

- **Reklam Kimliği (`AD_ID`) ve İzin:** `AndroidManifest.xml` içinde `com.google.android.gms.permission.AD_ID` tanımlıdır. Reklam kimliği yalnızca Google AdMob SDK tarafından reklam sunumu, sıklık sınırlama ve dolandırıcılık önleme amacıyla işlenir; Kamu Fırsat backend veritabanında **saklanmaz**.
- **Google UMP Rıza Akışı:** İlk açılışta `UserMessagingPlatform` üzerinden rıza durumu sorgulanır. Kullanıcı kişiselleştirilmiş veya kişiselleştirilmemiş reklam seçebilir ve dilediği zaman **Ayarlar** ekranından rıza tercihini güncelleyebilir (`showPrivacyOptionsForm`).
- **Yetkilendirilmiş Satıcı Doğrulaması (`app-ads.txt`):** Backend kökünde `GET /app-ads.txt` (`include_in_schema=False`, `Cache-Control: public, max-age=3600`) yayınlanır; `ADMOB_PUBLISHER_ID` (`^pub-\d{10,20}$`) doğrulandığında `google.com, <pub_id>, DIRECT, f08c47fec0942fa0` satırını döndürür.
- **Google Play *Data Safety* Form Özeti:**
  - *Device or other IDs (Advertising ID / `AD_ID`):* **Collected / Shared with Google AdMob**, Purpose: **Advertising or marketing**, **Analytics**, **Fraud prevention, security, and compliance**; **Encrypted in transit (HTTPS)**; kullanıcı cihaz ayarları ve UMP üzerinden tercih yönetebilir.
  - *App activity / Diagnostics (SDK düzeyinde):* Google Mobile Ads SDK tarafından reklam etkileşimi ve çökme/performans ölçümü için şifreli (TLS) iletilir.
  - Kurulum ve canlıya geçiş adımları için bkz. [docs/ADMOB_SETUP.md](ADMOB_SETUP.md).
