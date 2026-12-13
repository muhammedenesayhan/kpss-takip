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
        "kariyerkapisi.cbiko.gov.tr",
        "isealimkariyerkapisi.cbiko.gov.tr",
        "esube.iskur.gov.tr",
        "iskur.gov.tr",
        "resmigazete.gov.tr",
        "ilan.gov.tr",
        "kamuilan.sbb.gov.tr",
    )

    private val institutionDomainKeywords: List<Pair<String, String>> = listOf(
        "gelir idaresi" to "gib.gov.tr",
        "eti maden" to "etimaden.gov.tr",
        "devlet su işleri" to "dsi.gov.tr",
        "dsi" to "dsi.gov.tr",
        "tarım ve orman" to "tarimorman.gov.tr",
        "doğa koruma" to "tarimorman.gov.tr",
        "orman genel" to "tarimorman.gov.tr",
        "sağlık bakanlığı" to "saglik.gov.tr",
        "halk sağlığı" to "saglik.gov.tr",
        "adalet bakanlığı" to "adalet.gov.tr",
        "emniyet genel" to "egm.gov.tr",
        "jandarma" to "jandarma.gov.tr",
        "sahil güvenlik" to "sg.gov.tr",
        "milli eğitim" to "meb.gov.tr",
        "içişleri" to "icisleri.gov.tr",
        "hazine ve maliye" to "hmb.gov.tr",
        "ulaştırma ve altyapı" to "uab.gov.tr",
        "çevre, şehircilik" to "csb.gov.tr",
        "çevre şehircilik" to "csb.gov.tr",
        "gençlik ve spor" to "gsb.gov.tr",
        "aile ve sosyal" to "aile.gov.tr",
        "çalışma ve sosyal" to "csgb.gov.tr",
        "ticaret bakanlığı" to "ticaret.gov.tr",
        "sanayi ve teknoloji" to "sanayi.gov.tr",
        "kültür ve turizm" to "ktb.gov.tr",
        "enerji ve tabii" to "enerji.gov.tr",
        "milli savunma" to "msb.gov.tr",
        "dışişleri" to "mfa.gov.tr",
        "karayolları" to "kgm.gov.tr",
        "devlet demiryolları" to "tcdd.gov.tr",
        "tcdd" to "tcdd.gov.tr",
        "ptt" to "ptt.gov.tr",
        "sosyal güvenlik" to "sgk.gov.tr",
        "sgk" to "sgk.gov.tr",
        "türkiye iş kurumu" to "iskur.gov.tr",
        "işkur" to "iskur.gov.tr",
        "tübitak" to "tubitak.gov.tr",
        "afad" to "afad.gov.tr",
        "diyanet" to "diyanet.gov.tr",
        "ösym" to "osym.gov.tr",
        "yükseköğretim kurulu" to "yok.gov.tr",
        "yök" to "yok.gov.tr",
        "bddk" to "bddk.gov.tr",
        "sermaye piyasası" to "spk.gov.tr",
        "spk" to "spk.gov.tr",
        "rekabet" to "rekabet.gov.tr",
        "merkez bankası" to "tcmb.gov.tr",
        "trt" to "trt.net.tr",
        "tapu ve kadastro" to "tkgm.gov.tr",
        "meteoroloji" to "mgm.gov.tr",
        "tüik" to "tuik.gov.tr",
        "kızılay" to "kizilay.org.tr",
        "türksat" to "turksat.com.tr",
        "botaş" to "botas.gov.tr",
        "botas" to "botas.gov.tr",
        "türkiye petrolleri" to "tpao.gov.tr",
        "tpao" to "tpao.gov.tr",
        "teiaş" to "teias.gov.tr",
        "eüaş" to "euas.gov.tr",
        "toprak mahsulleri" to "tmo.gov.tr",
        "tmo" to "tmo.gov.tr",
        "çaykur" to "caykur.gov.tr",
        "makine ve kimya" to "mke.gov.tr",
        "mke" to "mke.gov.tr",
        "devlet hava meydanları" to "dhmi.gov.tr",
        "dhmi" to "dhmi.gov.tr",
        "kıyı emniyeti" to "kiyiemniyeti.gov.tr",
        "helal akreditasyon" to "hak.gov.tr",
        "danıştay" to "danistay.gov.tr",
        "yargıtay" to "yargitay.gov.tr",
        "sayıştay" to "sayistay.gov.tr",
    )

    fun resolveOfficialDomain(
        institutionName: String,
        officialUrls: List<String> = emptyList(),
    ): String {
        val lowerName = ListingFormatters.turkishLower(normalizeName(institutionName))
        for ((keyword, domain) in institutionDomainKeywords) {
            if (lowerName.contains(keyword)) {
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
            if (host in aggregatorHosts) {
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
        return if (domain.isNotEmpty()) {
            "https://www.google.com/s2/favicons?domain=$domain&sz=128"
        } else {
            ""
        }
    }

    fun normalizeName(raw: String?): String {
        val cleaned = raw.orEmpty().trim().replace(Regex("\\s+"), " ")
        return cleaned.ifBlank { FALLBACK_INSTITUTION }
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
        val resolvedLogoUrl = if (resolvedDomain.isNotEmpty()) {
            "https://www.google.com/s2/favicons?domain=$resolvedDomain&sz=128"
        } else {
            ""
        }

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
    val resolvedLogo = logoUrl.trim().ifBlank {
        if (resolvedDomain.isNotEmpty()) {
            "https://www.google.com/s2/favicons?domain=$resolvedDomain&sz=128"
        } else {
            ""
        }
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
