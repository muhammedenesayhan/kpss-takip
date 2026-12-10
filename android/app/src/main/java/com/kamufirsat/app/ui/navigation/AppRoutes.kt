package com.kamufirsat.app.ui.navigation

import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.BookmarkBorder
import androidx.compose.material.icons.outlined.Explore
import androidx.compose.material.icons.outlined.Notifications
import androidx.compose.material.icons.outlined.Settings
import androidx.compose.ui.graphics.vector.ImageVector

object AppRoutes {
    const val DISCOVER = "discover"
    const val BOOKMARKS = "bookmarks"
    const val NOTIFICATIONS = "notifications"
    const val SETTINGS = "settings"
    const val AUTH = "auth"
    const val LISTING_DETAIL_PATTERN = "listing/{listingId}"

    fun listingDetail(listingId: Int): String = "listing/$listingId"
}

enum class BottomNavTab(
    val route: String,
    val label: String,
    val icon: ImageVector,
) {
    DISCOVER(AppRoutes.DISCOVER, "Keşfet", Icons.Outlined.Explore),
    BOOKMARKS(AppRoutes.BOOKMARKS, "Favoriler", Icons.Outlined.BookmarkBorder),
    NOTIFICATIONS(AppRoutes.NOTIFICATIONS, "Bildirimler", Icons.Outlined.Notifications),
    SETTINGS(AppRoutes.SETTINGS, "Ayarlar", Icons.Outlined.Settings),
}
