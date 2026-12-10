package com.kamufirsat.app.core.push

import android.os.Build
import com.kamufirsat.app.BuildConfig
import com.kamufirsat.app.core.network.ApiResult
import com.kamufirsat.app.core.security.TokenStore
import com.kamufirsat.app.data.repository.UserDataRepository

enum class DeviceSyncOutcome {
    IGNORED_EMPTY_TOKEN,
    STORED_LOCALLY_NOT_LOGGED_IN,
    NO_TOKEN_AVAILABLE,
    UPDATED_ON_SERVER,
    REGISTERED_ON_SERVER,
    FAILED,
}

/**
 * FCM token yaşam döngüsü ve backend `/api/v1/devices` uç noktaları senkronizasyonu.
 *
 * GÜVENLİK:
 * - Ham FCM token değeri şifreli [TokenStore] içinde saklanır; asla Logcat'e yazılmaz.
 * - Giriş yapılmamışsa ağ isteği atılmaz; kullanıcı giriş yaptığında bekleyen token
 *   `POST /api/v1/devices/register` ile otomatik kaydedilir.
 */
class DevicePushRegistrar(
    private val userDataRepository: UserDataRepository,
    private val tokenStore: TokenStore,
    private val appVersion: String = BuildConfig.VERSION_NAME,
    private val osVersionProvider: () -> String = { "Android ${Build.VERSION.RELEASE ?: "unknown"}" },
) {
    suspend fun onNewFcmToken(rawToken: String): DeviceSyncOutcome {
        val token = rawToken.trim()
        if (token.isEmpty()) return DeviceSyncOutcome.IGNORED_EMPTY_TOKEN

        tokenStore.saveFcmToken(token)

        if (tokenStore.getSession() == null) {
            return DeviceSyncOutcome.STORED_LOCALLY_NOT_LOGGED_IN
        }

        return when (val updateResult = userDataRepository.updateCurrentDeviceFcmToken(token)) {
            is ApiResult.Success -> DeviceSyncOutcome.UPDATED_ON_SERVER
            is ApiResult.Error -> {
                if (updateResult.error.httpCode == 404) {
                    registerWithToken(token)
                } else {
                    DeviceSyncOutcome.FAILED
                }
            }
            is ApiResult.NetworkError -> DeviceSyncOutcome.FAILED
        }
    }

    suspend fun syncPendingTokenIfLoggedIn(): DeviceSyncOutcome {
        if (tokenStore.getSession() == null) {
            return DeviceSyncOutcome.STORED_LOCALLY_NOT_LOGGED_IN
        }
        val token = tokenStore.getFcmToken()?.takeIf { it.isNotBlank() }
            ?: return DeviceSyncOutcome.NO_TOKEN_AVAILABLE
        return registerWithToken(token)
    }

    fun clearLocalFcmToken() {
        tokenStore.clearFcmToken()
    }

    private suspend fun registerWithToken(token: String): DeviceSyncOutcome {
        val registerResult = userDataRepository.registerCurrentDevice(
            fcmToken = token,
            appVersion = appVersion,
            osVersion = osVersionProvider(),
        )
        return when (registerResult) {
            is ApiResult.Success -> DeviceSyncOutcome.REGISTERED_ON_SERVER
            is ApiResult.Error, is ApiResult.NetworkError -> DeviceSyncOutcome.FAILED
        }
    }
}
