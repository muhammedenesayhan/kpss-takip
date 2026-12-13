package com.kamufirsat.app.ui.onboarding

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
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
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.automirrored.outlined.ArrowForward
import androidx.compose.material.icons.automirrored.outlined.ManageSearch
import androidx.compose.material.icons.outlined.Apartment
import androidx.compose.material.icons.outlined.Clear
import androidx.compose.material.icons.outlined.LocationOn
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material.icons.outlined.VerifiedUser
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
import androidx.compose.material3.FilterChipDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.kamufirsat.app.core.util.ListingFormatters
import com.kamufirsat.app.core.util.TurkeyProvinces
import com.kamufirsat.app.ui.components.DisclaimerBanner
import com.kamufirsat.app.ui.theme.KamuFirsatTokens
import com.kamufirsat.app.ui.theme.kamuColors

private data class KpssQuickOption(
    val code: String?,
    val label: String,
)

private val KPSS_QUICK_OPTIONS = listOf(
    KpssQuickOption(code = "P94", label = "P94"),
    KpssQuickOption(code = "NONE", label = "KPSS Şartsız"),
    KpssQuickOption(code = "P93", label = "P93"),
    KpssQuickOption(code = "P3", label = "P3"),
    KpssQuickOption(code = null, label = "Tümü"),
)

/**
 * DESIGN.md ilkelerine uygun 2 adımlı ilk açılış (onboarding) ekranı.
 */
@Composable
fun OnboardingScreen(
    viewModel: OnboardingViewModel,
    onFinished: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    LaunchedEffect(state.isCompleted) {
        if (state.isCompleted) {
            onFinished()
        }
    }

    Scaffold(
        modifier = modifier.fillMaxSize(),
        containerColor = MaterialTheme.colorScheme.background,
        topBar = {
            OnboardingTopHeader(
                step = state.step,
                isSaving = state.isSaving,
                onBack = { viewModel.previousStep() },
                onSkip = { viewModel.skipOnboarding() },
            )
        },
        bottomBar = {
            OnboardingBottomBar(
                step = state.step,
                isSaving = state.isSaving,
                onContinue = { viewModel.nextStep() },
                onSaveAndFinish = { viewModel.saveAndFinish() },
                onSkip = { viewModel.skipOnboarding() },
            )
        },
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .verticalScroll(rememberScrollState())
                .padding(horizontal = KamuFirsatTokens.SpaceLg, vertical = KamuFirsatTokens.SpaceMd),
            verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceLg),
        ) {
            if (state.step == 0) {
                WelcomeStepContent()
            } else {
                QuickPreferencesStepContent(
                    state = state,
                    onSelectKpssType = viewModel::updateKpssType,
                    onUpdateKpssScore = viewModel::updateKpssScoreInput,
                    onSelectPreferredCity = viewModel::updatePreferredCity,
                    onToggleNationwide = viewModel::updateIncludeNationwide,
                    onToggleSpecial = viewModel::updateIncludeSpecial,
                )
            }
            Spacer(modifier = Modifier.height(KamuFirsatTokens.SpaceSm))
        }
    }
}

@Composable
private fun OnboardingTopHeader(
    step: Int,
    isSaving: Boolean,
    onBack: () -> Unit,
    onSkip: () -> Unit,
) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .background(MaterialTheme.colorScheme.background)
            .padding(
                start = KamuFirsatTokens.SpaceSm,
                end = KamuFirsatTokens.SpaceSm,
                top = KamuFirsatTokens.SpaceMd,
                bottom = KamuFirsatTokens.SpaceXs,
            ),
        verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = KamuFirsatTokens.TouchTargetMin),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            if (step > 0) {
                IconButton(
                    onClick = onBack,
                    enabled = !isSaving,
                ) {
                    Icon(
                        imageVector = Icons.AutoMirrored.Outlined.ArrowBack,
                        contentDescription = "Önceki adım",
                        tint = MaterialTheme.colorScheme.onBackground,
                    )
                }
            } else {
                Spacer(modifier = Modifier.width(KamuFirsatTokens.TouchTargetMin))
            }

            Text(
                text = "Adım ${step + 1} / 2",
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.kamuColors.textMuted,
            )

            TextButton(
                onClick = onSkip,
                enabled = !isSaving,
                modifier = Modifier.heightIn(min = KamuFirsatTokens.TouchTargetMin),
            ) {
                Text(
                    text = "Şimdi Geç",
                    style = MaterialTheme.typography.labelLarge,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }

        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = KamuFirsatTokens.SpaceSm),
            horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
        ) {
            repeat(2) { index ->
                Box(
                    modifier = Modifier
                        .weight(1f)
                        .height(4.dp)
                        .clip(RoundedCornerShape(999.dp))
                        .background(
                            if (index <= step) {
                                MaterialTheme.colorScheme.primary
                            } else {
                                MaterialTheme.colorScheme.outlineVariant
                            },
                        ),
                )
            }
        }
    }
}

@Composable
private fun OnboardingBottomBar(
    step: Int,
    isSaving: Boolean,
    onContinue: () -> Unit,
    onSaveAndFinish: () -> Unit,
    onSkip: () -> Unit,
) {
    Surface(
        color = MaterialTheme.colorScheme.background,
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = KamuFirsatTokens.SpaceLg, vertical = KamuFirsatTokens.SpaceMd),
            verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceXs),
        ) {
            HorizontalDivider(
                thickness = KamuFirsatTokens.BorderHairline,
                color = MaterialTheme.kamuColors.hairline,
            )
            Spacer(modifier = Modifier.height(KamuFirsatTokens.SpaceXs))

            if (step == 0) {
                Button(
                    onClick = onContinue,
                    shape = RoundedCornerShape(KamuFirsatTokens.RadiusButton),
                    modifier = Modifier
                        .fillMaxWidth()
                        .heightIn(min = KamuFirsatTokens.TouchTargetMin),
                ) {
                    Text(
                        text = "Devam Et",
                        style = MaterialTheme.typography.titleSmall,
                    )
                    Spacer(modifier = Modifier.width(KamuFirsatTokens.SpaceSm))
                    Icon(
                        imageVector = Icons.AutoMirrored.Outlined.ArrowForward,
                        contentDescription = null,
                        modifier = Modifier.size(18.dp),
                    )
                }
            } else {
                Button(
                    onClick = onSaveAndFinish,
                    enabled = !isSaving,
                    shape = RoundedCornerShape(KamuFirsatTokens.RadiusButton),
                    modifier = Modifier
                        .fillMaxWidth()
                        .heightIn(min = KamuFirsatTokens.TouchTargetMin),
                ) {
                    if (isSaving) {
                        CircularProgressIndicator(
                            modifier = Modifier.size(18.dp),
                            strokeWidth = 2.dp,
                            color = MaterialTheme.colorScheme.onPrimary,
                        )
                        Spacer(modifier = Modifier.width(KamuFirsatTokens.SpaceSm))
                    }
                    Text(
                        text = "Kaydet ve Başla",
                        style = MaterialTheme.typography.titleSmall,
                    )
                }
            }

            TextButton(
                onClick = onSkip,
                enabled = !isSaving,
                modifier = Modifier
                    .fillMaxWidth()
                    .heightIn(min = KamuFirsatTokens.TouchTargetMin),
            ) {
                Text(
                    text = "Şimdi Geç",
                    style = MaterialTheme.typography.labelLarge,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
    }
}

@Composable
private fun WelcomeStepContent() {
    Column(
        verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceLg),
    ) {
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
        ) {
            Box(
                modifier = Modifier
                    .size(52.dp)
                    .clip(RoundedCornerShape(KamuFirsatTokens.RadiusButton))
                    .background(MaterialTheme.colorScheme.primaryContainer),
                contentAlignment = Alignment.Center,
            ) {
                Icon(
                    imageVector = Icons.AutoMirrored.Outlined.ManageSearch,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.onPrimaryContainer,
                    modifier = Modifier.size(28.dp),
                )
            }
            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text(
                    text = "Kamu Fırsat",
                    style = MaterialTheme.typography.labelLarge,
                    color = MaterialTheme.colorScheme.primary,
                )
                Text(
                    text = "Kamu ilanlarını sade bir düzende takip edin",
                    style = MaterialTheme.typography.headlineSmall,
                    color = MaterialTheme.colorScheme.onBackground,
                )
            }
        }

        Text(
            text = "Türkiye genelindeki kamu personeli alımlarını kurum bazlı gruplama, kadro ayrıntıları ve doğrulanmış resmî kaynak bağlantılarıyla tek yerden inceleyin.",
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )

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
                modifier = Modifier.padding(KamuFirsatTokens.SpaceLg),
                verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
            ) {
                Text(
                    text = "Nasıl Çalışır?",
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.onSurface,
                )

                OnboardingFeatureRow(
                    icon = Icons.Outlined.Apartment,
                    title = "1. Kurumlar Ana Rehberi",
                    description = "Aynı kuruma ait tüm ilanlar tek kartta toplanır; son başvuru ve KPSS özetini karmaşa olmadan görürsünüz.",
                )

                HorizontalDivider(
                thickness = KamuFirsatTokens.BorderHairline,
                color = MaterialTheme.kamuColors.hairline,
            )

                OnboardingFeatureRow(
                    icon = Icons.Outlined.LocationOn,
                    title = "2. Pozisyonlar ve İller",
                    description = "Bir kuruma girdiğinizde açık kadroları ve alım yapılan illeri ayrı sekmelerde görüp il bazında süzebilirsiniz.",
                )

                HorizontalDivider(
                thickness = KamuFirsatTokens.BorderHairline,
                color = MaterialTheme.kamuColors.hairline,
            )

                OnboardingFeatureRow(
                    icon = Icons.Outlined.VerifiedUser,
                    title = "3. Doğrulanmış Resmî Kaynak",
                    description = "İlan detayında eğitim, taban puan ve özel şartlarla birlikte doğrudan resmî başvuru adresine ulaşırsınız.",
                )
            }
        }

        DisclaimerBanner()
    }
}

@Composable
private fun OnboardingFeatureRow(
    icon: ImageVector,
    title: String,
    description: String,
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        verticalAlignment = Alignment.Top,
        horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
    ) {
        Box(
            modifier = Modifier
                .size(36.dp)
                .clip(RoundedCornerShape(KamuFirsatTokens.RadiusBadge))
                .background(MaterialTheme.colorScheme.surfaceVariant),
            contentAlignment = Alignment.Center,
        ) {
            Icon(
                imageVector = icon,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.primary,
                modifier = Modifier.size(20.dp),
            )
        }
        Column(
            modifier = Modifier.weight(1f),
            verticalArrangement = Arrangement.spacedBy(2.dp),
        ) {
            Text(
                text = title,
                style = MaterialTheme.typography.titleSmall,
                color = MaterialTheme.colorScheme.onSurface,
            )
            Text(
                text = description,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun QuickPreferencesStepContent(
    state: OnboardingUiState,
    onSelectKpssType: (String?) -> Unit,
    onUpdateKpssScore: (String) -> Unit,
    onSelectPreferredCity: (String?) -> Unit,
    onToggleNationwide: (Boolean) -> Unit,
    onToggleSpecial: (Boolean) -> Unit,
) {
    var citySearchQuery by remember { mutableStateOf("") }

    val filteredCities = remember(citySearchQuery) {
        val needle = ListingFormatters.turkishLower(citySearchQuery.trim())
        if (needle.isEmpty()) {
            TurkeyProvinces.ALL_81
        } else {
            TurkeyProvinces.ALL_81.filter { city ->
                ListingFormatters.turkishLower(city).contains(needle)
            }
        }
    }

    Column(
        verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
    ) {
        Column(verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceXs)) {
            Text(
                text = "Hızlı Tercihlerinizi Belirleyin",
                style = MaterialTheme.typography.headlineSmall,
                color = MaterialTheme.colorScheme.onBackground,
            )
            Text(
                text = "İsteğe bağlı — seçimleriniz cihazınızda saklanır ve Ayarlar ekranından istediğiniz zaman değiştirilebilir.",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }

        // KPSS Puan Türü & Opsiyonel Puan Kartı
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
                modifier = Modifier.padding(KamuFirsatTokens.SpaceLg),
                verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
            ) {
                Text(
                    text = "KPSS Puan Türü",
                    style = MaterialTheme.typography.titleSmall,
                    color = MaterialTheme.colorScheme.onSurface,
                )

                FlowRow(
                    horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
                    verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceXs),
                ) {
                    KPSS_QUICK_OPTIONS.forEach { option ->
                        val isSelected = state.kpssType == option.code
                        FilterChip(
                            selected = isSelected,
                            onClick = { onSelectKpssType(option.code) },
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
                                selected = isSelected,
                                borderColor = MaterialTheme.colorScheme.outlineVariant,
                                selectedBorderColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.35f),
                            ),
                        )
                    }
                }

                val scoreError = state.errorMessage?.takeIf { it.isNotBlank() }
                OutlinedTextField(
                    value = state.kpssScoreInput,
                    onValueChange = onUpdateKpssScore,
                    label = { Text("KPSS Puanınız (İsteğe bağlı, 0–100)") },
                    placeholder = { Text("Örn. 72.5") },
                    singleLine = true,
                    isError = scoreError != null,
                    supportingText = scoreError?.let { msg -> { Text(msg) } },
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                    shape = RoundedCornerShape(KamuFirsatTokens.RadiusInput),
                    colors = OutlinedTextFieldDefaults.colors(
                        focusedContainerColor = MaterialTheme.colorScheme.surface,
                        unfocusedContainerColor = MaterialTheme.colorScheme.surface,
                        unfocusedBorderColor = MaterialTheme.colorScheme.outlineVariant,
                        focusedBorderColor = MaterialTheme.colorScheme.primary,
                    ),
                    modifier = Modifier.fillMaxWidth(),
                )
            }
        }

        // 81 İl Aranabilir Seçici Kartı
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
                modifier = Modifier.padding(KamuFirsatTokens.SpaceLg),
                verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = "Tercih Edilen İl",
                        style = MaterialTheme.typography.titleSmall,
                        color = MaterialTheme.colorScheme.onSurface,
                    )
                    Text(
                        text = state.preferredCity ?: "Tüm İller",
                        style = MaterialTheme.typography.labelMedium,
                        fontWeight = FontWeight.SemiBold,
                        color = MaterialTheme.colorScheme.primary,
                    )
                }

                OutlinedTextField(
                    value = citySearchQuery,
                    onValueChange = { citySearchQuery = it },
                    placeholder = { Text("81 il içinde ara (örn. Ankara, İzmir)...") },
                    leadingIcon = {
                        Icon(
                            imageVector = Icons.Outlined.Search,
                            contentDescription = null,
                            tint = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    },
                    trailingIcon = {
                        if (citySearchQuery.isNotEmpty()) {
                            IconButton(onClick = { citySearchQuery = "" }) {
                                Icon(
                                    imageVector = Icons.Outlined.Clear,
                                    contentDescription = "İl aramasını temizle",
                                )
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
                    modifier = Modifier.fillMaxWidth(),
                )

                if (filteredCities.isEmpty()) {
                    Text(
                        text = "Aramanızla eşleşen il bulunamadı.",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                } else {
                    LazyRow(
                        contentPadding = PaddingValues(vertical = 2.dp),
                        horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
                    ) {
                        if (citySearchQuery.isBlank()) {
                            item(key = "all_cities") {
                                val selected = state.preferredCity == null
                                FilterChip(
                                    selected = selected,
                                    onClick = { onSelectPreferredCity(null) },
                                    label = {
                                        Text(
                                            text = "Tümü",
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
                                        borderColor = MaterialTheme.colorScheme.outlineVariant,
                                        selectedBorderColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.35f),
                                    ),
                                )
                            }
                        }
                        items(
                            items = filteredCities,
                            key = { it },
                        ) { city ->
                            val selected = state.preferredCity.equals(city, ignoreCase = true)
                            FilterChip(
                                selected = selected,
                                onClick = {
                                    onSelectPreferredCity(if (selected) null else city)
                                },
                                label = {
                                    Text(
                                        text = city,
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
                                    borderColor = MaterialTheme.colorScheme.outlineVariant,
                                    selectedBorderColor = MaterialTheme.colorScheme.primary.copy(alpha = 0.35f),
                                ),
                            )
                        }
                    }
                }
            }
        }

        // Kapsam Tercihleri Kartı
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
                modifier = Modifier.padding(KamuFirsatTokens.SpaceLg),
                verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
            ) {
                OnboardingToggleRow(
                    title = "Türkiye Geneli ilanları dahil et",
                    subtitle = "İl seçseniz bile ülke geneli alımlar görünür kalır.",
                    checked = state.includeNationwide,
                    onCheckedChange = onToggleNationwide,
                )
                HorizontalDivider(
                thickness = KamuFirsatTokens.BorderHairline,
                color = MaterialTheme.kamuColors.hairline,
            )
                OnboardingToggleRow(
                    title = "Özel şartlı ilanları göster",
                    subtitle = "Belge, sertifika veya yaş şartı içeren ilanları listele.",
                    checked = state.includeSpecial,
                    onCheckedChange = onToggleSpecial,
                )
            }
        }
    }
}

@Composable
private fun OnboardingToggleRow(
    title: String,
    subtitle: String,
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .heightIn(min = KamuFirsatTokens.TouchTargetMin),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
    ) {
        Column(
            modifier = Modifier.weight(1f),
            verticalArrangement = Arrangement.spacedBy(2.dp),
        ) {
            Text(
                text = title,
                style = MaterialTheme.typography.bodyMedium,
                fontWeight = FontWeight.Medium,
                color = MaterialTheme.colorScheme.onSurface,
            )
            Text(
                text = subtitle,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
        Switch(
            checked = checked,
            onCheckedChange = onCheckedChange,
        )
    }
}
