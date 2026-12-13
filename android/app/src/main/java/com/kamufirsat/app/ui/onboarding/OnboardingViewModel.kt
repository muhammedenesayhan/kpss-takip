package com.kamufirsat.app.ui.onboarding

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.kamufirsat.app.core.preferences.AppPreferencesStore
import com.kamufirsat.app.core.preferences.LocalUserProfile
import com.kamufirsat.app.data.remote.dto.UserPreferenceUpdateRequestDto
import com.kamufirsat.app.data.repository.AuthRepository
import com.kamufirsat.app.data.repository.UserDataRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

/**
 * 2 adımlı ilk açılış (onboarding) ekranı durumu.
 *
 * - `step == 0`: Hoş geldiniz, 3 katmanlı kurum rehberi özeti ve bağımsız bilgilendirme feragatnamesi
 * - `step == 1`: İsteğe bağlı hızlı KPSS, puan ve il tercihleri
 */
data class OnboardingUiState(
    val step: Int = 0,
    val kpssType: String? = null,
    val kpssScoreInput: String = "",
    val preferredCity: String? = null,
    val includeNationwide: Boolean = true,
    val includeSpecial: Boolean = true,
    val isSaving: Boolean = false,
    val errorMessage: String? = null,
    val isCompleted: Boolean = false,
)

class OnboardingViewModel(
    private val appPreferencesStore: AppPreferencesStore,
    private val authRepository: AuthRepository,
    private val userDataRepository: UserDataRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow(buildInitialState(appPreferencesStore.localProfile.value))
    val uiState: StateFlow<OnboardingUiState> = _uiState.asStateFlow()

    fun nextStep() {
        _uiState.update { state ->
            state.copy(
                step = (state.step + 1).coerceAtMost(LAST_STEP),
                errorMessage = null,
            )
        }
    }

    fun previousStep() {
        _uiState.update { state ->
            state.copy(
                step = (state.step - 1).coerceAtLeast(FIRST_STEP),
                errorMessage = null,
            )
        }
    }

    fun updateKpssType(kpssType: String?) {
        val cleaned = kpssType?.trim()?.takeIf { it.isNotEmpty() }
        _uiState.update { it.copy(kpssType = cleaned, errorMessage = null) }
    }

    fun updateKpssScoreInput(input: String) {
        if (input.length <= 6 && input.all { it.isDigit() || it == '.' || it == ',' }) {
            _uiState.update { it.copy(kpssScoreInput = input, errorMessage = null) }
        }
    }

    fun updatePreferredCity(city: String?) {
        val cleaned = city?.trim()?.takeIf { it.isNotEmpty() }
        _uiState.update { it.copy(preferredCity = cleaned, errorMessage = null) }
    }

    fun updateIncludeNationwide(include: Boolean) {
        _uiState.update { it.copy(includeNationwide = include) }
    }

    fun updateIncludeSpecial(include: Boolean) {
        _uiState.update { it.copy(includeSpecial = include) }
    }

    fun skipOnboarding(onDone: () -> Unit = {}) {
        appPreferencesStore.setOnboardingCompleted(true)
        _uiState.update { it.copy(isSaving = false, errorMessage = null, isCompleted = true) }
        onDone()
    }

    fun saveAndFinish(onDone: () -> Unit = {}) {
        val current = _uiState.value
        if (current.isSaving) return

        val trimmedScore = current.kpssScoreInput.trim()
        val parsedScore: Double? = if (trimmedScore.isEmpty()) {
            null
        } else {
            val numeric = trimmedScore.replace(',', '.').toDoubleOrNull()
            if (numeric == null || numeric < 0.0 || numeric > 100.0) {
                _uiState.update {
                    it.copy(errorMessage = "KPSS puanı 0 ile 100 arasında geçerli bir sayı olmalıdır.")
                }
                return
            }
            numeric
        }

        val profile = LocalUserProfile(
            kpssType = current.kpssType?.trim()?.takeIf { it.isNotEmpty() },
            kpssScore = parsedScore,
            preferredCity = current.preferredCity?.trim()?.takeIf { it.isNotEmpty() },
            includeNationwide = current.includeNationwide,
            includeSpecial = current.includeSpecial,
        )

        // Yerel profil ve tamamlanma bayrağı her koşulda kaydedilir (ağ hatası engellemez).
        appPreferencesStore.saveLocalProfile(profile)
        appPreferencesStore.setOnboardingCompleted(true)

        if (!authRepository.isLoggedIn()) {
            _uiState.update { it.copy(isSaving = false, errorMessage = null, isCompleted = true) }
            onDone()
            return
        }

        _uiState.update { it.copy(isSaving = true, errorMessage = null) }
        viewModelScope.launch {
            try {
                val request = UserPreferenceUpdateRequestDto(
                    cities = listOfNotNull(profile.preferredCity),
                    kpssTypes = profile.kpssType?.let { listOf(it) } ?: listOf("P94", "NONE"),
                    userKpssScore = profile.kpssScore,
                    includeSpecialConditions = profile.includeSpecial,
                )
                userDataRepository.updatePreferences(request)
            } catch (_: Exception) {
                // Best-effort senkronizasyon: ağ hatası yerel onboarding tamamlanmasını engellemez.
            } finally {
                _uiState.update { it.copy(isSaving = false, isCompleted = true) }
                onDone()
            }
        }
    }

    private fun buildInitialState(profile: LocalUserProfile): OnboardingUiState = OnboardingUiState(
        step = FIRST_STEP,
        kpssType = profile.kpssType,
        kpssScoreInput = profile.kpssScore?.toString()?.removeSuffix(".0").orEmpty(),
        preferredCity = profile.preferredCity,
        includeNationwide = profile.includeNationwide,
        includeSpecial = profile.includeSpecial,
    )

    companion object {
        private const val FIRST_STEP = 0
        private const val LAST_STEP = 1

        fun factory(
            appPreferencesStore: AppPreferencesStore,
            authRepository: AuthRepository,
            userDataRepository: UserDataRepository,
        ): ViewModelProvider.Factory = object : ViewModelProvider.Factory {
            @Suppress("UNCHECKED_CAST")
            override fun <T : ViewModel> create(modelClass: Class<T>): T =
                OnboardingViewModel(
                    appPreferencesStore = appPreferencesStore,
                    authRepository = authRepository,
                    userDataRepository = userDataRepository,
                ) as T
        }
    }
}
