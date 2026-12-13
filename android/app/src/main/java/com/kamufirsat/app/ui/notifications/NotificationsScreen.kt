package com.kamufirsat.app.ui.notifications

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
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.kamufirsat.app.core.util.ListingFormatters
import com.kamufirsat.app.data.local.entity.NotificationEntity
import com.kamufirsat.app.ui.components.AuthRequiredCard
import com.kamufirsat.app.ui.components.DisclaimerBanner
import com.kamufirsat.app.ui.components.EmptyStateCard
import com.kamufirsat.app.ui.components.OfflineCacheBanner
import com.kamufirsat.app.ui.components.StatusPill

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun NotificationsScreen(
    viewModel: NotificationsViewModel,
    onListingClick: (Int) -> Unit,
    onNavigateToAuth: () -> Unit,
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    Column(modifier = Modifier.fillMaxSize()) {
        TopAppBar(
            title = {
                Column {
                    Text("Bildirim Merkezi", style = MaterialTheme.typography.titleLarge)
                    Text(
                        text = "İlan ve son başvuru uyarı geçmişi",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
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
                    title = "Bildirim Geçmişinizi Görüntüleyin",
                    description = "KPSS puanınıza ve tercih ettiğiniz illere göre size gönderilen yeni ilan, son 3 gün ve son 1 gün uyarılarını görmek için giriş yapın.",
                    onLoginClick = onNavigateToAuth,
                )
                DisclaimerBanner()
            }
            return
        }

        if (state.isOfflineFallback) {
            OfflineCacheBanner(
                message = "Çevrimdışı mod — önbellekteki bildirim geçmişi gösteriliyor.",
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
                            title = "Henüz bildiriminiz yok",
                            description = state.errorMessage
                                ?: "Tercihlerinize uygun yeni kamu ilanları veya yaklaşan son başvuru tarihleri oluştuğunda bildirimleriniz burada listelenecektir.",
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
                    items(state.items, key = { it.id }) { item ->
                        NotificationCard(
                            notification = item,
                            onClick = {
                                item.listingId?.let { id -> onListingClick(id) }
                            },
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
}

@Composable
private fun NotificationCard(
    notification: NotificationEntity,
    onClick: () -> Unit,
) {
    val (eventLabel, containerColor, contentColor) = when (notification.eventType) {
        "new_listing" -> Triple(
            "Yeni İlan",
            MaterialTheme.colorScheme.primaryContainer,
            MaterialTheme.colorScheme.onPrimaryContainer,
        )
        "deadline_1d" -> Triple(
            "Son 1 Gün",
            MaterialTheme.colorScheme.errorContainer,
            MaterialTheme.colorScheme.onErrorContainer,
        )
        "deadline_3d" -> Triple(
            "Son 3 Gün",
            MaterialTheme.colorScheme.tertiaryContainer,
            MaterialTheme.colorScheme.onTertiaryContainer,
        )
        "cancelled" -> Triple(
            "İptal / Değişiklik",
            MaterialTheme.colorScheme.errorContainer,
            MaterialTheme.colorScheme.onErrorContainer,
        )
        "daily_digest" -> Triple(
            "Günlük Özet",
            MaterialTheme.colorScheme.secondaryContainer,
            MaterialTheme.colorScheme.onSecondaryContainer,
        )
        else -> Triple(
            notification.eventType,
            MaterialTheme.colorScheme.surfaceVariant,
            MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }

    Card(
        onClick = onClick,
        enabled = notification.listingId != null,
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
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                StatusPill(
                    text = eventLabel,
                    containerColor = containerColor,
                    contentColor = contentColor,
                )
                Text(
                    text = ListingFormatters.formatDateTimeTurkish(notification.sentAt ?: notification.claimedAt),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }

            Text(
                text = notification.title.ifBlank { "Kamu Fırsat Bildirimi" },
                style = MaterialTheme.typography.titleSmall,
                color = MaterialTheme.colorScheme.onSurface,
            )

            if (notification.body.isNotBlank()) {
                Text(
                    text = notification.body,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }

            if (notification.listingId != null) {
                Text(
                    text = "İlan detayını aç →",
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.primary,
                )
            }
        }
    }
}
