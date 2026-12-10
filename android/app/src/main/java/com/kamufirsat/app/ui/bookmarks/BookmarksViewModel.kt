package com.kamufirsat.app.ui.bookmarks

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.kamufirsat.app.core.network.ApiResult
import com.kamufirsat.app.core.util.ListingFormatters
import com.kamufirsat.app.data.local.entity.BookmarkEntity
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
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class BookmarkDisplayItem(
    val bookmark: BookmarkEntity,
    val listing: ListingEntity?,
)

data class BookmarksUiState(
    val isLoggedIn: Boolean = false,
    val items: List<BookmarkDisplayItem> = emptyList(),
    val isRefreshing: Boolean = false,
    val isOfflineFallback: Boolean = false,
    val errorMessage: String? = null,
)

sealed interface BookmarksUiEvent {
    data class ShowMessage(val message: String) : BookmarksUiEvent
}

class BookmarksViewModel(
    private val userDataRepository: UserDataRepository,
    private val listingsRepository: ListingsRepository,
    private val authRepository: AuthRepository,
) : ViewModel() {

    private val _uiState = MutableStateFlow(
        BookmarksUiState(isLoggedIn = authRepository.isLoggedIn()),
    )
    val uiState: StateFlow<BookmarksUiState> = _uiState.asStateFlow()

    private val _events = MutableSharedFlow<BookmarksUiEvent>(extraBufferCapacity = 4)
    val events: SharedFlow<BookmarksUiEvent> = _events.asSharedFlow()

    init {
        viewModelScope.launch {
            combine(
                userDataRepository.observeBookmarks(),
                listingsRepository.observeListings(),
            ) { bookmarks, listings ->
                val byId = listings.associateBy { it.id }
                bookmarks.map { bm -> BookmarkDisplayItem(bookmark = bm, listing = byId[bm.listingId]) }
            }.collect { combined ->
                _uiState.update { it.copy(items = combined) }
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
            when (val result = userDataRepository.syncBookmarks()) {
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

    fun updateNote(listingId: Int, note: String) {
        viewModelScope.launch {
            when (val result = userDataRepository.updateBookmarkNote(listingId, note.trim().take(500))) {
                is ApiResult.Success -> _events.tryEmit(BookmarksUiEvent.ShowMessage("Favori notu güncellendi."))
                is ApiResult.Error -> _events.tryEmit(BookmarksUiEvent.ShowMessage(ListingFormatters.formatApiError(result.error)))
                is ApiResult.NetworkError -> _events.tryEmit(BookmarksUiEvent.ShowMessage(result.message))
            }
        }
    }

    fun deleteBookmark(listingId: Int) {
        viewModelScope.launch {
            when (val result = userDataRepository.removeBookmark(listingId)) {
                is ApiResult.Success -> _events.tryEmit(BookmarksUiEvent.ShowMessage("İlan favorilerden silindi."))
                is ApiResult.Error -> _events.tryEmit(BookmarksUiEvent.ShowMessage(ListingFormatters.formatApiError(result.error)))
                is ApiResult.NetworkError -> _events.tryEmit(BookmarksUiEvent.ShowMessage(result.message))
            }
        }
    }

    companion object {
        fun factory(
            userDataRepository: UserDataRepository,
            listingsRepository: ListingsRepository,
            authRepository: AuthRepository,
        ): ViewModelProvider.Factory = object : ViewModelProvider.Factory {
            @Suppress("UNCHECKED_CAST")
            override fun <T : ViewModel> create(modelClass: Class<T>): T =
                BookmarksViewModel(userDataRepository, listingsRepository, authRepository) as T
        }
    }
}
