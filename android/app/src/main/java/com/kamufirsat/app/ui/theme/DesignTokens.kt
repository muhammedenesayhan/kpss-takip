package com.kamufirsat.app.ui.theme

import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp

/**
 * DESIGN.md v3.0 boşluk, köşe yuvarlaklığı ve kenarlık token'ları (border-first 4dp ölçeği).
 */
object KamuFirsatTokens {
    // Spacing scale (4dp grid)
    val SpaceXs = 4.dp
    val SpaceSm = 8.dp
    val SpaceMd = 12.dp
    val SpaceLg = 16.dp
    val SpaceXl = 24.dp
    val SpaceXxl = 32.dp

    // Radii
    val RadiusBadge = 8.dp
    val RadiusButton = 12.dp
    val RadiusInput = 14.dp
    val RadiusCard = 16.dp
    val RadiusSheet = 24.dp

    // Borders
    val BorderHairline = 1.dp
    val BorderEmphasis = 1.5.dp

    // Component dimensions
    val TouchTargetMin = 48.dp
    val MonogramSize = 44.dp
}

val KamuFirsatShapes = Shapes(
    extraSmall = RoundedCornerShape(KamuFirsatTokens.RadiusBadge),
    small = RoundedCornerShape(KamuFirsatTokens.RadiusBadge),
    medium = RoundedCornerShape(KamuFirsatTokens.RadiusButton),
    large = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
    extraLarge = RoundedCornerShape(KamuFirsatTokens.RadiusSheet),
)

/**
 * DESIGN.md v3.0 genişletilmiş yüzey ve semantik durum renk token'ları.
 * Açık, Koyu (Linear Slate) ve Saf Siyah (AMOLED OLED) modları için tam WCAG 2.1 AA kontrast sağlar.
 */
@Immutable
data class KamuFirsatExtendedColors(
    val surfaceElevated: Color,
    val surfaceSubtle: Color,
    val hairline: Color,
    val borderStrong: Color,
    val textMuted: Color,
    val statusPositive: Color,
    val statusPositiveSoft: Color,
    val statusWarning: Color,
    val statusWarningSoft: Color,
    val statusUrgent: Color,
    val statusUrgentSoft: Color,
    val statusNeutral: Color,
    val statusNeutralSoft: Color,
    val isPureBlack: Boolean,
    val isDark: Boolean,
)

val LocalKamuFirsatExtendedColors = staticCompositionLocalOf {
    KamuFirsatColors.extendedColorsFor(SurfaceMode.LIGHT, warmLight = false)
}

/**
 * Aktif tema modunun genişletilmiş DESIGN.md renk token'larına hızlı erişim.
 */
val MaterialTheme.kamuColors: KamuFirsatExtendedColors
    @Composable
    @ReadOnlyComposable
    get() = LocalKamuFirsatExtendedColors.current
