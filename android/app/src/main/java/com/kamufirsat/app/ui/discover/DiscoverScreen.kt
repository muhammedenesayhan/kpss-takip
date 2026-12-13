package com.kamufirsat.app.ui.discover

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
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Clear
import androidx.compose.material.icons.outlined.FilterList
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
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
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.kamufirsat.app.core.util.ListingFormatters
import com.kamufirsat.app.core.util.TurkeyProvinces
import com.kamufirsat.app.data.repository.ListingQueryParams
import com.kamufirsat.app.ui.components.DisclaimerBanner
import com.kamufirsat.app.ui.components.EmptyStateCard
import com.kamufirsat.app.ui.components.ListingSummaryCard
import com.kamufirsat.app.ui.components.OfflineCacheBanner

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DiscoverScreen(
    viewModel: DiscoverViewModel,
    onListingClick: (Int) -> Unit,
    onRequireAuth: (String) -> Unit,
    onShowSnackbar: (String) -> Unit,
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    var showFilterSheet by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        viewModel.events.collect { event ->
            when (event) {
                is DiscoverUiEvent.ShowMessage -> onShowSnackbar(event.message)
                is DiscoverUiEvent.RequireLogin -> onRequireAuth(event.message)
            }
        }
    }

    Column(modifier = Modifier.fillMaxSize()) {
        TopAppBar(
            title = {
                Column {
                    Text(
                        text = "Kamu Fırsat",
                        style = MaterialTheme.typography.titleLarge,
                    )
                    Text(
                        text = if (state.totalCount > 0) {
                            "${state.totalCount} ilan listeleniyor"
                        } else {
                            "Türkiye Geneli Kamu İlanları"
                        },
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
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
            placeholder = { Text("Kurum, unvan, il veya ilan ara...") },
            leadingIcon = { Icon(Icons.Outlined.Search, contentDescription = null) },
            trailingIcon = {
                if (!state.filter.query.isNullOrEmpty()) {
                    IconButton(onClick = { viewModel.updateSearchQuery("") }) {
                        Icon(Icons.Outlined.Clear, contentDescription = "Aramayı temizle")
                    }
                }
            },
            singleLine = true,
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 16.dp, vertical = 4.dp),
        )

        LazyRow(
            contentPadding = PaddingValues(horizontal = 16.dp, vertical = 6.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            items(DiscoverCategoryTab.entries) { tab ->
                FilterChip(
                    selected = state.filter.tab == tab.apiValue,
                    onClick = { viewModel.selectTab(tab) },
                    label = { Text(tab.label) },
                )
            }
        }

        if (state.isOfflineFallback && !state.offlineBannerMessage.isNullOrBlank()) {
            OfflineCacheBanner(
                message = state.offlineBannerMessage.orEmpty(),
                onRetry = { viewModel.refresh() },
                modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp),
            )
        }

        PullToRefreshBox(
            isRefreshing = state.isRefreshing,
            onRefresh = { viewModel.refresh() },
            modifier = Modifier.weight(1f),
        ) {
            when {
                state.isLoading && state.listings.isEmpty() -> {
                    Box(
                        modifier = Modifier.fillMaxSize(),
                        contentAlignment = Alignment.Center,
                    ) {
                        CircularProgressIndicator()
                    }
                }
                state.listings.isEmpty() -> {
                    LazyColumn(
                        modifier = Modifier.fillMaxSize(),
                        contentPadding = PaddingValues(16.dp),
                        verticalArrangement = Arrangement.spacedBy(12.dp),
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
                                        viewModel.updateSearchQuery("")
                                        viewModel.resetAdvancedFilters()
                                    } else {
                                        viewModel.refresh()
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
                            viewModel.loadNextPage()
                        }
                    }

                    LazyColumn(
                        state = listState,
                        modifier = Modifier.fillMaxSize(),
                        contentPadding = PaddingValues(horizontal = 16.dp, vertical = 8.dp),
                        verticalArrangement = Arrangement.spacedBy(10.dp),
                    ) {
                        items(state.listings, key = { it.id }) { listing ->
                            ListingSummaryCard(
                                listing = listing,
                                onClick = { onListingClick(listing.id) },
                                onBookmarkClick = { viewModel.toggleBookmark(listing) },
                            )
                        }
                        item(key = "pagination_footer") {
                            when {
                                state.isLoadingMore -> {
                                    Box(
                                        modifier = Modifier
                                            .fillMaxWidth()
                                            .padding(vertical = 12.dp),
                                        contentAlignment = Alignment.Center,
                                    ) {
                                        CircularProgressIndicator(modifier = Modifier.size(28.dp), strokeWidth = 2.5.dp)
                                    }
                                }
                                !state.loadMoreErrorMessage.isNullOrBlank() -> {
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
                                                text = "Daha fazla ilan yüklenemedi.",
                                                style = MaterialTheme.typography.bodySmall,
                                                color = MaterialTheme.colorScheme.onErrorContainer,
                                                modifier = Modifier.weight(1f),
                                            )
                                            TextButton(onClick = { viewModel.loadNextPage() }) {
                                                Text("Tekrar Dene")
                                            }
                                        }
                                    }
                                }
                                !state.hasNext && !state.isOfflineFallback -> {
                                    Text(
                                        text = "Tüm eşleşen ilanlar görüntülendi (${state.listings.size}/${maxOf(state.totalCount, state.listings.size)})",
                                        style = MaterialTheme.typography.bodySmall,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                        textAlign = TextAlign.Center,
                                        modifier = Modifier
                                            .fillMaxWidth()
                                            .padding(vertical = 8.dp),
                                    )
                                }
                            }
                        }
                        item(key = "discover_disclaimer") {
                            Spacer(modifier = Modifier.height(4.dp))
                            DisclaimerBanner(text = state.disclaimer)
                            Spacer(modifier = Modifier.height(12.dp))
                        }
                    }
                }
            }
        }
    }

    if (showFilterSheet) {
        DiscoverFilterBottomSheet(
            current = state.filter,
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

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
private fun DiscoverFilterBottomSheet(
    current: ListingQueryParams,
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

            // Sıralama
            Text("Sıralama", style = MaterialTheme.typography.titleSmall)
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                FilterChip(
                    selected = selectedSort == "deadline_asc",
                    onClick = { selectedSort = "deadline_asc" },
                    label = { Text("En Yakın Son Tarih") },
                )
                FilterChip(
                    selected = selectedSort == "newest",
                    onClick = { selectedSort = "newest" },
                    label = { Text("En Yeni İlanlar") },
                )
            }

            HorizontalDivider()

            // KPSS Puan Türü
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

            // Taban puan üst sınırı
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

            // Kurum arama
            OutlinedTextField(
                value = institution,
                onValueChange = { institution = it },
                label = { Text("Kurum Adı") },
                placeholder = { Text("Örn: Sağlık Bakanlığı, Adalet, Belediye...") },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
            )

            // Özel şart anahtarı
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

            // 81 İl Seçimi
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
