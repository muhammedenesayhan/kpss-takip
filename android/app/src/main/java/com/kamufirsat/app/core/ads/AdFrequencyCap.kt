package com.kamufirsat.app.core.ads

/**
 * İlan detayı açılışlarında geçiş reklamı sıklığını sınırlayan iş parçacığı güvenli sayaç.
 *
 * Kural:
 * - Yalnızca her N'inci açılışta (`openCount % interstitialEveryNOpens == 0`) izin verir.
 * - Önceki gösterimden itibaren en az `interstitialCooldownMs` geçmiş olmalıdır.
 * - Oturum başına `maxInterstitialsPerSession` üst sınırı aşılmaz.
 */
class AdFrequencyCap(
    private val policy: AdPolicy = AdConfig.defaultPolicy,
    private val nowMs: () -> Long = { System.currentTimeMillis() },
) {
    private val lock = Any()
    private var openCount: Int = 0
    private var shownCount: Int = 0
    private var lastShownAtMs: Long? = null

    val currentOpenCount: Int
        get() = synchronized(lock) { openCount }

    val currentShownCount: Int
        get() = synchronized(lock) { shownCount }

    /**
     * Bir ilan detayı açılışını kaydeder ve bu açılışta geçiş reklamı gösterilip
     * gösterilemeyeceğini döner.
     */
    fun recordListingDetailOpen(): Boolean = synchronized(lock) {
        openCount += 1
        if (policy.maxInterstitialsPerSession <= 0) return@synchronized false
        if (shownCount >= policy.maxInterstitialsPerSession) return@synchronized false
        if (openCount % policy.interstitialEveryNOpens != 0) return@synchronized false

        val lastShown = lastShownAtMs ?: return@synchronized true
        val elapsed = nowMs() - lastShown
        elapsed >= policy.interstitialCooldownMs
    }

    /**
     * Geçiş reklamının fiilen gösterildiğini işaretler ve soğuma (cooldown) sayacını başlatır.
     */
    fun markShown() = synchronized(lock) {
        shownCount += 1
        lastShownAtMs = nowMs()
    }

    /**
     * Oturum sayaçlarını sıfırlar.
     */
    fun reset() = synchronized(lock) {
        openCount = 0
        shownCount = 0
        lastShownAtMs = null
    }
}
