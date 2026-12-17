package com.kamufirsat.app.core.ads

/**
 * Geçiş (interstitial) reklam gösterim sıklığı ve oturum üst sınırı kuralları.
 */
data class AdPolicy(
    val interstitialEveryNOpens: Int = 4,
    val interstitialCooldownMs: Long = 180_000L,
    val maxInterstitialsPerSession: Int = 3,
) {
    init {
        require(interstitialEveryNOpens >= 1) {
            "interstitialEveryNOpens en az 1 olmalıdır (verilen: $interstitialEveryNOpens)."
        }
        require(interstitialCooldownMs >= 0L) {
            "interstitialCooldownMs negatif olamaz (verilen: $interstitialCooldownMs)."
        }
        require(maxInterstitialsPerSession >= 0) {
            "maxInterstitialsPerSession negatif olamaz (verilen: $maxInterstitialsPerSession)."
        }
    }
}

/**
 * Resmi Google AdMob test kimlikleri ve varsayılan reklam politikası.
 */
object AdConfig {
    const val TEST_APP_ID: String = "ca-app-pub-3940256099942544~3347511713"
    const val TEST_BANNER_UNIT_ID: String = "ca-app-pub-3940256099942544/9214589741"
    const val TEST_INTERSTITIAL_UNIT_ID: String = "ca-app-pub-3940256099942544/1033173712"

    val defaultPolicy: AdPolicy = AdPolicy()

    private val APP_ID_REGEX = Regex("""^ca-app-pub-\d{16}~\d{10}$""")
    private val AD_UNIT_ID_REGEX = Regex("""^ca-app-pub-\d{16}/\d{10}$""")

    fun isTestAdUnitId(unitId: String): Boolean =
        unitId == TEST_BANNER_UNIT_ID || unitId == TEST_INTERSTITIAL_UNIT_ID

    fun isValidAppId(appId: String): Boolean = APP_ID_REGEX.matches(appId.trim())

    fun isValidAdUnitId(unitId: String): Boolean = AD_UNIT_ID_REGEX.matches(unitId.trim())
}
