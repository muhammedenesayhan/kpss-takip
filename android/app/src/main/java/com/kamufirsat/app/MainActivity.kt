package com.kamufirsat.app

import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.core.splashscreen.SplashScreen.Companion.installSplashScreen
import com.kamufirsat.app.core.navigation.DeepLinkParser
import com.kamufirsat.app.core.navigation.DeepLinkTarget
import com.kamufirsat.app.ui.navigation.KamuFirsatApp
import com.kamufirsat.app.ui.theme.KamuFirsatTheme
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
        setContent {
            KamuFirsatTheme {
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
