package com.kamufirsat.app.core.security

/**
 * Şifreli oturum ve kimlik bilgisi saklama sözleşmesi.
 *
 * GÜVENLİK:
 * - Ham token değerleri asla Logcat'e yazılmaz.
 * - [getOrCreateDeviceInstallId] cihaz kurulum kimliğini sabit UUID olarak üretir.
 */
data class StoredSession(
    val accessToken: String,
    val refreshToken: String,
    val accessExpiresAt: String? = null,
    val refreshExpiresAt: String? = null,
    val userId: String? = null,
    val userRole: String? = null,
) {
    override fun toString(): String =
        "StoredSession(userId=$userId, userRole=$userRole, hasAccess=${accessToken.isNotBlank()}, hasRefresh=${refreshToken.isNotBlank()})"
}

interface TokenStore {
    fun getSession(): StoredSession?
    fun getAccessToken(): String?
    fun getRefreshToken(): String?
    fun saveSession(session: StoredSession)
    fun clearSession()
    fun getOrCreateDeviceInstallId(): String
    fun getFcmToken(): String? = null
    fun saveFcmToken(token: String) {}
    fun clearFcmToken() {}
}
