# Kamu Fırsat REST API v1 Referans Dokümanı (`v2.0.0-rc.2`)

Bu belge, **Aşama 2–5.9** kapsamında `develop@v2.0.0-rc.2` sürümünde birleştirilen Kamu Fırsat FastAPI backend katmanının tüm **37** `/api/v1/*` ve kök sağlık uç noktalarını, standart hata yapısını, hız sınırlarını (tek-süreç ve çoklu-worker Redis adaptörü), parola sıfırlama ve e-posta doğrulama akışını, kurum bazlı gruplama ve yüksek çözünürlüklü kurum logosu/kategori alanlarını, hatalı ilan bildirimi ve admin moderasyon uçlarını, KVKK veri silme ayrımını, Android FCM push yük sözleşmesini ve Native **Android (Kotlin + Retrofit/OkHttp)** istemcisi için güvenli JWT yenileme akışını tanımlar.

- **Temel Yol:** `/api/v1` (`API_V1_PREFIX` ile yapılandırılabilir)
- **İçerik Türü:** `application/json; charset=utf-8`
- **Kimlik Doğrulama Şeması:** `Authorization: Bearer <access_token>` (`HTTPBearer`, JWT `HS256` varsayılan)
- **OpenAPI / Swagger:** Geliştirmede `/docs`, `/redoc`, `/openapi.json` açıktır; `APP_ENV=production` iken varsayılan olarak **kapalıdır (`404`)**. Eski Jinja2 SSR yönetim paneli rotaları (`/dashboard`, `/sources`, `/actions/*`, `/email-preview`, `/healthz`) ile kamuya açık Play Store yasal HTML sayfaları (`/legal/privacy`, `/legal/kvkk`, `/legal/delete-account`) OpenAPI şemasından izoledir (`include_in_schema=False`).

---

## 1. Uç Nokta Özeti

| Metot | Yol | Yetki / Rol | Rate Limit (varsayılan) | Başarı Kodu | Açıklama |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `GET` | `/` | Herkese açık | Yok | `200 OK` | API kök servis özeti (`Accept: text/html` gelirse eski yönetim panelini açar) |
| `GET` | `/health` | Herkese açık | Muaf | `200 OK` | Uygulama canlılık kontrolü |
| `GET` | `/api/v1/health` | Herkese açık | Muaf | `200 OK` | API v1 sürüm sağlık kontrolü |
| `GET` | `/api/v1/health/database` | Herkese açık | Muaf | `200` / `503` | Veritabanı `SELECT 1` sağlık kontrolü (parola/URL içermez) |
| `POST` | `/api/v1/auth/register` | Herkese açık | `5 / dk` | `201 Created` | Yeni kullanıcı kaydı (`role` sunucu tarafından daima `"user"` atanır) |
| `POST` | `/api/v1/auth/login` | Herkese açık | `10 / dk` | `200 OK` | Argon2id giriş + brute-force koruması; JWT access + refresh çifti üretir |
| `POST` | `/api/v1/auth/refresh` | Refresh Token (gövdede) | `20 / dk` | `200 OK` | Refresh token rotation + reuse detection (tekrar kullanımda tüm aile iptali) |
| `POST` | `/api/v1/auth/logout` | Bearer (`user`/`admin`) | `120 / dk` | `200 OK` | Mevcut oturum ailesini iptal eder (access + refresh geçersizleşir) |
| `POST` | `/api/v1/auth/logout-all` | Bearer (`user`/`admin`) | `120 / dk` | `200 OK` | Kullanıcının tüm aktif oturum ve refresh token ailelerini iptal eder |
| `GET` | `/api/v1/auth/sessions` | Bearer (`user`/`admin`) | `120 / dk` | `200 OK` | Yalnızca oturum açmış kullanıcının aktif oturumlarını listeler |
| `DELETE` | `/api/v1/auth/sessions/{session_id}` | Bearer (Sahip) | `120 / dk` | `200 OK` | IDOR korumalı tekil oturum sonlandırma (başka kullanıcı oturumunda `403`) |
| `POST` | `/api/v1/auth/password-reset/request` | Herkese açık | `3 / dk` | `200 OK` | Parola sıfırlama talebi (user enumeration korumalı tek tip yanıt; izole `AUTH_MAIL_ENABLED` taşıyıcısı) |
| `POST` | `/api/v1/auth/password-reset/confirm` | Herkese açık | `5 / dk` | `200 OK` | Tek kullanımlık SHA-256 kodla Argon2id parola sıfırlama, tüm oturum iptali ve brute-force kilit sıfırlama |
| `POST` | `/api/v1/auth/email-verification/request` | Bearer (`user`/`admin`) | `3 / dk` | `200 OK` | E-posta doğrulama kodu üretir (zaten doğrulanmış hesapta idempotent yanıt) |
| `POST` | `/api/v1/auth/email-verification/confirm` | Herkese açık | `5 / dk` | `200 OK` | Tek kullanımlık SHA-256 doğrulama koduyla `is_verified = true` günceller |
| `GET` | `/api/v1/users/me` | Bearer (`user`/`admin`) | `120 / dk` | `200 OK` | Oturum açmış kullanıcının kendi profili (`password_hash` hariç) |
| `PATCH` | `/api/v1/users/me` | Bearer (`user`/`admin`) | `120 / dk` | `200 OK` | Güvenli profil alanlarını günceller (`extra="forbid"` mass-assignment engeli) |
| `POST` | `/api/v1/users/me/password` | Bearer (`user`/`admin`) | `5 / dk` | `200 OK` | Mevcut parolayı doğrular, Argon2id ile günceller, diğer oturumları iptal eder |
| `DELETE` | `/api/v1/users/me` | Bearer (`user`/`admin`) | `5 / dk` | `200 OK` | KVKK kalıcı hesap silme (Argon2id doğrulama zorunlu, tüm veriler CASCADE silinir, `account_deleted` audit) |
| `POST` | `/api/v1/devices/register` | Bearer (`user`/`admin`) | `120 / dk` | `201` / `200` | Android cihaz kaydı / idempotent güncelleme (hesap değişiminde eski geçmiş temizlenir; ham token dönmez) |
| `PUT` | `/api/v1/devices/fcm-token` | Bearer (Sahip) | `120 / dk` | `200 OK` | Kullanıcının kendi cihazının FCM token'ını günceller (IDOR korumalı; başka kullanıcı: `403`) |
| `GET` | `/api/v1/devices` | Bearer (`user`/`admin`) | `120 / dk` | `200 OK` | Kullanıcının kayıtlı cihaz listesi (yalnızca `has_fcm_token` ve maskeli `fcm_token_preview`) |
| `DELETE` | `/api/v1/devices/me` | Bearer (Sahip) | `120 / dk` | `200 OK` | KVKK cihaz & push verisi silme (`?device_install_id=...` veya tüm cihazlar; hesap korunur) |
| `GET` | `/api/v1/notifications` | Bearer (`user`/`admin`) | `120 / dk` | `200 OK` | Kullanıcının sayfalanmış bildirim geçmişi (ham token ve iç hata detayı dönmez) |
| `GET` | `/api/v1/listings` | Herkese açık + Opsiyonel Bearer | `120 / dk` | `200 OK` | Ana ilan listeleme, Türkçe filtreleme, delta sync (`updated_since`) ve sayfalama |
| `GET` | `/api/v1/listings/{listing_id}` | Herkese açık + Opsiyonel Bearer | `120 / dk` | `200 OK` | Tüm ilan detayları, `positions[]`, resmî kaynak bildirimi ve opsiyonel `raw_text` |
| `POST` | `/api/v1/listings/{listing_id}/report` | Herkese açık + Opsiyonel Bearer | `5 / dk` | `201 Created` | Hatalı/kırık/iptal ilan bildirimi (`ip_hash` SHA-256 saklanır, yanıtta dönmez) |
| `GET` | `/api/v1/institutions` | Herkese açık | `120 / dk` | `200 OK` | Ana ilanları kurum bazında gruplar (ilan/pozisyon sayısı, il kapsamı, en yakın son başvuru, `official_domain`/`logo_url`/`institution_category`, sayfalama) |
| `GET` | `/api/v1/institutions/detail` | Herkese açık + Opsiyonel Bearer | `120 / dk` | `200` / `404` | Seçilen kurum (`?name=...`) için özet (`official_domain`/`logo_url`/`institution_category` dahil), ayrı `positions[]`, ayrı `provinces[]` ve `listings[]` |
| `GET` | `/api/v1/meta` | Herkese açık | `120 / dk` | `200 OK` | 81 il, KPSS türleri, aktif kurumlar, sekme sayaçları, son tarama & kaynak özeti |
| `GET` | `/api/v1/bookmarks` | Bearer (`user`/`admin`) | `120 / dk` | `200 OK` | Yalnızca oturum açmış kullanıcının favorileri (sayfalanmış, `no-store`) |
| `POST` | `/api/v1/bookmarks/{listing_id}` | Bearer (`user`/`admin`) | `120 / dk` | `201 Created` | İlanı favorilere ekle (opsiyonel `{"note": "..."}`, mükerrer: `409`, yok: `404`) |
| `PATCH` | `/api/v1/bookmarks/{listing_id}` | Bearer (Sahip) | `120 / dk` | `200 OK` | Kullanıcının kendi favori notunu güncelle (IDOR korumalı; başkası: `404`) |
| `DELETE` | `/api/v1/bookmarks/{listing_id}` | Bearer (Sahip) | `120 / dk` | `200 OK` | Kullanıcının kendi favorisini sil (IDOR korumalı; başkası: `404`) |
| `GET` | `/api/v1/preferences` | Bearer (`user`/`admin`) | `120 / dk` | `200 OK` | Kullanıcının filtre & bildirim tercihleri (yoksa güvenli varsayılanlar, `no-store`) |
| `PUT` | `/api/v1/preferences` | Bearer (`user`/`admin`) | `120 / dk` | `200 OK` | 81 il, KPSS, puan, bildirim bayrakları, özet saati (0–23) ve IANA zaman dilimini kaydet |
| `GET` | `/api/v1/admin/users` | Bearer (`admin`) | `120 / dk` | `200 OK` | Sayfalanmış kullanıcı listesi (`page`, `page_size`, `role`, `is_active`) |
| `GET` | `/api/v1/admin/users/{user_id}` | Bearer (`admin`) | `120 / dk` | `200 OK` | Tekil kullanıcı detayı (`password_hash` hariç) |
| `PATCH` | `/api/v1/admin/users/{user_id}/role` | Bearer (`admin`) | `120 / dk` | `200 OK` | Kullanıcı rolünü `user`/`admin` yapar (admin kendi rolünü düşüremez: `400`) |
| `PATCH` | `/api/v1/admin/users/{user_id}/status` | Bearer (`admin`) | `120 / dk` | `200 OK` | Kullanıcıyı aktif/pasif yapar; pasife almada tüm oturumlar anında iptal edilir |
| `GET` | `/api/v1/admin/reports` | Bearer (`admin`) | `120 / dk` | `200 OK` | Sayfalanmış hatalı ilan bildirimleri (`page`, `limit`, `status`, `reason`; `ip_hash`/IP hariç) |
| `PATCH` | `/api/v1/admin/reports/{report_id}` | Bearer (`admin`) | `120 / dk` | `200 OK` | İlan bildirimini `reviewed`/`resolved`/`dismissed` olarak günceller, `reviewed_at` ve audit yazar |

---

## 2. Standart HTTP Başlıkları ve Hata Biçimi

### 2.1 Güvenlik ve Korelasyon Başlıkları
- **Tüm Yanıtlarda:**
  - `X-Request-ID`: İstek izleme kimliği (loglar ve `security_audit_logs` ile eşleşir)
  - `X-Content-Type-Options: nosniff`
  - `X-Frame-Options: DENY`
  - `Referrer-Policy: strict-origin-when-cross-origin`
  - `Permissions-Policy: geolocation=(), microphone=(), camera=()`
- **Hassas Uçlarda (`/api/v1/auth/*`, `/api/v1/users/*`, `/api/v1/admin/*`, `/api/v1/bookmarks/*`, `/api/v1/preferences`, `/api/v1/devices/*`, `/api/v1/notifications`):**
  - `Cache-Control: no-store`
  - `Pragma: no-cache`
- **Üretim Ortamında (`APP_ENV=production`):**
  - `Strict-Transport-Security: max-age=31536000; includeSubDomains`
- **Hız Sınırına Tabi `/api/v1/*` Uçlarında:**
  - `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`
  - Limit aşımında (`429`) veya hesap kilidinde (`429`): `Retry-After` (saniye)

### 2.2 Standart Hata Zarfı (`ErrorResponse`)
Tüm hatalar stack trace, SQL sorgusu, `DATABASE_URL` veya gizli bilgi sızdırmadan şu yapıda döner:

```json
{
  "error": {
    "code": "UNAUTHORIZED",
    "message": "E-posta veya parola hatalı.",
    "request_id": "7f3c8c9e21b44c98b7c1a2e4d5f60718"
  },
  "detail": "E-posta veya parola hatalı."
}
```

### 2.3 HTTP Durum ve Hata Kodları

| HTTP Kodu | `error.code` | Ne Zaman Döner? |
| :--- | :--- | :--- |
| `400` | `BAD_REQUEST` | İş kuralı ihlali (ör. yeni parola mevcut parolayla aynı, admin kendi rolünü düşürmeye veya kendini pasife almaya çalışıyor) |
| `401` | `UNAUTHORIZED` | Eksik/geçersiz/süresi dolmuş Bearer JWT, refresh token'ın access yerine kullanımı, hatalı e-posta/parola, iptal edilmiş oturum veya refresh token tekrar kullanımı (reuse detection) |
| `403` | `FORBIDDEN` | Pasif hesap (`is_active=false`), yetkisiz rol (`user` &rarr; `/api/v1/admin/*`) veya IDOR ihlali (başka kullanıcının oturumuna erişim) |
| `404` | `NOT_FOUND` | İstenen `user_id` veya `session_id` kaydı mevcut değil |
| `409` | `CONFLICT` | Aynı e-posta adresiyle tekrar kayıt denemesi |
| `422` | `VALIDATION_ERROR` | Pydantic doğrulama hatası (zayıf parola, geçersiz e-posta, izin verilmeyen `role`/`is_active` alanı vb.) |
| `429` | `RATE_LIMIT_EXCEEDED` / `ACCOUNT_LOCKED` | IP hız sınırı aşımı veya ardışık başarısız girişler nedeniyle geçici hesap kilidi (`Retry-After` ile birlikte) |
| `503` | `DATABASE_UNAVAILABLE` / `HTTP_503` | Veritabanına erişilemiyor veya üretimde legacy panel yapılandırması eksik |

---

## 3. Örnek İstek ve Yanıtlar

### 3.1 Sağlık Kontrolleri
**`GET /api/v1/health/database`** (`200 OK` veya `503 Service Unavailable`)
```json
{
  "status": "ok",
  "api_version": "v1",
  "database": {
    "connected": true,
    "engine": "postgresql",
    "latency_ms": 1.42,
    "error": null
  },
  "timestamp_utc": "2026-12-09T19:30:00.123456Z"
}
```

### 3.2 Kullanıcı Kaydı (`POST /api/v1/auth/register`)
> **Parola Politikası:** En az 8, en fazla 128 karakter; en az 1 büyük harf, 1 küçük harf ve 1 rakam. `role`, `is_active`, `is_verified` alanları gönderilirse `422` ile reddedilir.

**İstek:**
```json
{
  "email": "aday@ornek.com",
  "password": "GucluParola2026",
  "full_name": "Ayşe Yılmaz",
  "kpss_score_type": "P94",
  "kpss_score": 81.25,
  "preferred_city": "Ankara"
}
```
**Yanıt (`201 Created`):**
```json
{
  "message": "Kullanıcı kaydı başarıyla oluşturuldu.",
  "user": {
    "id": "5b6f0f70-2a6e-4c6f-9c83-2d35a0f7e6c1",
    "email": "aday@ornek.com",
    "full_name": "Ayşe Yılmaz",
    "role": "user",
    "kpss_score_type": "P94",
    "kpss_score": 81.25,
    "preferred_city": "Ankara",
    "is_active": true,
    "is_verified": false,
    "created_at": "2026-12-09T19:31:00Z",
    "updated_at": "2026-12-09T19:31:00Z",
    "last_login_at": null
  }
}
```

### 3.3 Giriş ve Token Yenileme (`POST /api/v1/auth/login` & `POST /api/v1/auth/refresh`)
**Giriş İsteği:**
```json
{
  "email": "aday@ornek.com",
  "password": "GucluParola2026"
}
```
**Yenileme İsteği (`POST /api/v1/auth/refresh`):**
```json
{
  "refresh_token": "<mevcut_refresh_jwt>"
}
```
**Yanıt (`200 OK`):**
```json
{
  "token_type": "Bearer",
  "access_token": "<kisa_omurlu_access_jwt>",
  "refresh_token": "<yeni_dondurulen_refresh_jwt>",
  "access_token_expires_in": 900,
  "access_expires_at": "2026-12-09T19:46:00Z",
  "refresh_expires_at": "2026-12-23T19:31:00Z",
  "user": {
    "id": "5b6f0f70-2a6e-4c6f-9c83-2d35a0f7e6c1",
    "email": "aday@ornek.com",
    "full_name": "Ayşe Yılmaz",
    "role": "user",
    "kpss_score_type": "P94",
    "kpss_score": 81.25,
    "preferred_city": "Ankara",
    "is_active": true,
    "is_verified": false,
    "created_at": "2026-12-09T19:31:00Z",
    "updated_at": "2026-12-09T19:31:00Z",
    "last_login_at": "2026-12-09T19:31:00Z"
  }
}
```

### 3.4 Oturum Yönetimi ve Çıkış
- **`GET /api/v1/auth/sessions`** (`200 OK`):
```json
{
  "sessions": [
    {
      "id": "8e1c4a91-62c0-4a1d-a44c-11b2a7d9b001",
      "created_at": "2026-12-09T19:31:00Z",
      "last_used_at": "2026-12-09T19:35:10Z",
      "expires_at": "2026-12-23T19:31:00Z",
      "user_agent": "KamuFirsat-Android/1.0",
      "ip_address": "198.51.100.14",
      "is_current": true
    }
  ],
  "total": 1
}
```
- **`DELETE /api/v1/auth/sessions/{session_id}`**, **`POST /api/v1/auth/logout`**, **`POST /api/v1/auth/logout-all`** (`200 OK`):
```json
{
  "message": "Oturum başarıyla sonlandırıldı.",
  "revoked_sessions": 1
}
```

### 3.5 Profil ve Parola Güncelleme
- **`PATCH /api/v1/users/me`** (`200 OK`): İsteğe bağlı olarak yalnızca `full_name`, `kpss_score_type` (`P94`/`P93`/`P3`/`NONE`), `kpss_score` (`0`–`100`), `preferred_city` kabul edilir.
- **`POST /api/v1/users/me/password`** (`200 OK`):
```json
{
  "current_password": "GucluParola2026",
  "new_password": "YeniGucluParola2027"
}
```
Yanıt:
```json
{
  "message": "Parola başarıyla güncellendi ve diğer aktif oturumlar sonlandırıldı.",
  "revoked_other_sessions": 2
}
```

### 3.6 Yönetici (RBAC `admin`) Uç Noktaları
- **`GET /api/v1/admin/users?page=1&page_size=20&role=user&is_active=true`** (`200 OK`): `items`, `total`, `page`, `page_size`, `total_pages`.
- **`GET /api/v1/admin/users/{user_id}`** (`200 OK`): `UserPublicResponse`.
- **`PATCH /api/v1/admin/users/{user_id}/role`** (`200 OK`): Gövde `{"role": "admin"}` veya `{"role": "user"}`.
- **`PATCH /api/v1/admin/users/{user_id}/status`** (`200 OK`): Gövde `{"is_active": false}` &rarr; Yanıt `{"user": {...}, "revoked_sessions": 2}`.

### 3.7 İlan Listeleme, Detay, Meta, Favoriler ve Tercihler (Aşama 3.3)

- **Opsiyonel Bearer Kuralı (`/api/v1/listings`, `/api/v1/listings/{listing_id}`):**
  - `Authorization` başlığı gönderilmezse uçlar kamuya açık çalışır (`is_bookmarked: false`).
  - `Authorization: Bearer <token>` gönderilmişse token katı biçimde doğrulanır; geçersiz, süresi dolmuş veya iptal edilmiş token sessizce yok sayılmaz (`401 Unauthorized`).

- **`GET /api/v1/listings`** (`200 OK`) — Desteklenen sorgu parametreleri:
  - `tab`: `active` *(varsayılan)* | `new` *(son 48 saat)* | `approaching` *(son 3 gün)* | `urgent` *(son 1 gün)* | `nokpss` | `attention` | `past` | `all`
  - `city`: 81 ilden biri (Türkçe duyarlı); `include_nationwide=true` *(varsayılan)* ile `TÜRKİYE GENELİ` ilanları da dahil edilir.
  - `institution`: Kurum adında Türkçe-duyarlı kısmi arama.
  - `kpss_type`: `P94` | `P93` | `P3` | `NONE`.
  - `max_min_score`: `0`–`100` (`min_score_numeric IS NULL` veya `<= max_min_score`).
  - `include_special`: `true` *(varsayılan)* / `false` (`false` ise özel şartlı ilanlar gizlenir).
  - `include_uncertain`: `false` *(varsayılan)* / `true`.
  - `q`: Başlık, kurum, pozisyon özeti ve şehirde Türkçe-duyarlı arama.
  - `updated_since`: ISO-8601 UTC zaman damgası (Android Room delta sync: `updated_at >= updated_since`, `updated_at` boşsa `last_seen_at` fallback).
  - `sort`: `deadline_asc` *(varsayılan, `end_date` boş olanlar sonda)* | `newest` | `updated_desc`.
  - `page` (`>= 1`), `limit` (`1`–`50`, varsayılan `20`).
  - Yanıt ayrıca Google Play *Government Apps* uyumu için bağımsız bilgilendirme `disclaimer` ve `server_time_utc` alanlarını içerir.

- **`GET /api/v1/listings/{listing_id}?include_raw_text=false`** (`200 OK` / `404 Not Found`):
  - Tüm özet alanlara ek olarak `education_req`, `age_req`, `special_conditions`, `application_method`, `discovered_via`, `eligibility_reasons`, `verification_note`, `positions[]`, `first_seen_at`, `last_seen_at`, `disclaimer`, `official_source_notice` ve yalnızca `include_raw_text=true` ise `raw_text` döndürür. `not_job`/`ineligible` veya olmayan ID için `404` döner.

- **`GET /api/v1/meta`** (`200 OK`):
  - `provinces` (81 il), `kpss_types` (`["P94", "P93", "P3", "NONE"]`), `institutions` (aktif uygun kurumlardan tekil liste), `counts` (`active`, `new`, `approaching`, `urgent`, `nokpss`, `attention`, `past`), `last_scan` (dahili log/hata detayı olmadan özet), `sources_summary` (`total`, `healthy`, `failing`, `other`), `server_time_utc`, `disclaimer`.

- **Favoriler (`/api/v1/bookmarks*`, JWT + IDOR korumalı, `Cache-Control: no-store`):**
  - `GET /api/v1/bookmarks?page=1&limit=20` (`200 OK`)
  - `POST /api/v1/bookmarks/{listing_id}` (`201 Created`, opsiyonel gövde `{"note": "..."}`, mükerrer `409`, olmayan ilan `404`)
  - `PATCH /api/v1/bookmarks/{listing_id}` (`200 OK`, gövde `{"note": "..."}`, başka kullanıcı veya olmayan kayıt `404`)
  - `DELETE /api/v1/bookmarks/{listing_id}` (`200 OK`, başka kullanıcı veya olmayan kayıt `404`)

- **Tercihler (`/api/v1/preferences`, JWT, `Cache-Control: no-store`):**
  - `GET /api/v1/preferences` (`200 OK` — kayıt yoksa varsayılanlar döner)
  - `PUT /api/v1/preferences` (`200 OK` — `cities`, `kpss_types` >= 1, `user_kpss_score` 0–100, `digest_hour` 0–23, `timezone` IANA `ZoneInfo` doğrulamalı; geçersiz veri `422`)

### 3.8 Android Cihaz Kaydı, Bildirim Geçmişi ve KVKK Veri Silme (Aşama 4.1)

Tüm uç noktalar geçerli Access JWT (`401`) ve `Cache-Control: no-store` zorunlu kılar:

- **`POST /api/v1/devices/register`** (`201 Created` / mevcut cihaz güncellenirse `200 OK`):
  - Gövde (`extra="forbid"`): `device_install_id` (`8–128`), opsiyonel `fcm_token` (`20–4096`), `platform` (`"android"`), `app_version`, `os_version`.
  - Aynı `device_install_id` başka kullanıcıya aitse önceki sahibin cihazı ve bağlı `push_deliveries` kayıtları silinerek yeni kullanıcıya sıfırdan kayıt açılır (`device_reassigned` audit); eski kullanıcının geçmişi yeni kullanıcıya asla sızmaz.
  - Yanıt ham `fcm_token` içermez; yalnızca `has_fcm_token` ve `fcm_token_preview` (`"abcd...wxyz"`) döndürür.
- **`PUT /api/v1/devices/fcm-token`** (`200 OK`, IDOR korumalı):
  - Gövde (`extra="forbid"`): `device_install_id`, `fcm_token`. Cihaz başka kullanıcıya aitse `403 Forbidden` + `idor_denied` audit.
- **`GET /api/v1/devices`** (`200 OK`): Yalnızca oturum açmış kullanıcının cihazlarını döndürür (ham token yok).
- **`DELETE /api/v1/devices/me`** (`200 OK`, KVKK Cihaz/Push Silme — **Hesabı Silmez**):
  - `?device_install_id=...` verilirse yalnızca ilgili cihaz ve bağlı `push_deliveries` silinir (başka kullanıcı: `403`); verilmezse (veya `?all_devices=true`) kullanıcının tüm cihaz ve push geçmişi kalıcı silinir. Hesap ve oturum çalışmaya devam eder (`account_preserved: true`, `device_deleted` audit).
- **`DELETE /api/v1/users/me`** (`200 OK`, KVKK Kalıcı Hesap Silme — Sıkı Rate Limit `5 / dk`):
  - Gövde (`extra="forbid"`): `{"current_password": "..."}` (Argon2id doğrulama zorunlu; yanlış parola `401`).
  - Önce kişisel veri içermeyen `account_deleted` denetim kaydı yazılır; ardından `ON DELETE CASCADE` ile `user_sessions`, `user_bookmarks`, `user_preferences`, `devices` ve `push_deliveries` tamamen silinir. Eski JWT'ler anında `401` döner.
- **`GET /api/v1/notifications?page=1&limit=20`** (`200 OK`):
  - Yalnızca oturum açmış kullanıcının `push_deliveries` geçmişini (`id`, `listing_id`, `event_type`, `title`, `body`, `status`, `sent_at`, `claimed_at`) sayfalanmış döndürür; `fcm_token`, `fcm_message_id`, `dedup_key` ve iç `error` sızdırmaz.

---

## 4. Android İstemcisi (Retrofit + OkHttp) için JWT Oturum Akışı

Gelecek Android uygulaması (Aşama 5) sunucunun **Refresh Token Rotation + Reuse Detection** politikasıyla sorunsuz çalışmak için şu kuralları izlemelidir:

1. **Güvenli Depolama:** `access_token` ve `refresh_token` yalnızca Android Keystore destekli şifreli depoda (`EncryptedSharedPreferences` / DataStore + Tink) tutulur; Logcat'e, Crashlytics'e veya düz metin SharedPreferences'a asla yazılmaz.
2. **Auth Interceptor (`OkHttp Interceptor`):** `/api/v1/auth/login`, `/api/v1/auth/register`, `/api/v1/auth/refresh` ve sağlık uçları hariç tüm `/api/v1/*` isteklerine `Authorization: Bearer <access_token>` başlığını ekler.
3. **Tek Uçuşlu (Single-Flight) Token Yenileme (`OkHttp Authenticator`):**
   - Bir ekranda paralel çalışan 3 istek aynı anda `401` alabilir.
   - **Kritik:** Eşzamanlı iki istek aynı eski `refresh_token` ile `/api/v1/auth/refresh` çağırırsa, ikinci çağrı sunucuda **Reuse Detection** tetikler ve cihazın tüm oturum ailesini güvenlik nedeniyle iptal eder!
   - Çözüm: `Authenticator.authenticate()` içinde `synchronized(refreshLock)` (veya `Mutex`) kullanın:
     1. Kilit içine girdikten sonra güncel depodaki `access_token` ile başarısız olan isteğin kullandığı `access_token`'ı karşılaştırın.
     2. Eğer başka bir iş parçacığı zaten yenilediyse, `/refresh` çağırmadan yeni `access_token` ile isteği tekrarlayın.
     3. Hâlâ eski token ise ayrı bir `RefreshApi` istemcisiyle `POST /api/v1/auth/refresh` çağırın; gelen yeni `access_token` + `refresh_token` çiftini atomik biçimde kaydedip isteği yeni Bearer token ile tekrarlayın.
     4. Yenileme `401` veya `403` dönerse (oturum iptal edilmiş, süre dolmuş veya hesap pasif), yerel token'ları temizleyin ve kullanıcıyı giriş ekranına yönlendirin.
4. **Proaktif Yenileme ve 429 Yönetimi:**
   - İstemci, `access_expires_at` süresine `< 60 sn` kaldığında arka planda tek kilitli yenileme yapabilir.
   - `429` yanıtlarında `Retry-After` başlığına saygı gösterilip kullanıcıya kalan bekleme süresi net biçimde gösterilmelidir (`error.code == "ACCOUNT_LOCKED"` veya `"RATE_LIMIT_EXCEEDED"`).
5. **Çıkış (`Logout`):** Kullanıcı çıkış yaptığında önce `POST /api/v1/auth/logout` (veya tüm cihazlar için `/logout-all`) çağrılır; ağ hatası olsa dahi yerel şifreli token deposu ve Room önbelleğindeki kullanıcıya özel veriler temizlenir.

---

## 5. Çoklu Worker / Konteyner Hız Sınırlama (Opsiyonel Redis Adaptörü — Aşama 3.4)

Uygulama varsayılan olarak ek dış servis gerektirmeyen thread-safe `InMemorySlidingWindowStore` ile çalışır. Birden fazla Uvicorn worker veya konteyner kopyası arkasında ortak hız sınırı paylaşmak için `RATE_LIMIT_REDIS_URL` (veya `REDIS_URL`) ortam değişkeni tanımlanabilir:

| Ortam Değişkeni | Varsayılan | Açıklama |
| :--- | :--- | :--- |
| `RATE_LIMIT_REDIS_URL` | `""` *(boş)* | Doluysa `RedisSlidingWindowStore` etkinleşir (`redis://` veya TLS `rediss://`); boşsa `InMemorySlidingWindowStore` kullanılır |
| `RATE_LIMIT_REDIS_PREFIX` | `kamu_firsat:rl` | Redis anahtar öneki (ortam/servis çakışmalarını önler) |

- **Atomik Sliding-Window:** Yarış durumlarını (race condition) önlemek için `ZREMRANGEBYSCORE` / `ZCARD` / `ZADD` / `PEXPIRE` adımları tek bir Redis Lua betiği içinde atomik çalıştırılır.
- **Güvenli Hata Toleransı (Safe Fallback):** Redis geçici olarak erişilemez olursa (`ConnectionError`, `TimeoutError`) servis çökmez ve hız sınırı kapatılmaz; otomatik olarak yerel `InMemorySlidingWindowStore` fallback'ine düşülür ve `app.core.rate_limit` uyarı logu yazar.
- **Sır Maskeleme:** `app/core/logging.py` içindeki `SecretMaskingFilter`, `redis://` ve `rediss://` URL'lerindeki parolaları (`user:PASS@` ve `:PASS@`) hem uyarı loglarında hem hata kayıtlarında otomatik olarak `***` ile maskeler.

---

## 6. Android FCM v1 Push Yükü ve Deep Link Sözleşmesi (Aşama 4.2–4.3)

`ENABLE_FCM_NOTIFICATIONS=true` ve Firebase servis hesabı yapılandırıldığında `app/notifications/` motoru tüm `data` alanlarını FCM v1 standardına uygun olarak `string` değerlerle gönderir:

| Olay Türü (`data.type`) | Android Kanalı (`channel_id`) | `screen` | `deep_link` |
| :--- | :--- | :--- | :--- |
| `new_listing` | `new_listings` | `detail` | `kamufirsat://listing/{listing_id}` |
| `deadline_3d` / `deadline_1d` | `deadline_urgent` | `detail` | `kamufirsat://listing/{listing_id}` |
| `cancelled` | `status_alerts` | `detail` | `kamufirsat://listing/{listing_id}` |
| `daily_digest` (`listing_id=""`) | `daily_digest` | `home` | `kamufirsat://home` |

- İlgili uyum ve KVKK ayrıntıları için: [docs/KVKK_AND_PLAY_STORE_COMPLIANCE.md](KVKK_AND_PLAY_STORE_COMPLIANCE.md) ve [docs/SECURITY_CHECKLIST_STAGE4.md](SECURITY_CHECKLIST_STAGE4.md).

---

## 7. Parola Sıfırlama ve E-posta Doğrulama Güvenlik Kuralları (Aşama 5.5)

- **İzole İşlemsel E-posta Katmanı:** `app/services/auth_mail_service.py` (`AUTH_MAIL_ENABLED`, varsayılan `false`) yalnızca parola sıfırlama ve e-posta doğrulama kodları için kullanılır; eski ilan bildirim bayrağı (`ENABLE_LEGACY_NOTIFICATIONS=false`) ile tamamen izoledir.
- **SHA-256 Tek Kullanımlık Tokenlar (`auth_action_tokens`, Alembic `0007`):** Ham token veritabanına, API yanıtına veya loglara asla yazılmaz (`token_hash` benzersiz SHA-256). Yeni talep aynı amaçtaki eski kullanılmamış tokenları otomatik iptal eder.
- **Kullanıcı Tespiti (User Enumeration) Engeli:** `POST /api/v1/auth/password-reset/request` kayıtlı, kayıtsız veya pasif e-posta adresleri için daima aynı `200 OK` yanıtını döndürür.
- **Sıfırlama Sonrası Oturum ve Kilit Temizliği:** `POST /api/v1/auth/password-reset/confirm` başarılı olduğunda tüm `user_sessions` kayıtları (`password_reset`) iptal edilir, `failed_login_attempts = 0` ve `locked_until = NULL` sıfırlanır ve PII içermeyen `security_audit_logs` kaydı yazılır.

---

## 8. Hatalı İlan Bildirimleri ve Admin Moderasyonu (Aşama 5.7)

- **`POST /api/v1/listings/{listing_id}/report`** (`201 Created`, herkese açık + opsiyonel Bearer, sıkı hız sınırı `RATE_LIMIT_LISTING_REPORT_PER_MIN=5 / dk`):
  - **İstek Gövdesi (`extra="forbid"`):** `{"reason": "broken_link" | "wrong_deadline" | "wrong_kpss" | "cancelled" | "other", "note": "<opsiyonel, en fazla 500 karakter>"}`
  - **Yanıt (`201 Created` — `ip_hash` veya ham IP asla dönmez):**
    ```json
    {
      "id": "5b6f0f70-2a6e-4c6f-9c83-2d35a0f7e6c1",
      "listing_id": 42,
      "reason": "broken_link",
      "status": "open",
      "created_at": "2026-12-13T17:40:00Z",
      "message": "Bildiriminiz alındı. İnceleme için teşekkür ederiz."
    }
    ```
  - **KVKK / Gizlilik:** `listing_reports` tablosu (Alembic `0008_add_listing_reports`) istemci IP adresini yalnızca SHA-256 `ip_hash` olarak saklar; ham IP adresi veritabanına yazılmaz ve `ip_hash` hiçbir API yanıtında döndürülmez. `security_audit_logs` içine PII içermeyen `listing_reported` kaydı işlenir.
  - **Hata Kodları:** Görünmeyen/olmayan ilan `404`, geçersiz neden veya fazla alan `422`, hız sınırı aşımı `429` (`Retry-After`).
- **`GET /api/v1/admin/reports`** (`200 OK`, RBAC `admin` zorunlu, `Cache-Control: no-store`):
  - Sorgu parametreleri: `page` (`>=1`), `limit` (`1`–`100`), opsiyonel `status` (`open`|`reviewed`|`resolved`|`dismissed`), opsiyonel `reason`.
  - Her öğede `listing_title` ve `listing_institution` yer alır; `ip_hash` ve ham IP döndürülmez.
- **`PATCH /api/v1/admin/reports/{report_id}`** (`200 OK`, RBAC `admin` zorunlu):
  - Gövde (`extra="forbid"`): `{"status": "reviewed" | "resolved" | "dismissed"}`. `reviewed_at` zaman damgasını günceller ve PII'siz `listing_report_updated` denetim kaydı oluşturur.
