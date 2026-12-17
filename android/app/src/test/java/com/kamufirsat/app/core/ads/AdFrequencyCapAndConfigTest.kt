package com.kamufirsat.app.core.ads

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class AdFrequencyCapAndConfigTest {

    @Test
    fun officialTestIdsAndDefaultPolicyMatchInvariants() {
        assertEquals("ca-app-pub-3940256099942544~3347511713", AdConfig.TEST_APP_ID)
        assertEquals("ca-app-pub-3940256099942544/9214589741", AdConfig.TEST_BANNER_UNIT_ID)
        assertEquals("ca-app-pub-3940256099942544/1033173712", AdConfig.TEST_INTERSTITIAL_UNIT_ID)

        assertTrue(AdConfig.isValidAppId(AdConfig.TEST_APP_ID))
        assertTrue(AdConfig.isValidAdUnitId(AdConfig.TEST_BANNER_UNIT_ID))
        assertTrue(AdConfig.isValidAdUnitId(AdConfig.TEST_INTERSTITIAL_UNIT_ID))
        assertTrue(AdConfig.isTestAdUnitId(AdConfig.TEST_BANNER_UNIT_ID))
        assertTrue(AdConfig.isTestAdUnitId(AdConfig.TEST_INTERSTITIAL_UNIT_ID))

        assertFalse(AdConfig.isValidAppId("invalid-id"))
        assertFalse(AdConfig.isValidAdUnitId("ca-app-pub-3940256099942544~3347511713"))
        assertFalse(AdConfig.isTestAdUnitId("ca-app-pub-1234567890123456/1234567890"))

        assertEquals(4, AdConfig.defaultPolicy.interstitialEveryNOpens)
        assertEquals(180_000L, AdConfig.defaultPolicy.interstitialCooldownMs)
        assertEquals(3, AdConfig.defaultPolicy.maxInterstitialsPerSession)
    }

    @Test(expected = IllegalArgumentException::class)
    fun policyRejectsZeroEveryNOpens() {
        AdPolicy(interstitialEveryNOpens = 0)
    }

    @Test(expected = IllegalArgumentException::class)
    fun policyRejectsNegativeCooldown() {
        AdPolicy(interstitialCooldownMs = -1L)
    }

    @Test(expected = IllegalArgumentException::class)
    fun policyRejectsNegativeMaxPerSession() {
        AdPolicy(maxInterstitialsPerSession = -1)
    }

    @Test
    fun frequencyCapTriggersOnlyOnEveryFourthOpenWithCooldownAndSessionMax() {
        var now = 1_000L
        val cap = AdFrequencyCap(
            policy = AdPolicy(
                interstitialEveryNOpens = 4,
                interstitialCooldownMs = 180_000L,
                maxInterstitialsPerSession = 3,
            ),
            nowMs = { now },
        )

        // Opens 1..3 -> false, Open 4 -> true (first show)
        assertFalse(cap.recordListingDetailOpen())
        assertFalse(cap.recordListingDetailOpen())
        assertFalse(cap.recordListingDetailOpen())
        assertTrue(cap.recordListingDetailOpen())
        cap.markShown()
        assertEquals(4, cap.currentOpenCount)
        assertEquals(1, cap.currentShownCount)

        // Opens 5..8 within cooldown (< 180_000ms) -> open 8 must be false
        now += 179_999L
        assertFalse(cap.recordListingDetailOpen()) // 5
        assertFalse(cap.recordListingDetailOpen()) // 6
        assertFalse(cap.recordListingDetailOpen()) // 7
        assertFalse(cap.recordListingDetailOpen()) // 8 (cooldown not yet elapsed)
        assertEquals(1, cap.currentShownCount)

        // Advance past cooldown -> open 12 returns true (second show)
        now += 1L
        assertFalse(cap.recordListingDetailOpen()) // 9
        assertFalse(cap.recordListingDetailOpen()) // 10
        assertFalse(cap.recordListingDetailOpen()) // 11
        assertTrue(cap.recordListingDetailOpen()) // 12
        cap.markShown()
        assertEquals(2, cap.currentShownCount)

        // Advance cooldown -> open 16 returns true (third / final show of session)
        now += 180_000L
        repeat(3) { assertFalse(cap.recordListingDetailOpen()) } // 13, 14, 15
        assertTrue(cap.recordListingDetailOpen()) // 16
        cap.markShown()
        assertEquals(3, cap.currentShownCount)

        // Session cap reached (3/3) -> even after long cooldown, open 20 returns false
        now += 600_000L
        repeat(4) { assertFalse(cap.recordListingDetailOpen()) } // 17, 18, 19, 20
        assertEquals(20, cap.currentOpenCount)
        assertEquals(3, cap.currentShownCount)
    }

    @Test
    fun skippedShowWithoutMarkShownDoesNotConsumeCooldownOrSessionQuota() {
        var now = 10_000L
        val cap = AdFrequencyCap(
            policy = AdPolicy(
                interstitialEveryNOpens = 4,
                interstitialCooldownMs = 180_000L,
                maxInterstitialsPerSession = 3,
            ),
            nowMs = { now },
        )

        // Open 4 eligible, but ad was not loaded so markShown() is NOT called
        repeat(3) { assertFalse(cap.recordListingDetailOpen()) }
        assertTrue(cap.recordListingDetailOpen())
        assertEquals(0, cap.currentShownCount)

        // Open 8 at the exact same timestamp is still eligible because no ad was shown yet
        repeat(3) { assertFalse(cap.recordListingDetailOpen()) }
        assertTrue(cap.recordListingDetailOpen())
        cap.markShown()
        assertEquals(1, cap.currentShownCount)
    }

    @Test
    fun resetClearsOpenCountShownCountAndCooldown() {
        var now = 5_000L
        val cap = AdFrequencyCap(
            policy = AdPolicy(
                interstitialEveryNOpens = 2,
                interstitialCooldownMs = 180_000L,
                maxInterstitialsPerSession = 1,
            ),
            nowMs = { now },
        )

        assertFalse(cap.recordListingDetailOpen())
        assertTrue(cap.recordListingDetailOpen())
        cap.markShown()
        assertEquals(1, cap.currentShownCount)

        // Session cap reached
        now += 500_000L
        assertFalse(cap.recordListingDetailOpen())
        assertFalse(cap.recordListingDetailOpen())

        // Reset restores clean initial state
        cap.reset()
        assertEquals(0, cap.currentOpenCount)
        assertEquals(0, cap.currentShownCount)
        assertFalse(cap.recordListingDetailOpen())
        assertTrue(cap.recordListingDetailOpen())
    }

    @Test
    fun zeroMaxInterstitialsPerSessionAlwaysSuppressesAds() {
        val cap = AdFrequencyCap(
            policy = AdPolicy(
                interstitialEveryNOpens = 1,
                interstitialCooldownMs = 0L,
                maxInterstitialsPerSession = 0,
            ),
        )
        repeat(10) {
            assertFalse(cap.recordListingDetailOpen())
        }
        assertEquals(10, cap.currentOpenCount)
        assertEquals(0, cap.currentShownCount)
    }
}
