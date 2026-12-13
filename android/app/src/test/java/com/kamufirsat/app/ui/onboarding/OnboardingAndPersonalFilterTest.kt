package com.kamufirsat.app.ui.onboarding

import com.kamufirsat.app.core.network.NetworkFactory
import com.kamufirsat.app.core.preferences.InMemoryAppPreferencesStore
import com.kamufirsat.app.core.preferences.LocalUserProfile
import com.kamufirsat.app.core.preferences.ThemeMode
import com.kamufirsat.app.core.security.SessionEventBus
import com.kamufirsat.app.core.security.StoredSession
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
import com.kamufirsat.app.ui.discover.DiscoverUiEvent
import com.kamufirsat.app.ui.discover.DiscoverViewModel
import com.kamufirsat.app.ui.discover.DiscoverViewMode
import com.kamufirsat.app.ui.settings.SettingsViewModel
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.delay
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
class OnboardingAndPersonalFilterTest {

    @get:Rule
    val mainDispatcherRule = MainDispatcherRule()

    private lateinit var server: MockWebServer
    private lateinit var tokenStore: InMemoryTokenStore
    private lateinit var appPreferencesStore: InMemoryAppPreferencesStore
    private lateinit var listingsRepository: ListingsRepository
    private lateinit var authRepository: AuthRepository
    private lateinit var userDataRepository: UserDataRepository

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
        tokenStore = InMemoryTokenStore()
        appPreferencesStore = InMemoryAppPreferencesStore(
            initialThemeMode = ThemeMode.SYSTEM,
            initialOnboardingCompleted = false,
            initialProfile = LocalUserProfile(),
        )
        val listingDao = FakeListingDao()
        val syncDao = FakeSyncMetadataDao()
        val bookmarkDao = FakeBookmarkDao()
        val prefDao = FakePreferenceDao()
        val notifDao = FakeNotificationDao()
        val eventBus = SessionEventBus()

        val bundle = NetworkFactory.create(
            baseUrl = server.url("/").toString(),
            tokenStore = tokenStore,
            sessionEventBus = eventBus,
            isDebug = false,
        )
        listingsRepository = ListingsRepository(bundle.listingsApi, listingDao, syncDao, bundle.json)
        authRepository = AuthRepository(
            bundle.authApi,
            bundle.userApi,
            tokenStore,
            eventBus,
            bookmarkDao,
            prefDao,
            notifDao,
            listingDao,
        )
        userDataRepository = UserDataRepository(
            bundle.bookmarksApi,
            bundle.preferencesApi,
            bundle.devicesApi,
            bundle.notificationsApi,
            bookmarkDao,
            prefDao,
            notifDao,
            listingDao,
            tokenStore,
            bundle.json,
        )
    }

    @After
    fun tearDown() {
        try {
            server.shutdown()
        } catch (_: Exception) {
        }
    }

    private suspend fun awaitUntil(timeoutMs: Long = 5_000L, predicate: () -> Boolean) {
        val deadline = System.currentTimeMillis() + timeoutMs
        while (!predicate() && System.currentTimeMillis() < deadline) {
            delay(15L)
        }
        assertTrue("Beklenen durum ${timeoutMs}ms içinde oluşmadı", predicate())
    }

    @Test
    fun onboardingSavePersistsLocalProfileValidatesScoreAndCompletesEvenIfSyncFails() = runBlocking {
        val vm = OnboardingViewModel(
            appPreferencesStore = appPreferencesStore,
            authRepository = authRepository,
            userDataRepository = userDataRepository,
        )
        assertEquals(0, vm.uiState.value.step)

        vm.nextStep()
        assertEquals(1, vm.uiState.value.step)
        vm.previousStep()
        assertEquals(0, vm.uiState.value.step)
        vm.nextStep()

        // Geçersiz puan aralığı (> 100) yerel kaydı engellemeli ve hata göstermeli
        vm.updateKpssScoreInput("125")
        var doneCalled = false
        vm.saveAndFinish { doneCalled = true }
        assertNotNull(vm.uiState.value.errorMessage)
        assertFalse(doneCalled)
        assertFalse(appPreferencesStore.onboardingCompleted.value)

        // Geçerli değerlerle kaydetme (oturumsuz)
        vm.updateKpssType("P94")
        vm.updateKpssScoreInput("74,5")
        vm.updatePreferredCity("Ankara")
        vm.updateIncludeNationwide(false)
        vm.updateIncludeSpecial(false)
        vm.saveAndFinish { doneCalled = true }

        assertTrue(doneCalled)
        assertTrue(appPreferencesStore.onboardingCompleted.value)
        assertTrue(vm.uiState.value.isCompleted)
        val saved = appPreferencesStore.localProfile.value
        assertEquals("P94", saved.kpssType)
        assertEquals(74.5, saved.kpssScore!!, 0.001)
        assertEquals("Ankara", saved.preferredCity)
        assertFalse(saved.includeNationwide)
        assertFalse(saved.includeSpecial)
        assertTrue(saved.hasAnyPreference)

        // Oturum açıkken sunucu 503 dönse bile best-effort sync tamamlanmayı engellememeli
        tokenStore.saveSession(
            StoredSession(
                accessToken = "jwt-access",
                refreshToken = "jwt-refresh",
                userId = "usr-1",
                userRole = "user",
            ),
        )
        authRepository.refreshAuthState()
        server.enqueue(MockResponse().setResponseCode(503).setBody("""{"error":{"code":"ERR","message":"Bakımda"}}"""))

        val loggedInVm = OnboardingViewModel(
            appPreferencesStore = appPreferencesStore,
            authRepository = authRepository,
            userDataRepository = userDataRepository,
        )
        var syncedDone = false
        loggedInVm.saveAndFinish { syncedDone = true }
        val putReq = server.takeRequest(5, TimeUnit.SECONDS)
        assertNotNull(putReq)
        assertEquals("PUT", putReq!!.method)
        assertEquals("/api/v1/preferences", putReq.path)
        awaitUntil { syncedDone && !loggedInVm.uiState.value.isSaving }
        assertTrue(loggedInVm.uiState.value.isCompleted)
    }

    @Test
    fun onboardingSkipMarksCompletedWithoutCreatingProfile() {
        val vm = OnboardingViewModel(
            appPreferencesStore = appPreferencesStore,
            authRepository = authRepository,
            userDataRepository = userDataRepository,
        )
        var skippedDone = false
        vm.skipOnboarding { skippedDone = true }

        assertTrue(skippedDone)
        assertTrue(appPreferencesStore.onboardingCompleted.value)
        assertFalse(appPreferencesStore.localProfile.value.hasAnyPreference)
        assertTrue(vm.uiState.value.isCompleted)
    }

    @Test
    fun settingsViewModelThemeModeSwitchUpdatesStoreAndUiState() = runBlocking {
        val settingsVm = SettingsViewModel(
            authRepository = authRepository,
            userDataRepository = userDataRepository,
            listingsRepository = listingsRepository,
            autoLoad = false,
            appPreferencesStore = appPreferencesStore,
        )

        assertEquals(ThemeMode.SYSTEM, settingsVm.uiState.value.themeMode)

        settingsVm.setThemeMode(ThemeMode.DARK)
        awaitUntil { settingsVm.uiState.value.themeMode == ThemeMode.DARK }
        assertEquals(ThemeMode.DARK, appPreferencesStore.themeMode.value)

        settingsVm.setThemeMode(ThemeMode.LIGHT)
        awaitUntil { settingsVm.uiState.value.themeMode == ThemeMode.LIGHT }
        assertEquals(ThemeMode.LIGHT, appPreferencesStore.themeMode.value)

        settingsVm.setThemeMode(ThemeMode.SYSTEM)
        awaitUntil { settingsVm.uiState.value.themeMode == ThemeMode.SYSTEM }
        assertEquals(ThemeMode.SYSTEM, appPreferencesStore.themeMode.value)
    }

    @Test
    fun discoverPersonalizedFilterEmitsOnboardingWhenEmptyAndTogglesOnOffWhenProfileExists() = runBlocking {
        val discoverVm = DiscoverViewModel(
            listingsRepository = listingsRepository,
            userDataRepository = userDataRepository,
            authRepository = authRepository,
            searchDebounceMs = 0L,
            autoLoad = false,
            initialViewMode = DiscoverViewMode.ALL_LISTINGS,
            appPreferencesStore = appPreferencesStore,
        )

        val events = mutableListOf<DiscoverUiEvent>()
        val collectJob = launch(Dispatchers.Unconfined) {
            discoverVm.events.collect { events.add(it) }
        }

        // 1) Profil boşken "Bana Uygun" tıklandığında HTTP isteği atılmaz ve OpenOnboarding olayı yayınlanır
        assertFalse(discoverVm.uiState.value.hasPersonalProfile)
        assertFalse(discoverVm.uiState.value.isPersonalizedFilterActive)
        discoverVm.togglePersonalizedFilter()
        awaitUntil { events.any { it is DiscoverUiEvent.OpenOnboarding } }
        assertEquals(0, server.requestCount)
        assertFalse(discoverVm.uiState.value.isPersonalizedFilterActive)

        // 2) Yerel profil kaydedildiğinde hasPersonalProfile güncellenir ve togglePersonalizedFilter aktifleşir
        appPreferencesStore.saveLocalProfile(
            LocalUserProfile(
                kpssType = "P94",
                kpssScore = 72.0,
                preferredCity = "Ankara",
                includeNationwide = true,
                includeSpecial = false,
            ),
        )
        awaitUntil { discoverVm.uiState.value.hasPersonalProfile }

        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "items": [],
                  "total": 0,
                  "page": 1,
                  "limit": 30,
                  "pages": 0,
                  "has_next": false,
                  "server_time_utc": "2026-12-13T12:00:00Z"
                }
                """.trimIndent(),
            ),
        )
        discoverVm.togglePersonalizedFilter()
        val activeReq = server.takeRequest(5, TimeUnit.SECONDS)
        assertNotNull(activeReq)
        val activePath = activeReq!!.path!!
        assertTrue(activePath.contains("city=Ankara"))
        assertTrue(activePath.contains("kpss_type=P94"))
        assertTrue(activePath.contains("max_min_score=72.0"))
        assertTrue(activePath.contains("include_special=false"))
        awaitUntil { discoverVm.uiState.value.isPersonalizedFilterActive && !discoverVm.uiState.value.isLoading }

        // 3) Tekrar tıklandığında kişisel filtre kapanır ve parametreler sıfırlanır
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "items": [],
                  "total": 0,
                  "page": 1,
                  "limit": 30,
                  "pages": 0,
                  "has_next": false,
                  "server_time_utc": "2026-12-13T12:01:00Z"
                }
                """.trimIndent(),
            ),
        )
        discoverVm.togglePersonalizedFilter()
        val resetReq = server.takeRequest(5, TimeUnit.SECONDS)
        assertNotNull(resetReq)
        val resetPath = resetReq!!.path!!
        assertFalse(resetPath.contains("city="))
        assertFalse(resetPath.contains("kpss_type="))
        assertFalse(resetPath.contains("max_min_score="))
        assertTrue(resetPath.contains("include_special=true"))
        awaitUntil { !discoverVm.uiState.value.isPersonalizedFilterActive && !discoverVm.uiState.value.isLoading }

        assertNull(discoverVm.uiState.value.filter.city)
        assertNull(discoverVm.uiState.value.filter.kpssType)
        assertNull(discoverVm.uiState.value.filter.maxMinScore)
        assertTrue(discoverVm.uiState.value.filter.includeNationwide)
        assertTrue(discoverVm.uiState.value.filter.includeSpecial)

        collectJob.cancel()
    }
}
