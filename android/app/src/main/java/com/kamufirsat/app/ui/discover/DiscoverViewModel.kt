package com.kamufirsat.app.ui.discover

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.kamufirsat.app.core.network.ApiResult
import com.kamufirsat.app.core.util.ListingFormatters
import com.kamufirsat.app.core.util.ListingLocalFilter
import com.kamufirsat.app.core.util.TurkeyProvinces
import com.kamufirsat.app.data.local.entity.ListingEntity
import com.kamufirsat.app.data.repository.AuthRepository
import com.kamufirsat.app.data.repository.ListingQueryParams
import com.kamufirsat.app.data.repository.ListingsRepository
import com.kamufirsat.app.data.repository.UserDataRepository
import com.kamufirsat.app.ui.components.OFFICIAL_DISCLAIMER_TEXT
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableSharedFlow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharedFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asSharedFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

enum class DiscoverCategoryTab(val apiValue: String, val label: String) {
    ACTIVE("active", "Aktif"),
    NEW("new", "Yeni"),
    APPROACHING("approaching", "Son 3 Gün"),
    URGENT("urgent", "Son 1 Gün"),
    NO_KPSS("nokpss", "KPSS Şartsız"),
    ATTENTION("attention", "Özel Şartlı"),
    PAST("past", "Geçmiş"),
    ALL("all", "Tümü"),
}

data class DiscoverUiState(
    val filter: ListingQueryParams = ListingQueryParams(),
    val listings: List<ListingEntity> = emptyList(),
    val totalCount: Int = 0,
    val currentPage: Int = 1,
    val hasNext: Boolean = false,
    val isLoading: Boolean = false,
    val isRefreshing: Boolean = false,
    val isLoadingMore: Boolean = false,
    val loadMoreErrorMessage: String? = null,
    val isOfflineFallback: Boolean = false,
    val offlineBannerMessage: String? = null,
    val errorMessage: String? = null,
    val isLoggedIn: Boolean = false,
    val disclaimer: String = OFFICIAL_DISCLAIMER_TEXT,
    val provinces: List<String> = TurkeyProvinces.ALL_81,
) {
    val activeAdvancedFilterCount: Int
        get() {
            var count = 0
            if (!filter.city.isNullOrBlank()) count++
            if (!filter.institution.isNullOrBlank()) count++
            if (!filter.kpssType.isNullOrBlank()) count++
            if (filter.maxMinScore != null) count++
            if (!filter.includeSpecial) count++
            if (filter.sort != "deadline_asc") count++
            return count
        }
}

sealed interface DiscoverUiEvent {
    data class ShowMessage(val message: String) : DiscoverUiEvent
    data class RequireLogin(val message: String) : DiscoverUiEvent
}

class DiscoverViewModel(
    private val listingsRepository: ListingsRepository,
    private val userDataRepository: UserDataRepository,
    private val authRepository: AuthRepository,
    private val searchDebounceMs: Long = 250L,
    autoLoad: Boolean = true,
) : ViewModel() {

    private val _uiState = MutableStateFlow(
        DiscoverUiState(isLoggedIn = authRepository.isLoggedIn()),
    )
    val uiState: StateFlow<DiscoverUiState> = _uiState.asStateFlow()

    private val _events = MutableSharedFlow<DiscoverUiEvent>(extraBufferCapacity = 4)
    val events: SharedFlow<DiscoverUiEvent> = _events.asSharedFlow()

    private var cachedListings: List<ListingEntity> = emptyList()
    private var fetchJob: Job? = null
    private var loadMoreJob: Job? = null
    private var searchJob: Job? = null

    init {
        viewModelScope.launch {
            listingsRepository.observeListings().collect { allCached ->
                cachedListings = allCached
                val current = _uiState.value
                if (current.isOfflineFallback || current.listings.isEmpty()) {
                    val localFiltered = ListingLocalFilter.apply(allCached, current.filter)
                    _uiState.update { state ->
                        state.copy(
                            listings = localFiltered,
                            totalCount = if (state.isOfflineFallback || state.totalCount == 0) localFiltered.size else state.totalCount,
                        )
                    }
                } else {
                    val byId = allCached.associateBy { it.id }
                    _uiState.update { state ->
                        state.copy(
                            listings = state.listings.map { existing ->
                                byId[existing.id]?.let { fresh ->
                                    existing.copy(isBookmarked = fresh.isBookmarked)
                                } ?: existing
                            },
                        )
                    }
                }
            }
        }

        viewModelScope.launch {
            authRepository.isLoggedInFlow.collect { loggedIn ->
                _uiState.update { it.copy(isLoggedIn = loggedIn) }
            }
        }

        if (autoLoad) {
            loadListings(isPullToRefresh = false)
        }
    }

    fun selectTab(tab: DiscoverCategoryTab) {
        if (_uiState.value.filter.tab == tab.apiValue) return
        _uiState.update { it.copy(filter = it.filter.copy(tab = tab.apiValue, page = 1)) }
        loadListings(isPullToRefresh = false)
    }

    fun updateSearchQuery(query: String) {
        _uiState.update { it.copy(filter = it.filter.copy(query = query, page = 1)) }
        searchJob?.cancel()
        searchJob = viewModelScope.launch {
            if (searchDebounceMs > 0L) {
                delay(searchDebounceMs)
            }
            loadListings(isPullToRefresh = false)
        }
    }

    fun applyAdvancedFilters(
        city: String?,
        includeNationwide: Boolean,
        institution: String?,
        kpssType: String?,
        maxMinScore: Double?,
        includeSpecial: Boolean,
        sort: String,
    ) {
        _uiState.update { state ->
            state.copy(
                filter = state.filter.copy(
                    city = city?.takeIf { it.isNotBlank() },
                    includeNationwide = includeNationwide,
                    institution = institution?.trim()?.takeIf { it.isNotBlank() },
                    kpssType = kpssType?.takeIf { it.isNotBlank() },
                    maxMinScore = maxMinScore,
                    includeSpecial = includeSpecial,
                    sort = sort,
                    page = 1,
                ),
            )
        }
        loadListings(isPullToRefresh = false)
    }

    fun resetAdvancedFilters() {
        _uiState.update { state ->
            state.copy(
                filter = ListingQueryParams(
                    tab = state.filter.tab,
                    query = state.filter.query,
                ),
            )
        }
        loadListings(isPullToRefresh = false)
    }

    fun refresh() {
        loadListings(isPullToRefresh = true)
    }

    fun loadListings(isPullToRefresh: Boolean = false) {
        fetchJob?.cancel()
        loadMoreJob?.cancel()
        val activeFilter = _uiState.value.filter.copy(page = 1)
        val localSnapshot = ListingLocalFilter.apply(cachedListings, activeFilter)

        _uiState.update { state ->
            state.copy(
                filter = activeFilter,
                currentPage = 1,
                isLoading = !isPullToRefresh && state.listings.isEmpty(),
                isRefreshing = isPullToRefresh,
                isLoadingMore = false,
                loadMoreErrorMessage = null,
                errorMessage = null,
                listings = if (state.listings.isEmpty() && localSnapshot.isNotEmpty()) localSnapshot else state.listings,
            )
        }

        fetchJob = viewModelScope.launch {
            when (val result = listingsRepository.fetchFilteredListings(activeFilter)) {
                is ApiResult.Success -> {
                    val page = result.data
                    _uiState.update { state ->
                        state.copy(
                            listings = page.items.distinctBy { it.id },
                            totalCount = page.total,
                            currentPage = 1,
                            hasNext = page.hasNext,
                            isLoading = false,
                            isRefreshing = false,
                            isLoadingMore = false,
                            loadMoreErrorMessage = null,
                            isOfflineFallback = false,
                            offlineBannerMessage = null,
                            errorMessage = null,
                            disclaimer = page.disclaimer.ifBlank { OFFICIAL_DISCLAIMER_TEXT },
                        )
                    }
                }
                is ApiResult.NetworkError -> {
                    val fallback = ListingLocalFilter.apply(cachedListings, activeFilter)
                    _uiState.update { state ->
                        state.copy(
                            listings = fallback,
                            totalCount = fallback.size,
                            currentPage = 1,
                            hasNext = false,
                            isLoading = false,
                            isRefreshing = false,
                            isLoadingMore = false,
                            loadMoreErrorMessage = null,
                            isOfflineFallback = true,
                            offlineBannerMessage = if (fallback.isNotEmpty()) {
                                "Çevrimdışı mod — yerel önbellekteki ${fallback.size} ilan gösteriliyor."
                            } else {
                                "İnternet bağlantısı yok ve önbellekte eşleşen ilan bulunamadı."
                            },
                            errorMessage = if (fallback.isEmpty()) result.message else null,
                        )
                    }
                }
                is ApiResult.Error -> {
                    val fallback = ListingLocalFilter.apply(cachedListings, activeFilter)
                    val formatted = ListingFormatters.formatApiError(result.error)
                    _uiState.update { state ->
                        state.copy(
                            listings = fallback,
                            totalCount = fallback.size,
                            currentPage = 1,
                            hasNext = false,
                            isLoading = false,
                            isRefreshing = false,
                            isLoadingMore = false,
                            loadMoreErrorMessage = null,
                            isOfflineFallback = fallback.isNotEmpty(),
                            offlineBannerMessage = if (fallback.isNotEmpty()) {
                                "Sunucu yanıt veremedi; önbellekteki ilanlar gösteriliyor."
                            } else {
                                null
                            },
                            errorMessage = formatted,
                        )
                    }
                }
            }
        }
    }

    /**
     * Keşfet sonsuz kaydırma (Infinite Scroll) — sonraki sayfayı tek-uçuş korumalı yükler.
     * Hata durumunda mevcut yüklü ilanlar korunur.
     */
    fun loadNextPage() {
        val current = _uiState.value
        if (current.isLoading || current.isRefreshing || current.isLoadingMore ||
            !current.hasNext || current.isOfflineFallback
        ) {
            return
        }

        val nextPage = current.currentPage + 1
        val nextFilter = current.filter.copy(page = nextPage)

        _uiState.update { state ->
            state.copy(
                isLoadingMore = true,
                loadMoreErrorMessage = null,
            )
        }

        loadMoreJob = viewModelScope.launch {
            when (val result = listingsRepository.fetchFilteredListings(nextFilter)) {
                is ApiResult.Success -> {
                    val page = result.data
                    _uiState.update { state ->
                        val merged = (state.listings + page.items).distinctBy { it.id }
                        state.copy(
                            listings = merged,
                            totalCount = maxOf(page.total, merged.size),
                            currentPage = nextPage,
                            hasNext = page.hasNext,
                            isLoadingMore = false,
                            loadMoreErrorMessage = null,
                        )
                    }
                }
                is ApiResult.NetworkError -> {
                    _uiState.update { state ->
                        state.copy(
                            isLoadingMore = false,
                            loadMoreErrorMessage = result.message,
                        )
                    }
                }
                is ApiResult.Error -> {
                    _uiState.update { state ->
                        state.copy(
                            isLoadingMore = false,
                            loadMoreErrorMessage = ListingFormatters.formatApiError(result.error),
                        )
                    }
                }
            }
        }
    }

    fun toggleBookmark(listing: ListingEntity) {
        if (!authRepository.refreshAuthState()) {
            _events.tryEmit(
                DiscoverUiEvent.RequireLogin("İlanı favorilerinize eklemek için giriş yapın."),
            )
            return
        }
        viewModelScope.launch {
            val result = if (listing.isBookmarked) {
                userDataRepository.removeBookmark(listing.id)
            } else {
                userDataRepository.addBookmark(listing.id)
            }
            when (result) {
                is ApiResult.Success -> {
                    val nextBookmarked = !listing.isBookmarked
                    _uiState.update { state ->
                        state.copy(
                            listings = state.listings.map { item ->
                                if (item.id == listing.id) item.copy(isBookmarked = nextBookmarked) else item
                            },
                        )
                    }
                    _events.tryEmit(
                        DiscoverUiEvent.ShowMessage(
                            if (nextBookmarked) "İlan favorilere eklendi." else "İlan favorilerden çıkarıldı.",
                        ),
                    )
                }
                is ApiResult.Error -> {
                    if (result.error.isUnauthorized) {
                        _events.tryEmit(DiscoverUiEvent.RequireLogin("Oturumunuzun doğrulanması gerekiyor."))
                    } else {
                        _events.tryEmit(DiscoverUiEvent.ShowMessage(ListingFormatters.formatApiError(result.error)))
                    }
                }
                is ApiResult.NetworkError -> {
                    _events.tryEmit(DiscoverUiEvent.ShowMessage(result.message))
                }
            }
        }
    }

    companion object {
        fun factory(
            listingsRepository: ListingsRepository,
            userDataRepository: UserDataRepository,
            authRepository: AuthRepository,
        ): ViewModelProvider.Factory = object : ViewModelProvider.Factory {
            @Suppress("UNCHECKED_CAST")
            override fun <T : ViewModel> create(modelClass: Class<T>): T =
                DiscoverViewModel(listingsRepository, userDataRepository, authRepository) as T
        }
    }
}
