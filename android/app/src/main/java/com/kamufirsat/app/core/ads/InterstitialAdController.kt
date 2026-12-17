package com.kamufirsat.app.core.ads

import android.app.Activity
import android.content.Context
import com.google.android.gms.ads.AdError
import com.google.android.gms.ads.AdRequest
import com.google.android.gms.ads.FullScreenContentCallback
import com.google.android.gms.ads.LoadAdError
import com.google.android.gms.ads.interstitial.InterstitialAd
import com.google.android.gms.ads.interstitial.InterstitialAdLoadCallback
import com.kamufirsat.app.BuildConfig
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.launch

/**
 * İlan detayı açılışlarında [AdFrequencyCap] kurallarına uyarak geçiş (interstitial)
 * reklamı ön yükleyen ve güvenli biçimde gösteren kontrolcü.
 *
 * Kullanıcı akışını asla bekletmez: reklam hazır değilse, rıza yoksa veya hata oluşursa
 * sessizce devam eder.
 */
class InterstitialAdController(
    context: Context,
    private val adConsentManager: AdConsentManager,
    private val frequencyCap: AdFrequencyCap = AdFrequencyCap(),
    private val adUnitId: String = BuildConfig.ADMOB_INTERSTITIAL_UNIT_ID,
    private val isAdsEnabled: Boolean = BuildConfig.ADMOB_ENABLED,
) {
    private val appContext: Context = context.applicationContext
    private val mainScope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)

    @Volatile
    private var loadedAd: InterstitialAd? = null

    @Volatile
    private var isLoading: Boolean = false

    init {
        if (isAdsEnabled && adUnitId.isNotBlank()) {
            mainScope.launch {
                adConsentManager.canRequestAds.collectLatest { canRequest ->
                    if (canRequest) {
                        preload()
                    } else {
                        loadedAd = null
                    }
                }
            }
        }
    }

    /**
     * Rıza uygunsa ve hazır reklam yoksa arka planda bir sonraki geçiş reklamını ön yükler.
     */
    fun preload() {
        if (!isAdsEnabled || adUnitId.isBlank()) return
        if (!adConsentManager.canRequestAds.value) return
        if (loadedAd != null || isLoading) return

        mainScope.launch {
            if (loadedAd != null || isLoading || !adConsentManager.canRequestAds.value) return@launch
            isLoading = true
            try {
                InterstitialAd.load(
                    appContext,
                    adUnitId,
                    AdRequest.Builder().build(),
                    object : InterstitialAdLoadCallback() {
                        override fun onAdLoaded(interstitialAd: InterstitialAd) {
                            isLoading = false
                            loadedAd = interstitialAd
                        }

                        override fun onAdFailedToLoad(loadAdError: LoadAdError) {
                            isLoading = false
                            loadedAd = null
                        }
                    },
                )
            } catch (_: Throwable) {
                isLoading = false
                loadedAd = null
            }
        }
    }

    /**
     * Bir ilan detayı ekranı açıldığında çağrılır.
     * Sıklık sınırına uygunsa ve ön yüklenmiş reklam hazırsa reklamı gösterir; aksi halde
     * gezinmeyi engellemeden sessizce çıkar.
     */
    fun onListingDetailOpened(activity: Activity) {
        if (!isAdsEnabled || adUnitId.isBlank()) return
        if (!adConsentManager.canRequestAds.value) return

        val shouldShow = frequencyCap.recordListingDetailOpen()
        if (!shouldShow) {
            if (loadedAd == null) preload()
            return
        }

        val ad = loadedAd
        if (ad == null) {
            preload()
            return
        }
        if (activity.isFinishing || activity.isDestroyed) return

        loadedAd = null
        ad.fullScreenContentCallback = object : FullScreenContentCallback() {
            override fun onAdDismissedFullScreenContent() {
                preload()
            }

            override fun onAdFailedToShowFullScreenContent(adError: AdError) {
                preload()
            }
        }

        try {
            frequencyCap.markShown()
            ad.show(activity)
        } catch (_: Throwable) {
            preload()
        }
    }
}
