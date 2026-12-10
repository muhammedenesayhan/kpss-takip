package com.kamufirsat.app.core.sync

import android.content.Context
import androidx.work.Constraints
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequest
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import java.util.concurrent.TimeUnit

/**
 * 6 saatte bir yalnızca ağ bağlı ve pil düşük değilken çalışan periyodik delta sync zamanlayıcısı.
 */
object SyncScheduler {
    const val UNIQUE_WORK_NAME = "kamu_firsat_listings_delta_sync"
    const val SYNC_INTERVAL_HOURS = 6L

    fun buildConstraints(): Constraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.CONNECTED)
        .setRequiresBatteryNotLow(true)
        .build()

    fun buildPeriodicWorkRequest(): PeriodicWorkRequest =
        PeriodicWorkRequestBuilder<ListingsSyncWorker>(SYNC_INTERVAL_HOURS, TimeUnit.HOURS)
            .setConstraints(buildConstraints())
            .build()

    fun schedulePeriodicSync(context: Context) {
        try {
            WorkManager.getInstance(context.applicationContext).enqueueUniquePeriodicWork(
                UNIQUE_WORK_NAME,
                ExistingPeriodicWorkPolicy.KEEP,
                buildPeriodicWorkRequest(),
            )
        } catch (_: Throwable) {
            // Test veya kısıtlı ortamlarda WorkManager başlatılamazsa uygulama çökmez
        }
    }
}
