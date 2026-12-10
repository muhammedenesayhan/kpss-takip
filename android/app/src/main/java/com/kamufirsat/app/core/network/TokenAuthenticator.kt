package com.kamufirsat.app.core.network

import com.kamufirsat.app.core.security.SessionEventBus
import com.kamufirsat.app.core.security.StoredSession
import com.kamufirsat.app.core.security.TokenStore
import com.kamufirsat.app.data.remote.api.AuthApi
import com.kamufirsat.app.data.remote.dto.RefreshTokenRequestDto
import okhttp3.Authenticator
import okhttp3.Request
import okhttp3.Response
import okhttp3.Route

/**
 * Tek Uçuşlu (Single-Flight) JWT Yenileyici — Backend Refresh Token Reuse Detection Uyumlu.
 *
 * KRİTİK GÜVENLİK KURALI (Aşama 2.3):
 * Paralel çalışan birden fazla istek aynı anda 401 aldığında aynı refresh_token iki kez
 * gönderilirse backend Reuse Detection tetikler ve tüm oturum ailesini iptal eder.
 *
 * Bu sınıf synchronized(refreshLock) altında çalışır:
 * 1) İstek zaten başka bir thread tarafından yenilenmiş güncel accessToken'dan eskiyse
 *    /api/v1/auth/refresh ÇAĞIRMADAN yeni accessToken ile isteği tekrarlar.
 * 2) Yalnızca tek bir thread ayrı auth'suz refreshApi üzerinden /api/v1/auth/refresh çağırır.
 * 3) Refresh başarılı olursa yeni access + refresh çifti atomik kaydedilir ve istek en fazla
 *    1 kez yeni Bearer token ile yinelenir.
 * 4) Refresh 401/403 ile başarısız olursa TokenStore temizlenir, SessionExpired olayı yayılır
 *    ve null döndürülerek sonsuz döngü kesin olarak engellenir.
 */
class TokenAuthenticator(
    private val tokenStore: TokenStore,
    private val refreshAuthApi: AuthApi,
    private val sessionEventBus: SessionEventBus,
) : Authenticator {

    private val refreshLock = Any()

    override fun authenticate(route: Route?, response: Response): Request? {
        val originalRequest = response.request
        val path = originalRequest.url.encodedPath

        // 1) Auth uçlarında (login/register/refresh) asla refresh deneme
        if (AuthInterceptor.PUBLIC_NO_AUTH_PATHS.any { path.endsWith(it) }) {
            return null
        }

        // 2) Sonsuz döngü engeli: bir istek en fazla 1 kez yenilenip tekrar denenebilir
        if (originalRequest.header(HEADER_AUTH_RETRY) != null || priorResponseCount(response) >= 2) {
            return null
        }

        val failedAccessToken = extractBearerToken(originalRequest.header(AuthInterceptor.HEADER_AUTHORIZATION))

        synchronized(refreshLock) {
            val currentSession = tokenStore.getSession() ?: return null

            // 3) Single-flight hızlı yol: başka bir thread zaten token'ı yenilediyse tekrar refresh ÇAĞIRMA
            if (currentSession.accessToken.isNotBlank() && currentSession.accessToken != failedAccessToken) {
                return rebuildWithBearer(originalRequest, currentSession.accessToken)
            }

            // 4) Tekil /api/v1/auth/refresh çağrısı (ayrı auth'suz OkHttp istemcisi üzerinden)
            val refreshResponse = try {
                refreshAuthApi.refreshSync(RefreshTokenRequestDto(currentSession.refreshToken)).execute()
            } catch (_: Exception) {
                // Geçici ağ kesintisinde oturumu silmeden güvenli çıkış (sonsuz döngü yok)
                return null
            }

            val refreshedBody = refreshResponse.body()
            if (refreshResponse.isSuccessful && refreshedBody != null) {
                val updated = StoredSession(
                    accessToken = refreshedBody.accessToken,
                    refreshToken = refreshedBody.refreshToken,
                    accessExpiresAt = refreshedBody.accessExpiresAt,
                    refreshExpiresAt = refreshedBody.refreshExpiresAt,
                    userId = refreshedBody.user.id,
                    userRole = refreshedBody.user.role,
                )
                tokenStore.saveSession(updated)
                return rebuildWithBearer(originalRequest, updated.accessToken)
            }

            // 5) 401/403 (iptal edilmiş oturum, süresi dolmuş refresh veya pasif hesap) -> oturumu temizle
            if (refreshResponse.code() == 401 || refreshResponse.code() == 403) {
                val parsed = ApiErrorParser.fromResponse(refreshResponse)
                tokenStore.clearSession()
                sessionEventBus.emitSessionExpired(parsed.message)
            }
            return null
        }
    }

    private fun rebuildWithBearer(request: Request, accessToken: String): Request =
        request.newBuilder()
            .header(AuthInterceptor.HEADER_AUTHORIZATION, "Bearer $accessToken")
            .header(HEADER_AUTH_RETRY, "1")
            .build()

    private fun extractBearerToken(headerValue: String?): String? {
        if (headerValue.isNullOrBlank()) return null
        val trimmed = headerValue.trim()
        return if (trimmed.startsWith("Bearer ", ignoreCase = true)) {
            trimmed.substring(7).trim()
        } else {
            null
        }
    }

    private fun priorResponseCount(response: Response): Int {
        var count = 1
        var prior = response.priorResponse
        while (prior != null) {
            count++
            prior = prior.priorResponse
        }
        return count
    }

    companion object {
        internal const val HEADER_AUTH_RETRY = "X-Auth-Retry"
    }
}
