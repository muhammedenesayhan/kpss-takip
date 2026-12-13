package com.kamufirsat.app.core.push

import android.content.Context
import com.google.firebase.FirebaseApp
import com.google.firebase.messaging.FirebaseMessaging

/**
 * `google-services.json` olmadan derlenen CI/yerel ortamlarda uygulamanın çökmeden
 * güvenli degraded modda çalışmasını sağlayan Firebase başlatma yardımcısı.
 */
object FirebaseRuntimeHelper {
    fun isFirebaseAvailable(context: Context): Boolean {
        return try {
            FirebaseApp.getApps(context.applicationContext).isNotEmpty()
        } catch (_: Throwable) {
            false
        }
    }

    fun fetchCurrentTokenIfAvailable(
        context: Context,
        onToken: (String) -> Unit,
    ) {
        if (!isFirebaseAvailable(context)) return
        try {
            FirebaseMessaging.getInstance().token
                .addOnSuccessListener { token ->
                    val cleaned = token?.trim().orEmpty()
                    if (cleaned.isNotEmpty()) {
                        onToken(cleaned)
                    }
                }
        } catch (_: Throwable) {
            // Firebase yapılandırılmamışsa sessizce degraded modda devam et
        }
    }
}
