package com.kamufirsat.app.ui.settings

import android.Manifest
import android.content.pm.PackageManager
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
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
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.KeyboardArrowRight
import androidx.compose.material.icons.automirrored.outlined.Logout
import androidx.compose.material.icons.outlined.AutoAwesome
import androidx.compose.material.icons.outlined.Check
import androidx.compose.material.icons.outlined.DeleteForever
import androidx.compose.material.icons.outlined.Devices
import androidx.compose.material.icons.outlined.Key
import androidx.compose.material.icons.outlined.NotificationsActive
import androidx.compose.material.icons.outlined.PhonelinkErase
import androidx.compose.material.icons.outlined.PrivacyTip
import androidx.compose.material.icons.outlined.Refresh
import androidx.compose.ui.platform.LocalContext
import androidx.core.content.ContextCompat
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.kamufirsat.app.BuildConfig
import com.kamufirsat.app.core.preferences.AccentPalette
import com.kamufirsat.app.core.preferences.ThemeMode
import com.kamufirsat.app.core.util.ListingFormatters
import com.kamufirsat.app.core.util.SafeUrlOpener
import com.kamufirsat.app.core.util.TurkeyProvinces
import com.kamufirsat.app.data.local.entity.PreferenceEntity
import com.kamufirsat.app.data.remote.dto.MetaResponseDto
import com.kamufirsat.app.data.remote.dto.SessionItemDto
import com.kamufirsat.app.data.remote.dto.UserPreferenceUpdateRequestDto
import com.kamufirsat.app.data.remote.dto.UserPublicDto
import com.kamufirsat.app.ui.components.AuthRequiredCard
import com.kamufirsat.app.ui.components.DisclaimerCard
import com.kamufirsat.app.ui.components.InfoKeyValueRow
import com.kamufirsat.app.ui.components.OFFICIAL_DISCLAIMER_TEXT
import com.kamufirsat.app.ui.components.StatusPill
import com.kamufirsat.app.ui.theme.KamuFirsatColors
import com.kamufirsat.app.ui.theme.KamuFirsatTokens
import com.kamufirsat.app.ui.theme.kamuColors
import com.kamufirsat.app.ui.theme.previewAccent
import com.kamufirsat.app.ui.theme.previewPrimary
import com.kamufirsat.app.ui.theme.previewSoft

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SettingsScreen(
    viewModel: SettingsViewModel,
    onNavigateToAuth: () -> Unit,
    onShowSnackbar: (String) -> Unit,
    onOpenOnboarding: () -> Unit = {},
    isAdPrivacyOptionsRequired: Boolean = false,
    onOpenAdPrivacyOptions: () -> Unit = {},
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    var showPasswordDialog by remember { mutableStateOf(false) }
    var showVerifyEmailDialog by remember { mutableStateOf(false) }
    var showDeleteDevicesDialog by remember { mutableStateOf(false) }
    var showDeleteAccountDialog by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        viewModel.events.collect { event ->
            when (event) {
                is SettingsUiEvent.ShowMessage -> onShowSnackbar(event.message)
                is SettingsUiEvent.AccountDeleted -> Unit
            }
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
            title = { Text("Ayarlar ve Hesap", style = MaterialTheme.typography.titleLarge) },
            actions = {
                IconButton(onClick = { viewModel.refreshAll() }) {
                    Icon(Icons.Outlined.Refresh, contentDescription = "Yenile")
                }
            },
        )

        LazyColumn(
            modifier = Modifier.fillMaxSize(),
            contentPadding = PaddingValues(16.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            // 0. Görünüm ve Tasarım Dili (4 Tema Modu + 4 Renk Paleti + Tercih Sihirbazı)
            item(key = "appearance_and_onboarding") {
                AppearanceAndOnboardingCard(
                    selectedThemeMode = state.themeMode,
                    selectedAccentPalette = state.accentPalette,
                    onSelectThemeMode = { viewModel.setThemeMode(it) },
                    onSelectAccentPalette = { viewModel.setAccentPalette(it) },
                    onOpenOnboarding = onOpenOnboarding,
                )
            }

            if (!state.isLoggedIn) {
                item {
                    AuthRequiredCard(
                        title = "Hesabınıza Giriş Yapın",
                        description = "Profilinizi, KPSS puan tercihlerinizi, bildirim ayarlarınızı, aktif oturumlarınızı ve KVKK veri haklarınızı yönetmek için giriş yapın.",
                        onLoginClick = onNavigateToAuth,
                    )
                }
            } else {
                // 1. Profil Kartı
                item {
                    ProfileSectionCard(
                        profile = state.profile,
                        isSaving = state.isSaving,
                        onSaveProfile = { name, type, score, city ->
                            viewModel.updateProfile(name, type, score, city)
                        },
                        onRequestEmailVerification = { viewModel.requestEmailVerification() },
                        onOpenVerifyEmailDialog = { showVerifyEmailDialog = true },
                    )
                }

                // 2. Bildirim & Filtre Tercihleri
                item {
                    PreferencesSectionCard(
                        preference = state.preference,
                        isSaving = state.isSaving,
                        onSavePreferences = viewModel::savePreferences,
                    )
                }

                // 3. Güvenlik ve Aktif Oturumlar
                item {
                    SecurityAndSessionsCard(
                        sessions = state.sessions,
                        isSaving = state.isSaving,
                        onOpenChangePassword = { showPasswordDialog = true },
                        onRevokeSession = viewModel::revokeSession,
                        onLogoutCurrent = { viewModel.logout(allDevices = false) },
                        onLogoutAll = { viewModel.logout(allDevices = true) },
                    )
                }

                // 4. KVKK Veri Yönetimi (İki ayrı akış!)
                item {
                    KvkkDataManagementCard(
                        isSaving = state.isSaving,
                        onDeleteDevicesClick = { showDeleteDevicesDialog = true },
                        onDeleteAccountClick = { showDeleteAccountDialog = true },
                    )
                }
            }

            // 4b. Reklam ve Gizlilik Tercihleri (Google UMP — tüm kullanıcılar için erişilebilir)
            item(key = "ad_privacy_preferences") {
                AdPrivacyPreferencesCard(
                    isPrivacyOptionsRequired = isAdPrivacyOptionsRequired,
                    onOpenPrivacyOptions = onOpenAdPrivacyOptions,
                )
            }

            // 5. Cihaz Bildirim İzni (Android 13+ POST_NOTIFICATIONS)
            item {
                NotificationPermissionCard(onShowSnackbar = onShowSnackbar)
            }

            // 6. Kaynak Durumu Özeti (/api/v1/meta)
            item {
                SourcesStatusSummaryCard(
                    meta = state.meta,
                    onRefresh = { viewModel.loadMeta() },
                )
            }

            // 7. Bağımsız Bilgilendirme Feragatnamesi, Yasal Sayfalar ve Sürüm
            item {
                val legalContext = LocalContext.current
                Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    DisclaimerCard(
                        text = state.meta?.disclaimer?.ifBlank { OFFICIAL_DISCLAIMER_TEXT }
                            ?: OFFICIAL_DISCLAIMER_TEXT,
                        extraNotice = "Uygulama Sürümü: ${BuildConfig.VERSION_NAME} · KVKK (6698 Sayılı Kanun) & Google Play uyumlu bağımsız bilgilendirme uygulaması.",
                    )
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceEvenly,
                    ) {
                        TextButton(
                            onClick = {
                                val opened = SafeUrlOpener.openInCustomTab(
                                    legalContext,
                                    "${BuildConfig.API_BASE_URL}legal/privacy",
                                )
                                if (!opened) {
                                    onShowSnackbar("Gizlilik politikası bağlantısı açılamadı.")
                                }
                            },
                        ) {
                            Text("Gizlilik Politikası")
                        }
                        TextButton(
                            onClick = {
                                val opened = SafeUrlOpener.openInCustomTab(
                                    legalContext,
                                    "${BuildConfig.API_BASE_URL}legal/delete-account",
                                )
                                if (!opened) {
                                    onShowSnackbar("Veri silme rehberi bağlantısı açılamadı.")
                                }
                            },
                        ) {
                            Text("Veri Silme Rehberi")
                        }
                    }
                }
                Spacer(modifier = Modifier.height(16.dp))
            }
        }
    }

    if (showPasswordDialog) {
        ChangePasswordDialog(
            onDismiss = { showPasswordDialog = false },
            onConfirm = { currentPw, newPw ->
                viewModel.changePassword(currentPw, newPw)
                showPasswordDialog = false
            },
        )
    }

    if (showVerifyEmailDialog) {
        VerifyEmailDialog(
            onDismiss = { showVerifyEmailDialog = false },
            onConfirm = { code ->
                viewModel.confirmEmailVerification(code)
                showVerifyEmailDialog = false
            },
        )
    }

    if (showDeleteDevicesDialog) {
        AlertDialog(
            onDismissRequest = { showDeleteDevicesDialog = false },
            icon = { Icon(Icons.Outlined.PhonelinkErase, contentDescription = null) },
            title = { Text("Cihaz ve Bildirim Verilerini Sil") },
            text = {
                Text(
                    "Kayıtlı cihaz kimlikleriniz, FCM bildirim anahtarlarınız ve bildirim teslimat geçmişiniz kalıcı olarak silinecektir.\n\n" +
                        "Kullanıcı hesabınız, favorileriniz, tercihleriniz ve aktif oturumunuz KORUNUR.",
                )
            },
            confirmButton = {
                Button(
                    onClick = {
                        viewModel.deleteMyDevices()
                        showDeleteDevicesDialog = false
                    },
                ) {
                    Text("Cihaz Verilerini Sil")
                }
            },
            dismissButton = {
                TextButton(onClick = { showDeleteDevicesDialog = false }) {
                    Text("Vazgeç")
                }
            },
        )
    }

    if (showDeleteAccountDialog) {
        DeleteAccountDialog(
            onDismiss = { showDeleteAccountDialog = false },
            onConfirm = { currentPassword ->
                viewModel.deleteAccountPermanently(currentPassword)
                showDeleteAccountDialog = false
            },
        )
    }
}

@Composable
private fun AppearanceAndOnboardingCard(
    selectedThemeMode: ThemeMode,
    selectedAccentPalette: AccentPalette,
    onSelectThemeMode: (ThemeMode) -> Unit,
    onSelectAccentPalette: (AccentPalette) -> Unit,
    onOpenOnboarding: () -> Unit,
) {
    val extendedColors = MaterialTheme.kamuColors
    val themeModeRows = remember { ThemeMode.entries.chunked(2) }
    val paletteRows = remember { AccentPalette.entries.chunked(2) }

    Surface(
        modifier = Modifier.fillMaxWidth(),
        color = MaterialTheme.colorScheme.surface,
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
        border = BorderStroke(
            KamuFirsatTokens.BorderHairline,
            extendedColors.hairline,
        ),
    ) {
        Column(
            modifier = Modifier.padding(KamuFirsatTokens.SpaceLg),
            verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceLg),
        ) {
            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text(
                    text = "Görünüm ve Tasarım Dili",
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.primary,
                )
                Text(
                    text = "AMOLED Saf Siyah dâhil 4 tema modu ve 4 kurumsal renk paletini anında değiştirin.",
                    style = MaterialTheme.typography.bodySmall,
                    color = extendedColors.textMuted,
                )
            }

            // 1. Tema Modu (2x2 temiz border-first ızgara)
            Column(verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm)) {
                Text(
                    text = "Tema Modu",
                    style = MaterialTheme.typography.labelLarge,
                    color = MaterialTheme.colorScheme.onSurface,
                )
                Column(verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm)) {
                    themeModeRows.forEach { rowItems ->
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
                        ) {
                            rowItems.forEach { mode ->
                                ThemeModeOptionTile(
                                    mode = mode,
                                    isSelected = mode == selectedThemeMode,
                                    onClick = { onSelectThemeMode(mode) },
                                    modifier = Modifier.weight(1f),
                                )
                            }
                        }
                    }
                }
            }

            HorizontalDivider(color = extendedColors.hairline)

            // 2. Renk Paleti (2x2 canlı önizlemeli kartlar)
            Column(verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm)) {
                Text(
                    text = "Renk Paleti",
                    style = MaterialTheme.typography.labelLarge,
                    color = MaterialTheme.colorScheme.onSurface,
                )
                Column(verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm)) {
                    paletteRows.forEach { rowItems ->
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
                        ) {
                            rowItems.forEach { palette ->
                                AccentPaletteSwatchCard(
                                    palette = palette,
                                    isSelected = palette == selectedAccentPalette,
                                    onClick = { onSelectAccentPalette(palette) },
                                    modifier = Modifier.weight(1f),
                                )
                            }
                        }
                    }
                }
            }

            HorizontalDivider(color = extendedColors.hairline)

            // 3. Tercih Sihirbazı satırı
            Surface(
                modifier = Modifier
                    .fillMaxWidth()
                    .heightIn(min = KamuFirsatTokens.TouchTargetMin)
                    .clip(RoundedCornerShape(KamuFirsatTokens.RadiusButton))
                    .clickable(onClick = onOpenOnboarding),
                color = MaterialTheme.colorScheme.surface,
                shape = RoundedCornerShape(KamuFirsatTokens.RadiusButton),
            ) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(vertical = KamuFirsatTokens.SpaceSm),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceMd),
                ) {
                    Icon(
                        imageVector = Icons.Outlined.AutoAwesome,
                        contentDescription = null,
                        tint = MaterialTheme.colorScheme.primary,
                        modifier = Modifier.size(20.dp),
                    )
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = "Tercih Sihirbazını Yeniden Aç",
                            style = MaterialTheme.typography.titleSmall,
                            color = MaterialTheme.colorScheme.onSurface,
                        )
                        Text(
                            text = "Bana Uygun filtresi için KPSS puan türü ve il tercihlerini güncelle",
                            style = MaterialTheme.typography.bodySmall,
                            color = extendedColors.textMuted,
                        )
                    }
                    Icon(
                        imageVector = Icons.AutoMirrored.Outlined.KeyboardArrowRight,
                        contentDescription = "Tercih sihirbazını aç",
                        tint = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.size(20.dp),
                    )
                }
            }
        }
    }
}

@Composable
private fun ThemeModeOptionTile(
    mode: ThemeMode,
    isSelected: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val extendedColors = MaterialTheme.kamuColors
    val subtitle = when (mode) {
        ThemeMode.SYSTEM -> "Otomatik"
        ThemeMode.LIGHT -> "Editoryal"
        ThemeMode.DARK -> "Derin Arduvaz"
        ThemeMode.AMOLED_BLACK -> "OLED #000000"
    }
    val previewFill = when (mode) {
        ThemeMode.SYSTEM -> MaterialTheme.colorScheme.primaryContainer
        ThemeMode.LIGHT -> KamuFirsatColors.LightCanvas
        ThemeMode.DARK -> KamuFirsatColors.DarkCanvas
        ThemeMode.AMOLED_BLACK -> KamuFirsatColors.AmoledCanvas
    }
    val previewBorder = when (mode) {
        ThemeMode.SYSTEM -> MaterialTheme.colorScheme.primary
        ThemeMode.LIGHT -> KamuFirsatColors.LightBorderStrong
        ThemeMode.DARK -> KamuFirsatColors.DarkBorderStrong
        ThemeMode.AMOLED_BLACK -> KamuFirsatColors.AmoledBorderStrong
    }

    Surface(
        modifier = modifier
            .heightIn(min = 56.dp)
            .clip(RoundedCornerShape(KamuFirsatTokens.RadiusButton))
            .clickable(onClick = onClick),
        color = if (isSelected) {
            MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.42f)
        } else {
            extendedColors.surfaceSubtle
        },
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusButton),
        border = BorderStroke(
            width = if (isSelected) KamuFirsatTokens.BorderEmphasis else KamuFirsatTokens.BorderHairline,
            color = if (isSelected) MaterialTheme.colorScheme.primary else extendedColors.hairline,
        ),
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = KamuFirsatTokens.SpaceMd, vertical = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
        ) {
            Box(
                modifier = Modifier
                    .size(18.dp)
                    .clip(CircleShape)
                    .background(previewFill)
                    .border(width = 1.5.dp, color = previewBorder, shape = CircleShape),
            )
            Column(
                modifier = Modifier.weight(1f),
                verticalArrangement = Arrangement.spacedBy(1.dp),
            ) {
                Text(
                    text = mode.label,
                    style = MaterialTheme.typography.labelLarge,
                    color = if (isSelected) {
                        MaterialTheme.colorScheme.primary
                    } else {
                        MaterialTheme.colorScheme.onSurface
                    },
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
                Text(
                    text = subtitle,
                    style = MaterialTheme.typography.labelSmall,
                    color = extendedColors.textMuted,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
            }
            if (isSelected) {
                Icon(
                    imageVector = Icons.Outlined.Check,
                    contentDescription = "Seçili",
                    tint = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.size(16.dp),
                )
            }
        }
    }
}

@Composable
private fun AccentPaletteSwatchCard(
    palette: AccentPalette,
    isSelected: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val extendedColors = MaterialTheme.kamuColors

    Surface(
        modifier = modifier
            .heightIn(min = 84.dp)
            .clip(RoundedCornerShape(KamuFirsatTokens.RadiusButton))
            .clickable(onClick = onClick),
        color = if (isSelected) {
            MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.36f)
        } else {
            extendedColors.surfaceSubtle
        },
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusButton),
        border = BorderStroke(
            width = if (isSelected) KamuFirsatTokens.BorderEmphasis else KamuFirsatTokens.BorderHairline,
            color = if (isSelected) MaterialTheme.colorScheme.primary else extendedColors.hairline,
        ),
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(KamuFirsatTokens.SpaceMd),
            verticalArrangement = Arrangement.spacedBy(KamuFirsatTokens.SpaceSm),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Row(horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                    listOf(
                        palette.previewPrimary,
                        palette.previewSoft,
                        palette.previewAccent,
                    ).forEach { swatchColor ->
                        Box(
                            modifier = Modifier
                                .size(15.dp)
                                .clip(CircleShape)
                                .background(swatchColor)
                                .border(
                                    width = 1.dp,
                                    color = extendedColors.borderStrong.copy(alpha = 0.7f),
                                    shape = CircleShape,
                                ),
                        )
                    }
                }
                if (isSelected) {
                    Icon(
                        imageVector = Icons.Outlined.Check,
                        contentDescription = "Seçili palet",
                        tint = MaterialTheme.colorScheme.primary,
                        modifier = Modifier.size(16.dp),
                    )
                }
            }

            Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text(
                    text = palette.label,
                    style = MaterialTheme.typography.titleSmall,
                    color = if (isSelected) {
                        MaterialTheme.colorScheme.primary
                    } else {
                        MaterialTheme.colorScheme.onSurface
                    },
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
                Text(
                    text = palette.subtitle,
                    style = MaterialTheme.typography.bodySmall,
                    color = extendedColors.textMuted,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                )
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun ProfileSectionCard(
    profile: UserPublicDto?,
    isSaving: Boolean,
    onSaveProfile: (String, String?, Double?, String?) -> Unit,
    onRequestEmailVerification: () -> Unit,
    onOpenVerifyEmailDialog: () -> Unit,
) {
    var fullName by remember(profile?.fullName) { mutableStateOf(profile?.fullName.orEmpty()) }
    var kpssType by remember(profile?.kpssScoreType) { mutableStateOf(profile?.kpssScoreType) }
    var kpssScoreInput by remember(profile?.kpssScore) {
        mutableStateOf(profile?.kpssScore?.toString()?.removeSuffix(".0").orEmpty())
    }
    var preferredCity by remember(profile?.preferredCity) { mutableStateOf(profile?.preferredCity) }

    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(KamuFirsatTokens.BorderHairline, MaterialTheme.kamuColors.hairline),
        elevation = CardDefaults.cardElevation(defaultElevation = 0.dp),
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text("Profil Bilgilerim", style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.primary)
                if (profile != null) {
                    StatusPill(
                        text = if (profile.isVerified) "E-posta Doğrulandı" else "Doğrulanmadı",
                        containerColor = if (profile.isVerified) {
                            MaterialTheme.colorScheme.secondaryContainer
                        } else {
                            MaterialTheme.colorScheme.tertiaryContainer
                        },
                        contentColor = if (profile.isVerified) {
                            MaterialTheme.colorScheme.onSecondaryContainer
                        } else {
                            MaterialTheme.colorScheme.onTertiaryContainer
                        },
                    )
                }
            }
            if (profile != null) {
                InfoKeyValueRow("E-posta", profile.email)
                if (!profile.isVerified) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        OutlinedButton(
                            onClick = onRequestEmailVerification,
                            enabled = !isSaving,
                            modifier = Modifier.weight(1f),
                        ) {
                            Text("Doğrulama Kodu İste")
                        }
                        OutlinedButton(
                            onClick = onOpenVerifyEmailDialog,
                            enabled = !isSaving,
                            modifier = Modifier.weight(1f),
                        ) {
                            Text("Kodu Gir")
                        }
                    }
                }
            }
            OutlinedTextField(
                value = fullName,
                onValueChange = { fullName = it },
                label = { Text("Ad Soyad") },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
            )
            Text("KPSS Puan Türüm", style = MaterialTheme.typography.labelLarge)
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                TurkeyProvinces.KPSS_TYPES.forEach { code ->
                    FilterChip(
                        selected = kpssType == code,
                        onClick = { kpssType = if (kpssType == code) null else code },
                        label = { Text(if (code == "NONE") "KPSS Şartsız" else code) },
                    )
                }
            }
            OutlinedTextField(
                value = kpssScoreInput,
                onValueChange = { input ->
                    if (input.length <= 6 && input.all { it.isDigit() || it == '.' || it == ',' }) {
                        kpssScoreInput = input
                    }
                },
                label = { Text("KPSS Puanım (0–100)") },
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
            )
            Text(
                text = "Tercih Edilen İl (${preferredCity ?: "Seçilmedi"})",
                style = MaterialTheme.typography.labelLarge,
            )
            LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                item {
                    FilterChip(
                        selected = preferredCity == null,
                        onClick = { preferredCity = null },
                        label = { Text("Tümü") },
                    )
                }
                items(TurkeyProvinces.ALL_81) { city ->
                    FilterChip(
                        selected = preferredCity == city,
                        onClick = { preferredCity = if (preferredCity == city) null else city },
                        label = { Text(city) },
                    )
                }
            }
            Button(
                onClick = {
                    val parsed = kpssScoreInput.replace(',', '.').toDoubleOrNull()?.coerceIn(0.0, 100.0)
                    onSaveProfile(fullName, kpssType, parsed, preferredCity)
                },
                enabled = !isSaving,
                modifier = Modifier.fillMaxWidth(),
            ) {
                Text("Profili Kaydet")
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun PreferencesSectionCard(
    preference: PreferenceEntity?,
    isSaving: Boolean,
    onSavePreferences: (UserPreferenceUpdateRequestDto) -> Unit,
) {
    val initialCities = remember(preference?.citiesJson) {
        ListingFormatters.parseStringList(preference?.citiesJson)
    }
    val initialKpss = remember(preference?.kpssTypesJson) {
        ListingFormatters.parseStringList(preference?.kpssTypesJson).ifEmpty { listOf("P94", "NONE") }
    }

    var selectedCities by remember(initialCities) { mutableStateOf(initialCities.toSet()) }
    var citySearch by remember { mutableStateOf("") }
    var selectedKpssTypes by remember(initialKpss) { mutableStateOf(initialKpss.toSet()) }
    var scoreInput by remember(preference?.userKpssScore) {
        mutableStateOf(preference?.userKpssScore?.toString()?.removeSuffix(".0").orEmpty())
    }
    var includeSpecial by remember(preference?.includeSpecialConditions) {
        mutableStateOf(preference?.includeSpecialConditions ?: true)
    }
    var notifyNew by remember(preference?.notifyNewListings) {
        mutableStateOf(preference?.notifyNewListings ?: true)
    }
    var notify3d by remember(preference?.notifyDeadline3d) {
        mutableStateOf(preference?.notifyDeadline3d ?: true)
    }
    var notify1d by remember(preference?.notifyDeadline1d) {
        mutableStateOf(preference?.notifyDeadline1d ?: true)
    }
    var notifyCancel by remember(preference?.notifyCancellations) {
        mutableStateOf(preference?.notifyCancellations ?: true)
    }

    val filteredCities = remember(citySearch) {
        if (citySearch.isBlank()) {
            TurkeyProvinces.ALL_81
        } else {
            val needle = ListingFormatters.turkishLower(citySearch.trim())
            TurkeyProvinces.ALL_81.filter { ListingFormatters.turkishLower(it).contains(needle) }
        }
    }

    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(KamuFirsatTokens.BorderHairline, MaterialTheme.kamuColors.hairline),
        elevation = CardDefaults.cardElevation(defaultElevation = 0.dp),
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Text(
                text = "Bildirim ve İlan Filtre Tercihleri",
                style = MaterialTheme.typography.titleMedium,
                color = MaterialTheme.colorScheme.primary,
            )

            Text(
                text = if (selectedCities.isEmpty()) {
                    "Takip Edilen İller: Tüm Türkiye (81 İl)"
                } else {
                    "Takip Edilen İller (${selectedCities.size}): ${selectedCities.take(4).joinToString(", ")}"
                },
                style = MaterialTheme.typography.labelLarge,
            )
            OutlinedTextField(
                value = citySearch,
                onValueChange = { citySearch = it },
                placeholder = { Text("İl ara ve seç (boş = 81 il)...") },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
            )
            LazyRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                item {
                    FilterChip(
                        selected = selectedCities.isEmpty(),
                        onClick = { selectedCities = emptySet() },
                        label = { Text("81 İl (Tümü)") },
                    )
                }
                items(filteredCities) { city ->
                    val chosen = city in selectedCities
                    FilterChip(
                        selected = chosen,
                        onClick = {
                            selectedCities = if (chosen) selectedCities - city else selectedCities + city
                        },
                        label = { Text(city) },
                    )
                }
            }

            Text("Takip Edilen KPSS Puan Türleri", style = MaterialTheme.typography.labelLarge)
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                TurkeyProvinces.KPSS_TYPES.forEach { code ->
                    val chosen = code in selectedKpssTypes
                    FilterChip(
                        selected = chosen,
                        onClick = {
                            val next = if (chosen) selectedKpssTypes - code else selectedKpssTypes + code
                            if (next.isNotEmpty()) selectedKpssTypes = next
                        },
                        label = { Text(if (code == "NONE") "KPSS Şartsız" else code) },
                    )
                }
            }

            OutlinedTextField(
                value = scoreInput,
                onValueChange = { input ->
                    if (input.length <= 6 && input.all { it.isDigit() || it == '.' || it == ',' }) {
                        scoreInput = input
                    }
                },
                label = { Text("Bildirim İçin KPSS Puanım (Opsiyonel)") },
                placeholder = { Text("Boş bırakılırsa tüm puan eşikleri dahil") },
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal),
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
            )

            PreferenceSwitchRow("Özel şartlı ilanları dahil et", includeSpecial) { includeSpecial = it }
            PreferenceSwitchRow("Yeni ilan bildirimleri", notifyNew) { notifyNew = it }
            PreferenceSwitchRow("Son 3 gün hatırlatması", notify3d) { notify3d = it }
            PreferenceSwitchRow("Son 1 gün acil hatırlatma", notify1d) { notify1d = it }
            PreferenceSwitchRow("İlan iptal / değişiklik uyarıları", notifyCancel) { notifyCancel = it }

            Button(
                onClick = {
                    val parsedScore = scoreInput.replace(',', '.').toDoubleOrNull()?.coerceIn(0.0, 100.0)
                    onSavePreferences(
                        UserPreferenceUpdateRequestDto(
                            cities = selectedCities.toList(),
                            kpssTypes = selectedKpssTypes.toList(),
                            userKpssScore = parsedScore,
                            includeSpecialConditions = includeSpecial,
                            notifyNewListings = notifyNew,
                            notifyDeadline3d = notify3d,
                            notifyDeadline1d = notify1d,
                            notifyCancellations = notifyCancel,
                            digestHour = preference?.digestHour ?: 9,
                            timezone = preference?.timezone ?: "Europe/Istanbul",
                        ),
                    )
                },
                enabled = !isSaving,
                modifier = Modifier.fillMaxWidth(),
            ) {
                Text("Tercihleri Kaydet")
            }
        }
    }
}

@Composable
private fun PreferenceSwitchRow(
    title: String,
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(text = title, style = MaterialTheme.typography.bodyMedium, modifier = Modifier.weight(1f))
        Switch(checked = checked, onCheckedChange = onCheckedChange)
    }
}

@Composable
private fun SecurityAndSessionsCard(
    sessions: List<SessionItemDto>,
    isSaving: Boolean,
    onOpenChangePassword: () -> Unit,
    onRevokeSession: (String) -> Unit,
    onLogoutCurrent: () -> Unit,
    onLogoutAll: () -> Unit,
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(KamuFirsatTokens.BorderHairline, MaterialTheme.kamuColors.hairline),
        elevation = CardDefaults.cardElevation(defaultElevation = 0.dp),
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Text(
                text = "Güvenlik ve Aktif Oturumlar",
                style = MaterialTheme.typography.titleMedium,
                color = MaterialTheme.colorScheme.primary,
            )

            OutlinedButton(
                onClick = onOpenChangePassword,
                enabled = !isSaving,
                modifier = Modifier.fillMaxWidth(),
            ) {
                Icon(Icons.Outlined.Key, contentDescription = null)
                Spacer(modifier = Modifier.padding(horizontal = 4.dp))
                Text("Parolayı Değiştir")
            }

            if (sessions.isNotEmpty()) {
                HorizontalDivider()
                Text(
                    text = "Aktif Oturumlar (${sessions.size})",
                    style = MaterialTheme.typography.titleSmall,
                )
                sessions.forEach { session ->
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Column(modifier = Modifier.weight(1f)) {
                            Text(
                                text = buildString {
                                    append(session.userAgent?.take(36)?.ifBlank { "Oturum" } ?: "Oturum")
                                    if (session.isCurrent) append(" (Bu Cihaz)")
                                },
                                style = MaterialTheme.typography.bodyMedium,
                                fontWeight = if (session.isCurrent) FontWeight.SemiBold else FontWeight.Normal,
                            )
                            Text(
                                text = "Son kullanım: ${ListingFormatters.formatDateTimeTurkish(session.lastUsedAt ?: session.createdAt)}",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                        if (!session.isCurrent) {
                            TextButton(onClick = { onRevokeSession(session.id) }) {
                                Text("Sonlandır", color = MaterialTheme.colorScheme.error)
                            }
                        }
                    }
                }
            }

            HorizontalDivider()
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                OutlinedButton(
                    onClick = onLogoutCurrent,
                    enabled = !isSaving,
                    modifier = Modifier.weight(1f),
                ) {
                    Icon(Icons.AutoMirrored.Outlined.Logout, contentDescription = null)
                    Spacer(modifier = Modifier.padding(horizontal = 3.dp))
                    Text("Çıkış Yap")
                }
                OutlinedButton(
                    onClick = onLogoutAll,
                    enabled = !isSaving,
                    modifier = Modifier.weight(1f),
                ) {
                    Icon(Icons.Outlined.Devices, contentDescription = null)
                    Spacer(modifier = Modifier.padding(horizontal = 3.dp))
                    Text("Tümünden Çık")
                }
            }
        }
    }
}

@Composable
private fun KvkkDataManagementCard(
    isSaving: Boolean,
    onDeleteDevicesClick: () -> Unit,
    onDeleteAccountClick: () -> Unit,
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(KamuFirsatTokens.BorderHairline, MaterialTheme.kamuColors.hairline),
        elevation = CardDefaults.cardElevation(defaultElevation = 0.dp),
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Text(
                text = "KVKK Veri Yönetimi ve Silme Hakları",
                style = MaterialTheme.typography.titleMedium,
                color = MaterialTheme.colorScheme.primary,
            )
            Text(
                text = "6698 sayılı KVKK kapsamında cihaz/bildirim verilerinizi hesabınızı silmeden temizleyebilir veya hesabınızı tüm ilişkili verilerle kalıcı olarak silebilirsiniz.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )

            OutlinedButton(
                onClick = onDeleteDevicesClick,
                enabled = !isSaving,
                modifier = Modifier.fillMaxWidth(),
            ) {
                Icon(Icons.Outlined.PhonelinkErase, contentDescription = null)
                Spacer(modifier = Modifier.padding(horizontal = 4.dp))
                Text("Cihaz ve Bildirim Verilerini Sil")
            }

            Button(
                onClick = onDeleteAccountClick,
                enabled = !isSaving,
                colors = ButtonDefaults.buttonColors(
                    containerColor = MaterialTheme.colorScheme.error,
                    contentColor = MaterialTheme.colorScheme.onError,
                ),
                modifier = Modifier.fillMaxWidth(),
            ) {
                Icon(Icons.Outlined.DeleteForever, contentDescription = null)
                Spacer(modifier = Modifier.padding(horizontal = 4.dp))
                Text("Hesabımı Kalıcı Olarak Sil")
            }
        }
    }
}

@Composable
private fun AdPrivacyPreferencesCard(
    isPrivacyOptionsRequired: Boolean,
    onOpenPrivacyOptions: () -> Unit,
) {
    val extendedColors = MaterialTheme.kamuColors
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(KamuFirsatTokens.BorderHairline, extendedColors.hairline),
        elevation = CardDefaults.cardElevation(defaultElevation = 0.dp),
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    text = "Reklam ve Gizlilik Tercihleri",
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.primary,
                    modifier = Modifier.weight(1f),
                )
                if (isPrivacyOptionsRequired) {
                    StatusPill(
                        text = "Rıza Formu",
                        containerColor = MaterialTheme.colorScheme.primaryContainer,
                        contentColor = MaterialTheme.colorScheme.onPrimaryContainer,
                    )
                }
            }
            Text(
                text = "Uygulamanın ücretsiz kalması için gösterilen Google AdMob reklamlarında kişiselleştirme ve gizlilik rıza tercihlerinizi dilediğiniz zaman güncelleyebilirsiniz.",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            OutlinedButton(
                onClick = onOpenPrivacyOptions,
                shape = RoundedCornerShape(KamuFirsatTokens.RadiusButton),
                border = BorderStroke(KamuFirsatTokens.BorderHairline, extendedColors.hairline),
                modifier = Modifier
                    .fillMaxWidth()
                    .heightIn(min = KamuFirsatTokens.TouchTargetMin),
            ) {
                Icon(
                    imageVector = Icons.Outlined.PrivacyTip,
                    contentDescription = null,
                    modifier = Modifier.size(18.dp),
                )
                Spacer(modifier = Modifier.padding(horizontal = 4.dp))
                Text("Reklam ve Gizlilik Tercihleri")
            }
        }
    }
}

@Composable
private fun NotificationPermissionCard(
    onShowSnackbar: (String) -> Unit,
) {
    val context = LocalContext.current
    val requiresRuntimePermission = Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU
    var isGranted by remember {
        mutableStateOf(
            !requiresRuntimePermission || ContextCompat.checkSelfPermission(
                context,
                Manifest.permission.POST_NOTIFICATIONS,
            ) == PackageManager.PERMISSION_GRANTED,
        )
    }

    val permissionLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.RequestPermission(),
    ) { granted ->
        isGranted = granted
        onShowSnackbar(
            if (granted) {
                "Bildirim izni etkinleştirildi. Yeni ilan ve son başvuru uyarılarını alacaksınız."
            } else {
                "Bildirim izni verilmedi. Uygulamayı sorunsuz kullanmaya devam edebilir, izni dilediğiniz zaman Android ayarlarından açabilirsiniz."
            },
        )
    }

    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(KamuFirsatTokens.BorderHairline, MaterialTheme.kamuColors.hairline),
        elevation = CardDefaults.cardElevation(defaultElevation = 0.dp),
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Icon(
                    imageVector = Icons.Outlined.NotificationsActive,
                    contentDescription = null,
                    tint = MaterialTheme.colorScheme.primary,
                )
                Text(
                    text = "Cihaz Bildirim İzni",
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.primary,
                )
            }
            Text(
                text = when {
                    !requiresRuntimePermission ->
                        "Android 12 ve altı sürümlerde 4 bildirim kanalı otomatik olarak etkindir."
                    isGranted ->
                        "Bildirim izni açık. Yeni ilan, son 1–3 gün hatırlatmaları, günlük 09.00 özeti ve iptal uyarıları cihazınıza iletilebilir."
                    else ->
                        "Son başvuru tarihlerini ve yeni KPSS ilanlarını kaçırmamak için Android bildirim iznini verebilirsiniz. İzin vermeseniz bile uygulama eksiksiz çalışır."
                },
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            if (requiresRuntimePermission && !isGranted) {
                OutlinedButton(
                    onClick = {
                        permissionLauncher.launch(Manifest.permission.POST_NOTIFICATIONS)
                    },
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Text("Bildirim İznini Etkinleştir")
                }
            }
        }
    }
}

@Composable
private fun SourcesStatusSummaryCard(
    meta: MetaResponseDto?,
    onRefresh: () -> Unit,
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(KamuFirsatTokens.RadiusCard),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        border = BorderStroke(KamuFirsatTokens.BorderHairline, MaterialTheme.kamuColors.hairline),
        elevation = CardDefaults.cardElevation(defaultElevation = 0.dp),
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    text = "Resmî Kaynak Tarama Durumu",
                    style = MaterialTheme.typography.titleMedium,
                    color = MaterialTheme.colorScheme.primary,
                )
                TextButton(onClick = onRefresh) {
                    Text("Güncelle")
                }
            }
            if (meta == null) {
                Text(
                    text = "Kaynak özeti henüz yüklenmedi. Sunucu bağlantısı kurulduğunda güncel tarama verileri burada görünür.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            } else {
                InfoKeyValueRow(
                    "Taranan Resmî Kaynaklar",
                    "Toplam: ${meta.sourcesSummary.total} · Sağlıklı: ${meta.sourcesSummary.healthy} · Hatalı: ${meta.sourcesSummary.failing}",
                )
                InfoKeyValueRow(
                    "Aktif İlan Özeti",
                    "Aktif: ${meta.counts.active} · Son 3 Gün: ${meta.counts.approaching} · KPSS Şartsız: ${meta.counts.nokpss}",
                )
                meta.lastScan?.let { scan ->
                    InfoKeyValueRow(
                        "Son Tarama Zamanı",
                        "${ListingFormatters.formatDateTimeTurkish(scan.finishedAt ?: scan.startedAt)} (Durum: ${scan.status})",
                    )
                }
            }
        }
    }
}

@Composable
private fun VerifyEmailDialog(
    onDismiss: () -> Unit,
    onConfirm: (token: String) -> Unit,
) {
    var code by remember { mutableStateOf("") }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("E-posta Adresini Doğrula") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Text(
                    text = "E-posta adresinize gönderilen tek kullanımlık doğrulama kodunu girin.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                OutlinedTextField(
                    value = code,
                    onValueChange = { code = it },
                    label = { Text("Doğrulama Kodu") },
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
            }
        },
        confirmButton = {
            Button(onClick = { onConfirm(code) }) {
                Text("Doğrula")
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) {
                Text("İptal")
            }
        },
    )
}

@Composable
private fun ChangePasswordDialog(
    onDismiss: () -> Unit,
    onConfirm: (currentPassword: String, newPassword: String) -> Unit,
) {
    var currentPw by remember { mutableStateOf("") }
    var newPw by remember { mutableStateOf("") }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Parolayı Değiştir") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Text(
                    text = "Yeni parola en az 8 karakter, 1 büyük harf, 1 küçük harf ve 1 rakam içermelidir. Parola değiştiğinde diğer oturumlarınız sonlandırılır.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                OutlinedTextField(
                    value = currentPw,
                    onValueChange = { currentPw = it },
                    label = { Text("Mevcut Parola") },
                    visualTransformation = PasswordVisualTransformation(),
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
                OutlinedTextField(
                    value = newPw,
                    onValueChange = { newPw = it },
                    label = { Text("Yeni Parola") },
                    visualTransformation = PasswordVisualTransformation(),
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
            }
        },
        confirmButton = {
            Button(onClick = { onConfirm(currentPw, newPw) }) {
                Text("Güncelle")
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) {
                Text("İptal")
            }
        },
    )
}

@Composable
private fun DeleteAccountDialog(
    onDismiss: () -> Unit,
    onConfirm: (currentPassword: String) -> Unit,
) {
    var currentPw by remember { mutableStateOf("") }

    AlertDialog(
        onDismissRequest = onDismiss,
        icon = {
            Icon(
                imageVector = Icons.Outlined.DeleteForever,
                contentDescription = null,
                tint = MaterialTheme.colorScheme.error,
            )
        },
        title = { Text("Hesabı Kalıcı Olarak Sil") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                Text(
                    text = "Bu işlem GERİ ALINAMAZ. Hesabınız, tüm oturumlarınız, favorileriniz, tercihleriniz, kayıtlı cihazlarınız ve bildirim geçmişiniz kalıcı olarak silinecektir.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.error,
                )
                OutlinedTextField(
                    value = currentPw,
                    onValueChange = { currentPw = it },
                    label = { Text("Onay İçin Mevcut Parolanız") },
                    visualTransformation = PasswordVisualTransformation(),
                    singleLine = true,
                    modifier = Modifier.fillMaxWidth(),
                )
            }
        },
        confirmButton = {
            Button(
                onClick = { onConfirm(currentPw) },
                colors = ButtonDefaults.buttonColors(
                    containerColor = MaterialTheme.colorScheme.error,
                    contentColor = MaterialTheme.colorScheme.onError,
                ),
            ) {
                Text("Kalıcı Olarak Sil")
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) {
                Text("Vazgeç")
            }
        },
    )
}
