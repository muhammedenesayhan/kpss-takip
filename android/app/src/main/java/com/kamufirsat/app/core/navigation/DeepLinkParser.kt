package com.kamufirsat.app.core.navigation

import java.net.URI
import java.util.Locale

sealed interface DeepLinkTarget {
    data class ListingDetail(val listingId: Int) : DeepLinkTarget
    data object Home : DeepLinkTarget
}

/**
 * Saf Kotlin deep link doğrulayıcısı (`kamufirsat://`).
 *
 * İzinli hedefler:
 * - `kamufirsat://listing/{pozitif_tamsayi}` -> [DeepLinkTarget.ListingDetail]
 * - `kamufirsat://home` -> [DeepLinkTarget.Home]
 *
 * Geçersiz, negatif, sıfır, taşan veya yabancı şemalı URI'ler (`javascript:`, `http:`,
 * `file:`, `content:`, `kamufirsat://listing/abc` vb.) güvenle `null` döndürür.
 */
object DeepLinkParser {
    const val SCHEME = "kamufirsat"
    const val HOST_LISTING = "listing"
    const val HOST_HOME = "home"

    fun parse(rawUri: String?): DeepLinkTarget? {
        val candidate = rawUri?.trim().orEmpty()
        if (candidate.isEmpty()) return null
        if (candidate.any { it.isISOControl() || it.isWhitespace() }) return null

        val uri = try {
            URI(candidate)
        } catch (_: Exception) {
            return null
        }

        val scheme = uri.scheme?.lowercase(Locale.ROOT) ?: return null
        if (scheme != SCHEME) return null
        if (uri.userInfo != null) return null

        val host = uri.host?.lowercase(Locale.ROOT) ?: return null
        val path = uri.path.orEmpty()

        return when (host) {
            HOST_HOME -> {
                if (path.isEmpty() || path == "/") DeepLinkTarget.Home else null
            }
            HOST_LISTING -> {
                val trimmedPath = path.trim('/')
                if (trimmedPath.isEmpty() || trimmedPath.contains('/')) return null
                if (!trimmedPath.all { it.isDigit() }) return null
                val listingId = trimmedPath.toIntOrNull() ?: return null
                if (listingId <= 0) null else DeepLinkTarget.ListingDetail(listingId)
            }
            else -> null
        }
    }

    fun toUriString(target: DeepLinkTarget): String = when (target) {
        is DeepLinkTarget.ListingDetail -> "$SCHEME://$HOST_LISTING/${target.listingId}"
        DeepLinkTarget.Home -> "$SCHEME://$HOST_HOME"
    }
}
