package com.kamufirsat.app

import android.app.Application
import coil.ImageLoader
import coil.ImageLoaderFactory
import coil.decode.SvgDecoder
import com.kamufirsat.app.core.di.AppContainer
import com.kamufirsat.app.core.push.FirebaseRuntimeHelper
import com.kamufirsat.app.core.push.NotificationChannels
import com.kamufirsat.app.core.sync.SyncScheduler
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch
import okhttp3.OkHttpClient

class KamuFirsatApplication : Application(), ImageLoaderFactory {
    lateinit var container: AppContainer
        private set

    private val appScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    override fun newImageLoader(): ImageLoader {
        val logoClient = OkHttpClient.Builder()
            .addInterceptor { chain ->
                val request = chain.request().newBuilder()
                    .header(
                        "User-Agent",
                        "KamuFirsatAndroid/${BuildConfig.VERSION_NAME} (https://kamufirsat.app)",
                    )
                    .build()
                chain.proceed(request)
            }
            .build()
        return ImageLoader.Builder(this)
            .okHttpClient(logoClient)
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
