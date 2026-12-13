package com.kamufirsat.app.data.repository

import com.kamufirsat.app.core.network.ApiResult
import com.kamufirsat.app.core.network.NetworkFactory
import com.kamufirsat.app.core.security.SessionEventBus
import com.kamufirsat.app.core.security.StoredSession
import com.kamufirsat.app.data.local.entity.BookmarkEntity
import com.kamufirsat.app.data.local.entity.NotificationEntity
import com.kamufirsat.app.data.local.entity.PreferenceEntity
import com.kamufirsat.app.testutil.FakeBookmarkDao
import com.kamufirsat.app.testutil.FakeListingDao
import com.kamufirsat.app.testutil.FakeNotificationDao
import com.kamufirsat.app.testutil.FakePreferenceDao
import com.kamufirsat.app.testutil.FakeSyncMetadataDao
import com.kamufirsat.app.testutil.InMemoryTokenStore
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

/**
 * Offline-first delta sync (updated_since), ağ kesintisinde yerel önbellekten okuma
 * ve çıkış/KVKK silme sonrası yerel kullanıcı verisi temizliği testleri.
 */
class OfflineFirstRepositoriesTest {

    private lateinit var server: MockWebServer

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
    }

    @After
    fun tearDown() {
        try {
            server.shutdown()
        } catch (_: Exception) {
        }
    }

    @Test
    fun deltaSyncSendsUpdatedSinceAndServesOfflineCacheWhenNetworkFails() = runTest {
        val listingDao = FakeListingDao()
        val syncMetaDao = FakeSyncMetadataDao()
        val tokenStore = InMemoryTokenStore()
        val bundle = NetworkFactory.create(
            baseUrl = server.url("/").toString(),
            tokenStore = tokenStore,
            sessionEventBus = SessionEventBus(),
            isDebug = false,
        )
        val repo = ListingsRepository(
            listingsApi = bundle.listingsApi,
            listingDao = listingDao,
            syncMetadataDao = syncMetaDao,
            json = bundle.json,
        )

        // 1) İlk senkronizasyon: updated_since YOK
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "items": [
                    {
                      "id": 10,
                      "uid": "kk-10",
                      "source": "kariyerkapisi",
                      "institution": "ADALET BAKANLIĞI",
                      "title": "Ankara Büro Personeli",
                      "provinces": ["Ankara"],
                      "kpss_type": "KPSS P94",
                      "kpss_codes": ["P94"],
                      "education_levels": ["lise"],
                      "status": "aktif",
                      "eligibility": "eligible",
                      "verified": true,
                      "official_url": "https://kariyerkapisi.cbiko.gov.tr/10",
                      "apply_url": "https://kariyerkapisi.cbiko.gov.tr/10",
                      "updated_at": "2026-12-10T09:00:00Z"
                    }
                  ],
                  "total": 1,
                  "page": 1,
                  "limit": 50,
                  "pages": 1,
                  "has_next": false,
                  "server_time_utc": "2026-12-10T09:05:00Z",
                  "disclaimer": "Bağımsız bilgilendirme"
                }
                """.trimIndent(),
            ),
        )

        val r1 = repo.syncListingsDelta()
        assertTrue(r1 is ApiResult.Success)
        val req1 = server.takeRequest()
        assertNull(req1.requestUrl?.queryParameter("updated_since"))
        assertEquals(1, repo.observeListings().first().size)

        // Detay verisini de yerel önbelleğe yazalım (sonraki özet sync'te silinmemeli!)
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "id": 10,
                  "uid": "kk-10",
                  "source": "kariyerkapisi",
                  "institution": "ADALET BAKANLIĞI",
                  "title": "Ankara Büro Personeli",
                  "provinces": ["Ankara"],
                  "kpss_codes": ["P94"],
                  "education_levels": ["lise"],
                  "status": "aktif",
                  "eligibility": "eligible",
                  "verified": true,
                  "official_url": "https://kariyerkapisi.cbiko.gov.tr/10",
                  "apply_url": "https://kariyerkapisi.cbiko.gov.tr/10",
                  "education_req": "Ortaöğretim mezunu",
                  "positions": [{"title": "Büro Personeli"}],
                  "official_source_notice": "Doğrulandı"
                }
                """.trimIndent(),
            ),
        )
        assertTrue(repo.refreshListingDetail(10) is ApiResult.Success)
        server.takeRequest()

        // 2) İkinci delta sync: updated_since=2026-12-10T09:05:00Z gönderilmeli ve detay korunmalı
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """
                {
                  "items": [
                    {
                      "id": 10,
                      "uid": "kk-10",
                      "source": "kariyerkapisi",
                      "institution": "ADALET BAKANLIĞI",
                      "title": "Ankara Büro Personeli (Güncel)",
                      "provinces": ["Ankara"],
                      "kpss_codes": ["P94"],
                      "education_levels": ["lise"],
                      "status": "aktif",
                      "eligibility": "eligible",
                      "verified": true,
                      "official_url": "https://kariyerkapisi.cbiko.gov.tr/10",
                      "apply_url": "https://kariyerkapisi.cbiko.gov.tr/10",
                      "updated_at": "2026-12-10T10:00:00Z"
                    },
                    {
                      "id": 11,
                      "uid": "iskur-11",
                      "source": "iskur",
                      "institution": "DSİ",
                      "title": "Sürekli İşçi Alımı",
                      "provinces": ["TÜRKİYE GENELİ"],
                      "kpss_codes": ["NONE"],
                      "education_levels": ["lise"],
                      "status": "aktif",
                      "eligibility": "eligible",
                      "verified": true,
                      "official_url": "https://esube.iskur.gov.tr/11",
                      "apply_url": "https://esube.iskur.gov.tr/11",
                      "updated_at": "2026-12-10T10:01:00Z"
                    }
                  ],
                  "total": 2,
                  "page": 1,
                  "limit": 50,
                  "pages": 1,
                  "has_next": false,
                  "server_time_utc": "2026-12-10T10:05:00Z",
                  "disclaimer": "Bağımsız bilgilendirme"
                }
                """.trimIndent(),
            ),
        )

        val r2 = repo.syncListingsDelta()
        assertTrue(r2 is ApiResult.Success)
        val req2 = server.takeRequest()
        assertEquals("2026-12-10T09:05:00Z", req2.requestUrl?.queryParameter("updated_since"))
        val cachedItem10 = repo.observeListingDetail(10).first()
        assertNotNull(cachedItem10)
        assertEquals("Ankara Büro Personeli (Güncel)", cachedItem10?.title)
        assertEquals("Ortaöğretim mezunu", cachedItem10?.educationReq)

        // 3) Ağ kapandığında çökmeden NetworkError döner ve yerel önbellek 2 ilanı sunmaya devam eder
        server.shutdown()
        val rOffline = repo.syncListingsDelta()
        assertTrue(rOffline is ApiResult.NetworkError)
        val offlineItems = repo.observeListings().first()
        assertEquals(2, offlineItems.size)
        val noKpssOnly = repo.observeListings(onlyNoKpss = true).first()
        assertEquals(listOf(11), noKpssOnly.map { it.id })
    }

    @Test
    fun logoutClearsTokenStoreAndUserRoomTablesEvenOnNetworkError() = runTest {
        val listingDao = FakeListingDao()
        val bookmarkDao = FakeBookmarkDao()
        val preferenceDao = FakePreferenceDao()
        val notificationDao = FakeNotificationDao()
        val tokenStore = InMemoryTokenStore(
            StoredSession(
                accessToken = "active-access",
                refreshToken = "active-refresh-0123456789abcdef",
                userId = "user-1",
                userRole = "user",
            ),
        )
        val bundle = NetworkFactory.create(
            baseUrl = server.url("/").toString(),
            tokenStore = tokenStore,
            sessionEventBus = SessionEventBus(),
            isDebug = false,
        )

        // Yerel kullanıcı verilerini doldur
        listingDao.upsert(
            com.kamufirsat.app.data.local.entity.ListingEntity(
                id = 55,
                uid = "u-55",
                source = "kariyerkapisi",
                institution = "MEB",
                title = "Destek Personeli",
                isBookmarked = true,
            ),
        )
        bookmarkDao.upsert(BookmarkEntity(listingId = 55, note = "Başvur", createdAt = "2026-12-10T09:00:00Z"))
        preferenceDao.upsert(PreferenceEntity(citiesJson = "[\"Ankara\"]"))
        notificationDao.upsertAll(
            listOf(
                NotificationEntity(
                    id = "notif-1",
                    listingId = 55,
                    eventType = "new_listing",
                    title = "Yeni",
                    body = "MEB",
                    status = "sent",
                    claimedAt = "2026-12-10T09:00:00Z",
                ),
            ),
        )

        val authRepo = AuthRepository(
            authApi = bundle.authApi,
            userApi = bundle.userApi,
            tokenStore = tokenStore,
            sessionEventBus = SessionEventBus(),
            bookmarkDao = bookmarkDao,
            preferenceDao = preferenceDao,
            notificationDao = notificationDao,
            listingDao = listingDao,
        )

        // Çıkış sırasında ağ kapalı olsa bile yerel kullanıcı verileri tamamen temizlenmeli
        server.shutdown()
        val out = authRepo.logout()
        assertTrue(out is ApiResult.NetworkError)
        assertNull(tokenStore.getSession())
        assertTrue(bookmarkDao.observeAll().first().isEmpty())
        assertNull(preferenceDao.get())
        assertTrue(notificationDao.observeAll().first().isEmpty())
        // Kamuya açık ilan önbelleği korunur ama isBookmarked bayrağı sıfırlanır
        val listingAfter = listingDao.getById(55)
        assertNotNull(listingAfter)
        assertFalse(listingAfter!!.isBookmarked)
    }
}
