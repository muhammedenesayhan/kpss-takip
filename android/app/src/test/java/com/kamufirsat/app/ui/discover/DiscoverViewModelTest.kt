package com.kamufirsat.app.ui.discover

import com.kamufirsat.app.core.network.NetworkFactory
import com.kamufirsat.app.core.security.SessionEventBus
import com.kamufirsat.app.data.local.entity.ListingEntity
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
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import java.time.LocalDate
import java.time.ZoneId
import java.util.concurrent.TimeUnit

@OptIn(ExperimentalCoroutinesApi::class)
class DiscoverViewModelTest {

    @get:Rule
    val mainDispatcherRule = MainDispatcherRule()

    private lateinit var server: MockWebServer
    private lateinit var tokenStore: InMemoryTokenStore
    private lateinit var listingDao: FakeListingDao
    private lateinit var viewModel: DiscoverViewModel

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
        tokenStore = InMemoryTokenStore()
        listingDao = FakeListingDao()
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
        val listingsRepo = ListingsRepository(bundle.listingsApi, listingDao, syncDao, bundle.json)
        val authRepo = AuthRepository(
            bundle.authApi,
            bundle.userApi,
            tokenStore,
            eventBus,
            bookmarkDao,
            prefDao,
            notifDao,
            listingDao,
        )
        val userDataRepo = UserDataRepository(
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
        viewModel = DiscoverViewModel(
            listingsRepository = listingsRepo,
            userDataRepository = userDataRepo,
            authRepository = authRepo,
            searchDebounceMs = 0L,
            autoLoad = false,
            initialViewMode = DiscoverViewMode.ALL_LISTINGS,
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
    fun categorySearchAndAdvancedFiltersDispatchExpectedQueryParams() = runBlocking {
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "items": [
                        {
                          "id": 101,
                          "uid": "uid-101",
                          "source": "iskur",
                          "institution": "DSİ Genel Müdürlüğü",
                          "title": "KPSS Şartsız Sürekli İşçi Alımı",
                          "locations": "Ankara",
                          "provinces": ["Ankara"],
                          "kpss_codes": ["NONE"],
                          "kpss_required": "no",
                          "status": "aktif",
                          "eligibility": "eligible",
                          "verified": true,
                          "official_url": "https://esube.iskur.gov.tr/ilan/101"
                        }
                      ],
                      "total": 1,
                      "page": 1,
                      "limit": 30,
                      "pages": 1,
                      "has_next": false,
                      "server_time_utc": "2026-12-10T09:00:00Z"
                    }
                    """.trimIndent(),
                ),
        )
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "items": [],
                      "total": 0,
                      "page": 1,
                      "limit": 30,
                      "pages": 0,
                      "has_next": false,
                      "server_time_utc": "2026-12-10T09:05:00Z"
                    }
                    """.trimIndent(),
                ),
        )

        viewModel.selectTab(DiscoverCategoryTab.NO_KPSS)
        val firstReq = server.takeRequest(5, TimeUnit.SECONDS)
        assertNotNull(firstReq)
        assertTrue(firstReq!!.path!!.contains("tab=nokpss"))
        awaitUntil { viewModel.uiState.value.listings.size == 1 && !viewModel.uiState.value.isLoading }

        assertEquals("DSİ Genel Müdürlüğü", viewModel.uiState.value.listings.first().institution)
        assertFalse(viewModel.uiState.value.isOfflineFallback)

        viewModel.applyAdvancedFilters(
            city = "Ankara",
            includeNationwide = true,
            institution = "Sağlık",
            kpssType = "P94",
            maxMinScore = 70.0,
            includeSpecial = false,
            sort = "newest",
        )
        val secondReq = server.takeRequest(5, TimeUnit.SECONDS)
        assertNotNull(secondReq)
        val path = secondReq!!.path!!
        assertTrue(path.contains("city=Ankara"))
        assertTrue(path.contains("kpss_type=P94"))
        assertTrue(path.contains("max_min_score=70.0"))
        assertTrue(path.contains("include_special=false"))
        assertTrue(path.contains("sort=newest"))
        awaitUntil { viewModel.uiState.value.listings.isEmpty() && !viewModel.uiState.value.isLoading }
        assertEquals(6, viewModel.uiState.value.activeAdvancedFilterCount)
    }

    @Test
    fun offlineModeFallsBackToRoomCacheWithoutCrashing() = runBlocking {
        val today = LocalDate.now(ZoneId.of("Europe/Istanbul"))
        listingDao.upsertAll(
            listOf(
                ListingEntity(
                    id = 1,
                    uid = "u1",
                    source = "kariyer_kapisi",
                    institution = "Adalet Bakanlığı",
                    title = "Zabıt Katibi Alımı",
                    locations = "Ankara",
                    provincesJson = """["Ankara"]""",
                    kpssCodesJson = """["P94"]""",
                    minScoreNumeric = 70.0,
                    status = "aktif",
                    eligibility = "eligible",
                    endDate = today.plusDays(10).toString(),
                ),
                ListingEntity(
                    id = 2,
                    uid = "u2",
                    source = "iskur",
                    institution = "Belediye Başkanlığı",
                    title = "Temizlik İşçisi Alımı",
                    locations = "İzmir",
                    provincesJson = """["İzmir"]""",
                    kpssCodesJson = """["NONE"]""",
                    kpssRequired = "no",
                    status = "aktif",
                    eligibility = "eligible",
                    endDate = today.plusDays(2).toString(),
                ),
            ),
        )
        awaitUntil { viewModel.uiState.value.listings.size == 2 }

        // Sunucuyu kapatarak ağ hatası simüle et
        server.shutdown()

        viewModel.selectTab(DiscoverCategoryTab.NO_KPSS)
        awaitUntil { viewModel.uiState.value.isOfflineFallback }

        val state = viewModel.uiState.value
        assertTrue(state.isOfflineFallback)
        assertNotNull(state.offlineBannerMessage)
        assertEquals(1, state.listings.size)
        assertEquals(2, state.listings.first().id)
        assertEquals("Temizlik İşçisi Alımı", state.listings.first().title)
    }

    @Test
    fun server503ErrorSurfacesTurkishErrorMessage() = runBlocking {
        server.enqueue(
            MockResponse()
                .setResponseCode(503)
                .setBody("""{"error":{"code":"DATABASE_UNAVAILABLE","message":"Veritabanı erişilemiyor."}}"""),
        )

        viewModel.loadListings()
        awaitUntil { !viewModel.uiState.value.isLoading && viewModel.uiState.value.errorMessage != null }

        val state = viewModel.uiState.value
        assertFalse(state.isLoading)
        assertNotNull(state.errorMessage)
        assertTrue(state.errorMessage!!.contains("Sunucu"))
    }

    @Test
    fun bookmarkClickWhileLoggedOutEmitsRequireLoginEvent() = runBlocking {
        val events = mutableListOf<DiscoverUiEvent>()
        val collectJob = launch(Dispatchers.Unconfined) {
            viewModel.events.collect { events.add(it) }
        }
        val sample = ListingEntity(
            id = 55,
            uid = "u55",
            source = "osym",
            institution = "ÖSYM",
            title = "KPSS Ortaöğretim Tercih Kılavuzu",
            status = "aktif",
            eligibility = "eligible",
        )

        viewModel.toggleBookmark(sample)
        awaitUntil { events.any { it is DiscoverUiEvent.RequireLogin } }

        assertTrue(events.any { it is DiscoverUiEvent.RequireLogin })
        collectJob.cancel()
    }
}
