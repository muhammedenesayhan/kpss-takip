package com.kamufirsat.app.ui.detail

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
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.automirrored.outlined.Launch
import androidx.compose.material.icons.filled.Bookmark
import androidx.compose.material.icons.outlined.BookmarkBorder
import androidx.compose.material.icons.outlined.EditNote
import androidx.compose.material.icons.outlined.Share
import androidx.compose.material.icons.outlined.Verified
import androidx.compose.material.icons.outlined.WarningAmber
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.kamufirsat.app.core.util.ListingFormatters
import com.kamufirsat.app.core.util.PositionBreakdownItem
import com.kamufirsat.app.core.util.SafeUrlOpener
import com.kamufirsat.app.data.local.entity.ListingEntity
import com.kamufirsat.app.ui.components.CountdownBadge
import com.kamufirsat.app.ui.components.DisclaimerCard
import com.kamufirsat.app.ui.components.EmptyStateCard
import com.kamufirsat.app.ui.components.InfoKeyValueRow
import com.kamufirsat.app.ui.components.OFFICIAL_DISCLAIMER_TEXT
import com.kamufirsat.app.ui.components.OfflineCacheBanner
import com.kamufirsat.app.ui.components.StatusPill

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ListingDetailScreen(
    viewModel: ListingDetailViewModel,
    onBack: () -> Unit,
    onRequireAuth: (String) -> Unit,
    onShowSnackbar: (String) -> Unit,
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    val context = LocalContext.current
    var showNoteDialog by remember { mutableStateOf(false) }

    LaunchedEffect(Unit) {
        viewModel.events.collect { event ->
            when (event) {
                is ListingDetailEvent.ShowMessage -> onShowSnackbar(event.message)
                is ListingDetailEvent.RequireLogin -> onRequireAuth(event.message)
            }
        }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("İlan Detayı", maxLines = 1) },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Outlined.ArrowBack,
                            contentDescription = "Geri",
                        )
                    }
                },
                actions = {
                    state.listing?.let { listing ->
                        IconButton(
                            onClick = {
                                SafeUrlOpener.shareListing(
                                    context = context,
                                    title = listing.title,
                                    institution = listing.institution,
                                    officialUrl = listing.officialUrl,
                                )
                            },
                        ) {
                            Icon(Icons.Outlined.Share, contentDescription = "Paylaş")
                        }
                        IconButton(onClick = { showNoteDialog = true }) {
                            Icon(
                                imageVector = if (listing.isBookmarked) Icons.Filled.Bookmark else Icons.Outlined.BookmarkBorder,
                                contentDescription = if (listing.isBookmarked) "Favoriyi düzenle" else "Favoriye ekle",
                                tint = if (listing.isBookmarked) {
                                    MaterialTheme.colorScheme.primary
                                } else {
                                    MaterialTheme.colorScheme.onSurface
                                },
                            )
                        }
                    }
                },
            )
        },
    ) { innerPadding ->
        when {
            state.isLoading && state.listing == null -> {
                Box(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(innerPadding),
                    contentAlignment = Alignment.Center,
                ) {
                    CircularProgressIndicator()
                }
            }
            state.listing == null -> {
                Box(
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(innerPadding)
                        .padding(16.dp),
                    contentAlignment = Alignment.Center,
                ) {
                    EmptyStateCard(
                        title = "İlan yüklenemedi",
                        description = state.errorMessage ?: "İlan bilgisine ulaşılamadı.",
                        actionLabel = "Tekrar Dene",
                        onAction = { viewModel.refresh() },
                    )
                }
            }
            else -> {
                val listing = state.listing!!
                ListingDetailBody(
                    listing = listing,
                    positions = state.positions,
                    bookmarkNote = state.bookmarkNote,
                    isOfflineFallback = state.isOfflineFallback,
                    onRetry = { viewModel.refresh() },
                    onOpenUrl = { url ->
                        val opened = SafeUrlOpener.openInCustomTab(context, url)
                        if (!opened) {
                            onShowSnackbar("Geçerli ve güvenli bir resmî bağlantı bulunamadı.")
                        }
                    },
                    onShare = {
                        SafeUrlOpener.shareListing(
                            context = context,
                            title = listing.title,
                            institution = listing.institution,
                            officialUrl = listing.officialUrl,
                        )
                    },
                    onOpenBookmarkDialog = { showNoteDialog = true },
                    modifier = Modifier
                        .fillMaxSize()
                        .padding(innerPadding),
                )
            }
        }
    }

    if (showNoteDialog && state.listing != null) {
        val listing = state.listing!!
        BookmarkNoteDialog(
            initialNote = state.bookmarkNote,
            isCurrentlyBookmarked = listing.isBookmarked,
            onDismiss = { showNoteDialog = false },
            onSave = { note ->
                viewModel.saveBookmarkWithNote(note)
                showNoteDialog = false
            },
            onRemove = {
                viewModel.removeBookmark()
                showNoteDialog = false
            },
        )
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun ListingDetailBody(
    listing: ListingEntity,
    positions: List<PositionBreakdownItem>,
    bookmarkNote: String,
    isOfflineFallback: Boolean,
    onRetry: () -> Unit,
    onOpenUrl: (String) -> Unit,
    onShare: () -> Unit,
    onOpenBookmarkDialog: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val days = ListingFormatters.computeDaysRemaining(listing.endDate, listing.daysRemaining)
    val provinces = ListingFormatters.parseStringList(listing.provincesJson)
    val kpssCodes = ListingFormatters.parseStringList(listing.kpssCodesJson)
    val eduLevels = ListingFormatters.parseStringList(listing.educationLevelsJson)

    val hasSafeOfficialUrl = SafeUrlOpener.isSafeHttpUrl(listing.officialUrl)
    val hasSafeApplyUrl = SafeUrlOpener.isSafeHttpUrl(listing.applyUrl) &&
        listing.applyUrl.trim() != listing.officialUrl.trim()

    LazyColumn(
        modifier = modifier,
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        if (isOfflineFallback) {
            item {
                OfflineCacheBanner(
                    message = "Çevrimdışı mod — önbellekteki ilan detayları gösteriliyor.",
                    onRetry = onRetry,
                )
            }
        }

        // 1. Başlık, Kurum, Durum & Uygunluk, Hızlı Aksiyonlar
        item {
            Card(
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
            ) {
                Column(
                    modifier = Modifier.padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(6.dp),
                    ) {
                        Text(
                            text = listing.institution.ifBlank { "Kamu Kurumu" },
                            style = MaterialTheme.typography.titleSmall,
                            color = MaterialTheme.colorScheme.primary,
                            modifier = Modifier.weight(1f, fill = false),
                        )
                        if (listing.verified) {
                            Icon(
                                imageVector = Icons.Outlined.Verified,
                                contentDescription = "Doğrulanmış resmî kaynak",
                                tint = MaterialTheme.colorScheme.secondary,
                                modifier = Modifier.size(18.dp),
                            )
                        }
                    }

                    Text(
                        text = listing.title,
                        style = MaterialTheme.typography.headlineSmall,
                        color = MaterialTheme.colorScheme.onSurface,
                    )

                    FlowRow(
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        CountdownBadge(daysRemaining = days, status = listing.status)

                        StatusPill(
                            text = listing.eligibilityLabel.ifBlank {
                                when (listing.eligibility) {
                                    "eligible" -> "Uygun"
                                    "attention" -> "Uygun – Özel Şart Var"
                                    else -> listing.eligibility.ifBlank { "İncelenmeli" }
                                }
                            },
                            containerColor = if (listing.eligibility == "attention") {
                                MaterialTheme.colorScheme.tertiaryContainer
                            } else {
                                MaterialTheme.colorScheme.primaryContainer
                            },
                            contentColor = if (listing.eligibility == "attention") {
                                MaterialTheme.colorScheme.onTertiaryContainer
                            } else {
                                MaterialTheme.colorScheme.onPrimaryContainer
                            },
                        )

                        if (listing.status.isNotBlank()) {
                            StatusPill(
                                text = "Durum: ${listing.status}",
                                containerColor = MaterialTheme.colorScheme.surfaceVariant,
                                contentColor = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }

                    // Aksiyon Butonları
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Button(
                            onClick = { onOpenUrl(listing.officialUrl) },
                            enabled = hasSafeOfficialUrl,
                            modifier = Modifier.fillMaxWidth(),
                        ) {
                            Icon(
                                imageVector = Icons.AutoMirrored.Outlined.Launch,
                                contentDescription = null,
                                modifier = Modifier.size(18.dp),
                            )
                            Spacer(modifier = Modifier.width(8.dp))
                            Text("Resmî İlanı Aç")
                        }

                        if (hasSafeApplyUrl) {
                            FilledTonalButton(
                                onClick = { onOpenUrl(listing.applyUrl) },
                                modifier = Modifier.fillMaxWidth(),
                            ) {
                                Icon(
                                    imageVector = Icons.AutoMirrored.Outlined.Launch,
                                    contentDescription = null,
                                    modifier = Modifier.size(18.dp),
                                )
                                Spacer(modifier = Modifier.width(8.dp))
                                Text("Doğrudan Başvur")
                            }
                        }

                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                        ) {
                            OutlinedButton(
                                onClick = onOpenBookmarkDialog,
                                modifier = Modifier.weight(1f),
                            ) {
                                Icon(
                                    imageVector = if (listing.isBookmarked) Icons.Outlined.EditNote else Icons.Outlined.BookmarkBorder,
                                    contentDescription = null,
                                    modifier = Modifier.size(18.dp),
                                )
                                Spacer(modifier = Modifier.width(6.dp))
                                Text(if (listing.isBookmarked) "Favori / Not" else "Favoriye Ekle")
                            }
                            OutlinedButton(
                                onClick = onShare,
                                modifier = Modifier.weight(1f),
                            ) {
                                Icon(
                                    imageVector = Icons.Outlined.Share,
                                    contentDescription = null,
                                    modifier = Modifier.size(18.dp),
                                )
                                Spacer(modifier = Modifier.width(6.dp))
                                Text("Paylaş")
                            }
                        }
                    }

                    if (bookmarkNote.isNotBlank()) {
                        Card(
                            colors = CardDefaults.cardColors(
                                containerColor = MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.45f),
                            ),
                        ) {
                            InfoKeyValueRow(
                                label = "Kişisel Favori Notum",
                                value = bookmarkNote,
                                modifier = Modifier.padding(10.dp),
                            )
                        }
                    }
                }
            }
        }

        // 2. Özel Şartlar Uyarı Kartı
        if (listing.hasSpecialConditions || listing.specialConditions.isNotBlank() || listing.eligibility == "attention") {
            item {
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    colors = CardDefaults.cardColors(
                        containerColor = MaterialTheme.colorScheme.tertiaryContainer,
                    ),
                ) {
                    Column(
                        modifier = Modifier.padding(14.dp),
                        verticalArrangement = Arrangement.spacedBy(6.dp),
                    ) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                        ) {
                            Icon(
                                imageVector = Icons.Outlined.WarningAmber,
                                contentDescription = null,
                                tint = MaterialTheme.colorScheme.onTertiaryContainer,
                            )
                            Text(
                                text = "Özel Şartlar Uyarısı",
                                style = MaterialTheme.typography.titleSmall,
                                fontWeight = FontWeight.Bold,
                                color = MaterialTheme.colorScheme.onTertiaryContainer,
                            )
                        }
                        Text(
                            text = listing.specialConditions.ifBlank {
                                "Bu ilan belirli meslek lisesi bölümü, sertifika, ehliyet, boy/kilo veya yaş gibi özel şartlar içerebilir. Resmî duyuruyu inceleyiniz."
                            },
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onTertiaryContainer,
                        )
                        if (listing.eligibilityReasons.isNotBlank()) {
                            Text(
                                text = "Değerlendirme Notu: ${listing.eligibilityReasons}",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onTertiaryContainer,
                            )
                        }
                    }
                }
            }
        }

        // 3. Tarihler & Başvuru Takvimi
        item {
            DetailSectionCard(title = "Başvuru Takvimi") {
                InfoKeyValueRow("İlan Tarihi", ListingFormatters.formatDateTurkish(listing.publishedDate))
                InfoKeyValueRow("Başvuru Başlangıç Tarihi", ListingFormatters.formatDateTurkish(listing.startDate))
                InfoKeyValueRow(
                    "Son Başvuru Tarihi",
                    "${ListingFormatters.formatDateTurkish(listing.endDate)} (${ListingFormatters.formatCountdownLabel(days, listing.status)})",
                )
            }
        }

        // 4. Kadro, Kontenjan ve İller
        item {
            DetailSectionCard(title = "Kadro ve Konum Bilgileri") {
                InfoKeyValueRow("Kadro / Pozisyon Özeti", listing.positionSummary)
                InfoKeyValueRow("Toplam Kontenjan", listing.totalCount)
                InfoKeyValueRow(
                    "Görev Yerleri / İller",
                    listing.locations.ifBlank { provinces.joinToString(", ") },
                )
            }
        }

        // 5. KPSS, Eğitim, Yaş ve Başvuru Yöntemi
        item {
            DetailSectionCard(title = "Başvuru Şartları") {
                InfoKeyValueRow(
                    "Eğitim Şartı",
                    listing.educationReq.ifBlank { eduLevels.joinToString(", ") },
                )
                val kpssSummary = buildString {
                    if (listing.kpssType.isNotBlank()) append(listing.kpssType)
                    if (kpssCodes.isNotEmpty()) {
                        if (isNotEmpty()) append(" · ")
                        append(kpssCodes.joinToString(", ") { ListingFormatters.kpssTypeLabel(it) })
                    }
                    if (listing.kpssRequired.equals("no", ignoreCase = true) && isEmpty()) {
                        append("KPSS Şartsız")
                    }
                }
                InfoKeyValueRow("KPSS Puan Türü & Şartı", kpssSummary)
                InfoKeyValueRow(
                    "Taban Puan",
                    listing.minScore.ifBlank {
                        listing.minScoreNumeric?.toString()?.removeSuffix(".0")
                            ?: "Taban puan belirtilmedi"
                    },
                )
                InfoKeyValueRow("Yaş Şartı", listing.ageReq)
                InfoKeyValueRow("Başvuru Yöntemi", listing.applicationMethod)
            }
        }

        // 6. Alt Kadro & İl Kontenjan Listesi (positions[])
        if (positions.isNotEmpty()) {
            item {
                DetailSectionCard(title = "Alt Kadro ve Kontenjan Dağılımı (${positions.size})") {
                    positions.forEachIndexed { index, item ->
                        if (index > 0) {
                            HorizontalDivider(modifier = Modifier.padding(vertical = 4.dp))
                        }
                        Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                            Text(
                                text = item.title,
                                style = MaterialTheme.typography.titleSmall,
                                color = MaterialTheme.colorScheme.onSurface,
                            )
                            val metaLine = listOfNotNull(
                                item.location.takeIf { it.isNotBlank() },
                                item.count.takeIf { it.isNotBlank() }?.let { "Kontenjan: $it" },
                                item.kpssType.takeIf { it.isNotBlank() },
                                item.minScore.takeIf { it.isNotBlank() }?.let { "Taban: $it" },
                            ).joinToString(" · ")
                            if (metaLine.isNotBlank()) {
                                Text(
                                    text = metaLine,
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.primary,
                                )
                            }
                            if (item.notes.isNotBlank()) {
                                Text(
                                    text = item.notes,
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                )
                            }
                        }
                    }
                }
            }
        }

        // 7. Resmî Doğrulama Notu & Kaynak Bilgisi
        item {
            DetailSectionCard(title = "Resmî Kaynak Doğrulaması") {
                InfoKeyValueRow(
                    "Doğrulama Durumu",
                    if (listing.verified) "Resmî kaynak bağlantısı doğrulandı" else "Manuel kontrol önerilir",
                )
                InfoKeyValueRow(
                    "Kaynak / Keşif",
                    listOf(listing.source, listing.discoveredVia)
                        .filter { it.isNotBlank() }
                        .distinct()
                        .joinToString(" · "),
                )
                if (listing.verificationNote.isNotBlank()) {
                    InfoKeyValueRow("Resmî Doğrulama Notu", listing.verificationNote)
                }
                if (hasSafeOfficialUrl) {
                    InfoKeyValueRow("Resmî Kaynak Bağlantısı", listing.officialUrl)
                    TextButton(onClick = { onOpenUrl(listing.officialUrl) }) {
                        Text("Resmî Kaynağa Git")
                    }
                }
            }
        }

        // 8. Google Play Bağımsız Bilgilendirme Feragatnamesi
        item {
            DisclaimerCard(
                text = listing.disclaimer.ifBlank { OFFICIAL_DISCLAIMER_TEXT },
                extraNotice = listing.officialSourceNotice.takeIf { it.isNotBlank() },
            )
            Spacer(modifier = Modifier.height(16.dp))
        }
    }
}

@Composable
private fun DetailSectionCard(
    title: String,
    content: @Composable () -> Unit,
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Text(
                text = title,
                style = MaterialTheme.typography.titleMedium,
                color = MaterialTheme.colorScheme.primary,
            )
            content()
        }
    }
}

@Composable
private fun BookmarkNoteDialog(
    initialNote: String,
    isCurrentlyBookmarked: Boolean,
    onDismiss: () -> Unit,
    onSave: (String) -> Unit,
    onRemove: () -> Unit,
) {
    var note by remember(initialNote) { mutableStateOf(initialNote) }

    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(if (isCurrentlyBookmarked) "Favori Notunu Düzenle" else "Favoriye Ekle") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(
                    text = "İsterseniz bu ilan için kendinize kısa bir hatırlatma notu ekleyebilirsiniz (en fazla 500 karakter).",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                OutlinedTextField(
                    value = note,
                    onValueChange = { if (it.length <= 500) note = it },
                    label = { Text("Kişisel Not") },
                    placeholder = { Text("Örn: Evrakları 20 Aralık'a kadar hazırla") },
                    minLines = 2,
                    maxLines = 4,
                    modifier = Modifier.fillMaxWidth(),
                )
            }
        },
        confirmButton = {
            Button(onClick = { onSave(note) }) {
                Text("Kaydet")
            }
        },
        dismissButton = {
            Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                if (isCurrentlyBookmarked) {
                    TextButton(onClick = onRemove) {
                        Text("Favoriden Çıkar", color = MaterialTheme.colorScheme.error)
                    }
                }
                TextButton(onClick = onDismiss) {
                    Text("İptal")
                }
            }
        },
    )
}
