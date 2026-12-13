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
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import java.util.concurrent.TimeUnit

@OptIn(ExperimentalCoroutinesApi::class)
class DiscoverInstitutionViewModelTest {

    @get:Rule
    val mainDispatcherRule = MainDispatcherRule()

    private lateinit var server: MockWebServer
    private lateinit var listingDao: FakeListingDao
    private lateinit var viewModel: DiscoverViewModel

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
        val tokenStore = InMemoryTokenStore()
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
    fun defaultInstitutionsModeLoadsPaginatesAndSwitchesToAllListings() = runBlocking {
        assertEquals(DiscoverViewMode.INSTITUTIONS, viewModel.uiState.value.viewMode)

        // Sayfa 1: Kurumlar
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "items": [
                    {
                      "institution": "Sağlık Bakanlığı",
                      "listing_count": 2,
                      "position_count": 5,
                      "provinces": ["TÜRKİYE GENELİ", "Ankara"],
                      "province_count": 2,
                      "is_nationwide": true,
                      "kpss_codes": ["P94", "NONE"],
                      "min_score_numeric": 65.0,
                      "days_remaining": 3,
                      "verified_all": true
                    }
                  ],
                  "total": 2,
                  "page": 1,
                  "limit": 30,
                  "pages": 2,
                  "has_next": true,
                  "server_time_utc": "2026-12-13T10:00:00Z"
                }
                """.trimIndent(),
            ),
        )
        // Sayfa 2: Kurumlar
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "items": [
                    {
                      "institution": "Adalet Bakanlığı",
                      "listing_count": 1,
                      "position_count": 2,
                      "provinces": ["İzmir"],
                      "province_count": 1,
                      "is_nationwide": false,
                      "kpss_codes": ["P94"],
                      "min_score_numeric": 70.0,
                      "days_remaining": 10,
                      "verified_all": true
                    }
                  ],
                  "total": 2,
                  "page": 2,
                  "limit": 30,
                  "pages": 2,
                  "has_next": false,
                  "server_time_utc": "2026-12-13T10:01:00Z"
                }
                """.trimIndent(),
            ),
        )
        // Tüm İlanlar moduna geçiş yanıtı
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "items": [
                    {
                      "id": 55,
                      "uid": "u-55",
                      "source": "kariyer_kapisi",
                      "institution": "Sağlık Bakanlığı",
                      "title": "Büro Personeli Alımı",
                      "status": "aktif",
                      "eligibility": "eligible",
                      "verified": true,
                      "official_url": "https://kariyerkapisi.cbiko.gov.tr/55"
                    }
                  ],
                  "total": 1,
                  "page": 1,
                  "limit": 30,
                  "pages": 1,
                  "has_next": false,
                  "server_time_utc": "2026-12-13T10:02:00Z"
                }
                """.trimIndent(),
            ),
        )

        viewModel.loadInstitutions()
        val req1 = server.takeRequest(5, TimeUnit.SECONDS)
        assertTrue(req1!!.path!!.startsWith("/api/v1/institutions"))
        awaitUntil { viewModel.uiState.value.institutions.size == 1 && viewModel.uiState.value.institutionHasNext }

        viewModel.loadNextPage()
        val req2 = server.takeRequest(5, TimeUnit.SECONDS)
        assertTrue(req2!!.path!!.contains("page=2"))
        awaitUntil { viewModel.uiState.value.institutions.size == 2 && !viewModel.uiState.value.institutionHasNext }
        assertEquals(listOf("Sağlık Bakanlığı", "Adalet Bakanlığı"), viewModel.uiState.value.institutions.map { it.institution })

        viewModel.selectViewMode(DiscoverViewMode.ALL_LISTINGS)
        val req3 = server.takeRequest(5, TimeUnit.SECONDS)
        assertTrue(req3!!.path!!.startsWith("/api/v1/listings"))
        awaitUntil { viewModel.uiState.value.listings.size == 1 && !viewModel.uiState.value.isLoading }
        assertEquals(DiscoverViewMode.ALL_LISTINGS, viewModel.uiState.value.viewMode)
        assertFalse(viewModel.uiState.value.isOfflineFallback)
    }

    @Test
    fun offlineModeGroupsCachedListingsIntoInstitutions() = runBlocking {
        listingDao.upsertAll(
            listOf(
                ListingEntity(
                    id = 1,
                    uid = "o1",
                    source = "kariyer_kapisi",
                    institution = "DSİ Genel Müdürlüğü",
                    title = "Teknisyen Alımı",
                    provincesJson = """["Konya"]""",
                    kpssCodesJson = """["NONE"]""",
                    kpssRequired = "no",
                    status = "aktif",
                    eligibility = "eligible",
                ),
            ),
        )
        server.shutdown()

        viewModel.loadInstitutions()
        awaitUntil { viewModel.uiState.value.isOfflineFallback && viewModel.uiState.value.institutions.size == 1 }

        assertEquals("DSİ Genel Müdürlüğü", viewModel.uiState.value.institutions.first().institution)
        assertTrue(viewModel.uiState.value.offlineBannerMessage.orEmpty().contains("Çevrimdışı"))
    }
}
