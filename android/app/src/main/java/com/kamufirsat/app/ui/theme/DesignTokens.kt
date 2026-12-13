package com.kamufirsat.app.ui.theme

import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Shapes
import androidx.compose.ui.unit.dp

/**
 * DESIGN.md boşluk, köşe yuvarlaklığı ve kenarlık token'ları (border-first 4dp ölçeği).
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
