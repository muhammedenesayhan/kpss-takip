package com.kamufirsat.app.data.remote.dto

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class UserPublicDto(
    val id: String,
    val email: String,
    @SerialName("full_name") val fullName: String,
    val role: String,
    @SerialName("kpss_score_type") val kpssScoreType: String? = null,
    @SerialName("kpss_score") val kpssScore: Double? = null,
    @SerialName("preferred_city") val preferredCity: String? = null,
    @SerialName("is_active") val isActive: Boolean = true,
    @SerialName("is_verified") val isVerified: Boolean = false,
    @SerialName("created_at") val createdAt: String,
    @SerialName("updated_at") val updatedAt: String,
    @SerialName("last_login_at") val lastLoginAt: String? = null,
)

@Serializable
data class RegisterRequestDto(
    val email: String,
    val password: String,
    @SerialName("full_name") val fullName: String,
    @SerialName("kpss_score_type") val kpssScoreType: String? = null,
    @SerialName("kpss_score") val kpssScore: Double? = null,
    @SerialName("preferred_city") val preferredCity: String? = null,
)

@Serializable
data class RegisterResponseDto(
    val message: String,
    val user: UserPublicDto,
)

@Serializable
data class LoginRequestDto(
    val email: String,
    val password: String,
)

@Serializable
data class LoginResponseDto(
    @SerialName("token_type") val tokenType: String = "Bearer",
    @SerialName("access_token") val accessToken: String,
    @SerialName("refresh_token") val refreshToken: String,
    @SerialName("access_token_expires_in") val accessTokenExpiresIn: Int,
    @SerialName("access_expires_at") val accessExpiresAt: String,
    @SerialName("refresh_expires_at") val refreshExpiresAt: String,
    val user: UserPublicDto,
)

@Serializable
data class RefreshTokenRequestDto(
    @SerialName("refresh_token") val refreshToken: String,
)

@Serializable
data class LogoutResponseDto(
    val message: String,
    @SerialName("revoked_sessions") val revokedSessions: Int = 0,
)

@Serializable
data class SessionItemDto(
    val id: String,
    @SerialName("created_at") val createdAt: String,
    @SerialName("last_used_at") val lastUsedAt: String? = null,
    @SerialName("expires_at") val expiresAt: String,
    @SerialName("user_agent") val userAgent: String? = null,
    @SerialName("ip_address") val ipAddress: String? = null,
    @SerialName("is_current") val isCurrent: Boolean = false,
)

@Serializable
data class SessionListResponseDto(
    val sessions: List<SessionItemDto> = emptyList(),
    val total: Int = 0,
)

@Serializable
data class UserProfileUpdateRequestDto(
    @SerialName("full_name") val fullName: String? = null,
    @SerialName("kpss_score_type") val kpssScoreType: String? = null,
    @SerialName("kpss_score") val kpssScore: Double? = null,
    @SerialName("preferred_city") val preferredCity: String? = null,
)

@Serializable
data class PasswordChangeRequestDto(
    @SerialName("current_password") val currentPassword: String,
    @SerialName("new_password") val newPassword: String,
)

@Serializable
data class PasswordChangeResponseDto(
    val message: String,
    @SerialName("revoked_other_sessions") val revokedOtherSessions: Int = 0,
)

@Serializable
data class AccountDeleteRequestDto(
    @SerialName("current_password") val currentPassword: String,
)

@Serializable
data class AccountDeleteResponseDto(
    val deleted: Boolean = true,
    val message: String,
)

@Serializable
data class PasswordResetRequestDto(
    val email: String,
)

@Serializable
data class PasswordResetConfirmRequestDto(
    val token: String,
    @SerialName("new_password") val newPassword: String,
)

@Serializable
data class EmailVerificationConfirmRequestDto(
    val token: String,
)

@Serializable
data class AuthActionResponseDto(
    val message: String,
    @SerialName("already_verified") val alreadyVerified: Boolean? = null,
    @SerialName("revoked_sessions") val revokedSessions: Int? = null,
)
