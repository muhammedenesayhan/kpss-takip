package com.kamufirsat.app.testutil

import com.kamufirsat.app.core.security.StoredSession
import com.kamufirsat.app.core.security.TokenStore
import com.kamufirsat.app.data.local.dao.BookmarkDao
import com.kamufirsat.app.data.local.dao.ListingDao
import com.kamufirsat.app.data.local.dao.NotificationDao
import com.kamufirsat.app.data.local.dao.PreferenceDao
import com.kamufirsat.app.data.local.dao.SyncMetadataDao
import com.kamufirsat.app.data.local.entity.BookmarkEntity
import com.kamufirsat.app.data.local.entity.ListingEntity
import com.kamufirsat.app.data.local.entity.NotificationEntity
import com.kamufirsat.app.data.local.entity.PreferenceEntity
import com.kamufirsat.app.data.local.entity.SyncMetadataEntity
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.map
import java.util.UUID

class InMemoryTokenStore(
    initialSession: StoredSession? = null,
    private var installId: String = "android-test-${UUID.randomUUID()}",
    initialFcmToken: String? = null,
) : TokenStore {
    private val lock = Any()
    private var session: StoredSession? = initialSession
    private var fcmToken: String? = initialFcmToken

    override fun getSession(): StoredSession? = synchronized(lock) { session }
    override fun getAccessToken(): String? = synchronized(lock) { session?.accessToken }
    override fun getRefreshToken(): String? = synchronized(lock) { session?.refreshToken }
    override fun saveSession(session: StoredSession) = synchronized(lock) { this.session = session }
    override fun clearSession() = synchronized(lock) { this.session = null }
    override fun getOrCreateDeviceInstallId(): String = synchronized(lock) { installId }
    override fun getFcmToken(): String? = synchronized(lock) { fcmToken }
    override fun saveFcmToken(token: String) = synchronized(lock) {
        val cleaned = token.trim()
        if (cleaned.isNotEmpty()) fcmToken = cleaned
    }
    override fun clearFcmToken() = synchronized(lock) { fcmToken = null }
}

class FakeListingDao : ListingDao {
    private val state = MutableStateFlow<Map<Int, ListingEntity>>(emptyMap())

    override fun observeAll(): Flow<List<ListingEntity>> =
        state.map { it.values.sortedBy { row -> row.id } }

    override fun observeFiltered(
        status: String?,
        query: String?,
        onlyNoKpss: Boolean,
        includeSpecial: Boolean,
    ): Flow<List<ListingEntity>> = state.map { map ->
        map.values.filter { item ->
            val okStatus = status == null || item.status == status
            val okQuery = query.isNullOrBlank() ||
                item.title.contains(query, ignoreCase = true) ||
                item.institution.contains(query, ignoreCase = true) ||
                item.locations.contains(query, ignoreCase = true)
            val okNoKpss = !onlyNoKpss || item.kpssCodesJson.contains("\"NONE\"")
            val okSpecial = includeSpecial || !item.hasSpecialConditions
            okStatus && okQuery && okNoKpss && okSpecial
        }.sortedBy { it.id }
    }

    override fun observeById(listingId: Int): Flow<ListingEntity?> = state.map { it[listingId] }
    override suspend fun getById(listingId: Int): ListingEntity? = state.value[listingId]

    override suspend fun upsertAll(items: List<ListingEntity>) {
        val next = state.value.toMutableMap()
        items.forEach { next[it.id] = it }
        state.value = next
    }

    override suspend fun upsert(item: ListingEntity) {
        val next = state.value.toMutableMap()
        next[item.id] = item
        state.value = next
    }

    override suspend fun updateBookmarkFlag(listingId: Int, bookmarked: Boolean) {
        val cur = state.value[listingId] ?: return
        upsert(cur.copy(isBookmarked = bookmarked))
    }

    override suspend fun clearAllBookmarkFlags() {
        state.value = state.value.mapValues { (_, v) -> v.copy(isBookmarked = false) }
    }

    override suspend fun clearAll() {
        state.value = emptyMap()
    }
}

class FakeBookmarkDao : BookmarkDao {
    private val state = MutableStateFlow<Map<Int, BookmarkEntity>>(emptyMap())

    override fun observeAll(): Flow<List<BookmarkEntity>> = state.map { it.values.toList() }
    override suspend fun getByListingId(listingId: Int): BookmarkEntity? = state.value[listingId]

    override suspend fun upsert(bookmark: BookmarkEntity) {
        state.value = state.value + (bookmark.listingId to bookmark)
    }

    override suspend fun upsertAll(bookmarks: List<BookmarkEntity>) {
        val next = state.value.toMutableMap()
        bookmarks.forEach { next[it.listingId] = it }
        state.value = next
    }

    override suspend fun deleteByListingId(listingId: Int) {
        state.value = state.value - listingId
    }

    override suspend fun clearAll() {
        state.value = emptyMap()
    }
}

class FakePreferenceDao : PreferenceDao {
    private val state = MutableStateFlow<PreferenceEntity?>(null)
    override fun observe(): Flow<PreferenceEntity?> = state
    override suspend fun get(): PreferenceEntity? = state.value
    override suspend fun upsert(preference: PreferenceEntity) { state.value = preference }
    override suspend fun clearAll() { state.value = null }
}

class FakeNotificationDao : NotificationDao {
    private val state = MutableStateFlow<Map<String, NotificationEntity>>(emptyMap())
    override fun observeAll(): Flow<List<NotificationEntity>> = state.map { it.values.toList() }
    override suspend fun upsertAll(items: List<NotificationEntity>) {
        val next = state.value.toMutableMap()
        items.forEach { next[it.id] = it }
        state.value = next
    }
    override suspend fun clearAll() { state.value = emptyMap() }
}

class FakeSyncMetadataDao : SyncMetadataDao {
    private val state = MutableStateFlow<Map<String, SyncMetadataEntity>>(emptyMap())
    override suspend fun get(key: String): SyncMetadataEntity? = state.value[key]
    override fun observe(key: String): Flow<SyncMetadataEntity?> = state.map { it[key] }
    override suspend fun upsert(metadata: SyncMetadataEntity) {
        state.value = state.value + (metadata.key to metadata)
    }
    override suspend fun clearAll() { state.value = emptyMap() }
}
