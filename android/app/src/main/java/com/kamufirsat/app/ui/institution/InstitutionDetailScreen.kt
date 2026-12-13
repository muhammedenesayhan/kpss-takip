package com.kamufirsat.app.ui.institution

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.automirrored.outlined.KeyboardArrowRight
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.LocationOn
import androidx.compose.material.icons.outlined.People
import androidx.compose.material.icons.outlined.Public
import androidx.compose.material.icons.outlined.Verified
import androidx.compose.material.icons.outlined.WarningAmber
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.kamufirsat.app.core.util.InstitutionGrouper
import com.kamufirsat.app.core.util.InstitutionPosition
import com.kamufirsat.app.core.util.InstitutionProvince
import com.kamufirsat.app.core.util.InstitutionSummary
import com.kamufirsat.app.core.util.ListingFormatters
import com.kamufirsat.app.ui.components.CountdownBadge
import com.kamufirsat.app.ui.components.DisclaimerBanner
import com.kamufirsat.app.ui.components.EmptyStateCard
import com.kamufirsat.app.ui.components.InstitutionCardSkeleton
import com.kamufirsat.app.ui.components.OfflineCacheBanner
import com.kamufirsat.app.ui.components.PositionCardSkeleton
import com.kamufirsat.app.ui.components.StatusPill
import com.kamufirsat.app.ui.theme.KamuFirsatTokens
import com.kamufirsat.app.ui.theme.kamuColors

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun InstitutionDetailScreen(
    viewModel: InstitutionDetailViewModel,
    onBack: () -> Unit,
    onListingClick: (Int) -> Unit,
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    Scaffold(
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            TopAppBar(
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = MaterialTheme.colorScheme.background,
                ),
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Outlined.ArrowBack,
                            contentDescription = "Geri",
                        )
                    }
                },
                title = {
                    Text(
                        text = "Kurum Detayı",
                        style = MaterialTheme.typography.titleLarge,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                },
            )
        },
    ) { innerPadding ->
        PullToRefreshBox(
            isRefreshing = state.isRefreshing,
            onRefresh = { viewModel.refresh() },
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding),
        ) {
            when {
                state.isLoading && state.detail == null -> {
                    LazyColumn(
                        modifier = Modifier.fillMaxSize(),
                        contentPadding = PaddingValues(
                            horizontal = KamuFirsatTokens.SpaceLg,
                            vertical = KamuFirsatTokens.SpaceSm,
                        ),
                        verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
                    ) {
                        item(key = "inst_detail_hero_skeleton") {
                            InstitutionCardSkeleton()
                        }
                        items(count = 4, key = { "inst_detail_pos_skeleton_$it" }) {
                            PositionCardSkeleton()
                        }
                    }
                }
                state.detail == null -> {
                    LazyColumn(
                        modifier = Modifier.fillMaxSize(),
                        contentPadding = PaddingValues(KamuFirsatTokens.SpaceLg),
                        verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
                    ) {
                        item {
                            EmptyStateCard(
                                title = "Kurum bilgileri yüklenemedi",
                                description = state.errorMessage
                                    ?: "Bu kuruma ait aktif ilan kaydı bulunamadı.",
                                actionLabel = "Tekrar Dene",
                                onAction = { viewModel.refresh() },
                            )
                        }
                        item {
                            DisclaimerBanner(text = state.disclaimer)
                        }
                    }
                }
                else -> {
                    val detail = state.detail!!
                    val displayedPositions = state.filteredPositions

                    LazyColumn(
                        modifier = Modifier.fillMaxSize(),
                        contentPadding = PaddingValues(
                            horizontal = KamuFirsatTokens.SpaceLg,
                            vertical = KamuFirsatTokens.SpaceSm,
                        ),
                        verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
                    ) {
                        if (state.isOfflineFallback && !state.offlineBannerMessage.isNullOrBlank()) {
                            item(key = "offline_banner") {
                                OfflineCacheBanner(
                                    message = state.offlineBannerMessage.orEmpty(),
                                    onRetry = { viewModel.refresh() },
                                )
                            }
                        }

                        item(key = "hero") {
                            InstitutionHeroCard(summary = detail.summary)
                        }

                        item(key = "tabs") {
                            InstitutionSectionTabs(
                                selectedTab = state.selectedTab,
                                positionCount = displayedPositions.size,
                                provinceCount = detail.provinces.size,
                                onSelectTab = { viewModel.selectTab(it) },
                            )
                        }

                        when (state.selectedTab) {
                            InstitutionDetailTab.POSITIONS -> {
                                if (!state.selectedProvince.isNullOrBlank()) {
                                    item(key = "active_province_filter") {
                                        ActiveProvinceFilterChip(
                                            province = state.selectedProvince.orEmpty(),
                                            onClear = { viewModel.clearProvinceFilter() },
                                        )
                                    }
                                }

                                if (displayedPositions.isEmpty()) {
                                    item(key = "empty_positions") {
                                        EmptyStateCard(
                                            title = "Bu filtrede pozisyon bulunamadı",
                                            description = if (!state.selectedProvince.isNullOrBlank()) {
                                                "${state.selectedProvince} ili için eşleşen pozisyon yok. İl filtresini kaldırarak tüm pozisyonları görebilirsiniz."
                                            } else {
                                                "Seçili sekmede bu kurum için aktif pozisyon bulunmuyor."
                                            },
                                            actionLabel = if (!state.selectedProvince.isNullOrBlank()) {
                                                "Tüm Pozisyonları Göster"
                                            } else {
                                                "Yenile"
                                            },
                                            onAction = {
                                                if (!state.selectedProvince.isNullOrBlank()) {
                                                    viewModel.clearProvinceFilter()
                                                } else {
                                                    viewModel.refresh()
                                                }
                                            },
                                        )
                                    }
                                } else {
                                    items(
                                        items = displayedPositions,
                                        key = { pos -> "${pos.listingId}_${pos.positionTitle}_${pos.locations}" },
                                    ) { position ->
                                        InstitutionPositionCard(
                                            position = position,
                                            onClick = { onListingClick(position.listingId) },
                                        )
                                    }
                                }
                            }

                            InstitutionDetailTab.PROVINCES -> {
                                if (detail.provinces.isEmpty()) {
                                    item(key = "empty_provinces") {
                                        EmptyStateCard(
                                            title = "İl bilgisi bulunamadı",
                                            description = "Bu kurumun ilanlarında yapısal il bilgisi yer almıyor.",
                                            actionLabel = "Pozisyonlara Dön",
                                            onAction = { viewModel.selectTab(InstitutionDetailTab.POSITIONS) },
                                        )
                                    }
                                } else {
                                    item(key = "provinces_hint") {
                                        Text(
                                            text = "Bir ile dokunarak kurumun o ildeki pozisyonlarını süzebilirsiniz.",
                                            style = MaterialTheme.typography.bodySmall,
                                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                                        )
                                    }
                                    items(
                                        items = detail.provinces,
                                        key = { it.province },
                                    ) { provinceItem ->
                                        InstitutionProvinceRow(
                                            item = provinceItem,
                                            isSelected = state.selectedProvince.equals(
                                                provinceItem.province,
                                                ignoreCase = true,
                                            ),
                                            onClick = { viewModel.selectProvinceFilter(provinceItem.province) },
                                        )
                                    }
                                }
                            }
                        }

                        item(key = "disclaimer_footer") {
                            Spacer(modifier = Modifier.height(KamuFirsatTokens.SpaceXs))
                            DisclaimerBanner(text = state.disclaimer)
                            Spacer(modifier = Modifier.height(KamuFirsatTokens.SpaceLg))
                        }
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun InstitutionHeroCard(summary: InstitutionSummary) {
    Surface(
        modifier = Modifier.fillMaxWidth(),
        color = MaterialTheme.colorScheme.surface,
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
        border = BorderStroke(KamuFirsatTokens.BorderHairline, MaterialTheme.colorScheme.outlineVariant),
    ) {
        Column(
            modifier = Modifier.padding(KamuFirsatTokens.SpaceLg),
            verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
            ) {
                Box(
                    modifier = Modifier
                        .size(48.dp)
                        .clip(RoundedCornerShape(KamuFirsatTokens.RadiusButton))
                        .background(MaterialTheme.colorScheme.primaryContainer),
                    contentAlignment = Alignment.Center,
                ) {
                    Text(
                        text = InstitutionGrouper.monogramFor(summary.institution),
                        style = MaterialTheme.typography.titleMedium,
                        color = MaterialTheme.colorScheme.onPrimaryContainer,
                        fontWeight = FontWeight.Bold,
                    )
                }

                Column(
                    modifier = Modifier.weight(1f),
                    verticalArrangement = Arrangement.spacedBy(2.dp),
                ) {
                    Text(
                        text = summary.institution,
                        style = MaterialTheme.typography.titleLarge,
                        color = MaterialTheme.colorScheme.onSurface,
                        maxLines = 3,
                        overflow = TextOverflow.Ellipsis,
                    )
                    Text(
                        text = buildString {
                            append("${summary.listingCount} aktif ilan · ${summary.positionCount} pozisyon")
                            if (summary.totalQuotaSummary.isNotBlank()) {
                                append(" · ${summary.totalQuotaSummary}")
                            }
                        },
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }

            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
                verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
            ) {
                if (summary.daysRemaining != null) {
                    CountdownBadge(
                        daysRemaining = summary.daysRemaining,
                        status = "aktif",
                    )
                }
                StatusPill(
                    text = InstitutionGrouper.formatProvinceScope(summary.provinces, summary.isNationwide),
                    containerColor = MaterialTheme.colorScheme.surfaceVariant,
                    contentColor = MaterialTheme.colorScheme.onSurfaceVariant,
                    icon = Icons.Outlined.LocationOn,
                )
                summary.kpssCodes.take(2).forEach { code ->
                    val label = if (code.equals("NONE", ignoreCase = true)) "KPSS Şartsız" else "KPSS $code"
                    StatusPill(
                        text = label,
                        containerColor = MaterialTheme.colorScheme.primaryContainer,
                        contentColor = MaterialTheme.colorScheme.onPrimaryContainer,
                    )
                }
                if (summary.minScoreNumeric != null) {
                    StatusPill(
                        text = "Taban ${summary.minScoreNumeric.toString().removeSuffix(".0")}+",
                        containerColor = MaterialTheme.colorScheme.surfaceVariant,
                        contentColor = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
                if (summary.verifiedAll) {
                    val extendedColors = MaterialTheme.kamuColors
                    StatusPill(
                        text = "Resmî Kaynak",
                        containerColor = extendedColors.statusPositiveSoft,
                        contentColor = extendedColors.statusPositive,
                        icon = Icons.Outlined.Verified,
                    )
                }
            }
        }
    }
}

@Composable
private fun InstitutionSectionTabs(
    selectedTab: InstitutionDetailTab,
    positionCount: Int,
    provinceCount: Int,
    onSelectTab: (InstitutionDetailTab) -> Unit,
) {
    Surface(
        modifier = Modifier.fillMaxWidth(),
        color = MaterialTheme.colorScheme.surfaceVariant,
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusButton),
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(KamuFirsatTokens.SpaceXs),
            horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceXs),
        ) {
            InstitutionDetailTab.entries.forEach { tab ->
                val selected = tab == selectedTab
                val count = when (tab) {
                    InstitutionDetailTab.POSITIONS -> positionCount
                    InstitutionDetailTab.PROVINCES -> provinceCount
                }
                Surface(
                    modifier = Modifier
                        .weight(1f)
                        .heightIn(min = 44.dp)
                        .clip(RoundedCornerShape(10.dp))
                        .clickable { onSelectTab(tab) },
                    color = if (selected) MaterialTheme.colorScheme.surface else MaterialTheme.colorScheme.surfaceVariant,
                    shape = RoundedCornerShape(10.dp),
                    border = if (selected) {
                        BorderStroke(KamuFirsatTokens.BorderHairline, MaterialTheme.colorScheme.outlineVariant)
                    } else {
                        null
                    },
                ) {
                    Box(
                        modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
                        contentAlignment = Alignment.Center,
                    ) {
                        Text(
                            text = "${tab.label} ($count)",
                            style = MaterialTheme.typography.labelMedium,
                            color = if (selected) {
                                MaterialTheme.colorScheme.primary
                            } else {
                                MaterialTheme.colorScheme.onSurfaceVariant
                            },
                            fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Medium,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun ActiveProvinceFilterChip(
    province: String,
    onClear: () -> Unit,
) {
    Surface(
        modifier = Modifier.fillMaxWidth(),
        color = MaterialTheme.colorScheme.primaryContainer,
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusButton),
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 12.dp, vertical = 8.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(6.dp),
                modifier = Modifier.weight(1f),
            ) {
                Icon(
                    imageVector = Icons.Outlined.LocationOn,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.onPrimaryContainer,
                    modifier = Modifier.size(16.dp),
                )
                Text(
                    text = "İl filtresi: $province",
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.onPrimaryContainer,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
            }
            IconButton(
                onClick = onClear,
                modifier = Modifier.size(32.dp),
            ) {
                Icon(
                    imageVector = Icons.Outlined.Close,
                    contentDescription = "İl filtresini kaldır",
                    tint = MaterialTheme.colorScheme.onPrimaryContainer,
                    modifier = Modifier.size(18.dp),
                )
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun InstitutionPositionCard(
    position: InstitutionPosition,
    onClick: () -> Unit,
) {
    val kpssLabel = buildString {
        val codeText = when {
            position.kpssCodes.isNotEmpty() -> position.kpssCodes.joinToString(" / ") {
                if (it.equals("NONE", ignoreCase = true)) "KPSS Şartsız" else it
            }
            position.kpssType.isNotBlank() -> position.kpssType
            else -> "KPSS Belirsiz"
        }
        append(codeText)
        if (position.minScore.isNotBlank()) {
            append(" · ")
            append(position.minScore)
        } else if (position.minScoreNumeric != null) {
            append(" · ")
            append(position.minScoreNumeric.toString().removeSuffix(".0"))
            append("+")
        }
    }

    val provinceText = InstitutionGrouper.formatProvinceScope(
        provinces = position.provinces,
        isNationwide = position.provinces.any { InstitutionGrouper.isNationwideLabel(it) },
    )

    Surface(
        onClick = onClick,
        modifier = Modifier.fillMaxWidth(),
        color = MaterialTheme.colorScheme.surface,
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
        border = BorderStroke(KamuFirsatTokens.BorderHairline, MaterialTheme.colorScheme.outlineVariant),
    ) {
        Column(
            modifier = Modifier.padding(KamuFirsatTokens.SpaceLg),
            verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.Top,
            ) {
                Text(
                    text = position.positionTitle,
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.onSurface,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier
                        .weight(1f)
                        .padding(end = KamuFirsatTokens.SpaceSm),
                )
                CountdownBadge(
                    daysRemaining = position.daysRemaining,
                    status = position.status.ifBlank { "aktif" },
                )
            }

            if (position.listingTitle.isNotBlank() &&
                !position.listingTitle.equals(position.positionTitle, ignoreCase = true)
            ) {
                Text(
                    text = position.listingTitle,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                )
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(4.dp),
                    modifier = Modifier.weight(1f),
                ) {
                    Icon(
                        imageVector = Icons.Outlined.LocationOn,
                        contentDescription = null,
                        modifier = Modifier.size(15.dp),
                        tint = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Text(
                        text = provinceText,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                }

                if (position.quota.isNotBlank()) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(4.dp),
                    ) {
                        Icon(
                            imageVector = Icons.Outlined.People,
                            contentDescription = null,
                            modifier = Modifier.size(15.dp),
                            tint = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                        Text(
                            text = position.quota,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            maxLines = 1,
                        )
                    }
                }
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                FlowRow(
                    modifier = Modifier.weight(1f),
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    StatusPill(
                        text = kpssLabel,
                        containerColor = MaterialTheme.colorScheme.primaryContainer,
                        contentColor = MaterialTheme.colorScheme.onPrimaryContainer,
                    )
                    if (position.hasSpecialConditions) {
                        val extendedColors = MaterialTheme.kamuColors
                        StatusPill(
                            text = "Özel Şartlı",
                            containerColor = extendedColors.statusWarningSoft,
                            contentColor = extendedColors.statusWarning,
                            icon = Icons.Outlined.WarningAmber,
                        )
                    }
                    if (!position.endDate.isNullOrBlank()) {
                        val formattedEnd = ListingFormatters.formatDateTurkish(position.endDate)
                        if (formattedEnd != "Belirtilmedi") {
                            StatusPill(
                                text = "Son: $formattedEnd",
                                containerColor = MaterialTheme.colorScheme.surfaceVariant,
                                contentColor = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }
                }

                Icon(
                    imageVector = Icons.AutoMirrored.Outlined.KeyboardArrowRight,
                    contentDescription = "İlan detayına git",
                    tint = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.size(20.dp),
                )
            }
        }
    }
}

@Composable
private fun InstitutionProvinceRow(
    item: InstitutionProvince,
    isSelected: Boolean,
    onClick: () -> Unit,
) {
    val containerColor = when {
        isSelected -> MaterialTheme.colorScheme.primaryContainer
        item.isNationwide -> MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.45f)
        else -> MaterialTheme.colorScheme.surface
    }

    Surface(
        onClick = onClick,
        modifier = Modifier
            .fillMaxWidth()
            .heightIn(min = KamuFirsatTokens.TouchTargetMin),
        color = containerColor,
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
        border = BorderStroke(
            width = if (isSelected) KamuFirsatTokens.BorderEmphasis else KamuFirsatTokens.BorderHairline,
            color = if (isSelected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outlineVariant,
        ),
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = KamuFirsatTokens.SpaceLg, vertical = 14.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
        ) {
            Box(
                modifier = Modifier
                    .size(36.dp)
                    .clip(RoundedCornerShape(10.dp))
                    .background(
                        if (item.isNationwide) {
                            MaterialTheme.colorScheme.primaryContainer
                        } else {
                            MaterialTheme.colorScheme.surfaceVariant
                        },
                    ),
                contentAlignment = Alignment.Center,
            ) {
                Icon(
                    imageVector = if (item.isNationwide) Icons.Outlined.Public else Icons.Outlined.LocationOn,
                    contentDescription = null,
                    tint = if (item.isNationwide) {
                        MaterialTheme.colorScheme.onPrimaryContainer
                    } else {
                        MaterialTheme.colorScheme.onSurfaceVariant
                    },
                    modifier = Modifier.size(18.dp),
                )
            }

            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = if (item.isNationwide) "Türkiye Geneli" else item.province,
                    style = MaterialTheme.typography.titleSmall,
                    color = MaterialTheme.colorScheme.onSurface,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
                Text(
                    text = "${item.positionCount} pozisyon · ${item.listingCount} ilan",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }

            Icon(
                imageVector = Icons.AutoMirrored.Outlined.KeyboardArrowRight,
                contentDescription = "İldeki pozisyonları gör",
                tint = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.size(20.dp),
            )
        }
    }
}
