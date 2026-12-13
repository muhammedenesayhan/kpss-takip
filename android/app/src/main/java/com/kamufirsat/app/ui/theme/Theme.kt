package com.kamufirsat.app.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable

private val LightColors = lightColorScheme(
    primary = KamuFirsatColors.LightAccentPrimary,
    onPrimary = KamuFirsatColors.LightAccentOnPrimary,
    primaryContainer = KamuFirsatColors.LightAccentSoft,
    onPrimaryContainer = KamuFirsatColors.LightAccentOnSoft,
    secondary = KamuFirsatColors.LightPositive,
    onSecondary = KamuFirsatColors.LightAccentOnPrimary,
    secondaryContainer = KamuFirsatColors.LightPositiveSoft,
    onSecondaryContainer = KamuFirsatColors.LightPositive,
    tertiary = KamuFirsatColors.LightWarning,
    onTertiary = KamuFirsatColors.LightAccentOnPrimary,
    tertiaryContainer = KamuFirsatColors.LightWarningSoft,
    onTertiaryContainer = KamuFirsatColors.LightWarning,
    error = KamuFirsatColors.LightUrgent,
    onError = KamuFirsatColors.LightAccentOnPrimary,
    errorContainer = KamuFirsatColors.LightUrgentSoft,
    onErrorContainer = KamuFirsatColors.LightUrgent,
    background = KamuFirsatColors.LightCanvas,
    onBackground = KamuFirsatColors.LightTextPrimary,
    surface = KamuFirsatColors.LightSurface,
    onSurface = KamuFirsatColors.LightTextPrimary,
    surfaceVariant = KamuFirsatColors.LightSurfaceSubtle,
    onSurfaceVariant = KamuFirsatColors.LightTextSecondary,
    outline = KamuFirsatColors.LightBorderStrong,
    outlineVariant = KamuFirsatColors.LightBorderHairline,
)

private val DarkColors = darkColorScheme(
    primary = KamuFirsatColors.DarkAccentPrimary,
    onPrimary = KamuFirsatColors.DarkAccentOnPrimary,
    primaryContainer = KamuFirsatColors.DarkAccentSoft,
    onPrimaryContainer = KamuFirsatColors.DarkAccentOnSoft,
    secondary = KamuFirsatColors.DarkPositive,
    onSecondary = KamuFirsatColors.DarkPositiveSoft,
    secondaryContainer = KamuFirsatColors.DarkPositiveSoft,
    onSecondaryContainer = KamuFirsatColors.DarkPositive,
    tertiary = KamuFirsatColors.DarkWarning,
    onTertiary = KamuFirsatColors.DarkWarningSoft,
    tertiaryContainer = KamuFirsatColors.DarkWarningSoft,
    onTertiaryContainer = KamuFirsatColors.DarkWarning,
    error = KamuFirsatColors.DarkUrgent,
    onError = KamuFirsatColors.DarkUrgentSoft,
    errorContainer = KamuFirsatColors.DarkUrgentSoft,
    onErrorContainer = KamuFirsatColors.DarkUrgent,
    background = KamuFirsatColors.DarkCanvas,
    onBackground = KamuFirsatColors.DarkTextPrimary,
    surface = KamuFirsatColors.DarkSurface,
    onSurface = KamuFirsatColors.DarkTextPrimary,
    surfaceVariant = KamuFirsatColors.DarkSurfaceSubtle,
    onSurfaceVariant = KamuFirsatColors.DarkTextSecondary,
    outline = KamuFirsatColors.DarkBorderStrong,
    outlineVariant = KamuFirsatColors.DarkBorderHairline,
)

@Composable
fun KamuFirsatTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit,
) {
    MaterialTheme(
        colorScheme = if (darkTheme) DarkColors else LightColors,
        typography = KamuFirsatTypography,
        shapes = KamuFirsatShapes,
        content = content,
    )
}
