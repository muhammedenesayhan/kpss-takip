package com.kamufirsat.app.core.push

import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context

/**
 * Backend Aşama 4.2 (`app/notifications/fcm_client.py`) ile birebir uyumlu 4 Android Bildirim Kanalı.
 */
object NotificationChannels {
    const val NEW_LISTINGS = "new_listings"
    const val DEADLINE_URGENT = "deadline_urgent"
    const val DAILY_DIGEST = "daily_digest"
    const val STATUS_ALERTS = "status_alerts"

    val ALL_IDS: Set<String> = setOf(
        NEW_LISTINGS,
        DEADLINE_URGENT,
        DAILY_DIGEST,
        STATUS_ALERTS,
    )

    fun channelForEventType(eventType: String?): String = when (eventType?.trim()?.lowercase()) {
        "new_listing" -> NEW_LISTINGS
        "deadline_3d", "deadline_1d" -> DEADLINE_URGENT
        "daily_digest" -> DAILY_DIGEST
        "cancelled" -> STATUS_ALERTS
        else -> NEW_LISTINGS
    }

    fun ensureCreated(context: Context) {
        val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as? NotificationManager ?: return
        val channels = listOf(
            NotificationChannel(
                NEW_LISTINGS,
                "Yeni Kamu İlanları",
                NotificationManager.IMPORTANCE_DEFAULT,
            ).apply {
                description = "Tercihlerinize uygun yeni kamu personeli alım ilanları."
            },
            NotificationChannel(
                DEADLINE_URGENT,
                "Yaklaşan Son Başvurular (1–3 Gün)",
                NotificationManager.IMPORTANCE_HIGH,
            ).apply {
                description = "Başvuru süresi 1–3 gün içinde dolacak acil ilan hatırlatmaları."
            },
            NotificationChannel(
                DAILY_DIGEST,
                "Günlük 09.00 İlan Özeti",
                NotificationManager.IMPORTANCE_DEFAULT,
            ).apply {
                description = "Her sabah 09.00 Türkiye saatinde hazırlanan günlük kamu ilanı özeti."
            },
            NotificationChannel(
                STATUS_ALERTS,
                "İlan İptal ve Durum Uyarıları",
                NotificationManager.IMPORTANCE_HIGH,
            ).apply {
                description = "İptal edilen veya yayından kaldırılan kamu ilanlarına ilişkin kritik uyarılar."
            },
        )
        manager.createNotificationChannels(channels)
    }
}
