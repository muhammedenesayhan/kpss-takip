package com.kamufirsat.app.core.util

import com.kamufirsat.app.data.local.entity.ListingEntity
import com.kamufirsat.app.data.repository.ListingQueryParams
import java.time.Instant
import java.time.LocalDate
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.temporal.ChronoUnit

/**
 * Çevrimdışı (Room önbelleği) modunda backend `/api/v1/listings` filtreleriyle
 * tutarlı yerel ilan filtreleme ve sıralama motoru.
 */
object ListingLocalFilter {
    private val istanbulZone = ZoneId.of("Europe/Istanbul")

    private val PAST_STATUSES = setOf(
        "süresi doldu",
        "iptal edildi",
        "yayından kaldırıldı",
    )

    private val ACTIVE_STATUSES = setOf(
        "aktif",
        "başvuru başlamadı",
        "belirsiz",
        "",
    )

    fun apply(
        items: List<ListingEntity>,
        params: ListingQueryParams,
        today: LocalDate = LocalDate.now(istanbulZone),
        nowUtc: Instant = Instant.now(),
    ): List<ListingEntity> {
        val filtered = items.filter { item ->
            matchesTab(item, params.tab, today, nowUtc) &&
                matchesCity(item, params.city, params.includeNationwide) &&
                matchesInstitution(item, params.institution) &&
                matchesKpssType(item, params.kpssType) &&
                matchesMaxMinScore(item, params.maxMinScore) &&
                matchesSpecial(item, params.includeSpecial) &&
                matchesQuery(item, params.query)
        }

        return when (params.sort) {
            "newest" -> filtered.sortedWith(
                compareByDescending<ListingEntity> { it.firstSeenAt ?: it.updatedAt ?: "" }
                    .thenByDescending { it.id },
            )
            "updated_desc" -> filtered.sortedWith(
                compareByDescending<ListingEntity> { it.updatedAt ?: it.lastSeenAt ?: "" }
                    .thenByDescending { it.id },
            )
            else -> filtered.sortedWith(
                compareBy<ListingEntity> { it.endDate.isNullOrBlank() }
                    .thenBy { it.endDate ?: "9999-12-31" }
                    .thenByDescending { it.id },
            )
        }
    }

    private fun matchesTab(
        item: ListingEntity,
        tab: String,
        today: LocalDate,
        nowUtc: Instant,
    ): Boolean {
        val statusLower = ListingFormatters.turkishLower(item.status.trim())
        val days = ListingFormatters.computeDaysRemaining(item.endDate, item.daysRemaining, today)
        val isPast = statusLower in PAST_STATUSES || (days != null && days < 0)
        val isActive = !isPast && statusLower in ACTIVE_STATUSES

        return when (tab) {
            "active" -> isActive
            "new" -> {
                if (!isActive) return false
                val seen = parseInstantOrNull(item.firstSeenAt ?: item.updatedAt)
                if (seen == null) true else ChronoUnit.HOURS.between(seen, nowUtc) <= 48L
            }
            "approaching" -> isActive && days != null && days in 0..3
            "urgent" -> isActive && days != null && days in 0..1
            "nokpss" -> {
                val codes = ListingFormatters.parseStringList(item.kpssCodesJson)
                isActive && (codes.any { it.equals("NONE", ignoreCase = true) } || item.kpssRequired.equals("no", ignoreCase = true))
            }
            "attention" -> isActive && (item.hasSpecialConditions || item.eligibility == "attention")
            "past" -> isPast
            "all" -> true
            else -> isActive
        }
    }

    private fun matchesCity(
        item: ListingEntity,
        city: String?,
        includeNationwide: Boolean,
    ): Boolean {
        val wanted = city?.trim().orEmpty()
        if (wanted.isEmpty()) return true
        val wantedLower = ListingFormatters.turkishLower(wanted)
        val provinces = ListingFormatters.parseStringList(item.provincesJson)
        val provincesLower = provinces.map { ListingFormatters.turkishLower(it) }
        val locLower = ListingFormatters.turkishLower(item.locations)

        val directMatch = provincesLower.any { it == wantedLower } || locLower.contains(wantedLower)
        if (directMatch) return true

        if (includeNationwide) {
            val nationwideLower = ListingFormatters.turkishLower(TurkeyProvinces.NATIONWIDE)
            if (provincesLower.any { it == nationwideLower } || locLower.contains(nationwideLower)) {
                return true
            }
        }
        return false
    }

    private fun matchesInstitution(item: ListingEntity, institution: String?): Boolean {
        val wanted = institution?.trim().orEmpty()
        if (wanted.isEmpty()) return true
        return ListingFormatters.turkishLower(item.institution)
            .contains(ListingFormatters.turkishLower(wanted))
    }

    private fun matchesKpssType(item: ListingEntity, kpssType: String?): Boolean {
        val wanted = kpssType?.trim().orEmpty()
        if (wanted.isEmpty()) return true
        val codes = ListingFormatters.parseStringList(item.kpssCodesJson)
        if (codes.any { it.equals(wanted, ignoreCase = true) }) return true
        if (wanted.equals("NONE", ignoreCase = true) && item.kpssRequired.equals("no", ignoreCase = true)) {
            return true
        }
        return item.kpssType.contains(wanted, ignoreCase = true)
    }

    private fun matchesMaxMinScore(item: ListingEntity, maxMinScore: Double?): Boolean {
        if (maxMinScore == null) return true
        val requiredScore = item.minScoreNumeric ?: return true
        return requiredScore <= maxMinScore
    }

    private fun matchesSpecial(item: ListingEntity, includeSpecial: Boolean): Boolean {
        if (includeSpecial) return true
        return !item.hasSpecialConditions
    }

    private fun matchesQuery(item: ListingEntity, query: String?): Boolean {
        val wanted = query?.trim().orEmpty()
        if (wanted.isEmpty()) return true
        val needle = ListingFormatters.turkishLower(wanted)
        return ListingFormatters.turkishLower(item.title).contains(needle) ||
            ListingFormatters.turkishLower(item.institution).contains(needle) ||
            ListingFormatters.turkishLower(item.positionSummary).contains(needle) ||
            ListingFormatters.turkishLower(item.locations).contains(needle)
    }

    private fun parseInstantOrNull(raw: String?): Instant? {
        if (raw.isNullOrBlank()) return null
        return try {
            OffsetDateTime.parse(raw).toInstant()
        } catch (_: Exception) {
            try {
                Instant.parse(raw)
            } catch (_: Exception) {
                null
            }
        }
    }
}
