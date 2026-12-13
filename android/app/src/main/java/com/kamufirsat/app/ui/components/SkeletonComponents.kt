package com.kamufirsat.app.ui.components

import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.unit.dp
import com.kamufirsat.app.ui.theme.KamuFirsatTokens
import com.kamufirsat.app.ui.theme.kamuColors

@Composable
private fun rememberSkeletonBrush(): Brush {
    val extendedColors = MaterialTheme.kamuColors
    val baseColor = extendedColors.surfaceSubtle
    val highlightColor = if (extendedColors.isPureBlack) {
        extendedColors.borderStrong.copy(alpha = 0.55f)
    } else {
        extendedColors.hairline.copy(alpha = 0.8f)
    }
    val transition = rememberInfiniteTransition(label = "skeleton_shimmer")
    val translateX by transition.animateFloat(
        initialValue = -240f,
        targetValue = 960f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 1200, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Restart,
        ),
        label = "skeleton_translate_x",
    )
    return Brush.linearGradient(
        colors = listOf(baseColor, highlightColor, baseColor),
        start = Offset(x = translateX - 280f, y = 0f),
        end = Offset(x = translateX, y = 180f),
    )
}

@Composable
private fun SkeletonBlock(
    brush: Brush,
    modifier: Modifier = Modifier,
    shape: Shape = RoundedCornerShape(KamuFirsatTokens.RadiusBadge),
) {
    Box(
        modifier = modifier
            .clip(shape)
            .background(brush),
    )
}

/**
 * DESIGN.md border-first Kurum Kartı yükleme iskeleti (Açık ve Koyu tema uyumlu).
 */
@Composable
fun InstitutionCardSkeleton(
    modifier: Modifier = Modifier,
) {
    val brush = rememberSkeletonBrush()
    Surface(
        modifier = modifier.fillMaxWidth(),
        color = MaterialTheme.colorScheme.surface,
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
        border = BorderStroke(
            width = KamuFirsatTokens.BorderHairline,
            color = MaterialTheme.colorScheme.outlineVariant,
        ),
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(KamuFirsatTokens.SpaceLg),
            verticalAlignment = Alignment.Top,
            horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
        ) {
            SkeletonBlock(
                brush = brush,
                modifier = Modifier.size(KamuFirsatTokens.MonogramSize),
                shape = RoundedCornerShape(KamuFirsatTokens.RadiusButton),
            )

            Column(
                modifier = Modifier.weight(1f),
                verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    SkeletonBlock(
                        brush = brush,
                        modifier = Modifier
                            .weight(1f)
                            .height(18.dp),
                    )
                    Spacer(modifier = Modifier.width(KamuFirsatTokens.SpaceMd))
                    SkeletonBlock(
                        brush = brush,
                        modifier = Modifier
                            .width(68.dp)
                            .height(22.dp),
                    )
                }

                SkeletonBlock(
                    brush = brush,
                    modifier = Modifier
                        .fillMaxWidth(0.76f)
                        .height(14.dp),
                )

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        SkeletonBlock(
                            brush = brush,
                            modifier = Modifier
                                .width(52.dp)
                                .height(22.dp),
                        )
                        SkeletonBlock(
                            brush = brush,
                            modifier = Modifier
                                .width(78.dp)
                                .height(22.dp),
                        )
                    }
                    SkeletonBlock(
                        brush = brush,
                        modifier = Modifier.size(18.dp),
                        shape = RoundedCornerShape(4.dp),
                    )
                }
            }
        }
    }
}

/**
 * DESIGN.md border-first Pozisyon Satırı yükleme iskeleti (Açık ve Koyu tema uyumlu).
 */
@Composable
fun PositionCardSkeleton(
    modifier: Modifier = Modifier,
) {
    val brush = rememberSkeletonBrush()
    Surface(
        modifier = modifier.fillMaxWidth(),
        color = MaterialTheme.colorScheme.surface,
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
        border = BorderStroke(
            width = KamuFirsatTokens.BorderHairline,
            color = MaterialTheme.colorScheme.outlineVariant,
        ),
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(KamuFirsatTokens.SpaceLg),
            verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                SkeletonBlock(
                    brush = brush,
                    modifier = Modifier
                        .weight(1f)
                        .height(18.dp),
                )
                Spacer(modifier = Modifier.width(KamuFirsatTokens.SpaceMd))
                SkeletonBlock(
                    brush = brush,
                    modifier = Modifier
                        .width(72.dp)
                        .height(22.dp),
                )
            }

            SkeletonBlock(
                brush = brush,
                modifier = Modifier
                    .fillMaxWidth(0.84f)
                    .height(14.dp),
            )

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                SkeletonBlock(
                    brush = brush,
                    modifier = Modifier
                        .weight(1f)
                        .height(14.dp),
                )
                SkeletonBlock(
                    brush = brush,
                    modifier = Modifier
                        .width(64.dp)
                        .height(14.dp),
                )
            }

            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                SkeletonBlock(
                    brush = brush,
                    modifier = Modifier
                        .width(86.dp)
                        .height(22.dp),
                )
                SkeletonBlock(
                    brush = brush,
                    modifier = Modifier
                        .width(66.dp)
                        .height(22.dp),
                )
            }
        }
    }
}

/**
 * DESIGN.md border-first İlan Detayı yükleme iskeleti (başlık, temel bilgiler ve kadro kartları).
 */
@Composable
fun ListingDetailSkeleton(
    modifier: Modifier = Modifier,
) {
    val brush = rememberSkeletonBrush()
    Column(
        modifier = modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
    ) {
        // 1. Özet ve hızlı aksiyon kartı iskeleti
        Surface(
            modifier = Modifier.fillMaxWidth(),
            color = MaterialTheme.colorScheme.surface,
            shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
            border = BorderStroke(
                width = KamuFirsatTokens.BorderHairline,
                color = MaterialTheme.colorScheme.outlineVariant,
            ),
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(KamuFirsatTokens.SpaceLg),
                verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
            ) {
                SkeletonBlock(
                    brush = brush,
                    modifier = Modifier
                        .fillMaxWidth(0.55f)
                        .height(15.dp),
                )
                Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    SkeletonBlock(
                        brush = brush,
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(22.dp),
                    )
                    SkeletonBlock(
                        brush = brush,
                        modifier = Modifier
                            .fillMaxWidth(0.75f)
                            .height(22.dp),
                    )
                }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    SkeletonBlock(
                        brush = brush,
                        modifier = Modifier
                            .width(84.dp)
                            .height(24.dp),
                    )
                    SkeletonBlock(
                        brush = brush,
                        modifier = Modifier
                            .width(96.dp)
                            .height(24.dp),
                    )
                    SkeletonBlock(
                        brush = brush,
                        modifier = Modifier
                            .width(72.dp)
                            .height(24.dp),
                    )
                }
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
                ) {
                    SkeletonBlock(
                        brush = brush,
                        modifier = Modifier
                            .weight(1f)
                            .height(44.dp),
                        shape = RoundedCornerShape(KamuFirsatTokens.RadiusButton),
                    )
                    SkeletonBlock(
                        brush = brush,
                        modifier = Modifier
                            .width(104.dp)
                            .height(44.dp),
                        shape = RoundedCornerShape(KamuFirsatTokens.RadiusButton),
                    )
                }
            }
        }

        // 2. Temel bilgiler kartı iskeleti
        Surface(
            modifier = Modifier.fillMaxWidth(),
            color = MaterialTheme.colorScheme.surface,
            shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
            border = BorderStroke(
                width = KamuFirsatTokens.BorderHairline,
                color = MaterialTheme.colorScheme.outlineVariant,
            ),
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(KamuFirsatTokens.SpaceLg),
                verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
            ) {
                SkeletonBlock(
                    brush = brush,
                    modifier = Modifier
                        .width(140.dp)
                        .height(18.dp),
                )
                repeat(4) { index ->
                    Column(verticalArrangement = Arrangement.spacedBy(5.dp)) {
                        SkeletonBlock(
                            brush = brush,
                            modifier = Modifier
                                .width(104.dp)
                                .height(12.dp),
                        )
                        SkeletonBlock(
                            brush = brush,
                            modifier = Modifier
                                .fillMaxWidth(if (index % 2 == 0) 0.88f else 0.68f)
                                .height(16.dp),
                        )
                    }
                }
            }
        }

        // 3. Kadro ve şartlar kartı iskeleti
        Surface(
            modifier = Modifier.fillMaxWidth(),
            color = MaterialTheme.colorScheme.surface,
            shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
            border = BorderStroke(
                width = KamuFirsatTokens.BorderHairline,
                color = MaterialTheme.colorScheme.outlineVariant,
            ),
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(KamuFirsatTokens.SpaceLg),
                verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
            ) {
                SkeletonBlock(
                    brush = brush,
                    modifier = Modifier
                        .width(164.dp)
                        .height(18.dp),
                )
                SkeletonBlock(
                    brush = brush,
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(14.dp),
                )
                SkeletonBlock(
                    brush = brush,
                    modifier = Modifier
                        .fillMaxWidth(0.92f)
                        .height(14.dp),
                )
                SkeletonBlock(
                    brush = brush,
                    modifier = Modifier
                        .fillMaxWidth(0.64f)
                        .height(14.dp),
                )
            }
        }
    }
}
