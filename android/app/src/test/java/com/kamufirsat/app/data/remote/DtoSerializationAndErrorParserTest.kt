package com.kamufirsat.app.data.remote

import com.kamufirsat.app.core.network.ApiErrorParser
import com.kamufirsat.app.core.network.NetworkFactory
import com.kamufirsat.app.data.remote.dto.DevicePublicDto
import com.kamufirsat.app.data.remote.dto.ListingDetailDto
import com.kamufirsat.app.data.remote.dto.ListingListResponseDto
import com.kamufirsat.app.data.remote.dto.LoginResponseDto
import com.kamufirsat.app.data.remote.dto.MetaResponseDto
import com.kamufirsat.app.data.remote.dto.NotificationListResponseDto
import com.kamufirsat.app.data.remote.dto.UserPreferenceDto
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * docs/API_V1_REFERENCE.md sözleşme uyumluluğu, ignoreUnknownKeys = true
 * ve standart hata zarfı (401/403/409/422/429 + Retry-After) testleri.
 */
class DtoSerializationAndErrorParserTest {

    private val json = NetworkFactory.createJson()

    @Test
    fun dtosDeserializeRealApiV1PayloadsAndIgnoreUnknownFutureFields() {
        val loginJson = """
            {
              "token_type": "Bearer",
              "access_token": "eyJ.access.sig",
              "refresh_token": "eyJ.refresh.sig",
              "access_token_expires_in": 900,
              "access_expires_at": "2026-12-10T09:15:00Z",
              "refresh_expires_at": "2026-12-24T09:00:00Z",
              "future_extra_root_field": "ignored-safely",
              "user": {
                "id": "550e8400-e29b-41d4-a716-446655440000",
                "email": "aday@ornek.com",
                "full_name": "Ayşe Yılmaz",
                "role": "user",
                "kpss_score_type": "P94",
                "kpss_score": 78.5,
                "preferred_city": "Ankara",
                "is_active": true,
                "is_verified": false,
                "created_at": "2026-12-10T09:00:00Z",
                "updated_at": "2026-12-10T09:00:00Z",
                "last_login_at": "2026-12-10T09:00:05Z",
                "unknown_nested_flag": 42
              }
            }
        """.trimIndent()
        val login = json.decodeFromString<LoginResponseDto>(loginJson)
        assertEquals("Bearer", login.tokenType)
        assertEquals(900, login.accessTokenExpiresIn)
        assertEquals("P94", login.user.kpssScoreType)
        assertEquals(78.5, login.user.kpssScore ?: 0.0, 0.001)

        val listingsJson = """
            {
              "items": [
                {
                  "id": 101,
                  "uid": "kk-101",
                  "source": "kariyerkapisi",
                  "institution": "SAĞLIK BAKANLIĞI",
                  "title": "Ankara Destek Personeli Alımı",
                  "position_summary": "Destek Personeli",
                  "total_count": "25",
                  "locations": "Ankara",
                  "provinces": ["Ankara"],
                  "kpss_type": "KPSS P94",
                  "kpss_codes": ["P94"],
                  "education_levels": ["lise"],
                  "min_score": "60",
                  "min_score_numeric": 60.0,
                  "kpss_required": "yes",
                  "has_special_conditions": false,
                  "status": "aktif",
                  "eligibility": "eligible",
                  "eligibility_label": "Uygun (P94)",
                  "verified": true,
                  "published_date": "2026-12-10",
                  "start_date": "2026-12-10T09:00:00",
                  "end_date": "2026-12-20T17:00:00",
                  "days_remaining": 10,
                  "official_url": "https://kariyerkapisi.cbiko.gov.tr/101",
                  "apply_url": "https://kariyerkapisi.cbiko.gov.tr/101",
                  "updated_at": "2026-12-10T09:00:00Z",
                  "is_bookmarked": true,
                  "v3_experimental_badge": "yeni"
                }
              ],
              "total": 1,
              "page": 1,
              "limit": 20,
              "pages": 1,
              "has_next": false,
              "server_time_utc": "2026-12-10T09:05:00Z",
              "disclaimer": "Kamu Fırsat bağımsız bir bilgilendirme uygulamasıdır."
            }
        """.trimIndent()
        val listResp = json.decodeFromString<ListingListResponseDto>(listingsJson)
        assertEquals(1, listResp.items.size)
        assertEquals(101, listResp.items.first().id)
        assertTrue(listResp.items.first().isBookmarked)
        assertEquals(listOf("P94"), listResp.items.first().kpssCodes)

        val detailJson = """
            {
              "id": 101,
              "uid": "kk-101",
              "source": "kariyerkapisi",
              "institution": "SAĞLIK BAKANLIĞI",
              "title": "Ankara Destek Personeli Alımı",
              "position_summary": "Destek Personeli",
              "total_count": "25",
              "locations": "Ankara",
              "provinces": ["Ankara"],
              "kpss_type": "KPSS P94",
              "kpss_codes": ["P94"],
              "education_levels": ["lise"],
              "min_score": "60",
              "min_score_numeric": 60.0,
              "kpss_required": "yes",
              "has_special_conditions": false,
              "status": "aktif",
              "eligibility": "eligible",
              "eligibility_label": "Uygun",
              "verified": true,
              "official_url": "https://kariyerkapisi.cbiko.gov.tr/101",
              "apply_url": "https://kariyerkapisi.cbiko.gov.tr/101",
              "education_req": "Ortaöğretim mezunu",
              "age_req": "35 yaşını doldurmamış olmak",
              "special_conditions": "Genel şartlar",
              "application_method": "e-Devlet / Kariyer Kapısı",
              "discovered_via": "",
              "eligibility_reasons": "P94 + Lise",
              "verification_note": "Doğrulandı",
              "positions": [{"title": "Destek Personeli", "count": 25}],
              "disclaimer": "Bağımsız bilgilendirme",
              "official_source_notice": "Doğrulanmış resmî kaynak"
            }
        """.trimIndent()
        val detail = json.decodeFromString<ListingDetailDto>(detailJson)
        assertEquals("Ortaöğretim mezunu", detail.educationReq)
        assertEquals(1, detail.positions.size)

        val metaJson = """
            {
              "provinces": ["Adana", "Ankara"],
              "kpss_types": ["P94", "P93", "P3", "NONE"],
              "institutions": ["SAĞLIK BAKANLIĞI"],
              "counts": {"active": 12, "new": 3, "approaching": 2, "urgent": 1, "nokpss": 4, "attention": 1, "past": 5},
              "last_scan": {"id": 9, "trigger": "schedule", "status": "success", "found_count": 40, "new_count": 3, "new_eligible_count": 2},
              "sources_summary": {"total": 61, "healthy": 58, "failing": 2, "other": 1},
              "server_time_utc": "2026-12-10T09:05:00Z",
              "disclaimer": "Bağımsız"
            }
        """.trimIndent()
        val meta = json.decodeFromString<MetaResponseDto>(metaJson)
        assertEquals(12, meta.counts.active)
        assertEquals(61, meta.sourcesSummary.total)

        val pref = json.decodeFromString<UserPreferenceDto>(
            """{"cities":["Ankara"],"kpss_types":["P94","NONE"],"user_kpss_score":72.5,"include_special_conditions":true,"notify_new_listings":true,"notify_deadline_3d":true,"notify_deadline_1d":true,"notify_cancellations":false,"digest_hour":9,"timezone":"Europe/Istanbul","future_pref":true}""",
        )
        assertEquals(listOf("Ankara"), pref.cities)
        assertFalse(pref.notifyCancellations)

        val device = json.decodeFromString<DevicePublicDto>(
            """{"id":"dev-1","device_install_id":"android-abc-1234","platform":"android","app_version":"2.0.0","os_version":"15","is_active":true,"has_fcm_token":true,"fcm_token_preview":"fcm_...9999","created_at":"2026-12-10T09:00:00Z","updated_at":"2026-12-10T09:00:00Z","last_seen_at":"2026-12-10T09:00:00Z"}""",
        )
        assertTrue(device.hasFcmToken)
        assertEquals("fcm_...9999", device.fcmTokenPreview)

        val notifs = json.decodeFromString<NotificationListResponseDto>(
            """{"items":[{"id":"n-1","listing_id":101,"event_type":"new_listing","title":"Yeni İlan","body":"Sağlık Bakanlığı","status":"sent","sent_at":"2026-12-10T09:01:00Z","claimed_at":"2026-12-10T09:00:59Z"}],"total":1,"page":1,"limit":20,"pages":1,"has_next":false}""",
        )
        assertEquals(1, notifs.total)
        assertEquals(101, notifs.items.first().listingId)
    }

    @Test
    fun errorParserHandlesStandardCodesAndRetryAfter429() {
        val e401 = ApiErrorParser.parse(
            401,
            """{"error":{"code":"UNAUTHORIZED","message":"E-posta veya parola hatalı.","request_id":"req-1"},"detail":"E-posta veya parola hatalı."}""",
        )
        assertEquals(401, e401.httpCode)
        assertEquals("UNAUTHORIZED", e401.code)
        assertEquals("E-posta veya parola hatalı.", e401.message)
        assertEquals("req-1", e401.requestId)
        assertTrue(e401.isUnauthorized)

        val e403 = ApiErrorParser.parse(
            403,
            """{"error":{"code":"FORBIDDEN","message":"Bu cihaz üzerinde işlem yapma yetkiniz yok.","request_id":"req-403"},"detail":"..."}""",
        )
        assertEquals("FORBIDDEN", e403.code)

        val e409 = ApiErrorParser.parse(
            409,
            """{"error":{"code":"CONFLICT","message":"Bu e-posta adresi zaten kayıtlı.","request_id":"req-409"},"detail":"..."}""",
        )
        assertEquals("CONFLICT", e409.code)

        val e422 = ApiErrorParser.parse(
            422,
            """{"error":{"code":"VALIDATION_ERROR","message":"Parola en az 8 karakter olmalıdır.","request_id":"req-422"},"detail":"..."}""",
        )
        assertEquals("VALIDATION_ERROR", e422.code)

        val e429 = ApiErrorParser.parse(
            429,
            """{"error":{"code":"RATE_LIMIT_EXCEEDED","message":"Çok fazla istek gönderildi.","request_id":"req-429"},"detail":"..."}""",
            retryAfterHeader = "45",
        )
        assertTrue(e429.isRateLimitedOrLocked)
        assertEquals(45L, e429.retryAfterSeconds)

        val eFallback = ApiErrorParser.parse(503, "not-valid-json", retryAfterHeader = null)
        assertEquals("DATABASE_UNAVAILABLE", eFallback.code)
        assertNull(eFallback.retryAfterSeconds)
    }
}
