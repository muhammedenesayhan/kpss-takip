package com.kamufirsat.app.core.util

import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.net.Uri
import androidx.browser.customtabs.CustomTabsIntent
import java.net.URI
import java.util.Locale

/**
 * Güvenli harici URL açıcı (Chrome Custom Tabs).
 *
 * GÜVENLİK:
 * - Yalnızca `http://` ve `https://` şemalı, geçerli ana bilgisayar (host) içeren adreslere izin verir.
 * - `javascript:`, `file:`, `content:`, `data:`, `intent:`, `tel:`, boş veya bozuk URL'leri kesinlikle reddeder.
 */
object SafeUrlOpener {
    private val ALLOWED_SCHEMES = setOf("http", "https")

    fun validateHttpUrl(rawUrl: String?): String? {
        val candidate = rawUrl?.trim().orEmpty()
        if (candidate.isEmpty()) return null
        if (candidate.any { it.isISOControl() || it.isWhitespace() }) return null

        val parsed = try {
            URI(candidate)
        } catch (_: Exception) {
            return null
        }

        val scheme = parsed.scheme?.lowercase(Locale.ROOT) ?: return null
        if (scheme !in ALLOWED_SCHEMES) return null

        val host = parsed.host?.trim().orEmpty()
        if (host.isEmpty() || host.contains("..")) return null

        return parsed.toASCIIString()
    }

    fun isSafeHttpUrl(rawUrl: String?): Boolean = validateHttpUrl(rawUrl) != null

    fun openInCustomTab(context: Context, rawUrl: String?): Boolean {
        val safeUrl = validateHttpUrl(rawUrl) ?: return false
        val uri = Uri.parse(safeUrl)
        return try {
            val customTabsIntent = CustomTabsIntent.Builder()
                .setShowTitle(true)
                .build()
            customTabsIntent.launchUrl(context, uri)
            true
        } catch (_: Exception) {
            try {
                val fallbackIntent = Intent(Intent.ACTION_VIEW, uri).apply {
                    addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                }
                context.startActivity(fallbackIntent)
                true
            } catch (_: ActivityNotFoundException) {
                false
            } catch (_: Exception) {
                false
            }
        }
    }

    fun shareListing(
        context: Context,
        title: String,
        institution: String,
        officialUrl: String,
    ) {
        val safeUrl = validateHttpUrl(officialUrl).orEmpty()
        val shareText = buildString {
            append(institution)
            append("\n")
            append(title)
            if (safeUrl.isNotEmpty()) {
                append("\n\nResmî İlan: ")
                append(safeUrl)
            }
            append("\n\n(Kamu Fırsat — Bağımsız Kamu İlanı Takip Uygulaması)")
        }
        val intent = Intent(Intent.ACTION_SEND).apply {
            type = "text/plain"
            putExtra(Intent.EXTRA_SUBJECT, "$institution - $title")
            putExtra(Intent.EXTRA_TEXT, shareText)
        }
        val chooser = Intent.createChooser(intent, "İlanı Paylaş")
        try {
            context.startActivity(chooser)
        } catch (_: Exception) {
            // Paylaşım uygulaması bulunamazsa sessizce çık
        }
    }
}
