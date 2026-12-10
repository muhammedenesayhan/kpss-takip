package com.kamufirsat.app.data.repository

import com.kamufirsat.app.core.network.ApiResult
import com.kamufirsat.app.core.network.safeApiCall
import com.kamufirsat.app.core.security.TokenStore
import com.kamufirsat.app.data.local.dao.BookmarkDao
import com.kamufirsat.app.data.local.dao.ListingDao
import com.kamufirsat.app.data.local.dao.NotificationDao
import com.kamufirsat.app.data.local.dao.PreferenceDao
import com.kamufirsat.app.data.local.entity.BookmarkEntity
import com.kamufirsat.app.data.local.entity.NotificationEntity
import com.kamufirsat.app.data.local.entity.PreferenceEntity
import com.kamufirsat.app.data.mapper.EntityMappers.toEntity
import com.kamufirsat.app.data.remote.api.BookmarksApi
import com.kamufirsat.app.data.remote.api.DevicesApi
import com.kamufirsat.app.data.remote.api.NotificationsApi
import com.kamufirsat.app.data.remote.api.PreferencesApi
import com.kamufirsat.app.data.remote.dto.BookmarkCreateRequestDto
import com.kamufirsat.app.data.remote.dto.BookmarkUpdateRequestDto
import com.kamufirsat.app.data.remote.dto.DeviceDeleteResponseDto
import com.kamufirsat.app.data.remote.dto.DeviceFcmTokenUpdateRequestDto
import com.kamufirsat.app.data.remote.dto.DevicePublicDto
import com.kamufirsat.app.data.remote.dto.DeviceRegisterRequestDto
import com.kamufirsat.app.data.remote.dto.UserPreferenceUpdateRequestDto
import kotlinx.coroutines.flow.Flow
import kotlinx.serialization.json.Json

/**
 * Kullanıcı favorileri, tercihleri, bildirim geçmişi ve KVKK cihaz yönetimi deposu.
 */
class UserDataRepository(
    private val bookmarksApi: BookmarksApi,
    private val preferencesApi: PreferencesApi,
    private val devicesApi: DevicesApi,
    private val notificationsApi: NotificationsApi,
    private val bookmarkDao: BookmarkDao,
    private val preferenceDao: PreferenceDao,
    private val notificationDao: NotificationDao,
    private val listingDao: ListingDao,
    private val tokenStore: TokenStore,
    private val json: Json,
) {
    fun observeBookmarks(): Flow<List<BookmarkEntity>> = bookmarkDao.observeAll()
    suspend fun getCachedBookmark(listingId: Int): BookmarkEntity? = bookmarkDao.getByListingId(listingId)
    fun observePreferences(): Flow<PreferenceEntity?> = preferenceDao.observe()
    fun observeNotifications(): Flow<List<NotificationEntity>> = notificationDao.observeAll()

    suspend fun syncBookmarks(): ApiResult<Int> {
        return when (val result = safeApiCall { bookmarksApi.getBookmarks(page = 1, limit = 50) }) {
            is ApiResult.Success -> {
                val items = result.data.items
                bookmarkDao.clearAll()
                listingDao.clearAllBookmarkFlags()
                if (items.isNotEmpty()) {
                    bookmarkDao.upsertAll(items.map { it.toEntity() })
                    items.forEach { item ->
                        val existing = listingDao.getById(item.listingId)
                        listingDao.upsert(
                            item.listing.toEntity(json = json, existing = existing)
                                .copy(isBookmarked = true),
                        )
                    }
                }
                ApiResult.Success(items.size)
            }
            is ApiResult.Error -> result
            is ApiResult.NetworkError -> result
        }
    }

    suspend fun addBookmark(listingId: Int, note: String = ""): ApiResult<BookmarkEntity> {
        return when (
            val result = safeApiCall {
                bookmarksApi.addBookmark(listingId, BookmarkCreateRequestDto(note = note))
            }
        ) {
            is ApiResult.Success -> {
                val entity = result.data.toEntity()
                bookmarkDao.upsert(entity)
                listingDao.updateBookmarkFlag(listingId, true)
                ApiResult.Success(entity)
            }
            is ApiResult.Error -> result
            is ApiResult.NetworkError -> result
        }
    }

    suspend fun updateBookmarkNote(listingId: Int, note: String): ApiResult<BookmarkEntity> {
        return when (
            val result = safeApiCall {
                bookmarksApi.updateBookmark(listingId, BookmarkUpdateRequestDto(note = note))
            }
        ) {
            is ApiResult.Success -> {
                val entity = result.data.toEntity()
                bookmarkDao.upsert(entity)
                ApiResult.Success(entity)
            }
            is ApiResult.Error -> result
            is ApiResult.NetworkError -> result
        }
    }

    suspend fun removeBookmark(listingId: Int): ApiResult<Unit> {
        return when (val result = safeApiCall { bookmarksApi.deleteBookmark(listingId) }) {
            is ApiResult.Success -> {
                bookmarkDao.deleteByListingId(listingId)
                listingDao.updateBookmarkFlag(listingId, false)
                ApiResult.Success(Unit)
            }
            is ApiResult.Error -> result
            is ApiResult.NetworkError -> result
        }
    }

    suspend fun syncPreferences(): ApiResult<PreferenceEntity> {
        return when (val result = safeApiCall { preferencesApi.getPreferences() }) {
            is ApiResult.Success -> {
                val entity = result.data.toEntity(json)
                preferenceDao.upsert(entity)
                ApiResult.Success(entity)
            }
            is ApiResult.Error -> result
            is ApiResult.NetworkError -> result
        }
    }

    suspend fun updatePreferences(request: UserPreferenceUpdateRequestDto): ApiResult<PreferenceEntity> {
        return when (val result = safeApiCall { preferencesApi.updatePreferences(request) }) {
            is ApiResult.Success -> {
                val entity = result.data.toEntity(json)
                preferenceDao.upsert(entity)
                ApiResult.Success(entity)
            }
            is ApiResult.Error -> result
            is ApiResult.NetworkError -> result
        }
    }

    suspend fun syncNotifications(page: Int = 1, limit: Int = 20): ApiResult<Int> {
        return when (val result = safeApiCall { notificationsApi.getNotifications(page = page, limit = limit) }) {
            is ApiResult.Success -> {
                val entities = result.data.items.map { it.toEntity() }
                if (page == 1) {
                    notificationDao.clearAll()
                }
                if (entities.isNotEmpty()) {
                    notificationDao.upsertAll(entities)
                }
                ApiResult.Success(entities.size)
            }
            is ApiResult.Error -> result
            is ApiResult.NetworkError -> result
        }
    }

    suspend fun registerCurrentDevice(
        fcmToken: String? = null,
        appVersion: String = "",
        osVersion: String = "",
    ): ApiResult<DevicePublicDto> {
        val installId = tokenStore.getOrCreateDeviceInstallId()
        return safeApiCall {
            devicesApi.registerDevice(
                DeviceRegisterRequestDto(
                    deviceInstallId = installId,
                    fcmToken = fcmToken,
                    platform = "android",
                    appVersion = appVersion,
                    osVersion = osVersion,
                ),
            )
        }
    }

    suspend fun updateCurrentDeviceFcmToken(fcmToken: String): ApiResult<DevicePublicDto> {
        val installId = tokenStore.getOrCreateDeviceInstallId()
        return safeApiCall {
            devicesApi.updateFcmToken(
                DeviceFcmTokenUpdateRequestDto(
                    deviceInstallId = installId,
                    fcmToken = fcmToken,
                ),
            )
        }
    }

    /** KVKK cihaz ve push geçmişi silme (kullanıcı hesabı ve aktif oturum korunur). */
    suspend fun deleteMyDevices(allDevices: Boolean = true): ApiResult<DeviceDeleteResponseDto> {
        val installId = if (allDevices) null else tokenStore.getOrCreateDeviceInstallId()
        val result = safeApiCall {
            devicesApi.deleteMyDevices(
                deviceInstallId = installId,
                allDevices = allDevices,
            )
        }
        if (result is ApiResult.Success) {
            notificationDao.clearAll()
            tokenStore.clearFcmToken()
        }
        return result
    }
}
