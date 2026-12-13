package com.kamufirsat.app.data.remote.dto

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject

@Serializable
data class ListingSummaryDto(
    val id: Int,
    val uid: String,
    val source: String,
    val institution: String,
    val title: String,
    @SerialName("position_summary") val positionSummary: String = "",
    @SerialName("total_count") val totalCount: String = "",
    val locations: String = "",
    val provinces: List<String> = emptyList(),
    @SerialName("kpss_type") val kpssType: String = "",
    @SerialName("kpss_codes") val kpssCodes: List<String> = emptyList(),
    @SerialName("education_levels") val educationLevels: List<String> = emptyList(),
    @SerialName("min_score") val minScore: String = "",
    @SerialName("min_score_numeric") val minScoreNumeric: Double? = null,
    @SerialName("kpss_required") val kpssRequired: String = "",
    @SerialName("has_special_conditions") val hasSpecialConditions: Boolean = false,
    val status: String = "",
    val eligibility: String = "",
    @SerialName("eligibility_label") val eligibilityLabel: String = "",
    val verified: Boolean = false,
    @SerialName("published_date") val publishedDate: String? = null,
    @SerialName("start_date") val startDate: String? = null,
    @SerialName("end_date") val endDate: String? = null,
    @SerialName("days_remaining") val daysRemaining: Int? = null,
    @SerialName("official_url") val officialUrl: String = "",
    @SerialName("apply_url") val applyUrl: String = "",
    @SerialName("updated_at") val updatedAt: String? = null,
    @SerialName("is_bookmarked") val isBookmarked: Boolean = false,
)

@Serializable
data class ListingDetailDto(
    val id: Int,
    val uid: String,
    val source: String,
    val institution: String,
    val title: String,
    @SerialName("position_summary") val positionSummary: String = "",
    @SerialName("total_count") val totalCount: String = "",
    val locations: String = "",
    val provinces: List<String> = emptyList(),
    @SerialName("kpss_type") val kpssType: String = "",
    @SerialName("kpss_codes") val kpssCodes: List<String> = emptyList(),
    @SerialName("education_levels") val educationLevels: List<String> = emptyList(),
    @SerialName("min_score") val minScore: String = "",
    @SerialName("min_score_numeric") val minScoreNumeric: Double? = null,
    @SerialName("kpss_required") val kpssRequired: String = "",
    @SerialName("has_special_conditions") val hasSpecialConditions: Boolean = false,
    val status: String = "",
    val eligibility: String = "",
    @SerialName("eligibility_label") val eligibilityLabel: String = "",
    val verified: Boolean = false,
    @SerialName("published_date") val publishedDate: String? = null,
    @SerialName("start_date") val startDate: String? = null,
    @SerialName("end_date") val endDate: String? = null,
    @SerialName("days_remaining") val daysRemaining: Int? = null,
    @SerialName("official_url") val officialUrl: String = "",
    @SerialName("apply_url") val applyUrl: String = "",
    @SerialName("updated_at") val updatedAt: String? = null,
    @SerialName("is_bookmarked") val isBookmarked: Boolean = false,
    @SerialName("education_req") val educationReq: String = "",
    @SerialName("age_req") val ageReq: String = "",
    @SerialName("special_conditions") val specialConditions: String = "",
    @SerialName("application_method") val applicationMethod: String = "",
    @SerialName("discovered_via") val discoveredVia: String = "",
    @SerialName("eligibility_reasons") val eligibilityReasons: String = "",
    @SerialName("verification_note") val verificationNote: String = "",
    val positions: List<JsonObject> = emptyList(),
    @SerialName("first_seen_at") val firstSeenAt: String? = null,
    @SerialName("last_seen_at") val lastSeenAt: String? = null,
    @SerialName("raw_text") val rawText: String? = null,
    val disclaimer: String = "",
    @SerialName("official_source_notice") val officialSourceNotice: String = "",
)

@Serializable
data class ListingListResponseDto(
    val items: List<ListingSummaryDto> = emptyList(),
    val total: Int = 0,
    val page: Int = 1,
    val limit: Int = 20,
    val pages: Int = 0,
    @SerialName("has_next") val hasNext: Boolean = false,
    @SerialName("server_time_utc") val serverTimeUtc: String = "",
    val disclaimer: String = "",
)

@Serializable
data class MetaCountsDto(
    val active: Int = 0,
    val new: Int = 0,
    val approaching: Int = 0,
    val urgent: Int = 0,
    val nokpss: Int = 0,
    val attention: Int = 0,
    val past: Int = 0,
)

@Serializable
data class MetaLastScanDto(
    val id: Int,
    val trigger: String,
    val status: String,
    @SerialName("started_at") val startedAt: String? = null,
    @SerialName("finished_at") val finishedAt: String? = null,
    @SerialName("found_count") val foundCount: Int = 0,
    @SerialName("new_count") val newCount: Int = 0,
    @SerialName("new_eligible_count") val newEligibleCount: Int = 0,
)

@Serializable
data class MetaSourcesSummaryDto(
    val total: Int = 0,
    val healthy: Int = 0,
    val failing: Int = 0,
    val other: Int = 0,
)

@Serializable
data class MetaResponseDto(
    val provinces: List<String> = emptyList(),
    @SerialName("kpss_types") val kpssTypes: List<String> = emptyList(),
    val institutions: List<String> = emptyList(),
    val counts: MetaCountsDto = MetaCountsDto(),
    @SerialName("last_scan") val lastScan: MetaLastScanDto? = null,
    @SerialName("sources_summary") val sourcesSummary: MetaSourcesSummaryDto = MetaSourcesSummaryDto(),
    @SerialName("server_time_utc") val serverTimeUtc: String = "",
    val disclaimer: String = "",
)
