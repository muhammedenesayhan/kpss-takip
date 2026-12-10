package com.kamufirsat.app.core.util

import com.kamufirsat.app.core.network.ApiError
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import java.time.Instant
import java.time.LocalDate
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.temporal.ChronoUnit
import java.util.Locale

object TurkeyProvinces {
    const val NATIONWIDE = "TÜRKİYE GENELİ"

    val ALL_81: List<String> = listOf(
        "Adana", "Adıyaman", "Afyonkarahisar", "Ağrı", "Aksaray", "Amasya", "Ankara", "Antalya",
        "Ardahan", "Artvin", "Aydın", "Balıkesir", "Bartın", "Batman", "Bayburt", "Bilecik",
        "Bingöl", "Bitlis", "Bolu", "Burdur", "Bursa", "Çanakkale", "Çankırı", "Çorum",
        "Denizli", "Diyarbakır", "Düzce", "Edirne", "Elazığ", "Erzincan", "Erzurum", "Eskişehir",
        "Gaziantep", "Giresun", "Gümüşhane", "Hakkâri", "Hatay", "Iğdır", "Isparta", "İstanbul",
        "İzmir", "Kahramanmaraş", "Karabük", "Karaman", "Kars", "Kastamonu", "Kayseri", "Kırıkkale",
        "Kırklareli", "Kırşehir", "Kilis", "Kocaeli", "Konya", "Kütahya", "Malatya", "Manisa",
        "Mardin", "Mersin", "Muğla", "Muş", "Nevşehir", "Niğde", "Ordu", "Osmaniye",
        "Rize", "Sakarya", "Samsun", "Siirt", "Sinop", "Sivas", "Şanlıurfa", "Şırnak",
        "Tekirdağ", "Tokat", "Trabzon", "Tunceli", "Uşak", "Van", "Yalova", "Yozgat", "Zonguldak",
    )

    val KPSS_TYPES: List<String> = listOf("P94", "P93", "P3", "NONE")
}

data class PasswordValidationResult(
    val hasMinLength: Boolean,
    val withinMaxLength: Boolean,
    val hasUppercase: Boolean,
    val hasLowercase: Boolean,
    val hasDigit: Boolean,
) {
    val isValid: Boolean
        get() = hasMinLength && withinMaxLength && hasUppercase && hasLowercase && hasDigit

    val errorMessage: String?
        get() = when {
            !hasMinLength -> "Parola en az 8 karakter olmalıdır."
            !withinMaxLength -> "Parola en fazla 128 karakter olabilir."
            !hasUppercase -> "Parola en az bir büyük harf (A-Z) içermelidir."
            !hasLowercase -> "Parola en az bir küçük harf (a-z) içermelidir."
            !hasDigit -> "Parola en az bir rakam (0-9) içermelidir."
            else -> null
        }
}

object PasswordValidator {
    fun validate(password: String): PasswordValidationResult = PasswordValidationResult(
        hasMinLength = password.length >= 8,
        withinMaxLength = password.length <= 128,
        hasUppercase = password.any { it.isUpperCase() },
        hasLowercase = password.any { it.isLowerCase() },
        hasDigit = password.any { it.isDigit() },
    )

    fun isValidEmail(email: String): Boolean {
        val trimmed = email.trim()
        if (trimmed.length < 5 || trimmed.contains(" ")) return false
        val at = trimmed.indexOf('@')
        if (at <= 0 || at != trimmed.lastIndexOf('@')) return false
        val domain = trimmed.substring(at + 1)
        val dot = domain.lastIndexOf('.')
        return dot > 0 && dot < domain.length - 1
    }
}

data class PositionBreakdownItem(
    val title: String,
    val count: String = "",
    val location: String = "",
    val kpssType: String = "",
    val minScore: String = "",
    val notes: String = "",
)

object ListingFormatters {
    private val turkishLocale = Locale("tr", "TR")
    private val istanbulZone = ZoneId.of("Europe/Istanbul")
    private val dateFormatter = DateTimeFormatter.ofPattern("dd.MM.yyyy", turkishLocale)
    private val dateTimeFormatter = DateTimeFormatter.ofPattern("dd.MM.yyyy HH:mm", turkishLocale)

    private val lenientJson = Json {
        ignoreUnknownKeys = true
        isLenient = true
    }

    fun turkishLower(value: String): String = value
        .replace("I", "ı")
        .replace("İ", "i")
        .lowercase(turkishLocale)

    fun parseStringList(rawJson: String?): List<String> {
        if (rawJson.isNullOrBlank()) return emptyList()
        return try {
            val element = lenientJson.parseToJsonElement(rawJson)
            if (element is JsonArray) {
                element.mapNotNull { item ->
                    (item as? JsonPrimitive)?.contentOrNull?.trim()?.takeIf { it.isNotEmpty() }
                }
            } else {
                emptyList()
            }
        } catch (_: Exception) {
            emptyList()
        }
    }

    fun parsePositions(positionsJson: String?): List<PositionBreakdownItem> {
        if (positionsJson.isNullOrBlank()) return emptyList()
        return try {
            val element = lenientJson.parseToJsonElement(positionsJson)
            if (element !is JsonArray) return emptyList()
            element.mapNotNull { entry ->
                when (entry) {
                    is JsonObject -> {
                        val title = entry.firstNonBlank(
                            "position", "title", "kadro", "unvan", "pozisyon", "name", "role",
                        )
                        val count = entry.firstNonBlank(
                            "count", "adet", "kontenjan", "quota", "sayi",
                        )
                        val location = entry.firstNonBlank(
                            "location", "city", "il", "province", "yer", "birim",
                        )
                        val kpss = entry.firstNonBlank(
                            "kpss_type", "kpss", "puan_turu", "score_type",
                        )
                        val minScore = entry.firstNonBlank(
                            "min_score", "taban_puan", "score",
                        )
                        val notes = entry.firstNonBlank(
                            "notes", "requirements", "special_conditions", "aciklama", "nitelik", "education",
                        )
                        if (title.isEmpty() && count.isEmpty() && location.isEmpty() && notes.isEmpty()) {
                            null
                        } else {
                            PositionBreakdownItem(
                                title = title.ifEmpty { "Kadro / Pozisyon" },
                                count = count,
                                location = location,
                                kpssType = kpss,
                                minScore = minScore,
                                notes = notes,
                            )
                        }
                    }
                    is JsonPrimitive -> {
                        entry.contentOrNull?.trim()?.takeIf { it.isNotEmpty() }?.let {
                            PositionBreakdownItem(title = it)
                        }
                    }
                    else -> null
                }
            }
        } catch (_: Exception) {
            emptyList()
        }
    }

    private fun JsonObject.firstNonBlank(vararg keys: String): String {
        for (key in keys) {
            val raw = (this[key] as? JsonPrimitive)?.contentOrNull?.trim()
            if (!raw.isNullOrEmpty() && raw != "null") return raw
        }
        return ""
    }

    fun parseLocalDate(isoDateOrDateTime: String?): LocalDate? {
        val raw = isoDateOrDateTime?.trim().orEmpty()
        if (raw.isEmpty()) return null
        return try {
            when {
                raw.length >= 10 -> LocalDate.parse(raw.substring(0, 10))
                else -> null
            }
        } catch (_: Exception) {
            null
        }
    }

    fun computeDaysRemaining(
        endDateIso: String?,
        fallbackDays: Int? = null,
        today: LocalDate = LocalDate.now(istanbulZone),
    ): Int? {
        val parsed = parseLocalDate(endDateIso) ?: return fallbackDays
        return ChronoUnit.DAYS.between(today, parsed).toInt()
    }

    fun formatCountdownLabel(daysRemaining: Int?, status: String = ""): String {
        val normalizedStatus = turkishLower(status.trim())
        return when {
            normalizedStatus.contains("iptal") -> "İptal edildi"
            normalizedStatus.contains("kaldır") -> "Yayından kaldırıldı"
            normalizedStatus.contains("doldu") -> "Süresi doldu"
            daysRemaining == null -> if (normalizedStatus.contains("başlamadı")) "Başvuru başlamadı" else "Tarih belirsiz"
            daysRemaining < 0 -> "Süresi doldu"
            daysRemaining == 0 -> "Son gün!"
            daysRemaining == 1 -> "Son 1 gün"
            daysRemaining <= 3 -> "Son $daysRemaining gün"
            else -> "$daysRemaining gün kaldı"
        }
    }

    fun formatDateTurkish(isoDateOrDateTime: String?): String {
        val date = parseLocalDate(isoDateOrDateTime) ?: return "Belirtilmedi"
        return date.format(dateFormatter)
    }

    fun formatDateTimeTurkish(isoDateTime: String?): String {
        val raw = isoDateTime?.trim().orEmpty()
        if (raw.isEmpty()) return "Belirtilmedi"
        return try {
            val zoned = try {
                OffsetDateTime.parse(raw).atZoneSameInstant(istanbulZone)
            } catch (_: Exception) {
                Instant.parse(raw).atZone(istanbulZone)
            }
            zoned.format(dateTimeFormatter)
        } catch (_: Exception) {
            formatDateTurkish(raw)
        }
    }

    fun kpssTypeLabel(code: String): String = when (code.uppercase(Locale.ROOT)) {
        "P94" -> "KPSS P94 (Ortaöğretim)"
        "P93" -> "KPSS P93 (Ön Lisans)"
        "P3" -> "KPSS P3 (Lisans)"
        "NONE" -> "KPSS Şartsız"
        else -> code
    }

    fun formatApiError(error: ApiError): String {
        if (error.isRateLimitedOrLocked) {
            val wait = error.retryAfterSeconds
            return if (wait != null && wait > 0L) {
                val base = error.message.ifBlank { "Çok fazla deneme yapıldı." }
                "$base ($wait saniye sonra tekrar deneyin.)"
            } else {
                error.message.ifBlank { "Çok fazla istek gönderildi. Lütfen kısa süre bekleyin." }
            }
        }
        return when (error.httpCode) {
            401 -> error.message.ifBlank { "E-posta veya parola hatalı." }
            403 -> error.message.ifBlank { "Bu işlem için yetkiniz bulunmuyor." }
            404 -> error.message.ifBlank { "İstenen kayıt bulunamadı." }
            409 -> error.message.ifBlank { "Bu e-posta adresi zaten kayıtlı." }
            422 -> error.message.ifBlank { "Girilen bilgileri kontrol ediniz." }
            503 -> "Sunucu şu anda geçici olarak yanıt veremiyor. Lütfen biraz sonra tekrar deneyin."
            else -> error.message.ifBlank { "İşlem sırasında hata oluştu (${error.httpCode})." }
        }
    }
}
