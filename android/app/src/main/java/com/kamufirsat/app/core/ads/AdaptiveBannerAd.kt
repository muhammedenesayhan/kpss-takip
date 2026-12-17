package com.kamufirsat.app.core.ads

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import com.google.android.gms.ads.AdListener
import com.google.android.gms.ads.AdRequest
import com.google.android.gms.ads.AdSize
import com.google.android.gms.ads.AdView
import com.google.android.gms.ads.LoadAdError
import com.kamufirsat.app.BuildConfig
import com.kamufirsat.app.ui.theme.KamuFirsatTokens

/**
 * Sabitlenebilir uyarlanabilir (anchored adaptive) AdMob banner bileşeni.
 *
 * DESIGN.md & UX KURALLARI:
 * - Reklam kapalıysa, UMP rızası yoksa, henüz yüklenmediyse veya hata alırsa `0.dp` yer kaplar
 *   (boş beyaz/siyah bant bırakmaz).
 * - Yüklendiğinde üstte ince `1.dp` hairline kenarlıkla temiz biçimde yerleşir.
 * - Yaşam döngüsü (`ON_PAUSE`, `ON_RESUME`, `onDispose`) otomatik yönetilir.
 */
@Composable
fun AdaptiveBannerAd(
    canRequestAds: Boolean,
    adUnitId: String = BuildConfig.ADMOB_BANNER_UNIT_ID,
    modifier: Modifier = Modifier,
) {
    if (!BuildConfig.ADMOB_ENABLED || !canRequestAds || adUnitId.isBlank()) {
        return
    }

    val context = LocalContext.current
    val lifecycleOwner = LocalLifecycleOwner.current
    val adWidthDp = LocalConfiguration.current.screenWidthDp.coerceAtLeast(320)

    var isLoaded by remember(adUnitId, adWidthDp) { mutableStateOf(false) }
    var hasFailed by remember(adUnitId, adWidthDp) { mutableStateOf(false) }

    val adView = remember(adUnitId, adWidthDp) {
        try {
            AdView(context).apply {
                setAdSize(
                    AdSize.getCurrentOrientationAnchoredAdaptiveBannerAdSize(
                        context,
                        adWidthDp,
                    ),
                )
                this.adUnitId = adUnitId
                adListener = object : AdListener() {
                    override fun onAdLoaded() {
                        isLoaded = true
                        hasFailed = false
                    }

                    override fun onAdFailedToLoad(error: LoadAdError) {
                        isLoaded = false
                        hasFailed = true
                    }
                }
                loadAd(AdRequest.Builder().build())
            }
        } catch (_: Throwable) {
            hasFailed = true
            null
        }
    }

    DisposableEffect(lifecycleOwner, adView) {
        val currentAdView = adView
        val observer = LifecycleEventObserver { _, event ->
            if (currentAdView == null) return@LifecycleEventObserver
            try {
                when (event) {
                    Lifecycle.Event.ON_RESUME -> currentAdView.resume()
                    Lifecycle.Event.ON_PAUSE -> currentAdView.pause()
                    else -> Unit
                }
            } catch (_: Throwable) {
                // SDK yaşam döngüsü hatalarını sessizce yoksay
            }
        }
        lifecycleOwner.lifecycle.addObserver(observer)
        onDispose {
            lifecycleOwner.lifecycle.removeObserver(observer)
            try {
                currentAdView?.destroy()
            } catch (_: Throwable) {
                // Temizleme hatasını sessizce yoksay
            }
        }
    }

    if (adView == null || hasFailed) {
        return
    }

    val containerModifier = if (isLoaded) {
        modifier
            .fillMaxWidth()
            .background(MaterialTheme.colorScheme.surface)
    } else {
        Modifier
            .fillMaxWidth()
            .height(0.dp)
    }

    Column(modifier = containerModifier) {
        if (isLoaded) {
            HorizontalDivider(
                thickness = KamuFirsatTokens.BorderHairline,
                color = MaterialTheme.colorScheme.outlineVariant,
            )
        }
        AndroidView(
            factory = { adView },
            modifier = Modifier.fillMaxWidth(),
        )
    }
}
