package com.kamufirsat.app.data.mapper

import com.kamufirsat.app.data.local.entity.BookmarkEntity
import com.kamufirsat.app.data.local.entity.ListingEntity
import com.kamufirsat.app.data.local.entity.NotificationEntity
import com.kamufirsat.app.data.local.entity.PreferenceEntity
import com.kamufirsat.app.data.remote.dto.BookmarkItemDto
import com.kamufirsat.app.data.remote.dto.ListingDetailDto
import com.kamufirsat.app.data.remote.dto.ListingSummaryDto
import com.kamufirsat.app.data.remote.dto.NotificationItemDto
import com.kamufirsat.app.data.remote.dto.UserPreferenceDto
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json

object EntityMappers {

    fun ListingSummaryDto.toEntity(
        json: Json,
        existing: ListingEntity? = null,
        cachedAtMillis: Long = System.currentTimeMillis(),
    ): ListingEntity = ListingEntity(
        id = id,
        uid = uid,
        source = source,
        institution = institution,
        title = title,
        positionSummary = positionSummary,
        totalCount = totalCount,
        locations = locations,
        provincesJson = json.encodeToString(provinces),
        kpssType = kpssType,
        kpssCodesJson = json.encodeToString(kpssCodes),
        educationLevelsJson = json.encodeToString(educationLevels),
        minScore = minScore,
        minScoreNumeric = minScoreNumeric,
        kpssRequired = kpssRequired,
        hasSpecialConditions = hasSpecialConditions,
        status = status,
        eligibility = eligibility,
        eligibilityLabel = eligibilityLabel,
        verified = verified,
        publishedDate = publishedDate,
        startDate = startDate,
        endDate = endDate,
        daysRemaining = daysRemaining,
        officialUrl = officialUrl,
        applyUrl = applyUrl,
        updatedAt = updatedAt,
        isBookmarked = isBookmarked,
        cachedAt = cachedAtMillis,
        // Daha once detay cekildiyse ozet guncellemesinde detay alanlarini koru
        educationReq = existing?.educationReq ?: "",
        ageReq = existing?.ageReq ?: "",
        specialConditions = existing?.specialConditions ?: "",
        applicationMethod = existing?.applicationMethod ?: "",
        discoveredVia = existing?.discoveredVia ?: "",
        eligibilityReasons = existing?.eligibilityReasons ?: "",
        verificationNote = existing?.verificationNote ?: "",
        positionsJson = existing?.positionsJson ?: "[]",
        firstSeenAt = existing?.firstSeenAt,
        lastSeenAt = existing?.lastSeenAt,
        rawText = existing?.rawText,
        disclaimer = existing?.disclaimer ?: "",
        officialSourceNotice = existing?.officialSourceNotice ?: "",
    )

    fun ListingDetailDto.toEntity(
        json: Json,
        cachedAtMillis: Long = System.currentTimeMillis(),
    ): ListingEntity = ListingEntity(
        id = id,
        uid = uid,
        source = source,
        institution = institution,
        title = title,
        positionSummary = positionSummary,
        totalCount = totalCount,
        locations = locations,
        provincesJson = json.encodeToString(provinces),
        kpssType = kpssType,
        kpssCodesJson = json.encodeToString(kpssCodes),
        educationLevelsJson = json.encodeToString(educationLevels),
        minScore = minScore,
        minScoreNumeric = minScoreNumeric,
        kpssRequired = kpssRequired,
        hasSpecialConditions = hasSpecialConditions,
        status = status,
        eligibility = eligibility,
        eligibilityLabel = eligibilityLabel,
        verified = verified,
        publishedDate = publishedDate,
        startDate = startDate,
        endDate = endDate,
        daysRemaining = daysRemaining,
        officialUrl = officialUrl,
        applyUrl = applyUrl,
        updatedAt = updatedAt,
        isBookmarked = isBookmarked,
        cachedAt = cachedAtMillis,
        educationReq = educationReq,
        ageReq = ageReq,
        specialConditions = specialConditions,
        applicationMethod = applicationMethod,
        discoveredVia = discoveredVia,
        eligibilityReasons = eligibilityReasons,
        verificationNote = verificationNote,
        positionsJson = json.encodeToString(positions),
        firstSeenAt = firstSeenAt,
        lastSeenAt = lastSeenAt,
        rawText = rawText,
        disclaimer = disclaimer,
        officialSourceNotice = officialSourceNotice,
    )

    fun BookmarkItemDto.toEntity(): BookmarkEntity = BookmarkEntity(
        listingId = listingId,
        remoteId = id,
        note = note,
        createdAt = createdAt,
        syncState = BookmarkEntity.SYNC_STATE_SYNCED,
    )

    fun UserPreferenceDto.toEntity(json: Json): PreferenceEntity = PreferenceEntity(
        id = PreferenceEntity.SINGLETON_ID,
        citiesJson = json.encodeToString(cities),
        kpssTypesJson = json.encodeToString(kpssTypes),
        userKpssScore = userKpssScore,
        includeSpecialConditions = includeSpecialConditions,
        notifyNewListings = notifyNewListings,
        notifyDeadline3d = notifyDeadline3d,
        notifyDeadline1d = notifyDeadline1d,
        notifyCancellations = notifyCancellations,
        digestHour = digestHour,
        timezone = timezone,
        updatedAt = updatedAt,
    )

    fun NotificationItemDto.toEntity(): NotificationEntity = NotificationEntity(
        id = id,
        listingId = listingId,
        eventType = eventType,
        title = title,
        body = body,
        status = status,
        sentAt = sentAt,
        claimedAt = claimedAt,
    )
}
