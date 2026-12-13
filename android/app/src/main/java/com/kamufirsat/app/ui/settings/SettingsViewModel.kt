package com.kamufirsat.app.ui.settings

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.kamufirsat.app.core.network.ApiResult
import com.kamufirsat.app.core.preferences.AccentPalette
import com.kamufirsat.app.core.preferences.AppPreferencesStore
import com.kamufirsat.app.core.preferences.InMemoryAppPreferencesStore
import com.kamufirsat.app.core.preferences.ThemeMode
import com.kamufirsat.app.core.util.ListingFormatters
import com.kamufirsat.app.core.util.PasswordValidator
import com.kamufirsat.app.data.local.entity.PreferenceEntity
import com.kamufirsat.app.data.remote.dto.MetaResponseDto
import com.kamufirsat.app.data.remote.dto.SessionItemDto
import com.kamufirsat.app.data.remote.dto.UserPreferenceUpdateRequestDto
import com.kamufirsat.app.data.remote.dto.UserProfileUpdateRequestDto
import com.kamufirsat.app.data.remote.dto.UserPublicDto
import com.kamufirsat.app.data.repository.AuthRepository
import com.kamufirsat.app.data.repository.ListingsRepository
import com.kamufirsat.app.data.repository.UserDataRepository
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class SettingsUiState(
    val isLoggedIn: Boolean = false,
    val themeMode: ThemeMode = ThemeMode.SYSTEM,
    val accentPalette: AccentPalette = AccentPalette.CIVIC_COBALT,
    val profile: UserPublicDto? = null,
    val sessions: List<SessionItemDto> = emptyList(),
    val preference: PreferenceEntity? = null,
    val meta: MetaResponseDto? = null,
    val isLoading: Boolean = false,
    val isSaving: Boolean = false,
    val errorMessage: String? = null,
    val statusMessage: String? = null,
)

sealed interface SettingsUiEvent {
    data class ShowMessage(val message: String) : SettingsUiEvent
    data object AccountDeleted : SettingsUiEvent
}

class SettingsViewModel(
    private val authRepository: AuthRepository,
    private val userDataRepository: UserDataRepository,
    private val listingsRepository: ListingsRepository,
    autoLoad: Boolean = true,
    private val appPreferencesStore: AppPreferencesStore = InMemoryAppPreferencesStore(),
) : ViewModel() {

    private val _uiState = MutableStateFlow(
        SettingsUiState(
            isLoggedIn = authRepository.isLoggedIn(),
            themeMode = appPreferencesStore.themeMode.value,
            accentPalette = appPreferencesStore.accentPalette.value,
        ),
    )
    val uiState: StateFlow<SettingsUiState> = _uiState.asStateFlow()

    private val _events = MutableSharedFlow<SettingsUiEvent>(extraBufferCapacity = 4)
    val events: SharedFlow<SettingsUiEvent> = _events.asSharedFlow()

    init {
        viewModelScope.launch {
            appPreferencesStore.themeMode.collect { mode ->
                _uiState.update { it.copy(themeMode = mode) }
            }
        }

        viewModelScope.launch {
            appPreferencesStore.accentPalette.collect { palette ->
                _uiState.update { it.copy(accentPalette = palette) }
            }
        }

        viewModelScope.launch {
            userDataRepository.observePreferences().collect { pref ->
                _uiState.update { it.copy(preference = pref) }
            }
        }

        viewModelScope.launch {
            authRepository.isLoggedInFlow.collect { loggedIn ->
                _uiState.update { state ->
                    if (loggedIn) {
                        state.copy(isLoggedIn = true)
                    } else {
                        state.copy(
                            isLoggedIn = false,
                            profile = null,
                            sessions = emptyList(),
                        )
                    }
                }
                if (loggedIn && autoLoad) {
                    loadAccountData()
                }
            }
        }

        if (autoLoad) {
            loadMeta()
            if (authRepository.isLoggedIn()) {
                loadAccountData()
            }
        }
    }

    fun setThemeMode(mode: ThemeMode) {
        appPreferencesStore.setThemeMode(mode)
    }

    fun setAccentPalette(palette: AccentPalette) {
        appPreferencesStore.setAccentPalette(palette)
    }

    fun refreshAll() {
        loadMeta()
        if (authRepository.refreshAuthState()) {
            loadAccountData()
        }
    }

    fun loadMeta() {
        viewModelScope.launch {
            when (val result = listingsRepository.fetchMeta()) {
                is ApiResult.Success -> _uiState.update { it.copy(meta = result.data) }
                is ApiResult.Error -> Unit
                is ApiResult.NetworkError -> Unit
            }
        }
    }

    fun loadAccountData() {
        if (!authRepository.refreshAuthState()) return
        _uiState.update { it.copy(isLoading = true, errorMessage = null) }
        viewModelScope.launch {
            val profileRes = authRepository.getProfile()
            val sessionsRes = authRepository.getSessions()
            val prefRes = userDataRepository.syncPreferences()

            _uiState.update { state ->
                state.copy(
                    isLoading = false,
                    profile = (profileRes as? ApiResult.Success)?.data ?: state.profile,
                    sessions = (sessionsRes as? ApiResult.Success)?.data?.sessions ?: state.sessions,
                    preference = (prefRes as? ApiResult.Success)?.data ?: state.preference,
                    errorMessage = when (profileRes) {
                        is ApiResult.Error -> ListingFormatters.formatApiError(profileRes.error)
                        is ApiResult.NetworkError -> profileRes.message
                        else -> null
                    },
                )
            }
        }
    }

    fun updateProfile(
        fullName: String,
        kpssScoreType: String?,
        kpssScore: Double?,
        preferredCity: String?,
    ) {
        val trimmedName = fullName.trim()
        if (trimmedName.length < 2) {
            _events.tryEmit(SettingsUiEvent.ShowMessage("Ad soyad en az 2 karakter olmalıdır."))
            return
        }
        _uiState.update { it.copy(isSaving = true, errorMessage = null) }
        viewModelScope.launch {
            val request = UserProfileUpdateRequestDto(
                fullName = trimmedName,
                kpssScoreType = kpssScoreType,
                kpssScore = kpssScore,
                preferredCity = preferredCity?.takeIf { it.isNotBlank() },
            )
            when (val result = authRepository.updateProfile(request)) {
                is ApiResult.Success -> {
                    _uiState.update { it.copy(isSaving = false, profile = result.data) }
                    _events.tryEmit(SettingsUiEvent.ShowMessage("Profil bilgileriniz güncellendi."))
                }
                is ApiResult.Error -> {
                    val msg = ListingFormatters.formatApiError(result.error)
                    _uiState.update { it.copy(isSaving = false, errorMessage = msg) }
                    _events.tryEmit(SettingsUiEvent.ShowMessage(msg))
                }
                is ApiResult.NetworkError -> {
                    _uiState.update { it.copy(isSaving = false, errorMessage = result.message) }
                    _events.tryEmit(SettingsUiEvent.ShowMessage(result.message))
                }
            }
        }
    }

    fun requestEmailVerification() {
        if (!authRepository.refreshAuthState()) return
        _uiState.update { it.copy(isSaving = true, errorMessage = null, statusMessage = null) }
        viewModelScope.launch {
            when (val result = authRepository.requestEmailVerification()) {
                is ApiResult.Success -> {
                    val alreadyVerified = result.data.alreadyVerified == true
                    _uiState.update { state ->
                        state.copy(
                            isSaving = false,
                            profile = if (alreadyVerified) state.profile?.copy(isVerified = true) else state.profile,
                            statusMessage = result.data.message,
                        )
                    }
                    _events.tryEmit(SettingsUiEvent.ShowMessage(result.data.message))
                }
                is ApiResult.Error -> {
                    val msg = ListingFormatters.formatApiError(result.error)
                    _uiState.update { it.copy(isSaving = false, errorMessage = msg) }
                    _events.tryEmit(SettingsUiEvent.ShowMessage(msg))
                }
                is ApiResult.NetworkError -> {
                    _uiState.update { it.copy(isSaving = false, errorMessage = result.message) }
                    _events.tryEmit(SettingsUiEvent.ShowMessage(result.message))
                }
            }
        }
    }

    fun confirmEmailVerification(token: String) {
        val cleaned = token.trim()
        if (cleaned.length < 6) {
            val msg = "Lütfen geçerli bir doğrulama kodu girin."
            _uiState.update { it.copy(errorMessage = msg) }
            _events.tryEmit(SettingsUiEvent.ShowMessage(msg))
            return
        }
        _uiState.update { it.copy(isSaving = true, errorMessage = null, statusMessage = null) }
        viewModelScope.launch {
            when (val result = authRepository.confirmEmailVerification(cleaned)) {
                is ApiResult.Success -> {
                    _uiState.update { state ->
                        state.copy(
                            isSaving = false,
                            profile = state.profile?.copy(isVerified = true),
                            statusMessage = result.data.message,
                        )
                    }
                    _events.tryEmit(SettingsUiEvent.ShowMessage(result.data.message))
                }
                is ApiResult.Error -> {
                    val msg = ListingFormatters.formatApiError(result.error)
                    _uiState.update { it.copy(isSaving = false, errorMessage = msg) }
                    _events.tryEmit(SettingsUiEvent.ShowMessage(msg))
                }
                is ApiResult.NetworkError -> {
                    _uiState.update { it.copy(isSaving = false, errorMessage = result.message) }
                    _events.tryEmit(SettingsUiEvent.ShowMessage(result.message))
                }
            }
        }
    }

    fun changePassword(currentPassword: String, newPassword: String) {
        if (currentPassword.isEmpty()) {
            _events.tryEmit(SettingsUiEvent.ShowMessage("Mevcut parolanızı girin."))
            return
        }
        val validation = PasswordValidator.validate(newPassword)
        if (!validation.isValid) {
            val msg = validation.errorMessage ?: "Yeni parola güvenlik kurallarını karşılamıyor."
            _uiState.update { it.copy(errorMessage = msg) }
            _events.tryEmit(SettingsUiEvent.ShowMessage(msg))
            return
        }
        _uiState.update { it.copy(isSaving = true, errorMessage = null) }
        viewModelScope.launch {
            when (val result = authRepository.changePassword(currentPassword, newPassword)) {
                is ApiResult.Success -> {
                    _uiState.update { it.copy(isSaving = false) }
                    val revoked = result.data.revokedOtherSessions
                    _events.tryEmit(
                        SettingsUiEvent.ShowMessage(
                            "Parolanız değiştirildi (diğer $revoked oturum sonlandırıldı).",
                        ),
                    )
                    loadAccountData()
                }
                is ApiResult.Error -> {
                    val msg = ListingFormatters.formatApiError(result.error)
                    _uiState.update { it.copy(isSaving = false, errorMessage = msg) }
                    _events.tryEmit(SettingsUiEvent.ShowMessage(msg))
                }
                is ApiResult.NetworkError -> {
                    _uiState.update { it.copy(isSaving = false, errorMessage = result.message) }
                    _events.tryEmit(SettingsUiEvent.ShowMessage(result.message))
                }
            }
        }
    }

    fun revokeSession(sessionId: String) {
        viewModelScope.launch {
            when (val result = authRepository.revokeSession(sessionId)) {
                is ApiResult.Success -> {
                    _events.tryEmit(SettingsUiEvent.ShowMessage("Seçili oturum sonlandırıldı."))
                    val updated = authRepository.getSessions()
                    if (updated is ApiResult.Success) {
                        _uiState.update { it.copy(sessions = updated.data.sessions) }
                    }
                }
                is ApiResult.Error -> _events.tryEmit(SettingsUiEvent.ShowMessage(ListingFormatters.formatApiError(result.error)))
                is ApiResult.NetworkError -> _events.tryEmit(SettingsUiEvent.ShowMessage(result.message))
            }
        }
    }

    fun logout(allDevices: Boolean) {
        _uiState.update { it.copy(isSaving = true) }
        viewModelScope.launch {
            authRepository.logout(allDevices = allDevices)
            _uiState.update {
                it.copy(
                    isSaving = false,
                    isLoggedIn = false,
                    profile = null,
                    sessions = emptyList(),
                    errorMessage = null,
                )
            }
            _events.tryEmit(
                SettingsUiEvent.ShowMessage(
                    if (allDevices) "Tüm cihazlardan çıkış yapıldı." else "Çıkış yapıldı.",
                ),
            )
        }
    }

    fun savePreferences(request: UserPreferenceUpdateRequestDto) {
        _uiState.update { it.copy(isSaving = true, errorMessage = null) }
        viewModelScope.launch {
            when (val result = userDataRepository.updatePreferences(request)) {
                is ApiResult.Success -> {
                    _uiState.update { it.copy(isSaving = false, preference = result.data) }
                    _events.tryEmit(SettingsUiEvent.ShowMessage("Bildirim ve filtre tercihleriniz kaydedildi."))
                }
                is ApiResult.Error -> {
                    val msg = ListingFormatters.formatApiError(result.error)
                    _uiState.update { it.copy(isSaving = false, errorMessage = msg) }
                    _events.tryEmit(SettingsUiEvent.ShowMessage(msg))
                }
                is ApiResult.NetworkError -> {
                    _uiState.update { it.copy(isSaving = false, errorMessage = result.message) }
                    _events.tryEmit(SettingsUiEvent.ShowMessage(result.message))
                }
            }
        }
    }

    /**
     * KVKK İşlem 1: Cihaz ve push bildirim geçmişini siler.
     * Kullanıcı hesabı, favoriler, tercihler ve aktif JWT oturumu KORUNUR.
     */
    fun deleteMyDevices() {
        _uiState.update { it.copy(isSaving = true, errorMessage = null, statusMessage = null) }
        viewModelScope.launch {
            when (val result = userDataRepository.deleteMyDevices(allDevices = true)) {
                is ApiResult.Success -> {
                    val data = result.data
                    val msg = "${data.deletedDevices} cihaz ve ${data.deletedDeliveries} bildirim kaydı silindi. " +
                        "Hesabınız ve oturumunuz korunmaya devam ediyor."
                    _uiState.update {
                        it.copy(
                            isSaving = false,
                            isLoggedIn = authRepository.isLoggedIn(),
                            statusMessage = msg,
                        )
                    }
                    _events.tryEmit(SettingsUiEvent.ShowMessage(msg))
                }
                is ApiResult.Error -> {
                    val msg = ListingFormatters.formatApiError(result.error)
                    _uiState.update { it.copy(isSaving = false, errorMessage = msg) }
                    _events.tryEmit(SettingsUiEvent.ShowMessage(msg))
                }
                is ApiResult.NetworkError -> {
                    _uiState.update { it.copy(isSaving = false, errorMessage = result.message) }
                    _events.tryEmit(SettingsUiEvent.ShowMessage(result.message))
                }
            }
        }
    }

    /**
     * KVKK İşlem 2: Hesabı kalıcı olarak siler (mevcut parola doğrulamalı).
     * Başarılı olursa TokenStore + yerel Room kullanıcı tabloları temizlenir ve çıkış yapılır.
     */
    fun deleteAccountPermanently(currentPassword: String) {
        if (currentPassword.isEmpty()) {
            val msg = "Hesabı silmek için mevcut parolanızı girmelisiniz."
            _uiState.update { it.copy(errorMessage = msg) }
            _events.tryEmit(SettingsUiEvent.ShowMessage(msg))
            return
        }
        _uiState.update { it.copy(isSaving = true, errorMessage = null, statusMessage = null) }
        viewModelScope.launch {
            when (val result = authRepository.deleteAccount(currentPassword)) {
                is ApiResult.Success -> {
                    val msg = result.data.message.ifBlank { "Hesabınız kalıcı olarak silindi." }
                    _uiState.update {
                        it.copy(
                            isSaving = false,
                            isLoggedIn = false,
                            profile = null,
                            sessions = emptyList(),
                            preference = null,
                            statusMessage = msg,
                        )
                    }
                    _events.tryEmit(SettingsUiEvent.ShowMessage(msg))
                    _events.tryEmit(SettingsUiEvent.AccountDeleted)
                }
                is ApiResult.Error -> {
                    val msg = ListingFormatters.formatApiError(result.error)
                    _uiState.update { it.copy(isSaving = false, errorMessage = msg) }
                    _events.tryEmit(SettingsUiEvent.ShowMessage(msg))
                }
                is ApiResult.NetworkError -> {
                    _uiState.update { it.copy(isSaving = false, errorMessage = result.message) }
                    _events.tryEmit(SettingsUiEvent.ShowMessage(result.message))
                }
            }
        }
    }

    companion object {
        fun factory(
            authRepository: AuthRepository,
            userDataRepository: UserDataRepository,
            listingsRepository: ListingsRepository,
            appPreferencesStore: AppPreferencesStore = InMemoryAppPreferencesStore(),
        ): ViewModelProvider.Factory = object : ViewModelProvider.Factory {
            @Suppress("UNCHECKED_CAST")
            override fun <T : ViewModel> create(modelClass: Class<T>): T =
                SettingsViewModel(
                    authRepository = authRepository,
                    userDataRepository = userDataRepository,
                    listingsRepository = listingsRepository,
                    appPreferencesStore = appPreferencesStore,
                ) as T
        }
    }
}
