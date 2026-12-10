package com.kamufirsat.app.data.remote.dto

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonElement

@Serializable
data class ErrorDetailDto(
    val code: String = "UNKNOWN_ERROR",
    val message: String = "Beklenmeyen bir hata oluştu.",
    @SerialName("request_id") val requestId: String? = null,
    val details: JsonElement? = null,
)

@Serializable
data class ErrorResponseDto(
    val error: ErrorDetailDto? = null,
    val detail: String? = null,
)
