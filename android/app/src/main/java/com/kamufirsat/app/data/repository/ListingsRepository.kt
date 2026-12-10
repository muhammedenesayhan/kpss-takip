package com.kamufirsat.app.data.repository

import com.kamufirsat.app.core.network.ApiResult
import com.kamufirsat.app.core.network.safeApiCall
import com.kamufirsat.app.data.local.dao.ListingDao
import com.kamufirsat.app.data.local.dao.SyncMetadataDao
import com.kamufirsat.app.data.local.entity.ListingEntity
import com.kamufirsat.app.data.local.entity.SyncMetadataEntity
import com.kamufirsat.app.data.mapper.EntityMappers.toEntity
import com.kamufirsat.app.data.remote.api.ListingsApi
import com.kamufirsat.app.data.remote.dto.MetaResponseDto
import kotlinx.coroutines.flow.Flow
import kotlinx.serialization.json.Json

data class DeltaSyncReport(
    val syncedCount: Int,
    val usedUpdatedSince: String?,
    val serverTimeUtc: String?,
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

    fun observeSyncMetadata(): Flow<SyncMetadataEntity?> =
        syncMetadataDao.observe(SyncMetadataEntity.KEY_LISTINGS_SYNC)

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
