package com.kamufirsat.app.core.network

import com.kamufirsat.app.data.remote.dto.ErrorResponseDto
import kotlinx.serialization.json.Json
import retrofit2.Response
import java.io.IOException

/**
 * Standart Kamu Fırsat REST API hata modeli (docs/API_V1_REFERENCE.md).
 */
data class ApiError(
    val httpCode: Int,
    val code: String,
    val message: String,
    val requestId: String? = null,
    val retryAfterSeconds: Long? = null,
) {
    val isRateLimitedOrLocked: Boolean
        get() = httpCode == 429 || code == "RATE_LIMIT_EXCEEDED" || code == "ACCOUNT_LOCKED"

    val isUnauthorized: Boolean
        get() = httpCode == 401 || code == "UNAUTHORIZED"
}

sealed interface ApiResult<out T> {
    data class Success<T>(val data: T) : ApiResult<T>
    data class Error(val error: ApiError) : ApiResult<Nothing>
    data class NetworkError(val cause: Throwable, val message: String) : ApiResult<Nothing>
}

object ApiErrorParser {
    private val lenientJson = Json {
        ignoreUnknownKeys = true
        explicitNulls = false
    }

    fun parse(
        httpCode: Int,
        rawBody: String?,
        retryAfterHeader: String? = null,
    ): ApiError {
        val retryAfter = retryAfterHeader?.trim()?.toLongOrNull()?.takeIf { it >= 0L }
        val fallbackCode = defaultCodeForHttpStatus(httpCode)
        val fallbackMessage = defaultMessageForHttpStatus(httpCode)

        if (rawBody.isNullOrBlank()) {
            return ApiError(
                httpCode = httpCode,
                code = fallbackCode,
                message = fallbackMessage,
                requestId = null,
                retryAfterSeconds = retryAfter,
            )
        }

        return try {
            val dto = lenientJson.decodeFromString<ErrorResponseDto>(rawBody)
            val code = dto.error?.code?.takeIf { it.isNotBlank() } ?: fallbackCode
            val message = dto.error?.message?.takeIf { it.isNotBlank() }
                ?: dto.detail?.takeIf { it.isNotBlank() }
                ?: fallbackMessage
            val requestId = dto.error?.requestId?.takeIf { it.isNotBlank() }
            ApiError(
                httpCode = httpCode,
                code = code,
                message = message,
                requestId = requestId,
                retryAfterSeconds = retryAfter,
            )
        } catch (_: Exception) {
            ApiError(
                httpCode = httpCode,
                code = fallbackCode,
                message = fallbackMessage,
                requestId = null,
                retryAfterSeconds = retryAfter,
            )
        }
    }

    fun <T> fromResponse(response: Response<T>): ApiError {
        val raw = try {
            response.errorBody()?.string()
        } catch (_: Exception) {
            null
        }
        return parse(
            httpCode = response.code(),
            rawBody = raw,
            retryAfterHeader = response.headers()["Retry-After"],
        )
    }

    private fun defaultCodeForHttpStatus(httpCode: Int): String = when (httpCode) {
        400 -> "BAD_REQUEST"
        401 -> "UNAUTHORIZED"
        403 -> "FORBIDDEN"
        404 -> "NOT_FOUND"
        409 -> "CONFLICT"
        422 -> "VALIDATION_ERROR"
        429 -> "RATE_LIMIT_EXCEEDED"
        503 -> "DATABASE_UNAVAILABLE"
        else -> "HTTP_$httpCode"
    }

    private fun defaultMessageForHttpStatus(httpCode: Int): String = when (httpCode) {
        400 -> "Geçersiz istek."
        401 -> "Oturum doğrulaması başarısız."
        403 -> "Bu işlem için yetkiniz bulunmamaktadır."
        404 -> "İstenen kayıt bulunamadı."
        409 -> "Kayıt çakışması oluştu."
        422 -> "Gönderilen veriler doğrulanamadı."
        429 -> "Çok fazla istek gönderildi. Lütfen daha sonra tekrar deneyin."
        503 -> "Sunucu geçici olarak kullanılamıyor."
        else -> "Sunucu hatası oluştu ($httpCode)."
    }
}

suspend inline fun <T> safeApiCall(crossinline block: suspend () -> Response<T>): ApiResult<T> {
    return try {
        val response = block()
        val body = response.body()
        if (response.isSuccessful && body != null) {
            ApiResult.Success(body)
        } else {
            ApiResult.Error(ApiErrorParser.fromResponse(response))
        }
    } catch (io: IOException) {
        ApiResult.NetworkError(
            cause = io,
            message = "Ağ bağlantısı kurulamadı. Lütfen internet bağlantınızı kontrol edin.",
        )
    } catch (t: Throwable) {
        ApiResult.NetworkError(
            cause = t,
            message = t.message ?: "Beklenmeyen bir ağ hatası oluştu.",
        )
    }
}
