package com.kamufirsat.app.ui.discover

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
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.KeyboardArrowRight
import androidx.compose.material.icons.outlined.AutoAwesome
import androidx.compose.material.icons.outlined.Check
import androidx.compose.material.icons.outlined.Clear
import androidx.compose.material.icons.outlined.FilterList
import androidx.compose.material.icons.outlined.LocationOn
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.kamufirsat.app.core.util.InstitutionGrouper
import com.kamufirsat.app.core.util.InstitutionSummary
import com.kamufirsat.app.core.util.ListingFormatters
import com.kamufirsat.app.core.util.TurkeyProvinces
import com.kamufirsat.app.data.repository.ListingQueryParams
import com.kamufirsat.app.ui.components.CountdownBadge
import com.kamufirsat.app.ui.components.DisclaimerBanner
import com.kamufirsat.app.ui.components.EmptyStateCard
import com.kamufirsat.app.ui.components.InstitutionCardSkeleton
import com.kamufirsat.app.ui.components.InstitutionLogoBadge
import com.kamufirsat.app.ui.components.ListingSummaryCard
import com.kamufirsat.app.ui.components.OfflineCacheBanner
import com.kamufirsat.app.ui.components.StatusPill
import com.kamufirsat.app.ui.theme.KamuFirsatTokens
import com.kamufirsat.app.ui.theme.kamuColors

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DiscoverScreen(
    viewModel: DiscoverViewModel,
    onInstitutionClick: (institutionName: String, activeTab: String) -> Unit,
    onListingClick: (Int) -> Unit,
    onRequireAuth: (String) -> Unit,
    onShowSnackbar: (String) -> Unit,
    onOpenOnboarding: () -> Unit = {},
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    var showFilterSheet by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        viewModel.events.collect { event ->
            when (event) {
                is DiscoverUiEvent.ShowMessage -> onShowSnackbar(event.message)
                is DiscoverUiEvent.RequireLogin -> onRequireAuth(event.message)
                DiscoverUiEvent.OpenOnboarding -> onOpenOnboarding()
            }
        }
    }

    val subtitleText = when (state.viewMode) {
        DiscoverViewMode.INSTITUTIONS -> if (state.institutionTotalCount > 0) {
            "${state.institutionTotalCount} kurumda alım listeleniyor"
        } else {
            "Kurumlara Göre Kamu İlanları"
        }
        DiscoverViewMode.ALL_LISTINGS -> if (state.totalCount > 0) {
            "${state.totalCount} ilan listeleniyor"
        } else {
            "Türkiye Geneli Kamu İlanları"
        }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.background),
    ) {
        TopAppBar(
            colors = TopAppBarDefaults.topAppBarColors(
                containerColor = MaterialTheme.colorScheme.background,
            ),
            title = {
                Column {
                    Text(
                        text = "Kamu Fırsat",
                        style = MaterialTheme.typography.titleLarge,
                        color = MaterialTheme.colorScheme.onBackground,
                    )
                    Text(
                        text = subtitleText,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.kamuColors.textMuted,
                    )
                }
            },
            actions = {
                IconButton(onClick = { showFilterSheet = true }) {
                    if (state.activeAdvancedFilterCount > 0) {
                        BadgedBox(
                            badge = { Badge { Text("${state.activeAdvancedFilterCount}") } },
                        ) {
                            Icon(
                                imageVector = Icons.Outlined.FilterList,
                                contentDescription = "Filtreler",
                            )
                        }
                    } else {
                        Icon(
                            imageVector = Icons.Outlined.FilterList,
                            contentDescription = "Filtreler",
                        )
                    }
                }
            },
        )

        OutlinedTextField(
            value = state.filter.query.orEmpty(),
            onValueChange = { viewModel.updateSearchQuery(it) },
            placeholder = {
                Text(
                    text = if (state.viewMode == DiscoverViewMode.INSTITUTIONS) {
                        "Kurum, pozisyon veya il ara..."
                    } else {
                        "Kurum, unvan, il veya ilan ara..."
                    },
                    style = MaterialTheme.typography.bodyMedium,
                )
            },
            leadingIcon = {
                Icon(
                    imageVector = Icons.Outlined.Search,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            },
            trailingIcon = {
                if (!state.filter.query.isNullOrEmpty()) {
                    IconButton(onClick = { viewModel.updateSearchQuery("") }) {
                        Icon(Icons.Outlined.Clear, contentDescription = "Aramayı temizle")
                    }
                }
            },
            singleLine = true,
            shape = RoundedCornerShape(KamuFirsatTokens.RadiusInput),
            colors = OutlinedTextFieldDefaults.colors(
                focusedContainerColor = MaterialTheme.colorScheme.surface,
                unfocusedContainerColor = MaterialTheme.colorScheme.surface,
                unfocusedBorderColor = MaterialTheme.colorScheme.outlineVariant,
                focusedBorderColor = MaterialTheme.colorScheme.primary,
            ),
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = KamuFirsatTokens.SpaceLg, vertical = KamuFirsatTokens.SpaceXs),
        )

        DiscoverViewModeSwitcher(
            selected = state.viewMode,
            institutionCount = state.institutionTotalCount,
            listingCount = state.totalCount,
            onSelect = { viewModel.selectViewMode(it) },
            modifier = Modifier.padding(
                horizontal = KamuFirsatTokens.SpaceLg,
                vertical = KamuFirsatTokens.SpaceSm,
            ),
        )

        LazyRow(
            contentPadding = PaddingValues(horizontal = KamuFirsatTokens.SpaceLg, vertical = 2.dp),
            horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
        ) {
            item(key = "personalized_filter_chip") {
                FilterChip(
                    selected = state.isPersonalizedFilterActive,
                    onClick = { viewModel.togglePersonalizedFilter() },
                    leadingIcon = {
                        Icon(
                            imageVector = if (state.isPersonalizedFilterActive) {
                                Icons.Outlined.Check
                            } else {
                                Icons.Outlined.AutoAwesome
                            },
                            contentDescription = null,
                            modifier = Modifier.size(16.dp),
                        )
                    },
                    label = {
                        Text(
                            text = "Bana Uygun",
                            style = MaterialTheme.typography.labelMedium,
                        )
                    },
                    shape = RoundedCornerShape(999.dp),
                    colors = FilterChipDefaults.filterChipColors(
                        containerColor = MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.55f),
                        labelColor = MaterialTheme.colorScheme.onPrimaryContainer,
                        iconColor = MaterialTheme.colorScheme.onPrimaryContainer,
                        selectedContainerColor = MaterialTheme.colorScheme.primary,
                        selectedLabelColor = MaterialTheme.colorScheme.onPrimary,
                        selectedLeadingIconColor = MaterialTheme.colorScheme.onPrimary,
                    ),
                    border = FilterChipDefaults.filterChipBorder(
                        enabled = true,
                        selected = state.isPersonalizedFilterActive,
                        borderColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.35f),
                        selectedBorderColor = MaterialTheme.colorScheme.primary,
                    ),
                )
            }
            items(DiscoverCategoryTab.entries) { tab ->
                FilterChip(
                    selected = state.filter.tab == tab.apiValue,
                    onClick = { viewModel.selectTab(tab) },
                    label = {
                        Text(
                            text = tab.label,
                            style = MaterialTheme.typography.labelMedium,
                        )
                    },
                    shape = RoundedCornerShape(999.dp),
                    colors = FilterChipDefaults.filterChipColors(
                        containerColor = MaterialTheme.colorScheme.surface,
                        selectedContainerColor = MaterialTheme.colorScheme.primaryContainer,
                        selectedLabelColor = MaterialTheme.colorScheme.onPrimaryContainer,
                    ),
                    border = FilterChipDefaults.filterChipBorder(
                        enabled = true,
                        selected = state.filter.tab == tab.apiValue,
                        borderColor = MaterialTheme.colorScheme.outlineVariant,
                        selectedBorderColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.35f),
                    ),
                )
            }
        }

        if (state.isSlowLoading && !state.isOfflineFallback) {
            Surface(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(
                        horizontal = KamuFirsatTokens.SpaceLg,
                        vertical = KamuFirsatTokens.SpaceXs,
                    ),
                shape = RoundedCornerShape(KamuFirsatTokens.RadiusButton),
                color = MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.55f),
                border = BorderStroke(
                    width = KamuFirsatTokens.BorderHairline,
                    color = MaterialTheme.colorScheme.primary.copy(alpha = 0.25f),
                ),
            ) {
                Row(
                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    CircularProgressIndicator(
                        modifier = Modifier.size(16.dp),
                        strokeWidth = 2.dp,
                        color = MaterialTheme.colorScheme.primary,
                    )
                    Text(
                        text = "Sunucu uyanıyor, güncel ilanlar getiriliyor...",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onPrimaryContainer,
                    )
                }
            }
        }

        if (state.isOfflineFallback && !state.offlineBannerMessage.isNullOrBlank()) {
            OfflineCacheBanner(
                message = state.offlineBannerMessage.orEmpty(),
                onRetry = { viewModel.refresh() },
                modifier = Modifier.padding(
                    horizontal = KamuFirsatTokens.SpaceLg,
                    vertical = KamuFirsatTokens.SpaceXs,
                ),
            )
        }

        PullToRefreshBox(
            isRefreshing = state.isRefreshing,
            onRefresh = { viewModel.refresh() },
            modifier = Modifier.weight(1f),
        ) {
            when (state.viewMode) {
                DiscoverViewMode.INSTITUTIONS -> {
                    InstitutionsFeedContent(
                        state = state,
                        onInstitutionClick = { inst ->
                            onInstitutionClick(inst.institution, state.filter.tab)
                        },
                        onLoadMore = { viewModel.loadNextPage() },
                        onResetFilters = {
                            viewModel.updateSearchQuery("")
                            viewModel.resetAdvancedFilters()
                        },
                        onRefresh = { viewModel.refresh() },
                    )
                }
                DiscoverViewMode.ALL_LISTINGS -> {
                    AllListingsFeedContent(
                        state = state,
                        onListingClick = onListingClick,
                        onBookmarkClick = { viewModel.toggleBookmark(it) },
                        onLoadMore = { viewModel.loadNextPage() },
                        onResetFilters = {
                            viewModel.updateSearchQuery("")
                            viewModel.resetAdvancedFilters()
                        },
                        onRefresh = { viewModel.refresh() },
                    )
                }
            }
        }
    }

    if (showFilterSheet) {
        DiscoverFilterBottomSheet(
            current = state.filter,
            viewMode = state.viewMode,
            provinces = state.provinces,
            onDismiss = { showFilterSheet = false },
            onReset = {
                viewModel.resetAdvancedFilters()
                showFilterSheet = false
            },
            onApply = { city, includeNationwide, institution, kpssType, maxMinScore, includeSpecial, sort ->
                viewModel.applyAdvancedFilters(
                    city = city,
                    includeNationwide = includeNationwide,
                    institution = institution,
                    kpssType = kpssType,
                    maxMinScore = maxMinScore,
                    includeSpecial = includeSpecial,
                    sort = sort,
                )
                showFilterSheet = false
            },
        )
    }
}

@Composable
private fun DiscoverViewModeSwitcher(
    selected: DiscoverViewMode,
    institutionCount: Int,
    listingCount: Int,
    onSelect: (DiscoverViewMode) -> Unit,
    modifier: Modifier = Modifier,
) {
    Surface(
        modifier = modifier.fillMaxWidth(),
        color = MaterialTheme.colorScheme.surfaceVariant,
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusButton),
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(KamuFirsatTokens.SpaceXs),
            horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceXs),
        ) {
            DiscoverViewMode.entries.forEach { mode ->
                val isSelected = mode == selected
                val label = when (mode) {
                    DiscoverViewMode.INSTITUTIONS -> if (institutionCount > 0) {
                        "${mode.label} ($institutionCount)"
                    } else {
                        mode.label
                    }
                    DiscoverViewMode.ALL_LISTINGS -> if (listingCount > 0) {
                        "${mode.label} ($listingCount)"
                    } else {
                        mode.label
                    }
                }
                Surface(
                    modifier = Modifier
                        .weight(1f)
                        .heightIn(min = 40.dp)
                        .clip(RoundedCornerShape(9.dp))
                        .clickable { onSelect(mode) },
                    color = if (isSelected) MaterialTheme.colorScheme.surface else MaterialTheme.colorScheme.surfaceVariant,
                    shape = RoundedCornerShape(9.dp),
                    border = if (isSelected) {
                        BorderStroke(KamuFirsatTokens.BorderHairline, MaterialTheme.colorScheme.outlineVariant)
                    } else {
                        null
                    },
                ) {
                    Box(
                        modifier = Modifier.padding(horizontal = 10.dp, vertical = 8.dp),
                        contentAlignment = Alignment.Center,
                    ) {
                        Text(
                            text = label,
                            style = MaterialTheme.typography.labelMedium,
                            color = if (isSelected) {
                                MaterialTheme.colorScheme.primary
                            } else {
                                MaterialTheme.colorScheme.onSurfaceVariant
                            },
                            fontWeight = if (isSelected) FontWeight.SemiBold else FontWeight.Medium,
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
private fun InstitutionsFeedContent(
    state: DiscoverUiState,
    onInstitutionClick: (InstitutionSummary) -> Unit,
    onLoadMore: () -> Unit,
    onResetFilters: () -> Unit,
    onRefresh: () -> Unit,
) {
    when {
        state.isLoading && state.institutions.isEmpty() -> {
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(
                    horizontal = KamuFirsatTokens.SpaceLg,
                    vertical = KamuFirsatTokens.SpaceSm,
                ),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                items(count = 5, key = { "inst_skeleton_$it" }) {
                    InstitutionCardSkeleton()
                }
            }
        }
        state.institutions.isEmpty() -> {
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(KamuFirsatTokens.SpaceLg),
                verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
            ) {
                item {
                    EmptyStateCard(
                        title = "Eşleşen kurum bulunamadı",
                        description = state.errorMessage
                            ?: "Seçili kategori veya filtre kriterlerine uygun alım yapan kurum bulunamadı. Filtreleri genişleterek tekrar deneyebilirsiniz.",
                        actionLabel = if (state.activeAdvancedFilterCount > 0 || !state.filter.query.isNullOrBlank()) {
                            "Filtreleri Temizle"
                        } else {
                            "Yenile"
                        },
                        onAction = {
                            if (state.activeAdvancedFilterCount > 0 || !state.filter.query.isNullOrBlank()) {
                                onResetFilters()
                            } else {
                                onRefresh()
                            }
                        },
                    )
                }
                item {
                    DisclaimerBanner(text = state.disclaimer)
                }
            }
        }
        else -> {
            val listState = rememberLazyListState()
            val shouldLoadMore by remember(
                state.institutions.size,
                state.institutionHasNext,
                state.isLoadingMoreInstitutions,
                state.isOfflineFallback,
            ) {
                derivedStateOf {
                    if (!state.institutionHasNext || state.isLoadingMoreInstitutions || state.isOfflineFallback) {
                        false
                    } else {
                        val lastVisible = listState.layoutInfo.visibleItemsInfo.lastOrNull()?.index ?: 0
                        state.institutions.isNotEmpty() && lastVisible >= (state.institutions.size - 4).coerceAtLeast(0)
                    }
                }
            }

            LaunchedEffect(shouldLoadMore) {
                if (shouldLoadMore) {
                    onLoadMore()
                }
            }

            LazyColumn(
                state = listState,
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(
                    horizontal = KamuFirsatTokens.SpaceLg,
                    vertical = KamuFirsatTokens.SpaceSm,
                ),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                items(
                    items = state.institutions,
                    key = { ListingFormatters.turkishLower(it.institution) },
                ) { summary ->
                    InstitutionCard(
                        summary = summary,
                        onClick = { onInstitutionClick(summary) },
                    )
                }

                item(key = "institutions_pagination_footer") {
                    PaginationFooter(
                        isLoadingMore = state.isLoadingMoreInstitutions,
                        errorMessage = state.loadMoreInstitutionsErrorMessage,
                        hasNext = state.institutionHasNext,
                        isOfflineFallback = state.isOfflineFallback,
                        loadedCount = state.institutions.size,
                        totalCount = state.institutionTotalCount,
                        entityLabel = "kurum",
                        onRetry = onLoadMore,
                    )
                }

                item(key = "discover_disclaimer") {
                    Spacer(modifier = Modifier.height(KamuFirsatTokens.SpaceXs))
                    DisclaimerBanner(text = state.disclaimer)
                    Spacer(modifier = Modifier.height(KamuFirsatTokens.SpaceMd))
                }
            }
        }
    }
}

@Composable
private fun AllListingsFeedContent(
    state: DiscoverUiState,
    onListingClick: (Int) -> Unit,
    onBookmarkClick: (com.kamufirsat.app.data.local.entity.ListingEntity) -> Unit,
    onLoadMore: () -> Unit,
    onResetFilters: () -> Unit,
    onRefresh: () -> Unit,
) {
    when {
        state.isLoading && state.listings.isEmpty() -> {
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(
                    horizontal = KamuFirsatTokens.SpaceLg,
                    vertical = KamuFirsatTokens.SpaceSm,
                ),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                items(count = 5, key = { "listing_skeleton_$it" }) {
                    InstitutionCardSkeleton()
                }
            }
        }
        state.listings.isEmpty() -> {
            LazyColumn(
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(KamuFirsatTokens.SpaceLg),
                verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
            ) {
                item {
                    EmptyStateCard(
                        title = "Eşleşen ilan bulunamadı",
                        description = state.errorMessage
                            ?: "Seçili kategori veya filtre kriterlerine uygun ilan bulunamadı. Filtreleri genişleterek tekrar deneyebilirsiniz.",
                        actionLabel = if (state.activeAdvancedFilterCount > 0 || !state.filter.query.isNullOrBlank()) {
                            "Filtreleri Temizle"
                        } else {
                            "Yenile"
                        },
                        onAction = {
                            if (state.activeAdvancedFilterCount > 0 || !state.filter.query.isNullOrBlank()) {
                                onResetFilters()
                            } else {
                                onRefresh()
                            }
                        },
                    )
                }
                item {
                    DisclaimerBanner(text = state.disclaimer)
                }
            }
        }
        else -> {
            val listState = rememberLazyListState()
            val shouldLoadMore by remember(
                state.listings.size,
                state.hasNext,
                state.isLoadingMore,
                state.isOfflineFallback,
            ) {
                derivedStateOf {
                    if (!state.hasNext || state.isLoadingMore || state.isOfflineFallback) {
                        false
                    } else {
                        val lastVisible = listState.layoutInfo.visibleItemsInfo.lastOrNull()?.index ?: 0
                        state.listings.isNotEmpty() && lastVisible >= (state.listings.size - 4).coerceAtLeast(0)
                    }
                }
            }

            LaunchedEffect(shouldLoadMore) {
                if (shouldLoadMore) {
                    onLoadMore()
                }
            }

            LazyColumn(
                state = listState,
                modifier = Modifier.fillMaxSize(),
                contentPadding = PaddingValues(
                    horizontal = KamuFirsatTokens.SpaceLg,
                    vertical = KamuFirsatTokens.SpaceSm,
                ),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                items(state.listings, key = { it.id }) { listing ->
                    ListingSummaryCard(
                        listing = listing,
                        onClick = { onListingClick(listing.id) },
                        onBookmarkClick = { onBookmarkClick(listing) },
                    )
                }

                item(key = "pagination_footer") {
                    PaginationFooter(
                        isLoadingMore = state.isLoadingMore,
                        errorMessage = state.loadMoreErrorMessage,
                        hasNext = state.hasNext,
                        isOfflineFallback = state.isOfflineFallback,
                        loadedCount = state.listings.size,
                        totalCount = state.totalCount,
                        entityLabel = "ilan",
                        onRetry = onLoadMore,
                    )
                }

                item(key = "discover_disclaimer") {
                    Spacer(modifier = Modifier.height(KamuFirsatTokens.SpaceXs))
                    DisclaimerBanner(text = state.disclaimer)
                    Spacer(modifier = Modifier.height(KamuFirsatTokens.SpaceMd))
                }
            }
        }
    }
}

/**
 * DESIGN.md sıfır karmaşa kuralına uygun 3 satırlı border-first Kurum Kartı.
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun InstitutionCard(
    summary: InstitutionSummary,
    onClick: () -> Unit,
) {
    val provinceScope = InstitutionGrouper.formatProvinceScope(
        provinces = summary.provinces,
        isNationwide = summary.isNationwide,
    )
    val kpssLabels = summary.kpssCodes.take(2).map { code ->
        if (code.equals("NONE", ignoreCase = true)) "KPSS Şartsız" else code
    }

    Surface(
        onClick = onClick,
        modifier = Modifier.fillMaxWidth(),
        color = MaterialTheme.colorScheme.surface,
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
        border = BorderStroke(KamuFirsatTokens.BorderHairline, MaterialTheme.colorScheme.outlineVariant),
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(KamuFirsatTokens.SpaceLg),
            verticalAlignment = Alignment.Top,
            horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
        ) {
            InstitutionLogoBadge(
                institutionName = summary.institution,
                logoUrl = summary.logoUrl,
                institutionCategory = summary.institutionCategory,
                size = KamuFirsatTokens.MonogramSize,
            )

            Column(
                modifier = Modifier.weight(1f),
                verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                // Satır 1: Kurum adı + tek aciliyet / kalan gün rozeti
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.Top,
                ) {
                    Text(
                        text = summary.institution,
                        style = MaterialTheme.typography.titleMedium,
                        color = MaterialTheme.colorScheme.onSurface,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier
                            .weight(1f)
                            .padding(end = KamuFirsatTokens.SpaceSm),
                    )
                    if (summary.daysRemaining != null) {
                        CountdownBadge(
                            daysRemaining = summary.daysRemaining,
                            status = "aktif",
                        )
                    }
                }

                // Satır 2: İlan/pozisyon özeti + il kapsamı
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
                ) {
                    Text(
                        text = "${summary.listingCount} ilan · ${summary.positionCount} pozisyon",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        maxLines = 1,
                    )
                    Icon(
                        imageVector = Icons.Outlined.LocationOn,
                        contentDescription = null,
                        tint = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.size(14.dp),
                    )
                    Text(
                        text = provinceScope,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.weight(1f),
                    )
                }

                // Satır 3: En fazla 3 sessiz etiket + zarif yön oku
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
                        kpssLabels.forEach { label ->
                            StatusPill(
                                text = label,
                                containerColor = MaterialTheme.colorScheme.surfaceVariant,
                                contentColor = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                        if (summary.minScoreNumeric != null && kpssLabels.size < 3) {
                            StatusPill(
                                text = "Taban ${summary.minScoreNumeric.toString().removeSuffix(".0")}+",
                                containerColor = MaterialTheme.colorScheme.surfaceVariant,
                                contentColor = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }

                    Icon(
                        imageVector = Icons.AutoMirrored.Outlined.KeyboardArrowRight,
                        contentDescription = "Kurumu incele",
                        tint = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.size(20.dp),
                    )
                }
            }
        }
    }
}

@Composable
private fun PaginationFooter(
    isLoadingMore: Boolean,
    errorMessage: String?,
    hasNext: Boolean,
    isOfflineFallback: Boolean,
    loadedCount: Int,
    totalCount: Int,
    entityLabel: String,
    onRetry: () -> Unit,
) {
    when {
        isLoadingMore -> {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(vertical = 12.dp),
                contentAlignment = Alignment.Center,
            ) {
                CircularProgressIndicator(modifier = Modifier.size(28.dp), strokeWidth = 2.5.dp)
            }
        }
        !errorMessage.isNullOrBlank() -> {
            Card(
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.errorContainer.copy(alpha = 0.7f),
                ),
            ) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 12.dp, vertical = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Text(
                        text = "Daha fazla $entityLabel yüklenemedi.",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onErrorContainer,
                        modifier = Modifier.weight(1f),
                    )
                    TextButton(onClick = onRetry) {
                        Text("Tekrar Dene")
                    }
                }
            }
        }
        !hasNext && !isOfflineFallback -> {
            Text(
                text = "Tüm eşleşen ${entityLabel}lar görüntülendi ($loadedCount/${maxOf(totalCount, loadedCount)})",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.kamuColors.textMuted,
                textAlign = TextAlign.Center,
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(vertical = 8.dp),
            )
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
private fun DiscoverFilterBottomSheet(
    current: ListingQueryParams,
    viewMode: DiscoverViewMode,
    provinces: List<String>,
    onDismiss: () -> Unit,
    onReset: () -> Unit,
    onApply: (
        city: String?,
        includeNationwide: Boolean,
        institution: String?,
        kpssType: String?,
        maxMinScore: Double?,
        includeSpecial: Boolean,
        sort: String,
    ) -> Unit,
) {
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    var selectedCity by remember { mutableStateOf(current.city) }
    var includeNationwide by remember { mutableStateOf(current.includeNationwide) }
    var citySearch by remember { mutableStateOf("") }
    var institution by remember { mutableStateOf(current.institution.orEmpty()) }
    var selectedKpss by remember { mutableStateOf(current.kpssType) }
    var maxScoreInput by remember {
        mutableStateOf(current.maxMinScore?.toString()?.removeSuffix(".0").orEmpty())
    }
    var includeSpecial by remember { mutableStateOf(current.includeSpecial) }
    var selectedSort by remember { mutableStateOf(current.sort) }

    val filteredProvinces = remember(citySearch, provinces) {
        val all = listOf(TurkeyProvinces.NATIONWIDE) + provinces
        if (citySearch.isBlank()) {
            all
        } else {
            val needle = ListingFormatters.turkishLower(citySearch.trim())
            all.filter { ListingFormatters.turkishLower(it).contains(needle) }
        }
    }

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = sheetState,
        containerColor = MaterialTheme.kamuColors.surfaceElevated,
        shape = RoundedCornerShape(
            topStart = KamuFirsatTokens.RadiusSheet,
            topEnd = KamuFirsatTokens.RadiusSheet,
        ),
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = 20.dp, vertical = 8.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text("Gelişmiş Filtreler", style = MaterialTheme.typography.titleLarge)
                TextButton(onClick = onReset) {
                    Text("Temizle")
                }
            }

            Text("Sıralama", style = MaterialTheme.typography.titleSmall)
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                FilterChip(
                    selected = selectedSort == "deadline_asc",
                    onClick = { selectedSort = "deadline_asc" },
                    label = { Text("En Yakın Son Tarih") },
                )
                if (viewMode == DiscoverViewMode.INSTITUTIONS) {
                    FilterChip(
                        selected = selectedSort == "listing_count_desc",
                        onClick = { selectedSort = "listing_count_desc" },
                        label = { Text("En Çok İlan") },
                    )
                    FilterChip(
                        selected = selectedSort == "name_asc",
                        onClick = { selectedSort = "name_asc" },
                        label = { Text("Kurum Adı (A-Z)") },
                    )
                } else {
                    FilterChip(
                        selected = selectedSort == "newest",
                        onClick = { selectedSort = "newest" },
                        label = { Text("En Yeni İlanlar") },
                    )
                }
            }

            HorizontalDivider()

            Text("KPSS Puan Türü", style = MaterialTheme.typography.titleSmall)
            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                FilterChip(
                    selected = selectedKpss == null,
                    onClick = { selectedKpss = null },
                    label = { Text("Tümü") },
                )
                TurkeyProvinces.KPSS_TYPES.forEach { code ->
                    FilterChip(
                        selected = selectedKpss == code,
                        onClick = { selectedKpss = if (selectedKpss == code) null else code },
                        label = { Text(if (code == "NONE") "KPSS Şartsız" else code) },
                    )
                }
            }

            OutlinedTextField(
                value = maxScoreInput,
                onValueChange = { input ->
                    if (input.length <= 6 && input.all { it.isDigit() || it == '.' || it == ',' }) {
                        maxScoreInput = input
                    }
                },
                label = { Text("Puanımla Başvurabileceklerim (KPSS Puanım)") },
                placeholder = { Text("Örn: 72.5 (boş = tüm puanlar)") },
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
            )

            OutlinedTextField(
                value = institution,
                onValueChange = { institution = it },
                label = { Text("Kurum Adı") },
                placeholder = { Text("Örn: Sağlık Bakanlığı, Adalet, Belediye...") },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
            )

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Column(modifier = Modifier.weight(1f)) {
                    Text("Özel Şartlı İlanları Göster", style = MaterialTheme.typography.titleSmall)
                    Text(
                        text = "Ehliyet, sertifika, meslek lisesi bölümü vb. şart içeren ilanlar",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
                Switch(
                    checked = includeSpecial,
                    onCheckedChange = { includeSpecial = it },
                )
            }

            HorizontalDivider()

            Text(
                text = "İl Seçimi (${selectedCity ?: "Tüm Türkiye — 81 İl"})",
                style = MaterialTheme.typography.titleSmall,
            )
            OutlinedTextField(
                value = citySearch,
                onValueChange = { citySearch = it },
                placeholder = { Text("İl ara (81 il veya TÜRKİYE GENELİ)...") },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
            )
            LazyRow(
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                modifier = Modifier.heightIn(min = 40.dp),
            ) {
                item {
                    FilterChip(
                        selected = selectedCity == null,
                        onClick = { selectedCity = null },
                        label = { Text("Tüm İller (81)") },
                    )
                }
                items(filteredProvinces) { city ->
                    FilterChip(
                        selected = selectedCity == city,
                        onClick = { selectedCity = if (selectedCity == city) null else city },
                        label = { Text(city) },
                    )
                }
            }

            if (selectedCity != null && selectedCity != TurkeyProvinces.NATIONWIDE) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = "\"TÜRKİYE GENELİ\" ilanlarını da dahil et",
                        style = MaterialTheme.typography.bodyMedium,
                        modifier = Modifier.weight(1f),
                    )
                    Switch(
                        checked = includeNationwide,
                        onCheckedChange = { includeNationwide = it },
                    )
                }
            }

            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(top = 8.dp, bottom = 20.dp),
                horizontalArrangement = Arrangement.spacedBy(12.dp),
            ) {
                OutlinedButton(
                    onClick = onDismiss,
                    modifier = Modifier.weight(1f),
                ) {
                    Text("Vazgeç")
                }
                Button(
                    onClick = {
                        val parsedScore = maxScoreInput
                            .replace(',', '.')
                            .toDoubleOrNull()
                            ?.coerceIn(0.0, 100.0)
                        onApply(
                            selectedCity,
                            includeNationwide,
                            institution.trim().takeIf { it.isNotEmpty() },
                            selectedKpss,
                            parsedScore,
                            includeSpecial,
                            selectedSort,
                        )
                    },
                    modifier = Modifier.weight(1f),
                ) {
                    Text("Uygula")
                }
            }
        }
    }
}
