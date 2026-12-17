package com.kamufirsat.app.core.di

import android.content.Context
import androidx.lifecycle.ViewModelProvider
import com.kamufirsat.app.BuildConfig
import com.kamufirsat.app.core.ads.AdConsentManager
import com.kamufirsat.app.core.ads.AdFrequencyCap
import com.kamufirsat.app.core.ads.InterstitialAdController
import com.kamufirsat.app.core.diagnostics.AppCrashReporter
import com.kamufirsat.app.core.diagnostics.NoOpCrashReporter
import com.kamufirsat.app.core.network.ApiServiceBundle
import com.kamufirsat.app.core.network.NetworkFactory
import com.kamufirsat.app.core.preferences.AppPreferencesStore
import com.kamufirsat.app.core.preferences.SharedPreferencesAppPreferencesStore
import com.kamufirsat.app.core.push.DevicePushRegistrar
import com.kamufirsat.app.core.security.EncryptedTokenStore
import com.kamufirsat.app.core.security.SessionEventBus
import com.kamufirsat.app.core.security.TokenStore
import com.kamufirsat.app.data.local.KamuFirsatDatabase
import com.kamufirsat.app.data.repository.AuthRepository
import com.kamufirsat.app.data.repository.CentralPlacementRepository
import com.kamufirsat.app.data.repository.ListingsRepository
import com.kamufirsat.app.data.repository.UserDataRepository
import com.kamufirsat.app.ui.auth.AuthViewModel
import com.kamufirsat.app.ui.bookmarks.BookmarksViewModel
import com.kamufirsat.app.ui.detail.ListingDetailViewModel
import com.kamufirsat.app.ui.discover.DiscoverViewModel
import com.kamufirsat.app.ui.institution.InstitutionDetailViewModel
import com.kamufirsat.app.ui.notifications.NotificationsViewModel
import com.kamufirsat.app.ui.onboarding.OnboardingViewModel
import com.kamufirsat.app.ui.settings.SettingsViewModel

/**
 * Hafif bağımlılık kapsayıcısı (Aşama 5.1 çekirdek katmanları).
 */
class AppContainer(context: Context) {
    private val appContext = context.applicationContext

    val tokenStore: TokenStore by lazy { EncryptedTokenStore(appContext) }
    val appPreferencesStore: AppPreferencesStore by lazy { SharedPreferencesAppPreferencesStore(appContext) }
    val crashReporter: AppCrashReporter by lazy { NoOpCrashReporter() }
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

    val centralPlacementRepository: CentralPlacementRepository by lazy {
        CentralPlacementRepository(
            context = appContext,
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
            onAuthenticatedHook = { devicePushRegistrar.syncPendingTokenIfLoggedIn() },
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

    val devicePushRegistrar: DevicePushRegistrar by lazy {
        DevicePushRegistrar(
            userDataRepository = userDataRepository,
            tokenStore = tokenStore,
        )
    }

    val adConsentManager: AdConsentManager by lazy {
        AdConsentManager(appContext)
    }

    val adFrequencyCap: AdFrequencyCap by lazy {
        AdFrequencyCap()
    }

    val interstitialAdController: InterstitialAdController by lazy {
        InterstitialAdController(
            context = appContext,
            adConsentManager = adConsentManager,
            frequencyCap = adFrequencyCap,
        )
    }

    fun onboardingViewModelFactory(): ViewModelProvider.Factory =
        OnboardingViewModel.factory(appPreferencesStore, authRepository, userDataRepository)

    fun discoverViewModelFactory(): ViewModelProvider.Factory =
        DiscoverViewModel.factory(listingsRepository, userDataRepository, authRepository, appPreferencesStore)

    fun institutionDetailViewModelFactory(
        institutionName: String,
        tabFilter: String = "active",
    ): ViewModelProvider.Factory =
        InstitutionDetailViewModel.factory(institutionName, tabFilter, listingsRepository)

    fun listingDetailViewModelFactory(listingId: Int): ViewModelProvider.Factory =
        ListingDetailViewModel.factory(listingId, listingsRepository, userDataRepository, authRepository)

    fun bookmarksViewModelFactory(): ViewModelProvider.Factory =
        BookmarksViewModel.factory(userDataRepository, listingsRepository, authRepository)

    fun notificationsViewModelFactory(): ViewModelProvider.Factory =
        NotificationsViewModel.factory(userDataRepository, authRepository)

    fun authViewModelFactory(): ViewModelProvider.Factory =
        AuthViewModel.factory(authRepository)

    fun settingsViewModelFactory(): ViewModelProvider.Factory =
        SettingsViewModel.factory(authRepository, userDataRepository, listingsRepository, appPreferencesStore)
}
