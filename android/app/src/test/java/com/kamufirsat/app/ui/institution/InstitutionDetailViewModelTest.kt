package com.kamufirsat.app.ui.institution

import com.kamufirsat.app.core.network.NetworkFactory
import com.kamufirsat.app.core.security.SessionEventBus
import com.kamufirsat.app.data.local.entity.ListingEntity
import com.kamufirsat.app.data.repository.ListingsRepository
import com.kamufirsat.app.testutil.FakeListingDao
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
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import java.util.concurrent.TimeUnit

@OptIn(ExperimentalCoroutinesApi::class)
class InstitutionDetailViewModelTest {

    @get:Rule
    val mainDispatcherRule = MainDispatcherRule()

    private lateinit var server: MockWebServer
    private lateinit var listingDao: FakeListingDao
    private lateinit var listingsRepo: ListingsRepository

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
        listingDao = FakeListingDao()
        val syncDao = FakeSyncMetadataDao()
        val bundle = NetworkFactory.create(
            baseUrl = server.url("/").toString(),
            tokenStore = InMemoryTokenStore(),
            sessionEventBus = SessionEventBus(),
            isDebug = false,
        )
        listingsRepo = ListingsRepository(bundle.listingsApi, listingDao, syncDao, bundle.json)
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
    fun loadsPositionsAndProvincesSeparatelyAndFiltersPositionsOnProvinceSelection() = runBlocking {
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "summary": {
                    "institution": "Sağlık Bakanlığı",
                    "listing_count": 2,
                    "position_count": 2,
                    "total_quota_summary": "35 kişi",
                    "provinces": ["Ankara", "İstanbul"],
                    "province_count": 2,
                    "is_nationwide": false,
                    "kpss_codes": ["P94"],
                    "min_score_numeric": 65.0,
                    "days_remaining": 4,
                    "verified_all": true
                  },
                  "positions": [
                    {
                      "listing_id": 10,
                      "position_title": "Büro Personeli",
                      "listing_title": "Ankara Personel Alımı",
                      "quota": "15",
                      "kpss_type": "KPSS P94",
                      "kpss_codes": ["P94"],
                      "min_score": "65",
                      "provinces": ["Ankara"],
                      "status": "aktif",
                      "days_remaining": 4,
                      "verified": true,
                      "official_url": "https://kariyerkapisi.cbiko.gov.tr/10"
                    },
                    {
                      "listing_id": 11,
                      "position_title": "Destek Personeli",
                      "listing_title": "İstanbul Personel Alımı",
                      "quota": "20",
                      "kpss_type": "KPSS P94",
                      "kpss_codes": ["P94"],
                      "min_score": "60",
                      "provinces": ["İstanbul"],
                      "status": "aktif",
                      "days_remaining": 8,
                      "verified": true,
                      "official_url": "https://kariyerkapisi.cbiko.gov.tr/11"
                    }
                  ],
                  "provinces": [
                    {"province": "Ankara", "listing_count": 1, "position_count": 1, "is_nationwide": false},
                    {"province": "İstanbul", "listing_count": 1, "position_count": 1, "is_nationwide": false}
                  ],
                  "listings": [],
                  "server_time_utc": "2026-12-13T11:00:00Z"
                }
                """.trimIndent(),
            ),
        )

        val vm = InstitutionDetailViewModel(
            institutionName = "Sağlık Bakanlığı",
            tabFilter = "active",
            listingsRepository = listingsRepo,
            autoLoad = false,
        )
        vm.load()

        val req = server.takeRequest(5, TimeUnit.SECONDS)
        assertTrue(req!!.path!!.startsWith("/api/v1/institutions/detail"))
        awaitUntil { vm.uiState.value.detail != null && !vm.uiState.value.isLoading }

        val state = vm.uiState.value
        assertEquals(2, state.detail!!.positions.size)
        assertEquals(2, state.detail!!.provinces.size)
        assertEquals(InstitutionDetailTab.POSITIONS, state.selectedTab)

        // İller sekmesine geç, ardından Ankara'yı seç -> otomatik Pozisyonlar sekmesine dönüp süzmeli
        vm.selectTab(InstitutionDetailTab.PROVINCES)
        assertEquals(InstitutionDetailTab.PROVINCES, vm.uiState.value.selectedTab)

        vm.selectProvinceFilter("Ankara")
        assertEquals(InstitutionDetailTab.POSITIONS, vm.uiState.value.selectedTab)
        assertEquals("Ankara", vm.uiState.value.selectedProvince)
        assertEquals(1, vm.uiState.value.filteredPositions.size)
        assertEquals("Büro Personeli", vm.uiState.value.filteredPositions.first().positionTitle)

        // İl filtresini temizle -> tüm 2 pozisyon geri dönmeli
        vm.clearProvinceFilter()
        assertNull(vm.uiState.value.selectedProvince)
        assertEquals(2, vm.uiState.value.filteredPositions.size)
    }

    @Test
    fun fallsBackToOfflineRoomCacheWhenNetworkUnavailable() = runBlocking {
        listingDao.upsertAll(
            listOf(
                ListingEntity(
                    id = 77,
                    uid = "offline-77",
                    source = "kariyer_kapisi",
                    institution = "Adalet Bakanlığı",
                    title = "Zabıt Katibi Alımı",
                    positionSummary = "Zabıt Katibi",
                    provincesJson = """["Bursa"]""",
                    kpssCodesJson = """["P94"]""",
                    status = "aktif",
                    eligibility = "eligible",
                ),
            ),
        )
        server.shutdown()

        val vm = InstitutionDetailViewModel(
            institutionName = "Adalet Bakanlığı",
            tabFilter = "active",
            listingsRepository = listingsRepo,
            autoLoad = false,
        )
        vm.load()

        awaitUntil { vm.uiState.value.isOfflineFallback && vm.uiState.value.detail != null }
        assertEquals(1, vm.uiState.value.detail!!.positions.size)
        assertEquals("Zabıt Katibi", vm.uiState.value.detail!!.positions.first().positionTitle)
        assertEquals(listOf("Bursa"), vm.uiState.value.detail!!.provinces.map { it.province })
    }
}
