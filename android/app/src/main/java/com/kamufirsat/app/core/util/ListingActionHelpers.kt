package com.kamufirsat.app.core.util

import android.content.Context
import android.content.Intent
import android.provider.CalendarContract
import com.kamufirsat.app.data.local.entity.ListingEntity
import java.time.ZoneOffset

/**
 * Kullanıcıların hatalı/güncelliğini yitirmiş ilan bildiriminde seçebileceği nedenler.
 */
enum class ListingReportReason(
    val apiValue: String,
    val label: String,
) {
    BROKEN_LINK("broken_link", "Kırık veya açılmayan bağlantı"),
    WRONG_DEADLINE("wrong_deadline", "Yanlış son başvuru tarihi"),
    WRONG_KPSS("wrong_kpss", "Yanlış KPSS / eğitim bilgisi"),
    CANCELLED("cancelled", "İlan iptal olmuş"),
    OTHER("other", "Diğer"),
    ;

    companion object {
        fun fromApiValue(apiValue: String?): ListingReportReason? =
            entries.firstOrNull { it.apiValue.equals(apiValue?.trim(), ignoreCase = true) }
    }
}

/**
 * İlan paylaşımı ve takvim hatırlatıcısı gibi yardımcı kullanıcı eylemleri.
 */
object ListingActionHelpers {
    private const val ONE_DAY_MILLIS = 86_400_000L

    /**
     * İlan için kurum, başlık, konum, KPSS özeti, son başvuru tarihi ve doğrulanmış
     * resmî bağlantıyı içeren okunaklı Türkçe paylaşım metni üretir.
     */
    fun buildShareText(listing: ListingEntity): String {
        val institution = listing.institution.trim().ifEmpty { "Kamu Kurumu" }
        val title = listing.title.trim()
        val locationText = resolveLocationSummary(listing)
        val kpssSummary = resolveKpssSummary(listing)
        val deadlineDate = ListingFormatters.parseLocalDate(listing.endDate)
        val formattedDeadline = if (deadlineDate != null) {
            ListingFormatters.formatDateTurkish(listing.endDate)
        } else {
            null
        }
        val safeUrl = SafeUrlOpener.validateHttpUrl(listing.officialUrl)

        return buildString {
            append(institution)
            if (title.isNotEmpty()) {
                append("\n")
                append(title)
            }
            if (locationText.isNotEmpty()) {
                append("\nKonum: ")
                append(locationText)
            }
            if (kpssSummary.isNotEmpty()) {
                append("\nKPSS: ")
                append(kpssSummary)
            }
            if (!formattedDeadline.isNullOrBlank()) {
                append("\nSon Başvuru: ")
                append(formattedDeadline)
            }
            if (safeUrl != null) {
                append("\n\nResmî İlan: ")
                append(safeUrl)
            }
            append("\n\n(Kamu Fırsat — Bağımsız Kamu İlanı Takip Uygulaması)")
        }
    }

    /**
     * Geçerli bir ISO son başvuru tarihini UTC gün başlangıcı (00:00:00Z) epoch milisaniyesine çevirir.
     * Boş veya geçersiz tarihlerde `null` döner. Android framework bağımlılığı olmadan JVM'de test edilebilir.
     */
    fun parseDeadlineEpochMillis(endDateIso: String?): Long? {
        val localDate = ListingFormatters.parseLocalDate(endDateIso) ?: return null
        return localDate.atStartOfDay(ZoneOffset.UTC).toInstant().toEpochMilli()
    }

    /**
     * İlanın son başvuru günü için tam günlük Android Takvim etkinliği ekleme [Intent]'i oluşturur.
     * Geçerli bir son başvuru tarihi yoksa `null` döner.
     */
    fun createCalendarIntent(listing: ListingEntity): Intent? {
        val startMillis = parseDeadlineEpochMillis(listing.endDate) ?: return null
        val institution = listing.institution.trim().ifEmpty { "Kamu Kurumu" }
        val safeUrl = SafeUrlOpener.validateHttpUrl(listing.officialUrl)
        val description = buildString {
            append(listing.title.trim())
            if (safeUrl != null) {
                if (isNotEmpty()) append("\n")
                append(safeUrl)
            }
        }
        return Intent(Intent.ACTION_INSERT).apply {
            data = CalendarContract.Events.CONTENT_URI
            putExtra(CalendarContract.EXTRA_EVENT_ALL_DAY, true)
            putExtra(CalendarContract.EXTRA_EVENT_BEGIN_TIME, startMillis)
            putExtra(CalendarContract.EXTRA_EVENT_END_TIME, startMillis + ONE_DAY_MILLIS)
            putExtra(CalendarContract.Events.TITLE, "Son Başvuru: $institution")
            putExtra(CalendarContract.Events.DESCRIPTION, description)
        }
    }

    /**
     * [buildShareText] kullanarak standart Android paylaşım ekranını açar.
     */
    fun shareListing(context: Context, listing: ListingEntity): Boolean {
        val institution = listing.institution.trim().ifEmpty { "Kamu Kurumu" }
        val shareText = buildShareText(listing)
        val intent = Intent(Intent.ACTION_SEND).apply {
            type = "text/plain"
            putExtra(Intent.EXTRA_SUBJECT, "$institution - ${listing.title.trim()}")
            putExtra(Intent.EXTRA_TEXT, shareText)
        }
        val chooser = Intent.createChooser(intent, "İlanı Paylaş")
        return try {
            context.startActivity(chooser)
            true
        } catch (_: Exception) {
            false
        }
    }

    private fun resolveLocationSummary(listing: ListingEntity): String {
        val direct = listing.locations.trim()
        if (direct.isNotEmpty()) return direct
        val provinces = ListingFormatters.parseStringList(listing.provincesJson)
        return when {
            provinces.isEmpty() -> ""
            provinces.size <= 3 -> provinces.joinToString(", ")
            else -> "${provinces.take(3).joinToString(", ")} +${provinces.size - 3} il"
        }
    }

    private fun resolveKpssSummary(listing: ListingEntity): String {
        val kpssCodes = ListingFormatters.parseStringList(listing.kpssCodesJson)
        val codePart = when {
            kpssCodes.isNotEmpty() -> kpssCodes.joinToString(" / ") { code ->
                if (code.equals("NONE", ignoreCase = true)) "KPSS Şartsız" else code
            }
            listing.kpssType.isNotBlank() -> listing.kpssType.trim()
            listing.kpssRequired.equals("no", ignoreCase = true) -> "KPSS Şartsız"
            else -> ""
        }
        val scorePart = when {
            listing.minScore.isNotBlank() -> listing.minScore.trim()
            listing.minScoreNumeric != null -> "${listing.minScoreNumeric.toString().removeSuffix(".0")}+"
            else -> ""
        }
        return when {
            codePart.isNotEmpty() && scorePart.isNotEmpty() -> "$codePart · Taban $scorePart"
            codePart.isNotEmpty() -> codePart
            scorePart.isNotEmpty() -> "Taban $scorePart"
            else -> ""
        }
    }
}
