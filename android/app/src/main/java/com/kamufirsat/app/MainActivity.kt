package com.kamufirsat.app

import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.platform.LocalView
import androidx.core.splashscreen.SplashScreen.Companion.installSplashScreen
import androidx.core.view.WindowCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.kamufirsat.app.core.navigation.DeepLinkParser
import com.kamufirsat.app.core.navigation.DeepLinkTarget
import com.kamufirsat.app.ui.navigation.KamuFirsatApp
import com.kamufirsat.app.ui.theme.KamuFirsatTheme
import com.kamufirsat.app.ui.theme.kamuColors
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow

class MainActivity : ComponentActivity() {
    private val _pendingDeepLink = MutableStateFlow<DeepLinkTarget?>(null)

    override fun onCreate(savedInstanceState: Bundle?) {
        installSplashScreen()
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        handleDeepLinkIntent(intent)

        val container = (application as KamuFirsatApplication).container
        container.adConsentManager.requestConsentAndInitializeAds(this)
        setContent {
            val themeMode by container.appPreferencesStore.themeMode.collectAsStateWithLifecycle()
            val accentPalette by container.appPreferencesStore.accentPalette.collectAsStateWithLifecycle()

            KamuFirsatTheme(
                themeMode = themeMode,
                accentPalette = accentPalette,
            ) {
                val view = LocalView.current
                val extendedColors = MaterialTheme.kamuColors
                val statusBarArgb = MaterialTheme.colorScheme.background.toArgb()
                val navBarArgb = if (extendedColors.isPureBlack) {
                    MaterialTheme.colorScheme.background.toArgb()
                } else {
                    MaterialTheme.colorScheme.surface.toArgb()
                }
                val isLightBars = !extendedColors.isDark

                SideEffect {
                    enableEdgeToEdge(
                        statusBarStyle = if (isLightBars) {
                            SystemBarStyle.light(statusBarArgb, statusBarArgb)
                        } else {
                            SystemBarStyle.dark(statusBarArgb)
                        },
                        navigationBarStyle = if (isLightBars) {
                            SystemBarStyle.light(navBarArgb, navBarArgb)
                        } else {
                            SystemBarStyle.dark(navBarArgb)
                        },
                    )
                    WindowCompat.getInsetsController(window, view).apply {
                        isAppearanceLightStatusBars = isLightBars
                        isAppearanceLightNavigationBars = isLightBars
                    }
                }

                KamuFirsatApp(
                    container = container,
                    pendingDeepLink = _pendingDeepLink.asStateFlow(),
                    onDeepLinkConsumed = { _pendingDeepLink.value = null },
                )
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        handleDeepLinkIntent(intent)
    }

    private fun handleDeepLinkIntent(intent: Intent?) {
        val rawUri = intent?.dataString ?: return
        val parsed = DeepLinkParser.parse(rawUri) ?: return
        _pendingDeepLink.value = parsed
    }
}
