package com.kamufirsat.app.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.Login
import androidx.compose.material.icons.filled.Bookmark
import androidx.compose.material.icons.outlined.BookmarkBorder
import androidx.compose.material.icons.outlined.CloudOff
import androidx.compose.material.icons.outlined.LocationOn
import androidx.compose.material.icons.outlined.People
import androidx.compose.material.icons.outlined.Verified
import androidx.compose.material.icons.outlined.WarningAmber
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.kamufirsat.app.core.util.InstitutionGrouper
import com.kamufirsat.app.core.util.ListingFormatters
import com.kamufirsat.app.data.local.entity.ListingEntity
import com.kamufirsat.app.ui.theme.KamuFirsatTokens
import com.kamufirsat.app.ui.theme.kamuColors

@Composable
fun OfflineCacheBanner(
    message: String,
    onRetry: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val extendedColors = MaterialTheme.kamuColors
    Surface(
        modifier = modifier.fillMaxWidth(),
        color = extendedColors.statusWarningSoft,
        shape = MaterialTheme.shapes.medium,
        border = BorderStroke(
            KamuFirsatTokens.BorderHairline,
            extendedColors.statusWarning.copy(alpha = 0.25f),
        ),
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Icon(
                imageVector = Icons.Outlined.CloudOff,
                contentDescription = null,
                tint = extendedColors.statusWarning,
                modifier = Modifier.size(18.dp),
            )
            Text(
                text = message,
                style = MaterialTheme.typography.bodySmall,
                color = extendedColors.statusWarning,
                modifier = Modifier.weight(1f),
            )
            TextButton(onClick = onRetry) {
                Text(
                    text = "Yenile",
                    color = extendedColors.statusWarning,
                    fontWeight = FontWeight.SemiBold,
                )
            }
        }
    }
}

@Composable
fun StatusPill(
    text: String,
    containerColor: Color,
    contentColor: Color,
    icon: ImageVector? = null,
    modifier: Modifier = Modifier,
) {
    Surface(
        modifier = modifier,
        color = containerColor,
        shape = RoundedCornerShape(8.dp),
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(4.dp),
        ) {
            if (icon != null) {
                Icon(
                    imageVector = icon,
                    contentDescription = null,
                    tint = contentColor,
                    modifier = Modifier.size(13.dp),
                )
            }
            Text(
                text = text,
                style = MaterialTheme.typography.labelMedium,
                color = contentColor,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
        }
    }
}

@Composable
fun CountdownBadge(
    daysRemaining: Int?,
    status: String,
    modifier: Modifier = Modifier,
) {
    val label = ListingFormatters.formatCountdownLabel(daysRemaining, status)
    val lower = ListingFormatters.turkishLower(status)
    val extendedColors = MaterialTheme.kamuColors
    val (bg, fg) = when {
        lower.contains("iptal") || lower.contains("kaldır") || lower.contains("doldu") ||
            (daysRemaining != null && daysRemaining < 0) ->
            extendedColors.statusNeutralSoft to extendedColors.statusNeutral
        daysRemaining != null && daysRemaining <= 1 ->
            extendedColors.statusUrgentSoft to extendedColors.statusUrgent
        daysRemaining != null && daysRemaining <= 3 ->
            extendedColors.statusWarningSoft to extendedColors.statusWarning
        else ->
            extendedColors.statusPositiveSoft to extendedColors.statusPositive
    }
    StatusPill(text = label, containerColor = bg, contentColor = fg, modifier = modifier)
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun ListingSummaryCard(
    listing: ListingEntity,
    onClick: () -> Unit,
    onBookmarkClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val days = ListingFormatters.computeDaysRemaining(listing.endDate, listing.daysRemaining)
    val kpssCodes = ListingFormatters.parseStringList(listing.kpssCodesJson)
    val kpssBadgeText = buildString {
        val codeText = when {
            kpssCodes.isNotEmpty() -> kpssCodes.joinToString(" / ") {
                if (it.equals("NONE", ignoreCase = true)) "KPSS Şartsız" else it
            }
            listing.kpssType.isNotBlank() -> listing.kpssType
            listing.kpssRequired.equals("no", ignoreCase = true) -> "KPSS Şartsız"
            else -> "KPSS Belirsiz"
        }
        append(codeText)
        if (listing.minScore.isNotBlank()) {
            append(" · ")
            append(listing.minScore)
        } else if (listing.minScoreNumeric != null) {
            append(" · ")
            append(listing.minScoreNumeric.toString().removeSuffix(".0"))
            append("+")
        }
    }

    val extendedColors = MaterialTheme.kamuColors
    Card(
        onClick = onClick,
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(KamuFirsatTokens.BorderHairline, extendedColors.hairline),
        elevation = CardDefaults.cardElevation(defaultElevation = 0.dp),
    ) {
        Column(
            modifier = Modifier.padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            val logoUrl = remember(listing.institution, listing.officialUrl, listing.applyUrl) {
                InstitutionGrouper.resolveLogoUrl(
                    institutionName = listing.institution,
                    officialUrls = listOf(listing.officialUrl, listing.applyUrl),
                )
            }
            val institutionCategory = remember(listing.institution) {
                InstitutionGrouper.resolveCategory(listing.institution)
            }
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Row(
                    modifier = Modifier.weight(1f),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    InstitutionLogoBadge(
                        institutionName = listing.institution.ifBlank { "Kamu Kurumu" },
                        logoUrl = logoUrl,
                        institutionCategory = institutionCategory,
                        size = 32.dp,
                    )
                    Text(
                        text = listing.institution.ifBlank { "Kamu Kurumu" },
                        style = MaterialTheme.typography.labelLarge,
                        color = MaterialTheme.colorScheme.primary,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.weight(1f, fill = false),
                    )
                    if (listing.verified) {
                        Icon(
                            imageVector = Icons.Outlined.Verified,
                            contentDescription = "Resmî kaynak doğrulandı",
                            tint = extendedColors.statusPositive,
                            modifier = Modifier.size(16.dp),
                        )
                    }
                }
                IconButton(
                    onClick = onBookmarkClick,
                    modifier = Modifier.size(32.dp),
                ) {
                    Icon(
                        imageVector = if (listing.isBookmarked) Icons.Filled.Bookmark else Icons.Outlined.BookmarkBorder,
                        contentDescription = if (listing.isBookmarked) "Favoriden çıkar" else "Favoriye ekle",
                        tint = if (listing.isBookmarked) {
                            MaterialTheme.colorScheme.primary
                        } else {
                            MaterialTheme.colorScheme.onSurfaceVariant
                        },
                    )
                }
            }

            Text(
                text = listing.title,
                style = MaterialTheme.typography.titleMedium,
                color = MaterialTheme.colorScheme.onSurface,
                maxLines = 3,
                overflow = TextOverflow.Ellipsis,
            )

            if (listing.positionSummary.isNotBlank()) {
                Text(
                    text = listing.positionSummary,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                )
            }

            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(6.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                CountdownBadge(daysRemaining = days, status = listing.status)

                StatusPill(
                    text = kpssBadgeText,
                    containerColor = MaterialTheme.colorScheme.primaryContainer,
                    contentColor = MaterialTheme.colorScheme.onPrimaryContainer,
                )

                if (listing.hasSpecialConditions || listing.eligibility == "attention") {
                    StatusPill(
                        text = "Özel Şart",
                        containerColor = extendedColors.statusWarningSoft,
                        contentColor = extendedColors.statusWarning,
                        icon = Icons.Outlined.WarningAmber,
                    )
                }
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(12.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                if (listing.locations.isNotBlank()) {
                    Row(
                        modifier = Modifier.weight(1f),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(4.dp),
                    ) {
                        Icon(
                            imageVector = Icons.Outlined.LocationOn,
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.size(15.dp),
                        )
                        Text(
                            text = listing.locations,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                    }
                }
                if (listing.totalCount.isNotBlank()) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(4.dp),
                    ) {
                        Icon(
                            imageVector = Icons.Outlined.People,
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.size(15.dp),
                        )
                        Text(
                            text = "${listing.totalCount} kadro",
                            style = MaterialTheme.typography.bodySmall,
                            fontWeight = FontWeight.Medium,
                            color = MaterialTheme.colorScheme.onSurface,
                        )
                    }
                }
            }
        }
    }
}

@Composable
fun AuthRequiredCard(
    title: String,
    description: String,
    onLoginClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Card(
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(KamuFirsatTokens.BorderHairline, MaterialTheme.kamuColors.hairline),
        elevation = CardDefaults.cardElevation(defaultElevation = 0.dp),
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(20.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Icon(
                imageVector = Icons.AutoMirrored.Outlined.Login,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.primary,
                modifier = Modifier.size(36.dp),
            )
            Text(
                text = title,
                style = MaterialTheme.typography.titleMedium,
                color = MaterialTheme.colorScheme.onSurface,
            )
            Text(
                text = description,
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Spacer(modifier = Modifier.height(4.dp))
            Button(onClick = onLoginClick) {
                Text("Giriş Yap veya Kayıt Ol")
            }
        }
    }
}

@Composable
fun EmptyStateCard(
    title: String,
    description: String,
    actionLabel: String? = null,
    onAction: (() -> Unit)? = null,
    modifier: Modifier = Modifier,
) {
    Card(
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(KamuFirsatTokens.BorderHairline, MaterialTheme.kamuColors.hairline),
        elevation = CardDefaults.cardElevation(defaultElevation = 0.dp),
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(20.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text(
                text = title,
                style = MaterialTheme.typography.titleMedium,
                color = MaterialTheme.colorScheme.onSurface,
            )
            Text(
                text = description,
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            if (actionLabel != null && onAction != null) {
                TextButton(onClick = onAction) {
                    Text(actionLabel)
                }
            }
        }
    }
}

@Composable
fun InfoKeyValueRow(
    label: String,
    value: String,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(2.dp),
    ) {
        Text(
            text = label,
            style = MaterialTheme.typography.labelMedium,
            color = MaterialTheme.kamuColors.textMuted,
        )
        Text(
            text = value.ifBlank { "Belirtilmedi" },
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurface,
        )
    }
}
