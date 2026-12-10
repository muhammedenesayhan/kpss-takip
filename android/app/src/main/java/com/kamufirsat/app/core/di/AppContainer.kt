package com.kamufirsat.app.core.di

import android.content.Context
import com.kamufirsat.app.BuildConfig
import com.kamufirsat.app.core.network.ApiServiceBundle
import com.kamufirsat.app.core.network.NetworkFactory
import com.kamufirsat.app.core.security.EncryptedTokenStore
import com.kamufirsat.app.core.security.SessionEventBus
import com.kamufirsat.app.core.security.TokenStore
import com.kamufirsat.app.data.local.KamuFirsatDatabase
import com.kamufirsat.app.data.repository.AuthRepository
import com.kamufirsat.app.data.repository.ListingsRepository
import com.kamufirsat.app.data.repository.UserDataRepository

/**
 * Hafif bağımlılık kapsayıcısı (Aşama 5.1 çekirdek katmanları).
 */
class AppContainer(context: Context) {
    private val appContext = context.applicationContext

    val tokenStore: TokenStore by lazy { EncryptedTokenStore(appContext) }
    val sessionEventBus: SessionEventBus by lazy { SessionEventBus() }
    val database: KamuFirsatDatabase by lazy { KamuFirsatDatabase.build(appContext) }

    val apiBundle: ApiServiceBundle by lazy {
        NetworkFactory.create(
            baseUrl = BuildConfig.API_BASE_URL,
            tokenStore = tokenStore,
            sessionEventBus = sessionEventBus,
            isDebug = BuildConfig.DEBUG,
        )
    }

    val listingsRepository: ListingsRepository by lazy {
        ListingsRepository(
            listingsApi = apiBundle.listingsApi,
            listingDao = database.listingDao(),
            syncMetadataDao = database.syncMetadataDao(),
            json = apiBundle.json,
        )
    }

    val authRepository: AuthRepository by lazy {
        AuthRepository(
            authApi = apiBundle.authApi,
            userApi = apiBundle.userApi,
            tokenStore = tokenStore,
            sessionEventBus = sessionEventBus,
            bookmarkDao = database.bookmarkDao(),
            preferenceDao = database.preferenceDao(),
            notificationDao = database.notificationDao(),
            listingDao = database.listingDao(),
        )
    }

    val userDataRepository: UserDataRepository by lazy {
        UserDataRepository(
            bookmarksApi = apiBundle.bookmarksApi,
            preferencesApi = apiBundle.preferencesApi,
            devicesApi = apiBundle.devicesApi,
            notificationsApi = apiBundle.notificationsApi,
            bookmarkDao = database.bookmarkDao(),
            preferenceDao = database.preferenceDao(),
            notificationDao = database.notificationDao(),
            listingDao = database.listingDao(),
            tokenStore = tokenStore,
            json = apiBundle.json,
        )
    }
}
