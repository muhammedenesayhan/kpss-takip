package com.kamufirsat.app.core.push

import android.Manifest
import android.app.PendingIntent
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage
import com.kamufirsat.app.KamuFirsatApplication
import com.kamufirsat.app.MainActivity
import com.kamufirsat.app.R
import com.kamufirsat.app.data.local.entity.NotificationEntity
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import java.time.Instant

/**
 * Kamu Fırsat FCM push bildirim alıcısı.
 *
 * - Yeni token geldiğinde şifreli [com.kamufirsat.app.core.security.TokenStore]'a kaydeder ve
 *   kullanıcı girişliyse backend `/api/v1/devices` uç noktaları ile senkronize eder (ham token asla loglanmaz).
 * - Gelen bildirimi doğru Android kanalında `FLAG_IMMUTABLE | FLAG_UPDATE_CURRENT` PendingIntent ile
 *   gösterir ve yerel Room `notifications` tablosuna önbellekler.
 */
class KamuFirsatMessagingService : FirebaseMessagingService() {

    private val serviceScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    override fun onNewToken(token: String) {
        val app = application as? KamuFirsatApplication ?: return
        serviceScope.launch {
            try {
                app.container.devicePushRegistrar.onNewFcmToken(token)
            } catch (_: Throwable) {
                // Ağ/senkron hatası servisi çökertmez
            }
        }
    }

    override fun onMessageReceived(message: RemoteMessage) {
        val parsed = PushPayloadParser.parse(
            data = message.data,
            notificationTitle = message.notification?.title,
            notificationBody = message.notification?.body,
            messageId = message.messageId,
        )

        val app = application as? KamuFirsatApplication
        if (app != null) {
            val nowIso = Instant.now().toString()
            serviceScope.launch {
                try {
                    app.container.database.notificationDao().upsertAll(
                        listOf(
                            NotificationEntity(
                                id = parsed.id,
                                listingId = parsed.listingId,
                                eventType = parsed.eventType,
                                title = parsed.title,
                                body = parsed.body,
                                status = "sent",
                                sentAt = nowIso,
                                claimedAt = nowIso,
                            ),
                        ),
                    )
                } catch (_: Throwable) {
                    // Yerel önbellek yazma hatası bildirimi engellemez
                }
            }
        }

        NotificationChannels.ensureCreated(this)
        showSystemNotification(parsed)
    }

    private fun showSystemNotification(parsed: ParsedPushNotification) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            val granted = ContextCompat.checkSelfPermission(
                this,
                Manifest.permission.POST_NOTIFICATIONS,
            ) == PackageManager.PERMISSION_GRANTED
            if (!granted) return
        }

        val intent = Intent(
            Intent.ACTION_VIEW,
            Uri.parse(parsed.deepLinkUri),
            this,
            MainActivity::class.java,
        ).apply {
            flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
        }

        val notificationId = parsed.listingId ?: parsed.id.hashCode()
        val pendingIntent = PendingIntent.getActivity(
            this,
            notificationId,
            intent,
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )

        val priority = when (parsed.channelId) {
            NotificationChannels.DEADLINE_URGENT,
            NotificationChannels.STATUS_ALERTS,
            -> NotificationCompat.PRIORITY_HIGH
            else -> NotificationCompat.PRIORITY_DEFAULT
        }

        val notification = NotificationCompat.Builder(this, parsed.channelId)
            .setSmallIcon(R.drawable.ic_notification)
            .setContentTitle(parsed.title)
            .setContentText(parsed.body)
            .setStyle(NotificationCompat.BigTextStyle().bigText(parsed.body))
            .setPriority(priority)
            .setAutoCancel(true)
            .setGroup(GROUP_KEY_UPDATES)
            .setContentIntent(pendingIntent)
            .build()

        val summaryIntent = Intent(
            Intent.ACTION_VIEW,
            Uri.parse("kamufirsat://home"),
            this,
            MainActivity::class.java,
        ).apply {
            flags = Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
        }
        val summaryPendingIntent = PendingIntent.getActivity(
            this,
            SUMMARY_NOTIFICATION_ID,
            summaryIntent,
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT,
        )
        val summaryNotification = NotificationCompat.Builder(this, parsed.channelId)
            .setSmallIcon(R.drawable.ic_notification)
            .setContentTitle("Kamu Fırsat")
            .setContentText(parsed.title)
            .setStyle(
                NotificationCompat.InboxStyle()
                    .setSummaryText("Kamu Fırsat bildirimleri")
                    .addLine(parsed.title),
            )
            .setPriority(priority)
            .setAutoCancel(true)
            .setGroup(GROUP_KEY_UPDATES)
            .setGroupSummary(true)
            .setGroupAlertBehavior(NotificationCompat.GROUP_ALERT_CHILDREN)
            .setContentIntent(summaryPendingIntent)
            .build()

        try {
            val manager = NotificationManagerCompat.from(this)
            manager.notify(notificationId, notification)
            manager.notify(SUMMARY_NOTIFICATION_ID, summaryNotification)
        } catch (_: SecurityException) {
            // İzin çalışma zamanında kapatıldıysa sessizce çık
        }
    }

    override fun onDestroy() {
        super.onDestroy()
        serviceScope.cancel()
    }

    companion object {
        const val GROUP_KEY_UPDATES = "com.kamufirsat.app.UPDATES_GROUP"
        private const val SUMMARY_NOTIFICATION_ID = 9001
    }
}
