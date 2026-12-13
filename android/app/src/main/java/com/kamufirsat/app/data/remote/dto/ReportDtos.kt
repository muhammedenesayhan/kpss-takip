package com.kamufirsat.app.data.remote.dto

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class ListingReportCreateRequestDto(
    val reason: String,
    val note: String = "",
)

@Serializable
data class ListingReportResponseDto(
    val id: String,
    @SerialName("listing_id") val listingId: Int,
    val reason: String,
    val status: String,
    @SerialName("created_at") val createdAt: String = "",
    val message: String = "",
)
