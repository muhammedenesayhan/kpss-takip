package com.kamufirsat.app.ui.notifications

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.kamufirsat.app.core.network.ApiResult
import com.kamufirsat.app.core.util.ListingFormatters
import com.kamufirsat.app.data.local.entity.NotificationEntity
import com.kamufirsat.app.data.repository.AuthRepository
import com.kamufirsat.app.data.repository.UserDataRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class NotificationsUiState(
    val isLoggedIn: Boolean = false,
    val items: List<NotificationEntity> = emptyList(),
    val isRefreshing: Boolean = false,
    val isOfflineFallback: Boolean = false,
    val errorMessage: String? = null,
)

class NotificationsViewModel(
    private val userDataRepository: UserDataRepository,
    private val authRepository: AuthRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow(
        NotificationsUiState(isLoggedIn = authRepository.isLoggedIn()),
    )
    val uiState: StateFlow<NotificationsUiState> = _uiState.asStateFlow()

    init {
        viewModelScope.launch {
            userDataRepository.observeNotifications().collect { list ->
                _uiState.update { it.copy(items = list) }
            }
        }

        viewModelScope.launch {
            authRepository.isLoggedInFlow.collect { loggedIn ->
                _uiState.update { it.copy(isLoggedIn = loggedIn, errorMessage = null) }
                if (loggedIn) {
                    refresh()
                }
            }
        }
    }

    fun refresh() {
        if (!authRepository.refreshAuthState()) {
            _uiState.update { it.copy(isLoggedIn = false, isRefreshing = false) }
            return
        }
        _uiState.update { it.copy(isRefreshing = true, errorMessage = null) }
        viewModelScope.launch {
            when (val result = userDataRepository.syncNotifications(page = 1, limit = 30)) {
                is ApiResult.Success -> {
                    _uiState.update { it.copy(isRefreshing = false, isOfflineFallback = false, errorMessage = null) }
                }
                is ApiResult.NetworkError -> {
                    _uiState.update { state ->
                        state.copy(
                            isRefreshing = false,
                            isOfflineFallback = true,
                            errorMessage = if (state.items.isEmpty()) result.message else null,
                        )
                    }
                }
                is ApiResult.Error -> {
                    _uiState.update { state ->
                        state.copy(
                            isRefreshing = false,
                            isOfflineFallback = state.items.isNotEmpty(),
                            errorMessage = ListingFormatters.formatApiError(result.error),
                        )
                    }
                }
            }
        }
    }

    companion object {
        fun factory(
            userDataRepository: UserDataRepository,
            authRepository: AuthRepository,
        ): ViewModelProvider.Factory = object : ViewModelProvider.Factory {
            @Suppress("UNCHECKED_CAST")
            override fun <T : ViewModel> create(modelClass: Class<T>): T =
                NotificationsViewModel(userDataRepository, authRepository) as T
        }
    }
}
