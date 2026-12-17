package com.kamufirsat.app.core.network

import com.kamufirsat.app.core.security.SessionEventBus
import com.kamufirsat.app.core.security.TokenStore
import com.kamufirsat.app.data.remote.api.AuthApi
import com.kamufirsat.app.data.remote.api.BookmarksApi
import com.kamufirsat.app.data.remote.api.CentralPlacementApi
import com.kamufirsat.app.data.remote.api.DevicesApi
import com.kamufirsat.app.data.remote.api.ListingsApi
import com.kamufirsat.app.data.remote.api.NotificationsApi
import com.kamufirsat.app.data.remote.api.PreferencesApi
import com.kamufirsat.app.data.remote.api.UserApi
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.logging.HttpLoggingInterceptor
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import java.util.concurrent.TimeUnit

data class ApiServiceBundle(
    val json: Json,
    val okHttpClient: OkHttpClient,
    val retrofit: Retrofit,
    val authApi: AuthApi,
    val userApi: UserApi,
    val listingsApi: ListingsApi,
    val bookmarksApi: BookmarksApi,
    val preferencesApi: PreferencesApi,
    val devicesApi: DevicesApi,
    val notificationsApi: NotificationsApi,
    val centralPlacementApi: CentralPlacementApi,
)

/**
 * Retrofit / OkHttp fabrika katmanı.
 *
 * - JSON: ignoreUnknownKeys = true, explicitNulls = false (geriye dönük API uyumluluğu).
 * - TokenAuthenticator için ayrı auth'suz OkHttpClient kullanılır (sonsuz döngü imkânsız).
 * - Release derlemede HTTP loglama tamamen kapalıdır; debug derlemede ise yalnızca
 *   başlık/satır düzeyinde ve Authorization başlığı redakte edilerek loglanır (BODY ASLA yok).
 */
object NetworkFactory {

    const val DEFAULT_CONNECT_TIMEOUT_SECONDS = 30L
    const val DEFAULT_READ_TIMEOUT_SECONDS = 60L
    const val DEFAULT_WRITE_TIMEOUT_SECONDS = 30L

    private val JSON_MEDIA_TYPE = "application/json; charset=utf-8".toMediaType()

    fun createJson(): Json = Json {
        ignoreUnknownKeys = true
        explicitNulls = false
        isLenient = false
    }

    fun create(
        baseUrl: String,
        tokenStore: TokenStore,
        sessionEventBus: SessionEventBus,
        isDebug: Boolean,
        connectTimeoutSeconds: Long = DEFAULT_CONNECT_TIMEOUT_SECONDS,
        readTimeoutSeconds: Long = DEFAULT_READ_TIMEOUT_SECONDS,
        writeTimeoutSeconds: Long = DEFAULT_WRITE_TIMEOUT_SECONDS,
    ): ApiServiceBundle {
        val normalizedBaseUrl = if (baseUrl.endsWith("/")) baseUrl else "$baseUrl/"
        val json = createJson()
        val converterFactory = json.asConverterFactory(JSON_MEDIA_TYPE)

        // 1) Ayrı auth'suz istemci (yalnızca POST /api/v1/auth/refresh için)
        val refreshClientBuilder = OkHttpClient.Builder()
            .connectTimeout(connectTimeoutSeconds, TimeUnit.SECONDS)
            .readTimeout(readTimeoutSeconds, TimeUnit.SECONDS)
            .writeTimeout(writeTimeoutSeconds, TimeUnit.SECONDS)
            .retryOnConnectionFailure(true)

        if (isDebug) {
            refreshClientBuilder.addInterceptor(createSafeDebugLogger())
        }

        val refreshRetrofit = Retrofit.Builder()
            .baseUrl(normalizedBaseUrl)
            .client(refreshClientBuilder.build())
            .addConverterFactory(converterFactory)
            .build()
        val refreshAuthApi = refreshRetrofit.create(AuthApi::class.java)

        // 2) Ana API istemcisi (AuthInterceptor + Single-Flight TokenAuthenticator)
        val authenticator = TokenAuthenticator(
            tokenStore = tokenStore,
            refreshAuthApi = refreshAuthApi,
            sessionEventBus = sessionEventBus,
        )

        val mainClientBuilder = OkHttpClient.Builder()
            .connectTimeout(connectTimeoutSeconds, TimeUnit.SECONDS)
            .readTimeout(readTimeoutSeconds, TimeUnit.SECONDS)
            .writeTimeout(writeTimeoutSeconds, TimeUnit.SECONDS)
            .retryOnConnectionFailure(true)
            .addInterceptor(AuthInterceptor(tokenStore))
            .authenticator(authenticator)

        if (isDebug) {
            mainClientBuilder.addInterceptor(createSafeDebugLogger())
        }

        val mainClient = mainClientBuilder.build()
        val mainRetrofit = Retrofit.Builder()
            .baseUrl(normalizedBaseUrl)
            .client(mainClient)
            .addConverterFactory(converterFactory)
            .build()

        return ApiServiceBundle(
            json = json,
            okHttpClient = mainClient,
            retrofit = mainRetrofit,
            authApi = mainRetrofit.create(AuthApi::class.java),
            userApi = mainRetrofit.create(UserApi::class.java),
            listingsApi = mainRetrofit.create(ListingsApi::class.java),
            bookmarksApi = mainRetrofit.create(BookmarksApi::class.java),
            preferencesApi = mainRetrofit.create(PreferencesApi::class.java),
            devicesApi = mainRetrofit.create(DevicesApi::class.java),
            notificationsApi = mainRetrofit.create(NotificationsApi::class.java),
            centralPlacementApi = mainRetrofit.create(CentralPlacementApi::class.java),
        )
    }

    private fun createSafeDebugLogger(): HttpLoggingInterceptor =
        HttpLoggingInterceptor().apply {
            // Token / parola / hassas gövde sızıntısını önlemek için BODY yerine HEADERS + redact
            redactHeader(AuthInterceptor.HEADER_AUTHORIZATION)
            redactHeader("Cookie")
            redactHeader("Set-Cookie")
            level = HttpLoggingInterceptor.Level.HEADERS
        }
}
