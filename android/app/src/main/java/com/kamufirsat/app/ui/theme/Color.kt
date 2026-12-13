package com.kamufirsat.app.ui.theme

import androidx.compose.material3.ColorScheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Immutable
import androidx.compose.ui.graphics.Color
import com.kamufirsat.app.core.preferences.AccentPalette

/**
 * Somut yüzey modları (Sistem tercihi çözümlendikten sonra elde edilen 3 yüzey merdiveni).
 */
enum class SurfaceMode {
    LIGHT,
    DARK,
    AMOLED_BLACK,
}

/**
 * Ayarlar ekranındaki palet seçim kartları için 3-renkli önizleme daireleri.
 */
@Immutable
data class PalettePreviewSwatches(
    val previewPrimary: Color,
    val previewSoft: Color,
    val previewAccent: Color,
)

@Immutable
private data class SurfaceTokens(
    val canvas: Color,
    val surface: Color,
    val surfaceSubtle: Color,
    val surfaceElevated: Color,
    val hairline: Color,
    val borderStrong: Color,
    val textPrimary: Color,
    val textSecondary: Color,
    val textMuted: Color,
)

@Immutable
private data class StatusTokens(
    val positive: Color,
    val onPositive: Color,
    val positiveSoft: Color,
    val warning: Color,
    val onWarning: Color,
    val warningSoft: Color,
    val urgent: Color,
    val onUrgent: Color,
    val urgentSoft: Color,
    val neutral: Color,
    val neutralSoft: Color,
)

@Immutable
private data class AccentTokens(
    val primary: Color,
    val onPrimary: Color,
    val soft: Color,
    val onSoft: Color,
)

/**
 * DESIGN.md v3.0 renk token'ları:
 * - 3 somut yüzey merdiveni (Açık, Sıcak Açık, Koyu Linear Slate, Saf Siyah AMOLED OLED)
 * - 4 küratörlü imza renk paleti (WCAG 2.1 AA >= 4.5:1)
 * - Paletten bağımsız sabit semantik durum renkleri
 */
object KamuFirsatColors {
    // --- Light surface ladder (editorial cool off-white) ---
    val LightCanvas = Color(0xFFF7F8FA)
    val LightSurface = Color(0xFFFFFFFF)
    val LightSurfaceSubtle = Color(0xFFF1F4F8)
    val LightSurfaceElevated = Color(0xFFFFFFFF)
    val LightBorderHairline = Color(0xFFE2E8F0)
    val LightBorderStrong = Color(0xFFCBD5E1)
    val LightTextPrimary = Color(0xFF0F172A)
    val LightTextSecondary = Color(0xFF475569)
    val LightTextMuted = Color(0xFF59677B)

    // --- Warm Light surface ladder (Anadolu Bakır light mode) ---
    val WarmLightCanvas = Color(0xFFFAF8F5)
    val WarmLightSurface = Color(0xFFFFFFFF)
    val WarmLightSurfaceSubtle = Color(0xFFF3EFE9)
    val WarmLightSurfaceElevated = Color(0xFFFFFFFF)
    val WarmLightBorderHairline = Color(0xFFE7E0D6)
    val WarmLightBorderStrong = Color(0xFFD4C8B8)
    val WarmLightTextPrimary = Color(0xFF1C1917)
    val WarmLightTextSecondary = Color(0xFF57534E)
    val WarmLightTextMuted = Color(0xFF6B635B)

    // --- Dark surface ladder (Linear deep slate) ---
    val DarkCanvas = Color(0xFF0B111E)
    val DarkSurface = Color(0xFF131B2E)
    val DarkSurfaceSubtle = Color(0xFF1A243B)
    val DarkSurfaceElevated = Color(0xFF1E2A45)
    val DarkBorderHairline = Color(0xFF25334F)
    val DarkBorderStrong = Color(0xFF36496E)
    val DarkTextPrimary = Color(0xFFF1F5F9)
    val DarkTextSecondary = Color(0xFFCBD5E1)
    val DarkTextMuted = Color(0xFF94A3B8)

    // --- AMOLED Pure Black surface ladder (Vercel / Raycast true OLED) ---
    val AmoledCanvas = Color(0xFF000000)
    val AmoledSurface = Color(0xFF0A0A0D)
    val AmoledSurfaceSubtle = Color(0xFF131318)
    val AmoledSurfaceElevated = Color(0xFF18181F)
    val AmoledBorderHairline = Color(0xFF1F1F26)
    val AmoledBorderStrong = Color(0xFF32323D)
    val AmoledTextPrimary = Color(0xFFF4F4F6)
    val AmoledTextSecondary = Color(0xFFB8BAC2)
    val AmoledTextMuted = Color(0xFF8E9099)

    // --- Semantic status tokens (Light) ---
    val LightPositive = Color(0xFF047857)
    val LightOnPositive = Color(0xFFFFFFFF)
    val LightPositiveSoft = Color(0xFFECFDF5)
    val LightWarning = Color(0xFF92400E)
    val LightOnWarning = Color(0xFFFFFFFF)
    val LightWarningSoft = Color(0xFFFEF3C7)
    val LightUrgent = Color(0xFFB91C1C)
    val LightOnUrgent = Color(0xFFFFFFFF)
    val LightUrgentSoft = Color(0xFFFEF2F2)
    val LightNeutral = Color(0xFF475569)
    val LightNeutralSoft = Color(0xFFF1F5F9)

    // --- Semantic status tokens (Dark) ---
    val DarkPositive = Color(0xFF34D399)
    val DarkOnPositive = Color(0xFF022C22)
    val DarkPositiveSoft = Color(0xFF0D2F24)
    val DarkWarning = Color(0xFFFBBF24)
    val DarkOnWarning = Color(0xFF2E1603)
    val DarkWarningSoft = Color(0xFF3B2409)
    val DarkUrgent = Color(0xFFFCA5A5)
    val DarkOnUrgent = Color(0xFF3B0A0A)
    val DarkUrgentSoft = Color(0xFF45151A)
    val DarkNeutral = Color(0xFFCBD5E1)
    val DarkNeutralSoft = Color(0xFF1E293B)

    // --- Semantic status tokens (AMOLED Pure Black) ---
    val AmoledPositive = Color(0xFF34D399)
    val AmoledOnPositive = Color(0xFF022C22)
    val AmoledPositiveSoft = Color(0xFF09221A)
    val AmoledWarning = Color(0xFFFBBF24)
    val AmoledOnWarning = Color(0xFF2E1603)
    val AmoledWarningSoft = Color(0xFF2D1A05)
    val AmoledUrgent = Color(0xFFFCA5A5)
    val AmoledOnUrgent = Color(0xFF3B0A0A)
    val AmoledUrgentSoft = Color(0xFF361013)
    val AmoledNeutral = Color(0xFFC4C6CE)
    val AmoledNeutralSoft = Color(0xFF18181F)

    private val LightSurfaceSet = SurfaceTokens(
        canvas = LightCanvas,
        surface = LightSurface,
        surfaceSubtle = LightSurfaceSubtle,
        surfaceElevated = LightSurfaceElevated,
        hairline = LightBorderHairline,
        borderStrong = LightBorderStrong,
        textPrimary = LightTextPrimary,
        textSecondary = LightTextSecondary,
        textMuted = LightTextMuted,
    )

    private val WarmLightSurfaceSet = SurfaceTokens(
        canvas = WarmLightCanvas,
        surface = WarmLightSurface,
        surfaceSubtle = WarmLightSurfaceSubtle,
        surfaceElevated = WarmLightSurfaceElevated,
        hairline = WarmLightBorderHairline,
        borderStrong = WarmLightBorderStrong,
        textPrimary = WarmLightTextPrimary,
        textSecondary = WarmLightTextSecondary,
        textMuted = WarmLightTextMuted,
    )

    private val DarkSurfaceSet = SurfaceTokens(
        canvas = DarkCanvas,
        surface = DarkSurface,
        surfaceSubtle = DarkSurfaceSubtle,
        surfaceElevated = DarkSurfaceElevated,
        hairline = DarkBorderHairline,
        borderStrong = DarkBorderStrong,
        textPrimary = DarkTextPrimary,
        textSecondary = DarkTextSecondary,
        textMuted = DarkTextMuted,
    )

    private val AmoledSurfaceSet = SurfaceTokens(
        canvas = AmoledCanvas,
        surface = AmoledSurface,
        surfaceSubtle = AmoledSurfaceSubtle,
        surfaceElevated = AmoledSurfaceElevated,
        hairline = AmoledBorderHairline,
        borderStrong = AmoledBorderStrong,
        textPrimary = AmoledTextPrimary,
        textSecondary = AmoledTextSecondary,
        textMuted = AmoledTextMuted,
    )

    private val LightStatusSet = StatusTokens(
        positive = LightPositive,
        onPositive = LightOnPositive,
        positiveSoft = LightPositiveSoft,
        warning = LightWarning,
        onWarning = LightOnWarning,
        warningSoft = LightWarningSoft,
        urgent = LightUrgent,
        onUrgent = LightOnUrgent,
        urgentSoft = LightUrgentSoft,
        neutral = LightNeutral,
        neutralSoft = LightNeutralSoft,
    )

    private val DarkStatusSet = StatusTokens(
        positive = DarkPositive,
        onPositive = DarkOnPositive,
        positiveSoft = DarkPositiveSoft,
        warning = DarkWarning,
        onWarning = DarkOnWarning,
        warningSoft = DarkWarningSoft,
        urgent = DarkUrgent,
        onUrgent = DarkOnUrgent,
        urgentSoft = DarkUrgentSoft,
        neutral = DarkNeutral,
        neutralSoft = DarkNeutralSoft,
    )

    private val AmoledStatusSet = StatusTokens(
        positive = AmoledPositive,
        onPositive = AmoledOnPositive,
        positiveSoft = AmoledPositiveSoft,
        warning = AmoledWarning,
        onWarning = AmoledOnWarning,
        warningSoft = AmoledWarningSoft,
        urgent = AmoledUrgent,
        onUrgent = AmoledOnUrgent,
        urgentSoft = AmoledUrgentSoft,
        neutral = AmoledNeutral,
        neutralSoft = AmoledNeutralSoft,
    )

    fun previewSwatchesFor(palette: AccentPalette): PalettePreviewSwatches = when (palette) {
        AccentPalette.CIVIC_COBALT -> PalettePreviewSwatches(
            previewPrimary = Color(0xFF1D4ED8),
            previewSoft = Color(0xFFE8F0FE),
            previewAccent = Color(0xFF059669),
        )
        AccentPalette.EMERALD_TEAL -> PalettePreviewSwatches(
            previewPrimary = Color(0xFF0F766E),
            previewSoft = Color(0xFFE6F7F5),
            previewAccent = Color(0xFF2DD4BF),
        )
        AccentPalette.EDITORIAL_SLATE -> PalettePreviewSwatches(
            previewPrimary = Color(0xFF18181B),
            previewSoft = Color(0xFFECECF0),
            previewAccent = Color(0xFF2563EB),
        )
        AccentPalette.WARM_TERRACOTTA -> PalettePreviewSwatches(
            previewPrimary = Color(0xFFC2410C),
            previewSoft = Color(0xFFFAF8F5),
            previewAccent = Color(0xFFFB923C),
        )
    }

    private fun accentTokensFor(
        surfaceMode: SurfaceMode,
        palette: AccentPalette,
    ): AccentTokens = when (palette) {
        AccentPalette.CIVIC_COBALT -> when (surfaceMode) {
            SurfaceMode.LIGHT -> AccentTokens(
                primary = Color(0xFF1D4ED8),
                onPrimary = Color(0xFFFFFFFF),
                soft = Color(0xFFE8F0FE),
                onSoft = Color(0xFF1E3A8A),
            )
            SurfaceMode.DARK -> AccentTokens(
                primary = Color(0xFF60A5FA),
                onPrimary = Color(0xFF091E42),
                soft = Color(0xFF172B52),
                onSoft = Color(0xFFDBEAFE),
            )
            SurfaceMode.AMOLED_BLACK -> AccentTokens(
                primary = Color(0xFF60A5FA),
                onPrimary = Color(0xFF05132E),
                soft = Color(0xFF10203E),
                onSoft = Color(0xFFDBEAFE),
            )
        }

        AccentPalette.EMERALD_TEAL -> when (surfaceMode) {
            SurfaceMode.LIGHT -> AccentTokens(
                primary = Color(0xFF0F766E),
                onPrimary = Color(0xFFFFFFFF),
                soft = Color(0xFFE6F7F5),
                onSoft = Color(0xFF115E59),
            )
            SurfaceMode.DARK -> AccentTokens(
                primary = Color(0xFF2DD4BF),
                onPrimary = Color(0xFF042F2E),
                soft = Color(0xFF103335),
                onSoft = Color(0xFFCCFBF1),
            )
            SurfaceMode.AMOLED_BLACK -> AccentTokens(
                primary = Color(0xFF2DD4BF),
                onPrimary = Color(0xFF022423),
                soft = Color(0xFF0A2527),
                onSoft = Color(0xFFCCFBF1),
            )
        }

        AccentPalette.EDITORIAL_SLATE -> when (surfaceMode) {
            SurfaceMode.LIGHT -> AccentTokens(
                primary = Color(0xFF18181B),
                onPrimary = Color(0xFFFFFFFF),
                soft = Color(0xFFECECF0),
                onSoft = Color(0xFF18181B),
            )
            SurfaceMode.DARK -> AccentTokens(
                primary = Color(0xFFF4F4F5),
                onPrimary = Color(0xFF09090B),
                soft = Color(0xFF26262E),
                onSoft = Color(0xFFF4F4F5),
            )
            SurfaceMode.AMOLED_BLACK -> AccentTokens(
                primary = Color(0xFFF4F4F5),
                onPrimary = Color(0xFF000000),
                soft = Color(0xFF1B1B22),
                onSoft = Color(0xFFF4F4F5),
            )
        }

        AccentPalette.WARM_TERRACOTTA -> when (surfaceMode) {
            SurfaceMode.LIGHT -> AccentTokens(
                primary = Color(0xFFC2410C),
                onPrimary = Color(0xFFFFFFFF),
                soft = Color(0xFFFDECE4),
                onSoft = Color(0xFF9A3412),
            )
            SurfaceMode.DARK -> AccentTokens(
                primary = Color(0xFFFB923C),
                onPrimary = Color(0xFF2A1205),
                soft = Color(0xFF3D1F10),
                onSoft = Color(0xFFFFEDD5),
            )
            SurfaceMode.AMOLED_BLACK -> AccentTokens(
                primary = Color(0xFFFB923C),
                onPrimary = Color(0xFF220D03),
                soft = Color(0xFF2D150A),
                onSoft = Color(0xFFFFEDD5),
            )
        }
    }

    private fun surfaceTokensFor(
        surfaceMode: SurfaceMode,
        warmLight: Boolean,
    ): SurfaceTokens = when (surfaceMode) {
        SurfaceMode.LIGHT -> if (warmLight) WarmLightSurfaceSet else LightSurfaceSet
        SurfaceMode.DARK -> DarkSurfaceSet
        SurfaceMode.AMOLED_BLACK -> AmoledSurfaceSet
    }

    private fun statusTokensFor(surfaceMode: SurfaceMode): StatusTokens = when (surfaceMode) {
        SurfaceMode.LIGHT -> LightStatusSet
        SurfaceMode.DARK -> DarkStatusSet
        SurfaceMode.AMOLED_BLACK -> AmoledStatusSet
    }

    /**
     * Tüm 12 (3 yüzey modu × 4 palet) kombinasyon için Material 3 [ColorScheme] üretir.
     */
    fun colorSchemeFor(
        surfaceMode: SurfaceMode,
        accentPalette: AccentPalette,
    ): ColorScheme {
        val warmLight = surfaceMode == SurfaceMode.LIGHT && accentPalette == AccentPalette.WARM_TERRACOTTA
        val s = surfaceTokensFor(surfaceMode, warmLight = warmLight)
        val st = statusTokensFor(surfaceMode)
        val a = accentTokensFor(surfaceMode, accentPalette)

        return if (surfaceMode == SurfaceMode.LIGHT) {
            lightColorScheme(
                primary = a.primary,
                onPrimary = a.onPrimary,
                primaryContainer = a.soft,
                onPrimaryContainer = a.onSoft,
                secondary = st.positive,
                onSecondary = st.onPositive,
                secondaryContainer = st.positiveSoft,
                onSecondaryContainer = st.positive,
                tertiary = st.warning,
                onTertiary = st.onWarning,
                tertiaryContainer = st.warningSoft,
                onTertiaryContainer = st.warning,
                error = st.urgent,
                onError = st.onUrgent,
                errorContainer = st.urgentSoft,
                onErrorContainer = st.urgent,
                background = s.canvas,
                onBackground = s.textPrimary,
                surface = s.surface,
                onSurface = s.textPrimary,
                surfaceVariant = s.surfaceSubtle,
                onSurfaceVariant = s.textSecondary,
                surfaceContainerLowest = s.surface,
                surfaceContainerLow = s.canvas,
                surfaceContainer = s.surfaceSubtle,
                surfaceContainerHigh = s.surfaceElevated,
                surfaceContainerHighest = s.hairline,
                outline = s.borderStrong,
                outlineVariant = s.hairline,
            )
        } else {
            darkColorScheme(
                primary = a.primary,
                onPrimary = a.onPrimary,
                primaryContainer = a.soft,
                onPrimaryContainer = a.onSoft,
                secondary = st.positive,
                onSecondary = st.onPositive,
                secondaryContainer = st.positiveSoft,
                onSecondaryContainer = st.positive,
                tertiary = st.warning,
                onTertiary = st.onWarning,
                tertiaryContainer = st.warningSoft,
                onTertiaryContainer = st.warning,
                error = st.urgent,
                onError = st.onUrgent,
                errorContainer = st.urgentSoft,
                onErrorContainer = st.urgent,
                background = s.canvas,
                onBackground = s.textPrimary,
                surface = s.surface,
                onSurface = s.textPrimary,
                surfaceVariant = s.surfaceSubtle,
                onSurfaceVariant = s.textSecondary,
                surfaceContainerLowest = s.canvas,
                surfaceContainerLow = s.surface,
                surfaceContainer = s.surfaceSubtle,
                surfaceContainerHigh = s.surfaceElevated,
                surfaceContainerHighest = s.hairline,
                outline = s.borderStrong,
                outlineVariant = s.hairline,
            )
        }
    }

    /**
     * Aktif yüzey modu ve palet için genişletilmiş [KamuFirsatExtendedColors] setini üretir.
     */
    fun extendedColorsFor(
        surfaceMode: SurfaceMode,
        warmLight: Boolean = false,
    ): KamuFirsatExtendedColors {
        val s = surfaceTokensFor(surfaceMode, warmLight = warmLight)
        val st = statusTokensFor(surfaceMode)
        return KamuFirsatExtendedColors(
            surfaceElevated = s.surfaceElevated,
            surfaceSubtle = s.surfaceSubtle,
            hairline = s.hairline,
            borderStrong = s.borderStrong,
            textMuted = s.textMuted,
            statusPositive = st.positive,
            statusPositiveSoft = st.positiveSoft,
            statusWarning = st.warning,
            statusWarningSoft = st.warningSoft,
            statusUrgent = st.urgent,
            statusUrgentSoft = st.urgentSoft,
            statusNeutral = st.neutral,
            statusNeutralSoft = st.neutralSoft,
            isPureBlack = surfaceMode == SurfaceMode.AMOLED_BLACK,
            isDark = surfaceMode != SurfaceMode.LIGHT,
        )
    }

    fun extendedColorsFor(
        surfaceMode: SurfaceMode,
        accentPalette: AccentPalette,
    ): KamuFirsatExtendedColors = extendedColorsFor(
        surfaceMode = surfaceMode,
        warmLight = surfaceMode == SurfaceMode.LIGHT && accentPalette == AccentPalette.WARM_TERRACOTTA,
    )
}

val AccentPalette.previewSwatches: PalettePreviewSwatches
    get() = KamuFirsatColors.previewSwatchesFor(this)

val AccentPalette.previewPrimary: Color
    get() = previewSwatches.previewPrimary

val AccentPalette.previewSoft: Color
    get() = previewSwatches.previewSoft

val AccentPalette.previewAccent: Color
    get() = previewSwatches.previewAccent
