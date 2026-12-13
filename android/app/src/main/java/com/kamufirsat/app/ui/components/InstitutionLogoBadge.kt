package com.kamufirsat.app.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.AccountBalance
import androidx.compose.material.icons.outlined.Gavel
import androidx.compose.material.icons.outlined.LocalHospital
import androidx.compose.material.icons.outlined.LocationCity
import androidx.compose.material.icons.outlined.Park
import androidx.compose.material.icons.outlined.School
import androidx.compose.material.icons.outlined.Shield
import androidx.compose.material.icons.outlined.WaterDrop
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import coil.compose.SubcomposeAsyncImage
import coil.compose.SubcomposeAsyncImageContent
import coil.request.ImageRequest
import com.kamufirsat.app.core.util.InstitutionGrouper
import com.kamufirsat.app.core.util.SafeUrlOpener
import com.kamufirsat.app.ui.theme.KamuFirsatTokens
import com.kamufirsat.app.ui.theme.kamuColors

/**
 * Kurum kartı ve başlık sol rozet bileşeni.
 *
 * - Yalnızca doğrulanmış `https://` yüksek çözünürlüklü PNG veya SVG resmî kurum logolarını Coil ile yükler.
 * - **Bulanıklık Engelleyici Kapı (`< 64px`):** Yüklenen bitmap en az `64×64` piksel değilse (SVG hariç)
 *   bulanık ikon asla gösterilmez; doğrudan keskin vektörel kategori rozetine düşer.
 * - Açık, Koyu ve Saf Siyah (`#000000` AMOLED) modlarda koyu/renkli resmî amblemlerin
 *   okunaklı kalması için beyaz (`#FFFFFF`) iç zemin + `1dp` hairline kenarlık uygular.
 * - Çevrimdışı, yükleniyor veya logosuz kurumlarda DESIGN.md uyumlu keskin vektörel kategori rozeti gösterir.
 */
@Composable
fun InstitutionLogoBadge(
    institutionName: String,
    logoUrl: String,
    institutionCategory: String = "public",
    size: Dp = KamuFirsatTokens.MonogramSize,
    modifier: Modifier = Modifier,
) {
    val safeHttpsUrl = remember(logoUrl) {
        val trimmed = logoUrl.trim()
        if (
            trimmed.startsWith("https://", ignoreCase = true) &&
            !trimmed.contains("s2/favicons", ignoreCase = true) &&
            SafeUrlOpener.isSafeHttpUrl(trimmed)
        ) {
            trimmed
        } else {
            null
        }
    }
    val cornerRadius = if (size <= 36.dp) KamuFirsatTokens.RadiusBadge else KamuFirsatTokens.RadiusButton
    val shape = RoundedCornerShape(cornerRadius)
    val innerPadding = if (size <= 36.dp) 4.dp else 5.dp

    if (safeHttpsUrl == null) {
        CategoryEmblemFallbackBox(
            institutionName = institutionName,
            institutionCategory = institutionCategory,
            size = size,
            shape = shape,
            modifier = modifier,
        )
        return
    }

    val context = LocalContext.current
    val imageRequest = remember(context, safeHttpsUrl) {
        ImageRequest.Builder(context)
            .data(safeHttpsUrl)
            .crossfade(true)
            .build()
    }

    SubcomposeAsyncImage(
        model = imageRequest,
        contentDescription = "$institutionName logosu",
        contentScale = ContentScale.Fit,
        modifier = modifier.size(size),
        loading = {
            CategoryEmblemFallbackBox(
                institutionName = institutionName,
                institutionCategory = institutionCategory,
                size = size,
                shape = shape,
            )
        },
        error = {
            CategoryEmblemFallbackBox(
                institutionName = institutionName,
                institutionCategory = institutionCategory,
                size = size,
                shape = shape,
            )
        },
        success = {
            val intrinsic = painter.intrinsicSize
            val isSvg = safeHttpsUrl.substringBefore('?').endsWith(".svg", ignoreCase = true)
            val isSharp = isSvg || (
                intrinsic.width.isFinite() &&
                    intrinsic.height.isFinite() &&
                    intrinsic.width >= 64f &&
                    intrinsic.height >= 64f
                )
            if (isSharp) {
                Surface(
                    modifier = Modifier.size(size),
                    shape = shape,
                    color = Color.White,
                    border = BorderStroke(
                        width = KamuFirsatTokens.BorderHairline,
                        color = MaterialTheme.kamuColors.hairline,
                    ),
                ) {
                    SubcomposeAsyncImageContent(
                        modifier = Modifier
                            .fillMaxSize()
                            .padding(innerPadding),
                    )
                }
            } else {
                CategoryEmblemFallbackBox(
                    institutionName = institutionName,
                    institutionCategory = institutionCategory,
                    size = size,
                    shape = shape,
                )
            }
        },
    )
}

@Composable
private fun CategoryEmblemFallbackBox(
    institutionName: String,
    institutionCategory: String,
    size: Dp,
    shape: RoundedCornerShape,
    modifier: Modifier = Modifier,
) {
    val extendedColors = MaterialTheme.kamuColors
    val normalizedCategory = remember(institutionCategory, institutionName) {
        institutionCategory.trim().lowercase().ifBlank {
            InstitutionGrouper.resolveCategory(institutionName)
        }
    }
    val vectorIcon: ImageVector? = when (normalizedCategory) {
        "university" -> Icons.Outlined.School
        "justice" -> Icons.Outlined.Gavel
        "health" -> Icons.Outlined.LocalHospital
        "security" -> Icons.Outlined.Shield
        "economy", "ministry" -> Icons.Outlined.AccountBalance
        "agriculture" -> Icons.Outlined.Park
        "energy_water" -> Icons.Outlined.WaterDrop
        "municipality" -> Icons.Outlined.LocationCity
        else -> null
    }
    val (containerColor, contentColor) = when (normalizedCategory) {
        "health", "agriculture" -> extendedColors.statusPositiveSoft to extendedColors.statusPositive
        "justice", "energy_water" -> extendedColors.statusWarningSoft to extendedColors.statusWarning
        "security" -> extendedColors.statusUrgentSoft to extendedColors.statusUrgent
        else -> MaterialTheme.colorScheme.primaryContainer to MaterialTheme.colorScheme.onPrimaryContainer
    }
    val iconSize = when {
        size <= 34.dp -> 18.dp
        size >= 50.dp -> 26.dp
        else -> 22.dp
    }
    val textStyle = when {
        size <= 36.dp -> MaterialTheme.typography.labelSmall
        size >= 50.dp -> MaterialTheme.typography.titleMedium
        else -> MaterialTheme.typography.titleSmall
    }

    Surface(
        modifier = modifier.size(size),
        shape = shape,
        color = containerColor,
        border = BorderStroke(
            width = KamuFirsatTokens.BorderHairline,
            color = extendedColors.hairline,
        ),
    ) {
        Box(
            modifier = Modifier.fillMaxSize(),
            contentAlignment = Alignment.Center,
        ) {
            if (vectorIcon != null) {
                Icon(
                    imageVector = vectorIcon,
                    contentDescription = "$institutionName simgesi",
                    tint = contentColor,
                    modifier = Modifier.size(iconSize),
                )
            } else {
                val monogram = remember(institutionName) { InstitutionGrouper.monogramFor(institutionName) }
                Text(
                    text = monogram,
                    style = textStyle,
                    color = contentColor,
                    fontWeight = FontWeight.Bold,
                    maxLines = 1,
                )
            }
        }
    }
}
