package com.kamufirsat.app.core.util

import com.kamufirsat.app.core.network.ApiError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class SafeUrlAndFormattersTest {

    @Test
    fun safeUrlOpenerAllowsOnlyHttpAndHttpsAndRejectsDangerousSchemes() {
        assertTrue(SafeUrlOpener.isSafeHttpUrl("https://kariyerkapisi.gov.tr/ilan/123"))
        assertTrue(SafeUrlOpener.isSafeHttpUrl("https://kariyerkapisi.cbiko.gov.tr/Duyuru?id=42"))
        assertTrue(SafeUrlOpener.isSafeHttpUrl("http://www.osym.gov.tr/TR,123/duyuru.html"))
        assertNotNull(SafeUrlOpener.validateHttpUrl("  https://resmigazete.gov.tr  "))

        val rejected = listOf(
            "javascript:alert(1)",
            "JAVASCRIPT:void(0)",
            "file:///etc/passwd",
            "content://com.kamufirsat.app.provider/secret",
            "data:text/html,<script>alert(1)</script>",
            "intent://scan/#Intent;scheme=zxing;end",
            "tel:+905551112233",
            "",
            "   ",
            null,
            "https://bad host.gov.tr/test",
            "not-a-url",
        )
        rejected.forEach { bad ->
            assertFalse("Reddedilmeli: $bad", SafeUrlOpener.isSafeHttpUrl(bad))
            assertNull("Null dönmeli: $bad", SafeUrlOpener.validateHttpUrl(bad))
        }
    }

    @Test
    fun countdownAndDateFormattersHandleAllDeadlinesAndStatuses() {
        val today = LocalDate.of(2026, 12, 10)

        assertEquals(0, ListingFormatters.computeDaysRemaining("2026-12-10", today = today))
        assertEquals(1, ListingFormatters.computeDaysRemaining("2026-12-11T23:59:59Z", today = today))
        assertEquals(5, ListingFormatters.computeDaysRemaining("2026-12-15", today = today))
        assertEquals(-2, ListingFormatters.computeDaysRemaining("2026-12-08", today = today))
        assertEquals(7, ListingFormatters.computeDaysRemaining(null, fallbackDays = 7, today = today))

        assertEquals("Son gün!", ListingFormatters.formatCountdownLabel(0, "aktif"))
        assertEquals("Son 1 gün", ListingFormatters.formatCountdownLabel(1, "aktif"))
        assertEquals("Son 3 gün", ListingFormatters.formatCountdownLabel(3, "aktif"))
        assertEquals("10 gün kaldı", ListingFormatters.formatCountdownLabel(10, "aktif"))
        assertEquals("Süresi doldu", ListingFormatters.formatCountdownLabel(-1, "aktif"))
        assertEquals("İptal edildi", ListingFormatters.formatCountdownLabel(5, "iptal edildi"))
        assertEquals("Yayından kaldırıldı", ListingFormatters.formatCountdownLabel(5, "yayından kaldırıldı"))

        assertEquals("25.12.2026", ListingFormatters.formatDateTurkish("2026-12-25T10:30:00Z"))
        assertEquals("Belirtilmedi", ListingFormatters.formatDateTurkish(null))
    }

    @Test
    fun parsePositionsParsesStructuredJsonAndHandlesMalformedInputSafely() {
        val rawJson = """
            [
              {
                "position": "Destek Personeli (Temizlik)",
                "count": "25",
                "city": "Ankara",
                "kpss_type": "P94",
                "min_score": "65",
                "notes": "Ortaöğretim mezunu"
              },
              {
                "unvan": "Şoför",
                "kontenjan": 10,
                "il": "İstanbul",
                "nitelik": "D sınıfı ehliyet"
              }
            ]
        """.trimIndent()

        val parsed = ListingFormatters.parsePositions(rawJson)
        assertEquals(2, parsed.size)
        assertEquals("Destek Personeli (Temizlik)", parsed[0].title)
        assertEquals("25", parsed[0].count)
        assertEquals("Ankara", parsed[0].location)
        assertEquals("P94", parsed[0].kpssType)
        assertEquals("65", parsed[0].minScore)

        assertEquals("Şoför", parsed[1].title)
        assertEquals("10", parsed[1].count)
        assertEquals("İstanbul", parsed[1].location)
        assertEquals("D sınıfı ehliyet", parsed[1].notes)

        assertTrue(ListingFormatters.parsePositions("not-valid-json").isEmpty())
        assertTrue(ListingFormatters.parsePositions("").isEmpty())
        assertEquals(81, TurkeyProvinces.ALL_81.size)
    }

    @Test
    fun formatApiErrorIncludesRetryAfterSecondsOn429() {
        val error = ApiError(
            httpCode = 429,
            code = "RATE_LIMIT_EXCEEDED",
            message = "Çok fazla giriş denemesi.",
            retryAfterSeconds = 42L,
        )
        val formatted = ListingFormatters.formatApiError(error)
        assertTrue(formatted.contains("42"))
        assertTrue(formatted.contains("saniye"))
    }
}
