package com.kamufirsat.app.data.repository

import com.kamufirsat.app.core.network.ApiResult
import com.kamufirsat.app.core.network.safeApiCall
import com.kamufirsat.app.core.security.SessionEventBus
import com.kamufirsat.app.core.security.StoredSession
import com.kamufirsat.app.core.security.TokenStore
import com.kamufirsat.app.data.local.dao.BookmarkDao
import com.kamufirsat.app.data.local.dao.ListingDao
import com.kamufirsat.app.data.local.dao.NotificationDao
import com.kamufirsat.app.data.local.dao.PreferenceDao
import com.kamufirsat.app.data.remote.api.AuthApi
import com.kamufirsat.app.data.remote.api.UserApi
import com.kamufirsat.app.data.remote.dto.AccountDeleteRequestDto
import com.kamufirsat.app.data.remote.dto.AccountDeleteResponseDto
import com.kamufirsat.app.data.remote.dto.AuthActionResponseDto
import com.kamufirsat.app.data.remote.dto.EmailVerificationConfirmRequestDto
import com.kamufirsat.app.data.remote.dto.LoginRequestDto
import com.kamufirsat.app.data.remote.dto.LoginResponseDto
import com.kamufirsat.app.data.remote.dto.LogoutResponseDto
import com.kamufirsat.app.data.remote.dto.PasswordChangeRequestDto
import com.kamufirsat.app.data.remote.dto.PasswordChangeResponseDto
import com.kamufirsat.app.data.remote.dto.PasswordResetConfirmRequestDto
import com.kamufirsat.app.data.remote.dto.PasswordResetRequestDto
import com.kamufirsat.app.data.remote.dto.RegisterRequestDto
import com.kamufirsat.app.data.remote.dto.RegisterResponseDto
import com.kamufirsat.app.data.remote.dto.SessionListResponseDto
import com.kamufirsat.app.data.remote.dto.UserProfileUpdateRequestDto
import com.kamufirsat.app.data.remote.dto.UserPublicDto
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

/**
 * Kimlik doğrulama, oturum yaşam döngüsü ve KVKK kalıcı hesap silme deposu.
 *
 * Çıkış (logout/logout-all) ve hesap silme sırasında hem şifreli TokenStore hem de
 * kullanıcıya özel yerel Room tabloları (bookmarks, preferences, notifications ve
 * listing favori bayrakları) eksiksiz temizlenir.
 */
class AuthRepository(
    private val authApi: AuthApi,
    private val userApi: UserApi,
    private val tokenStore: TokenStore,
    private val sessionEventBus: SessionEventBus,
    private val bookmarkDao: BookmarkDao,
    private val preferenceDao: PreferenceDao,
    private val notificationDao: NotificationDao,
    private val listingDao: ListingDao,
    private val onAuthenticatedHook: (suspend () -> Unit)? = null,
) {
    private val _isLoggedIn = MutableStateFlow(tokenStore.getSession() != null)
    val isLoggedInFlow: StateFlow<Boolean> = _isLoggedIn.asStateFlow()

    fun isLoggedIn(): Boolean = tokenStore.getSession() != null

    fun refreshAuthState(): Boolean {
        val active = tokenStore.getSession() != null
        _isLoggedIn.value = active
        return active
    }

    suspend fun register(request: RegisterRequestDto): ApiResult<RegisterResponseDto> =
        safeApiCall { authApi.register(request) }

    suspend fun login(email: String, password: String): ApiResult<LoginResponseDto> {
        val result = safeApiCall {
            authApi.login(LoginRequestDto(email = email.trim(), password = password))
        }
        if (result is ApiResult.Success) {
            val body = result.data
            tokenStore.saveSession(
                StoredSession(
                    accessToken = body.accessToken,
                    refreshToken = body.refreshToken,
                    accessExpiresAt = body.accessExpiresAt,
                    refreshExpiresAt = body.refreshExpiresAt,
                    userId = body.user.id,
                    userRole = body.user.role,
                ),
            )
            _isLoggedIn.value = true
            try {
                onAuthenticatedHook?.invoke()
            } catch (_: Exception) {
                // Cihaz/FCM senkron hatası kullanıcı girişini engellemez
            }
        }
        return result
    }

    suspend fun logout(allDevices: Boolean = false): ApiResult<Unit> {
        val remoteResult = safeApiCall {
            if (allDevices) authApi.logoutAll() else authApi.logout()
        }
        // Ağ hatası olsa dahi yerel şifreli oturum ve kullanıcıya özel Room önbelleği temizlenir
        clearLocalUserState()
        return when (remoteResult) {
            is ApiResult.Success -> ApiResult.Success(Unit)
            is ApiResult.Error -> remoteResult
            is ApiResult.NetworkError -> remoteResult
        }
    }

    suspend fun getSessions(): ApiResult<SessionListResponseDto> =
        safeApiCall { authApi.getSessions() }

    suspend fun revokeSession(sessionId: String): ApiResult<LogoutResponseDto> =
        safeApiCall { authApi.revokeSession(sessionId) }

    suspend fun requestPasswordReset(email: String): ApiResult<AuthActionResponseDto> =
        safeApiCall { authApi.requestPasswordReset(PasswordResetRequestDto(email = email.trim())) }

    suspend fun confirmPasswordReset(
        token: String,
        newPassword: String,
    ): ApiResult<AuthActionResponseDto> = safeApiCall {
        authApi.confirmPasswordReset(
            PasswordResetConfirmRequestDto(
                token = token.trim(),
                newPassword = newPassword,
            ),
        )
    }

    suspend fun requestEmailVerification(): ApiResult<AuthActionResponseDto> =
        safeApiCall { authApi.requestEmailVerification() }

    suspend fun confirmEmailVerification(token: String): ApiResult<AuthActionResponseDto> =
        safeApiCall {
            authApi.confirmEmailVerification(EmailVerificationConfirmRequestDto(token = token.trim()))
        }

    suspend fun getProfile(): ApiResult<UserPublicDto> = safeApiCall { userApi.getMe() }

    suspend fun updateProfile(request: UserProfileUpdateRequestDto): ApiResult<UserPublicDto> =
        safeApiCall { userApi.updateMe(request) }

    suspend fun changePassword(
        currentPassword: String,
        newPassword: String,
    ): ApiResult<PasswordChangeResponseDto> = safeApiCall {
        userApi.changePassword(
            PasswordChangeRequestDto(
                currentPassword = currentPassword,
                newPassword = newPassword,
            ),
        )
    }

    suspend fun deleteAccount(currentPassword: String): ApiResult<AccountDeleteResponseDto> {
        val result = safeApiCall {
            userApi.deleteAccount(AccountDeleteRequestDto(currentPassword = currentPassword))
        }
        if (result is ApiResult.Success) {
            tokenStore.clearFcmToken()
            clearLocalUserState()
            sessionEventBus.emitSessionExpired("Hesabınız ve ilişkili verileriniz kalıcı olarak silindi.")
        }
        return result
    }

    suspend fun clearLocalUserState() {
        tokenStore.clearSession()
        bookmarkDao.clearAll()
        preferenceDao.clearAll()
        notificationDao.clearAll()
        listingDao.clearAllBookmarkFlags()
        _isLoggedIn.value = false
    }
}
