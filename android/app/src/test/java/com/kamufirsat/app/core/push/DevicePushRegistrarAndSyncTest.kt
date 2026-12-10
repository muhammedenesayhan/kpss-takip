package com.kamufirsat.app.core.push

import androidx.work.ListenableWorker
import androidx.work.NetworkType
import com.kamufirsat.app.core.network.NetworkFactory
import com.kamufirsat.app.core.security.SessionEventBus
import com.kamufirsat.app.core.security.StoredSession
import com.kamufirsat.app.core.sync.ListingsSyncRunner
import com.kamufirsat.app.core.sync.SyncScheduler
import com.kamufirsat.app.data.local.entity.NotificationEntity
import com.kamufirsat.app.data.repository.AuthRepository
import com.kamufirsat.app.data.repository.ListingsRepository
import com.kamufirsat.app.data.repository.UserDataRepository
import com.kamufirsat.app.testutil.FakeBookmarkDao
import com.kamufirsat.app.testutil.FakeListingDao
import com.kamufirsat.app.testutil.FakeNotificationDao
import com.kamufirsat.app.testutil.FakePreferenceDao
import com.kamufirsat.app.testutil.FakeSyncMetadataDao
import com.kamufirsat.app.testutil.InMemoryTokenStore
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

class DevicePushRegistrarAndSyncTest {

    private lateinit var server: MockWebServer
    private lateinit var tokenStore: InMemoryTokenStore
    private lateinit var listingDao: FakeListingDao
    private lateinit var syncMetadataDao: FakeSyncMetadataDao
    private lateinit var notificationDao: FakeNotificationDao
    private lateinit var listingsRepository: ListingsRepository
    private lateinit var userDataRepository: UserDataRepository
    private lateinit var registrar: DevicePushRegistrar
    private lateinit var authRepository: AuthRepository

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
        tokenStore = InMemoryTokenStore(installId = "android-test-install-001")
        listingDao = FakeListingDao()
        syncMetadataDao = FakeSyncMetadataDao()
        notificationDao = FakeNotificationDao()
        val bookmarkDao = FakeBookmarkDao()
        val prefDao = FakePreferenceDao()
        val eventBus = SessionEventBus()

        val bundle = NetworkFactory.create(
            baseUrl = server.url("/").toString(),
            tokenStore = tokenStore,
            sessionEventBus = eventBus,
            isDebug = false,
        )
        listingsRepository = ListingsRepository(bundle.listingsApi, listingDao, syncMetadataDao, bundle.json)
        userDataRepository = UserDataRepository(
            bundle.bookmarksApi,
            bundle.preferencesApi,
            bundle.devicesApi,
            bundle.notificationsApi,
            bookmarkDao,
            prefDao,
            notificationDao,
            listingDao,
            tokenStore,
            bundle.json,
        )
        registrar = DevicePushRegistrar(
            userDataRepository = userDataRepository,
            tokenStore = tokenStore,
            appVersion = "2.0.0-beta.1",
            osVersionProvider = { "Android 15" },
        )
        authRepository = AuthRepository(
            authApi = bundle.authApi,
            userApi = bundle.userApi,
            tokenStore = tokenStore,
            sessionEventBus = eventBus,
            bookmarkDao = bookmarkDao,
            preferenceDao = prefDao,
            notificationDao = notificationDao,
            listingDao = listingDao,
            onAuthenticatedHook = { registrar.syncPendingTokenIfLoggedIn() },
        )
    }

    @After
    fun tearDown() {
        try {
            server.shutdown()
        } catch (_: Exception) {
        }
    }

    @Test
    fun loggedOutOnNewTokenStoresLocallyWithZeroNetworkCallsThenRegistersOnLogin() = runBlocking {
        val pendingToken = "fcm_pending_token_example_1234567890"
        val outcome = registrar.onNewFcmToken(pendingToken)

        assertEquals(DeviceSyncOutcome.STORED_LOCALLY_NOT_LOGGED_IN, outcome)
        assertEquals(pendingToken, tokenStore.getFcmToken())
        assertEquals(0, server.requestCount)

        // Kullanıcı giriş yaptığında bekleyen FCM token otomatik POST /api/v1/devices/register ile gönderilmeli
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "token_type": "Bearer",
                      "access_token": "jwt-access-1",
                      "refresh_token": "jwt-refresh-1",
                      "access_token_expires_in": 900,
                      "access_expires_at": "2026-12-10T09:15:00Z",
                      "refresh_expires_at": "2026-12-24T09:00:00Z",
                      "user": {
                        "id": "usr-fcm",
                        "email": "fcm@example.com",
                        "full_name": "Aday",
                        "role": "user",
                        "created_at": "2026-12-10T09:00:00Z",
                        "updated_at": "2026-12-10T09:00:00Z"
                      }
                    }
                    """.trimIndent(),
                ),
        )
        server.enqueue(
            MockResponse()
                .setResponseCode(201)
                .setBody(
                    """
                    {
                      "id": "dev-1",
                      "device_install_id": "android-test-install-001",
                      "platform": "android",
                      "app_version": "2.0.0-beta.1",
                      "os_version": "Android 15",
                      "is_active": true,
                      "has_fcm_token": true,
                      "created_at": "2026-12-10T09:00:00Z",
                      "updated_at": "2026-12-10T09:00:00Z",
                      "last_seen_at": "2026-12-10T09:00:00Z"
                    }
                    """.trimIndent(),
                ),
        )

        authRepository.login("fcm@example.com", "GucluParola123")

        val loginReq = server.takeRequest()
        assertEquals("/api/v1/auth/login", loginReq.path)
        val regReq = server.takeRequest()
        assertEquals("POST", regReq.method)
        assertEquals("/api/v1/devices/register", regReq.path)
        val regBody = regReq.body.readUtf8()
        assertTrue(regBody.contains(pendingToken))
        assertTrue(regBody.contains("android-test-install-001"))
        assertTrue(regBody.contains("2.0.0-beta.1"))
    }

    @Test
    fun loggedInOnNewTokenCallsPutAndFallsBackToRegisterOn404AndDeleteDevicesClearsToken() = runBlocking {
        tokenStore.saveSession(
            StoredSession(
                accessToken = "jwt-access-active",
                refreshToken = "jwt-refresh-active",
                userId = "usr-1",
                userRole = "user",
            ),
        )

        // 1) PUT /api/v1/devices/fcm-token başarılı
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "id": "dev-1",
                      "device_install_id": "android-test-install-001",
                      "has_fcm_token": true,
                      "created_at": "2026-12-10T09:00:00Z",
                      "updated_at": "2026-12-10T09:01:00Z",
                      "last_seen_at": "2026-12-10T09:01:00Z"
                    }
                    """.trimIndent(),
                ),
        )
        val updated = registrar.onNewFcmToken("fcm_tok_put_ok_12345678")
        assertEquals(DeviceSyncOutcome.UPDATED_ON_SERVER, updated)
        val putReq = server.takeRequest()
        assertEquals("PUT", putReq.method)
        assertEquals("/api/v1/devices/fcm-token", putReq.path)

        // 2) PUT 404 (cihaz henüz kayıtlı değil) -> POST /api/v1/devices/register fallback
        server.enqueue(
            MockResponse()
                .setResponseCode(404)
                .setBody("""{"error":{"code":"NOT_FOUND","message":"Cihaz bulunamadı."}}"""),
        )
        server.enqueue(
            MockResponse()
                .setResponseCode(201)
                .setBody(
                    """
                    {
                      "id": "dev-2",
                      "device_install_id": "android-test-install-001",
                      "has_fcm_token": true,
                      "created_at": "2026-12-10T09:02:00Z",
                      "updated_at": "2026-12-10T09:02:00Z",
                      "last_seen_at": "2026-12-10T09:02:00Z"
                    }
                    """.trimIndent(),
                ),
        )
        val fallback = registrar.onNewFcmToken("fcm_tok_fallback_99999999")
        assertEquals(DeviceSyncOutcome.REGISTERED_ON_SERVER, fallback)
        assertEquals("PUT", server.takeRequest().method)
        val fallbackPost = server.takeRequest()
        assertEquals("POST", fallbackPost.method)
        assertEquals("/api/v1/devices/register", fallbackPost.path)
        assertEquals("fcm_tok_fallback_99999999", tokenStore.getFcmToken())

        // 3) DELETE /api/v1/devices/me sonrası yerel FCM token ve bildirim geçmişi temizlenir, oturum korunur
        notificationDao.upsertAll(
            listOf(
                NotificationEntity(
                    id = "n-1",
                    listingId = 42,
                    eventType = "new_listing",
                    title = "Yeni İlan",
                    body = "Detay",
                    claimedAt = "2026-12-10T09:00:00Z",
                ),
            ),
        )
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody("""{"deleted_devices":1,"deleted_deliveries":1,"account_preserved":true,"message":"Silindi."}"""),
        )
        userDataRepository.deleteMyDevices(allDevices = true)

        assertNull("DELETE /devices/me sonrası yerel FCM token temizlenmeli", tokenStore.getFcmToken())
        assertTrue(notificationDao.observeAll().first().isEmpty())
        assertNotNull("Kullanıcı oturumu korunmalı", tokenStore.getSession())
    }

    @Test
    fun listingsSyncWorkerRunnerHandlesSuccessBoundedRetryAndPermanentFailure() = runBlocking {
        // 1) Constraints doğrulaması
        val constraints = SyncScheduler.buildConstraints()
        assertEquals(NetworkType.CONNECTED, constraints.requiredNetworkType)
        assertTrue(constraints.requiresBatteryNotLow())

        // 2) Başarılı delta sync -> Result.success()
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "items": [
                        {
                          "id": 301,
                          "uid": "uid-301",
                          "source": "kariyer_kapisi",
                          "institution": "Sağlık Bakanlığı",
                          "title": "Sözleşmeli Destek Personeli",
                          "status": "aktif",
                          "eligibility": "eligible",
                          "verified": true,
                          "official_url": "https://kariyerkapisi.cbiko.gov.tr/301"
                        }
                      ],
                      "total": 1,
                      "page": 1,
                      "limit": 50,
                      "pages": 1,
                      "has_next": false,
                      "server_time_utc": "2026-12-10T10:00:00Z"
                    }
                    """.trimIndent(),
                ),
        )
        val okRes = ListingsSyncRunner.execute(listingsRepository, attemptCount = 0)
        assertEquals(ListenableWorker.Result.success(), okRes)
        assertEquals(1, listingDao.observeAll().first().size)

        // 3) Kalıcı 400 hatasında sonsuz döngüye girmeden hemen Result.failure()
        server.enqueue(
            MockResponse()
                .setResponseCode(400)
                .setBody("""{"error":{"code":"BAD_REQUEST","message":"Geçersiz parametre."}}"""),
        )
        val permFail = ListingsSyncRunner.execute(listingsRepository, attemptCount = 0)
        assertEquals(ListenableWorker.Result.failure(), permFail)

        // 4) Geçici ağ hatasında attemptCount < 3 -> retry(), attemptCount == 3 -> failure()
        server.shutdown()
        assertEquals(
            ListenableWorker.Result.retry(),
            ListingsSyncRunner.execute(listingsRepository, attemptCount = 0),
        )
        assertEquals(
            ListenableWorker.Result.retry(),
            ListingsSyncRunner.execute(listingsRepository, attemptCount = 2),
        )
        assertEquals(
            ListenableWorker.Result.failure(),
            ListingsSyncRunner.execute(listingsRepository, attemptCount = ListingsSyncRunner.MAX_RETRIES),
        )
    }
}
