package com.kamufirsat.app.core.sync

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.ListenableWorker
import androidx.work.WorkerParameters
import com.kamufirsat.app.KamuFirsatApplication
import com.kamufirsat.app.core.network.ApiResult
import com.kamufirsat.app.data.repository.ListingsRepository

/**
 * Saf Kotlin/JVM test edilebilir WorkManager senkronizasyon yürütücüsü.
 *
 * - Başarıda [ListenableWorker.Result.success] döndürür.
 * - Geçici ağ veya 5xx/429 hatalarında en fazla [MAX_RETRIES] (3) kez [ListenableWorker.Result.retry]
 *   yapar; sonrasında pil tüketen sonsuz döngüye girmeden [ListenableWorker.Result.failure] döner.
 * - Kalıcı 4xx istemci hatalarında yeniden deneme yapmaz.
 */
object ListingsSyncRunner {
    const val MAX_RETRIES = 3

    suspend fun execute(
        listingsRepository: ListingsRepository,
        attemptCount: Int,
        maxRetries: Int = MAX_RETRIES,
    ): ListenableWorker.Result {
        return when (val result = listingsRepository.syncListingsDelta(tab = "all")) {
            is ApiResult.Success -> ListenableWorker.Result.success()
            is ApiResult.NetworkError -> {
                if (attemptCount < maxRetries) {
                    ListenableWorker.Result.retry()
                } else {
                    ListenableWorker.Result.failure()
                }
            }
            is ApiResult.Error -> {
                val transientHttp = result.error.httpCode >= 500 || result.error.httpCode == 429
                if (transientHttp && attemptCount < maxRetries) {
                    ListenableWorker.Result.retry()
                } else {
                    ListenableWorker.Result.failure()
                }
            }
        }
    }
}

/**
 * Pil dostu arka plan ilan delta senkronizasyon işçisi (`GET /api/v1/listings?updated_since=...`).
 */
class ListingsSyncWorker(
    appContext: Context,
    workerParams: WorkerParameters,
) : CoroutineWorker(appContext, workerParams) {

    override suspend fun doWork(): Result {
        val app = applicationContext as? KamuFirsatApplication ?: return Result.failure()
        return ListingsSyncRunner.execute(
            listingsRepository = app.container.listingsRepository,
            attemptCount = runAttemptCount,
        )
    }
}
