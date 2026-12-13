---
name: "Kamu Fırsat Design System"
version: "3.0.0-stage5.8"
description: "Editorial, border-first, true-OLED-capable institutional information design system for Kamu Fırsat Android & Web clients — benchmarked against VoltAgent/awesome-design-md (Linear, Vercel, Stripe, Apple, Raycast, Supabase, Notion), InspoAI mobile palette ratios, and Figma Font Pairing principles."
platform: "Android (Jetpack Compose Material 3)"
compliance:
  - "WCAG 2.1 AA Contrast (>= 4.5:1 normal text, >= 3.0:1 UI components)"
  - "Google Play Government Apps Independent Disclaimer"
  - "Offline Bundled SIL OFL 1.1 Fonts with Full Turkish Latin-Extended Support"

theme_modes:
  - id: "system"
    label_tr: "Sistem"
    description: "Cihazın açık/koyu tema ayarını otomatik izler."
  - id: "light"
    label_tr: "Açık"
    description: "Editoryal kırık beyaz zemin (#F7F8FA) ve saf beyaz kartlar (#FFFFFF)."
  - id: "dark"
    label_tr: "Koyu"
    description: "Linear esintili derin arduvaz zemin (#0B111E) ve katmanlı koyu yüzeyler (#131B2E)."
  - id: "amoled_black"
    label_tr: "Saf Siyah (AMOLED)"
    description: "Vercel/Raycast esintili gerçek #000000 OLED zemin, sıfır piksel emisyonu ve ince #1F1F26 kenarlıklar."

surfaces:
  light:
    canvas: "#F7F8FA"
    surface: "#FFFFFF"
    surface_subtle: "#F1F4F8"
    surface_elevated: "#FFFFFF"
    border_hairline: "#E2E8F0"
    border_strong: "#CBD5E1"
    text_primary: "#0F172A"
    text_secondary: "#475569"
    text_muted: "#59677B"
  light_warm:
    canvas: "#FAF8F5"
    surface: "#FFFFFF"
    surface_subtle: "#F3EFE9"
    surface_elevated: "#FFFFFF"
    border_hairline: "#E7E0D6"
    border_strong: "#D4C8B8"
    text_primary: "#1C1917"
    text_secondary: "#57534E"
    text_muted: "#6B635B"
  dark:
    canvas: "#0B111E"
    surface: "#131B2E"
    surface_subtle: "#1A243B"
    surface_elevated: "#1E2A45"
    border_hairline: "#25334F"
    border_strong: "#36496E"
    text_primary: "#F1F5F9"
    text_secondary: "#CBD5E1"
    text_muted: "#94A3B8"
  amoled_black:
    canvas: "#000000"
    surface: "#0A0A0D"
    surface_subtle: "#131318"
    surface_elevated: "#18181F"
    border_hairline: "#1F1F26"
    border_strong: "#32323D"
    text_primary: "#F4F4F6"
    text_secondary: "#B8BAC2"
    text_muted: "#8E9099"

status:
  light:
    positive: "#047857"
    positive_icon: "#059669"
    positive_on: "#FFFFFF"
    positive_soft: "#ECFDF5"
    warning: "#92400E"
    warning_icon: "#D97706"
    warning_on: "#FFFFFF"
    warning_soft: "#FEF3C7"
    urgent: "#B91C1C"
    urgent_on: "#FFFFFF"
    urgent_soft: "#FEF2F2"
    neutral: "#475569"
    neutral_soft: "#F1F5F9"
  dark:
    positive: "#34D399"
    positive_icon: "#34D399"
    positive_on: "#022C22"
    positive_soft: "#0D2F24"
    warning: "#FBBF24"
    warning_icon: "#FBBF24"
    warning_on: "#2E1603"
    warning_soft: "#3B2409"
    urgent: "#FCA5A5"
    urgent_on: "#3B0A0A"
    urgent_soft: "#45151A"
    neutral: "#CBD5E1"
    neutral_soft: "#1E293B"
  amoled_black:
    positive: "#34D399"
    positive_icon: "#34D399"
    positive_on: "#022C22"
    positive_soft: "#09221A"
    warning: "#FBBF24"
    warning_icon: "#FBBF24"
    warning_on: "#2E1603"
    warning_soft: "#2D1A05"
    urgent: "#FCA5A5"
    urgent_on: "#3B0A0A"
    urgent_soft: "#361013"
    neutral: "#C4C6CE"
    neutral_soft: "#18181F"

palettes:
  civic_cobalt:
    label_tr: "Kurumsal Kobalt"
    is_default: true
    light_surface_profile: "light"
    swatch_hex: "#1D4ED8"
    light:
      accent_primary: "#1D4ED8"
      accent_on_primary: "#FFFFFF"
      accent_soft: "#E8F0FE"
      accent_on_soft: "#1E3A8A"
      secondary_accent: "#059669"
      tertiary_accent: "#D97706"
    dark:
      accent_primary: "#60A5FA"
      accent_on_primary: "#091E42"
      accent_soft: "#172B52"
      accent_on_soft: "#DBEAFE"
      secondary_accent: "#34D399"
      tertiary_accent: "#FBBF24"
    amoled_black:
      accent_primary: "#60A5FA"
      accent_on_primary: "#05132E"
      accent_soft: "#10203E"
      accent_on_soft: "#DBEAFE"
      secondary_accent: "#34D399"
      tertiary_accent: "#FBBF24"

  emerald_teal:
    label_tr: "Zümrüt Yeşil"
    is_default: false
    light_surface_profile: "light"
    swatch_hex: "#0F766E"
    light:
      accent_primary: "#0F766E"
      accent_on_primary: "#FFFFFF"
      accent_soft: "#E6F7F5"
      accent_on_soft: "#115E59"
      secondary_accent: "#047857"
      tertiary_accent: "#475569"
    dark:
      accent_primary: "#2DD4BF"
      accent_on_primary: "#042F2E"
      accent_soft: "#103335"
      accent_on_soft: "#CCFBF1"
      secondary_accent: "#34D399"
      tertiary_accent: "#94A3B8"
    amoled_black:
      accent_primary: "#2DD4BF"
      accent_on_primary: "#022423"
      accent_soft: "#0A2527"
      accent_on_soft: "#CCFBF1"
      secondary_accent: "#34D399"
      tertiary_accent: "#94A3B8"

  editorial_slate:
    label_tr: "Editoryal Grafit"
    is_default: false
    light_surface_profile: "light"
    swatch_hex: "#18181B"
    light:
      accent_primary: "#18181B"
      accent_on_primary: "#FFFFFF"
      accent_soft: "#ECECF0"
      accent_on_soft: "#18181B"
      secondary_accent: "#2563EB"
      tertiary_accent: "#52525B"
    dark:
      accent_primary: "#F4F4F5"
      accent_on_primary: "#09090B"
      accent_soft: "#26262E"
      accent_on_soft: "#F4F4F5"
      secondary_accent: "#60A5FA"
      tertiary_accent: "#A1A1AA"
    amoled_black:
      accent_primary: "#F4F4F5"
      accent_on_primary: "#000000"
      accent_soft: "#1B1B22"
      accent_on_soft: "#F4F4F5"
      secondary_accent: "#60A5FA"
      tertiary_accent: "#A1A1AA"

  warm_terracotta:
    label_tr: "Anadolu Bakır"
    is_default: false
    light_surface_profile: "light_warm"
    swatch_hex: "#C2410C"
    light:
      accent_primary: "#C2410C"
      accent_on_primary: "#FFFFFF"
      accent_soft: "#FDECE4"
      accent_on_soft: "#9A3412"
      secondary_accent: "#047857"
      tertiary_accent: "#92400E"
    dark:
      accent_primary: "#FB923C"
      accent_on_primary: "#2A1205"
      accent_soft: "#3D1F10"
      accent_on_soft: "#FFEDD5"
      secondary_accent: "#34D399"
      tertiary_accent: "#FBBF24"
    amoled_black:
      accent_primary: "#FB923C"
      accent_on_primary: "#220D03"
      accent_soft: "#2D150A"
      accent_on_soft: "#FFEDD5"
      secondary_accent: "#34D399"
      tertiary_accent: "#FBBF24"

typography:
  pairing_strategy: "Geometric Editorial Display (Plus Jakarta Sans) + Screen-Engineered Humanist/Neo-Grotesk UI Body (Inter)"
  license: "SIL Open Font License 1.1 (Bundled Offline in res/font/)"
  turkish_glyphs_verified: "İ ı Ş ş Ğ ğ Ö ö Ü ü Ç ç (12/12 cmap verified)"
  families:
    display:
      name: "Plus Jakarta Sans"
      role: "Display, Screen Headlines, Card Titles, Top App Bar"
      resources:
        medium_500: "R.font.plus_jakarta_sans_medium"
        semibold_600: "R.font.plus_jakarta_sans_semibold"
        bold_700: "R.font.plus_jakarta_sans_bold"
    body:
      name: "Inter"
      role: "UI Body Copy, Metadata, Badges, Tabular Numerals"
      resources:
        regular_400: "R.font.inter_regular"
        medium_500: "R.font.inter_medium"
        semibold_600: "R.font.inter_semibold"
  numeric_variant: "tnum"
  scale:
    display_small: { family: "display", size_sp: 26, line_height_sp: 32, weight: 700, tracking_sp: -0.4, features: "tnum" }
    headline_small: { family: "display", size_sp: 22, line_height_sp: 28, weight: 700, tracking_sp: -0.3, features: "tnum" }
    title_large: { family: "display", size_sp: 19, line_height_sp: 25, weight: 600, tracking_sp: -0.2, features: null }
    title_medium: { family: "display", size_sp: 16, line_height_sp: 22, weight: 600, tracking_sp: -0.1, features: null }
    title_small: { family: "display", size_sp: 14, line_height_sp: 20, weight: 600, tracking_sp: 0.0, features: null }
    body_large: { family: "body", size_sp: 15, line_height_sp: 22, weight: 400, tracking_sp: 0.0, features: null }
    body_medium: { family: "body", size_sp: 14, line_height_sp: 20, weight: 400, tracking_sp: 0.0, features: null }
    body_small: { family: "body", size_sp: 12, line_height_sp: 17, weight: 400, tracking_sp: 0.1, features: "tnum" }
    label_large: { family: "body", size_sp: 13, line_height_sp: 18, weight: 600, tracking_sp: 0.1, features: "tnum" }
    label_medium: { family: "body", size_sp: 12, line_height_sp: 16, weight: 600, tracking_sp: 0.15, features: "tnum" }
    label_small: { family: "body", size_sp: 11, line_height_sp: 14, weight: 500, tracking_sp: 0.2, features: "tnum" }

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

# Kamu Fırsat Design System v3.0 (`DESIGN.md`)

Bu doküman; **`VoltAgent/awesome-design-md`** gerçek sistem örnekleri (**Linear, Vercel, Stripe, Apple, Raycast, Supabase, Notion**), **InspoAI** mobil renk kombinasyonu ilkeleri ve **Figma Font Pairings** tipografi kuralları temel alınarak **Kamu Fırsat** uygulamasının v3.0 görsel dilini, 4 tema modunu (gerçek AMOLED Saf Siyah dâhil), 4 küratörlü imza renk paletini ve çevrimdışı gömülü yazı tipi sistemini tanımlar.

---

## 0. Benchmark Comparison Matrix (Gerçek Referans Karşılaştırması)

| Referans Sistem | Gerçek Yüzey Merdiveni & Kenarlıklar | Tipografi & İzleme (Tracking) | Vurgu & Renk Disiplini | Kamu Fırsat v3.0 Uygulaması |
| :--- | :--- | :--- | :--- | :--- |
| **Linear** (`VoltAgent/awesome-design-md/design-md/linear.app`) | Near-black canvas `#010102` → `#0F1011` → `#141516` → `#18191A`; `1px` hairline `#23252A`, strong `#34343A`. | Custom Display (`500–700`, sıkı negatif tracking `-0.4px` ila `-1.8px`) + Text (`400`, `1.5` satır yüksekliği). | Tek kromatik odak (`#5E6AD2`), dekoratif renk gürültüsü yok. | **Koyu Mod (`dark`)** derin arduvaz merdiveni (`#0B111E → #131B2E → #1A243B`), sıkı negatif başlık izleme (`-0.4sp`..`-0.1sp`) ve tek baskın vurgu kuralı. |
| **Vercel** (`VoltAgent/awesome-design-md/design-md/vercel`) | Stark beyaz/kırık beyaz (`#FFFFFF / #FAFAFA / #F5F5F5`), hairline `#EBEBEB`, ink `#171717`. | Geist / Inter, `600` başlıklarda belirgin negatif tracking, `0px` gövde metni. | Monokrom disiplin; yapı ve `1px` kenarlık hiyerarşiyi taşır. | **`editorial_slate` (*Editoryal Grafit*)** paleti (`#18181B / #F4F4F5` + elektrik mavi mikro vurgu) ve `0dp` gölgeli `1dp` border-first kartlar. |
| **Raycast** (`VoltAgent/awesome-design-md/design-md/raycast`) | OLED-yakın koyu merdiven (`#07080A → #0D0D0D → #101111 → #121212`), hairline `#242728` / `rgba(255,255,255,0.08)`, ink `#F4F4F6`. | **Inter** (`calt, kern, liga, ss03`) ve okunaklı satır aralığı; küçük koyu yüzeylerde nefes alan metin. | Saf beyaz (`#FFFFFF`) yerine `#F4F4F6` yumuşatılmış ana metin; doygun renkler yalnızca kategori/durum rozetlerinde. | **`amoled_black` (*Saf Siyah AMOLED*)** modu: `#000000` zemin, `#0A0A0D` kart, `#131318` alt yüzey, `#1F1F26` hairline ve halasyon önleyici `#F4F4F6` ana metin. |
| **Stripe** (`VoltAgent/awesome-design-md/design-md/stripe`) | Açık zemin `#FFFFFF / #F6F9FC`, hairline `#E3E8EE`, derin lacivert mürekkep `#0D253D` ve ikincil `#273951`. | Başlıkta editoryal izleme, parasal ve sayısal veride **tabular numerals (`tnum`)**. | Finansal güven veren soğuk lacivert-mavi altyapı ve erişilebilir semantik rozetler. | **Açık Mod (`light`)** soğuk nötr zemin (`#F7F8FA` / `#FFFFFF`), `#0F172A` mürekkep ve tüm KPSS puan/kontenjan/gün sayaçlarında `tnum`. |
| **Apple** (`VoltAgent/awesome-design-md/design-md/apple`) | `#F5F5F7` parşömen zemin, `#FFFFFF` yüzey, `#000000` koyu tuval, `#1D1D1F` mürekkep, gölgesiz krom. | Display/Text ayrımı (büyük başlıkta sıkı tracking, gövdede ferah okunaklılık). | Tek bir eylem rengi (`#0066CC` / koyuda `#2997FF`) ile UI kromunun geri çekilmesi. | Display (**Plus Jakarta Sans**) ve Text (**Inter**) net rol ayrımı; içerik (kurum/kadro) öne çıkar, krom geri çekilir. |
| **Supabase & Notion** (`awesome-design-md`) | Supabase `#3ECF8E` tek zümrüt vurgu; Notion `#F6F5F4 / #FAFAF9` sıcak taş nötrleri ve `#E5E3DF` hairline. | Temiz, veri-yoğun dokümantasyon/dizin hiyerarşisi. | Yüksek kontrastlı, yormayan semantik rozetler. | **`emerald_teal`** (Supabase esintili dingin zümrüt-çam yeşili) ve **`warm_terracotta`** (Notion sıcak taş/kaymak taşı `#FAF8F5` açık zemin). |
| **InspoAI Mobile Color Guide** (`inspoai.io/blogs/best-color-combinations-for-mobile-apps`) | **60-30-10 / 80-15-5** oran kuralı: %60–80 nötr zemin, %15–30 yüzey/yapısal katman, %5–10 marka vurgusu. | — | Güven veren monokrom mavi (`#1A73E8`), dingin yeşil-teal, yüksek kontrastlı koyu mod ve sıcak toprak/bakır tonları; tüm çiftlerde WCAG AA. | 4 küratörlü paletin her biri %80 nötr / %15 yüzey / %5 vurgu disiplinine uyar; tüm metin/zemin çiftleri matematiksel olarak `>= 4.5:1` doğrulanmıştır. |
| **Figma Font Pairings** (`figma.com/resource-library/font-pairings/`) | — | **Geometrik başlık + Ekran-odaklı nötr gövde:** Başlık karakteri ile yoğun UI metni net rol ayrımına sahip olmalıdır. | — | **Plus Jakarta Sans** (geometrik ama insancıl kavisli başlıklar) + **Inter** (yüksek x-height, küçük boyutta üstün okunaklılık ve `tnum` desteği). |

---

## 1. Visual Theme & Atmosphere

- **Atmosfer:** Sessiz, düzenli, güven veren ve bilişsel yükü düşük editoryal bilgi arayüzü. Kamu personeli alımı takip eden adaylar her gün onlarca kurum ve kadroyu hızlıca tarar; arayüz gürültülü afişler yerine temiz bir **kurum rehberi (directory)** hissi vermelidir.
- **Bilgi Mimarisi İlkesi (3 Katmanlı Odak):**
  1. **Ana Sayfa (Kurumlar):** Her kamu kurumu tek ve sade bir kartta toplanır; aynı kurumun 6 ayrı ilanı ana sayfayı karmaşıklaştırmaz.
  2. **Kurum Detayı (Pozisyonlar & İller):** Kuruma girildiğinde iki açık sekme/bölüm bulunur — *Pozisyonlar* (ayrı kadro satırları) ve *İller* (kurumun alım yaptığı şehirler, dokunarak süzme).
  3. **İlan Detayı (18 Alan):** Seçilen pozisyon üzerinden ilanın tüm resmî ayrıntılarına ve doğrulanmış `.gov.tr` bağlantısına geçilir.
- **Kişiselleştirilebilir Dinginlik (4 Mod × 4 Palet):** Kullanıcılar *Ayarlar → Görünüm* ekranından sistem temasını, Açık modu, Koyu modu veya gerçek **`Saf Siyah (AMOLED)`** modunu seçebilir; aynı ekrandan 4 küratörlü kurumsal paletten birini anında canlı önizlemeyle etkinleştirebilir.
- **Bağımsız Kimlik (Google Play *Government Apps* Uyumu):** Uygulama bağımsız bir bilgilendirme aracıdır; resmî devlet arması, mühür veya bakanlık logosu taklidi kullanılmaz. Bağımsız feragatname görünür ama sakin bir alt şerit/kart olarak korunur.

---

## 2. Color Palette & Roles

### 2.1 Yüzey Merdivenleri (Theme Modes: Light, Dark & AMOLED Pure Black)

| Rol | Açık (`light`) | Sıcak Açık (`light_warm` — *Anadolu Bakır*) | Koyu (`dark` — Linear Slate) | Saf Siyah (`amoled_black` — True OLED) | Kullanım Kuralı |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Canvas (Zemin)** | `#F7F8FA` | `#FAF8F5` | `#0B111E` | `#000000` | Sayfa arka planı. AMOLED modunda gerçek `#000000` sıfır piksel emisyonu sağlar. |
| **Surface (Kart)** | `#FFFFFF` | `#FFFFFF` | `#131B2E` | `#0A0A0D` | Kurum kartı, pozisyon satırı, il satırı, özet panelleri. |
| **Surface Subtle** | `#F1F4F8` | `#F3EFE9` | `#1A243B` | `#131318` | Arama çubuğu dolgusu, pasif segment kapsayıcı, monogram zemini. |
| **Surface Elevated** | `#FFFFFF` | `#FFFFFF` | `#1E2A45` | `#18181F` | `ModalBottomSheet`, diyaloglar ve üst yüzer paneller. |
| **Border Hairline** | `#E2E8F0` | `#E7E0D6` | `#25334F` | `#1F1F26` | Tüm kartlar ve ayırıcı çizgiler (`1dp`). Ağır gölge yerine keskin sınır. |
| **Border Strong** | `#CBD5E1` | `#D4C8B8` | `#36496E` | `#32323D` | Odaklanmış giriş alanları, seçili tema/palet kartı kenarlığı (`1.5dp`). |
| **Text Primary** | `#0F172A` | `#1C1917` | `#F1F5F9` | `#F4F4F6` | Kurum adları, pozisyon başlıkları, ana rakamlar (`16.5:1–19.1:1`). |
| **Text Secondary** | `#475569` | `#57534E` | `#CBD5E1` | `#B8BAC2` | Özet satırları (`3 ilan · 7 pozisyon`, il kapsamı) (`7.5:1–11.5:1`). |
| **Text Muted** | `#59677B` | `#6B635B` | `#94A3B8` | `#8E9099` | Dipnotlar, tarih alt etiketleri, boş durum ikincil metni (`5.4:1–7.3:1`). |

> [!TIP]
> **AMOLED Halasyon Önleme Kuralı:** Saf siyah (`#000000`) üzerinde saf beyaz (`#FFFFFF`) metin OLED panellerde göz yoran parlama (halation) yaratır. Bu nedenle `amoled_black` ana metin token'ı Raycast örneğindeki gibi **`#F4F4F6`** (`19.12:1`) olarak sabitlenmiştir; yalnızca buton içi yüksek vurgu alanlarında saf kontrast kullanılır.

### 2.2 Dört Küratörlü İmza Renk Paleti (4 Curated Accent Palettes — WCAG 2.1 AA)

Her palet InspoAI **80 / 15 / 5** kuralını izler ve tüm modlarda `>= 4.89:1` kontrastı garanti eder:

| Palet ID & Türkçe Ad | Mod | `accent_primary` | `accent_on_primary` | `accent_soft` | `accent_on_soft` | İkincil / Mikro Vurgu | Karakter |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`civic_cobalt`** *(Kurumsal Kobalt — Varsayılan)* | Light | `#1D4ED8` *(6.70:1)* | `#FFFFFF` | `#E8F0FE` | `#1E3A8A` *(9.04:1)* | `#059669` / `#D97706` | Kurumsal güven, yüksek okunaklılık |
| | Dark | `#60A5FA` *(6.75:1)* | `#091E42` | `#172B52` | `#DBEAFE` *(11.45:1)* | `#34D399` / `#FBBF24` | |
| | AMOLED | `#60A5FA` *(7.78:1)* | `#05132E` | `#10203E` | `#DBEAFE` *(13.26:1)* | `#34D399` / `#FBBF24` | |
| **`emerald_teal`** *(Zümrüt Yeşil)* | Light | `#0F766E` *(5.47:1)* | `#FFFFFF` | `#E6F7F5` | `#115E59` *(6.86:1)* | `#047857` / `#475569` | Dingin, odaklanmış, Supabase/finansal yeşil |
| | Dark | `#2DD4BF` *(9.22:1)* | `#042F2E` | `#103335` | `#CCFBF1` *(12.05:1)* | `#34D399` / `#94A3B8` | |
| | AMOLED | `#2DD4BF` *(10.62:1)* | `#022423` | `#0A2527` | `#CCFBF1` *(14.26:1)* | `#34D399` / `#94A3B8` | |
| **`editorial_slate`** *(Editoryal Grafit)* | Light | `#18181B` *(17.72:1)* | `#FFFFFF` | `#ECECF0` | `#18181B` *(15.04:1)* | `#2563EB` *(mikro vurgu)* | Vercel/Apple monokrom minimalizm |
| | Dark | `#F4F4F5` *(15.61:1)* | `#09090B` | `#26262E` | `#F4F4F5` *(13.66:1)* | `#60A5FA` *(mikro vurgu)* | |
| | AMOLED | `#F4F4F5` *(17.99:1)* | `#000000` | `#1B1B22` | `#F4F4F5` *(15.58:1)* | `#60A5FA` *(mikro vurgu)* | |
| **`warm_terracotta`** *(Anadolu Bakır)* | Light *(Warm)* | `#C2410C` *(5.18:1)* | `#FFFFFF` | `#FDECE4` | `#9A3412` *(6.37:1)* | `#047857` / `#92400E` | Sıcak kaymak taşı (`#FAF8F5`) + editoryal bakır |
| | Dark | `#FB923C` *(7.58:1)* | `#2A1205` | `#3D1F10` | `#FFEDD5` *(13.07:1)* | `#34D399` / `#FBBF24` | |
| | AMOLED | `#FB923C` *(8.74:1)* | `#220D03` | `#2D150A` | `#FFEDD5` *(14.98:1)* | `#34D399` / `#FBBF24` | |

### 2.3 Semantik Durum Renkleri (Paletten Bağımsız Sabit Anlam)

| Durum | Açık (`text / soft`) | Koyu (`text / soft`) | AMOLED (`text / soft`) | Kullanım Kuralı |
| :--- | :--- | :--- | :--- | :--- |
| **Positive (Aktif / Doğrulanmış)** | `#047857` / `#ECFDF5` *(5.21:1)* | `#34D399` / `#0D2F24` *(7.54:1)* | `#34D399` / `#09221A` *(8.70:1)* | Normal süreli aktif ilanlar, doğrulanmış `.gov.tr` kaynağı. |
| **Warning (Yaklaşan Son Tarih)** | `#92400E` / `#FEF3C7` *(6.35:1)* | `#FBBF24` / `#3B2409` *(8.72:1)* | `#FBBF24` / `#2D1A05` *(9.97:1)* | Son 2–3 gün yaklaşan son başvuru ve özel şart uyarısı. |
| **Urgent (Acil)** | `#B91C1C` / `#FEF2F2` *(5.91:1)* | `#FCA5A5` / `#45151A` *(8.05:1)* | `#FCA5A5` / `#361013` *(8.92:1)* | Yalnızca son 1 gün / bugün biten başvurular. |
| **Neutral (Bilgi / Pasif)** | `#475569` / `#F1F5F9` | `#CBD5E1` / `#1E293B` | `#C4C6CE` / `#18181F` | KPSS türü, eğitim düzeyi, nötr etiketler. |

---

## 3. Typography Rules (Offline Bundled Font Pairing)

- **Yazı Tipi Eşleştirmesi (Figma Font Pairings İlkesi):**
  - **Display & Başlıklar — `Plus Jakarta Sans` (SIL OFL 1.1):** Geometrik netlik ile sıcak insancıl kavisleri birleştirir; kurum adları ve ekran başlıklarına modern editoryal kimlik kazandırır.
    - Gömülü statik `.ttf` kaynakları (`android/app/src/main/res/font/`):
      - `plus_jakarta_sans_medium.ttf` (`FontWeight.Medium` / 500)
      - `plus_jakarta_sans_semibold.ttf` (`FontWeight.SemiBold` / 600)
      - `plus_jakarta_sans_bold.ttf` (`FontWeight.Bold` / 700)
  - **UI Gövde, Meta & Rakamlar — `Inter` (SIL OFL 1.1):** Ekran okuması için özel tasarlanmış yüksek x-height oranlı, küçük puntolarda (`11sp–14sp`) olağanüstü okunaklı neo-grotesk gövde yazı tipi; yerel `tnum` (tabular numerals) OpenType özelliği içerir.
    - Gömülü statik `.ttf` kaynakları (`android/app/src/main/res/font/`):
      - `inter_regular.ttf` (`FontWeight.Normal` / 400)
      - `inter_medium.ttf` (`FontWeight.Medium` / 500)
      - `inter_semibold.ttf` (`FontWeight.SemiBold` / 600)
- **Türkçe Karakter Doğrulaması:** Altı `.ttf` dosyasının tamamı `cmap` seviyesinde 12 Türkçe Latin-Extended kod noktasını (`İ/ı/Ş/ş/Ğ/ğ/Ö/ö/Ü/ü/Ç/ç`) ve `GSUB` tablosunda `tnum` özelliğini barındırır; internet bağlantısı gerektirmez.
- **Tipografi Ölçeği:**
  - `displaySmall` (`Plus Jakarta Sans Bold`, `26sp / 32sp`, `-0.4sp`, `tnum`): Büyük sayısal özetler ve karşılama başlıkları.
  - `headlineSmall` (`Plus Jakarta Sans Bold`, `22sp / 28sp`, `-0.3sp`, `tnum`): Kurum Detay ve İlan Detay ekran başlıkları.
  - `titleLarge` (`Plus Jakarta Sans SemiBold`, `19sp / 25sp`, `-0.2sp`): Üst uygulama çubuğu (`Kamu Fırsat`).
  - `titleMedium` (`Plus Jakarta Sans SemiBold`, `16sp / 22sp`, `-0.1sp`): Kurum Kartı adı (`maxLines = 2`, ellipsis), Pozisyon başlığı.
  - `titleSmall` (`Plus Jakarta Sans SemiBold`, `14sp / 20sp`, `0.0sp`): Alt bölüm başlıkları ve ayar grup başlıkları.
  - `bodyLarge` (`Inter Regular`, `15sp / 22sp`, `0.0sp`): Uzun başvuru açıklamaları ve şart paragrafları.
  - `bodyMedium` (`Inter Regular`, `14sp / 20sp`, `0.0sp`): Kurum kartı özet satırı ve standart liste içeriği.
  - `bodySmall` (`Inter Regular`, `12sp / 17sp`, `+0.1sp`, `tnum`): İkincil meta bilgisi, il sayısı, tarihler.
  - `labelLarge` (`Inter SemiBold`, `13sp / 18sp`, `+0.1sp`, `tnum`): Birincil buton etiketleri ve sekme başlıkları.
  - `labelMedium` (`Inter SemiBold`, `12sp / 16sp`, `+0.15sp`, `tnum`): Durum rozetleri, KPSS etiketleri (`maxLines = 1`).
  - `labelSmall` (`Inter Medium`, `11sp / 14sp`, `+0.2sp`, `tnum`): Alt gezinme çubuğu etiketleri ve kompakt sayaçlar.

---

## 4. Component Stylings

- **Kurum Kartı (`InstitutionCard`):**
  - `surface` arka planı, `16dp` köşe yuvarlaklığı, `1dp` `border_hairline`, `0dp` gölge (border-first).
  - Sol: `InstitutionLogoBadge` (`44dp` kartta, `52dp` kurum başlığında, `32dp` ilan satırında, `12dp`/`8dp` köşe). Yalnızca canlı doğrulanmış yüksek çözünürlüklü `https://` SVG veya `>=64px` PNG/WebP kurum logosu (`coil-svg` + `<64px` bulanıklık önleme kapısı) yüklendiğinde Açık, Koyu ve Saf Siyah (`#000000` AMOLED) modlarda okunaklılık için **`#FFFFFF` beyaz iç destek zemini (`5dp`/`4dp` padding) + `1dp` `hairline` kenarlık** uygulanır; çevrimdışı/yüklenme/hata veya `<64px` bulanık görsel durumunda kategoriye özel keskin vektör amblemine (`university`/`justice`/`health`/`security`/`economy`/`agriculture`/`energy_water`/`ministry`/`municipality`) veya kurum monogramına (`public`) düşer.
  - En fazla **3 katmanlı** sade içerik:
    1. Kurum Adı (`titleMedium`) + sağda tek aciliyet/kalan gün rozeti (`labelMedium`, `tnum`).
    2. Tek satır özet (`3 ilan · 7 pozisyon` ve `Türkiye Geneli` / `Ankara, İstanbul +4 il`).
    3. Alt şerit: En fazla 3 sessiz etiket (`P94`, `KPSS Şartsız`, `Taban 60+`) + sağda yön oku (`›`).
- **Görünüm & Tema Seçici (`Segmented Control` / `ThemeModePicker`):**
  - `surface_subtle` kapsayıcı içinde 4 tema modu (*Sistem*, *Açık*, *Koyu*, *Saf Siyah*); aktif seçenek `surface` dolgusu ve `1.5dp` `accent_primary` kenarlıkla ayrılır.
- **Palet Seçici (`AccentPalettePicker`):**
  - 4 palet kartı (*Kurumsal Kobalt*, *Zümrüt Yeşil*, *Editoryal Grafit*, *Anadolu Bakır*); her kartta canlı 3-renkli önizleme dairesi (`canvas`, `surface`, `accent_primary`), Türkçe palet adı ve seçili durumda `1.5dp` `accent_primary` çerçeve + onay ikonu.
- **Pozisyon Satırı (`InstitutionPositionCard`):**
  - Pozisyon adı `Plus Jakarta Sans SemiBold` (`titleMedium`), altında `Inter` (`bodySmall`, `tnum`) ile kontenjan + KPSS/taban puan + il kapsamı; sağda kalan gün rozeti.
- **İl Satırı (`InstitutionProvinceRow`):**
  - Sol: Konum ikonu (`TÜRKİYE GENELİ` için vurgulu rozet), ortada il adı, sağda `X pozisyon · Y ilan` (`tnum`) + ok (`›`).
- **Arama Çubuğu:** `14dp` köşe yuvarlaklığı, `surface` (AMOLED'de `#0A0A0D`) dolgusu, `1dp` `border_hairline` (odakta `1.5dp` `accent_primary`), tek satır, temizleme butonu.

---

## 5. Layout Principles

- **4dp Tabanlı Boşluk Ölçeği:** Ekran yatay kenar boşluğu `16dp`, kart içi dolgu `16dp`, kartlar arası dikey boşluk `10dp`–`12dp`, bölümler arası `16dp`–`24dp`.
- **Nefes Alanı (Breathing Room):** Kartların içi sıkıştırılmaz; uzun şart metinleri veya çok satırlı kadro listeleri ana sayfaya konulmaz, Kurum Detay ve İlan Detay katmanlarına bırakılır.
- **Dokunma Hedefleri:** Tüm tıklanabilir satırlar, çipler, tema/palet kartları, sekmeler ve ikon butonları en az `48dp` erişilebilir dokunma yüksekliğine sahiptir.

---

## 6. Depth & Elevation

- **Border-First Yaklaşım (Linear / Vercel / Raycast):** Klasik ağır Material gölgeleri (`4dp–8dp`) kullanılmaz.
  - Açık mod: `canvas (#F7F8FA)` → `surface (#FFFFFF)` + `1dp border_hairline (#E2E8F0)`.
  - Koyu mod: `canvas (#0B111E)` → `surface (#131B2E)` + `1dp border_hairline (#25334F)`.
  - AMOLED Saf Siyah: `canvas (#000000)` → `surface (#0A0A0D)` + `1dp border_hairline (#1F1F26)` → `surface_elevated (#18181F)` + `1dp border_strong (#32323D)`.
- **Alt Gezinme & Modal Sayfalar:** `NavigationBar` ve `ModalBottomSheet` gölge yerine `1dp` üst `border_hairline` ve bir kademe açık yüzey tonu (`surface` / `surface_elevated`) ile ayrılır; AMOLED modunda `NavigationBar` `#000000` veya `#0A0A0D` zeminle kusursuz bütünleşir.

---

## 7. Do's and Don'ts

- **YAP:** Tüm tema modlarında (`system`, `light`, `dark`, `amoled_black`) ve 4 paletin tamamında `MaterialTheme.colorScheme` ve `KamuFirsatTheme` token'larını kullan.
- **YAP:** AMOLED Saf Siyah modunda ekran arka planını gerçekten `#000000` tut; kart ayrımını `#0A0A0D` + `1dp #1F1F26` hairline ile kur.
- **YAP:** Başlık/kurum adlarında `Plus Jakarta Sans`, gövde metinleri ve tablo/sayaç rakamlarında `Inter` (`tnum`) kullan.
- **YAP:** Kırmızı/turuncu semantik renkleri yalnızca gerçek başvuru aciliyeti (`Son 1 Gün` / `Son 3 Gün`) için sakla.
- **YAP:** Bağımsız bilgilendirme feragatnamesini görünür ama sakin bir alt dipnot/kart olarak koru; `InstitutionLogoBadge` içindeki yüksek çözünürlüklü SVG/PNG kurum logolarını yalnızca **kaynak/kurum tanımlama (source attribution)** amacıyla kullan, asla uygulama ikonu/marka kimliği yerine koyma, `<64px` bulanık favicon'ları reddet ve Koyu/AMOLED modlarda daima beyaz (`#FFFFFF`) iç destek zemini + `1dp` hairline ile sergile.
- **YAPMA:** Bileşen içine sabit hex renk yazma; hardcoded `Color(0xFF...)` kullanımı palet/AMOLED geçişlerini bozar.
- **YAPMA:** AMOLED modunda saf siyah (`#000000`) kartı kenarlıksız saf siyah zemin üstüne koyma veya saf `#FFFFFF` büyük metin bloğuyla halasyon yaratma.
- **YAPMA:** Ana sayfa kartına 4'ten fazla renkli rozet, uzun açıklama paragrafları veya devlet arması/mührü taklidi ekleme.

---

## 8. Responsive Behavior

- **Kompakt Telefonlar (`360dp`–`411dp`):** Yatay kaydırılabilir kategori çipleri, `FlowRow` ile satır kırabilen etiketler, 2×2 ızgaraya uyumlu palet seçici kartları, kurum adında `maxLines = 2` + ellipsis.
- **Büyük Yazı Tipi (`fontScale >= 1.3`):** Yatay satırlarda metinlerin ezilmemesi için ağırlıklı (`weight(1f)`) alanlar ve esnek yükseklik (`heightIn(min = 48.dp)`) kullanılır; sabit piksel yükseklikler yasaktır.
- **Sistem Çubukları (Edge-to-Edge):** `light` modda koyu durum çubuğu ikonları; `dark` ve `amoled_black` modlarda açık durum çubuğu ikonları ve şeffaf/uyumlu gezinme çubuğu uygulanır.
- **Çevrimdışı Dayanıklılık:** Gömülü `.ttf` yazı tipleri ve Room önbelleği sayesinde ağ kesildiğinde tipografi ve kurum/pozisyon/il hiyerarşisi sıfır bozulmayla çalışır.

---

## 9. Agent Prompt Guide

Yeni bir ekran veya bileşen eklerken şu kuralları uygula:
1. Renkleri sabit hex olarak bileşen içine yazma; `MaterialTheme.colorScheme` ve `KamuFirsatSemanticColors` (veya `LocalKamuFirsatColors`) token'larını kullan.
2. Tema modu (`ThemeMode`: `SYSTEM`, `LIGHT`, `DARK`, `AMOLED_BLACK`) ve palet (`AccentPalette`: `CIVIC_COBALT`, `EMERALD_TEAL`, `EDITORIAL_SLATE`, `WARM_TERRACOTTA`) tercihlerini DataStore'da sakla ve `KamuFirsatTheme(themeMode, accentPalette)` üzerinden uygula.
3. Kartlarda `BorderStroke(KamuFirsatTokens.BorderHairline, MaterialTheme.colorScheme.outlineVariant)` ve `0.dp` gölge tercih et; `amoled_black` modunda kart yüzeyinin `surface` (`#0A0A0D`), sayfanın `background` (`#000000`) olduğundan emin ol.
4. Başlık stillerinde `PlusJakartaSansFontFamily`, gövde/etiket stillerinde `InterFontFamily` ve sayısal rozetlerde `fontFeatureSettings = "tnum"` kullan.
5. Tüm yeni UI akışlarını 4 tema modunda (`light`, `dark`, `amoled_black`, `warm_terracotta` açık), boş durum, hata durumu ve çevrimdışı önbellek durumlarıyla birlikte doğrula.
