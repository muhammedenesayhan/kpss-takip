package com.kamufirsat.app.core.security

import android.content.Context
import android.content.SharedPreferences
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey
import java.util.UUID

/**
 * Android Keystore (AES256-GCM / AES256-SIV) destekli şifreli token deposu.
 *
 * - accessToken, refreshToken, süreler, userId, userRole ve deviceInstallId
 *   şifreli SharedPreferences üzerinde saklanır.
 * - Düz metin SharedPreferences veya Logcat'e token yazılmaz.
 */
class EncryptedTokenStore(
    context: Context,
    prefsFileName: String = DEFAULT_PREFS_FILE,
) : TokenStore {

    private val lock = Any()

    private val prefs: SharedPreferences by lazy {
        val masterKey = MasterKey.Builder(context.applicationContext)
            .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
            .build()

        EncryptedSharedPreferences.create(
            context.applicationContext,
            prefsFileName,
            masterKey,
            EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
            EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM,
        )
    }

    override fun getSession(): StoredSession? = synchronized(lock) {
        val access = prefs.getString(KEY_ACCESS_TOKEN, null)?.takeIf { it.isNotBlank() } ?: return null
        val refresh = prefs.getString(KEY_REFRESH_TOKEN, null)?.takeIf { it.isNotBlank() } ?: return null
        StoredSession(
            accessToken = access,
            refreshToken = refresh,
            accessExpiresAt = prefs.getString(KEY_ACCESS_EXPIRES_AT, null),
            refreshExpiresAt = prefs.getString(KEY_REFRESH_EXPIRES_AT, null),
            userId = prefs.getString(KEY_USER_ID, null),
            userRole = prefs.getString(KEY_USER_ROLE, null),
        )
    }

    override fun getAccessToken(): String? = synchronized(lock) {
        prefs.getString(KEY_ACCESS_TOKEN, null)?.takeIf { it.isNotBlank() }
    }

    override fun getRefreshToken(): String? = synchronized(lock) {
        prefs.getString(KEY_REFRESH_TOKEN, null)?.takeIf { it.isNotBlank() }
    }

    override fun saveSession(session: StoredSession) = synchronized(lock) {
        prefs.edit()
            .putString(KEY_ACCESS_TOKEN, session.accessToken)
            .putString(KEY_REFRESH_TOKEN, session.refreshToken)
            .putString(KEY_ACCESS_EXPIRES_AT, session.accessExpiresAt)
            .putString(KEY_REFRESH_EXPIRES_AT, session.refreshExpiresAt)
            .putString(KEY_USER_ID, session.userId)
            .putString(KEY_USER_ROLE, session.userRole)
            .apply()
    }

    override fun clearSession() = synchronized(lock) {
        prefs.edit()
            .remove(KEY_ACCESS_TOKEN)
            .remove(KEY_REFRESH_TOKEN)
            .remove(KEY_ACCESS_EXPIRES_AT)
            .remove(KEY_REFRESH_EXPIRES_AT)
            .remove(KEY_USER_ID)
            .remove(KEY_USER_ROLE)
            .apply()
    }

    override fun getOrCreateDeviceInstallId(): String = synchronized(lock) {
        val existing = prefs.getString(KEY_DEVICE_INSTALL_ID, null)?.takeIf { it.length >= 8 }
        if (existing != null) {
            return existing
        }
        val created = "android-${UUID.randomUUID()}"
        prefs.edit().putString(KEY_DEVICE_INSTALL_ID, created).apply()
        created
    }

    override fun getFcmToken(): String? = synchronized(lock) {
        prefs.getString(KEY_FCM_TOKEN, null)?.takeIf { it.isNotBlank() }
    }

    override fun saveFcmToken(token: String) = synchronized(lock) {
        val cleaned = token.trim()
        if (cleaned.isNotEmpty()) {
            prefs.edit().putString(KEY_FCM_TOKEN, cleaned).apply()
        }
    }

    override fun clearFcmToken() = synchronized(lock) {
        prefs.edit().remove(KEY_FCM_TOKEN).apply()
    }

    private companion object {
        const val DEFAULT_PREFS_FILE = "kamu_firsat_secure_tokens"
        const val KEY_ACCESS_TOKEN = "access_token"
        const val KEY_REFRESH_TOKEN = "refresh_token"
        const val KEY_ACCESS_EXPIRES_AT = "access_expires_at"
        const val KEY_REFRESH_EXPIRES_AT = "refresh_expires_at"
        const val KEY_USER_ID = "user_id"
        const val KEY_USER_ROLE = "user_role"
        const val KEY_DEVICE_INSTALL_ID = "device_install_id"
        const val KEY_FCM_TOKEN = "fcm_token"
    }
}
