package com.kamufirsat.app.core.ads

import android.app.Activity
import android.content.Context
import com.google.android.gms.ads.MobileAds
import com.google.android.ump.ConsentInformation
import com.google.android.ump.ConsentRequestParameters
import com.google.android.ump.UserMessagingPlatform
import com.kamufirsat.app.BuildConfig
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import java.util.concurrent.atomic.AtomicBoolean

/**
 * Google UMP (User Messaging Platform) rıza yöneticisi ve MobileAds güvenli başlatıcısı.
 *
 * GÜVENLİK & DAYANIKLILIK:
 * - `BuildConfig.ADMOB_ENABLED == false` ise SDK başlatılmaz ve `canRequestAds` daima `false` kalır.
 * - Çevrimdışı durumlarda veya Play Services / UMP hatalarında sessizce geri çekilir; asla çökmez.
 * - `MobileAds.initialize` oturum başına en fazla bir kez arka plan iş parçacığında çağrılır.
 */
class AdConsentManager(
    context: Context,
    private val isAdsEnabled: Boolean = BuildConfig.ADMOB_ENABLED,
) {
    private val appContext: Context = context.applicationContext
    private val ioScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private val isMobileAdsInitialized = AtomicBoolean(false)

    private val _canRequestAds = MutableStateFlow(false)
    val canRequestAds: StateFlow<Boolean> = _canRequestAds.asStateFlow()

    private val _isPrivacyOptionsRequired = MutableStateFlow(false)
    val isPrivacyOptionsRequired: StateFlow<Boolean> = _isPrivacyOptionsRequired.asStateFlow()

    /**
     * UMP rıza bilgisini günceller, gerekirse rıza formunu gösterir ve izin verildiğinde
     * Google Mobile Ads SDK'sını bir kez başlatır.
     */
    fun requestConsentAndInitializeAds(activity: Activity) {
        if (!isAdsEnabled) {
            _canRequestAds.value = false
            _isPrivacyOptionsRequired.value = false
            return
        }

        try {
            val consentInfo = UserMessagingPlatform.getConsentInformation(activity)
            refreshStateFromConsentInfo(consentInfo)

            val params = ConsentRequestParameters.Builder()
                .setTagForUnderAgeOfConsent(false)
                .build()

            consentInfo.requestConsentInfoUpdate(
                activity,
                params,
                {
                    if (activity.isFinishing || activity.isDestroyed) {
                        refreshStateFromConsentInfo(consentInfo)
                        return@requestConsentInfoUpdate
                    }
                    try {
                        UserMessagingPlatform.loadAndShowConsentFormIfRequired(activity) { _ ->
                            refreshStateFromConsentInfo(consentInfo)
                        }
                    } catch (_: Throwable) {
                        refreshStateFromConsentInfo(consentInfo)
                    }
                },
                { _ ->
                    // Çevrimdışı veya UMP yapılandırma hatasında önceki rıza durumunu güvenle koru
                    refreshStateFromConsentInfo(consentInfo)
                },
            )
        } catch (_: Throwable) {
            _canRequestAds.value = false
            _isPrivacyOptionsRequired.value = false
        }
    }

    /**
     * Ayarlar ekranından kullanıcının reklam gizliliği / rıza tercihlerini güncellemesini sağlar.
     *
     * @param onComplete Hata varsa kısa Türkçe mesaj, başarıyla tamamlandıysa `null` döner.
     */
    fun showPrivacyOptionsForm(
        activity: Activity,
        onComplete: (String?) -> Unit,
    ) {
        if (!isAdsEnabled) {
            onComplete("Reklam servisi bu sürümde devre dışı.")
            return
        }
        if (activity.isFinishing || activity.isDestroyed) {
            onComplete("Gizlilik formu şu anda açılamadı.")
            return
        }

        try {
            val consentInfo = UserMessagingPlatform.getConsentInformation(activity)
            UserMessagingPlatform.showPrivacyOptionsForm(activity) { formError ->
                refreshStateFromConsentInfo(consentInfo)
                if (formError != null) {
                    onComplete(
                        formError.message?.takeIf { it.isNotBlank() }
                            ?: "Gizlilik tercihleri formu açılamadı.",
                    )
                } else {
                    onComplete(null)
                }
            }
        } catch (_: Throwable) {
            onComplete("Gizlilik tercihleri formu şu anda kullanılamıyor.")
        }
    }

    private fun refreshStateFromConsentInfo(consentInfo: ConsentInformation) {
        val allowed = try {
            isAdsEnabled && consentInfo.canRequestAds()
        } catch (_: Throwable) {
            false
        }
        val privacyRequired = try {
            isAdsEnabled &&
                consentInfo.privacyOptionsRequirementStatus ==
                ConsentInformation.PrivacyOptionsRequirementStatus.REQUIRED
        } catch (_: Throwable) {
            false
        }

        _isPrivacyOptionsRequired.value = privacyRequired
        if (allowed) {
            initializeMobileAdsOnce()
        }
        _canRequestAds.value = allowed
    }

    private fun initializeMobileAdsOnce() {
        if (!isMobileAdsInitialized.compareAndSet(false, true)) return
        ioScope.launch {
            try {
                MobileAds.initialize(appContext) {}
            } catch (_: Throwable) {
                isMobileAdsInitialized.set(false)
            }
        }
    }
}
