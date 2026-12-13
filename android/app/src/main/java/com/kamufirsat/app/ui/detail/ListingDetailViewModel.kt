package com.kamufirsat.app.ui.detail

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.kamufirsat.app.core.network.ApiResult
import com.kamufirsat.app.core.util.ListingFormatters
import com.kamufirsat.app.core.util.ListingReportReason
import com.kamufirsat.app.core.util.PositionBreakdownItem
import com.kamufirsat.app.data.local.entity.ListingEntity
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

data class ListingDetailUiState(
    val listing: ListingEntity? = null,
    val positions: List<PositionBreakdownItem> = emptyList(),
    val bookmarkNote: String = "",
    val isLoading: Boolean = true,
    val isOfflineFallback: Boolean = false,
    val errorMessage: String? = null,
    val isBookmarkBusy: Boolean = false,
    val isReporting: Boolean = false,
    val reportSubmitted: Boolean = false,
)

sealed interface ListingDetailEvent {
    data class ShowMessage(val message: String) : ListingDetailEvent
    data class RequireLogin(val message: String) : ListingDetailEvent
}

class ListingDetailViewModel(
    private val listingId: Int,
    private val listingsRepository: ListingsRepository,
    private val userDataRepository: UserDataRepository,
    private val authRepository: AuthRepository,
    autoLoad: Boolean = true,
) : ViewModel() {

    private val _uiState = MutableStateFlow(ListingDetailUiState())
    val uiState: StateFlow<ListingDetailUiState> = _uiState.asStateFlow()

    private val _events = MutableSharedFlow<ListingDetailEvent>(extraBufferCapacity = 4)
    val events: SharedFlow<ListingDetailEvent> = _events.asSharedFlow()

    init {
        viewModelScope.launch {
            listingsRepository.observeListingDetail(listingId).collect { entity ->
                if (entity != null) {
                    _uiState.update { state ->
                        state.copy(
                            listing = entity,
                            positions = ListingFormatters.parsePositions(entity.positionsJson),
                            isLoading = false,
                        )
                    }
                }
            }
        }
        viewModelScope.launch {
            val cachedBookmark = userDataRepository.getCachedBookmark(listingId)
            if (cachedBookmark != null) {
                _uiState.update { it.copy(bookmarkNote = cachedBookmark.note) }
            }
        }
        if (autoLoad) {
            refresh()
        }
    }

    fun refresh() {
        _uiState.update { it.copy(isLoading = it.listing == null, errorMessage = null) }
        viewModelScope.launch {
            when (val result = listingsRepository.refreshListingDetail(listingId)) {
                is ApiResult.Success -> {
                    val entity = result.data
                    val cachedBookmark = userDataRepository.getCachedBookmark(listingId)
                    _uiState.update { state ->
                        state.copy(
                            listing = entity,
                            positions = ListingFormatters.parsePositions(entity.positionsJson),
                            bookmarkNote = cachedBookmark?.note ?: state.bookmarkNote,
                            isLoading = false,
                            isOfflineFallback = false,
                            errorMessage = null,
                        )
                    }
                }
                is ApiResult.NetworkError -> {
                    val hasLocal = _uiState.value.listing != null
                    _uiState.update { state ->
                        state.copy(
                            isLoading = false,
                            isOfflineFallback = hasLocal,
                            errorMessage = if (hasLocal) null else result.message,
                        )
                    }
                }
                is ApiResult.Error -> {
                    val hasLocal = _uiState.value.listing != null
                    _uiState.update { state ->
                        state.copy(
                            isLoading = false,
                            isOfflineFallback = hasLocal,
                            errorMessage = if (hasLocal) null else ListingFormatters.formatApiError(result.error),
                        )
                    }
                }
            }
        }
    }

    fun saveBookmarkWithNote(note: String) {
        val current = _uiState.value.listing ?: return
        if (!authRepository.refreshAuthState()) {
            _events.tryEmit(ListingDetailEvent.RequireLogin("Favori ve kişisel not eklemek için giriş yapın."))
            return
        }
        _uiState.update { it.copy(isBookmarkBusy = true) }
        viewModelScope.launch {
            val trimmed = note.trim().take(500)
            val result = if (current.isBookmarked) {
                userDataRepository.updateBookmarkNote(listingId, trimmed)
            } else {
                userDataRepository.addBookmark(listingId, trimmed)
            }
            _uiState.update { it.copy(isBookmarkBusy = false) }
            when (result) {
                is ApiResult.Success -> {
                    _uiState.update { state ->
                        state.copy(
                            bookmarkNote = result.data.note,
                            listing = state.listing?.copy(isBookmarked = true),
                        )
                    }
                    _events.tryEmit(ListingDetailEvent.ShowMessage("Favori ve not kaydedildi."))
                }
                is ApiResult.Error -> {
                    if (result.error.isUnauthorized) {
                        _events.tryEmit(ListingDetailEvent.RequireLogin("Devam etmek için giriş yapın."))
                    } else {
                        _events.tryEmit(ListingDetailEvent.ShowMessage(ListingFormatters.formatApiError(result.error)))
                    }
                }
                is ApiResult.NetworkError -> {
                    _events.tryEmit(ListingDetailEvent.ShowMessage(result.message))
                }
            }
        }
    }

    fun removeBookmark() {
        if (!authRepository.refreshAuthState()) {
            _events.tryEmit(ListingDetailEvent.RequireLogin("İşlem için giriş yapın."))
            return
        }
        _uiState.update { it.copy(isBookmarkBusy = true) }
        viewModelScope.launch {
            val result = userDataRepository.removeBookmark(listingId)
            _uiState.update { it.copy(isBookmarkBusy = false) }
            when (result) {
                is ApiResult.Success -> {
                    _uiState.update { state ->
                        state.copy(
                            bookmarkNote = "",
                            listing = state.listing?.copy(isBookmarked = false),
                        )
                    }
                    _events.tryEmit(ListingDetailEvent.ShowMessage("İlan favorilerden çıkarıldı."))
                }
                is ApiResult.Error -> {
                    _events.tryEmit(ListingDetailEvent.ShowMessage(ListingFormatters.formatApiError(result.error)))
                }
                is ApiResult.NetworkError -> {
                    _events.tryEmit(ListingDetailEvent.ShowMessage(result.message))
                }
            }
        }
    }

    fun submitReport(reason: ListingReportReason, note: String) {
        if (_uiState.value.isReporting) return
        _uiState.update { it.copy(isReporting = true) }
        viewModelScope.launch {
            when (val result = listingsRepository.reportListing(listingId, reason, note)) {
                is ApiResult.Success -> {
                    val message = result.data.message.ifBlank {
                        "Bildiriminiz alındı. İnceleme için teşekkür ederiz."
                    }
                    _uiState.update {
                        it.copy(
                            isReporting = false,
                            reportSubmitted = true,
                        )
                    }
                    _events.tryEmit(ListingDetailEvent.ShowMessage(message))
                }
                is ApiResult.Error -> {
                    _uiState.update { it.copy(isReporting = false) }
                    _events.tryEmit(
                        ListingDetailEvent.ShowMessage(ListingFormatters.formatApiError(result.error)),
                    )
                }
                is ApiResult.NetworkError -> {
                    _uiState.update { it.copy(isReporting = false) }
                    _events.tryEmit(ListingDetailEvent.ShowMessage(result.message))
                }
            }
        }
    }

    companion object {
        fun factory(
            listingId: Int,
            listingsRepository: ListingsRepository,
            userDataRepository: UserDataRepository,
            authRepository: AuthRepository,
        ): ViewModelProvider.Factory = object : ViewModelProvider.Factory {
            @Suppress("UNCHECKED_CAST")
            override fun <T : ViewModel> create(modelClass: Class<T>): T =
                ListingDetailViewModel(listingId, listingsRepository, userDataRepository, authRepository) as T
        }
    }
}
