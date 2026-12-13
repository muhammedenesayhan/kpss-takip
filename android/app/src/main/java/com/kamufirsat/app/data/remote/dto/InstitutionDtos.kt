package com.kamufirsat.app.data.remote.dto

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class InstitutionSummaryDto(
    val institution: String,
    @SerialName("listing_count") val listingCount: Int = 0,
    @SerialName("position_count") val positionCount: Int = 0,
    @SerialName("total_quota_summary") val totalQuotaSummary: String = "",
    val provinces: List<String> = emptyList(),
    @SerialName("province_count") val provinceCount: Int = 0,
    @SerialName("is_nationwide") val isNationwide: Boolean = false,
    @SerialName("kpss_codes") val kpssCodes: List<String> = emptyList(),
    @SerialName("min_score_numeric") val minScoreNumeric: Double? = null,
    @SerialName("earliest_end_date") val earliestEndDate: String? = null,
    @SerialName("days_remaining") val daysRemaining: Int? = null,
    @SerialName("has_special_conditions") val hasSpecialConditions: Boolean = false,
    @SerialName("sample_positions") val samplePositions: List<String> = emptyList(),
    @SerialName("verified_all") val verifiedAll: Boolean = false,
    @SerialName("official_domain") val officialDomain: String = "",
    @SerialName("logo_url") val logoUrl: String = "",
    @SerialName("institution_category") val institutionCategory: String = "public",
)

@Serializable
data class InstitutionListResponseDto(
    val items: List<InstitutionSummaryDto> = emptyList(),
    val total: Int = 0,
    val page: Int = 1,
    val limit: Int = 20,
    val pages: Int = 0,
    @SerialName("has_next") val hasNext: Boolean = false,
    @SerialName("server_time_utc") val serverTimeUtc: String = "",
    val disclaimer: String = "",
)

@Serializable
data class InstitutionPositionDto(
    @SerialName("listing_id") val listingId: Int,
    @SerialName("position_title") val positionTitle: String,
    @SerialName("listing_title") val listingTitle: String = "",
    val quota: String = "",
    @SerialName("kpss_type") val kpssType: String = "",
    @SerialName("kpss_codes") val kpssCodes: List<String> = emptyList(),
    @SerialName("min_score") val minScore: String = "",
    @SerialName("min_score_numeric") val minScoreNumeric: Double? = null,
    val provinces: List<String> = emptyList(),
    val locations: String = "",
    @SerialName("has_special_conditions") val hasSpecialConditions: Boolean = false,
    val status: String = "",
    @SerialName("end_date") val endDate: String? = null,
    @SerialName("days_remaining") val daysRemaining: Int? = null,
    val verified: Boolean = false,
    @SerialName("official_url") val officialUrl: String = "",
    @SerialName("is_bookmarked") val isBookmarked: Boolean = false,
)

@Serializable
data class InstitutionProvinceDto(
    val province: String,
    @SerialName("listing_count") val listingCount: Int = 0,
    @SerialName("position_count") val positionCount: Int = 0,
    @SerialName("is_nationwide") val isNationwide: Boolean = false,
)

@Serializable
data class InstitutionDetailResponseDto(
    val summary: InstitutionSummaryDto,
    val positions: List<InstitutionPositionDto> = emptyList(),
    val provinces: List<InstitutionProvinceDto> = emptyList(),
    val listings: List<ListingSummaryDto> = emptyList(),
    @SerialName("server_time_utc") val serverTimeUtc: String = "",
    val disclaimer: String = "",
)
