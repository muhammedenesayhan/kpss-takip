package com.kamufirsat.app.ui.auth

import com.kamufirsat.app.core.network.NetworkFactory
import com.kamufirsat.app.core.security.SessionEventBus
import com.kamufirsat.app.core.security.StoredSession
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
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import java.util.concurrent.TimeUnit

@OptIn(ExperimentalCoroutinesApi::class)
class PasswordResetAndVerificationViewModelTest {

    @get:Rule
    val mainDispatcherRule = MainDispatcherRule()

    private lateinit var server: MockWebServer
    private lateinit var tokenStore: InMemoryTokenStore
    private lateinit var authRepository: AuthRepository
    private lateinit var userDataRepository: UserDataRepository
    private lateinit var listingsRepository: ListingsRepository

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
        tokenStore = InMemoryTokenStore()
        val eventBus = SessionEventBus()
        val bookmarkDao = FakeBookmarkDao()
        val prefDao = FakePreferenceDao()
        val notifDao = FakeNotificationDao()
        val listingDao = FakeListingDao()

        val bundle = NetworkFactory.create(
            baseUrl = server.url("/").toString(),
            tokenStore = tokenStore,
            sessionEventBus = eventBus,
            isDebug = false,
        )
        authRepository = AuthRepository(
            bundle.authApi,
            bundle.userApi,
            tokenStore,
            eventBus,
            bookmarkDao,
            prefDao,
            notifDao,
            listingDao,
        )
        userDataRepository = UserDataRepository(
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
        listingsRepository = ListingsRepository(
            bundle.listingsApi,
            listingDao,
            FakeSyncMetadataDao(),
            bundle.json,
        )
    }

    @After
    fun tearDown() {
        server.shutdown()
    }

    private suspend fun awaitUntil(timeoutMs: Long = 5_000L, predicate: () -> Boolean) {
        val deadline = System.currentTimeMillis() + timeoutMs
        while (!predicate() && System.currentTimeMillis() < deadline) {
            delay(15L)
        }
        assertTrue("Beklenen durum ${timeoutMs}ms içinde oluşmadı", predicate())
    }

    @Test
    fun passwordResetFlowBlocksWeakNewPasswordLocallyAndCompletesOnValidConfirm() = runBlocking {
        val vm = AuthViewModel(authRepository)
        vm.openForgotPassword()
        vm.onEmailChanged("aday@example.com")

        // Adım 1: Sıfırlama kodu iste
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody("""{"message":"Eğer bu e-posta adresi sistemde kayıtlıysa, şifre sıfırlama talimatları gönderilmiştir."}"""),
        )
        vm.submitPasswordResetRequest()
        val req1 = server.takeRequest(5, TimeUnit.SECONDS)
        assertNotNull(req1)
        assertEquals("/api/v1/auth/password-reset/request", req1!!.path)
        awaitUntil { vm.uiState.value.resetStep == PasswordResetStep.CONFIRM_TOKEN && !vm.uiState.value.isSubmitting }

        // Adım 2: Zayıf yeni parola istemcide engellenir (ek HTTP isteği atılmaz)
        vm.onResetTokenChanged("VALID_RESET_TOKEN_12345")
        vm.onPasswordChanged("zayif")
        vm.submitPasswordResetConfirm()
        assertFalse(vm.uiState.value.passwordValidation.isValid)
        assertNotNull(vm.uiState.value.errorMessage)
        assertEquals(1, server.requestCount)

        // Güçlü yeni parola ile onay -> LOGIN moduna döner
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody("""{"message":"Parolanız başarıyla güncellendi.","revoked_sessions":2}"""),
        )
        vm.onPasswordChanged("YeniGucluParola2026")
        vm.submitPasswordResetConfirm()

        val req2 = server.takeRequest(5, TimeUnit.SECONDS)
        assertNotNull(req2)
        assertEquals("/api/v1/auth/password-reset/confirm", req2!!.path)
        awaitUntil { vm.uiState.value.mode == AuthMode.LOGIN && !vm.uiState.value.isSubmitting }
        assertNotNull(vm.uiState.value.infoMessage)
    }

    @Test
    fun settingsViewModelRequestsAndConfirmsEmailVerification() = runBlocking {
        tokenStore.saveSession(
            StoredSession(
                accessToken = "jwt-access-verify",
                refreshToken = "jwt-refresh-verify",
                userId = "usr-verify",
                userRole = "user",
            ),
        )
        authRepository.refreshAuthState()

        val settingsVm = SettingsViewModel(
            authRepository = authRepository,
            userDataRepository = userDataRepository,
            listingsRepository = listingsRepository,
            autoLoad = false,
        )

        // Profili doğrulanmamış olarak yükle
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody(
                    """
                    {
                      "id": "usr-verify",
                      "email": "aday@example.com",
                      "full_name": "Aday",
                      "role": "user",
                      "is_active": true,
                      "is_verified": false,
                      "created_at": "2026-12-13T09:00:00Z",
                      "updated_at": "2026-12-13T09:00:00Z"
                    }
                    """.trimIndent(),
                ),
        )
        server.enqueue(MockResponse().setResponseCode(200).setBody("""{"sessions":[],"total":0}"""))
        server.enqueue(MockResponse().setResponseCode(200).setBody("""{"cities":[],"kpss_types":["P94","NONE"]}"""))
        settingsVm.loadAccountData()
        awaitUntil { settingsVm.uiState.value.profile != null }
        assertFalse(settingsVm.uiState.value.profile!!.isVerified)

        // 1) Doğrulama kodu iste
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody("""{"message":"E-posta doğrulama talimatları gönderildi.","already_verified":false}"""),
        )
        settingsVm.requestEmailVerification()
        awaitUntil { !settingsVm.uiState.value.isSaving && settingsVm.uiState.value.statusMessage != null }

        // 2) Kodu onayla -> profil isVerified = true olmalı
        server.enqueue(
            MockResponse()
                .setResponseCode(200)
                .setBody("""{"message":"E-posta adresiniz başarıyla doğrulandı.","already_verified":true}"""),
        )
        settingsVm.confirmEmailVerification("VALID_VERIFY_TOKEN_9876")
        awaitUntil { settingsVm.uiState.value.profile?.isVerified == true && !settingsVm.uiState.value.isSaving }
        assertTrue(settingsVm.uiState.value.profile!!.isVerified)
    }
}
