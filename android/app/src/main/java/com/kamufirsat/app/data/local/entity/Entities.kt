package com.kamufirsat.app.data.local.entity

import androidx.room.ColumnInfo
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "listings",
    indices = [
        Index(value = ["status"]),
        Index(value = ["eligibility"]),
        Index(value = ["end_date"]),
        Index(value = ["updated_at"]),
        Index(value = ["is_bookmarked"]),
    ],
)
data class ListingEntity(
    @PrimaryKey val id: Int,
    val uid: String,
    val source: String,
    val institution: String,
    val title: String,
    @ColumnInfo(name = "position_summary") val positionSummary: String = "",
    @ColumnInfo(name = "total_count") val totalCount: String = "",
    val locations: String = "",
    @ColumnInfo(name = "provinces_json") val provincesJson: String = "[]",
    @ColumnInfo(name = "kpss_type") val kpssType: String = "",
    @ColumnInfo(name = "kpss_codes_json") val kpssCodesJson: String = "[]",
    @ColumnInfo(name = "education_levels_json") val educationLevelsJson: String = "[]",
    @ColumnInfo(name = "min_score") val minScore: String = "",
    @ColumnInfo(name = "min_score_numeric") val minScoreNumeric: Double? = null,
    @ColumnInfo(name = "kpss_required") val kpssRequired: String = "",
    @ColumnInfo(name = "has_special_conditions") val hasSpecialConditions: Boolean = false,
    val status: String = "",
    val eligibility: String = "",
    @ColumnInfo(name = "eligibility_label") val eligibilityLabel: String = "",
    val verified: Boolean = false,
    @ColumnInfo(name = "published_date") val publishedDate: String? = null,
    @ColumnInfo(name = "start_date") val startDate: String? = null,
    @ColumnInfo(name = "end_date") val endDate: String? = null,
    @ColumnInfo(name = "days_remaining") val daysRemaining: Int? = null,
    @ColumnInfo(name = "official_url") val officialUrl: String = "",
    @ColumnInfo(name = "apply_url") val applyUrl: String = "",
    @ColumnInfo(name = "updated_at") val updatedAt: String? = null,
    @ColumnInfo(name = "is_bookmarked") val isBookmarked: Boolean = false,
    @ColumnInfo(name = "cached_at") val cachedAt: Long = System.currentTimeMillis(),
    // 18 alanli detay verileri (detay cagrisinda zenginlestirilir)
    @ColumnInfo(name = "education_req") val educationReq: String = "",
    @ColumnInfo(name = "age_req") val ageReq: String = "",
    @ColumnInfo(name = "special_conditions") val specialConditions: String = "",
    @ColumnInfo(name = "application_method") val applicationMethod: String = "",
    @ColumnInfo(name = "discovered_via") val discoveredVia: String = "",
    @ColumnInfo(name = "eligibility_reasons") val eligibilityReasons: String = "",
    @ColumnInfo(name = "verification_note") val verificationNote: String = "",
    @ColumnInfo(name = "positions_json") val positionsJson: String = "[]",
    @ColumnInfo(name = "first_seen_at") val firstSeenAt: String? = null,
    @ColumnInfo(name = "last_seen_at") val lastSeenAt: String? = null,
    @ColumnInfo(name = "raw_text") val rawText: String? = null,
    val disclaimer: String = "",
    @ColumnInfo(name = "official_source_notice") val officialSourceNotice: String = "",
)

@Entity(tableName = "bookmarks")
data class BookmarkEntity(
    @PrimaryKey @ColumnInfo(name = "listing_id") val listingId: Int,
    @ColumnInfo(name = "remote_id") val remoteId: String? = null,
    val note: String = "",
    @ColumnInfo(name = "created_at") val createdAt: String = "",
    @ColumnInfo(name = "sync_state") val syncState: String = SYNC_STATE_SYNCED,
) {
    companion object {
        const val SYNC_STATE_SYNCED = "SYNCED"
        const val SYNC_STATE_PENDING_ADD = "PENDING_ADD"
        const val SYNC_STATE_PENDING_DELETE = "PENDING_DELETE"
    }
}

@Entity(tableName = "preferences")
data class PreferenceEntity(
    @PrimaryKey val id: Int = SINGLETON_ID,
    @ColumnInfo(name = "cities_json") val citiesJson: String = "[]",
    @ColumnInfo(name = "kpss_types_json") val kpssTypesJson: String = "[\"P94\",\"NONE\"]",
    @ColumnInfo(name = "user_kpss_score") val userKpssScore: Double? = null,
    @ColumnInfo(name = "include_special_conditions") val includeSpecialConditions: Boolean = true,
    @ColumnInfo(name = "notify_new_listings") val notifyNewListings: Boolean = true,
    @ColumnInfo(name = "notify_deadline_3d") val notifyDeadline3d: Boolean = true,
    @ColumnInfo(name = "notify_deadline_1d") val notifyDeadline1d: Boolean = true,
    @ColumnInfo(name = "notify_cancellations") val notifyCancellations: Boolean = true,
    @ColumnInfo(name = "digest_hour") val digestHour: Int = 9,
    val timezone: String = "Europe/Istanbul",
    @ColumnInfo(name = "updated_at") val updatedAt: String? = null,
) {
    companion object {
        const val SINGLETON_ID = 1
    }
}

@Entity(
    tableName = "notifications",
    indices = [Index(value = ["claimed_at"])],
)
data class NotificationEntity(
    @PrimaryKey val id: String,
    @ColumnInfo(name = "listing_id") val listingId: Int? = null,
    @ColumnInfo(name = "event_type") val eventType: String,
    val title: String = "",
    val body: String = "",
    val status: String = "",
    @ColumnInfo(name = "sent_at") val sentAt: String? = null,
    @ColumnInfo(name = "claimed_at") val claimedAt: String,
)

@Entity(tableName = "sync_metadata")
data class SyncMetadataEntity(
    @PrimaryKey val key: String,
    @ColumnInfo(name = "last_synced_at") val lastSyncedAt: String? = null,
    @ColumnInfo(name = "last_meta_synced_at") val lastMetaSyncedAt: String? = null,
) {
    companion object {
        const val KEY_LISTINGS_SYNC = "listings_delta_sync"
    }
}
