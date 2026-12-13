package com.kamufirsat.app.data.repository

import com.kamufirsat.app.core.network.ApiResult
import com.kamufirsat.app.core.network.safeApiCall
import com.kamufirsat.app.core.util.InstitutionDetail
import com.kamufirsat.app.core.util.InstitutionSummary
import com.kamufirsat.app.core.util.ListingReportReason
import com.kamufirsat.app.core.util.toDomain
import com.kamufirsat.app.data.local.dao.ListingDao
import com.kamufirsat.app.data.local.dao.SyncMetadataDao
import com.kamufirsat.app.data.local.entity.ListingEntity
import com.kamufirsat.app.data.local.entity.SyncMetadataEntity
import com.kamufirsat.app.data.mapper.EntityMappers.toEntity
import com.kamufirsat.app.data.remote.api.ListingsApi
import com.kamufirsat.app.data.remote.dto.ListingReportCreateRequestDto
import com.kamufirsat.app.data.remote.dto.ListingReportResponseDto
import com.kamufirsat.app.data.remote.dto.MetaResponseDto
import kotlinx.coroutines.flow.Flow
import kotlinx.serialization.json.Json

data class DeltaSyncReport(
    val syncedCount: Int,
    val usedUpdatedSince: String?,
    val serverTimeUtc: String?,
)

data class ListingQueryParams(
    val tab: String = "active",
    val city: String? = null,
    val includeNationwide: Boolean = true,
    val institution: String? = null,
    val kpssType: String? = null,
    val maxMinScore: Double? = null,
    val includeSpecial: Boolean = true,
    val query: String? = null,
    val sort: String = "deadline_asc",
    val page: Int = 1,
    val limit: Int = 30,
)

data class ListingPageResult(
    val items: List<ListingEntity>,
    val total: Int,
    val hasNext: Boolean,
    val serverTimeUtc: String,
    val disclaimer: String,
)

data class InstitutionPageResult(
    val items: List<InstitutionSummary>,
    val total: Int,
    val hasNext: Boolean,
    val serverTimeUtc: String,
    val disclaimer: String,
)

/**
 * Offline-first ilan deposu:
 * - UI akışları her zaman yerel Room veritabanından (Flow) beslenir.
 * - Ağ üzerinden GET /api/v1/listings?updated_since=... ile artımlı delta sync yapılır.
 * - Ağ erişimi olmadığında önbellek korunur ve uygulama çökmeden çevrimdışı çalışır.
 */
class ListingsRepository(
    private val listingsApi: ListingsApi,
    private val listingDao: ListingDao,
    private val syncMetadataDao: SyncMetadataDao,
    private val json: Json,
) {
    fun observeListings(
        status: String? = null,
        query: String? = null,
        onlyNoKpss: Boolean = false,
        includeSpecial: Boolean = true,
    ): Flow<List<ListingEntity>> =
        if (status == null && query.isNullOrBlank() && !onlyNoKpss && includeSpecial) {
            listingDao.observeAll()
        } else {
            listingDao.observeFiltered(
                status = status,
                query = query?.trim(),
                onlyNoKpss = onlyNoKpss,
                includeSpecial = includeSpecial,
            )
        }

    fun observeListingDetail(listingId: Int): Flow<ListingEntity?> =
        listingDao.observeById(listingId)

    suspend fun getCachedListing(listingId: Int): ListingEntity? =
        listingDao.getById(listingId)

    fun observeSyncMetadata(): Flow<SyncMetadataEntity?> =
        syncMetadataDao.observe(SyncMetadataEntity.KEY_LISTINGS_SYNC)

    suspend fun fetchFilteredListings(params: ListingQueryParams): ApiResult<ListingPageResult> {
        return when (
            val result = safeApiCall {
                listingsApi.getListings(
                    tab = params.tab,
                    city = params.city?.takeIf { it.isNotBlank() },
                    includeNationwide = if (params.city.isNullOrBlank()) null else params.includeNationwide,
                    institution = params.institution?.trim()?.takeIf { it.isNotBlank() },
                    kpssType = params.kpssType?.takeIf { it.isNotBlank() },
                    maxMinScore = params.maxMinScore,
                    includeSpecial = params.includeSpecial,
                    query = params.query?.trim()?.takeIf { it.isNotBlank() },
                    sort = params.sort,
                    page = params.page,
                    limit = params.limit,
                )
            }
        ) {
            is ApiResult.Success -> {
                val body = result.data
                val entities = body.items.map { dto ->
                    val existing = listingDao.getById(dto.id)
                    dto.toEntity(json = json, existing = existing)
                }
                if (entities.isNotEmpty()) {
                    listingDao.upsertAll(entities)
                }
                ApiResult.Success(
                    ListingPageResult(
                        items = entities,
                        total = body.total,
                        hasNext = body.hasNext,
                        serverTimeUtc = body.serverTimeUtc,
                        disclaimer = body.disclaimer,
                    ),
                )
            }
            is ApiResult.Error -> result
            is ApiResult.NetworkError -> result
        }
    }

    suspend fun syncListingsDelta(
        tab: String = "all",
        forceFullRefresh: Boolean = false,
        maxPages: Int = 10,
    ): ApiResult<DeltaSyncReport> {
        val currentMeta = syncMetadataDao.get(SyncMetadataEntity.KEY_LISTINGS_SYNC)
        val updatedSince = if (forceFullRefresh) null else currentMeta?.lastSyncedAt

        var page = 1
        var totalSynced = 0
        var latestServerTime: String? = null

        while (page <= maxPages) {
            val result = safeApiCall {
                listingsApi.getListings(
                    tab = tab,
                    updatedSince = updatedSince,
                    sort = "updated_desc",
                    page = page,
                    limit = 50,
                )
            }
            when (result) {
                is ApiResult.Success -> {
                    val body = result.data
                    if (body.serverTimeUtc.isNotBlank()) {
                        latestServerTime = body.serverTimeUtc
                    }
                    if (body.items.isNotEmpty()) {
                        val entities = body.items.map { dto ->
                            val existing = listingDao.getById(dto.id)
                            dto.toEntity(json = json, existing = existing)
                        }
                        listingDao.upsertAll(entities)
                        totalSynced += entities.size
                    }
                    if (!body.hasNext) {
                        break
                    }
                    page++
                }
                is ApiResult.Error -> return result
                is ApiResult.NetworkError -> return result
            }
        }

        if (!latestServerTime.isNullOrBlank()) {
            syncMetadataDao.upsert(
                SyncMetadataEntity(
                    key = SyncMetadataEntity.KEY_LISTINGS_SYNC,
                    lastSyncedAt = latestServerTime,
                    lastMetaSyncedAt = currentMeta?.lastMetaSyncedAt,
                ),
            )
        }

        return ApiResult.Success(
            DeltaSyncReport(
                syncedCount = totalSynced,
                usedUpdatedSince = updatedSince,
                serverTimeUtc = latestServerTime,
            ),
        )
    }

    suspend fun refreshListingDetail(
        listingId: Int,
        includeRawText: Boolean = false,
    ): ApiResult<ListingEntity> {
        return when (
            val result = safeApiCall {
                listingsApi.getListingDetail(listingId = listingId, includeRawText = includeRawText)
            }
        ) {
            is ApiResult.Success -> {
                val entity = result.data.toEntity(json = json)
                listingDao.upsert(entity)
                ApiResult.Success(entity)
            }
            is ApiResult.Error -> result
            is ApiResult.NetworkError -> result
        }
    }

    suspend fun fetchInstitutions(
        params: ListingQueryParams,
        institutionSort: String = "deadline_asc",
    ): ApiResult<InstitutionPageResult> {
        val normalizedSort = when (institutionSort) {
            "listing_count_desc", "name_asc", "deadline_asc" -> institutionSort
            else -> "deadline_asc"
        }
        return when (
            val result = safeApiCall {
                listingsApi.getInstitutions(
                    tab = params.tab,
                    city = params.city?.takeIf { it.isNotBlank() },
                    includeNationwide = if (params.city.isNullOrBlank()) null else params.includeNationwide,
                    kpssType = params.kpssType?.takeIf { it.isNotBlank() },
                    maxMinScore = params.maxMinScore,
                    includeSpecial = params.includeSpecial,
                    query = params.query?.trim()?.takeIf { it.isNotBlank() },
                    sort = normalizedSort,
                    page = params.page,
                    limit = params.limit,
                )
            }
        ) {
            is ApiResult.Success -> {
                val body = result.data
                ApiResult.Success(
                    InstitutionPageResult(
                        items = body.items.map { it.toDomain() },
                        total = body.total,
                        hasNext = body.hasNext,
                        serverTimeUtc = body.serverTimeUtc,
                        disclaimer = body.disclaimer,
                    ),
                )
            }
            is ApiResult.Error -> result
            is ApiResult.NetworkError -> result
        }
    }

    suspend fun fetchInstitutionDetail(
        institutionName: String,
        params: ListingQueryParams = ListingQueryParams(),
    ): ApiResult<InstitutionDetail> {
        return when (
            val result = safeApiCall {
                listingsApi.getInstitutionDetail(
                    name = institutionName,
                    tab = params.tab,
                    city = params.city?.takeIf { it.isNotBlank() },
                    includeNationwide = if (params.city.isNullOrBlank()) null else params.includeNationwide,
                    kpssType = params.kpssType?.takeIf { it.isNotBlank() },
                    maxMinScore = params.maxMinScore,
                    includeSpecial = params.includeSpecial,
                )
            }
        ) {
            is ApiResult.Success -> {
                val body = result.data
                if (body.listings.isNotEmpty()) {
                    val entities = body.listings.map { dto ->
                        val existing = listingDao.getById(dto.id)
                        dto.toEntity(json = json, existing = existing)
                    }
                    listingDao.upsertAll(entities)
                }
                ApiResult.Success(body.toDomain())
            }
            is ApiResult.Error -> result
            is ApiResult.NetworkError -> result
        }
    }

    suspend fun reportListing(
        listingId: Int,
        reason: ListingReportReason,
        note: String = "",
    ): ApiResult<ListingReportResponseDto> = safeApiCall {
        listingsApi.reportListing(
            listingId = listingId,
            request = ListingReportCreateRequestDto(
                reason = reason.apiValue,
                note = note.trim().take(500),
            ),
        )
    }

    suspend fun fetchMeta(): ApiResult<MetaResponseDto> {
        return when (val result = safeApiCall { listingsApi.getMeta() }) {
            is ApiResult.Success -> {
                val currentMeta = syncMetadataDao.get(SyncMetadataEntity.KEY_LISTINGS_SYNC)
                val serverTime = result.data.serverTimeUtc.takeIf { it.isNotBlank() }
                if (serverTime != null) {
                    syncMetadataDao.upsert(
                        SyncMetadataEntity(
                            key = SyncMetadataEntity.KEY_LISTINGS_SYNC,
                            lastSyncedAt = currentMeta?.lastSyncedAt,
                            lastMetaSyncedAt = serverTime,
                        ),
                    )
                }
                result
            }
            is ApiResult.Error -> result
            is ApiResult.NetworkError -> result
        }
    }
}
