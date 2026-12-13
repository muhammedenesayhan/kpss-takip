package com.kamufirsat.app.ui.discover

import com.kamufirsat.app.core.network.NetworkFactory
import com.kamufirsat.app.core.security.SessionEventBus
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
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import java.util.concurrent.TimeUnit

@OptIn(ExperimentalCoroutinesApi::class)
class DiscoverPaginationTest {

    @get:Rule
    val mainDispatcherRule = MainDispatcherRule()

    private lateinit var server: MockWebServer
    private lateinit var viewModel: DiscoverViewModel

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
        val tokenStore = InMemoryTokenStore()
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

    private fun listingJson(id: Int, title: String) = """
        {
          "id": $id,
          "uid": "uid-$id",
          "source": "kariyer_kapisi",
          "institution": "Sağlık Bakanlığı",
          "title": "$title",
          "status": "aktif",
          "eligibility": "eligible",
          "verified": true,
          "official_url": "https://kariyerkapisi.cbiko.gov.tr/ilan/$id"
        }
    """.trimIndent()

    @Test
    fun loadNextPageAppendsDistinctItemsStopsWhenHasNextFalseAndResetsOnFilterChange() = runBlocking {
        // Sayfa 1 (has_next = true)
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "items": [${listingJson(1, "İlan 1")}, ${listingJson(2, "İlan 2")}],
                      "total": 3,
                      "page": 1,
                      "limit": 30,
                      "pages": 2,
                      "has_next": true,
                      "server_time_utc": "2026-12-13T09:00:00Z"
                    }
                    """.trimIndent(),
                ),
        )
        // Sayfa 2 (mükerrer id=2 + yeni id=3, has_next = false)
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "items": [${listingJson(2, "İlan 2")}, ${listingJson(3, "İlan 3")}],
                      "total": 3,
                      "page": 2,
                      "limit": 30,
                      "pages": 2,
                      "has_next": false,
                      "server_time_utc": "2026-12-13T09:01:00Z"
                    }
                    """.trimIndent(),
                ),
        )
        // Sekme değişiminde tekrar page=1 dönmeli
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "items": [${listingJson(10, "KPSS Şartsız İlan")}],
                      "total": 1,
                      "page": 1,
                      "limit": 30,
                      "pages": 1,
                      "has_next": false,
                      "server_time_utc": "2026-12-13T09:02:00Z"
                    }
                    """.trimIndent(),
                ),
        )

        viewModel.loadListings()
        val req1 = server.takeRequest(5, TimeUnit.SECONDS)
        assertNotNull(req1)
        assertTrue(req1!!.path!!.contains("page=1"))
        awaitUntil { viewModel.uiState.value.listings.size == 2 && viewModel.uiState.value.hasNext }

        viewModel.loadNextPage()
        val req2 = server.takeRequest(5, TimeUnit.SECONDS)
        assertNotNull(req2)
        assertTrue(req2!!.path!!.contains("page=2"))
        awaitUntil { viewModel.uiState.value.listings.size == 3 && !viewModel.uiState.value.isLoadingMore }

        assertEquals(listOf(1, 2, 3), viewModel.uiState.value.listings.map { it.id })
        assertEquals(2, viewModel.uiState.value.currentPage)
        assertFalse(viewModel.uiState.value.hasNext)

        // hasNext == false iken tekrar loadNextPage çağrısı yeni HTTP isteği ATMAZ
        val countBeforeExtra = server.requestCount
        viewModel.loadNextPage()
        delay(50L)
        assertEquals(countBeforeExtra, server.requestCount)

        // Sekme değişiminde page=1 sıfırlanır
        viewModel.selectTab(DiscoverCategoryTab.NO_KPSS)
        val req3 = server.takeRequest(5, TimeUnit.SECONDS)
        assertNotNull(req3)
        assertTrue(req3!!.path!!.contains("page=1"))
        assertTrue(req3.path!!.contains("tab=nokpss"))
        awaitUntil { viewModel.uiState.value.listings.size == 1 && viewModel.uiState.value.currentPage == 1 }
    }

    @Test
    fun page2FailurePreservesPage1ItemsAndExposesRetryError() = runBlocking {
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "items": [${listingJson(1, "İlan 1")}, ${listingJson(2, "İlan 2")}],
                      "total": 4,
                      "page": 1,
                      "limit": 30,
                      "pages": 2,
                      "has_next": true,
                      "server_time_utc": "2026-12-13T09:00:00Z"
                    }
                    """.trimIndent(),
                ),
        )
        server.enqueue(
            MockResponse()
                .setResponseCode(503)
                .setBody("""{"error":{"code":"DATABASE_UNAVAILABLE","message":"Geçici hata."}}"""),
        )

        viewModel.loadListings()
        assertNotNull(server.takeRequest(5, TimeUnit.SECONDS))
        awaitUntil { viewModel.uiState.value.listings.size == 2 && viewModel.uiState.value.hasNext }

        viewModel.loadNextPage()
        assertNotNull(server.takeRequest(5, TimeUnit.SECONDS))
        awaitUntil { !viewModel.uiState.value.isLoadingMore && viewModel.uiState.value.loadMoreErrorMessage != null }

        // Sayfa 1 ilanları SİLİNMEMELİ!
        assertEquals(listOf(1, 2), viewModel.uiState.value.listings.map { it.id })
        assertEquals(1, viewModel.uiState.value.currentPage)
        assertTrue(viewModel.uiState.value.hasNext)
        assertNull(viewModel.uiState.value.errorMessage)
        assertNotNull(viewModel.uiState.value.loadMoreErrorMessage)
    }
}
