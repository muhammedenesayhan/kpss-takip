package com.kamufirsat.app.core.push

import com.kamufirsat.app.core.navigation.DeepLinkParser
import com.kamufirsat.app.core.navigation.DeepLinkTarget
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class DeepLinkAndPushPayloadTest {

    @Test
    fun deepLinkParserAcceptsValidTargetsAndRejectsInvalidOrForeignUris() {
        assertEquals(DeepLinkTarget.ListingDetail(42), DeepLinkParser.parse("kamufirsat://listing/42"))
        assertEquals(DeepLinkTarget.ListingDetail(1), DeepLinkParser.parse("KAMUFIRSAT://LISTING/1/"))
        assertEquals(DeepLinkTarget.Home, DeepLinkParser.parse("kamufirsat://home"))
        assertEquals(DeepLinkTarget.Home, DeepLinkParser.parse("kamufirsat://home/"))

        val rejected = listOf(
            "kamufirsat://listing/0",
            "kamufirsat://listing/-5",
            "kamufirsat://listing/abc",
            "kamufirsat://listing/99999999999999999999",
            "kamufirsat://listing/42/extra",
            "kamufirsat://unknown/42",
            "kamufirsat://user@listing/42",
            "javascript:alert(1)",
            "https://kariyerkapisi.cbiko.gov.tr/ilan/42",
            "http://evil.example/listing/42",
            "file:///etc/passwd",
            "content://com.kamufirsat.app/data",
            "",
            "   ",
            null,
        )
        rejected.forEach { bad ->
            assertNull("Geçersiz deep link reddedilmeli: $bad", DeepLinkParser.parse(bad))
        }
    }

    @Test
    fun pushPayloadParserMapsAllStage42EventTypesToExactChannelsAndDeepLinks() {
        val newListing = PushPayloadParser.parse(
            data = mapOf(
                "type" to "new_listing",
                "listing_id" to "42",
                "screen" to "detail",
                "deep_link" to "kamufirsat://listing/42",
                "channel_id" to "new_listings",
            ),
            notificationTitle = "Yeni İlan: Sağlık Bakanlığı",
            notificationBody = "P94 Destek Personeli alımı başladı.",
            messageId = "msg-1",
        )
        assertEquals(NotificationChannels.NEW_LISTINGS, newListing.channelId)
        assertEquals(DeepLinkTarget.ListingDetail(42), newListing.target)
        assertEquals(42, newListing.listingId)
        assertEquals("kamufirsat://listing/42", newListing.deepLinkUri)

        val deadline3d = PushPayloadParser.parse(
            data = mapOf("type" to "deadline_3d", "listing_id" to "77"),
            notificationTitle = "Son 3 Gün",
            notificationBody = "Başvuru süresi yaklaşıyor.",
        )
        assertEquals(NotificationChannels.DEADLINE_URGENT, deadline3d.channelId)
        assertEquals(DeepLinkTarget.ListingDetail(77), deadline3d.target)

        val deadline1d = PushPayloadParser.parse(
            data = mapOf("type" to "deadline_1d", "listing_id" to "78", "channel_id" to "deadline_urgent"),
            notificationTitle = "Son 1 Gün!",
            notificationBody = "Yarın son başvuru günü.",
        )
        assertEquals(NotificationChannels.DEADLINE_URGENT, deadline1d.channelId)
        assertEquals(78, deadline1d.listingId)

        val digest = PushPayloadParser.parse(
            data = mapOf(
                "type" to "daily_digest",
                "listing_id" to "",
                "screen" to "home",
                "deep_link" to "kamufirsat://home",
                "channel_id" to "daily_digest",
            ),
            notificationTitle = "Günlük 09.00 Özeti",
            notificationBody = "Bugün 4 yeni ilan eklendi.",
        )
        assertEquals(NotificationChannels.DAILY_DIGEST, digest.channelId)
        assertEquals(DeepLinkTarget.Home, digest.target)
        assertNull(digest.listingId)
        assertEquals("kamufirsat://home", digest.deepLinkUri)

        val cancelled = PushPayloadParser.parse(
            data = mapOf("type" to "cancelled", "listing_id" to "99", "channel_id" to "status_alerts"),
            notificationTitle = "İlan İptal Edildi",
            notificationBody = "Kurum duyuruyu yayından kaldırdı.",
        )
        assertEquals(NotificationChannels.STATUS_ALERTS, cancelled.channelId)
        assertEquals(DeepLinkTarget.ListingDetail(99), cancelled.target)
    }

    @Test
    fun pushPayloadParserIgnoresMaliciousDeepLinkAndUnknownChannelId() {
        val malicious = PushPayloadParser.parse(
            data = mapOf(
                "type" to "cancelled",
                "deep_link" to "javascript:alert(1)",
                "channel_id" to "non_existent_channel",
            ),
        )
        assertEquals(NotificationChannels.STATUS_ALERTS, malicious.channelId)
        assertEquals(DeepLinkTarget.Home, malicious.target)
        assertEquals("kamufirsat://home", malicious.deepLinkUri)
    }
}
