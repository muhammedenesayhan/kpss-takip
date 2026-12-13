package com.kamufirsat.app.core.network

import com.kamufirsat.app.core.security.TokenStore
import okhttp3.Interceptor
import okhttp3.Response
import java.util.UUID

/**
 * Tüm API isteklerine X-Request-ID ekler; kimlik doğrulama / sağlık dışı uçlarda
 * geçerli erişim anahtarı varsa Authorization: Bearer <accessToken> başlığını ekler.
 */
class AuthInterceptor(
    private val tokenStore: TokenStore,
) : Interceptor {

    override fun intercept(chain: Interceptor.Chain): Response {
        val original = chain.request()
        val path = original.url.encodedPath

        val builder = original.newBuilder()
        if (original.header(HEADER_REQUEST_ID).isNullOrBlank()) {
            builder.header(HEADER_REQUEST_ID, UUID.randomUUID().toString().replace("-", ""))
        }

        val skipAuth = PUBLIC_NO_AUTH_PATHS.any { path.endsWith(it) }
        if (!skipAuth && original.header(HEADER_AUTHORIZATION).isNullOrBlank()) {
            val token = tokenStore.getAccessToken()
            if (!token.isNullOrBlank()) {
                builder.header(HEADER_AUTHORIZATION, "Bearer $token")
            }
        }

        return chain.proceed(builder.build())
    }

    companion object {
        const val HEADER_AUTHORIZATION = "Authorization"
        const val HEADER_REQUEST_ID = "X-Request-ID"

        val PUBLIC_NO_AUTH_PATHS: Set<String> = setOf(
            "/api/v1/auth/login",
            "/api/v1/auth/register",
            "/api/v1/auth/refresh",
            "/health",
            "/api/v1/health",
            "/api/v1/health/database",
        )
    }
}
