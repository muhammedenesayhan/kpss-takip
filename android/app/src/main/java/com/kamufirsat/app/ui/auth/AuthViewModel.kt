package com.kamufirsat.app.ui.auth

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.kamufirsat.app.core.network.ApiResult
import com.kamufirsat.app.core.util.ListingFormatters
import com.kamufirsat.app.core.util.PasswordValidationResult
import com.kamufirsat.app.core.util.PasswordValidator
import com.kamufirsat.app.data.remote.dto.RegisterRequestDto
import com.kamufirsat.app.data.repository.AuthRepository
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

enum class AuthMode {
    LOGIN,
    REGISTER,
}

data class AuthUiState(
    val mode: AuthMode = AuthMode.LOGIN,
    val email: String = "",
    val password: String = "",
    val fullName: String = "",
    val kpssScoreType: String? = "P94",
    val kpssScoreInput: String = "",
    val preferredCity: String? = null,
    val passwordValidation: PasswordValidationResult = PasswordValidator.validate(""),
    val isSubmitting: Boolean = false,
    val errorMessage: String? = null,
    val retryAfterSeconds: Long? = null,
    val infoMessage: String? = null,
)

sealed interface AuthUiEvent {
    data object Authenticated : AuthUiEvent
    data class ShowMessage(val message: String) : AuthUiEvent
}

class AuthViewModel(
    private val authRepository: AuthRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow(AuthUiState())
    val uiState: StateFlow<AuthUiState> = _uiState.asStateFlow()

    private val _events = MutableSharedFlow<AuthUiEvent>(extraBufferCapacity = 4)
    val events: SharedFlow<AuthUiEvent> = _events.asSharedFlow()

    fun setMode(mode: AuthMode) {
        _uiState.update {
            it.copy(
                mode = mode,
                errorMessage = null,
                retryAfterSeconds = null,
                infoMessage = null,
            )
        }
    }

    fun onEmailChanged(value: String) {
        _uiState.update { it.copy(email = value, errorMessage = null, retryAfterSeconds = null) }
    }

    fun onPasswordChanged(value: String) {
        _uiState.update {
            it.copy(
                password = value,
                passwordValidation = PasswordValidator.validate(value),
                errorMessage = null,
                retryAfterSeconds = null,
            )
        }
    }

    fun onFullNameChanged(value: String) {
        _uiState.update { it.copy(fullName = value, errorMessage = null) }
    }

    fun onKpssTypeChanged(value: String?) {
        _uiState.update { it.copy(kpssScoreType = value) }
    }

    fun onKpssScoreChanged(value: String) {
        if (value.length <= 6 && value.all { it.isDigit() || it == '.' || it == ',' }) {
            _uiState.update { it.copy(kpssScoreInput = value) }
        }
    }

    fun onPreferredCityChanged(value: String?) {
        _uiState.update { it.copy(preferredCity = value) }
    }

    fun submit() {
        when (_uiState.value.mode) {
            AuthMode.LOGIN -> submitLogin()
            AuthMode.REGISTER -> submitRegister()
        }
    }

    fun submitLogin() {
        val state = _uiState.value
        val email = state.email.trim()
        if (!PasswordValidator.isValidEmail(email)) {
            _uiState.update { it.copy(errorMessage = "Lütfen geçerli bir e-posta adresi girin.") }
            return
        }
        if (state.password.isEmpty()) {
            _uiState.update { it.copy(errorMessage = "Lütfen parolanızı girin.") }
            return
        }

        _uiState.update {
            it.copy(isSubmitting = true, errorMessage = null, retryAfterSeconds = null, infoMessage = null)
        }
        viewModelScope.launch {
            when (val result = authRepository.login(email = email, password = state.password)) {
                is ApiResult.Success -> {
                    _uiState.update {
                        it.copy(
                            isSubmitting = false,
                            password = "",
                            passwordValidation = PasswordValidator.validate(""),
                            errorMessage = null,
                        )
                    }
                    _events.tryEmit(AuthUiEvent.ShowMessage("Hoş geldiniz, ${result.data.user.fullName}!"))
                    _events.tryEmit(AuthUiEvent.Authenticated)
                }
                is ApiResult.Error -> {
                    _uiState.update {
                        it.copy(
                            isSubmitting = false,
                            errorMessage = ListingFormatters.formatApiError(result.error),
                            retryAfterSeconds = result.error.retryAfterSeconds,
                        )
                    }
                }
                is ApiResult.NetworkError -> {
                    _uiState.update {
                        it.copy(
                            isSubmitting = false,
                            errorMessage = result.message,
                            retryAfterSeconds = null,
                        )
                    }
                }
            }
        }
    }

    fun submitRegister() {
        val state = _uiState.value
        val email = state.email.trim()
        val fullName = state.fullName.trim()

        if (fullName.length < 2) {
            _uiState.update { it.copy(errorMessage = "Ad soyad en az 2 karakter olmalıdır.") }
            return
        }
        if (!PasswordValidator.isValidEmail(email)) {
            _uiState.update { it.copy(errorMessage = "Lütfen geçerli bir e-posta adresi girin.") }
            return
        }
        val pwValidation = PasswordValidator.validate(state.password)
        if (!pwValidation.isValid) {
            _uiState.update {
                it.copy(
                    passwordValidation = pwValidation,
                    errorMessage = pwValidation.errorMessage,
                )
            }
            return
        }

        val parsedScore = state.kpssScoreInput.replace(',', '.').toDoubleOrNull()
        if (state.kpssScoreInput.isNotBlank() && (parsedScore == null || parsedScore !in 0.0..100.0)) {
            _uiState.update { it.copy(errorMessage = "KPSS puanı 0 ile 100 arasında olmalıdır.") }
            return
        }

        _uiState.update {
            it.copy(isSubmitting = true, errorMessage = null, retryAfterSeconds = null, infoMessage = null)
        }
        viewModelScope.launch {
            val request = RegisterRequestDto(
                email = email,
                password = state.password,
                fullName = fullName,
                kpssScoreType = state.kpssScoreType,
                kpssScore = parsedScore,
                preferredCity = state.preferredCity?.takeIf { it.isNotBlank() },
            )
            when (val result = authRepository.register(request)) {
                is ApiResult.Success -> {
                    _uiState.update {
                        it.copy(
                            isSubmitting = false,
                            mode = AuthMode.LOGIN,
                            password = "",
                            passwordValidation = PasswordValidator.validate(""),
                            errorMessage = null,
                            infoMessage = "Hesabınız oluşturuldu. Şimdi e-posta ve parolanızla giriş yapabilirsiniz.",
                        )
                    }
                    _events.tryEmit(AuthUiEvent.ShowMessage("Kayıt tamamlandı! Giriş yapabilirsiniz."))
                }
                is ApiResult.Error -> {
                    _uiState.update {
                        it.copy(
                            isSubmitting = false,
                            errorMessage = ListingFormatters.formatApiError(result.error),
                            retryAfterSeconds = result.error.retryAfterSeconds,
                        )
                    }
                }
                is ApiResult.NetworkError -> {
                    _uiState.update {
                        it.copy(
                            isSubmitting = false,
                            errorMessage = result.message,
                        )
                    }
                }
            }
        }
    }

    companion object {
        fun factory(authRepository: AuthRepository): ViewModelProvider.Factory =
            object : ViewModelProvider.Factory {
                @Suppress("UNCHECKED_CAST")
                override fun <T : ViewModel> create(modelClass: Class<T>): T =
                    AuthViewModel(authRepository) as T
            }
    }
}
