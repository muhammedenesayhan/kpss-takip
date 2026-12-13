package com.kamufirsat.app.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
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
 * - Yalnızca doğrulanmış `https://` kurum kaynak logosunu Coil ile yükler.
 * - Açık, Koyu ve Saf Siyah (`#000000` AMOLED) modlarda koyu/renkli resmî amblemlerin
 *   okunaklı kalması için beyaz (`#FFFFFF`) iç zemin + `1dp` hairline kenarlık uygular.
 * - Çevrimdışı durumda, yüklenirken veya logo bulunamazsa sorunsuz monogram rozetine düşer.
 */
@Composable
fun InstitutionLogoBadge(
    institutionName: String,
    logoUrl: String,
    size: Dp = KamuFirsatTokens.MonogramSize,
    modifier: Modifier = Modifier,
) {
    val safeHttpsUrl = remember(logoUrl) {
        val trimmed = logoUrl.trim()
        if (trimmed.startsWith("https://", ignoreCase = true) && SafeUrlOpener.isSafeHttpUrl(trimmed)) {
            trimmed
        } else {
            null
        }
    }
    val cornerRadius = if (size <= 36.dp) KamuFirsatTokens.RadiusBadge else KamuFirsatTokens.RadiusButton
    val shape = RoundedCornerShape(cornerRadius)
    val innerPadding = if (size <= 36.dp) 4.dp else 6.dp

    if (safeHttpsUrl == null) {
        MonogramFallbackBox(
            institutionName = institutionName,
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
            MonogramFallbackBox(
                institutionName = institutionName,
                size = size,
                shape = shape,
            )
        },
        error = {
            MonogramFallbackBox(
                institutionName = institutionName,
                size = size,
                shape = shape,
            )
        },
        success = {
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
        },
    )
}

@Composable
private fun MonogramFallbackBox(
    institutionName: String,
    size: Dp,
    shape: RoundedCornerShape,
    modifier: Modifier = Modifier,
) {
    val monogram = remember(institutionName) { InstitutionGrouper.monogramFor(institutionName) }
    val textStyle = when {
        size <= 36.dp -> MaterialTheme.typography.labelSmall
        size >= 50.dp -> MaterialTheme.typography.titleMedium
        else -> MaterialTheme.typography.titleSmall
    }
    Box(
        modifier = modifier
            .size(size)
            .clip(shape)
            .background(MaterialTheme.colorScheme.primaryContainer),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            text = monogram,
            style = textStyle,
            color = MaterialTheme.colorScheme.onPrimaryContainer,
            fontWeight = FontWeight.Bold,
            maxLines = 1,
        )
    }
}
