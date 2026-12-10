package com.kamufirsat.app.data.remote.dto

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class BookmarkCreateRequestDto(
    val note: String = "",
)

@Serializable
data class BookmarkUpdateRequestDto(
    val note: String,
)

@Serializable
data class BookmarkItemDto(
    val id: String,
    @SerialName("listing_id") val listingId: Int,
    val note: String = "",
    @SerialName("created_at") val createdAt: String,
    val listing: ListingSummaryDto,
)

@Serializable
data class BookmarkListResponseDto(
    val items: List<BookmarkItemDto> = emptyList(),
    val total: Int = 0,
    val page: Int = 1,
    val limit: Int = 20,
    val pages: Int = 0,
    @SerialName("has_next") val hasNext: Boolean = false,
)

@Serializable
data class BookmarkDeleteResponseDto(
    val message: String,
    @SerialName("listing_id") val listingId: Int,
)

@Serializable
data class UserPreferenceDto(
    val cities: List<String> = emptyList(),
    @SerialName("kpss_types") val kpssTypes: List<String> = listOf("P94", "NONE"),
    @SerialName("user_kpss_score") val userKpssScore: Double? = null,
    @SerialName("include_special_conditions") val includeSpecialConditions: Boolean = true,
    @SerialName("notify_new_listings") val notifyNewListings: Boolean = true,
    @SerialName("notify_deadline_3d") val notifyDeadline3d: Boolean = true,
    @SerialName("notify_deadline_1d") val notifyDeadline1d: Boolean = true,
    @SerialName("notify_cancellations") val notifyCancellations: Boolean = true,
    @SerialName("digest_hour") val digestHour: Int = 9,
    val timezone: String = "Europe/Istanbul",
    @SerialName("updated_at") val updatedAt: String? = null,
)

@Serializable
data class UserPreferenceUpdateRequestDto(
    val cities: List<String> = emptyList(),
    @SerialName("kpss_types") val kpssTypes: List<String> = listOf("P94", "NONE"),
    @SerialName("user_kpss_score") val userKpssScore: Double? = null,
    @SerialName("include_special_conditions") val includeSpecialConditions: Boolean = true,
    @SerialName("notify_new_listings") val notifyNewListings: Boolean = true,
    @SerialName("notify_deadline_3d") val notifyDeadline3d: Boolean = true,
    @SerialName("notify_deadline_1d") val notifyDeadline1d: Boolean = true,
    @SerialName("notify_cancellations") val notifyCancellations: Boolean = true,
    @SerialName("digest_hour") val digestHour: Int = 9,
    val timezone: String = "Europe/Istanbul",
)

@Serializable
data class DeviceRegisterRequestDto(
    @SerialName("device_install_id") val deviceInstallId: String,
    @SerialName("fcm_token") val fcmToken: String? = null,
    val platform: String = "android",
    @SerialName("app_version") val appVersion: String = "",
    @SerialName("os_version") val osVersion: String = "",
)

@Serializable
data class DeviceFcmTokenUpdateRequestDto(
    @SerialName("device_install_id") val deviceInstallId: String,
    @SerialName("fcm_token") val fcmToken: String,
)

@Serializable
data class DevicePublicDto(
    val id: String,
    @SerialName("device_install_id") val deviceInstallId: String,
    val platform: String = "android",
    @SerialName("app_version") val appVersion: String = "",
    @SerialName("os_version") val osVersion: String = "",
    @SerialName("is_active") val isActive: Boolean = true,
    @SerialName("has_fcm_token") val hasFcmToken: Boolean = false,
    @SerialName("fcm_token_preview") val fcmTokenPreview: String? = null,
    @SerialName("created_at") val createdAt: String,
    @SerialName("updated_at") val updatedAt: String,
    @SerialName("last_seen_at") val lastSeenAt: String,
)

@Serializable
data class DeviceListResponseDto(
    val items: List<DevicePublicDto> = emptyList(),
    val total: Int = 0,
)

@Serializable
data class DeviceDeleteResponseDto(
    @SerialName("deleted_devices") val deletedDevices: Int = 0,
    @SerialName("deleted_deliveries") val deletedDeliveries: Int = 0,
    @SerialName("account_preserved") val accountPreserved: Boolean = true,
    val message: String = "",
)

@Serializable
data class NotificationItemDto(
    val id: String,
    @SerialName("listing_id") val listingId: Int? = null,
    @SerialName("event_type") val eventType: String,
    val title: String = "",
    val body: String = "",
    val status: String = "",
    @SerialName("sent_at") val sentAt: String? = null,
    @SerialName("claimed_at") val claimedAt: String,
)

@Serializable
data class NotificationListResponseDto(
    val items: List<NotificationItemDto> = emptyList(),
    val total: Int = 0,
    val page: Int = 1,
    val limit: Int = 20,
    val pages: Int = 0,
    @SerialName("has_next") val hasNext: Boolean = false,
)
