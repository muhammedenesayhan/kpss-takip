package com.kamufirsat.app.core.push

import com.kamufirsat.app.core.navigation.DeepLinkParser
import com.kamufirsat.app.core.navigation.DeepLinkTarget
import java.util.UUID

data class ParsedPushNotification(
    val id: String,
    val eventType: String,
    val listingId: Int?,
    val channelId: String,
    val title: String,
    val body: String,
    val target: DeepLinkTarget,
    val deepLinkUri: String,
)

/**
 * Backend Aşama 4.2 (`app/notifications/fcm_client.py`) FCM v1 data/notification yüklerini
 * saf Kotlin olarak ayrıştıran ve kanal + güvenli deep link hedefini belirleyen yardımcı.
 */
object PushPayloadParser {
    fun parse(
        data: Map<String, String>,
        notificationTitle: String? = null,
        notificationBody: String? = null,
        messageId: String? = null,
    ): ParsedPushNotification {
        val eventType = data["type"]?.trim()?.takeIf { it.isNotEmpty() } ?: "new_listing"

        val explicitChannel = data["channel_id"]?.trim()
        val channelId = if (explicitChannel != null && explicitChannel in NotificationChannels.ALL_IDS) {
            explicitChannel
        } else {
            NotificationChannels.channelForEventType(eventType)
        }

        val parsedFromDeepLink = DeepLinkParser.parse(data["deep_link"])
        val parsedListingId = data["listing_id"]?.trim()?.toIntOrNull()?.takeIf { it > 0 }

        val target: DeepLinkTarget = when {
            parsedFromDeepLink is DeepLinkTarget.ListingDetail -> parsedFromDeepLink
            parsedListingId != null -> DeepLinkTarget.ListingDetail(parsedListingId)
            parsedFromDeepLink is DeepLinkTarget.Home -> DeepLinkTarget.Home
            else -> DeepLinkTarget.Home
        }

        val resolvedListingId = (target as? DeepLinkTarget.ListingDetail)?.listingId
        val title = notificationTitle?.trim()?.takeIf { it.isNotEmpty() }
            ?: data["title"]?.trim()?.takeIf { it.isNotEmpty() }
            ?: defaultTitleFor(eventType)
        val body = notificationBody?.trim()?.takeIf { it.isNotEmpty() }
            ?: data["body"]?.trim()?.takeIf { it.isNotEmpty() }
            ?: "Yeni kamu ilanı ayrıntılarını görmek için dokunun."

        val safeId = messageId?.trim()?.takeIf { it.isNotEmpty() }
            ?: "fcm-${UUID.randomUUID()}"

        return ParsedPushNotification(
            id = safeId,
            eventType = eventType,
            listingId = resolvedListingId,
            channelId = channelId,
            title = title,
            body = body,
            target = target,
            deepLinkUri = DeepLinkParser.toUriString(target),
        )
    }

    private fun defaultTitleFor(eventType: String): String = when (eventType) {
        "new_listing" -> "Yeni Kamu İlanı"
        "deadline_1d" -> "Son 1 Gün Hatırlatması"
        "deadline_3d" -> "Son 3 Gün Hatırlatması"
        "daily_digest" -> "Günlük 09.00 Kamu İlanı Özeti"
        "cancelled" -> "İlan Durum / İptal Uyarısı"
        else -> "Kamu Fırsat Bildirimi"
    }
}
