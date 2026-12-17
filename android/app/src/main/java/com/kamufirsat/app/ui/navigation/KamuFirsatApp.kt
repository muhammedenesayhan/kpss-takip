package com.kamufirsat.app.ui.navigation

import android.app.Activity
import android.content.Context
import android.content.ContextWrapper
import android.net.Uri
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarDuration
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.kamufirsat.app.core.ads.AdaptiveBannerAd
import com.kamufirsat.app.core.di.AppContainer
import com.kamufirsat.app.core.navigation.DeepLinkTarget
import com.kamufirsat.app.core.security.SessionEvent
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import com.kamufirsat.app.ui.auth.AuthScreen
import com.kamufirsat.app.ui.auth.AuthViewModel
import com.kamufirsat.app.ui.bookmarks.BookmarksScreen
import com.kamufirsat.app.ui.bookmarks.BookmarksViewModel
import com.kamufirsat.app.ui.central.CentralPlacementScreen
import com.kamufirsat.app.ui.central.CentralPlacementViewModel
import com.kamufirsat.app.ui.detail.ListingDetailScreen
import com.kamufirsat.app.ui.detail.ListingDetailViewModel
import com.kamufirsat.app.ui.discover.DiscoverScreen
import com.kamufirsat.app.ui.discover.DiscoverViewModel
import com.kamufirsat.app.ui.institution.InstitutionDetailScreen
import com.kamufirsat.app.ui.institution.InstitutionDetailViewModel
import com.kamufirsat.app.ui.notifications.NotificationsScreen
import com.kamufirsat.app.ui.notifications.NotificationsViewModel
import com.kamufirsat.app.ui.onboarding.OnboardingScreen
import com.kamufirsat.app.ui.onboarding.OnboardingViewModel
import com.kamufirsat.app.ui.settings.SettingsScreen
import com.kamufirsat.app.ui.settings.SettingsViewModel
import com.kamufirsat.app.ui.theme.KamuFirsatTokens
import com.kamufirsat.app.ui.theme.kamuColors
import kotlinx.coroutines.launch

@Composable
fun KamuFirsatApp(
    container: AppContainer,
    pendingDeepLink: StateFlow<DeepLinkTarget?> = remember { MutableStateFlow(null) },
    onDeepLinkConsumed: () -> Unit = {},
) {
    val navController = rememberNavController()
    val snackbarHostState = remember { SnackbarHostState() }
    val scope = rememberCoroutineScope()
    val context = LocalContext.current
    val hostActivity = remember(context) { context.findActivity() }
    val deepLinkTarget by pendingDeepLink.collectAsStateWithLifecycle()
    val canRequestAds by container.adConsentManager.canRequestAds.collectAsStateWithLifecycle()
    val isAdPrivacyOptionsRequired by container.adConsentManager.isPrivacyOptionsRequired.collectAsStateWithLifecycle()

    val navBackStackEntry by navController.currentBackStackEntryAsState()
    val currentRoute = navBackStackEntry?.destination?.route
    val bottomRoutes = remember { BottomNavTab.entries.map { it.route }.toSet() }
    val showBottomBar = currentRoute in bottomRoutes
    val startDestination = remember {
        if (container.appPreferencesStore.onboardingCompleted.value) {
            AppRoutes.DISCOVER
        } else {
            AppRoutes.ONBOARDING
        }
    }

    fun showMessage(message: String) {
        scope.launch {
            snackbarHostState.showSnackbar(
                message = message,
                duration = SnackbarDuration.Short,
            )
        }
    }

    fun openListingDetail(listingId: Int) {
        navController.navigate(AppRoutes.listingDetail(listingId))
        hostActivity?.let { activity ->
            container.interstitialAdController.onListingDetailOpened(activity)
        }
    }

    fun openAdPrivacyOptions() {
        val activity = hostActivity
        if (activity == null) {
            showMessage("Reklam ve gizlilik tercihleri şu anda açılamadı.")
            return
        }
        if (!isAdPrivacyOptionsRequired) {
            showMessage("Bölgeniz için ek reklam rıza formu gerekmemektedir. Reklam kimliğini cihaz ayarlarından yönetebilirsiniz.")
            return
        }
        container.adConsentManager.showPrivacyOptionsForm(activity) { errorMessage ->
            if (errorMessage.isNullOrBlank()) {
                showMessage("Reklam ve gizlilik tercihleriniz güncellendi.")
            } else {
                showMessage(errorMessage)
            }
        }
    }

    fun openOnboarding() {
        if (navController.currentDestination?.route != AppRoutes.ONBOARDING) {
            navController.navigate(AppRoutes.ONBOARDING) {
                launchSingleTop = true
            }
        }
    }

    fun openAuthWithNotice(notice: String? = null) {
        if (!notice.isNullOrBlank()) {
            showMessage(notice)
        }
        if (navController.currentDestination?.route != AppRoutes.AUTH) {
            navController.navigate(AppRoutes.AUTH) {
                launchSingleTop = true
            }
        }
    }

    // Bildirim veya dış intent ile gelen kamufirsat:// deep link yönlendirmesi
    LaunchedEffect(deepLinkTarget) {
        when (val target = deepLinkTarget) {
            is DeepLinkTarget.ListingDetail -> {
                navController.navigate(AppRoutes.listingDetail(target.listingId)) {
                    launchSingleTop = true
                }
                onDeepLinkConsumed()
            }
            DeepLinkTarget.Home -> {
                navController.navigate(AppRoutes.DISCOVER) {
                    popUpTo(navController.graph.findStartDestination().id) {
                        saveState = true
                    }
                    launchSingleTop = true
                }
                onDeepLinkConsumed()
            }
            null -> Unit
        }
    }

    // Oturum süresi dolduğunda veya hesap silindiğinde güvenli geçiş
    LaunchedEffect(container.sessionEventBus) {
        container.sessionEventBus.events.collect { event ->
            when (event) {
                is SessionEvent.SessionExpired -> {
                    container.authRepository.clearLocalUserState()
                    val reason = event.reason.ifBlank {
                        "Oturum süreniz doldu. Lütfen yeniden giriş yapın."
                    }
                    snackbarHostState.showSnackbar(
                        message = reason,
                        duration = SnackbarDuration.Long,
                    )
                    if (navController.currentDestination?.route != AppRoutes.AUTH) {
                        navController.navigate(AppRoutes.AUTH) {
                            launchSingleTop = true
                        }
                    }
                }
            }
        }
    }

    Scaffold(
        modifier = Modifier.fillMaxSize(),
        containerColor = MaterialTheme.colorScheme.background,
        snackbarHost = { SnackbarHost(hostState = snackbarHostState) },
        bottomBar = {
            if (showBottomBar) {
                val navBarBg = if (MaterialTheme.kamuColors.isPureBlack) {
                    MaterialTheme.colorScheme.background
                } else {
                    MaterialTheme.colorScheme.surface
                }
                Column {
                    AdaptiveBannerAd(canRequestAds = canRequestAds)
                    HorizontalDivider(
                        thickness = KamuFirsatTokens.BorderHairline,
                        color = MaterialTheme.kamuColors.hairline,
                    )
                    NavigationBar(
                        containerColor = navBarBg,
                        tonalElevation = 0.dp,
                    ) {
                        BottomNavTab.entries.forEach { tab ->
                            val selected = currentRoute == tab.route
                            NavigationBarItem(
                                selected = selected,
                                onClick = {
                                    if (!selected) {
                                        navController.navigate(tab.route) {
                                            popUpTo(navController.graph.findStartDestination().id) {
                                                saveState = true
                                            }
                                            launchSingleTop = true
                                            restoreState = true
                                        }
                                    }
                                },
                                icon = { Icon(tab.icon, contentDescription = tab.label) },
                                label = {
                                    Text(
                                        text = tab.label,
                                        style = MaterialTheme.typography.labelSmall,
                                        maxLines = 1,
                                    )
                                },
                                colors = NavigationBarItemDefaults.colors(
                                    selectedIconColor = MaterialTheme.colorScheme.primary,
                                    selectedTextColor = MaterialTheme.colorScheme.primary,
                                    indicatorColor = MaterialTheme.colorScheme.primaryContainer,
                                    unselectedIconColor = MaterialTheme.colorScheme.onSurfaceVariant,
                                    unselectedTextColor = MaterialTheme.colorScheme.onSurfaceVariant,
                                ),
                            )
                        }
                    }
                }
            }
        },
    ) { innerPadding ->
        NavHost(
            navController = navController,
            startDestination = startDestination,
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding),
        ) {
            composable(AppRoutes.ONBOARDING) {
                val vm: OnboardingViewModel = viewModel(factory = container.onboardingViewModelFactory())
                OnboardingScreen(
                    viewModel = vm,
                    onFinished = {
                        if (!navController.popBackStack()) {
                            navController.navigate(AppRoutes.DISCOVER) {
                                popUpTo(AppRoutes.ONBOARDING) { inclusive = true }
                                launchSingleTop = true
                            }
                        }
                    },
                )
            }

            composable(AppRoutes.DISCOVER) {
                val vm: DiscoverViewModel = viewModel(factory = container.discoverViewModelFactory())
                DiscoverScreen(
                    viewModel = vm,
                    onInstitutionClick = { institutionName, tab ->
                        navController.navigate(AppRoutes.institutionDetail(institutionName, tab))
                    },
                    onListingClick = ::openListingDetail,
                    onRequireAuth = { msg -> openAuthWithNotice(msg) },
                    onShowSnackbar = ::showMessage,
                    onOpenOnboarding = ::openOnboarding,
                )
            }

            composable(AppRoutes.CENTRAL_PLACEMENT) {
                val vm: CentralPlacementViewModel = viewModel(
                    factory = CentralPlacementViewModel.factory(
                        repository = container.centralPlacementRepository,
                        appPreferencesStore = container.appPreferencesStore,
                    ),
                )
                CentralPlacementScreen(
                    viewModel = vm,
                    onShowSnackbar = ::showMessage,
                )
            }

            composable(
                route = AppRoutes.INSTITUTION_DETAIL_PATTERN,
                arguments = listOf(
                    navArgument("name") { type = NavType.StringType; defaultValue = "" },
                    navArgument("tab") { type = NavType.StringType; defaultValue = "active" },
                ),
            ) { entry ->
                val rawName = entry.arguments?.getString("name").orEmpty()
                val institutionName = Uri.decode(rawName).ifBlank { return@composable }
                val tab = Uri.decode(entry.arguments?.getString("tab").orEmpty()).ifBlank { "active" }
                val vm: InstitutionDetailViewModel = viewModel(
                    key = "institution_detail_${institutionName}_$tab",
                    factory = container.institutionDetailViewModelFactory(institutionName, tab),
                )
                InstitutionDetailScreen(
                    viewModel = vm,
                    onBack = { navController.popBackStack() },
                    onListingClick = ::openListingDetail,
                )
            }

            composable(AppRoutes.BOOKMARKS) {
                val vm: BookmarksViewModel = viewModel(factory = container.bookmarksViewModelFactory())
                BookmarksScreen(
                    viewModel = vm,
                    onListingClick = ::openListingDetail,
                    onNavigateToAuth = { openAuthWithNotice() },
                    onShowSnackbar = ::showMessage,
                )
            }

            composable(AppRoutes.NOTIFICATIONS) {
                val vm: NotificationsViewModel = viewModel(factory = container.notificationsViewModelFactory())
                NotificationsScreen(
                    viewModel = vm,
                    onListingClick = ::openListingDetail,
                    onNavigateToAuth = { openAuthWithNotice() },
                )
            }

            composable(AppRoutes.SETTINGS) {
                val vm: SettingsViewModel = viewModel(factory = container.settingsViewModelFactory())
                SettingsScreen(
                    viewModel = vm,
                    onNavigateToAuth = { openAuthWithNotice() },
                    onShowSnackbar = ::showMessage,
                    onOpenOnboarding = ::openOnboarding,
                    isAdPrivacyOptionsRequired = isAdPrivacyOptionsRequired,
                    onOpenAdPrivacyOptions = ::openAdPrivacyOptions,
                )
            }

            composable(
                route = AppRoutes.LISTING_DETAIL_PATTERN,
                arguments = listOf(navArgument("listingId") { type = NavType.IntType }),
            ) { entry ->
                val listingId = entry.arguments?.getInt("listingId") ?: return@composable
                val vm: ListingDetailViewModel = viewModel(
                    key = "listing_detail_$listingId",
                    factory = container.listingDetailViewModelFactory(listingId),
                )
                ListingDetailScreen(
                    viewModel = vm,
                    onBack = { navController.popBackStack() },
                    onRequireAuth = { msg -> openAuthWithNotice(msg) },
                    onShowSnackbar = ::showMessage,
                )
            }

            composable(AppRoutes.AUTH) {
                val vm: AuthViewModel = viewModel(factory = container.authViewModelFactory())
                AuthScreen(
                    viewModel = vm,
                    onBack = { navController.popBackStack() },
                    onAuthenticated = {
                        if (!navController.popBackStack()) {
                            navController.navigate(AppRoutes.DISCOVER) {
                                popUpTo(AppRoutes.AUTH) { inclusive = true }
                            }
                        }
                    },
                    onShowSnackbar = ::showMessage,
                )
            }
        }
    }
}

private tailrec fun Context.findActivity(): Activity? = when (this) {
    is Activity -> this
    is ContextWrapper -> baseContext.findActivity()
    else -> null
}
