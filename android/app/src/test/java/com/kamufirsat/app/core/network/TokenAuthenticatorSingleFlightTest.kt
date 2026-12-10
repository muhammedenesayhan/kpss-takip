package com.kamufirsat.app.core.network

import com.kamufirsat.app.core.security.SessionEvent
import com.kamufirsat.app.core.security.SessionEventBus
import com.kamufirsat.app.core.security.StoredSession
import com.kamufirsat.app.testutil.InMemoryTokenStore
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import okhttp3.Request
import okhttp3.mockwebserver.Dispatcher
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.mockwebserver.RecordedRequest
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.util.concurrent.Callable
import java.util.concurrent.CyclicBarrier
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger

/**
 * Backend Refresh Token Rotation + Reuse Detection uyumluluğu için
 * Single-Flight TokenAuthenticator testleri.
 */
class TokenAuthenticatorSingleFlightTest {

    private lateinit var server: MockWebServer

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
    }

    @After
    fun tearDown() {
        server.shutdown()
    }

    @Test
    fun fiveConcurrent401RequestsTriggerExactlyOneRefreshAndAllSucceed() {
        val oldAccess = "expired-access-token-v1"
        val oldRefresh = "valid-refresh-token-v1-0123456789abcdef"
        val newAccess = "fresh-access-token-v2"
        val newRefresh = "rotated-refresh-token-v2-fedcba9876543210"

        val refreshCallCount = AtomicInteger(0)
        val okUserCalls = AtomicInteger(0)

        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                val path = request.path.orEmpty()
                return when {
                    path == "/api/v1/auth/refresh" -> {
                        val callNum = refreshCallCount.incrementAndGet()
                        // Paralel thread'lerin kilit üzerinde gerçek çarpışma yaşaması için kısa bekleme
                        Thread.sleep(120)
                        if (callNum == 1 && request.body.readUtf8().contains(oldRefresh)) {
                            MockResponse()
                                .setResponseCode(200)
                                .setHeader("Content-Type", "application/json")
                                .setBody(
                                    """
                                    {
                                      "token_type": "Bearer",
                                      "access_token": "$newAccess",
                                      "refresh_token": "$newRefresh",
                                      "access_token_expires_in": 900,
                                      "access_expires_at": "2026-12-10T10:30:00Z",
                                      "refresh_expires_at": "2026-12-24T10:15:00Z",
                                      "user": {
                                        "id": "11111111-2222-3333-4444-555555555555",
                                        "email": "aday@ornek.com",
                                        "full_name": "Ayşe Yılmaz",
                                        "role": "user",
                                        "is_active": true,
                                        "is_verified": false,
                                        "created_at": "2026-12-10T09:00:00Z",
                                        "updated_at": "2026-12-10T09:00:00Z"
                                      }
                                    }
                                    """.trimIndent(),
                                )
                        } else {
                            // İkinci kez çağrılırsa backend Reuse Detection gibi 401 fırlat
                            MockResponse()
                                .setResponseCode(401)
                                .setBody("""{"error":{"code":"UNAUTHORIZED","message":"Refresh token reuse detected","request_id":"req-reuse"},"detail":"Refresh token reuse detected"}""")
                        }
                    }

                    path == "/api/v1/users/me" -> {
                        val authHeader = request.getHeader("Authorization")
                        if (authHeader == "Bearer $newAccess") {
                            okUserCalls.incrementAndGet()
                            MockResponse()
                                .setResponseCode(200)
                                .setHeader("Content-Type", "application/json")
                                .setBody("""{"id":"11111111-2222-3333-4444-555555555555","email":"aday@ornek.com","full_name":"Ayşe Yılmaz","role":"user","is_active":true,"is_verified":false,"created_at":"2026-12-10T09:00:00Z","updated_at":"2026-12-10T09:00:00Z"}""")
                        } else {
                            MockResponse()
                                .setResponseCode(401)
                                .setBody("""{"error":{"code":"UNAUTHORIZED","message":"Token süresi doldu","request_id":"req-exp"},"detail":"Token süresi doldu"}""")
                        }
                    }

                    else -> MockResponse().setResponseCode(404)
                }
            }
        }

        val tokenStore = InMemoryTokenStore(
            StoredSession(
                accessToken = oldAccess,
                refreshToken = oldRefresh,
                userId = "11111111-2222-3333-4444-555555555555",
                userRole = "user",
            ),
        )
        val eventBus = SessionEventBus()
        val bundle = NetworkFactory.create(
            baseUrl = server.url("/").toString(),
            tokenStore = tokenStore,
            sessionEventBus = eventBus,
            isDebug = false,
        )

        val parallelCount = 5
        val barrier = CyclicBarrier(parallelCount)
        val executor = Executors.newFixedThreadPool(parallelCount)
        try {
            val futures = (1..parallelCount).map {
                executor.submit(
                    Callable {
                        barrier.await(5, TimeUnit.SECONDS)
                        val req = Request.Builder()
                            .url(server.url("/api/v1/users/me"))
                            .get()
                            .build()
                        bundle.okHttpClient.newCall(req).execute().use { resp -> resp.code }
                    },
                )
            }

            val codes = futures.map { it.get(15, TimeUnit.SECONDS) }
            assertEquals(listOf(200, 200, 200, 200, 200), codes)
            assertEquals(1, refreshCallCount.get())
            assertEquals(parallelCount, okUserCalls.get())
            assertEquals(newAccess, tokenStore.getAccessToken())
            assertEquals(newRefresh, tokenStore.getRefreshToken())
        } finally {
            executor.shutdownNow()
        }
    }

    @Test
    fun failedRefreshClearsTokenStoreEmitsSessionExpiredAndDoesNotLoop() = runBlocking {
        val refreshCallCount = AtomicInteger(0)

        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                return when (request.path) {
                    "/api/v1/auth/refresh" -> {
                        refreshCallCount.incrementAndGet()
                        MockResponse()
                            .setResponseCode(401)
                            .setHeader("Content-Type", "application/json")
                            .setBody(
                                """{"error":{"code":"UNAUTHORIZED","message":"Oturum iptal edildi.","request_id":"req-401"},"detail":"Oturum iptal edildi."}""",
                            )
                    }
                    "/api/v1/users/me" -> MockResponse()
                        .setResponseCode(401)
                        .setBody("""{"error":{"code":"UNAUTHORIZED","message":"Süresi dolmuş token.","request_id":"req-u"},"detail":"Süresi dolmuş token."}""")
                    else -> MockResponse().setResponseCode(404)
                }
            }
        }

        val tokenStore = InMemoryTokenStore(
            StoredSession(
                accessToken = "expired-access",
                refreshToken = "revoked-refresh-token-0123456789abcdef",
            ),
        )
        val eventBus = SessionEventBus()
        val bundle = NetworkFactory.create(
            baseUrl = server.url("/").toString(),
            tokenStore = tokenStore,
            sessionEventBus = eventBus,
            isDebug = false,
        )

        val eventDeferred = async {
            withTimeout(5_000) { eventBus.events.first() }
        }

        val resp = bundle.userApi.getMe()
        assertEquals(401, resp.code())
        assertEquals(1, refreshCallCount.get())
        assertNull(tokenStore.getSession())

        val event = eventDeferred.await()
        assertTrue(event is SessionEvent.SessionExpired)
        assertEquals("Oturum iptal edildi.", (event as SessionEvent.SessionExpired).reason)
    }

    @Test
    fun login401DoesNotAttemptRefresh() = runBlocking {
        val refreshCallCount = AtomicInteger(0)
        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                if (request.path == "/api/v1/auth/refresh") {
                    refreshCallCount.incrementAndGet()
                }
                return MockResponse()
                    .setResponseCode(401)
                    .setBody("""{"error":{"code":"UNAUTHORIZED","message":"E-posta veya parola hatalı.","request_id":"req-log"},"detail":"E-posta veya parola hatalı."}""")
            }
        }

        val tokenStore = InMemoryTokenStore(
            StoredSession(accessToken = "any", refreshToken = "any-refresh-0123456789abcdef"),
        )
        val bundle = NetworkFactory.create(
            baseUrl = server.url("/").toString(),
            tokenStore = tokenStore,
            sessionEventBus = SessionEventBus(),
            isDebug = false,
        )

        val resp = bundle.authApi.login(
            com.kamufirsat.app.data.remote.dto.LoginRequestDto("a@b.com", "wrong"),
        )
        assertEquals(401, resp.code())
        assertEquals(0, refreshCallCount.get())
    }
}
