package com.kamufirsat.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import com.kamufirsat.app.ui.navigation.KamuFirsatApp
import com.kamufirsat.app.ui.theme.KamuFirsatTheme

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val container = (application as KamuFirsatApplication).container
        setContent {
            KamuFirsatTheme {
                KamuFirsatApp(container = container)
            }
        }
    }
}
