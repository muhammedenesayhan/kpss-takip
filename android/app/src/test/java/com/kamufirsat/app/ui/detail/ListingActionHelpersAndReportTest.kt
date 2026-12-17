package com.kamufirsat.app.ui.detail

import com.kamufirsat.app.core.network.NetworkFactory
import com.kamufirsat.app.core.security.SessionEventBus
import com.kamufirsat.app.core.util.ListingActionHelpers
import com.kamufirsat.app.core.util.ListingReportReason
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
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import java.time.LocalDate
import java.time.ZoneOffset
import java.util.concurrent.TimeUnit

@OptIn(ExperimentalCoroutinesApi::class)
class ListingActionHelpersAndReportTest {

    @get:Rule
    val mainDispatcherRule = MainDispatcherRule()

    private lateinit var server: MockWebServer
    private lateinit var listingsRepository: ListingsRepository
    private lateinit var userDataRepository: UserDataRepository
    private lateinit var authRepository: AuthRepository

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
    fun buildShareTextIncludesVerifiedFieldsAndRejectsUnsafeUrls() {
        val safeListing = ListingEntity(
            id = 42,
            uid = "uid-42",
            source = "kariyer_kapisi",
            institution = "Sağlık Bakanlığı",
            title = "Sözleşmeli Destek Personeli Alımı",
            locations = "Ankara, İzmir",
            kpssCodesJson = """["P94"]""",
            minScore = "65+",
            endDate = "2026-12-31",
            officialUrl = "https://kariyerkapisi.cbiko.gov.tr/ilan/42",
        )
        val safeShare = ListingActionHelpers.buildShareText(safeListing)
        assertTrue(safeShare.contains("Sağlık Bakanlığı"))
        assertTrue(safeShare.contains("Sözleşmeli Destek Personeli Alımı"))
        assertTrue(safeShare.contains("Ankara, İzmir"))
        assertTrue(safeShare.contains("P94"))
        assertTrue(safeShare.contains("2026"))
        assertTrue(safeShare.contains("https://kariyerkapisi.cbiko.gov.tr/ilan/42"))

        // Güvenli olmayan javascript:/file: bağlantıları paylaşım metnine ASLA eklenmemeli
        val unsafeJsListing = safeListing.copy(officialUrl = "javascript:alert(1)")
        val unsafeJsShare = ListingActionHelpers.buildShareText(unsafeJsListing)
        assertFalse(unsafeJsShare.contains("javascript:"))
        assertFalse(unsafeJsShare.contains("Resmî İlan:"))

        val unsafeFileListing = safeListing.copy(officialUrl = "file:///etc/passwd")
        val unsafeFileShare = ListingActionHelpers.buildShareText(unsafeFileListing)
        assertFalse(unsafeFileShare.contains("file://"))
        assertFalse(unsafeFileShare.contains("Resmî İlan:"))
    }

    @Test
    fun parseDeadlineEpochMillisHandlesValidAndInvalidDates() {
        val expected = LocalDate.of(2026, 12, 31)
            .atStartOfDay(ZoneOffset.UTC)
            .toInstant()
            .toEpochMilli()

        assertEquals(expected, ListingActionHelpers.parseDeadlineEpochMillis("2026-12-31"))
        assertEquals(expected, ListingActionHelpers.parseDeadlineEpochMillis("2026-12-31T23:59:59Z"))
        assertNull(ListingActionHelpers.parseDeadlineEpochMillis(null))
        assertNull(ListingActionHelpers.parseDeadlineEpochMillis(""))
        assertNull(ListingActionHelpers.parseDeadlineEpochMillis("   "))
        assertNull(ListingActionHelpers.parseDeadlineEpochMillis("gecersiz-tarih"))
        assertNull(ListingActionHelpers.parseDeadlineEpochMillis("2026-99-99"))
    }

    @Test
    fun submitReportSucceedsOn201AndMarksReportSubmitted() = runBlocking {
        val vm = ListingDetailViewModel(
            listingId = 42,
            listingsRepository = listingsRepository,
            userDataRepository = userDataRepository,
            authRepository = authRepository,
            autoLoad = false,
        )
        val events = mutableListOf<ListingDetailEvent>()
        val collectJob = launch(Dispatchers.Unconfined) {
            vm.events.collect { events.add(it) }
        }

        server.enqueue(
            MockResponse()
                .setResponseCode(201)
                .setBody(
                    """
                    {
                      "id": "rep-uuid-1",
                      "listing_id": 42,
                      "reason": "broken_link",
                      "status": "open",
                      "created_at": "2026-12-13T14:00:00Z",
                      "message": "Bildiriminiz alındı. Teşekkür ederiz."
                    }
                    """.trimIndent(),
                ),
        )

        vm.submitReport(ListingReportReason.BROKEN_LINK, "  Bağlantı 404 veriyor  ")

        val req = server.takeRequest(5, TimeUnit.SECONDS)
        assertNotNull(req)
        assertEquals("POST", req!!.method)
        assertEquals("/api/v1/listings/42/report", req.path)
        val reqBody = req.body.readUtf8()
        assertTrue(reqBody.contains("\"reason\":\"broken_link\""))
        assertTrue(reqBody.contains("Bağlantı 404 veriyor"))

        awaitUntil { vm.uiState.value.reportSubmitted && !vm.uiState.value.isReporting && events.isNotEmpty() }
        assertTrue(vm.uiState.value.reportSubmitted)
        assertFalse(vm.uiState.value.isReporting)
        assertTrue(
            events.any {
                it is ListingDetailEvent.ShowMessage && it.message.contains("Bildiriminiz alındı")
            },
        )

        collectJob.cancel()
    }

    @Test
    fun submitReportHandles429RateLimitAnd404ErrorsWithoutMarkingSubmitted() = runBlocking {
        val vm = ListingDetailViewModel(
            listingId = 999,
            listingsRepository = listingsRepository,
            userDataRepository = userDataRepository,
            authRepository = authRepository,
            autoLoad = false,
        )
        val events = mutableListOf<ListingDetailEvent>()
        val collectJob = launch(Dispatchers.Unconfined) {
            vm.events.collect { events.add(it) }
        }

        // 1) 429 Rate Limit
        server.enqueue(
            MockResponse()
                .setResponseCode(429)
                .addHeader("Retry-After", "60")
                .setBody("""{"error":{"code":"RATE_LIMIT_EXCEEDED","message":"Çok fazla bildirim gönderdiniz."}}"""),
        )
        vm.submitReport(ListingReportReason.WRONG_DEADLINE, "Tarih değişmiş")
        assertNotNull(server.takeRequest(5, TimeUnit.SECONDS))
        awaitUntil { !vm.uiState.value.isReporting && events.isNotEmpty() }

        assertFalse(vm.uiState.value.reportSubmitted)
        val firstMsg = (events.last() as ListingDetailEvent.ShowMessage).message
        assertTrue(firstMsg.contains("60") || firstMsg.contains("bildirim", ignoreCase = true))

        // 2) 404 Not Found
        server.enqueue(
            MockResponse()
                .setResponseCode(404)
                .setBody("""{"error":{"code":"LISTING_NOT_FOUND","message":"İlan bulunamadı."}}"""),
        )
        vm.submitReport(ListingReportReason.CANCELLED, "")
        assertNotNull(server.takeRequest(5, TimeUnit.SECONDS))
        awaitUntil { !vm.uiState.value.isReporting && events.size >= 2 }

        assertFalse(vm.uiState.value.reportSubmitted)
        val secondMsg = (events.last() as ListingDetailEvent.ShowMessage).message
        assertTrue(secondMsg.contains("bulunamadı", ignoreCase = true))

        collectJob.cancel()
    }
}
