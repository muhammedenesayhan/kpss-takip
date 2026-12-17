package com.kamufirsat.app.core.util

import com.kamufirsat.app.data.local.entity.ListingEntity
import com.kamufirsat.app.data.remote.dto.InstitutionDetailResponseDto
import com.kamufirsat.app.data.remote.dto.InstitutionPositionDto
import com.kamufirsat.app.data.remote.dto.InstitutionProvinceDto
import com.kamufirsat.app.data.remote.dto.InstitutionSummaryDto
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import java.net.URI
import java.util.Locale

data class InstitutionSummary(
    val institution: String,
    val listingCount: Int,
    val positionCount: Int,
    val totalQuotaSummary: String,
    val provinces: List<String>,
    val provinceCount: Int,
    val isNationwide: Boolean,
    val kpssCodes: List<String>,
    val minScoreNumeric: Double?,
    val earliestEndDate: String?,
    val daysRemaining: Int?,
    val hasSpecialConditions: Boolean,
    val samplePositions: List<String>,
    val verifiedAll: Boolean,
    val officialDomain: String = "",
    val logoUrl: String = "",
    val institutionCategory: String = "public",
)

data class InstitutionPosition(
    val listingId: Int,
    val positionTitle: String,
    val listingTitle: String,
    val quota: String,
    val kpssType: String,
    val kpssCodes: List<String>,
    val minScore: String,
    val minScoreNumeric: Double?,
    val provinces: List<String>,
    val locations: String,
    val hasSpecialConditions: Boolean,
    val status: String,
    val endDate: String?,
    val daysRemaining: Int?,
    val verified: Boolean,
    val officialUrl: String,
    val isBookmarked: Boolean,
)

data class InstitutionProvince(
    val province: String,
    val listingCount: Int,
    val positionCount: Int,
    val isNationwide: Boolean,
)

data class InstitutionDetail(
    val summary: InstitutionSummary,
    val positions: List<InstitutionPosition>,
    val provinces: List<InstitutionProvince>,
    val disclaimer: String = "",
)

/**
 * Saf Kotlin çevrimdışı Kurum Gruplayıcı ve DTO eşleyici:
 * - Ağ erişimi varken API yanıtlarını domain modellere dönüştürür.
 * - Ağ yokken yerel Room ilan önbelleğinden birebir aynı Kurum -> Pozisyonlar / İller yapısını üretir.
 */
object InstitutionGrouper {
    const val NATIONWIDE_LABEL = "TÜRKİYE GENELİ"
    private const val FALLBACK_INSTITUTION = "Diğer Kamu Kurumları"
    private val trLocale = Locale("tr", "TR")
    private val quotaRegex = Regex("""\b(\d{1,6})\b""")
    private val splitRegex = Regex("""[,;/|]+""")
    private val hostnameRegex = Regex("""^[a-z0-9.-]+\.[a-z]{2,}$""")
    private val ignoreMonogramWords = setOf("t.c.", "tc", "ve", "ile", "genel", "müdürlüğü", "başkanlığı")
    private val parserJson = Json { ignoreUnknownKeys = true; isLenient = true }

    private val allowedPublicDomainSuffixes = listOf(
        ".gov.tr",
        ".edu.tr",
        ".bel.tr",
        ".pol.tr",
        ".tsk.tr",
        ".org.tr",
        ".net.tr",
    )

    private val aggregatorHosts = setOf(
        "kariyerkapisi.gov.tr",
        "kariyerkapisi.cbiko.gov.tr",
        "isealimkariyerkapisi.cbiko.gov.tr",
        "esube.iskur.gov.tr",
        "iskur.gov.tr",
        "resmigazete.gov.tr",
        "ilan.gov.tr",
        "kamuilan.sbb.gov.tr",
        "turkiye.gov.tr",
    )

    private val aggregatorHostSuffixes = listOf(
        ".kariyerkapisi.gov.tr",
        ".kariyerkapisi.cbiko.gov.tr",
        ".turkiye.gov.tr",
    )

    /**
     * Backend `app/services/institution_service.py` ile birebir hizalı, canlı doğrulanmış
     * yüksek çözünürlüklü SVG ve >=250px PNG resmî kurum logoları.
     * Bulanık 16x16 favicon servisleri ASLA kullanılmaz.
     */
    private val verifiedHighResLogos: Map<String, String> = mapOf(
        "gib.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/5/50/Gelir_%C4%B0daresi_Ba%C5%9Fkanl%C4%B1%C4%9F%C4%B1_logo.svg",
        "etimaden.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/f/fa/Eti_Maden_logo.svg",
        "dsi.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/0/00/Logo_-_T%C3%BCrkisches_Amt_f%C3%BCr_Wasserwirtschaft.svg",
        "tarimorman.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/6/6d/Tar%C4%B1m_ve_Orman_Bakanl%C4%B1%C4%9F%C4%B1_logo.svg",
        "egm.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/a/ac/Logo_of_General_Directorate_of_Security_%28Turkey%29.svg",
        "ab.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/2/2e/Logo_of_the_Turkish_Application_to_the_European_Union.svg",
        "bandirma.edu.tr" to "https://www.bandirma.edu.tr/Content/v2/images/logo_banu.png",
        "hsk.gov.tr" to "https://upload.wikimedia.org/wikipedia/tr/4/41/HSK_logo.png",
        "selcuk.edu.tr" to "https://upload.wikimedia.org/wikipedia/tr/f/f5/Sel%C3%A7uk_%C3%9Cniversitesi_logosu.png",
        "alanya.edu.tr" to "https://upload.wikimedia.org/wikipedia/tr/2/2e/Alkulogo.png",
        "iuc.edu.tr" to "https://upload.wikimedia.org/wikipedia/commons/7/78/%C4%B0stanbul_%C3%9Cniversitesi-Cerrahpa%C5%9Fa_logo.svg",
        "atk.gov.tr" to "https://upload.wikimedia.org/wikipedia/tr/4/48/Adli_T%C4%B1p_Kurumu_logo.png",
        "sivas.edu.tr" to "https://upload.wikimedia.org/wikipedia/tr/4/4c/Sivas_Bilim_ve_Teknoloji_%C3%9Cniversitesi_logosu.png",
        "artuklu.edu.tr" to "https://upload.wikimedia.org/wikipedia/commons/2/20/Mardin_Artuklu_University_logo.svg",
        "tccb.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/d/d8/Emblem_of_the_President_of_Turkey.png",
        "saglik.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/thumb/2/2c/Logo_of_Ministry_of_Health_%28Turkey%29.png/250px-Logo_of_Ministry_of_Health_%28Turkey%29.png",
        "adalet.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/d/db/Logo_of_Ministry_of_Justice_%28Turkey%29.svg",
        "meb.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/c/cc/Milli_E%C4%9Fitim_Bakanl%C4%B1%C4%9F%C4%B1_Logo.svg",
        "jandarma.gov.tr" to "https://upload.wikimedia.org/wikipedia/tr/6/6e/Jandarma_Genel_Komutanl%C4%B1%C4%9F%C4%B1_logo.png",
        "icisleri.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/3/34/InteriorMinistryTR.png",
        "hmb.gov.tr" to "https://upload.wikimedia.org/wikipedia/tr/5/5d/Hmb_logo.png",
        "afad.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/e/e5/AFAD_logo.svg",
        "tubitak.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/0/05/T%C3%9CB%C4%B0TAK_logo.svg",
        "tcdd.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/c/c0/TCDD_Ta%C5%9F%C4%B1mac%C4%B1l%C4%B1k_Logo.png",
        "sgk.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/0/00/T.C._Sosyal_G%C3%BCvenlik_Kurumu_logo.svg",
        "iskur.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/1/19/T%C3%BCrkiye_%C4%B0%C5%9F_Kurumu_logo.svg",
        "osym.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/3/33/%C3%96SYM.svg",
        "diyanet.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/4/46/Diyanet_%C4%B0%C5%9Fleri_Ba%C5%9Fkanl%C4%B1%C4%9F%C4%B1_yeni_logo.svg",
        "msb.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/e/e9/MSB-Logo.png",
        "uab.gov.tr" to "https://upload.wikimedia.org/wikipedia/tr/f/f1/T%C3%BCrkiye_Cumhuriyeti_Ula%C5%9Ft%C4%B1rma%2C_Denizcilik_ve_Haberle%C5%9Fme_Bakanl%C4%B1%C4%9F%C4%B1_logo.png",
        "csb.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/d/d9/%C3%87evre%2C_%C5%9Eehircilik_ve_%C4%B0klim_De%C4%9Fi%C5%9Fikli%C4%9Fi_Bakanl%C4%B1%C4%9F%C4%B1_logo.png",
        "gsb.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/0/04/Gen%C3%A7lik_ve_Spor_Bakanl%C4%B1%C4%9F%C4%B1.svg",
        "aile.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/d/de/T.C._Aile_ve_Sosyal_Hizmetler_Bakanl%C4%B1%C4%9F%C4%B1_logo.svg",
        "csgb.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/c/c6/T.C._%C3%87al%C4%B1%C5%9Fma_ve_Sosyal_G%C3%BCvenlik_Bakanl%C4%B1%C4%9F%C4%B1_logo.svg",
        "ticaret.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/c/c5/Ticaret_Bakanl%C4%B1%C4%9F%C4%B1_logo.svg",
        "sanayi.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/a/ac/Sanayi_ve_Teknoloji_Bakanl%C4%B1%C4%9F%C4%B1_logo.svg",
        "ktb.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/9/90/Ministry_of_Culture_and_Tourism_%28Turkey%29_logo.svg",
        "enerji.gov.tr" to "https://upload.wikimedia.org/wikipedia/tr/2/2d/Enerji_tabii_kaynaklar_bakanligi_logo.png",
        "mfa.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/c/c6/Republic_of_T%C3%BCrkiye_Ministry_of_Foreign_Affairs_logo.svg",
        "sg.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/e/e5/Sahil_G%C3%BCvenlik_Komutanl%C4%B1%C4%9F%C4%B1_Br%C3%B6vesi.png",
        "kgm.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/e/ea/KGM_logo.svg",
        "ptt.gov.tr" to "https://upload.wikimedia.org/wikipedia/tr/a/a7/Ptt_yenilogo.png",
        "tcmb.gov.tr" to "https://upload.wikimedia.org/wikipedia/commons/5/58/TCMB_logo.svg",
    )

    private val institutionDomainKeywords: List<Pair<String, String>> = listOf(
        // Üniversiteler
        "bandırma onyedi eylül" to "bandirma.edu.tr",
        "selçuk üniversitesi" to "selcuk.edu.tr",
        "alanya alaaddin keykubat" to "alanya.edu.tr",
        "cerrahpaşa" to "iuc.edu.tr",
        "sivas bilim ve teknoloji" to "sivas.edu.tr",
        "mardin artuklu" to "artuklu.edu.tr",
        // Gelir, Hazine, Maliye ve Denetim
        "gelir idaresi" to "gib.gov.tr",
        "tüik" to "tuik.gov.tr",
        "türkiye istatistik" to "tuik.gov.tr",
        "bddk" to "bddk.gov.tr",
        "bankacılık düzenleme" to "bddk.gov.tr",
        "sermaye piyasası" to "spk.gov.tr",
        "spk" to "spk.gov.tr",
        "merkez bankası" to "tcmb.gov.tr",
        "tcmb" to "tcmb.gov.tr",
        "rekabet" to "rekabet.gov.tr",
        "sayıştay" to "sayistay.gov.tr",
        "hazine ve maliye" to "hmb.gov.tr",
        // Enerji ve Maden
        "eti maden" to "etimaden.gov.tr",
        "botaş" to "botas.gov.tr",
        "botas" to "botas.gov.tr",
        "türkiye petrolleri" to "tpao.gov.tr",
        "tpao" to "tpao.gov.tr",
        "teiaş" to "teias.gov.tr",
        "teias" to "teias.gov.tr",
        "eüaş" to "euas.gov.tr",
        "euas" to "euas.gov.tr",
        "enerji ve tabii" to "enerji.gov.tr",
        // Tarım, Orman, Su
        "devlet su işleri" to "dsi.gov.tr",
        "dsi" to "dsi.gov.tr",
        "toprak mahsulleri" to "tmo.gov.tr",
        "tmo" to "tmo.gov.tr",
        "çaykur" to "caykur.gov.tr",
        "caykur" to "caykur.gov.tr",
        "tarım ve orman" to "tarimorman.gov.tr",
        "doğa koruma" to "tarimorman.gov.tr",
        "orman genel" to "tarimorman.gov.tr",
        // Sağlık
        "sağlık bakanlığı" to "saglik.gov.tr",
        "halk sağlığı" to "saglik.gov.tr",
        // Adalet ve Yüksek Yargı
        "hakimler ve savcılar" to "hsk.gov.tr",
        "hsk" to "hsk.gov.tr",
        "adli tıp" to "atk.gov.tr",
        "danıştay" to "danistay.gov.tr",
        "yargıtay" to "yargitay.gov.tr",
        "adalet bakanlığı" to "adalet.gov.tr",
        // İçişleri ve Güvenlik
        "emniyet genel" to "egm.gov.tr",
        "polis" to "egm.gov.tr",
        "jandarma" to "jandarma.gov.tr",
        "sahil güvenlik" to "sg.gov.tr",
        "afad" to "afad.gov.tr",
        "afet ve acil durum" to "afad.gov.tr",
        "içişleri" to "icisleri.gov.tr",
        // Millî Savunma
        "makine ve kimya" to "mke.gov.tr",
        "mke" to "mke.gov.tr",
        "milli savunma" to "msb.gov.tr",
        "millî savunma" to "msb.gov.tr",
        // Eğitim ve Bilim
        "milli eğitim" to "meb.gov.tr",
        "millî eğitim" to "meb.gov.tr",
        "ösym" to "osym.gov.tr",
        "yükseköğretim kurulu" to "yok.gov.tr",
        "yök" to "yok.gov.tr",
        "tübitak" to "tubitak.gov.tr",
        // Ulaştırma ve Altyapı
        "karayolları" to "kgm.gov.tr",
        "devlet demiryolları" to "tcdd.gov.tr",
        "tcdd" to "tcdd.gov.tr",
        "ptt" to "ptt.gov.tr",
        "devlet hava meydanları" to "dhmi.gov.tr",
        "dhmi" to "dhmi.gov.tr",
        "kıyı emniyeti" to "kiyiemniyeti.gov.tr",
        "türksat" to "turksat.com.tr",
        "ulaştırma ve altyapı" to "uab.gov.tr",
        // Çevre, Tapu, Meteoroloji
        "tapu ve kadastro" to "tkgm.gov.tr",
        "meteoroloji" to "mgm.gov.tr",
        "çevre, şehircilik" to "csb.gov.tr",
        "çevre şehircilik" to "csb.gov.tr",
        "çevre ve şehircilik" to "csb.gov.tr",
        // Çalışma, Sosyal Güvenlik ve Aile (Bakanlık eşleşmesi SGK'dan önce)
        "çalışma ve sosyal" to "csgb.gov.tr",
        "sosyal güvenlik" to "sgk.gov.tr",
        "sgk" to "sgk.gov.tr",
        "türkiye iş kurumu" to "iskur.gov.tr",
        "işkur" to "iskur.gov.tr",
        "aile ve sosyal" to "aile.gov.tr",
        // Diğer Bakanlık ve Kurumlar
        "avrupa birliği" to "ab.gov.tr",
        "helal akreditasyon" to "hak.gov.tr",
        "ticaret bakanlığı" to "ticaret.gov.tr",
        "sanayi ve teknoloji" to "sanayi.gov.tr",
        "gençlik ve spor" to "gsb.gov.tr",
        "kültür ve turizm" to "ktb.gov.tr",
        "dışişleri" to "mfa.gov.tr",
        "diyanet" to "diyanet.gov.tr",
        "trt" to "trt.net.tr",
        "kızılay" to "kizilay.org.tr",
        "cumhurbaşkanlığı" to "tccb.gov.tr",
    )

    private val categoryKeywordRules: List<Pair<String, List<String>>> = listOf(
        "university" to listOf(
            "üniversite", "rektörlük", "rektörlüğü", "yüksek teknoloji enstitü", "yükseköğretim", "yök",
        ),
        "justice" to listOf(
            "adalet", "hakimler ve savcılar", "hsk", "adli tıp", "danıştay", "yargıtay",
            "anayasa mahkemesi", "ceza ve tevkifevleri", "başsavcılık", "mahkeme",
        ),
        "health" to listOf(
            "sağlık bakanlığı", "halk sağlığı", "hastane", "sağlık müdürlüğü", "kızılay",
        ),
        "security" to listOf(
            "emniyet", "polis", "jandarma", "sahil güvenlik", "milli savunma", "millî savunma",
            "makine ve kimya", "mke", "afad", "afet ve acil durum", "içişleri", "göç idaresi",
        ),
        "energy_water" to listOf(
            "devlet su işleri", "dsi", "eti maden", "enerji ve tabii", "botaş", "botas",
            "tpao", "türkiye petrolleri", "teiaş", "teias", "eüaş", "euas",
            "maden tetkik", "su ve kanalizasyon",
        ),
        "agriculture" to listOf(
            "tarım ve orman", "doğa koruma", "orman genel", "toprak mahsulleri", "tmo",
            "çaykur", "caykur", "tarım işletmeleri", "et ve süt",
        ),
        "economy" to listOf(
            "gelir idaresi", "hazine ve maliye", "merkez bankası", "tcmb", "bddk", "spk",
            "sermaye piyasası", "rekabet", "sayıştay", "tüik", "türkiye istatistik",
            "ticaret bakanlığı", "sgk", "sosyal güvenlik", "işkur", "türkiye iş kurumu",
            "çalışma ve sosyal", "helal akreditasyon",
        ),
        "municipality" to listOf(
            "belediye", "büyükşehir", "il özel idare",
        ),
        "ministry" to listOf(
            "bakanlığı", "bakanlık", "avrupa birliği", "cumhurbaşkanlığı", "diyanet",
            "ulaştırma", "karayolları", "tcdd", "devlet demiryolları", "ptt", "dhmi",
            "kıyı emniyeti", "çevre", "tapu ve kadastro", "meteoroloji", "gençlik ve spor",
            "aile ve sosyal", "kültür ve turizm", "sanayi ve teknoloji", "tübitak",
            "milli eğitim", "millî eğitim", "ösym", "dışişleri", "trt",
        ),
    )

    private fun matchesKeyword(lowerName: String, keyword: String): Boolean {
        if (keyword.length <= 5 && !keyword.contains(' ')) {
            val regex = Regex("""(?<![a-z0-9çğıöşü])${Regex.escape(keyword)}(?![a-z0-9çğıöşü])""")
            return regex.containsMatchIn(lowerName)
        }
        return lowerName.contains(keyword)
    }

    fun resolveCategory(institutionName: String): String {
        val lowerName = ListingFormatters.turkishLower(normalizeName(institutionName))
        for ((category, keywords) in categoryKeywordRules) {
            if (keywords.any { matchesKeyword(lowerName, it) }) {
                return category
            }
        }
        return "public"
    }

    fun resolveOfficialDomain(
        institutionName: String,
        officialUrls: List<String> = emptyList(),
    ): String {
        val lowerName = ListingFormatters.turkishLower(normalizeName(institutionName))
        for ((keyword, domain) in institutionDomainKeywords) {
            if (matchesKeyword(lowerName, keyword)) {
                return domain
            }
        }

        val allowIskur = lowerName.contains("işkur") || lowerName.contains("iş kurumu")
        val allowCbiko = lowerName.contains("cumhurbaşkanlığı") || lowerName.contains("insan kaynakları ofisi")
        val allowSbb = lowerName.contains("strateji ve bütçe")

        for (rawUrl in officialUrls) {
            val safeUrl = SafeUrlOpener.validateHttpUrl(rawUrl) ?: continue
            val host = try {
                URI(safeUrl).host?.lowercase(Locale.ROOT)?.removePrefix("www.").orEmpty()
            } catch (_: Exception) {
                ""
            }
            if (host.isEmpty() || host.contains("..") || !hostnameRegex.matches(host)) {
                continue
            }
            val hasAllowedSuffix = allowedPublicDomainSuffixes.any { host.endsWith(it) }
            if (!hasAllowedSuffix) {
                continue
            }
            val isAggregator = host in aggregatorHosts || aggregatorHostSuffixes.any { host.endsWith(it) }
            if (isAggregator) {
                val allowedAggregator = when {
                    host.endsWith("iskur.gov.tr") && allowIskur -> true
                    host.endsWith("cbiko.gov.tr") && allowCbiko -> true
                    host.endsWith("sbb.gov.tr") && allowSbb -> true
                    else -> false
                }
                if (!allowedAggregator) {
                    continue
                }
            }
            return host
        }
        return ""
    }

    fun resolveLogoUrl(
        institutionName: String,
        officialUrls: List<String> = emptyList(),
    ): String {
        val domain = resolveOfficialDomain(institutionName, officialUrls)
        return verifiedHighResLogos[domain].orEmpty()
    }

    private val ablativeSuffixReplacements: List<Triple<String, String, String>> = listOf(
        Triple("rektörlüğünden", "Rektörlüğü", "REKTÖRLÜĞÜ"),
        Triple("müdürlüğünden", "Müdürlüğü", "MÜDÜRLÜĞÜ"),
        Triple("başkanlığından", "Başkanlığı", "BAŞKANLIĞI"),
        Triple("bakanlığından", "Bakanlığı", "BAKANLIĞI"),
        Triple("komutanlığından", "Komutanlığı", "KOMUTANLIĞI"),
        Triple("dekanlığından", "Dekanlığı", "DEKANLIĞI"),
        Triple("valiliğinden", "Valiliği", "VALİLİĞİ"),
        Triple("kaymakamlığından", "Kaymakamlığı", "KAYMAKAMLIĞI"),
        Triple("belediyesinden", "Belediyesi", "BELEDİYESİ"),
        Triple("kurumundan", "Kurumu", "KURUMU"),
        Triple("enstitüsünden", "Enstitüsü", "ENSTİTÜSÜ"),
    )

    fun normalizeName(raw: String?): String {
        val cleaned = raw.orEmpty()
            .trim()
            .replace(Regex("\\s+"), " ")
            .trimEnd(':', '-', '–', '—')
            .trim()
        if (cleaned.isBlank()) return FALLBACK_INSTITUTION
        val low = ListingFormatters.turkishLower(cleaned)
        for ((ablativeLow, titleRepl, upperRepl) in ablativeSuffixReplacements) {
            if (low.endsWith(ablativeLow) && cleaned.length > ablativeLow.length) {
                val tail = cleaned.takeLast(ablativeLow.length)
                val prefix = cleaned.dropLast(ablativeLow.length)
                val isAllUpper = tail.any { it.isLetter() } && tail.none { it.isLowerCase() }
                return prefix + if (isAllUpper) upperRepl else titleRepl
            }
        }
        return cleaned
    }

    fun monogramFor(institutionName: String): String {
        val words = normalizeName(institutionName)
            .split(Regex("[\\s\\-/]+"))
            .map { it.trim() }
            .filter { it.isNotBlank() }

        val meaningful = words.filter { ListingFormatters.turkishLower(it) !in ignoreMonogramWords }
        val source = if (meaningful.isNotEmpty()) meaningful else words

        return when {
            source.size >= 2 -> "${source[0].first()}${source[1].first()}".uppercase(trLocale)
            source.size == 1 && source[0].length >= 2 -> source[0].substring(0, 2).uppercase(trLocale)
            source.size == 1 -> source[0].uppercase(trLocale)
            else -> "KF"
        }
    }

    fun formatProvinceScope(provinces: List<String>, isNationwide: Boolean): String {
        if (isNationwide || provinces.any { isNationwideLabel(it) }) {
            val others = provinces.filterNot { isNationwideLabel(it) }
            return if (others.isEmpty()) "Türkiye Geneli" else "Türkiye Geneli +${others.size} il"
        }
        return when {
            provinces.isEmpty() -> "Türkiye Geneli"
            provinces.size == 1 -> provinces.first()
            provinces.size == 2 -> "${provinces[0]}, ${provinces[1]}"
            else -> "${provinces[0]}, ${provinces[1]} +${provinces.size - 2} il"
        }
    }

    fun isNationwideLabel(label: String): Boolean {
        val low = ListingFormatters.turkishLower(label.trim())
        return low == "türkiye geneli" || low == "turkiye geneli" || low == "81 il"
    }

    fun filterPositionsByProvince(
        positions: List<InstitutionPosition>,
        selectedProvince: String?,
    ): List<InstitutionPosition> {
        if (selectedProvince.isNullOrBlank()) return positions
        val targetLow = ListingFormatters.turkishLower(selectedProvince.trim())
        val targetIsNationwide = isNationwideLabel(selectedProvince)
        return positions.filter { pos ->
            pos.provinces.any { prov ->
                val provLow = ListingFormatters.turkishLower(prov.trim())
                provLow == targetLow || (targetIsNationwide && isNationwideLabel(prov))
            } || (!targetIsNationwide && pos.provinces.any { isNationwideLabel(it) })
        }
    }

    fun groupInstitutions(
        listings: List<ListingEntity>,
        sort: String = "deadline_asc",
    ): List<InstitutionSummary> {
        val grouped = LinkedHashMap<String, MutableList<ListingEntity>>()
        val displayNames = HashMap<String, String>()

        for (listing in listings) {
            val norm = normalizeName(listing.institution)
            val key = ListingFormatters.turkishLower(norm)
            grouped.getOrPut(key) { mutableListOf() }.add(listing)
            displayNames.putIfAbsent(key, norm)
        }

        val summaries = grouped.map { (key, rows) ->
            val positions = rows.flatMap { extractPositions(it) }
            buildSummary(displayNames[key] ?: FALLBACK_INSTITUTION, rows, positions)
        }

        return when (sort) {
            "listing_count_desc" -> summaries.sortedWith(
                compareByDescending<InstitutionSummary> { it.listingCount }
                    .thenByDescending { it.positionCount }
                    .thenBy { ListingFormatters.turkishLower(it.institution) },
            )
            "name_asc" -> summaries.sortedBy { ListingFormatters.turkishLower(it.institution) }
            else -> summaries.sortedWith(
                compareBy<InstitutionSummary> { it.earliestEndDate == null }
                    .thenBy { it.earliestEndDate ?: "9999-12-31" }
                    .thenByDescending { it.listingCount }
                    .thenBy { ListingFormatters.turkishLower(it.institution) },
            )
        }
    }

    fun buildInstitutionDetail(
        institutionName: String,
        listings: List<ListingEntity>,
    ): InstitutionDetail? {
        val targetKey = ListingFormatters.turkishLower(normalizeName(institutionName))
        val matched = listings.filter {
            ListingFormatters.turkishLower(normalizeName(it.institution)) == targetKey
        }.sortedWith(
            compareBy<ListingEntity> { it.endDate == null }
                .thenBy { it.endDate ?: "9999-12-31" }
                .thenByDescending { it.id },
        )
        if (matched.isEmpty()) return null

        val canonical = normalizeName(matched.first().institution)
        val positions = matched.flatMap { extractPositions(it) }
        val provinces = buildProvinceItems(matched, positions)
        val summary = buildSummary(canonical, matched, positions)
        return InstitutionDetail(
            summary = summary,
            positions = positions,
            provinces = provinces,
        )
    }

    fun extractPositions(listing: ListingEntity): List<InstitutionPosition> {
        val rowProvinces = resolveRowProvinces(listing)
        val kpssCodes = ListingFormatters.parseStringList(listing.kpssCodesJson)
        val days = ListingFormatters.computeDaysRemaining(listing.endDate, listing.daysRemaining)
        val parsed = parsePositionsJson(listing.positionsJson)

        if (parsed.isNotEmpty()) {
            val out = mutableListOf<InstitutionPosition>()
            for (obj in parsed) {
                val title = firstNonBlank(obj, listOf("title", "position", "unvan", "kadro", "name", "pozisyon"))
                    ?: continue
                val quota = firstNonBlank(obj, listOf("count", "quota", "adet", "sayi", "kontenjan"))
                    ?: listing.totalCount
                val kpss = firstNonBlank(obj, listOf("kpss_type", "kpss", "puan_turu")) ?: listing.kpssType
                val minScore = firstNonBlank(obj, listOf("min_score", "taban_puan")) ?: listing.minScore
                val posLoc = firstNonBlank(obj, listOf("location", "city", "province", "il"))
                val posProvs = if (!posLoc.isNullOrBlank()) listOf(posLoc) else rowProvinces
                out.add(
                    InstitutionPosition(
                        listingId = listing.id,
                        positionTitle = title,
                        listingTitle = listing.title,
                        quota = quota,
                        kpssType = kpss,
                        kpssCodes = kpssCodes,
                        minScore = minScore,
                        minScoreNumeric = listing.minScoreNumeric,
                        provinces = posProvs,
                        locations = posLoc ?: listing.locations,
                        hasSpecialConditions = listing.hasSpecialConditions,
                        status = listing.status,
                        endDate = listing.endDate,
                        daysRemaining = days,
                        verified = listing.verified,
                        officialUrl = listing.officialUrl,
                        isBookmarked = listing.isBookmarked,
                    ),
                )
            }
            if (out.isNotEmpty()) return out
        }

        val summary = listing.positionSummary.trim()
        if (summary.isNotBlank()) {
            val parts = splitRegex.split(summary).map { it.trim() }.filter { it.isNotBlank() }
            if (parts.isNotEmpty()) {
                return parts.map { part ->
                    InstitutionPosition(
                        listingId = listing.id,
                        positionTitle = part,
                        listingTitle = listing.title,
                        quota = if (parts.size == 1) listing.totalCount else "",
                        kpssType = listing.kpssType,
                        kpssCodes = kpssCodes,
                        minScore = listing.minScore,
                        minScoreNumeric = listing.minScoreNumeric,
                        provinces = rowProvinces,
                        locations = listing.locations,
                        hasSpecialConditions = listing.hasSpecialConditions,
                        status = listing.status,
                        endDate = listing.endDate,
                        daysRemaining = days,
                        verified = listing.verified,
                        officialUrl = listing.officialUrl,
                        isBookmarked = listing.isBookmarked,
                    )
                }
            }
        }

        return listOf(
            InstitutionPosition(
                listingId = listing.id,
                positionTitle = listing.title.ifBlank { "Kamu Personeli Alımı" },
                listingTitle = listing.title,
                quota = listing.totalCount,
                kpssType = listing.kpssType,
                kpssCodes = kpssCodes,
                minScore = listing.minScore,
                minScoreNumeric = listing.minScoreNumeric,
                provinces = rowProvinces,
                locations = listing.locations,
                hasSpecialConditions = listing.hasSpecialConditions,
                status = listing.status,
                endDate = listing.endDate,
                daysRemaining = days,
                verified = listing.verified,
                officialUrl = listing.officialUrl,
                isBookmarked = listing.isBookmarked,
            ),
        )
    }

    private fun resolveRowProvinces(listing: ListingEntity): List<String> {
        val parsed = ListingFormatters.parseStringList(listing.provincesJson).filter { it.isNotBlank() }
        if (parsed.isNotEmpty()) return parsed
        val loc = listing.locations.trim()
        return if (loc.isNotBlank()) {
            if (isNationwideLabel(loc)) listOf(NATIONWIDE_LABEL) else listOf(loc)
        } else {
            listOf(NATIONWIDE_LABEL)
        }
    }

    private fun buildSummary(
        institutionName: String,
        rows: List<ListingEntity>,
        positions: List<InstitutionPosition>,
    ): InstitutionSummary {
        val provinceSet = linkedSetOf<String>()
        val kpssSet = linkedSetOf<String>()
        val minScores = mutableListOf<Double>()
        val endDates = mutableListOf<String>()
        val daysList = mutableListOf<Int>()
        var quotaSum = 0
        var hasSpecial = false
        var verifiedAll = rows.isNotEmpty()

        for (row in rows) {
            resolveRowProvinces(row).forEach { provinceSet.add(it) }
            val codes = ListingFormatters.parseStringList(row.kpssCodesJson)
            codes.filter { it.isNotBlank() }.forEach { kpssSet.add(it.trim().uppercase(Locale.US)) }
            if (codes.isEmpty() && row.kpssRequired.equals("no", ignoreCase = true)) {
                kpssSet.add("NONE")
            }
            row.minScoreNumeric?.let { minScores.add(it) }
            row.endDate?.takeIf { it.isNotBlank() }?.let { endDates.add(it) }
            ListingFormatters.computeDaysRemaining(row.endDate, row.daysRemaining)?.let { daysList.add(it) }
            if (row.hasSpecialConditions || row.eligibility.equals("attention", ignoreCase = true)) {
                hasSpecial = true
            }
            if (!row.verified) verifiedAll = false
            quotaRegex.find(row.totalCount)?.groupValues?.getOrNull(1)?.toIntOrNull()?.let { q ->
                if (q > 0) quotaSum += q
            }
        }

        val sortedProvinces = sortProvinces(provinceSet)
        val samplePositions = positions
            .map { it.positionTitle }
            .distinctBy { ListingFormatters.turkishLower(it) }
            .take(3)

        val kpssOrder = mapOf("P94" to 0, "NONE" to 1, "P93" to 2, "P3" to 3)
        val sortedKpss = kpssSet.sortedWith(compareBy({ kpssOrder[it] ?: 99 }, { it }))
        val candidateUrls = rows.flatMap { listOf(it.officialUrl, it.applyUrl) }.filter { it.isNotBlank() }
        val resolvedDomain = resolveOfficialDomain(institutionName, candidateUrls)
        val resolvedLogoUrl = verifiedHighResLogos[resolvedDomain].orEmpty()
        val resolvedCategory = resolveCategory(institutionName)

        return InstitutionSummary(
            institution = institutionName,
            listingCount = rows.size,
            positionCount = positions.size,
            totalQuotaSummary = if (quotaSum > 0) "$quotaSum kişi" else "",
            provinces = sortedProvinces,
            provinceCount = sortedProvinces.size,
            isNationwide = sortedProvinces.any { isNationwideLabel(it) },
            kpssCodes = sortedKpss,
            minScoreNumeric = minScores.minOrNull(),
            earliestEndDate = endDates.minOrNull(),
            daysRemaining = daysList.minOrNull(),
            hasSpecialConditions = hasSpecial,
            samplePositions = samplePositions,
            verifiedAll = verifiedAll,
            officialDomain = resolvedDomain,
            logoUrl = resolvedLogoUrl,
            institutionCategory = resolvedCategory,
        )
    }

    private fun buildProvinceItems(
        rows: List<ListingEntity>,
        positions: List<InstitutionPosition>,
    ): List<InstitutionProvince> {
        val listingIds = mutableMapOf<String, MutableSet<Int>>()
        val posCounts = mutableMapOf<String, Int>()

        for (row in rows) {
            for (prov in resolveRowProvinces(row)) {
                listingIds.getOrPut(prov) { mutableSetOf() }.add(row.id)
            }
        }
        for (pos in positions) {
            val provs = pos.provinces.ifEmpty { listOf(NATIONWIDE_LABEL) }
            for (prov in provs.distinct()) {
                listingIds.getOrPut(prov) { mutableSetOf() }.add(pos.listingId)
                posCounts[prov] = (posCounts[prov] ?: 0) + 1
            }
        }

        return sortProvinces(listingIds.keys).map { prov ->
            InstitutionProvince(
                province = prov,
                listingCount = listingIds[prov]?.size ?: 0,
                positionCount = posCounts[prov] ?: 0,
                isNationwide = isNationwideLabel(prov),
            )
        }
    }

    private fun sortProvinces(provinces: Set<String>): List<String> =
        provinces.sortedWith(
            compareBy<String> { if (isNationwideLabel(it)) 0 else 1 }
                .thenBy { ListingFormatters.turkishLower(it) },
        )

    private fun parsePositionsJson(raw: String): List<JsonObject> {
        if (raw.isBlank() || raw == "[]") return emptyList()
        return try {
            val element = parserJson.parseToJsonElement(raw)
            if (element is JsonArray) {
                element.mapNotNull { it as? JsonObject }
            } else {
                emptyList()
            }
        } catch (_: Exception) {
            emptyList()
        }
    }

    private fun firstNonBlank(obj: JsonObject, keys: List<String>): String? {
        for (key in keys) {
            val primitive = obj[key] as? JsonPrimitive ?: continue
            val content = primitive.content.trim()
            if (content.isNotBlank() && !content.equals("null", ignoreCase = true)) {
                return content
            }
        }
        return null
    }
}

fun InstitutionSummaryDto.toDomain(): InstitutionSummary {
    val resolvedDomain = officialDomain.trim().ifBlank {
        InstitutionGrouper.resolveOfficialDomain(institution)
    }
    val rawLogo = logoUrl.trim()
    val resolvedLogo = if (rawLogo.isNotBlank() && !rawLogo.contains("s2/favicons", ignoreCase = true)) {
        rawLogo
    } else {
        InstitutionGrouper.resolveLogoUrl(institution)
    }
    val resolvedCategory = institutionCategory.trim().ifBlank {
        InstitutionGrouper.resolveCategory(institution)
    }
    return InstitutionSummary(
        institution = institution,
        listingCount = listingCount,
        positionCount = positionCount,
        totalQuotaSummary = totalQuotaSummary,
        provinces = provinces,
        provinceCount = provinceCount,
        isNationwide = isNationwide,
        kpssCodes = kpssCodes,
        minScoreNumeric = minScoreNumeric,
        earliestEndDate = earliestEndDate,
        daysRemaining = daysRemaining,
        hasSpecialConditions = hasSpecialConditions,
        samplePositions = samplePositions,
        verifiedAll = verifiedAll,
        officialDomain = resolvedDomain,
        logoUrl = resolvedLogo,
        institutionCategory = resolvedCategory,
    )
}

fun InstitutionPositionDto.toDomain(): InstitutionPosition = InstitutionPosition(
    listingId = listingId,
    positionTitle = positionTitle,
    listingTitle = listingTitle,
    quota = quota,
    kpssType = kpssType,
    kpssCodes = kpssCodes,
    minScore = minScore,
    minScoreNumeric = minScoreNumeric,
    provinces = provinces,
    locations = locations,
    hasSpecialConditions = hasSpecialConditions,
    status = status,
    endDate = endDate,
    daysRemaining = daysRemaining,
    verified = verified,
    officialUrl = officialUrl,
    isBookmarked = isBookmarked,
)

fun InstitutionProvinceDto.toDomain(): InstitutionProvince = InstitutionProvince(
    province = province,
    listingCount = listingCount,
    positionCount = positionCount,
    isNationwide = isNationwide,
)

fun InstitutionDetailResponseDto.toDomain(): InstitutionDetail = InstitutionDetail(
    summary = summary.toDomain(),
    positions = positions.map { it.toDomain() },
    provinces = provinces.map { it.toDomain() },
    disclaimer = disclaimer,
)
