package com.kamufirsat.app.data.remote.api

import com.kamufirsat.app.data.remote.dto.AccountDeleteRequestDto
import com.kamufirsat.app.data.remote.dto.AccountDeleteResponseDto
import com.kamufirsat.app.data.remote.dto.AuthActionResponseDto
import com.kamufirsat.app.data.remote.dto.BookmarkCreateRequestDto
import com.kamufirsat.app.data.remote.dto.BookmarkDeleteResponseDto
import com.kamufirsat.app.data.remote.dto.BookmarkItemDto
import com.kamufirsat.app.data.remote.dto.BookmarkListResponseDto
import com.kamufirsat.app.data.remote.dto.BookmarkUpdateRequestDto
import com.kamufirsat.app.data.remote.dto.CentralPlacementOverviewDto
import com.kamufirsat.app.data.remote.dto.DeviceDeleteResponseDto
import com.kamufirsat.app.data.remote.dto.DeviceFcmTokenUpdateRequestDto
import com.kamufirsat.app.data.remote.dto.DeviceListResponseDto
import com.kamufirsat.app.data.remote.dto.DevicePublicDto
import com.kamufirsat.app.data.remote.dto.DeviceRegisterRequestDto
import com.kamufirsat.app.data.remote.dto.EmailVerificationConfirmRequestDto
import com.kamufirsat.app.data.remote.dto.InstitutionDetailResponseDto
import com.kamufirsat.app.data.remote.dto.InstitutionListResponseDto
import com.kamufirsat.app.data.remote.dto.ListingDetailDto
import com.kamufirsat.app.data.remote.dto.ListingListResponseDto
import com.kamufirsat.app.data.remote.dto.ListingReportCreateRequestDto
import com.kamufirsat.app.data.remote.dto.ListingReportResponseDto
import com.kamufirsat.app.data.remote.dto.LoginRequestDto
import com.kamufirsat.app.data.remote.dto.LoginResponseDto
import com.kamufirsat.app.data.remote.dto.LogoutResponseDto
import com.kamufirsat.app.data.remote.dto.MetaResponseDto
import com.kamufirsat.app.data.remote.dto.NotificationListResponseDto
import com.kamufirsat.app.data.remote.dto.PasswordChangeRequestDto
import com.kamufirsat.app.data.remote.dto.PasswordChangeResponseDto
import com.kamufirsat.app.data.remote.dto.PasswordResetConfirmRequestDto
import com.kamufirsat.app.data.remote.dto.PasswordResetRequestDto
import com.kamufirsat.app.data.remote.dto.RefreshTokenRequestDto
import com.kamufirsat.app.data.remote.dto.RegisterRequestDto
import com.kamufirsat.app.data.remote.dto.RegisterResponseDto
import com.kamufirsat.app.data.remote.dto.SessionListResponseDto
import com.kamufirsat.app.data.remote.dto.UserPreferenceDto
import com.kamufirsat.app.data.remote.dto.UserPreferenceUpdateRequestDto
import com.kamufirsat.app.data.remote.dto.UserProfileUpdateRequestDto
import com.kamufirsat.app.data.remote.dto.UserPublicDto
import retrofit2.Call
import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.DELETE
import retrofit2.http.GET
import retrofit2.http.HTTP
import retrofit2.http.PATCH
import retrofit2.http.POST
import retrofit2.http.PUT
import retrofit2.http.Path
import retrofit2.http.Query

interface AuthApi {
    @POST("api/v1/auth/register")
    suspend fun register(@Body request: RegisterRequestDto): Response<RegisterResponseDto>

    @POST("api/v1/auth/login")
    suspend fun login(@Body request: LoginRequestDto): Response<LoginResponseDto>

    @POST("api/v1/auth/refresh")
    suspend fun refresh(@Body request: RefreshTokenRequestDto): Response<LoginResponseDto>

    /** TokenAuthenticator içinde auth'suz ayrı istemciden senkron çağrı için. */
    @POST("api/v1/auth/refresh")
    fun refreshSync(@Body request: RefreshTokenRequestDto): Call<LoginResponseDto>

    @POST("api/v1/auth/logout")
    suspend fun logout(): Response<LogoutResponseDto>

    @POST("api/v1/auth/logout-all")
    suspend fun logoutAll(): Response<LogoutResponseDto>

    @GET("api/v1/auth/sessions")
    suspend fun getSessions(): Response<SessionListResponseDto>

    @DELETE("api/v1/auth/sessions/{session_id}")
    suspend fun revokeSession(@Path("session_id") sessionId: String): Response<LogoutResponseDto>

    @POST("api/v1/auth/password-reset/request")
    suspend fun requestPasswordReset(@Body request: PasswordResetRequestDto): Response<AuthActionResponseDto>

    @POST("api/v1/auth/password-reset/confirm")
    suspend fun confirmPasswordReset(@Body request: PasswordResetConfirmRequestDto): Response<AuthActionResponseDto>

    @POST("api/v1/auth/email-verification/request")
    suspend fun requestEmailVerification(): Response<AuthActionResponseDto>

    @POST("api/v1/auth/email-verification/confirm")
    suspend fun confirmEmailVerification(@Body request: EmailVerificationConfirmRequestDto): Response<AuthActionResponseDto>
}

interface UserApi {
    @GET("api/v1/users/me")
    suspend fun getMe(): Response<UserPublicDto>

    @PATCH("api/v1/users/me")
    suspend fun updateMe(@Body request: UserProfileUpdateRequestDto): Response<UserPublicDto>

    @POST("api/v1/users/me/password")
    suspend fun changePassword(@Body request: PasswordChangeRequestDto): Response<PasswordChangeResponseDto>

    @HTTP(method = "DELETE", path = "api/v1/users/me", hasBody = true)
    suspend fun deleteAccount(@Body request: AccountDeleteRequestDto): Response<AccountDeleteResponseDto>
}

interface ListingsApi {
    @GET("api/v1/listings")
    suspend fun getListings(
        @Query("tab") tab: String = "active",
        @Query("city") city: String? = null,
        @Query("include_nationwide") includeNationwide: Boolean? = null,
        @Query("institution") institution: String? = null,
        @Query("kpss_type") kpssType: String? = null,
        @Query("max_min_score") maxMinScore: Double? = null,
        @Query("include_special") includeSpecial: Boolean? = null,
        @Query("include_uncertain") includeUncertain: Boolean? = null,
        @Query("q") query: String? = null,
        @Query("updated_since") updatedSince: String? = null,
        @Query("sort") sort: String = "deadline_asc",
        @Query("page") page: Int = 1,
        @Query("limit") limit: Int = 20,
    ): Response<ListingListResponseDto>

    @GET("api/v1/listings/{listing_id}")
    suspend fun getListingDetail(
        @Path("listing_id") listingId: Int,
        @Query("include_raw_text") includeRawText: Boolean = false,
    ): Response<ListingDetailDto>

    @POST("api/v1/listings/{listing_id}/report")
    suspend fun reportListing(
        @Path("listing_id") listingId: Int,
        @Body request: ListingReportCreateRequestDto,
    ): Response<ListingReportResponseDto>

    @GET("api/v1/meta")
    suspend fun getMeta(): Response<MetaResponseDto>

    @GET("api/v1/institutions")
    suspend fun getInstitutions(
        @Query("tab") tab: String = "active",
        @Query("city") city: String? = null,
        @Query("include_nationwide") includeNationwide: Boolean? = null,
        @Query("kpss_type") kpssType: String? = null,
        @Query("max_min_score") maxMinScore: Double? = null,
        @Query("include_special") includeSpecial: Boolean? = null,
        @Query("include_uncertain") includeUncertain: Boolean? = null,
        @Query("q") query: String? = null,
        @Query("sort") sort: String = "deadline_asc",
        @Query("page") page: Int = 1,
        @Query("limit") limit: Int = 20,
    ): Response<InstitutionListResponseDto>

    @GET("api/v1/institutions/detail")
    suspend fun getInstitutionDetail(
        @Query("name") name: String,
        @Query("tab") tab: String = "active",
        @Query("city") city: String? = null,
        @Query("include_nationwide") includeNationwide: Boolean? = null,
        @Query("kpss_type") kpssType: String? = null,
        @Query("max_min_score") maxMinScore: Double? = null,
        @Query("include_special") includeSpecial: Boolean? = null,
        @Query("include_uncertain") includeUncertain: Boolean? = null,
    ): Response<InstitutionDetailResponseDto>
}

interface BookmarksApi {
    @GET("api/v1/bookmarks")
    suspend fun getBookmarks(
        @Query("page") page: Int = 1,
        @Query("limit") limit: Int = 20,
    ): Response<BookmarkListResponseDto>

    @POST("api/v1/bookmarks/{listing_id}")
    suspend fun addBookmark(
        @Path("listing_id") listingId: Int,
        @Body request: BookmarkCreateRequestDto = BookmarkCreateRequestDto(),
    ): Response<BookmarkItemDto>

    @PATCH("api/v1/bookmarks/{listing_id}")
    suspend fun updateBookmark(
        @Path("listing_id") listingId: Int,
        @Body request: BookmarkUpdateRequestDto,
    ): Response<BookmarkItemDto>

    @DELETE("api/v1/bookmarks/{listing_id}")
    suspend fun deleteBookmark(@Path("listing_id") listingId: Int): Response<BookmarkDeleteResponseDto>
}

interface PreferencesApi {
    @GET("api/v1/preferences")
    suspend fun getPreferences(): Response<UserPreferenceDto>

    @PUT("api/v1/preferences")
    suspend fun updatePreferences(@Body request: UserPreferenceUpdateRequestDto): Response<UserPreferenceDto>
}

interface DevicesApi {
    @POST("api/v1/devices/register")
    suspend fun registerDevice(@Body request: DeviceRegisterRequestDto): Response<DevicePublicDto>

    @PUT("api/v1/devices/fcm-token")
    suspend fun updateFcmToken(@Body request: DeviceFcmTokenUpdateRequestDto): Response<DevicePublicDto>

    @GET("api/v1/devices")
    suspend fun listDevices(): Response<DeviceListResponseDto>

    @DELETE("api/v1/devices/me")
    suspend fun deleteMyDevices(
        @Query("device_install_id") deviceInstallId: String? = null,
        @Query("all_devices") allDevices: Boolean? = null,
    ): Response<DeviceDeleteResponseDto>
}

interface NotificationsApi {
    @GET("api/v1/notifications")
    suspend fun getNotifications(
        @Query("page") page: Int = 1,
        @Query("limit") limit: Int = 20,
    ): Response<NotificationListResponseDto>
}

interface CentralPlacementApi {
    @GET("api/v1/central-placement/overview")
    suspend fun getOverview(): Response<CentralPlacementOverviewDto>
}
