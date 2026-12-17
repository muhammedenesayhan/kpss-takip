package com.kamufirsat.app

import android.app.Application
import coil.ImageLoader
import coil.ImageLoaderFactory
import coil.decode.SvgDecoder
import coil.disk.DiskCache
import coil.memory.MemoryCache
import com.kamufirsat.app.core.di.AppContainer
import com.kamufirsat.app.core.push.FirebaseRuntimeHelper
import com.kamufirsat.app.core.push.NotificationChannels
import com.kamufirsat.app.core.sync.SyncScheduler
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch
import okhttp3.Dispatcher
import okhttp3.OkHttpClient
import java.util.concurrent.TimeUnit

class KamuFirsatApplication : Application(), ImageLoaderFactory {
    lateinit var container: AppContainer
        private set

    private val appScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    override fun newImageLoader(): ImageLoader {
        // Wikimedia CDN ani paralel isteklerde HTTP 429 döndürebildiği için host başına
        // eşzamanlı bağlantı sayısı 2 ile sınırlandırılır, 429/503'te kısa bekleme ile 1 kez
        // yeniden denenir ve indirilen logolar cihazda 25 MB kalıcı disk önbelleğinde saklanır.
        val logoDispatcher = Dispatcher().apply {
            maxRequests = 16
            maxRequestsPerHost = 2
        }
        val logoClient = OkHttpClient.Builder()
            .dispatcher(logoDispatcher)
            .connectTimeout(15L, TimeUnit.SECONDS)
            .readTimeout(20L, TimeUnit.SECONDS)
            .retryOnConnectionFailure(true)
            .addInterceptor { chain ->
                val request = chain.request().newBuilder()
                    .header(
                        "User-Agent",
                        "KamuFirsatAndroid/${BuildConfig.VERSION_NAME} (https://kamu-firsat-api.onrender.com)",
                    )
                    .build()
                var response = chain.proceed(request)
                if (response.code == 429 || response.code == 503) {
                    val retryAfterSec = response.header("Retry-After")?.toLongOrNull()
                    val waitMs = ((retryAfterSec ?: 1L) * 1000L).coerceIn(500L, 2500L)
                    response.close()
                    try {
                        Thread.sleep(waitMs)
                    } catch (_: InterruptedException) {
                        Thread.currentThread().interrupt()
                    }
                    response = chain.proceed(request)
                }
                response
            }
            .build()
        return ImageLoader.Builder(this)
            .okHttpClient(logoClient)
            .memoryCache {
                MemoryCache.Builder(this)
                    .maxSizePercent(0.20)
                    .build()
            }
            .diskCache {
                DiskCache.Builder()
                    .directory(cacheDir.resolve("institution_logos"))
                    .maxSizeBytes(25L * 1024L * 1024L)
                    .build()
            }
            .respectCacheHeaders(false)
            .components {
                add(SvgDecoder.Factory())
            }
            .crossfade(true)
            .build()
    }

    override fun onCreate() {
        super.onCreate()
        container = AppContainer(this)

        // 1) Backend Aşama 4.2 ile uyumlu 4 Android Bildirim Kanalını idempotent oluştur
        NotificationChannels.ensureCreated(this)

        // 2) 6 saatlik pil dostu WorkManager delta senkronizasyonunu zamanla
        SyncScheduler.schedulePeriodicSync(this)

        // 3) FirebaseApp başlatılmışsa (google-services.json varsa) mevcut FCM token'ı güvenle senkronize et;
        //    yoksa uygulama çökmeden degraded modda çalışmaya devam eder.
        FirebaseRuntimeHelper.fetchCurrentTokenIfAvailable(this) { token ->
            appScope.launch {
                try {
                    container.devicePushRegistrar.onNewFcmToken(token)
                } catch (_: Throwable) {
                    // Başlangıç token senkronizasyon hatası uygulamayı etkilemez
                }
            }
        }
    }
}
