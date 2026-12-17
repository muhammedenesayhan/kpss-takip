package com.kamufirsat.app.data.repository

import android.content.Context
import com.kamufirsat.app.core.network.NetworkFactory
import com.kamufirsat.app.core.util.InstitutionGrouper
import com.kamufirsat.app.core.util.ListingFormatters
import com.kamufirsat.app.data.remote.dto.CentralInstitutionSummary
import com.kamufirsat.app.data.remote.dto.CentralLevelSummaryDto
import com.kamufirsat.app.data.remote.dto.CentralPlacementBundle
import com.kamufirsat.app.data.remote.dto.CentralPlacementBundleDto
import com.kamufirsat.app.data.remote.dto.CentralPosition
import com.kamufirsat.app.data.remote.dto.CentralPositionDto
import com.kamufirsat.app.data.remote.dto.CentralQualificationDetail
import com.kamufirsat.app.data.remote.dto.CentralQualificationDto
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.Json

/**
 * Merkezi atama JSON veri kaynağı soyutlaması.
 * Üretimde Android `assets/` üzerinden okur; JVM birim testlerinde bellek içi kaynakla değiştirilebilir.
 */
fun interface CentralPlacementDataSource {
    suspend fun readRawJson(): String
}

class AssetCentralPlacementDataSource(
    context: Context,
    private val assetFileName: String = CentralPlacementRepository.DEFAULT_ASSET_FILE_NAME,
) : CentralPlacementDataSource {
    private val appContext: Context = context.applicationContext

    override suspend fun readRawJson(): String =
        appContext.assets.open(assetFileName).bufferedReader(Charsets.UTF_8).use { it.readText() }
}

/**
 * Saf Kotlin, %100 JVM test edilebilir ÖSYM Merkezi Atama (KPSS-2026/2)
 * nitelik kodu çözücü, belge sentezleyici, filtreleyici ve kurum gruplayıcı motoru.
 */
object CentralPlacementFilterEngine {
    const val LEVEL_ORTAOGRETIM: String = "ortaogretim"
    const val LEVEL_ONLISANS: String = "onlisans"
    const val LEVEL_LISANS: String = "lisans"

    val GENERAL_EDUCATION_CODES: Set<String> = setOf("2001", "3001", "4001")

    private val whitespaceRegex = Regex("""\s+""")

    private data class ResolvedInstitutionMeta(
        val domain: String,
        val logoUrl: String,
        val category: String,
    )

    fun toQualificationDetail(
        dto: CentralQualificationDto,
        fallbackCode: String = dto.code,
    ): CentralQualificationDetail {
        val cleanCode = dto.code.trim().ifEmpty { fallbackCode.trim() }
        return CentralQualificationDetail(
            code = cleanCode,
            category = dto.category.trim().ifEmpty { inferCategory(cleanCode) },
            level = dto.level.trim(),
            summary = dto.summary.trim().ifEmpty { fallbackSummary(cleanCode) },
            extendedDetail = dto.extendedDetail.trim(),
            relatedPrograms = dto.relatedPrograms.map { it.trim() }.filter { it.isNotEmpty() },
            requiredDocumentHint = dto.requiredDocumentHint.trim(),
            positionCount = dto.positionCount.coerceAtLeast(0),
        )
    }

    /**
     * Ham kadro DTO'sunu tüm nitelik kodları çözümlenmiş, gerekli belgeleri sentezlenmiş ve
     * resmî kurum logosu / kategorisi atanmış [CentralPosition] nesnesine dönüştürür.
     */
    fun hydratePosition(
        raw: CentralPositionDto,
        qualMap: Map<String, CentralQualificationDto>,
    ): CentralPosition = hydratePositionInternal(
        raw = raw,
        qualMap = qualMap,
        institutionCache = null,
    )

    private fun hydratePositionInternal(
        raw: CentralPositionDto,
        qualMap: Map<String, CentralQualificationDto>,
        institutionCache: MutableMap<String, ResolvedInstitutionMeta>?,
    ): CentralPosition {
        val cleanCodes = raw.qualificationCodes
            .map { it.trim() }
            .filter { it.isNotEmpty() }

        val resolvedQualifications = cleanCodes.map { code ->
            val dto = qualMap[code]
            if (dto != null) {
                toQualificationDetail(dto, fallbackCode = code)
            } else {
                CentralQualificationDetail(
                    code = code,
                    category = inferCategory(code),
                    level = raw.level.trim(),
                    summary = fallbackSummary(code),
                )
            }
        }

        val requiredDocs = synthesizeRequiredDocuments(
            level = raw.level,
            qualifications = resolvedQualifications,
        )

        val institutionName = raw.institution.trim()
        val cacheKey = ListingFormatters.turkishLower(institutionName)
        val meta = if (institutionCache != null) {
            institutionCache.getOrPut(cacheKey) {
                resolveInstitutionMeta(institutionName)
            }
        } else {
            resolveInstitutionMeta(institutionName)
        }

        val isGeneral = raw.isGeneralEducation || cleanCodes.any { it in GENERAL_EDUCATION_CODES }
        val hasSpecial = raw.hasSpecialConditions || cleanCodes.any { isSpecialConditionCode(it) }

        return CentralPosition(
            osymCode = raw.osymCode.trim(),
            sbbRecordNo = raw.sbbRecordNo.trim(),
            level = raw.level.trim(),
            kpssScoreType = raw.kpssScoreType.trim(),
            institution = institutionName,
            employmentType = raw.employmentType.trim(),
            title = raw.title.trim(),
            province = raw.province.trim(),
            district = raw.district.trim(),
            unitName = raw.unitName.trim(),
            organization = raw.organization.trim(),
            serviceClass = raw.serviceClass.trim(),
            degree = raw.degree.trim(),
            quota = raw.quota.coerceAtLeast(1),
            qualificationCodes = cleanCodes,
            isGeneralEducation = isGeneral,
            hasSpecialConditions = hasSpecial,
            qualifications = resolvedQualifications,
            requiredDocuments = requiredDocs,
            officialDomain = meta.domain,
            logoUrl = meta.logoUrl,
            institutionCategory = meta.category,
        )
    }

    /**
     * JSON kök DTO'sunu bellekte indekslenmiş [CentralPlacementBundle] domain paketine dönüştürür.
     */
    fun buildBundle(dto: CentralPlacementBundleDto): CentralPlacementBundle {
        val normalizedQualDtoMap = LinkedHashMap<String, CentralQualificationDto>(dto.qualifications.size)
        val qualDetailMap = LinkedHashMap<String, CentralQualificationDetail>(dto.qualifications.size)
        for ((key, value) in dto.qualifications) {
            val cleanCode = key.trim().ifEmpty { value.code.trim() }
            if (cleanCode.isEmpty()) continue
            normalizedQualDtoMap[cleanCode] = value
            qualDetailMap[cleanCode] = toQualificationDetail(value, fallbackCode = cleanCode)
        }

        val institutionCache = HashMap<String, ResolvedInstitutionMeta>()
        val hydratedPositions = dto.positions.map { rawPos ->
            hydratePositionInternal(
                raw = rawPos,
                qualMap = normalizedQualDtoMap,
                institutionCache = institutionCache,
            )
        }

        val resolvedLevels = dto.levels.ifEmpty {
            synthesizeLevelSummaries(hydratedPositions)
        }

        return CentralPlacementBundle(
            schemaVersion = dto.schemaVersion,
            periodCode = dto.periodCode.trim(),
            title = dto.title.trim(),
            startDate = dto.startDate.trim(),
            endDate = dto.endDate.trim(),
            endTime = dto.endTime.trim().ifEmpty { "23:59" },
            maxPreferences = dto.maxPreferences.coerceAtLeast(1),
            applyUrl = dto.applyUrl.trim(),
            guideUrl = dto.guideUrl.trim(),
            examDatesSummary = dto.examDatesSummary.trim(),
            generatedAt = dto.generatedAt.trim(),
            disclaimer = dto.disclaimer.trim(),
            requiredDocuments = dto.requiredDocuments,
            guideSections = dto.guideSections,
            levels = resolvedLevels,
            qualifications = qualDetailMap,
            positions = hydratedPositions,
        )
    }

    /**
     * Kadroları öğrenim düzeyi, kurum, il, nitelik kodu, genel mezuniyet (2001/3001/4001),
     * özel şartsız filtresi ve Türkçe-duyarlı serbest metin aramasına göre süzer.
     */
    fun filterPositions(
        bundle: CentralPlacementBundle,
        level: String? = null,
        institution: String? = null,
        province: String? = null,
        code: String? = null,
        generalOnly: Boolean = false,
        noSpecialConditions: Boolean = false,
        query: String? = null,
    ): List<CentralPosition> {
        val levelFilter = level?.trim()?.takeIf { it.isNotEmpty() && !it.equals("all", ignoreCase = true) }
        val institutionFilterKey = institution?.trim()?.takeIf { it.isNotEmpty() }?.let {
            ListingFormatters.turkishLower(InstitutionGrouper.normalizeName(it))
        }
        val provinceFilterKey = province?.trim()?.takeIf { it.isNotEmpty() }?.let {
            ListingFormatters.turkishLower(it)
        }
        val codeFilter = code?.trim()?.takeIf { it.isNotEmpty() }
        val queryTokens = query?.trim()
            ?.takeIf { it.isNotEmpty() }
            ?.let { rawQuery ->
                whitespaceRegex.split(ListingFormatters.turkishLower(rawQuery))
                    .filter { it.isNotEmpty() }
            }
            .orEmpty()

        return bundle.positions.filter { pos ->
            if (levelFilter != null && !pos.level.equals(levelFilter, ignoreCase = true)) {
                return@filter false
            }
            if (institutionFilterKey != null) {
                val posInstKey = ListingFormatters.turkishLower(InstitutionGrouper.normalizeName(pos.institution))
                if (posInstKey != institutionFilterKey) return@filter false
            }
            if (provinceFilterKey != null) {
                val posProvKey = ListingFormatters.turkishLower(pos.province)
                if (posProvKey != provinceFilterKey) return@filter false
            }
            if (codeFilter != null && pos.qualificationCodes.none { it.equals(codeFilter, ignoreCase = true) }) {
                return@filter false
            }
            if (generalOnly && !pos.isGeneralEducation) {
                return@filter false
            }
            if (noSpecialConditions && pos.hasSpecialConditions) {
                return@filter false
            }
            if (queryTokens.isNotEmpty() && !matchesPositionQuery(pos, queryTokens)) {
                return@filter false
            }
            true
        }
    }

    /**
     * Süzülmüş kadroları kurum bazında gruplar; toplam kontenjan azalan, kadro sayısı azalan,
     * Türkçe kurum adı artan sırada döndürür ve doğrulanmış logo/kategori bilgilerini ekler.
     */
    fun groupByInstitution(
        positions: List<CentralPosition>,
        level: String = "",
    ): List<CentralInstitutionSummary> {
        if (positions.isEmpty()) return emptyList()

        val grouped = LinkedHashMap<String, MutableList<CentralPosition>>()
        for (pos in positions) {
            val normalized = InstitutionGrouper.normalizeName(pos.institution)
            val key = ListingFormatters.turkishLower(normalized)
            grouped.getOrPut(key) { mutableListOf() }.add(pos)
        }

        val resolvedLevel = level.trim()
        return grouped.values.map { rows ->
            val first = rows.first()
            val canonicalName = first.institution.ifBlank { InstitutionGrouper.normalizeName(first.institution) }
            val provinces = rows.map { it.province.trim() }
                .filter { it.isNotEmpty() }
                .distinctBy { ListingFormatters.turkishLower(it) }
                .sortedBy { ListingFormatters.turkishLower(it) }
            val sampleTitles = rows.map { it.title.trim() }
                .filter { it.isNotEmpty() }
                .distinctBy { ListingFormatters.turkishLower(it) }
                .take(3)
            val domain = first.officialDomain.ifBlank { InstitutionGrouper.resolveOfficialDomain(canonicalName) }
            val logoUrl = first.logoUrl.ifBlank { InstitutionGrouper.resolveLogoUrl(canonicalName) }
            val category = first.institutionCategory.ifBlank { InstitutionGrouper.resolveCategory(canonicalName) }

            CentralInstitutionSummary(
                institution = canonicalName,
                level = resolvedLevel.ifEmpty { first.level },
                positionCount = rows.size,
                totalQuota = rows.sumOf { it.quota },
                provinces = provinces,
                sampleTitles = sampleTitles,
                hasGeneralEducation = rows.any { it.isGeneralEducation },
                officialDomain = domain,
                logoUrl = logoUrl,
                institutionCategory = category,
            )
        }.sortedWith(
            compareByDescending<CentralInstitutionSummary> { it.totalQuota }
                .thenByDescending { it.positionCount }
                .thenBy { ListingFormatters.turkishLower(it.institution) },
        )
    }

    /**
     * Nitelik kodu sözlüğünde öğrenim düzeyi, kategori, kullanılan kod filtresi ve
     * kod/özet/geniş açıklama/ilgili programlar üzerinde Türkçe-duyarlı arama yapar.
     */
    fun searchQualifications(
        bundle: CentralPlacementBundle,
        level: String? = null,
        category: String? = null,
        query: String? = null,
        onlyUsed: Boolean = false,
    ): List<CentralQualificationDetail> {
        val levelFilter = level?.trim()?.takeIf { it.isNotEmpty() && !it.equals("all", ignoreCase = true) }
        val categoryFilter = category?.trim()?.takeIf { it.isNotEmpty() && !it.equals("all", ignoreCase = true) }
        val rawQuery = query?.trim().orEmpty()
        val queryTokens = if (rawQuery.isNotEmpty()) {
            whitespaceRegex.split(ListingFormatters.turkishLower(rawQuery)).filter { it.isNotEmpty() }
        } else {
            emptyList()
        }

        val matched = bundle.qualifications.values.filter { detail ->
            if (onlyUsed && detail.positionCount <= 0) {
                return@filter false
            }
            if (levelFilter != null && !matchesQualificationLevel(detail.level, levelFilter)) {
                return@filter false
            }
            if (categoryFilter != null && !detail.category.equals(categoryFilter, ignoreCase = true)) {
                return@filter false
            }
            if (queryTokens.isNotEmpty() && !matchesQualificationQuery(detail, queryTokens)) {
                return@filter false
            }
            true
        }

        val normalizedExactQuery = rawQuery.trim()
        return matched.sortedWith(
            compareByDescending<CentralQualificationDetail> {
                normalizedExactQuery.isNotEmpty() && it.code.equals(normalizedExactQuery, ignoreCase = true)
            }
                .thenByDescending { it.positionCount }
                .thenBy { it.code },
        )
    }

    /**
     * Seçili öğrenim düzeyindeki (veya tüm düzeylerdeki) illeri Türkçe alfabetik sırayla döndürür.
     */
    fun availableProvinces(
        bundle: CentralPlacementBundle,
        level: String? = null,
    ): List<String> {
        val levelFilter = level?.trim()?.takeIf { it.isNotEmpty() && !it.equals("all", ignoreCase = true) }
        return bundle.positions
            .asSequence()
            .filter { pos -> levelFilter == null || pos.level.equals(levelFilter, ignoreCase = true) }
            .map { it.province.trim() }
            .filter { it.isNotEmpty() }
            .distinctBy { ListingFormatters.turkishLower(it) }
            .sortedBy { ListingFormatters.turkishLower(it) }
            .toList()
    }

    private fun matchesPositionQuery(pos: CentralPosition, tokens: List<String>): Boolean {
        val searchableParts = buildList {
            add(ListingFormatters.turkishLower(pos.osymCode))
            add(ListingFormatters.turkishLower(pos.institution))
            add(ListingFormatters.turkishLower(pos.title))
            add(ListingFormatters.turkishLower(pos.province))
            if (pos.district.isNotEmpty()) add(ListingFormatters.turkishLower(pos.district))
            if (pos.unitName.isNotEmpty()) add(ListingFormatters.turkishLower(pos.unitName))
            for (code in pos.qualificationCodes) {
                add(ListingFormatters.turkishLower(code))
            }
            for (qual in pos.qualifications) {
                if (qual.summary.isNotEmpty()) add(ListingFormatters.turkishLower(qual.summary))
                if (qual.extendedDetail.isNotEmpty()) add(ListingFormatters.turkishLower(qual.extendedDetail))
            }
        }
        return tokens.all { token ->
            searchableParts.any { part -> part.contains(token) }
        }
    }

    private fun matchesQualificationQuery(
        detail: CentralQualificationDetail,
        tokens: List<String>,
    ): Boolean {
        val searchableParts = buildList {
            add(ListingFormatters.turkishLower(detail.code))
            if (detail.summary.isNotEmpty()) add(ListingFormatters.turkishLower(detail.summary))
            if (detail.extendedDetail.isNotEmpty()) add(ListingFormatters.turkishLower(detail.extendedDetail))
            for (program in detail.relatedPrograms) {
                add(ListingFormatters.turkishLower(program))
            }
        }
        return tokens.all { token ->
            searchableParts.any { part -> part.contains(token) }
        }
    }

    private fun matchesQualificationLevel(detailLevel: String, filterLevel: String): Boolean {
        val normalizedDetail = detailLevel.trim().lowercase()
        val normalizedFilter = filterLevel.trim().lowercase()
        if (normalizedDetail == normalizedFilter) return true
        val commonAliases = setOf("common", "all", "ozel", "genel", "")
        if (normalizedFilter in commonAliases && normalizedDetail in commonAliases) return true
        return false
    }

    private fun synthesizeRequiredDocuments(
        level: String,
        qualifications: List<CentralQualificationDetail>,
    ): List<String> {
        val result = ArrayList<String>(1 + qualifications.size)
        val seen = HashSet<String>()

        val baseDiploma = when (level.trim().lowercase()) {
            LEVEL_ORTAOGRETIM -> "Ortaöğretim (Lise) Diploması veya Geçici Mezuniyet Belgesi"
            LEVEL_ONLISANS -> "Ön Lisans Diploması veya Geçici Mezuniyet Belgesi"
            LEVEL_LISANS -> "Lisans Diploması veya Geçici Mezuniyet Belgesi"
            else -> "Mezuniyet Belgesi / Diploma"
        }
        result.add(baseDiploma)
        seen.add(ListingFormatters.turkishLower(baseDiploma))

        for (qual in qualifications) {
            val hint = qual.requiredDocumentHint.trim()
            if (hint.isEmpty()) continue
            val key = ListingFormatters.turkishLower(hint)
            if (seen.add(key)) {
                result.add(hint)
            }
        }
        return result
    }

    private fun resolveInstitutionMeta(institutionName: String): ResolvedInstitutionMeta {
        val domain = InstitutionGrouper.resolveOfficialDomain(institutionName)
        val logoUrl = InstitutionGrouper.resolveLogoUrl(institutionName)
        val category = InstitutionGrouper.resolveCategory(institutionName)
        return ResolvedInstitutionMeta(
            domain = domain,
            logoUrl = logoUrl,
            category = category,
        )
    }

    private fun isSpecialConditionCode(code: String): Boolean {
        val trimmed = code.trim()
        if (trimmed.isEmpty()) return false
        val first = trimmed.first()
        return first != '2' && first != '3' && first != '4'
    }

    private fun inferCategory(code: String): String {
        val trimmed = code.trim()
        return when (trimmed.firstOrNull()) {
            '2', '3', '4' -> "education"
            '1' -> "gender_age"
            else -> "special_condition"
        }
    }

    private fun fallbackSummary(code: String): String =
        "Nitelik kodu $code (ayrıntılı açıklama için ÖSYM kılavuzunu inceleyiniz)"

    private fun synthesizeLevelSummaries(positions: List<CentralPosition>): List<CentralLevelSummaryDto> {
        val specs = listOf(
            Triple(LEVEL_ORTAOGRETIM, "Ortaöğretim (Lise)", Triple("P94", "Tablo-1", "2001")),
            Triple(LEVEL_ONLISANS, "Ön Lisans", Triple("P93", "Tablo-2", "3001")),
            Triple(LEVEL_LISANS, "Lisans", Triple("P3", "Tablo-3", "4001")),
        )
        return specs.mapNotNull { (code, label, meta) ->
            val rows = positions.filter { it.level.equals(code, ignoreCase = true) }
            if (rows.isEmpty()) {
                null
            } else {
                CentralLevelSummaryDto(
                    code = code,
                    label = label,
                    kpssScoreType = meta.first,
                    tableName = meta.second,
                    generalCode = meta.third,
                    positionCount = rows.size,
                    totalQuota = rows.sumOf { it.quota },
                    institutionCount = rows.map {
                        ListingFormatters.turkishLower(InstitutionGrouper.normalizeName(it.institution))
                    }.distinct().size,
                )
            }
        }
    }
}

/**
 * Çevrimdışı-öncelikli (offline-first) ÖSYM Merkezi Atama veri deposu.
 *
 * İlk çağrıda `assets/central_placement_kpss_2026_2.json` dosyasını `Dispatchers.IO` üzerinde
 * okuyup bellek içine indeksler; sonraki tüm filtreleme ve arama işlemleri 0 ms gecikmeyle bellekten çalışır.
 */
class CentralPlacementRepository private constructor(
    private val dataSource: CentralPlacementDataSource?,
    private val json: Json,
    preloadedBundle: CentralPlacementBundle?,
    private val ioDispatcher: CoroutineDispatcher = Dispatchers.IO,
) {
    private val loadMutex = Mutex()

    @Volatile
    private var cachedBundle: CentralPlacementBundle? = preloadedBundle

    constructor(
        context: Context,
        json: Json = NetworkFactory.createJson(),
        assetFileName: String = DEFAULT_ASSET_FILE_NAME,
    ) : this(
        dataSource = AssetCentralPlacementDataSource(context, assetFileName),
        json = json,
        preloadedBundle = null,
    )

    constructor(
        dataSource: CentralPlacementDataSource,
        json: Json = NetworkFactory.createJson(),
        ioDispatcher: CoroutineDispatcher = Dispatchers.IO,
    ) : this(
        dataSource = dataSource,
        json = json,
        preloadedBundle = null,
        ioDispatcher = ioDispatcher,
    )

    constructor(
        inMemoryBundle: CentralPlacementBundle,
        json: Json = NetworkFactory.createJson(),
    ) : this(
        dataSource = null,
        json = json,
        preloadedBundle = inMemoryBundle,
    )

    fun getCachedBundleOrNull(): CentralPlacementBundle? = cachedBundle

    suspend fun loadBundle(forceReload: Boolean = false): Result<CentralPlacementBundle> {
        if (!forceReload) {
            cachedBundle?.let { return Result.success(it) }
        }
        return loadMutex.withLock {
            if (!forceReload) {
                cachedBundle?.let { return@withLock Result.success(it) }
            }
            val source = dataSource
                ?: return@withLock cachedBundle?.let { Result.success(it) }
                    ?: Result.failure(IllegalStateException("Merkezi atama veri kaynağı bulunamadı."))

            try {
                val parsed = withContext(ioDispatcher) {
                    val rawJson = source.readRawJson()
                    val dto = json.decodeFromString<CentralPlacementBundleDto>(rawJson)
                    CentralPlacementFilterEngine.buildBundle(dto)
                }
                cachedBundle = parsed
                Result.success(parsed)
            } catch (e: CancellationException) {
                throw e
            } catch (e: Throwable) {
                Result.failure(e)
            }
        }
    }

    companion object {
        const val DEFAULT_ASSET_FILE_NAME: String = "central_placement_kpss_2026_2.json"
    }
}
