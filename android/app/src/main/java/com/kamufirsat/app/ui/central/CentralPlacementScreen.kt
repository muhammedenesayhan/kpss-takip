package com.kamufirsat.app.ui.central

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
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
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.KeyboardArrowRight
import androidx.compose.material.icons.automirrored.outlined.Launch
import androidx.compose.material.icons.automirrored.outlined.MenuBook
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.Clear
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.ContentCopy
import androidx.compose.material.icons.outlined.Description
import androidx.compose.material.icons.outlined.ExpandLess
import androidx.compose.material.icons.outlined.ExpandMore
import androidx.compose.material.icons.outlined.LocationOn
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material3.Button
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
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.kamufirsat.app.core.util.ListingFormatters
import com.kamufirsat.app.core.util.SafeUrlOpener
import com.kamufirsat.app.data.remote.dto.CentralInstitutionSummary
import com.kamufirsat.app.data.remote.dto.CentralLevelSummaryDto
import com.kamufirsat.app.data.remote.dto.CentralPlacementBundle
import com.kamufirsat.app.data.remote.dto.CentralPosition
import com.kamufirsat.app.data.remote.dto.CentralQualificationDetail
import com.kamufirsat.app.data.repository.CentralPlacementFilterEngine
import com.kamufirsat.app.ui.components.DisclaimerBanner
import com.kamufirsat.app.ui.components.EmptyStateCard
import com.kamufirsat.app.ui.components.InfoKeyValueRow
import com.kamufirsat.app.ui.components.InstitutionCardSkeleton
import com.kamufirsat.app.ui.components.InstitutionLogoBadge
import com.kamufirsat.app.ui.components.OFFICIAL_DISCLAIMER_TEXT
import com.kamufirsat.app.ui.components.StatusPill
import com.kamufirsat.app.ui.theme.KamuFirsatTokens
import com.kamufirsat.app.ui.theme.kamuColors

private data class QualificationCategoryOption(
    val code: String?,
    val label: String,
)

private val QUALIFICATION_CATEGORY_OPTIONS = listOf(
    QualificationCategoryOption(null, "Tümü"),
    QualificationCategoryOption("education", "Eğitim"),
    QualificationCategoryOption("certificate", "Sertifika"),
    QualificationCategoryOption("driver_license", "Ehliyet"),
    QualificationCategoryOption("language", "Yabancı Dil"),
    QualificationCategoryOption("security", "Güvenlik"),
    QualificationCategoryOption("gender_age", "Cinsiyet/Yaş"),
    QualificationCategoryOption("special_condition", "Özel Şart"),
)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun CentralPlacementScreen(
    viewModel: CentralPlacementViewModel,
    onShowSnackbar: (String) -> Unit,
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    val context = LocalContext.current
    var showProvinceSheet by remember { mutableStateOf(false) }

    val bundle = state.bundle
    val periodSubtitle = remember(bundle) {
        if (bundle == null) {
            "ÖSYM KPSS Merkezi Yerleştirme"
        } else {
            val range = formatPeriodRange(bundle)
            if (range.isNotBlank()) "${bundle.periodCode} · $range" else bundle.periodCode.ifBlank { "ÖSYM Merkezi Yerleştirme" }
        }
    }

    fun openExternalUrl(url: String, errorLabel: String) {
        val opened = SafeUrlOpener.openInCustomTab(context, url)
        if (!opened) {
            onShowSnackbar(errorLabel)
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
                        text = "Merkezi Atama",
                        style = MaterialTheme.typography.titleLarge,
                        color = MaterialTheme.colorScheme.onBackground,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                    Text(
                        text = periodSubtitle,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.kamuColors.textMuted,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
            },
            actions = {
                TextButton(
                    onClick = { viewModel.openGuideSheet() },
                    enabled = bundle != null,
                ) {
                    Icon(
                        imageVector = Icons.AutoMirrored.Outlined.MenuBook,
                        contentDescription = null,
                        modifier = Modifier.size(18.dp),
                    )
                    Spacer(modifier = Modifier.width(4.dp))
                    Text("Rehber")
                }
            },
        )

        when {
            state.isLoading && bundle == null -> {
                LazyColumn(
                    modifier = Modifier.fillMaxSize(),
                    contentPadding = PaddingValues(
                        horizontal = KamuFirsatTokens.SpaceLg,
                        vertical = KamuFirsatTokens.SpaceSm,
                    ),
                    verticalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    items(count = 5, key = { "central_skeleton_$it" }) {
                        InstitutionCardSkeleton()
                    }
                }
            }
            bundle == null -> {
                Box(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(KamuFirsatTokens.SpaceLg),
                    contentAlignment = Alignment.Center,
                ) {
                    EmptyStateCard(
                        title = "Merkezi atama verisi yüklenemedi",
                        description = state.errorMessage
                            ?: "ÖSYM KPSS merkezi yerleştirme kılavuzu şu anda okunamadı.",
                        actionLabel = "Tekrar Dene",
                        onAction = { viewModel.retryLoad() },
                    )
                }
            }
            else -> {
                CentralPlacementLoadedContent(
                    state = state,
                    bundle = bundle,
                    onSelectLevel = viewModel::selectLevel,
                    onSelectViewMode = viewModel::selectViewMode,
                    onUpdateQuery = viewModel::updateQuery,
                    onSelectInstitution = viewModel::selectInstitution,
                    onClearInstitution = viewModel::clearInstitution,
                    onOpenProvincePicker = { showProvinceSheet = true },
                    onClearProvince = { viewModel.selectProvince(null) },
                    onClearCode = viewModel::clearQualificationCodeFilter,
                    onSelectQualificationCode = viewModel::selectQualificationCodeFilter,
                    onSelectQualificationCategory = viewModel::selectQualificationCategory,
                    onToggleGeneralOnly = viewModel::toggleGeneralOnly,
                    onToggleNoSpecial = viewModel::toggleNoSpecialConditions,
                    onClearAllFilters = viewModel::clearAllFilters,
                    onOpenPositionDetail = viewModel::openPositionDetail,
                    onOpenGuideSheet = viewModel::openGuideSheet,
                    onOpenApplyUrl = {
                        openExternalUrl(
                            bundle.applyUrl.ifBlank { "https://ais.osym.gov.tr" },
                            "ÖSYM AİS bağlantısı açılamadı.",
                        )
                    },
                )
            }
        }
    }

    if (showProvinceSheet && bundle != null) {
        CentralProvincePickerBottomSheet(
            provinces = state.availableProvinces,
            selectedProvince = state.selectedProvince,
            onSelect = { province ->
                viewModel.selectProvince(province)
                showProvinceSheet = false
            },
            onDismiss = { showProvinceSheet = false },
        )
    }

    val activePosition = state.selectedPosition
    if (activePosition != null && bundle != null) {
        CentralPositionDetailBottomSheet(
            position = activePosition,
            applyUrl = bundle.applyUrl.ifBlank { "https://ais.osym.gov.tr" },
            disclaimer = bundle.disclaimer.ifBlank { OFFICIAL_DISCLAIMER_TEXT },
            onCopyCode = { code ->
                val clipboard = context.getSystemService(Context.CLIPBOARD_SERVICE) as? ClipboardManager
                clipboard?.setPrimaryClip(ClipData.newPlainText("ÖSYM Tercih Kodu", code))
                onShowSnackbar("ÖSYM kodu kopyalandı: $code")
            },
            onOpenApply = { url ->
                openExternalUrl(url, "ÖSYM AİS bağlantısı açılamadı.")
            },
            onDismiss = { viewModel.dismissPositionDetail() },
        )
    }

    if (state.showGuideSheet && bundle != null) {
        CentralGuideAndDocumentsBottomSheet(
            bundle = bundle,
            onOpenApply = {
                openExternalUrl(
                    bundle.applyUrl.ifBlank { "https://ais.osym.gov.tr" },
                    "ÖSYM AİS bağlantısı açılamadı.",
                )
            },
            onDismiss = { viewModel.dismissGuideSheet() },
        )
    }
}

@Composable
private fun CentralPlacementLoadedContent(
    state: CentralPlacementUiState,
    bundle: CentralPlacementBundle,
    onSelectLevel: (String) -> Unit,
    onSelectViewMode: (CentralViewMode) -> Unit,
    onUpdateQuery: (String) -> Unit,
    onSelectInstitution: (String) -> Unit,
    onClearInstitution: () -> Unit,
    onOpenProvincePicker: () -> Unit,
    onClearProvince: () -> Unit,
    onClearCode: () -> Unit,
    onSelectQualificationCode: (String) -> Unit,
    onSelectQualificationCategory: (String?) -> Unit,
    onToggleGeneralOnly: () -> Unit,
    onToggleNoSpecial: () -> Unit,
    onClearAllFilters: () -> Unit,
    onOpenPositionDetail: (CentralPosition) -> Unit,
    onOpenGuideSheet: () -> Unit,
    onOpenApplyUrl: () -> Unit,
) {
    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        contentPadding = PaddingValues(
            horizontal = KamuFirsatTokens.SpaceLg,
            vertical = KamuFirsatTokens.SpaceSm,
        ),
        verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
    ) {
        // 1. Kompakt Dönem & Eylem Kartı
        item(key = "period_banner") {
            CentralPeriodBannerCard(
                bundle = bundle,
                levelSummary = state.currentLevelSummary,
                onOpenGuideSheet = onOpenGuideSheet,
                onOpenApplyUrl = onOpenApplyUrl,
            )
        }

        // 2. Öğrenim Düzeyi Seçici (Ortaöğretim P94 | Ön Lisans P93 | Lisans P3)
        item(key = "level_selector") {
            EducationLevelSelectorRow(
                levels = bundle.levels,
                selectedLevel = state.selectedLevel,
                onSelectLevel = onSelectLevel,
            )
        }

        // 3. Arama Çubuğu
        item(key = "search_bar") {
            OutlinedTextField(
                value = state.query,
                onValueChange = onUpdateQuery,
                placeholder = {
                    Text(
                        text = if (state.viewMode == CentralViewMode.QUALIFICATIONS) {
                            "Nitelik kodu, bölüm veya şart ara (örn. 7348, 6225)..."
                        } else {
                            "Kurum, unvan, il, ÖSYM kodu veya nitelik kodu ara..."
                        },
                        style = MaterialTheme.typography.bodyMedium,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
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
                    if (state.query.isNotEmpty()) {
                        IconButton(onClick = { onUpdateQuery("") }) {
                            Icon(Icons.Outlined.Clear, contentDescription = "Aramayı temizle")
                        }
                    }
                },
                singleLine = true,
                shape = RoundedCornerShape(KamuFirsatTokens.RadiusInput),
                colors = OutlinedTextFieldDefaults.colors(
                    focusedContainerColor = MaterialTheme.colorScheme.surface,
                    unfocusedContainerColor = MaterialTheme.colorScheme.surface,
                    unfocusedBorderColor = MaterialTheme.kamuColors.hairline,
                    focusedBorderColor = MaterialTheme.colorScheme.primary,
                ),
                modifier = Modifier.fillMaxWidth(),
            )
        }

        // 4. Alt Görünüm Seçici (Kurumlar | Kadrolar | Kod Sözlüğü)
        item(key = "submode_switcher") {
            CentralSubModeSwitcher(
                selected = state.viewMode,
                institutionCount = state.institutions.size,
                positionCount = state.positions.size,
                qualificationCount = state.qualifications.size,
                onSelect = onSelectViewMode,
            )
        }

        // 5. Hızlı Filtre Çipleri
        item(key = "quick_filters") {
            if (state.viewMode == CentralViewMode.QUALIFICATIONS) {
                QualificationCategoryFilterRow(
                    selectedCategory = state.selectedQualificationCategory,
                    onSelectCategory = onSelectQualificationCategory,
                )
            } else {
                CentralQuickFiltersRow(
                    state = state,
                    onClearInstitution = onClearInstitution,
                    onClearCode = onClearCode,
                    onOpenProvincePicker = onOpenProvincePicker,
                    onClearProvince = onClearProvince,
                    onToggleGeneralOnly = onToggleGeneralOnly,
                    onToggleNoSpecial = onToggleNoSpecial,
                    onClearAll = onClearAllFilters,
                )
            }
        }

        // 6. Seçili Alt Mod İçeriği
        when (state.viewMode) {
            CentralViewMode.INSTITUTIONS -> {
                if (state.institutions.isEmpty()) {
                    item(key = "empty_institutions") {
                        EmptyStateCard(
                            title = "Eşleşen kurum bulunamadı",
                            description = "Seçili öğrenim düzeyi ve filtre kriterlerine uyan merkezi atama kurumu bulunamadı.",
                            actionLabel = if (state.hasActiveFilters) "Filtreleri Temizle" else null,
                            onAction = if (state.hasActiveFilters) onClearAllFilters else null,
                        )
                    }
                } else {
                    items(
                        items = state.institutions,
                        key = { "central_inst_${it.level}_${ListingFormatters.turkishLower(it.institution)}" },
                    ) { inst ->
                        CentralInstitutionCard(
                            summary = inst,
                            onClick = { onSelectInstitution(inst.institution) },
                        )
                    }
                }
            }

            CentralViewMode.POSITIONS -> {
                if (state.positions.isEmpty()) {
                    item(key = "empty_positions") {
                        EmptyStateCard(
                            title = "Eşleşen kadro bulunamadı",
                            description = "Seçili kriterlere uygun ÖSYM tercih kadrosu bulunamadı. İl, kurum veya nitelik filtresini temizleyebilirsiniz.",
                            actionLabel = if (state.hasActiveFilters) "Filtreleri Temizle" else null,
                            onAction = if (state.hasActiveFilters) onClearAllFilters else null,
                        )
                    }
                } else {
                    items(
                        items = state.positions,
                        key = { "central_pos_${it.osymCode}" },
                    ) { pos ->
                        CentralPositionCard(
                            position = pos,
                            onClick = { onOpenPositionDetail(pos) },
                        )
                    }
                }
            }

            CentralViewMode.QUALIFICATIONS -> {
                if (state.qualifications.isEmpty()) {
                    item(key = "empty_qualifications") {
                        EmptyStateCard(
                            title = "Eşleşen nitelik kodu bulunamadı",
                            description = "Aradığınız kod veya kelimeyle eşleşen bir ÖSYM nitelik açıklaması bulunamadı.",
                            actionLabel = if (state.hasActiveFilters) "Filtreleri Temizle" else null,
                            onAction = if (state.hasActiveFilters) onClearAllFilters else null,
                        )
                    }
                } else {
                    items(
                        items = state.qualifications,
                        key = { "central_qual_${it.code}" },
                    ) { qual ->
                        CentralQualificationDictionaryCard(
                            qualification = qual,
                            onFilterPositions = { onSelectQualificationCode(qual.code) },
                        )
                    }
                }
            }
        }

        // 7. Bağımsız Bilgilendirme Dipnotu
        item(key = "central_disclaimer") {
            Spacer(modifier = Modifier.height(KamuFirsatTokens.SpaceXs))
            DisclaimerBanner(text = bundle.disclaimer.ifBlank { OFFICIAL_DISCLAIMER_TEXT })
            Spacer(modifier = Modifier.height(KamuFirsatTokens.SpaceMd))
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun CentralPeriodBannerCard(
    bundle: CentralPlacementBundle,
    levelSummary: CentralLevelSummaryDto?,
    onOpenGuideSheet: () -> Unit,
    onOpenApplyUrl: () -> Unit,
) {
    val extendedColors = MaterialTheme.kamuColors
    val dateRange = formatPeriodRange(bundle)
    val summaryStats = if (levelSummary != null) {
        "${levelSummary.positionCount} kadro · ${levelSummary.totalQuota} kontenjan"
    } else {
        "${bundle.totalPositions} kadro · ${bundle.totalQuota} kontenjan"
    }

    Surface(
        modifier = Modifier.fillMaxWidth(),
        color = MaterialTheme.colorScheme.surface,
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
        border = BorderStroke(KamuFirsatTokens.BorderHairline, extendedColors.hairline),
    ) {
        Column(
            modifier = Modifier.padding(KamuFirsatTokens.SpaceLg),
            verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    text = bundle.periodCode.ifBlank { "KPSS Merkezi Atama" },
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.primary,
                )
                StatusPill(
                    text = "En fazla ${bundle.maxPreferences} tercih",
                    containerColor = MaterialTheme.colorScheme.primaryContainer,
                    contentColor = MaterialTheme.colorScheme.onPrimaryContainer,
                )
            }

            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
                verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceXs),
            ) {
                if (dateRange.isNotBlank()) {
                    StatusPill(
                        text = "$dateRange · Son ${bundle.endTime}",
                        containerColor = extendedColors.statusPositiveSoft,
                        contentColor = extendedColors.statusPositive,
                    )
                }
                StatusPill(
                    text = summaryStats,
                    containerColor = extendedColors.statusNeutralSoft,
                    contentColor = extendedColors.statusNeutral,
                )
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
            ) {
                OutlinedButton(
                    onClick = onOpenGuideSheet,
                    shape = RoundedCornerShape(KamuFirsatTokens.RadiusButton),
                    border = BorderStroke(KamuFirsatTokens.BorderHairline, extendedColors.hairline),
                    modifier = Modifier
                        .weight(1f)
                        .heightIn(min = KamuFirsatTokens.TouchTargetMin),
                ) {
                    Icon(
                        imageVector = Icons.Outlined.Description,
                        contentDescription = null,
                        modifier = Modifier.size(16.dp),
                    )
                    Spacer(modifier = Modifier.width(6.dp))
                    Text("Gerekli Belgeler", maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
                Button(
                    onClick = onOpenApplyUrl,
                    shape = RoundedCornerShape(KamuFirsatTokens.RadiusButton),
                    modifier = Modifier
                        .weight(1f)
                        .heightIn(min = KamuFirsatTokens.TouchTargetMin),
                ) {
                    Icon(
                        imageVector = Icons.AutoMirrored.Outlined.Launch,
                        contentDescription = null,
                        modifier = Modifier.size(16.dp),
                    )
                    Spacer(modifier = Modifier.width(6.dp))
                    Text("ÖSYM AİS", maxLines = 1, overflow = TextOverflow.Ellipsis)
                }
            }
        }
    }
}

@Composable
private fun EducationLevelSelectorRow(
    levels: List<CentralLevelSummaryDto>,
    selectedLevel: String,
    onSelectLevel: (String) -> Unit,
) {
    val orderedLevels = remember(levels) {
        val byCode = levels.associateBy { it.code.lowercase() }
        listOf(
            byCode[CentralPlacementFilterEngine.LEVEL_ORTAOGRETIM]
                ?: CentralLevelSummaryDto(
                    code = CentralPlacementFilterEngine.LEVEL_ORTAOGRETIM,
                    label = "Ortaöğretim",
                    kpssScoreType = "P94",
                    generalCode = "2001",
                ),
            byCode[CentralPlacementFilterEngine.LEVEL_ONLISANS]
                ?: CentralLevelSummaryDto(
                    code = CentralPlacementFilterEngine.LEVEL_ONLISANS,
                    label = "Ön Lisans",
                    kpssScoreType = "P93",
                    generalCode = "3001",
                ),
            byCode[CentralPlacementFilterEngine.LEVEL_LISANS]
                ?: CentralLevelSummaryDto(
                    code = CentralPlacementFilterEngine.LEVEL_LISANS,
                    label = "Lisans",
                    kpssScoreType = "P3",
                    generalCode = "4001",
                ),
        )
    }

    LazyRow(
        horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
    ) {
        items(orderedLevels, key = { it.code }) { level ->
            val selected = level.code.equals(selectedLevel, ignoreCase = true)
            val shortName = when (level.code.lowercase()) {
                CentralPlacementFilterEngine.LEVEL_ORTAOGRETIM -> "Ortaöğretim"
                CentralPlacementFilterEngine.LEVEL_ONLISANS -> "Ön Lisans"
                CentralPlacementFilterEngine.LEVEL_LISANS -> "Lisans"
                else -> level.label
            }
            val labelText = buildString {
                append("$shortName (${level.kpssScoreType})")
                if (level.positionCount > 0) {
                    append(" · ${level.positionCount}")
                }
            }
            FilterChip(
                selected = selected,
                onClick = { onSelectLevel(level.code) },
                label = {
                    Text(
                        text = labelText,
                        style = MaterialTheme.typography.labelMedium,
                    )
                },
                shape = RoundedCornerShape(999.dp),
                colors = FilterChipDefaults.filterChipColors(
                    containerColor = MaterialTheme.colorScheme.surface,
                    selectedContainerColor = MaterialTheme.colorScheme.primary,
                    selectedLabelColor = MaterialTheme.colorScheme.onPrimary,
                ),
                border = FilterChipDefaults.filterChipBorder(
                    enabled = true,
                    selected = selected,
                    borderColor = MaterialTheme.kamuColors.hairline,
                    selectedBorderColor = MaterialTheme.colorScheme.primary,
                ),
            )
        }
    }
}

@Composable
private fun CentralSubModeSwitcher(
    selected: CentralViewMode,
    institutionCount: Int,
    positionCount: Int,
    qualificationCount: Int,
    onSelect: (CentralViewMode) -> Unit,
) {
    Surface(
        modifier = Modifier.fillMaxWidth(),
        color = MaterialTheme.kamuColors.surfaceSubtle,
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusButton),
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(KamuFirsatTokens.SpaceXs),
            horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceXs),
        ) {
            CentralViewMode.entries.forEach { mode ->
                val isSelected = mode == selected
                val count = when (mode) {
                    CentralViewMode.INSTITUTIONS -> institutionCount
                    CentralViewMode.POSITIONS -> positionCount
                    CentralViewMode.QUALIFICATIONS -> qualificationCount
                }
                val label = if (count > 0) "${mode.label} ($count)" else mode.label
                Surface(
                    modifier = Modifier
                        .weight(1f)
                        .heightIn(min = 42.dp)
                        .clip(RoundedCornerShape(9.dp))
                        .clickable { onSelect(mode) },
                    color = if (isSelected) MaterialTheme.colorScheme.surface else MaterialTheme.kamuColors.surfaceSubtle,
                    shape = RoundedCornerShape(9.dp),
                    border = if (isSelected) {
                        BorderStroke(KamuFirsatTokens.BorderHairline, MaterialTheme.kamuColors.hairline)
                    } else {
                        null
                    },
                ) {
                    Box(
                        modifier = Modifier.padding(horizontal = 6.dp, vertical = 8.dp),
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
private fun CentralQuickFiltersRow(
    state: CentralPlacementUiState,
    onClearInstitution: () -> Unit,
    onClearCode: () -> Unit,
    onOpenProvincePicker: () -> Unit,
    onClearProvince: () -> Unit,
    onToggleGeneralOnly: () -> Unit,
    onToggleNoSpecial: () -> Unit,
    onClearAll: () -> Unit,
) {
    LazyRow(
        horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
    ) {
        if (!state.selectedInstitution.isNullOrBlank()) {
            item(key = "chip_inst") {
                FilterChip(
                    selected = true,
                    onClick = onClearInstitution,
                    label = {
                        Text(
                            text = state.selectedInstitution,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                    },
                    trailingIcon = {
                        Icon(
                            imageVector = Icons.Outlined.Close,
                            contentDescription = "Kurum filtresini kaldır",
                            modifier = Modifier.size(16.dp),
                        )
                    },
                    shape = RoundedCornerShape(999.dp),
                )
            }
        }

        if (!state.selectedCode.isNullOrBlank()) {
            item(key = "chip_code") {
                FilterChip(
                    selected = true,
                    onClick = onClearCode,
                    label = { Text("Kod: ${state.selectedCode}") },
                    trailingIcon = {
                        Icon(
                            imageVector = Icons.Outlined.Close,
                            contentDescription = "Kod filtresini kaldır",
                            modifier = Modifier.size(16.dp),
                        )
                    },
                    shape = RoundedCornerShape(999.dp),
                )
            }
        }

        item(key = "chip_province") {
            val hasProvince = !state.selectedProvince.isNullOrBlank()
            FilterChip(
                selected = hasProvince,
                onClick = if (hasProvince) onClearProvince else onOpenProvincePicker,
                leadingIcon = {
                    Icon(
                        imageVector = Icons.Outlined.LocationOn,
                        contentDescription = null,
                        modifier = Modifier.size(16.dp),
                    )
                },
                trailingIcon = if (hasProvince) {
                    {
                        Icon(
                            imageVector = Icons.Outlined.Close,
                            contentDescription = "İl filtresini kaldır",
                            modifier = Modifier.size(16.dp),
                        )
                    }
                } else {
                    null
                },
                label = {
                    Text(
                        text = state.selectedProvince ?: "İl Seç",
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
                    selected = hasProvince,
                    borderColor = MaterialTheme.kamuColors.hairline,
                    selectedBorderColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.4f),
                ),
            )
        }

        item(key = "chip_general") {
            FilterChip(
                selected = state.generalOnly,
                onClick = onToggleGeneralOnly,
                label = {
                    Text(
                        text = "Sadece ${state.generalCodeForLevel}",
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
                    selected = state.generalOnly,
                    borderColor = MaterialTheme.kamuColors.hairline,
                    selectedBorderColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.4f),
                ),
            )
        }

        item(key = "chip_no_special") {
            FilterChip(
                selected = state.noSpecialConditions,
                onClick = onToggleNoSpecial,
                label = {
                    Text(
                        text = "Özel Şartsız",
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
                    selected = state.noSpecialConditions,
                    borderColor = MaterialTheme.kamuColors.hairline,
                    selectedBorderColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.4f),
                ),
            )
        }

        if (state.hasActiveFilters) {
            item(key = "chip_reset") {
                FilterChip(
                    selected = false,
                    onClick = onClearAll,
                    label = {
                        Text(
                            text = "Temizle",
                            style = MaterialTheme.typography.labelMedium,
                        )
                    },
                    shape = RoundedCornerShape(999.dp),
                )
            }
        }
    }
}

@Composable
private fun QualificationCategoryFilterRow(
    selectedCategory: String?,
    onSelectCategory: (String?) -> Unit,
) {
    LazyRow(
        horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
    ) {
        items(QUALIFICATION_CATEGORY_OPTIONS, key = { it.code ?: "all" }) { option ->
            val selected = option.code == selectedCategory
            FilterChip(
                selected = selected,
                onClick = { onSelectCategory(option.code) },
                label = {
                    Text(
                        text = option.label,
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
                    selected = selected,
                    borderColor = MaterialTheme.kamuColors.hairline,
                    selectedBorderColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.4f),
                ),
            )
        }
    }
}

@Composable
private fun CentralInstitutionCard(
    summary: CentralInstitutionSummary,
    onClick: () -> Unit,
) {
    val extendedColors = MaterialTheme.kamuColors
    val provinceSummary = when {
        summary.provinces.isEmpty() -> "Türkiye Geneli"
        summary.provinces.size <= 2 -> summary.provinces.joinToString(", ")
        else -> "${summary.provinces[0]}, ${summary.provinces[1]} +${summary.provinces.size - 2} il"
    }

    Surface(
        onClick = onClick,
        modifier = Modifier.fillMaxWidth(),
        color = MaterialTheme.colorScheme.surface,
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
        border = BorderStroke(KamuFirsatTokens.BorderHairline, extendedColors.hairline),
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
                    StatusPill(
                        text = "${summary.totalQuota} kişi",
                        containerColor = MaterialTheme.colorScheme.primaryContainer,
                        contentColor = MaterialTheme.colorScheme.onPrimaryContainer,
                    )
                }

                Text(
                    text = "${summary.positionCount} kadro · $provinceSummary",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = summary.sampleTitles.joinToString(" · "),
                        style = MaterialTheme.typography.bodySmall,
                        color = extendedColors.textMuted,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                        modifier = Modifier
                            .weight(1f)
                            .padding(end = KamuFirsatTokens.SpaceSm),
                    )
                    Icon(
                        imageVector = Icons.AutoMirrored.Outlined.KeyboardArrowRight,
                        contentDescription = "Kurum kadrolarını gör",
                        tint = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.size(20.dp),
                    )
                }
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun CentralPositionCard(
    position: CentralPosition,
    onClick: () -> Unit,
) {
    val extendedColors = MaterialTheme.kamuColors
    val locationText = listOf(position.province, position.district)
        .filter { it.isNotBlank() }
        .joinToString(" / ")

    Surface(
        onClick = onClick,
        modifier = Modifier.fillMaxWidth(),
        color = MaterialTheme.colorScheme.surface,
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
        border = BorderStroke(KamuFirsatTokens.BorderHairline, extendedColors.hairline),
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(KamuFirsatTokens.SpaceLg),
            verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.Top,
                horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
            ) {
                InstitutionLogoBadge(
                    institutionName = position.institution,
                    logoUrl = position.logoUrl,
                    institutionCategory = position.institutionCategory,
                    size = 38.dp,
                )
                Column(
                    modifier = Modifier.weight(1f),
                    verticalArrangement = Arrangement.spacedBy(2.dp),
                ) {
                    Text(
                        text = position.institution,
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.primary,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )
                    Text(
                        text = position.title,
                        style = MaterialTheme.typography.titleMedium,
                        color = MaterialTheme.colorScheme.onSurface,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
                StatusPill(
                    text = "${position.quota} Adet",
                    containerColor = MaterialTheme.colorScheme.primaryContainer,
                    contentColor = MaterialTheme.colorScheme.onPrimaryContainer,
                )
            }

            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(6.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                StatusPill(
                    text = "ÖSYM ${position.osymCode}",
                    containerColor = extendedColors.statusNeutralSoft,
                    contentColor = extendedColors.statusNeutral,
                )
                if (locationText.isNotBlank()) {
                    StatusPill(
                        text = locationText,
                        containerColor = extendedColors.statusNeutralSoft,
                        contentColor = extendedColors.statusNeutral,
                        icon = Icons.Outlined.LocationOn,
                    )
                }
                if (position.employmentType.isNotBlank()) {
                    StatusPill(
                        text = position.employmentType,
                        containerColor = extendedColors.statusNeutralSoft,
                        contentColor = extendedColors.statusNeutral,
                    )
                }
            }

            if (position.qualifications.isNotEmpty()) {
                HorizontalDivider(color = extendedColors.hairline)
                Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    position.qualifications.take(3).forEach { qual ->
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            verticalAlignment = Alignment.Top,
                            horizontalArrangement = Arrangement.spacedBy(6.dp),
                        ) {
                            StatusPill(
                                text = qual.code,
                                containerColor = if (qual.category == "education") {
                                    MaterialTheme.colorScheme.primaryContainer
                                } else {
                                    extendedColors.statusWarningSoft
                                },
                                contentColor = if (qual.category == "education") {
                                    MaterialTheme.colorScheme.onPrimaryContainer
                                } else {
                                    extendedColors.statusWarning
                                },
                            )
                            Text(
                                text = qual.summary,
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                maxLines = 2,
                                overflow = TextOverflow.Ellipsis,
                                modifier = Modifier
                                    .weight(1f)
                                    .padding(top = 2.dp),
                            )
                        }
                    }
                    if (position.qualifications.size > 3) {
                        Text(
                            text = "+${position.qualifications.size - 3} nitelik kodu daha · tümünü gör",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.primary,
                        )
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun CentralQualificationDictionaryCard(
    qualification: CentralQualificationDetail,
    onFilterPositions: () -> Unit,
) {
    val extendedColors = MaterialTheme.kamuColors
    var expanded by remember(qualification.code) { mutableStateOf(false) }
    val hasExtra = qualification.extendedDetail.isNotBlank() || qualification.relatedPrograms.isNotEmpty()

    Surface(
        modifier = Modifier.fillMaxWidth(),
        color = MaterialTheme.colorScheme.surface,
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
        border = BorderStroke(KamuFirsatTokens.BorderHairline, extendedColors.hairline),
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
                FlowRow(
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                    modifier = Modifier.weight(1f),
                ) {
                    StatusPill(
                        text = qualification.code,
                        containerColor = MaterialTheme.colorScheme.primary,
                        contentColor = MaterialTheme.colorScheme.onPrimary,
                    )
                    QualificationCategoryPill(category = qualification.category)
                }
                if (qualification.positionCount > 0) {
                    StatusPill(
                        text = "${qualification.positionCount} kadro",
                        containerColor = extendedColors.statusNeutralSoft,
                        contentColor = extendedColors.statusNeutral,
                    )
                }
            }

            Text(
                text = qualification.summary,
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurface,
            )

            if (hasExtra && expanded) {
                if (qualification.extendedDetail.isNotBlank()) {
                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        color = extendedColors.surfaceSubtle,
                        shape = RoundedCornerShape(KamuFirsatTokens.RadiusButton),
                        border = BorderStroke(KamuFirsatTokens.BorderHairline, extendedColors.hairline),
                    ) {
                        Text(
                            text = qualification.extendedDetail,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(KamuFirsatTokens.SpaceMd),
                        )
                    }
                }
                if (qualification.relatedPrograms.isNotEmpty()) {
                    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Text(
                            text = "İlgili Alan / Programlar (${qualification.relatedPrograms.size})",
                            style = MaterialTheme.typography.labelMedium,
                            color = MaterialTheme.colorScheme.primary,
                        )
                        Text(
                            text = qualification.relatedPrograms.joinToString(" · "),
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                if (hasExtra) {
                    TextButton(onClick = { expanded = !expanded }) {
                        Text(if (expanded) "Ayrıntıyı Gizle" else "Tam Şartı Göster")
                        Spacer(modifier = Modifier.width(4.dp))
                        Icon(
                            imageVector = if (expanded) Icons.Outlined.ExpandLess else Icons.Outlined.ExpandMore,
                            contentDescription = null,
                            modifier = Modifier.size(18.dp),
                        )
                    }
                } else {
                    Spacer(modifier = Modifier.width(1.dp))
                }

                if (qualification.positionCount > 0) {
                    TextButton(onClick = onFilterPositions) {
                        Text("Bu kodu isteyen kadroları gör")
                        Icon(
                            imageVector = Icons.AutoMirrored.Outlined.KeyboardArrowRight,
                            contentDescription = null,
                            modifier = Modifier.size(18.dp),
                        )
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
private fun CentralPositionDetailBottomSheet(
    position: CentralPosition,
    applyUrl: String,
    disclaimer: String,
    onCopyCode: (String) -> Unit,
    onOpenApply: (String) -> Unit,
    onDismiss: () -> Unit,
) {
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val extendedColors = MaterialTheme.kamuColors

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = sheetState,
        containerColor = extendedColors.surfaceElevated,
        shape = RoundedCornerShape(
            topStart = KamuFirsatTokens.RadiusSheet,
            topEnd = KamuFirsatTokens.RadiusSheet,
        ),
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = KamuFirsatTokens.SpaceLg)
                .padding(bottom = KamuFirsatTokens.SpaceXl),
            verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
        ) {
            // Başlık & Kurum
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.Top,
                horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
            ) {
                InstitutionLogoBadge(
                    institutionName = position.institution,
                    logoUrl = position.logoUrl,
                    institutionCategory = position.institutionCategory,
                    size = 48.dp,
                )
                Column(
                    modifier = Modifier.weight(1f),
                    verticalArrangement = Arrangement.spacedBy(2.dp),
                ) {
                    Text(
                        text = position.institution,
                        style = MaterialTheme.typography.titleSmall,
                        color = MaterialTheme.colorScheme.primary,
                    )
                    Text(
                        text = position.title,
                        style = MaterialTheme.typography.titleLarge,
                        color = MaterialTheme.colorScheme.onSurface,
                    )
                }
            }

            // ÖSYM Tercih Kodu + Tek Dokunuşla Kopyala
            Surface(
                modifier = Modifier.fillMaxWidth(),
                color = MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.45f),
                shape = RoundedCornerShape(KamuFirsatTokens.RadiusButton),
                border = BorderStroke(
                    KamuFirsatTokens.BorderHairline,
                    MaterialTheme.colorScheme.primary.copy(alpha = 0.35f),
                ),
            ) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = KamuFirsatTokens.SpaceMd, vertical = 10.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = "ÖSYM Tercih Kodu",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onPrimaryContainer,
                        )
                        Text(
                            text = position.osymCode,
                            style = MaterialTheme.typography.headlineSmall,
                            color = MaterialTheme.colorScheme.onPrimaryContainer,
                        )
                    }
                    OutlinedButton(
                        onClick = { onCopyCode(position.osymCode) },
                        shape = RoundedCornerShape(KamuFirsatTokens.RadiusButton),
                    ) {
                        Icon(
                            imageVector = Icons.Outlined.ContentCopy,
                            contentDescription = null,
                            modifier = Modifier.size(16.dp),
                        )
                        Spacer(modifier = Modifier.width(6.dp))
                        Text("Kopyala")
                    }
                }
            }

            // Kadro Künyesi
            Surface(
                modifier = Modifier.fillMaxWidth(),
                color = MaterialTheme.colorScheme.surface,
                shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
                border = BorderStroke(KamuFirsatTokens.BorderHairline, extendedColors.hairline),
            ) {
                Column(
                    modifier = Modifier.padding(KamuFirsatTokens.SpaceLg),
                    verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
                ) {
                    InfoKeyValueRow(
                        label = "İl / İlçe",
                        value = listOf(position.province, position.district).filter { it.isNotBlank() }.joinToString(" / "),
                    )
                    if (position.unitName.isNotBlank()) {
                        InfoKeyValueRow(label = "Birim", value = position.unitName)
                    }
                    InfoKeyValueRow(
                        label = "Kontenjan & Puan Türü",
                        value = "${position.quota} Adet · KPSS ${position.kpssScoreType}",
                    )
                    if (position.employmentType.isNotBlank()) {
                        InfoKeyValueRow(label = "İstihdam Türü", value = position.employmentType)
                    }
                    val metaClass = listOf(
                        position.serviceClass.takeIf { it.isNotBlank() }?.let { "Sınıf: $it" },
                        position.degree.takeIf { it.isNotBlank() }?.let { "Derece: $it" },
                        position.organization.takeIf { it.isNotBlank() }?.let { "Teşkilat: $it" },
                    ).filterNotNull().joinToString(" · ")
                    if (metaClass.isNotBlank()) {
                        InfoKeyValueRow(label = "Kadro Bilgisi", value = metaClass)
                    }
                }
            }

            // Gerekli Belgeler Kontrol Listesi
            if (position.requiredDocuments.isNotEmpty()) {
                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    color = MaterialTheme.colorScheme.surface,
                    shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
                    border = BorderStroke(KamuFirsatTokens.BorderHairline, extendedColors.hairline),
                ) {
                    Column(
                        modifier = Modifier.padding(KamuFirsatTokens.SpaceLg),
                        verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
                    ) {
                        Text(
                            text = "Gerekli Belgeler Kontrol Listesi",
                            style = MaterialTheme.typography.titleMedium,
                            color = MaterialTheme.colorScheme.primary,
                        )
                        position.requiredDocuments.forEach { doc ->
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                verticalAlignment = Alignment.Top,
                                horizontalArrangement = Arrangement.spacedBy(8.dp),
                            ) {
                                Icon(
                                    imageVector = Icons.Outlined.CheckCircle,
                                    contentDescription = null,
                                    tint = extendedColors.statusPositive,
                                    modifier = Modifier
                                        .padding(top = 2.dp)
                                        .size(16.dp),
                                )
                                Text(
                                    text = doc,
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurface,
                                    modifier = Modifier.weight(1f),
                                )
                            }
                        }
                    }
                }
            }

            // Nitelik Kodları ve Tam Anlamları (Tek Tek)
            Column(verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm)) {
                Text(
                    text = "Nitelik Kodları ve Tam Anlamları (${position.qualifications.size})",
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.onSurface,
                )
                position.qualifications.forEach { qual ->
                    DecodedQualificationDetailCard(qualification = qual)
                }
            }

            Button(
                onClick = { onOpenApply(applyUrl) },
                shape = RoundedCornerShape(KamuFirsatTokens.RadiusButton),
                modifier = Modifier
                    .fillMaxWidth()
                    .heightIn(min = KamuFirsatTokens.TouchTargetMin),
            ) {
                Icon(
                    imageVector = Icons.AutoMirrored.Outlined.Launch,
                    contentDescription = null,
                    modifier = Modifier.size(18.dp),
                )
                Spacer(modifier = Modifier.width(8.dp))
                Text("ÖSYM AİS'te Tercih Yap")
            }

            DisclaimerBanner(text = disclaimer)
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun DecodedQualificationDetailCard(
    qualification: CentralQualificationDetail,
) {
    val extendedColors = MaterialTheme.kamuColors
    var showExtended by remember(qualification.code) {
        mutableStateOf(qualification.extendedDetail.length <= 420)
    }

    Surface(
        modifier = Modifier.fillMaxWidth(),
        color = MaterialTheme.colorScheme.surface,
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
        border = BorderStroke(KamuFirsatTokens.BorderHairline, extendedColors.hairline),
    ) {
        Column(
            modifier = Modifier.padding(KamuFirsatTokens.SpaceMd),
            verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
        ) {
            FlowRow(
                horizontalArrangement = Arrangement.spacedBy(6.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                StatusPill(
                    text = qualification.code,
                    containerColor = MaterialTheme.colorScheme.primary,
                    contentColor = MaterialTheme.colorScheme.onPrimary,
                )
                QualificationCategoryPill(category = qualification.category)
            }

            Text(
                text = qualification.summary,
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurface,
            )

            if (qualification.extendedDetail.isNotBlank()) {
                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    color = extendedColors.surfaceSubtle,
                    shape = RoundedCornerShape(KamuFirsatTokens.RadiusButton),
                    border = BorderStroke(KamuFirsatTokens.BorderHairline, extendedColors.hairline),
                ) {
                    Column(
                        modifier = Modifier.padding(KamuFirsatTokens.SpaceMd),
                        verticalArrangement = Arrangement.spacedBy(4.dp),
                    ) {
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clickable { showExtended = !showExtended },
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Text(
                                text = "Kılavuz Özel Şart Ayrıntısı",
                                style = MaterialTheme.typography.labelMedium,
                                color = MaterialTheme.colorScheme.primary,
                            )
                            Icon(
                                imageVector = if (showExtended) Icons.Outlined.ExpandLess else Icons.Outlined.ExpandMore,
                                contentDescription = null,
                                tint = MaterialTheme.colorScheme.primary,
                                modifier = Modifier.size(18.dp),
                            )
                        }
                        if (showExtended) {
                            Text(
                                text = qualification.extendedDetail,
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }
                }
            }

            if (qualification.relatedPrograms.isNotEmpty()) {
                Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text(
                        text = "Kapsanan Alan / Bölümler (${qualification.relatedPrograms.size})",
                        style = MaterialTheme.typography.labelMedium,
                        color = extendedColors.textMuted,
                    )
                    Text(
                        text = qualification.relatedPrograms.joinToString(" · "),
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun CentralGuideAndDocumentsBottomSheet(
    bundle: CentralPlacementBundle,
    onOpenApply: () -> Unit,
    onDismiss: () -> Unit,
) {
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val extendedColors = MaterialTheme.kamuColors

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = sheetState,
        containerColor = extendedColors.surfaceElevated,
        shape = RoundedCornerShape(
            topStart = KamuFirsatTokens.RadiusSheet,
            topEnd = KamuFirsatTokens.RadiusSheet,
        ),
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .verticalScroll(rememberScrollState())
                .padding(horizontal = KamuFirsatTokens.SpaceLg)
                .padding(bottom = KamuFirsatTokens.SpaceXl),
            verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
        ) {
            Text(
                text = "Gerekli Belgeler ve Başvuru Rehberi",
                style = MaterialTheme.typography.titleLarge,
                color = MaterialTheme.colorScheme.onSurface,
            )

            if (bundle.examDatesSummary.isNotBlank()) {
                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    color = MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.4f),
                    shape = RoundedCornerShape(KamuFirsatTokens.RadiusButton),
                    border = BorderStroke(KamuFirsatTokens.BorderHairline, extendedColors.hairline),
                ) {
                    Text(
                        text = bundle.examDatesSummary,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurface,
                        modifier = Modifier.padding(KamuFirsatTokens.SpaceMd),
                    )
                }
            }

            if (bundle.requiredDocuments.isNotEmpty()) {
                Text(
                    text = "Gerekli Belgeler",
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.primary,
                )
                bundle.requiredDocuments.forEach { doc ->
                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        color = MaterialTheme.colorScheme.surface,
                        shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
                        border = BorderStroke(KamuFirsatTokens.BorderHairline, extendedColors.hairline),
                    ) {
                        Column(
                            modifier = Modifier.padding(KamuFirsatTokens.SpaceMd),
                            verticalArrangement = Arrangement.spacedBy(4.dp),
                        ) {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically,
                            ) {
                                Text(
                                    text = doc.title,
                                    style = MaterialTheme.typography.titleSmall,
                                    color = MaterialTheme.colorScheme.onSurface,
                                    modifier = Modifier
                                        .weight(1f)
                                        .padding(end = 8.dp),
                                )
                                StatusPill(
                                    text = if (doc.mandatory) "Zorunlu" else "Koşullu",
                                    containerColor = if (doc.mandatory) {
                                        extendedColors.statusPositiveSoft
                                    } else {
                                        extendedColors.statusWarningSoft
                                    },
                                    contentColor = if (doc.mandatory) {
                                        extendedColors.statusPositive
                                    } else {
                                        extendedColors.statusWarning
                                    },
                                )
                            }
                            if (doc.description.isNotBlank()) {
                                Text(
                                    text = doc.description,
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                            }
                        }
                    }
                }
            }

            bundle.guideSections.forEach { section ->
                Surface(
                    modifier = Modifier.fillMaxWidth(),
                    color = MaterialTheme.colorScheme.surface,
                    shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
                    border = BorderStroke(KamuFirsatTokens.BorderHairline, extendedColors.hairline),
                ) {
                    Column(
                        modifier = Modifier.padding(KamuFirsatTokens.SpaceLg),
                        verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
                    ) {
                        Text(
                            text = section.title,
                            style = MaterialTheme.typography.titleMedium,
                            color = MaterialTheme.colorScheme.primary,
                        )
                        section.items.forEach { itemText ->
                            Text(
                                text = "• $itemText",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }
                }
            }

            Button(
                onClick = onOpenApply,
                shape = RoundedCornerShape(KamuFirsatTokens.RadiusButton),
                modifier = Modifier
                    .fillMaxWidth()
                    .heightIn(min = KamuFirsatTokens.TouchTargetMin),
            ) {
                Icon(
                    imageVector = Icons.AutoMirrored.Outlined.Launch,
                    contentDescription = null,
                    modifier = Modifier.size(18.dp),
                )
                Spacer(modifier = Modifier.width(8.dp))
                Text("ÖSYM AİS'e Git")
            }

            DisclaimerBanner(text = bundle.disclaimer.ifBlank { OFFICIAL_DISCLAIMER_TEXT })
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun CentralProvincePickerBottomSheet(
    provinces: List<String>,
    selectedProvince: String?,
    onSelect: (String?) -> Unit,
    onDismiss: () -> Unit,
) {
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    var search by remember { mutableStateOf("") }
    val filtered = remember(search, provinces) {
        val needle = ListingFormatters.turkishLower(search.trim())
        if (needle.isEmpty()) provinces else provinces.filter { ListingFormatters.turkishLower(it).contains(needle) }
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
                .padding(horizontal = KamuFirsatTokens.SpaceLg)
                .padding(bottom = KamuFirsatTokens.SpaceLg),
            verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
        ) {
            Text(
                text = "İl Seçimi",
                style = MaterialTheme.typography.titleLarge,
                color = MaterialTheme.colorScheme.onSurface,
            )
            OutlinedTextField(
                value = search,
                onValueChange = { search = it },
                placeholder = { Text("İl ara...") },
                leadingIcon = { Icon(Icons.Outlined.Search, contentDescription = null) },
                singleLine = true,
                shape = RoundedCornerShape(KamuFirsatTokens.RadiusInput),
                modifier = Modifier.fillMaxWidth(),
            )
            LazyColumn(
                modifier = Modifier
                    .fillMaxWidth()
                    .heightIn(max = 360.dp),
                verticalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                item(key = "all_provinces") {
                    ProvincePickerRow(
                        label = "Tüm İller (${provinces.size})",
                        selected = selectedProvince == null,
                        onClick = { onSelect(null) },
                    )
                }
                items(filtered, key = { it }) { province ->
                    ProvincePickerRow(
                        label = province,
                        selected = selectedProvince.equals(province, ignoreCase = true),
                        onClick = { onSelect(province) },
                    )
                }
            }
        }
    }
}

@Composable
private fun ProvincePickerRow(
    label: String,
    selected: Boolean,
    onClick: () -> Unit,
) {
    Surface(
        onClick = onClick,
        modifier = Modifier
            .fillMaxWidth()
            .heightIn(min = KamuFirsatTokens.TouchTargetMin),
        color = if (selected) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surface,
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusButton),
        border = BorderStroke(
            width = if (selected) KamuFirsatTokens.BorderEmphasis else KamuFirsatTokens.BorderHairline,
            color = if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.kamuColors.hairline,
        ),
    ) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = KamuFirsatTokens.SpaceMd, vertical = 12.dp),
            contentAlignment = Alignment.CenterStart,
        ) {
            Text(
                text = label,
                style = MaterialTheme.typography.bodyMedium,
                color = if (selected) MaterialTheme.colorScheme.onPrimaryContainer else MaterialTheme.colorScheme.onSurface,
                fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Normal,
            )
        }
    }
}

@Composable
private fun QualificationCategoryPill(category: String) {
    val extendedColors = MaterialTheme.kamuColors
    val (label, bg, fg) = when (category.trim().lowercase()) {
        "education" -> Triple("Eğitim", MaterialTheme.colorScheme.primaryContainer, MaterialTheme.colorScheme.onPrimaryContainer)
        "certificate" -> Triple("Sertifika", extendedColors.statusPositiveSoft, extendedColors.statusPositive)
        "driver_license" -> Triple("Ehliyet", extendedColors.statusWarningSoft, extendedColors.statusWarning)
        "language" -> Triple("Yabancı Dil", MaterialTheme.colorScheme.primaryContainer, MaterialTheme.colorScheme.onPrimaryContainer)
        "security" -> Triple("Güvenlik", extendedColors.statusUrgentSoft, extendedColors.statusUrgent)
        "gender_age" -> Triple("Cinsiyet/Yaş", extendedColors.statusNeutralSoft, extendedColors.statusNeutral)
        else -> Triple("Özel Şart", extendedColors.statusWarningSoft, extendedColors.statusWarning)
    }
    StatusPill(text = label, containerColor = bg, contentColor = fg)
}

private fun formatPeriodRange(bundle: CentralPlacementBundle): String {
    val start = ListingFormatters.formatDateTurkish(bundle.startDate)
    val end = ListingFormatters.formatDateTurkish(bundle.endDate)
    return when {
        start != "Belirtilmedi" && end != "Belirtilmedi" -> "$start – $end"
        end != "Belirtilmedi" -> "Son: $end"
        else -> ""
    }
}
