package com.kamufirsat.app.data.local.dao

import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import com.kamufirsat.app.data.local.entity.BookmarkEntity
import com.kamufirsat.app.data.local.entity.ListingEntity
import com.kamufirsat.app.data.local.entity.NotificationEntity
import com.kamufirsat.app.data.local.entity.PreferenceEntity
import com.kamufirsat.app.data.local.entity.SyncMetadataEntity
import kotlinx.coroutines.flow.Flow

@Dao
interface ListingDao {
    @Query(
        """
        SELECT * FROM listings
        ORDER BY
            CASE WHEN end_date IS NULL THEN 1 ELSE 0 END ASC,
            end_date ASC,
            id DESC
        """,
    )
    fun observeAll(): Flow<List<ListingEntity>>

    @Query(
        """
        SELECT * FROM listings
        WHERE (:status IS NULL OR status = :status)
          AND (:query IS NULL OR :query = ''
               OR title LIKE '%' || :query || '%'
               OR institution LIKE '%' || :query || '%'
               OR locations LIKE '%' || :query || '%'
               OR position_summary LIKE '%' || :query || '%')
          AND (:onlyNoKpss = 0 OR kpss_codes_json LIKE '%"NONE"%')
          AND (:includeSpecial = 1 OR has_special_conditions = 0)
        ORDER BY
            CASE WHEN end_date IS NULL THEN 1 ELSE 0 END ASC,
            end_date ASC,
            id DESC
        """,
    )
    fun observeFiltered(
        status: String? = null,
        query: String? = null,
        onlyNoKpss: Boolean = false,
        includeSpecial: Boolean = true,
    ): Flow<List<ListingEntity>>

    @Query("SELECT * FROM listings WHERE id = :listingId LIMIT 1")
    fun observeById(listingId: Int): Flow<ListingEntity?>

    @Query("SELECT * FROM listings WHERE id = :listingId LIMIT 1")
    suspend fun getById(listingId: Int): ListingEntity?

    @Upsert
    suspend fun upsertAll(items: List<ListingEntity>)

    @Upsert
    suspend fun upsert(item: ListingEntity)

    @Query("UPDATE listings SET is_bookmarked = :bookmarked WHERE id = :listingId")
    suspend fun updateBookmarkFlag(listingId: Int, bookmarked: Boolean)

    @Query("UPDATE listings SET is_bookmarked = 0")
    suspend fun clearAllBookmarkFlags()

    @Query("DELETE FROM listings")
    suspend fun clearAll()
}

@Dao
interface BookmarkDao {
    @Query("SELECT * FROM bookmarks ORDER BY created_at DESC")
    fun observeAll(): Flow<List<BookmarkEntity>>

    @Query("SELECT * FROM bookmarks WHERE listing_id = :listingId LIMIT 1")
    suspend fun getByListingId(listingId: Int): BookmarkEntity?

    @Upsert
    suspend fun upsert(bookmark: BookmarkEntity)

    @Upsert
    suspend fun upsertAll(bookmarks: List<BookmarkEntity>)

    @Query("DELETE FROM bookmarks WHERE listing_id = :listingId")
    suspend fun deleteByListingId(listingId: Int)

    @Query("DELETE FROM bookmarks")
    suspend fun clearAll()
}

@Dao
interface PreferenceDao {
    @Query("SELECT * FROM preferences WHERE id = 1 LIMIT 1")
    fun observe(): Flow<PreferenceEntity?>

    @Query("SELECT * FROM preferences WHERE id = 1 LIMIT 1")
    suspend fun get(): PreferenceEntity?

    @Upsert
    suspend fun upsert(preference: PreferenceEntity)

    @Query("DELETE FROM preferences")
    suspend fun clearAll()
}

@Dao
interface NotificationDao {
    @Query("SELECT * FROM notifications ORDER BY claimed_at DESC")
    fun observeAll(): Flow<List<NotificationEntity>>

    @Upsert
    suspend fun upsertAll(items: List<NotificationEntity>)

    @Query("DELETE FROM notifications")
    suspend fun clearAll()
}

@Dao
interface SyncMetadataDao {
    @Query("SELECT * FROM sync_metadata WHERE key = :key LIMIT 1")
    suspend fun get(key: String): SyncMetadataEntity?

    @Query("SELECT * FROM sync_metadata WHERE key = :key LIMIT 1")
    fun observe(key: String): Flow<SyncMetadataEntity?>

    @Upsert
    suspend fun upsert(metadata: SyncMetadataEntity)

    @Query("DELETE FROM sync_metadata")
    suspend fun clearAll()
}
