package com.kamufirsat.app.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import com.kamufirsat.app.core.preferences.AccentPalette
import com.kamufirsat.app.core.preferences.ThemeMode

/**
 * [ThemeMode] ve cihazın sistem koyu tema durumunu somut [SurfaceMode]'a çözümler.
 * Android UI bağımlılığı olmadan JVM birim testlerinde doğrudan doğrulanabilir.
 */
fun resolveSurfaceMode(
    themeMode: ThemeMode,
    systemDarkTheme: Boolean,
): SurfaceMode = when (themeMode) {
    ThemeMode.SYSTEM -> if (systemDarkTheme) SurfaceMode.DARK else SurfaceMode.LIGHT
    ThemeMode.LIGHT -> SurfaceMode.LIGHT
    ThemeMode.DARK -> SurfaceMode.DARK
    ThemeMode.AMOLED_BLACK -> SurfaceMode.AMOLED_BLACK
}

/**
 * Verilen [SurfaceMode] ve [AccentPalette] için tam Material 3 [ColorScheme] üretir.
 */
fun resolveColorScheme(
    surfaceMode: SurfaceMode,
    accentPalette: AccentPalette = AccentPalette.CIVIC_COBALT,
): ColorScheme = KamuFirsatColors.colorSchemeFor(
    surfaceMode = surfaceMode,
    accentPalette = accentPalette,
)

/**
 * Verilen [SurfaceMode] ve [AccentPalette] için genişletilmiş DESIGN.md renklerini üretir.
 */
fun resolveExtendedColors(
    surfaceMode: SurfaceMode,
    accentPalette: AccentPalette = AccentPalette.CIVIC_COBALT,
): KamuFirsatExtendedColors = KamuFirsatColors.extendedColorsFor(
    surfaceMode = surfaceMode,
    accentPalette = accentPalette,
)

/**
 * DESIGN.md v3.0 ana tema sarıcısı:
 * 4 tema modu (`SYSTEM`, `LIGHT`, `DARK`, `AMOLED_BLACK`) × 4 küratörlü renk paleti
 * ve gömülü `Plus Jakarta Sans` + `Inter` tipografisini uygular.
 */
@Composable
fun KamuFirsatTheme(
    themeMode: ThemeMode = ThemeMode.SYSTEM,
    accentPalette: AccentPalette = AccentPalette.CIVIC_COBALT,
    content: @Composable () -> Unit,
) {
    val systemDark = isSystemInDarkTheme()
    val surfaceMode = resolveSurfaceMode(themeMode = themeMode, systemDarkTheme = systemDark)
    val colorScheme = resolveColorScheme(surfaceMode = surfaceMode, accentPalette = accentPalette)
    val extendedColors = resolveExtendedColors(surfaceMode = surfaceMode, accentPalette = accentPalette)

    CompositionLocalProvider(LocalKamuFirsatExtendedColors provides extendedColors) {
        MaterialTheme(
            colorScheme = colorScheme,
            typography = KamuFirsatTypography,
            shapes = KamuFirsatShapes,
            content = content,
        )
    }
}

/**
 * Geriye dönük uyumluluk ve basit önizlemeler için açık/koyu boolean aşırı yüklemesi.
 */
@Composable
fun KamuFirsatTheme(
    darkTheme: Boolean,
    accentPalette: AccentPalette = AccentPalette.CIVIC_COBALT,
    content: @Composable () -> Unit,
) {
    KamuFirsatTheme(
        themeMode = if (darkTheme) ThemeMode.DARK else ThemeMode.LIGHT,
        accentPalette = accentPalette,
        content = content,
    )
}
