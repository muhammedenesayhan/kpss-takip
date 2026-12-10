package com.kamufirsat.app.ui.auth

import com.kamufirsat.app.core.network.NetworkFactory
import com.kamufirsat.app.core.security.SessionEvent
import com.kamufirsat.app.core.security.SessionEventBus
import com.kamufirsat.app.core.security.StoredSession
import com.kamufirsat.app.data.local.entity.BookmarkEntity
import com.kamufirsat.app.data.local.entity.NotificationEntity
import com.kamufirsat.app.data.local.entity.PreferenceEntity
import com.kamufirsat.app.data.repository.AuthRepository
import com.kamufirsat.app.data.repository.ListingsRepository
import com.kamufirsat.app.data.repository.UserDataRepository
import com.kamufirsat.app.testutil.FakeBookmarkDao
import com.kamufirsat.app.testutil.FakeListingDao
import com.kamufirsat.app.testutil.FakeNotificationDao
import com.kamufirsat.app.testutil.FakePreferenceDao
import com.kamufirsat.app.testutil.FakeSyncMetadataDao
import com.kamufirsat.app.testutil.InMemoryTokenStore
import com.kamufirsat.app.testutil.MainDispatcherRule
import com.kamufirsat.app.ui.settings.SettingsUiEvent
import com.kamufirsat.app.ui.settings.SettingsViewModel
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import java.util.concurrent.TimeUnit

@OptIn(ExperimentalCoroutinesApi::class)
class AuthAndSettingsViewModelTest {

    @get:Rule
    val mainDispatcherRule = MainDispatcherRule()

    private lateinit var server: MockWebServer
    private lateinit var tokenStore: InMemoryTokenStore
    private lateinit var sessionEventBus: SessionEventBus
    private lateinit var bookmarkDao: FakeBookmarkDao
    private lateinit var preferenceDao: FakePreferenceDao
    private lateinit var notificationDao: FakeNotificationDao
    private lateinit var listingDao: FakeListingDao
    private lateinit var authRepository: AuthRepository
    private lateinit var userDataRepository: UserDataRepository
    private lateinit var listingsRepository: ListingsRepository

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
        tokenStore = InMemoryTokenStore()
        sessionEventBus = SessionEventBus()
        bookmarkDao = FakeBookmarkDao()
        preferenceDao = FakePreferenceDao()
        notificationDao = FakeNotificationDao()
        listingDao = FakeListingDao()

        val bundle = NetworkFactory.create(
            baseUrl = server.url("/").toString(),
            tokenStore = tokenStore,
            sessionEventBus = sessionEventBus,
            isDebug = false,
        )
        authRepository = AuthRepository(
            bundle.authApi,
            bundle.userApi,
            tokenStore,
            sessionEventBus,
            bookmarkDao,
            preferenceDao,
            notificationDao,
            listingDao,
        )
        userDataRepository = UserDataRepository(
            bundle.bookmarksApi,
            bundle.preferencesApi,
            bundle.devicesApi,
            bundle.notificationsApi,
            bookmarkDao,
            preferenceDao,
            notificationDao,
            listingDao,
            tokenStore,
            bundle.json,
        )
        listingsRepository = ListingsRepository(
            bundle.listingsApi,
            listingDao,
            FakeSyncMetadataDao(),
            bundle.json,
        )
    }

    @After
    fun tearDown() {
        server.shutdown()
    }

    private suspend fun awaitUntil(timeoutMs: Long = 5_000L, predicate: () -> Boolean) {
        val deadline = System.currentTimeMillis() + timeoutMs
        while (!predicate() && System.currentTimeMillis() < deadline) {
            delay(15L)
        }
        assertTrue("Beklenen durum ${timeoutMs}ms içinde oluşmadı", predicate())
    }

    @Test
    fun clientSideStrongPasswordValidationBlocksWeakRegisterWithoutNetworkCall() = runBlocking {
        val vm = AuthViewModel(authRepository)
        vm.setMode(AuthMode.REGISTER)
        vm.onFullNameChanged("Ahmet Yılmaz")
        vm.onEmailChanged("ahmet@example.com")

        // Zayıf parolalar sunucuya istek atmadan istemcide reddedilmeli
        for (weak in listOf("kisa1A", "hepsikucuk12", "HEPSIBUYUK12", "RakamYokAbc")) {
            vm.onPasswordChanged(weak)
            vm.submitRegister()
            assertFalse("Zayıf parola geçmemeli: $weak", vm.uiState.value.passwordValidation.isValid)
            assertNotNull(vm.uiState.value.errorMessage)
        }
        assertEquals(0, server.requestCount)

        // Güçlü parola ile başarılı kayıt
        server.enqueue(
            MockResponse()
                .setResponseCode(201)
                .setBody(
                    """
                    {
                      "message": "Kayıt başarılı.",
                      "user": {
                        "id": "usr-1",
                        "email": "ahmet@example.com",
                        "full_name": "Ahmet Yılmaz",
                        "role": "user",
                        "created_at": "2026-12-10T09:00:00Z",
                        "updated_at": "2026-12-10T09:00:00Z"
                      }
                    }
                    """.trimIndent(),
                ),
        )
        vm.onPasswordChanged("GucluParola123")
        assertTrue(vm.uiState.value.passwordValidation.isValid)
        vm.submitRegister()

        val req = server.takeRequest(5, TimeUnit.SECONDS)
        assertNotNull(req)
        assertEquals("/api/v1/auth/register", req!!.path)
        awaitUntil { !vm.uiState.value.isSubmitting && vm.uiState.value.mode == AuthMode.LOGIN }

        assertEquals(1, server.requestCount)
        assertEquals(AuthMode.LOGIN, vm.uiState.value.mode)
        assertNotNull(vm.uiState.value.infoMessage)
    }

    @Test
    fun loginHandles429RetryAfterAndThenSucceeds() = runBlocking {
        val vm = AuthViewModel(authRepository)
        vm.onEmailChanged("aday@example.com")
        vm.onPasswordChanged("GucluParola123")

        // 1) 429 Too Many Requests + Retry-After
        server.enqueue(
            MockResponse()
                .setResponseCode(429)
                .addHeader("Retry-After", "45")
                .setBody("""{"error":{"code":"RATE_LIMIT_EXCEEDED","message":"Çok fazla deneme yapıldı."}}"""),
        )
        vm.submitLogin()
        val req429 = server.takeRequest(5, TimeUnit.SECONDS)
        assertNotNull(req429)
        awaitUntil { !vm.uiState.value.isSubmitting && vm.uiState.value.errorMessage != null }

        assertEquals(45L, vm.uiState.value.retryAfterSeconds)
        assertTrue(vm.uiState.value.errorMessage!!.contains("45"))
        assertNull(tokenStore.getSession())

        // 2) Başarılı giriş
        val events = mutableListOf<AuthUiEvent>()
        val collectJob = launch(Dispatchers.Unconfined) { vm.events.collect { events.add(it) } }
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "token_type": "Bearer",
                      "access_token": "jwt-access-ok",
                      "refresh_token": "jwt-refresh-ok",
                      "access_token_expires_in": 900,
                      "access_expires_at": "2026-12-10T09:15:00Z",
                      "refresh_expires_at": "2026-12-24T09:00:00Z",
                      "user": {
                        "id": "usr-2",
                        "email": "aday@example.com",
                        "full_name": "Ayşe Kaya",
                        "role": "user",
                        "created_at": "2026-12-10T09:00:00Z",
                        "updated_at": "2026-12-10T09:00:00Z"
                      }
                    }
                    """.trimIndent(),
                ),
        )
        vm.submitLogin()
        val req200 = server.takeRequest(5, TimeUnit.SECONDS)
        assertNotNull(req200)
        awaitUntil { events.any { it is AuthUiEvent.Authenticated } }

        assertEquals("jwt-access-ok", tokenStore.getAccessToken())
        assertTrue(authRepository.isLoggedIn())
        assertTrue(events.any { it is AuthUiEvent.Authenticated })
        collectJob.cancel()
    }

    @Test
    fun kvkkDeleteDevicesPreservesSessionWhileDeleteAccountClearsAllLocalDataAndLogsOut() = runBlocking {
        tokenStore.saveSession(
            StoredSession(
                accessToken = "active-jwt-access",
                refreshToken = "active-jwt-refresh",
                userId = "usr-kvkk",
                userRole = "user",
            ),
        )
        authRepository.refreshAuthState()
        bookmarkDao.upsert(BookmarkEntity(listingId = 77, note = "Önemli ilan"))
        preferenceDao.upsert(PreferenceEntity(citiesJson = """["Ankara"]"""))
        notificationDao.upsertAll(
            listOf(
                NotificationEntity(
                    id = "notif-1",
                    listingId = 77,
                    eventType = "new_listing",
                    title = "Yeni İlan",
                    body = "Ankara alımı",
                    claimedAt = "2026-12-10T09:00:00Z",
                ),
            ),
        )

        val settingsVm = SettingsViewModel(
            authRepository = authRepository,
            userDataRepository = userDataRepository,
            listingsRepository = listingsRepository,
            autoLoad = false,
        )

        // 1) DELETE /api/v1/devices/me -> Bildirimler silinir ama oturum + favori + tercihler KORUNUR!
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "deleted_devices": 1,
                      "deleted_deliveries": 1,
                      "account_preserved": true,
                      "message": "Cihaz ve bildirim verileri silindi."
                    }
                    """.trimIndent(),
                ),
        )
        settingsVm.deleteMyDevices()

        val deleteDevicesReq = server.takeRequest(5, TimeUnit.SECONDS)
        assertNotNull(deleteDevicesReq)
        assertEquals("DELETE", deleteDevicesReq!!.method)
        assertTrue(deleteDevicesReq.path!!.startsWith("/api/v1/devices/me"))
        awaitUntil { !settingsVm.uiState.value.isSaving && settingsVm.uiState.value.statusMessage != null }

        assertTrue("Oturum korunmalı", settingsVm.uiState.value.isLoggedIn)
        assertNotNull("TokenStore silinmemeli", tokenStore.getSession())
        assertEquals(1, bookmarkDao.observeAll().first().size)
        assertNotNull(preferenceDao.get())
        assertTrue("Bildirim geçmişi temizlenmeli", notificationDao.observeAll().first().isEmpty())

        // 2) DELETE /api/v1/users/me -> Kalıcı hesap silme: TokenStore + tüm Room kullanıcı tabloları temizlenir + çıkış!
        val settingsEvents = mutableListOf<SettingsUiEvent>()
        val sessionEvents = mutableListOf<SessionEvent>()
        val j1 = launch(Dispatchers.Unconfined) { settingsVm.events.collect { settingsEvents.add(it) } }
        val j2 = launch(Dispatchers.Unconfined) { sessionEventBus.events.collect { sessionEvents.add(it) } }

        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody("""{"deleted":true,"message":"Hesabınız kalıcı olarak silindi."}"""),
        )
        settingsVm.deleteAccountPermanently("GucluParola123")

        val deleteAccountReq = server.takeRequest(5, TimeUnit.SECONDS)
        assertNotNull(deleteAccountReq)
        assertEquals("DELETE", deleteAccountReq!!.method)
        assertEquals("/api/v1/users/me", deleteAccountReq.path)
        assertTrue(deleteAccountReq.body.readUtf8().contains("GucluParola123"))
        awaitUntil { !settingsVm.uiState.value.isLoggedIn && settingsEvents.any { it is SettingsUiEvent.AccountDeleted } }

        assertFalse(settingsVm.uiState.value.isLoggedIn)
        assertNull(tokenStore.getSession())
        assertTrue(bookmarkDao.observeAll().first().isEmpty())
        assertNull(preferenceDao.get())
        assertTrue(notificationDao.observeAll().first().isEmpty())
        assertTrue(settingsEvents.any { it is SettingsUiEvent.AccountDeleted })
        assertTrue(sessionEvents.any { it is SessionEvent.SessionExpired })

        j1.cancel()
        j2.cancel()
    }
}
