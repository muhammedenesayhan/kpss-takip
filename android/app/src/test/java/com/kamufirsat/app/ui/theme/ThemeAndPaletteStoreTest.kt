package com.kamufirsat.app.ui.theme

import androidx.compose.ui.graphics.Color
import com.kamufirsat.app.core.network.NetworkFactory
import com.kamufirsat.app.core.preferences.AccentPalette
import com.kamufirsat.app.core.preferences.InMemoryAppPreferencesStore
import com.kamufirsat.app.core.preferences.ThemeMode
import com.kamufirsat.app.core.security.SessionEventBus
import com.kamufirsat.app.data.repository.AuthRepository
import com.kamufirsat.app.data.repository.ListingsRepository
import com.kamufirsat.app.data.repository.UserDataRepository
import com.kamufirsat.app.testutil.FakeBookmarkDao
import com.kamufirsat.app.testutil.FakeListingDao
import com.kamufirsat.app.testutil.FakeNotificationDao
import com.kamufirsat.app.testutil.FakePreferenceDao
import com.kamufirsat.app.testutil.FakeSyncMetadataDao
import com.kamufirsat.app.testutil.InMemoryTokenStore
import com.kamufirsat.app.testutil.MainDispatcherRule
import com.kamufirsat.app.ui.settings.SettingsViewModel
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class ThemeAndPaletteStoreTest {

    @get:Rule
    val mainDispatcherRule = MainDispatcherRule()

    private suspend fun awaitUntil(timeoutMs: Long = 3_000L, predicate: () -> Boolean) {
        val deadline = System.currentTimeMillis() + timeoutMs
        while (!predicate() && System.currentTimeMillis() < deadline) {
            delay(15L)
        }
        assertTrue("Beklenen durum ${timeoutMs}ms içinde oluşmadı", predicate())
    }

    @Test
    fun themeModeEnumSupportsAllFourModesIncludingAmoledBlackAndSafeFallback() {
        assertEquals(4, ThemeMode.entries.size)
        assertEquals(ThemeMode.SYSTEM, ThemeMode.fromKey("system"))
        assertEquals(ThemeMode.LIGHT, ThemeMode.fromKey("LIGHT"))
        assertEquals(ThemeMode.DARK, ThemeMode.fromKey(" dark "))
        assertEquals(ThemeMode.AMOLED_BLACK, ThemeMode.fromKey("amoled_black"))
        assertEquals(ThemeMode.AMOLED_BLACK, ThemeMode.fromKey("AMOLED_BLACK"))
        assertEquals(ThemeMode.SYSTEM, ThemeMode.fromKey(null))
        assertEquals(ThemeMode.SYSTEM, ThemeMode.fromKey("unknown_mode"))

        assertEquals(SurfaceMode.LIGHT, resolveSurfaceMode(ThemeMode.SYSTEM, systemDarkTheme = false))
        assertEquals(SurfaceMode.DARK, resolveSurfaceMode(ThemeMode.SYSTEM, systemDarkTheme = true))
        assertEquals(SurfaceMode.LIGHT, resolveSurfaceMode(ThemeMode.LIGHT, systemDarkTheme = true))
        assertEquals(SurfaceMode.DARK, resolveSurfaceMode(ThemeMode.DARK, systemDarkTheme = false))
        assertEquals(SurfaceMode.AMOLED_BLACK, resolveSurfaceMode(ThemeMode.AMOLED_BLACK, systemDarkTheme = false))
        assertEquals(SurfaceMode.AMOLED_BLACK, resolveSurfaceMode(ThemeMode.AMOLED_BLACK, systemDarkTheme = true))
    }

    @Test
    fun accentPaletteEnumSupportsAllFourCuratedPalettesAndPreviewSwatches() {
        assertEquals(4, AccentPalette.entries.size)
        assertEquals(AccentPalette.CIVIC_COBALT, AccentPalette.fromKey("civic_cobalt"))
        assertEquals(AccentPalette.EMERALD_TEAL, AccentPalette.fromKey("EMERALD_TEAL"))
        assertEquals(AccentPalette.EDITORIAL_SLATE, AccentPalette.fromKey(" editorial_slate "))
        assertEquals(AccentPalette.WARM_TERRACOTTA, AccentPalette.fromKey("warm_terracotta"))
        assertEquals(AccentPalette.CIVIC_COBALT, AccentPalette.fromKey(null))
        assertEquals(AccentPalette.CIVIC_COBALT, AccentPalette.fromKey("invalid"))

        AccentPalette.entries.forEach { palette ->
            assertTrue(palette.label.isNotBlank())
            assertTrue(palette.subtitle.isNotBlank())
            assertNotEquals(Color.Unspecified, palette.previewPrimary)
            assertNotEquals(Color.Unspecified, palette.previewSoft)
            assertNotEquals(Color.Unspecified, palette.previewAccent)
        }
    }

    @Test
    fun allTwelveSurfaceModeAndPaletteCombinationsBuildExpectedColorSchemes() {
        val pureBlack = Color(0xFF000000)

        SurfaceMode.entries.forEach { surfaceMode ->
            AccentPalette.entries.forEach { palette ->
                val scheme = resolveColorScheme(surfaceMode, palette)
                val extended = resolveExtendedColors(surfaceMode, palette)

                when (surfaceMode) {
                    SurfaceMode.AMOLED_BLACK -> {
                        assertEquals(
                            "AMOLED_BLACK zemin tam #000000 olmalıdır ($palette)",
                            pureBlack,
                            scheme.background,
                        )
                        assertEquals(KamuFirsatColors.AmoledSurface, scheme.surface)
                        assertEquals(KamuFirsatColors.AmoledBorderHairline, scheme.outlineVariant)
                        assertEquals(KamuFirsatColors.AmoledSurfaceElevated, extended.surfaceElevated)
                        assertTrue(extended.isPureBlack)
                        assertTrue(extended.isDark)
                    }
                    SurfaceMode.DARK -> {
                        assertEquals(KamuFirsatColors.DarkCanvas, scheme.background)
                        assertEquals(KamuFirsatColors.DarkSurface, scheme.surface)
                        assertFalse(extended.isPureBlack)
                        assertTrue(extended.isDark)
                    }
                    SurfaceMode.LIGHT -> {
                        val expectedCanvas = if (palette == AccentPalette.WARM_TERRACOTTA) {
                            KamuFirsatColors.WarmLightCanvas
                        } else {
                            KamuFirsatColors.LightCanvas
                        }
                        assertEquals(expectedCanvas, scheme.background)
                        assertEquals(Color(0xFFFFFFFF), scheme.surface)
                        assertFalse(extended.isPureBlack)
                        assertFalse(extended.isDark)
                    }
                }
            }
        }
    }

    @Test
    fun settingsViewModelPersistsAmoledBlackAndAccentPaletteChanges() = runBlocking {
        val store = InMemoryAppPreferencesStore(
            initialThemeMode = ThemeMode.SYSTEM,
            initialAccentPalette = AccentPalette.CIVIC_COBALT,
        )
        val tokenStore = InMemoryTokenStore()
        val eventBus = SessionEventBus()
        val listingDao = FakeListingDao()
        val bookmarkDao = FakeBookmarkDao()
        val prefDao = FakePreferenceDao()
        val notifDao = FakeNotificationDao()
        val bundle = NetworkFactory.create(
            baseUrl = "http://127.0.0.1:8000/",
            tokenStore = tokenStore,
            sessionEventBus = eventBus,
            isDebug = false,
        )
        val authRepo = AuthRepository(
            bundle.authApi,
            bundle.userApi,
            tokenStore,
            eventBus,
            bookmarkDao,
            prefDao,
            notifDao,
            listingDao,
        )
        val userDataRepo = UserDataRepository(
            bundle.bookmarksApi,
            bundle.preferencesApi,
            bundle.devicesApi,
            bundle.notificationsApi,
            bookmarkDao,
            prefDao,
            notifDao,
            listingDao,
            tokenStore,
            bundle.json,
        )
        val listingsRepo = ListingsRepository(
            bundle.listingsApi,
            listingDao,
            FakeSyncMetadataDao(),
            bundle.json,
        )

        val settingsVm = SettingsViewModel(
            authRepository = authRepo,
            userDataRepository = userDataRepo,
            listingsRepository = listingsRepo,
            autoLoad = false,
            appPreferencesStore = store,
        )

        assertEquals(ThemeMode.SYSTEM, settingsVm.uiState.value.themeMode)
        assertEquals(AccentPalette.CIVIC_COBALT, settingsVm.uiState.value.accentPalette)

        settingsVm.setThemeMode(ThemeMode.AMOLED_BLACK)
        awaitUntil { settingsVm.uiState.value.themeMode == ThemeMode.AMOLED_BLACK }
        assertEquals(ThemeMode.AMOLED_BLACK, store.themeMode.value)

        AccentPalette.entries.forEach { palette ->
            settingsVm.setAccentPalette(palette)
            awaitUntil { settingsVm.uiState.value.accentPalette == palette }
            assertEquals(palette, store.accentPalette.value)
        }
    }
}
