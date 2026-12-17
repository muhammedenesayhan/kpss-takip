import org.jetbrains.kotlin.gradle.dsl.JvmTarget
import java.util.Properties

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
    alias(libs.plugins.ksp)
}

// KRİTİK GÜVENLİK VE CI KURALI:
// Gerçek google-services.json dosyası .gitignore içindedir ve asla Git'e eklenmez.
// Eklenti yalnızca dosya yerel olarak mevcutsa uygulanır; CI ve Firebase'siz kurulumlar güvenle derlenir.
if (file("google-services.json").exists()) {
    apply(plugin = "com.google.gms.google-services")
}

fun resolveBaseUrl(propName: String, defaultValue: String): String {
    val raw = (project.findProperty(propName) as String?)
        ?: System.getenv(propName)
        ?: defaultValue
    val trimmed = raw.trim()
    return if (trimmed.endsWith("/")) trimmed else "$trimmed/"
}

val debugApiBaseUrl = resolveBaseUrl("KAMU_FIRSAT_DEBUG_API_URL", "http://10.0.2.2:8000/")
val releaseApiBaseUrl = resolveBaseUrl("KAMU_FIRSAT_RELEASE_API_URL", "https://api.kamufirsat.app/")

require(releaseApiBaseUrl.startsWith("https://")) {
    "Release derlemesinde API_BASE_URL mutlaka https:// ile baslamalidir (verilen: $releaseApiBaseUrl)."
}

// Opsiyonel yerel release imzalama yapılandırması (android/keystore.properties .gitignore içindedir).
// Dosya yoksa debug/CI derlemeleri etkilenmeden sorunsuz devam eder.
val keystorePropertiesFile = rootProject.file("keystore.properties")
val keystoreProperties = Properties().apply {
    if (keystorePropertiesFile.exists()) {
        keystorePropertiesFile.inputStream().use { load(it) }
    }
}

// Opsiyonel yerel yapılandırma (android/local.properties .gitignore içindedir; asla Git'e eklenmez).
val localPropertiesFile = rootProject.file("local.properties")
val localProperties = Properties().apply {
    if (localPropertiesFile.exists()) {
        localPropertiesFile.inputStream().use { load(it) }
    }
}

fun resolveOptionalString(propName: String, defaultValue: String): String {
    val candidate = (project.findProperty(propName) as String?)?.trim()?.takeIf { it.isNotEmpty() }
        ?: localProperties.getProperty(propName)?.trim()?.takeIf { it.isNotEmpty() }
        ?: System.getenv(propName)?.trim()?.takeIf { it.isNotEmpty() }
    return candidate ?: defaultValue
}

fun resolveOptionalBoolean(propName: String, defaultValue: Boolean): Boolean {
    val raw = (project.findProperty(propName) as String?)?.trim()?.takeIf { it.isNotEmpty() }
        ?: localProperties.getProperty(propName)?.trim()?.takeIf { it.isNotEmpty() }
        ?: System.getenv(propName)?.trim()?.takeIf { it.isNotEmpty() }
    return when (raw?.lowercase()) {
        "true", "1", "yes" -> true
        "false", "0", "no" -> false
        else -> defaultValue
    }
}

// Resmi Google AdMob test kimlikleri (debug derlemelerinde politika ihlalini önlemek için daima kullanılır).
val admobTestAppId = "ca-app-pub-3940256099942544~3347511713"
val admobTestBannerId = "ca-app-pub-3940256099942544/9214589741"
val admobTestInterstitialId = "ca-app-pub-3940256099942544/1033173712"

val admobEnabled = resolveOptionalBoolean("KAMU_FIRSAT_ADMOB_ENABLED", true)
val releaseAdmobAppId = resolveOptionalString("KAMU_FIRSAT_ADMOB_APP_ID", admobTestAppId)
val releaseAdmobBannerId = resolveOptionalString("KAMU_FIRSAT_ADMOB_BANNER_ID", admobTestBannerId)
val releaseAdmobInterstitialId = resolveOptionalString("KAMU_FIRSAT_ADMOB_INTERSTITIAL_ID", admobTestInterstitialId)
val hasReleaseSigning = keystorePropertiesFile.exists() &&
    !keystoreProperties.getProperty("storeFile").isNullOrBlank() &&
    !keystoreProperties.getProperty("storePassword").isNullOrBlank() &&
    !keystoreProperties.getProperty("keyAlias").isNullOrBlank() &&
    !keystoreProperties.getProperty("keyPassword").isNullOrBlank()

android {
    namespace = "com.kamufirsat.app"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.kamufirsat.app"
        minSdk = 26
        targetSdk = 35
        versionCode = 4
        versionName = "2.1.0"

        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
        vectorDrawables {
            useSupportLibrary = true
        }
    }

    signingConfigs {
        if (hasReleaseSigning) {
            create("release") {
                storeFile = rootProject.file(keystoreProperties.getProperty("storeFile"))
                storePassword = keystoreProperties.getProperty("storePassword")
                keyAlias = keystoreProperties.getProperty("keyAlias")
                keyPassword = keystoreProperties.getProperty("keyPassword")
            }
        }
    }

    buildTypes {
        debug {
            buildConfigField("String", "API_BASE_URL", "\"$debugApiBaseUrl\"")
            buildConfigField("boolean", "ADMOB_ENABLED", admobEnabled.toString())
            buildConfigField("String", "ADMOB_BANNER_UNIT_ID", "\"$admobTestBannerId\"")
            buildConfigField("String", "ADMOB_INTERSTITIAL_UNIT_ID", "\"$admobTestInterstitialId\"")
            manifestPlaceholders["admobAppId"] = admobTestAppId
            isMinifyEnabled = false
        }
        release {
            buildConfigField("String", "API_BASE_URL", "\"$releaseApiBaseUrl\"")
            buildConfigField("boolean", "ADMOB_ENABLED", admobEnabled.toString())
            buildConfigField("String", "ADMOB_BANNER_UNIT_ID", "\"$releaseAdmobBannerId\"")
            buildConfigField("String", "ADMOB_INTERSTITIAL_UNIT_ID", "\"$releaseAdmobInterstitialId\"")
            manifestPlaceholders["admobAppId"] = releaseAdmobAppId
            isMinifyEnabled = true
            isShrinkResources = true
            if (hasReleaseSigning) {
                signingConfig = signingConfigs.getByName("release")
            }
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro",
            )
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    packaging {
        resources {
            excludes += "/META-INF/{AL2.0,LGPL2.1}"
        }
    }

    testOptions {
        unitTests.isReturnDefaultValues = true
    }
}

kotlin {
    compilerOptions {
        jvmTarget.set(JvmTarget.JVM_17)
    }
}

ksp {
    arg("room.schemaLocation", "$projectDir/schemas")
    arg("room.incremental", "true")
    arg("room.generateKotlin", "true")
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.core.splashscreen)
    implementation(libs.androidx.lifecycle.runtime.ktx)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.navigation.compose)
    implementation(libs.androidx.browser)
    implementation(libs.coil.compose)
    implementation(libs.coil.svg)

    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.ui.graphics)
    implementation(libs.androidx.compose.ui.tooling.preview)
    implementation(libs.androidx.compose.material3)
    implementation(libs.androidx.compose.material.icons.extended)
    debugImplementation(libs.androidx.compose.ui.tooling)

    implementation(libs.kotlinx.coroutines.android)
    implementation(libs.kotlinx.serialization.json)

    implementation(libs.retrofit)
    implementation(libs.retrofit.converter.kotlinx.serialization)
    implementation(libs.okhttp)
    implementation(libs.okhttp.logging.interceptor)

    implementation(libs.androidx.room.runtime)
    implementation(libs.androidx.room.ktx)
    ksp(libs.androidx.room.compiler)

    implementation(libs.androidx.security.crypto)

    implementation(platform(libs.firebase.bom))
    implementation(libs.firebase.messaging)

    implementation(libs.play.services.ads)
    implementation(libs.user.messaging.platform)

    implementation(libs.androidx.work.runtime.ktx)

    testImplementation(libs.junit4)
    testImplementation(libs.kotlinx.coroutines.test)
    testImplementation(libs.okhttp.mockwebserver)
    testImplementation(libs.androidx.work.testing)

    androidTestImplementation(libs.androidx.junit)
    androidTestImplementation(libs.androidx.espresso.core)
}
