package com.kamufirsat.app.core.preferences

import android.content.Context
import android.content.SharedPreferences
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

/**
 * Uygulama tema tercihi (Sistem / Açık / Koyu / Saf Siyah OLED).
 */
enum class ThemeMode(
    val key: String,
    val label: String,
) {
    SYSTEM("system", "Sistem"),
    LIGHT("light", "Açık"),
    DARK("dark", "Koyu"),
    AMOLED_BLACK("amoled_black", "Saf Siyah"),
    ;

    companion object {
        fun fromKey(key: String?): ThemeMode =
            entries.firstOrNull { it.key.equals(key?.trim(), ignoreCase = true) } ?: SYSTEM
    }
}

/**
 * DESIGN.md v3.0 küratörlü kurumsal renk paletleri (tümü WCAG 2.1 AA).
 */
enum class AccentPalette(
    val key: String,
    val label: String,
    val subtitle: String,
) {
    CIVIC_COBALT(
        key = "civic_cobalt",
        label = "Kurumsal Kobalt",
        subtitle = "Güven veren lacivert-kobalt",
    ),
    EMERALD_TEAL(
        key = "emerald_teal",
        label = "Zümrüt Yeşil",
        subtitle = "Sakin ve odaklanmış ton",
    ),
    EDITORIAL_SLATE(
        key = "editorial_slate",
        label = "Editoryal Grafit",
        subtitle = "Minimalist monokrom",
    ),
    WARM_TERRACOTTA(
        key = "warm_terracotta",
        label = "Anadolu Bakır",
        subtitle = "Sıcak editoryal vurgu",
    ),
    ;

    companion object {
        fun fromKey(key: String?): AccentPalette =
            entries.firstOrNull { it.key.equals(key?.trim(), ignoreCase = true) } ?: CIVIC_COBALT
    }
}

/**
 * Hesap gerektirmeden cihazda tutulan yerel aday profili ve hızlı filtre tercihleri.
 */
data class LocalUserProfile(
    val kpssType: String? = null,
    val kpssScore: Double? = null,
    val preferredCity: String? = null,
    val includeNationwide: Boolean = true,
    val includeSpecial: Boolean = true,
) {
    val hasAnyPreference: Boolean
        get() = !kpssType.isNullOrBlank() || kpssScore != null || !preferredCity.isNullOrBlank()

    fun normalized(): LocalUserProfile = copy(
        kpssType = kpssType?.trim()?.takeIf { it.isNotEmpty() },
        kpssScore = kpssScore?.takeIf { !it.isNaN() && !it.isInfinite() }?.coerceIn(0.0, 100.0),
        preferredCity = preferredCity?.trim()?.takeIf { it.isNotEmpty() },
    )
}

/**
 * Tema, renk paleti, ilk kurulum (onboarding) ve yerel profil tercihlerini yöneten depo arayüzü.
 */
interface AppPreferencesStore {
    val themeMode: StateFlow<ThemeMode>
    val accentPalette: StateFlow<AccentPalette>
    val onboardingCompleted: StateFlow<Boolean>
    val localProfile: StateFlow<LocalUserProfile>

    fun setThemeMode(mode: ThemeMode)
    fun setAccentPalette(palette: AccentPalette)
    fun setOnboardingCompleted(completed: Boolean)
    fun saveLocalProfile(profile: LocalUserProfile)
    fun clearLocalProfile()
}

/**
 * SharedPreferences tabanlı kalıcı uygulama tercih deposu.
 * Hassas kimlik bilgisi veya oturum anahtarı saklamaz (yalnızca UI ve yerel filtre tercihleri).
 */
class SharedPreferencesAppPreferencesStore(
    context: Context,
) : AppPreferencesStore {

    private val prefs: SharedPreferences = context.applicationContext.getSharedPreferences(
        PREFS_NAME,
        Context.MODE_PRIVATE,
    )

    private val _themeMode = MutableStateFlow(readThemeMode())
    override val themeMode: StateFlow<ThemeMode> = _themeMode.asStateFlow()

    private val _accentPalette = MutableStateFlow(readAccentPalette())
    override val accentPalette: StateFlow<AccentPalette> = _accentPalette.asStateFlow()

    private val _onboardingCompleted = MutableStateFlow(readOnboardingCompleted())
    override val onboardingCompleted: StateFlow<Boolean> = _onboardingCompleted.asStateFlow()

    private val _localProfile = MutableStateFlow(readLocalProfile())
    override val localProfile: StateFlow<LocalUserProfile> = _localProfile.asStateFlow()

    override fun setThemeMode(mode: ThemeMode) {
        prefs.edit().putString(KEY_THEME_MODE, mode.key).apply()
        _themeMode.value = mode
    }

    override fun setAccentPalette(palette: AccentPalette) {
        prefs.edit().putString(KEY_ACCENT_PALETTE, palette.key).apply()
        _accentPalette.value = palette
    }

    override fun setOnboardingCompleted(completed: Boolean) {
        prefs.edit().putBoolean(KEY_ONBOARDING_COMPLETED, completed).apply()
        _onboardingCompleted.value = completed
    }

    override fun saveLocalProfile(profile: LocalUserProfile) {
        val clean = profile.normalized()
        prefs.edit().apply {
            if (clean.kpssType != null) {
                putString(KEY_PROFILE_KPSS_TYPE, clean.kpssType)
            } else {
                remove(KEY_PROFILE_KPSS_TYPE)
            }
            if (clean.kpssScore != null) {
                putString(KEY_PROFILE_KPSS_SCORE, clean.kpssScore.toString())
            } else {
                remove(KEY_PROFILE_KPSS_SCORE)
            }
            if (clean.preferredCity != null) {
                putString(KEY_PROFILE_PREFERRED_CITY, clean.preferredCity)
            } else {
                remove(KEY_PROFILE_PREFERRED_CITY)
            }
            putBoolean(KEY_PROFILE_INCLUDE_NATIONWIDE, clean.includeNationwide)
            putBoolean(KEY_PROFILE_INCLUDE_SPECIAL, clean.includeSpecial)
        }.apply()
        _localProfile.value = clean
    }

    override fun clearLocalProfile() {
        prefs.edit()
            .remove(KEY_PROFILE_KPSS_TYPE)
            .remove(KEY_PROFILE_KPSS_SCORE)
            .remove(KEY_PROFILE_PREFERRED_CITY)
            .remove(KEY_PROFILE_INCLUDE_NATIONWIDE)
            .remove(KEY_PROFILE_INCLUDE_SPECIAL)
            .apply()
        _localProfile.value = LocalUserProfile()
    }

    private fun readThemeMode(): ThemeMode =
        ThemeMode.fromKey(prefs.getString(KEY_THEME_MODE, ThemeMode.SYSTEM.key))

    private fun readAccentPalette(): AccentPalette =
        AccentPalette.fromKey(prefs.getString(KEY_ACCENT_PALETTE, AccentPalette.CIVIC_COBALT.key))

    private fun readOnboardingCompleted(): Boolean =
        prefs.getBoolean(KEY_ONBOARDING_COMPLETED, false)

    private fun readLocalProfile(): LocalUserProfile = LocalUserProfile(
        kpssType = prefs.getString(KEY_PROFILE_KPSS_TYPE, null)?.trim()?.takeIf { it.isNotEmpty() },
        kpssScore = prefs.getString(KEY_PROFILE_KPSS_SCORE, null)?.toDoubleOrNull()?.coerceIn(0.0, 100.0),
        preferredCity = prefs.getString(KEY_PROFILE_PREFERRED_CITY, null)?.trim()?.takeIf { it.isNotEmpty() },
        includeNationwide = prefs.getBoolean(KEY_PROFILE_INCLUDE_NATIONWIDE, true),
        includeSpecial = prefs.getBoolean(KEY_PROFILE_INCLUDE_SPECIAL, true),
    )

    companion object {
        const val PREFS_NAME = "kamu_firsat_app_prefs"

        private const val KEY_THEME_MODE = "theme_mode"
        private const val KEY_ACCENT_PALETTE = "accent_palette"
        private const val KEY_ONBOARDING_COMPLETED = "onboarding_completed"
        private const val KEY_PROFILE_KPSS_TYPE = "profile_kpss_type"
        private const val KEY_PROFILE_KPSS_SCORE = "profile_kpss_score"
        private const val KEY_PROFILE_PREFERRED_CITY = "profile_preferred_city"
        private const val KEY_PROFILE_INCLUDE_NATIONWIDE = "profile_include_nationwide"
        private const val KEY_PROFILE_INCLUDE_SPECIAL = "profile_include_special"
    }
}

/**
 * JVM birim testleri için bellek içi [AppPreferencesStore] gerçeklemesi.
 */
class InMemoryAppPreferencesStore(
    initialThemeMode: ThemeMode = ThemeMode.SYSTEM,
    initialOnboardingCompleted: Boolean = true,
    initialProfile: LocalUserProfile = LocalUserProfile(),
    initialAccentPalette: AccentPalette = AccentPalette.CIVIC_COBALT,
) : AppPreferencesStore {

    private val _themeMode = MutableStateFlow(initialThemeMode)
    override val themeMode: StateFlow<ThemeMode> = _themeMode.asStateFlow()

    private val _accentPalette = MutableStateFlow(initialAccentPalette)
    override val accentPalette: StateFlow<AccentPalette> = _accentPalette.asStateFlow()

    private val _onboardingCompleted = MutableStateFlow(initialOnboardingCompleted)
    override val onboardingCompleted: StateFlow<Boolean> = _onboardingCompleted.asStateFlow()

    private val _localProfile = MutableStateFlow(initialProfile.normalized())
    override val localProfile: StateFlow<LocalUserProfile> = _localProfile.asStateFlow()

    override fun setThemeMode(mode: ThemeMode) {
        _themeMode.value = mode
    }

    override fun setAccentPalette(palette: AccentPalette) {
        _accentPalette.value = palette
    }

    override fun setOnboardingCompleted(completed: Boolean) {
        _onboardingCompleted.value = completed
    }

    override fun saveLocalProfile(profile: LocalUserProfile) {
        _localProfile.value = profile.normalized()
    }

    override fun clearLocalProfile() {
        _localProfile.value = LocalUserProfile()
    }
}
