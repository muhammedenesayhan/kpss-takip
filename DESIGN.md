---
name: "Kamu Fırsat Design System"
version: "2.0.0-stage5.6"
description: "Calm, high-legibility, border-first institutional information design system for Kamu Fırsat Android & Web clients (inspired by VoltAgent/awesome-design-md)."
platform: "Android (Jetpack Compose Material 3)"
compliance:
  - "WCAG 2.1 AA Contrast"
  - "Google Play Government Apps Independent Disclaimer"
colors:
  light:
    canvas: "#F7F8FA"
    surface: "#FFFFFF"
    surface_subtle: "#F1F4F8"
    surface_elevated: "#FFFFFF"
    border_hairline: "#E2E8F0"
    border_strong: "#CBD5E1"
    text_primary: "#0F172A"
    text_secondary: "#475569"
    text_muted: "#64748B"
    accent_primary: "#0F4C81"
    accent_on_primary: "#FFFFFF"
    accent_soft: "#E8F1FA"
    accent_on_soft: "#0A365C"
    status_positive: "#166534"
    status_positive_soft: "#DCFCE7"
    status_warning: "#9A3412"
    status_warning_soft: "#FFEDD5"
    status_urgent: "#B91C1C"
    status_urgent_soft: "#FEE2E2"
    status_neutral: "#475569"
    status_neutral_soft: "#F1F5F9"
  dark:
    canvas: "#0B111E"
    surface: "#121A2B"
    surface_subtle: "#19243A"
    surface_elevated: "#1B2740"
    border_hairline: "#24324A"
    border_strong: "#364866"
    text_primary: "#F1F5F9"
    text_secondary: "#CBD5E1"
    text_muted: "#94A3B8"
    accent_primary: "#7AB8FF"
    accent_on_primary: "#002B52"
    accent_soft: "#153052"
    accent_on_soft: "#D6EAFF"
    status_positive: "#86EFAC"
    status_positive_soft: "#143824"
    status_warning: "#FDBA74"
    status_warning_soft: "#43210B"
    status_urgent: "#FCA5A5"
    status_urgent_soft: "#4C1515"
    status_neutral: "#CBD5E1"
    status_neutral_soft: "#1E293B"
typography:
  font_family: "System Sans-Serif (Roboto)"
  numeric_variant: "tnum"
  scale:
    display: { size_sp: 26, line_height_sp: 32, weight: 700, tracking_sp: -0.3 }
    headline: { size_sp: 22, line_height_sp: 28, weight: 700, tracking_sp: -0.2 }
    title_large: { size_sp: 19, line_height_sp: 25, weight: 600, tracking_sp: -0.1 }
    title_medium: { size_sp: 16, line_height_sp: 22, weight: 600, tracking_sp: 0.0 }
    title_small: { size_sp: 14, line_height_sp: 20, weight: 600, tracking_sp: 0.0 }
    body_large: { size_sp: 15, line_height_sp: 22, weight: 400, tracking_sp: 0.0 }
    body_medium: { size_sp: 14, line_height_sp: 20, weight: 400, tracking_sp: 0.0 }
    body_small: { size_sp: 12, line_height_sp: 17, weight: 400, tracking_sp: 0.1 }
    label_medium: { size_sp: 12, line_height_sp: 16, weight: 600, tracking_sp: 0.15 }
    label_small: { size_sp: 11, line_height_sp: 14, weight: 500, tracking_sp: 0.2 }
spacing:
  xs: 4
  sm: 8
  md: 12
  lg: 16
  xl: 24
  xxl: 32
radius:
  pill: 999
  badge: 8
  button: 12
  input: 14
  card: 16
  sheet: 24
borders:
  hairline_dp: 1
  emphasis_dp: 1.5
---

# Kamu Fırsat Design System (`DESIGN.md`)

Bu doküman, `VoltAgent/awesome-design-md` (Google Stitch / `DESIGN.md`) standardını temel alarak **Kamu Fırsat** uygulamasının görsel kimliğini, bileşen hiyerarşisini ve bilgi mimarisini tanımlar.

---

## 1. Visual Theme & Atmosphere

- **Atmosfer:** Sessiz, düzenli, güven veren ve bilişsel yükü düşük editoryal bilgi arayüzü. Kamu personeli alımı takip eden adaylar her gün onlarca kurum ve kadroyu hızlıca tarar; arayüz gürültülü afişler yerine temiz bir **kurum rehberi (directory)** hissi vermelidir.
- **Bilgi Mimarisi İlkesi (3 Katmanlı Odak):**
  1. **Ana Sayfa (Kurumlar):** Her kamu kurumu tek ve sade bir kartta toplanır; aynı kurumun 6 ayrı ilanı ana sayfayı karmaşıklaştırmaz.
  2. **Kurum Detayı (Pozisyonlar & İller):** Kuruma girildiğinde iki açık sekme/bölüm bulunur — *Pozisyonlar* (ayrı kadro satırları) ve *İller* (kurumun alım yaptığı şehirler, dokunarak süzme).
  3. **İlan Detayı (18 Alan):** Seçilen pozisyon üzerinden ilanın tüm resmî ayrıntılarına ve doğrulanmış `.gov.tr` bağlantısına geçilir.
- **Bağımsız Kimlik:** Uygulama bağımsız bir bilgilendirme aracıdır; resmî devlet arması, mühür veya bakanlık logosu taklidi kullanılmaz.

---

## 2. Color Palette & Roles

| Rol | Açık Tema | Koyu Tema | Kullanım Kuralı |
| :--- | :--- | :--- | :--- |
| **Canvas (Zemin)** | `#F7F8FA` | `#0B111E` | Sayfa arka planı. Saf beyaz (`#FFFFFF`) yerine hafif nötr zemin kullanılarak kart ayrımı yumuşak biçimde kurulur. |
| **Surface (Kart)** | `#FFFFFF` | `#121A2B` | Kurum kartı, pozisyon satırı, il satırı ve özet panelleri. |
| **Surface Subtle** | `#F1F4F8` | `#19243A` | Arama çubuğu dolgusu, pasif segment arka planı, monogram zemini. |
| **Border Hairline** | `#E2E8F0` | `#24324A` | Tüm kart ve ayırıcı çizgiler (`1dp`). Ağır gölgeler yerine keskin ama yumuşak sınır sağlar. |
| **Text Primary** | `#0F172A` | `#F1F5F9` | Kurum adları, pozisyon başlıkları, ana rakamlar. |
| **Text Secondary** | `#475569` | `#CBD5E1` | Özet satırları (`3 ilan • 7 pozisyon`, il kapsamı, yardımcı açıklamalar). |
| **Text Muted** | `#64748B` | `#94A3B8` | Dipnotlar, tarih alt etiketleri, boş durum ikincil metni. |
| **Accent Primary** | `#0F4C81` | `#7AB8FF` | Birincil eylemler, aktif sekme göstergesi, kurum monogram vurgusu. Her ekranda aşırıya kaçmadan sınırlı kullanılır. |
| **Status Urgent** | `#B91C1C` / `#FEE2E2` | `#FCA5A5` / `#4C1515` | Yalnızca son 1 gün / acil son başvuru rozeti. |
| **Status Warning** | `#9A3412` / `#FFEDD5` | `#FDBA74` / `#43210B` | Son 2–3 gün yaklaşan son başvuru ve özel şart bilgilendirmesi. |
| **Status Positive** | `#166534` / `#DCFCE7` | `#86EFAC` / `#143824` | Normal süreli aktif ilanlar ve doğrulanmış kaynak / e-posta rozeti. |

---

## 3. Typography Rules

- **Yazı Tipi:** Sistem Sans-Serif (Android `Roboto`, cihaz ölçeklendirmesi ve Türkçe karakter desteği `İ/ı/Ş/ş/Ğ/ğ/Ö/ö/Ü/ü/Ç/ç` eksiksiz).
- **Hiyerarşi:**
  - `headlineSmall` (`22sp`, Bold): Kurum Detay başlığı ve büyük bölüm başlıkları.
  - `titleLarge` (`19sp`, SemiBold): Üst uygulama çubuğu başlığı (`Kamu Fırsat`).
  - `titleMedium` (`16sp`, SemiBold): Kurum Kartı adı (`maxLines = 2`, `TextOverflow.Ellipsis`), Pozisyon başlığı.
  - `bodyMedium` (`14sp`, Regular): Kurum kartı 2. satır özeti ve standart içerik.
  - `bodySmall` (`12sp`, Regular): İkincil meta bilgisi, il sayısı, tarihler.
  - `labelMedium` (`12sp`, SemiBold): Durum rozetleri, KPSS etiketleri, sekme başlıkları (`maxLines = 1`).
- **Rakam Hizalama:** Sayaçlarda (`12 pozisyon`, `Son 2 gün`, `Taban 65+`) kısa, tutarlı Türkçe biçimlendirme ve `tabular-nums` (`fontFeatureSettings = "tnum"`) kullanılır.

---

## 4. Component Stylings

- **Kurum Kartı (`InstitutionCard`):**
  - `Surface` arka planı, `16dp` köşe yuvarlaklığı, `1dp` `border_hairline`, `0dp` gölge (border-first).
  - Sol: `44dp` yuvarlatılmış kare (`12dp`) kurum baş harf monogramı (`accent_soft` zeminde `accent_on_soft` metin).
  - En fazla **3 katmanlı** sade içerik:
    1. Kurum Adı + sağda tek aciliyet/kalan gün rozeti.
    2. Tek satır özet (`3 ilan · 7 pozisyon` ve `Türkiye Geneli` / `Ankara, İstanbul +4 il`).
    3. Alt şerit: En fazla 3 sessiz etiket (`P94`, `KPSS Şartsız`, `Taban 60+`) + sağda yön oku (`›`).
- **Görünüm Seçici (`Segmented Control`):**
  - `Surface Subtle` kapsayıcı içinde `Kurumlar` (varsayılan) ve `Tüm İlanlar` sekmeleri; aktif sekme `Surface` dolgusu ve `1dp` kenarlıkla ayrılır.
- **Pozisyon Satırı (`InstitutionPositionCard`):**
  - Pozisyon adı belirgin, altında kontenjan + KPSS/taban puan + il kapsamı; sağda kalan gün rozeti. Dokunulduğunda 18 alanlı `ListingDetailScreen` açılır.
- **İl Satırı (`InstitutionProvinceRow`):**
  - Sol: Konum ikonu (ve `TÜRKİYE GENELİ` için vurgulu rozet), ortada il adı, sağda `X pozisyon · Y ilan` + ok (`›`). Dokunulduğunda `Pozisyonlar` sekmesine geçip ilgili ili filtreler.
- **Arama Çubuğu:** `14dp` köşe yuvarlaklığı, `Surface` dolgusu, `1dp` `border_hairline` kenarlık, tek satır, temizleme butonu.

---

## 5. Layout Principles

- **4dp Tabanlı Boşluk Ölçeği:** Ekran yatay kenar boşluğu `16dp`, kart içi dolgu `16dp`, kartlar arası dikey boşluk `10dp`–`12dp`, bölümler arası `16dp`–`24dp`.
- **Nefes Alanı (Breathing Room):** Kartların içi sıkıştırılmaz; uzun şart metinleri veya çok satırlı kadro listeleri ana sayfaya konulmaz, Kurum Detay ve İlan Detay katmanlarına bırakılır.
- **Dokunma Hedefleri:** Tüm tıklanabilir satırlar, çipler, sekmeler ve ikon butonları en az `48dp` erişilebilir dokunma yüksekliğine sahiptir.

---

## 6. Depth & Elevation

- **Border-First Yaklaşım:** Klasik ağır Material gölgeleri (`4dp–8dp`) kullanılmaz.
  - Zemin (`canvas`) → Kart (`surface` + `1dp border_hairline`) → Etkileşimli vurgu (`accent_soft`).
  - Yalnızca modal alt sayfalar (`ModalBottomSheet`) ve alt gezinme çubuğu (`NavigationBar`) ince üst kenarlık veya hafif yüzey tonu farkı ile ayrılır.

---

## 7. Do's and Don'ts

- **YAP:** Ana sayfada her kurumu tekil ve sade bir kartta grupla; ilan yığılmasını önle.
- **YAP:** Kurum Detay ekranında **Pozisyonlar** ile **İller**i açıkça iki ayrı bölüm/sekme olarak ayır; il seçimiyle pozisyonları süzülebilir yap.
- **YAP:** Kırmızı/turuncu renkleri yalnızca gerçek aciliyet (`Son 1 Gün` / `Son 3 Gün`) için sakla.
- **YAP:** Bağımsız bilgilendirme feragatnamesini görünür ama sakin bir alt dipnot/kart olarak koru.
- **YAPMA:** Ana sayfa kartına 4'ten fazla renkli rozet, uzun açıklama paragrafları veya karmaşık ikincil butonlar ekleme.
- **YAPMA:** Devlet kurumu arması veya resmî devlet uygulaması izlenimi oluşturan görseller kullanma.
- **YAPMA:** Saf beyaz kartı saf beyaz zemin üstüne kenarlıksız koyma.

---

## 8. Responsive Behavior

- **Kompakt Telefonlar (`360dp`–`411dp`):** Yatay kaydırılabilir kategori çipleri, `FlowRow` ile satır kırabilen etiketler, kurum adında `maxLines = 2` + ellipsis.
- **Büyük Yazı Tipi (`fontScale >= 1.3`):** Yatay satırlarda metinlerin ezilmemesi için ağırlıklı (`weight(1f)`) alanlar ve esnek yükseklik (`heightIn(min = 48.dp)`) kullanılır; sabit piksel yükseklikler yasaktır.
- **Çevrimdışı Dayanıklılık:** Ağ kesildiğinde `OfflineCacheBanner` üstte sakin bir şerit olarak görünür ve kurum/pozisyon/il hiyerarşisi yerel Room önbelleğinden kesintisiz üretilir.

---

## 9. Agent Prompt Guide

Yeni bir ekran veya bileşen eklerken şu kuralları uygula:
1. Renkleri sabit hex olarak bileşen içine yazma; `MaterialTheme.colorScheme` ve `KamuFirsatTokens` (`ui/theme/DesignTokens.kt`) kullan.
2. Kartlarda `BorderStroke(KamuFirsatTokens.BorderHairline, MaterialTheme.colorScheme.outlineVariant)` ve `0.dp` gölge tercih et.
3. Ana ekranlarda bilgiyi en fazla 3 görsel satırda özetle; ayrıntıyı bir sonraki detay ekranına taşı.
4. Tüm yeni UI akışlarında açık tema, koyu tema, boş durum, hata durumu ve çevrimdışı önbellek durumlarını birlikte tasarla.
