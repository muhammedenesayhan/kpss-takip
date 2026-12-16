# Kamu Firsat Android ProGuard / R8 Kurallari

# Kotlinx Serialization
-keepattributes *Annotation*, InnerClasses
-dontnote kotlinx.serialization.AnnotationsKt
-keepclassmembers class kotlinx.serialization.json.** {
    *** Companion;
}
-keepclasseswithmembers class kotlinx.serialization.json.** {
    kotlinx.serialization.KSerializer serializer(...);
}
-keep,includedescriptorclasses class com.kamufirsat.app.data.remote.dto.**$$serializer { *; }
-keepclassmembers class com.kamufirsat.app.data.remote.dto.** {
    *** Companion;
}
-keepclasseswithmembers class com.kamufirsat.app.data.remote.dto.** {
    kotlinx.serialization.KSerializer serializer(...);
}

# Retrofit / OkHttp
-keepattributes Signature, Exceptions, RuntimeVisibleAnnotations, RuntimeVisibleParameterAnnotations
-keep,allowobfuscation,allowshrinking interface retrofit2.Call
-keep,allowobfuscation,allowshrinking class retrofit2.Response
-keep,allowobfuscation,allowshrinking class kotlin.coroutines.Continuation
-keep interface com.kamufirsat.app.data.remote.api.** { *; }

# Room
-keep class * extends androidx.room.RoomDatabase
-keep @androidx.room.Entity class *
-dontwarn androidx.room.paging.**

# FCM & WorkManager
-keep class com.kamufirsat.app.core.push.KamuFirsatMessagingService { *; }
-keep class com.kamufirsat.app.core.sync.ListingsSyncWorker { *; }

# Google AdMob & UMP (User Messaging Platform)
-keep class com.google.android.gms.ads.** { *; }
-keep class com.google.android.ump.** { *; }
-dontwarn com.google.android.gms.ads.**
-dontwarn com.google.android.ump.**
