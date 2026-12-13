package com.kamufirsat.app.ui.bookmarks

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.DeleteOutline
import androidx.compose.material.icons.outlined.EditNote
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.kamufirsat.app.core.util.ListingFormatters
import com.kamufirsat.app.ui.components.AuthRequiredCard
import com.kamufirsat.app.ui.components.CountdownBadge
import com.kamufirsat.app.ui.components.DisclaimerBanner
import com.kamufirsat.app.ui.components.EmptyStateCard
import com.kamufirsat.app.ui.components.OfflineCacheBanner

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun BookmarksScreen(
    viewModel: BookmarksViewModel,
    onListingClick: (Int) -> Unit,
    onNavigateToAuth: () -> Unit,
    onShowSnackbar: (String) -> Unit,
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()
    var editingItem by remember { mutableStateOf<BookmarkDisplayItem?>(null) }

    LaunchedEffect(Unit) {
        viewModel.events.collect { event ->
            when (event) {
                is BookmarksUiEvent.ShowMessage -> onShowSnackbar(event.message)
            }
        }
    }

    Column(modifier = Modifier.fillMaxSize()) {
        TopAppBar(
            title = {
                Column {
                    Text("Takip Ettiklerim", style = MaterialTheme.typography.titleLarge)
                    if (state.isLoggedIn) {
                        Text(
                            text = "${state.items.size} favori ilan",
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    }
                }
            },
        )

        if (!state.isLoggedIn) {
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                AuthRequiredCard(
                    title = "Favori İlanlarınızı Takip Edin",
                    description = "İlanları favorilerinize kaydetmek, kişisel not eklemek ve son başvuru tarihlerini tüm cihazlarınızda takip etmek için giriş yapın.",
                    onLoginClick = onNavigateToAuth,
                )
                DisclaimerBanner()
            }
            return
        }

        if (state.isOfflineFallback) {
            OfflineCacheBanner(
                message = "Çevrimdışı mod — önbellekteki favori ilanlarınız gösteriliyor.",
                onRetry = { viewModel.refresh() },
                modifier = Modifier.padding(horizontal = 16.dp, vertical = 4.dp),
            )
        }

        PullToRefreshBox(
            isRefreshing = state.isRefreshing,
            onRefresh = { viewModel.refresh() },
            modifier = Modifier.weight(1f),
        ) {
            if (state.items.isEmpty()) {
                LazyColumn(
                    modifier = Modifier.fillMaxSize(),
                    contentPadding = PaddingValues(16.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    item {
                        EmptyStateCard(
                            title = "Henüz favori ilanınız yok",
                            description = state.errorMessage
                                ?: "Keşfet ekranından ilgilendiğiniz kamu ilanlarını favoriye ekleyerek son başvuru tarihlerini burada takip edebilirsiniz.",
                            actionLabel = "Yenile",
                            onAction = { viewModel.refresh() },
                        )
                    }
                    item { DisclaimerBanner() }
                }
            } else {
                LazyColumn(
                    modifier = Modifier.fillMaxSize(),
                    contentPadding = PaddingValues(horizontal = 16.dp, vertical = 8.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    items(state.items, key = { it.bookmark.listingId }) { item ->
                        BookmarkCard(
                            item = item,
                            onClick = { onListingClick(item.bookmark.listingId) },
                            onEditNote = { editingItem = item },
                            onDelete = { viewModel.deleteBookmark(item.bookmark.listingId) },
                        )
                    }
                    item {
                        Spacer(modifier = Modifier.height(4.dp))
                        DisclaimerBanner()
                        Spacer(modifier = Modifier.height(12.dp))
                    }
                }
            }
        }
    }

    editingItem?.let { current ->
        var noteText by remember(current) { mutableStateOf(current.bookmark.note) }
        AlertDialog(
            onDismissRequest = { editingItem = null },
            title = { Text("Favori Notunu Düzenle") },
            text = {
                OutlinedTextField(
                    value = noteText,
                    onValueChange = { if (it.length <= 500) noteText = it },
                    label = { Text("Kişisel Not") },
                    minLines = 2,
                    maxLines = 4,
                    modifier = Modifier.fillMaxWidth(),
                )
            },
            confirmButton = {
                Button(
                    onClick = {
                        viewModel.updateNote(current.bookmark.listingId, noteText)
                        editingItem = null
                    },
                ) {
                    Text("Kaydet")
                }
            },
            dismissButton = {
                TextButton(onClick = { editingItem = null }) {
                    Text("İptal")
                }
            },
        )
    }
}

@Composable
private fun BookmarkCard(
    item: BookmarkDisplayItem,
    onClick: () -> Unit,
    onEditNote: () -> Unit,
    onDelete: () -> Unit,
) {
    val listing = item.listing
    val days = listing?.let { ListingFormatters.computeDaysRemaining(it.endDate, it.daysRemaining) }

    Card(
        onClick = onClick,
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        elevation = CardDefaults.cardElevation(defaultElevation = 1.dp),
    ) {
        Column(
            modifier = Modifier.padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Text(
                    text = listing?.institution?.ifBlank { "Kamu Kurumu" }
                        ?: "İlan #${item.bookmark.listingId}",
                    style = MaterialTheme.typography.labelLarge,
                    color = MaterialTheme.colorScheme.primary,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f),
                )
                Row {
                    IconButton(onClick = onEditNote) {
                        Icon(
                            imageVector = Icons.Outlined.EditNote,
                            contentDescription = "Not düzenle",
                            tint = MaterialTheme.colorScheme.primary,
                        )
                    }
                    IconButton(onClick = onDelete) {
                        Icon(
                            imageVector = Icons.Outlined.DeleteOutline,
                            contentDescription = "Favoriden sil",
                            tint = MaterialTheme.colorScheme.error,
                        )
                    }
                }
            }

            Text(
                text = listing?.title ?: "İlan detaylarını görmek için dokunun",
                style = MaterialTheme.typography.titleMedium,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
            )

            if (listing != null) {
                Row(
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    CountdownBadge(daysRemaining = days, status = listing.status)
                    if (listing.locations.isNotBlank()) {
                        Text(
                            text = listing.locations,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                            modifier = Modifier.weight(1f, fill = false),
                        )
                    }
                }
            }

            if (item.bookmark.note.isNotBlank()) {
                Card(
                    colors = CardDefaults.cardColors(
                        containerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.65f),
                    ),
                ) {
                    Text(
                        text = "Not: ${item.bookmark.note}",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurface,
                        modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
                    )
                }
            }
        }
    }
}
