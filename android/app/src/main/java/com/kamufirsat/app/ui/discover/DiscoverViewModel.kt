package com.kamufirsat.app.ui.discover

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.kamufirsat.app.core.network.ApiResult
import com.kamufirsat.app.core.preferences.AppPreferencesStore
import com.kamufirsat.app.core.preferences.InMemoryAppPreferencesStore
import com.kamufirsat.app.core.util.InstitutionGrouper
import com.kamufirsat.app.core.util.InstitutionSummary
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
    APPROACHING("approaching", "Son 3 Gün"),
    URGENT("urgent", "Son 1 Gün"),
    NO_KPSS("nokpss", "KPSS Şartsız"),
    NEW("new", "Yeni"),
    ATTENTION("attention", "Özel Şartlı"),
    PAST("past", "Geçmiş"),
    ALL("all", "Tümü"),
}

enum class DiscoverViewMode(val label: String) {
    INSTITUTIONS("Kurumlar"),
    ALL_LISTINGS("Tüm İlanlar"),
}

data class DiscoverUiState(
    val viewMode: DiscoverViewMode = DiscoverViewMode.INSTITUTIONS,
    val filter: ListingQueryParams = ListingQueryParams(),
    val institutions: List<InstitutionSummary> = emptyList(),
    val institutionTotalCount: Int = 0,
    val institutionCurrentPage: Int = 1,
    val institutionHasNext: Boolean = false,
    val isLoadingMoreInstitutions: Boolean = false,
    val loadMoreInstitutionsErrorMessage: String? = null,
    val listings: List<ListingEntity> = emptyList(),
    val totalCount: Int = 0,
    val currentPage: Int = 1,
    val hasNext: Boolean = false,
    val isLoading: Boolean = false,
    val isRefreshing: Boolean = false,
    val isSlowLoading: Boolean = false,
    val isLoadingMore: Boolean = false,
    val loadMoreErrorMessage: String? = null,
    val isOfflineFallback: Boolean = false,
    val offlineBannerMessage: String? = null,
    val errorMessage: String? = null,
    val isLoggedIn: Boolean = false,
    val isPersonalizedFilterActive: Boolean = false,
    val hasPersonalProfile: Boolean = false,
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
    data object OpenOnboarding : DiscoverUiEvent
}

class DiscoverViewModel(
    private val listingsRepository: ListingsRepository,
    private val userDataRepository: UserDataRepository,
    private val authRepository: AuthRepository,
    private val searchDebounceMs: Long = 250L,
    autoLoad: Boolean = true,
    initialViewMode: DiscoverViewMode = DiscoverViewMode.INSTITUTIONS,
    private val appPreferencesStore: AppPreferencesStore = InMemoryAppPreferencesStore(),
    private val slowLoadingHintDelayMs: Long = 3000L,
) : ViewModel() {

    private val _uiState = MutableStateFlow(
        DiscoverUiState(
            viewMode = initialViewMode,
            isLoggedIn = authRepository.isLoggedIn(),
            hasPersonalProfile = appPreferencesStore.localProfile.value.hasAnyPreference,
        ),
    )
    val uiState: StateFlow<DiscoverUiState> = _uiState.asStateFlow()

    private val _events = MutableSharedFlow<DiscoverUiEvent>(extraBufferCapacity = 4)
    val events: SharedFlow<DiscoverUiEvent> = _events.asSharedFlow()

    private var cachedListings: List<ListingEntity> = emptyList()
    private var fetchJob: Job? = null
    private var loadMoreJob: Job? = null
    private var searchJob: Job? = null
    private var slowLoadingJob: Job? = null

    private fun startSlowLoadingTimer() {
        slowLoadingJob?.cancel()
        _uiState.update { it.copy(isSlowLoading = false) }
        if (slowLoadingHintDelayMs <= 0L) return
        slowLoadingJob = viewModelScope.launch {
            delay(slowLoadingHintDelayMs)
            _uiState.update { state ->
                if (state.isLoading || state.isRefreshing || !state.isOfflineFallback) {
                    state.copy(isSlowLoading = true)
                } else {
                    state
                }
            }
        }
    }

    private fun cancelSlowLoadingTimer() {
        slowLoadingJob?.cancel()
        slowLoadingJob = null
    }

    init {
        viewModelScope.launch {
            listingsRepository.observeListings().collect { allCached ->
                cachedListings = allCached
                val current = _uiState.value
                if (current.isOfflineFallback || (current.listings.isEmpty() && current.institutions.isEmpty())) {
                    val localFiltered = ListingLocalFilter.apply(allCached, current.filter)
                    val localGrouped = InstitutionGrouper.groupInstitutions(
                        localFiltered,
                        sort = mapInstitutionSort(current.filter.sort),
                    )
                    _uiState.update { state ->
                        state.copy(
                            listings = if (state.isOfflineFallback || state.listings.isEmpty()) localFiltered else state.listings,
                            totalCount = if (state.isOfflineFallback || state.totalCount == 0) localFiltered.size else state.totalCount,
                            institutions = if (state.isOfflineFallback || state.institutions.isEmpty()) localGrouped else state.institutions,
                            institutionTotalCount = if (state.isOfflineFallback || state.institutionTotalCount == 0) localGrouped.size else state.institutionTotalCount,
                        )
                    }
                } else if (current.listings.isNotEmpty()) {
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

        viewModelScope.launch {
            appPreferencesStore.localProfile.collect { profile ->
                val clean = profile.normalized()
                val hasProfile = clean.hasAnyPreference
                var shouldReload = false
                _uiState.update { state ->
                    if (state.isPersonalizedFilterActive) {
                        shouldReload = true
                        if (hasProfile) {
                            state.copy(
                                hasPersonalProfile = true,
                                filter = state.filter.copy(
                                    city = clean.preferredCity,
                                    includeNationwide = clean.includeNationwide,
                                    kpssType = clean.kpssType,
                                    maxMinScore = clean.kpssScore,
                                    includeSpecial = clean.includeSpecial,
                                    page = 1,
                                ),
                            )
                        } else {
                            state.copy(
                                hasPersonalProfile = false,
                                isPersonalizedFilterActive = false,
                                filter = state.filter.copy(
                                    city = null,
                                    includeNationwide = true,
                                    kpssType = null,
                                    maxMinScore = null,
                                    includeSpecial = true,
                                    page = 1,
                                ),
                            )
                        }
                    } else {
                        state.copy(hasPersonalProfile = hasProfile)
                    }
                }
                if (shouldReload) {
                    loadCurrentView(isPullToRefresh = false)
                }
            }
        }

        if (autoLoad) {
            loadCurrentView(isPullToRefresh = false)
        }
    }

    fun selectViewMode(mode: DiscoverViewMode) {
        if (_uiState.value.viewMode == mode) return
        _uiState.update { it.copy(viewMode = mode, errorMessage = null) }
        loadCurrentView(isPullToRefresh = false)
    }

    fun selectTab(tab: DiscoverCategoryTab) {
        if (_uiState.value.filter.tab == tab.apiValue) return
        _uiState.update { it.copy(filter = it.filter.copy(tab = tab.apiValue, page = 1)) }
        loadCurrentView(isPullToRefresh = false)
    }

    fun updateSearchQuery(query: String) {
        _uiState.update { it.copy(filter = it.filter.copy(query = query, page = 1)) }
        searchJob?.cancel()
        searchJob = viewModelScope.launch {
            if (searchDebounceMs > 0L) {
                delay(searchDebounceMs)
            }
            loadCurrentView(isPullToRefresh = false)
        }
    }

    fun togglePersonalizedFilter() {
        val current = _uiState.value
        if (current.isPersonalizedFilterActive) {
            _uiState.update { state ->
                state.copy(
                    isPersonalizedFilterActive = false,
                    filter = state.filter.copy(
                        city = null,
                        kpssType = null,
                        maxMinScore = null,
                        includeNationwide = true,
                        includeSpecial = true,
                        page = 1,
                    ),
                )
            }
            loadCurrentView(isPullToRefresh = false)
            return
        }

        val profile = appPreferencesStore.localProfile.value.normalized()
        if (!profile.hasAnyPreference) {
            _events.tryEmit(DiscoverUiEvent.OpenOnboarding)
            return
        }

        _uiState.update { state ->
            state.copy(
                isPersonalizedFilterActive = true,
                hasPersonalProfile = true,
                filter = state.filter.copy(
                    city = profile.preferredCity,
                    includeNationwide = profile.includeNationwide,
                    kpssType = profile.kpssType,
                    maxMinScore = profile.kpssScore,
                    includeSpecial = profile.includeSpecial,
                    page = 1,
                ),
            )
        }
        loadCurrentView(isPullToRefresh = false)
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
                isPersonalizedFilterActive = false,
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
        loadCurrentView(isPullToRefresh = false)
    }

    fun resetAdvancedFilters() {
        _uiState.update { state ->
            state.copy(
                isPersonalizedFilterActive = false,
                filter = ListingQueryParams(
                    tab = state.filter.tab,
                    query = state.filter.query,
                ),
            )
        }
        loadCurrentView(isPullToRefresh = false)
    }

    fun refresh() {
        loadCurrentView(isPullToRefresh = true)
    }

    private fun loadCurrentView(isPullToRefresh: Boolean) {
        when (_uiState.value.viewMode) {
            DiscoverViewMode.INSTITUTIONS -> loadInstitutions(isPullToRefresh = isPullToRefresh)
            DiscoverViewMode.ALL_LISTINGS -> loadListings(isPullToRefresh = isPullToRefresh)
        }
    }

    fun loadInstitutions(isPullToRefresh: Boolean = false) {
        fetchJob?.cancel()
        loadMoreJob?.cancel()
        val rawFilter = _uiState.value.filter.copy(page = 1)
        val effectiveQuery = listOfNotNull(
            rawFilter.query?.trim()?.takeIf { it.isNotBlank() },
            rawFilter.institution?.trim()?.takeIf { it.isNotBlank() },
        ).joinToString(" ").ifBlank { null }
        val activeFilter = rawFilter.copy(query = effectiveQuery)
        val instSort = mapInstitutionSort(activeFilter.sort)
        val localSnapshot = InstitutionGrouper.groupInstitutions(
            ListingLocalFilter.apply(cachedListings, rawFilter),
            sort = instSort,
        )

        _uiState.update { state ->
            state.copy(
                filter = rawFilter,
                institutionCurrentPage = 1,
                isLoading = !isPullToRefresh && state.institutions.isEmpty(),
                isRefreshing = isPullToRefresh,
                isLoadingMoreInstitutions = false,
                loadMoreInstitutionsErrorMessage = null,
                errorMessage = null,
                institutions = if (state.institutions.isEmpty() && localSnapshot.isNotEmpty()) localSnapshot else state.institutions,
            )
        }

        fetchJob = viewModelScope.launch {
            startSlowLoadingTimer()
            try {
                when (val result = listingsRepository.fetchInstitutions(activeFilter, institutionSort = instSort)) {
                    is ApiResult.Success -> {
                        val page = result.data
                        _uiState.update { state ->
                            state.copy(
                                institutions = page.items.distinctBy { ListingFormatters.turkishLower(it.institution) },
                                institutionTotalCount = page.total,
                                institutionCurrentPage = 1,
                                institutionHasNext = page.hasNext,
                                isLoading = false,
                                isRefreshing = false,
                                isSlowLoading = false,
                                isLoadingMoreInstitutions = false,
                                loadMoreInstitutionsErrorMessage = null,
                                isOfflineFallback = false,
                                offlineBannerMessage = null,
                                errorMessage = null,
                                disclaimer = page.disclaimer.ifBlank { OFFICIAL_DISCLAIMER_TEXT },
                            )
                        }
                    }
                    is ApiResult.NetworkError -> {
                        val fallback = InstitutionGrouper.groupInstitutions(
                            ListingLocalFilter.apply(cachedListings, rawFilter),
                            sort = instSort,
                        )
                        _uiState.update { state ->
                            state.copy(
                                institutions = fallback,
                                institutionTotalCount = fallback.size,
                                institutionCurrentPage = 1,
                                institutionHasNext = false,
                                isLoading = false,
                                isRefreshing = false,
                                isSlowLoading = false,
                                isLoadingMoreInstitutions = false,
                                loadMoreInstitutionsErrorMessage = null,
                                isOfflineFallback = true,
                                offlineBannerMessage = if (fallback.isNotEmpty()) {
                                    "Çevrimdışı mod — yerel önbellekteki ${fallback.size} kurum gösteriliyor."
                                } else {
                                    "İnternet bağlantısı yok ve önbellekte eşleşen kurum bulunamadı."
                                },
                                errorMessage = if (fallback.isEmpty()) result.message else null,
                            )
                        }
                    }
                    is ApiResult.Error -> {
                        val fallback = InstitutionGrouper.groupInstitutions(
                            ListingLocalFilter.apply(cachedListings, rawFilter),
                            sort = instSort,
                        )
                        val formatted = ListingFormatters.formatApiError(result.error)
                        _uiState.update { state ->
                            state.copy(
                                institutions = fallback,
                                institutionTotalCount = fallback.size,
                                institutionCurrentPage = 1,
                                institutionHasNext = false,
                                isLoading = false,
                                isRefreshing = false,
                                isSlowLoading = false,
                                isLoadingMoreInstitutions = false,
                                loadMoreInstitutionsErrorMessage = null,
                                isOfflineFallback = fallback.isNotEmpty(),
                                offlineBannerMessage = if (fallback.isNotEmpty()) {
                                    "Sunucu yanıt veremedi; önbellekteki kurumlar gösteriliyor."
                                } else {
                                    null
                                },
                                errorMessage = formatted,
                            )
                        }
                    }
                }
            } finally {
                cancelSlowLoadingTimer()
                _uiState.update { if (it.isSlowLoading) it.copy(isSlowLoading = false) else it }
            }
        }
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
            startSlowLoadingTimer()
            try {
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
                                isSlowLoading = false,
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
                                isSlowLoading = false,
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
                                isSlowLoading = false,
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
            } finally {
                cancelSlowLoadingTimer()
                _uiState.update { if (it.isSlowLoading) it.copy(isSlowLoading = false) else it }
            }
        }
    }

    /**
     * Keşfet sonsuz kaydırma (Infinite Scroll) — hem Kurumlar hem Tüm İlanlar modunda
     * sonraki sayfayı tek-uçuş korumalı yükler; hata durumunda önceki sayfalar korunur.
     */
    fun loadNextPage() {
        val current = _uiState.value
        if (current.viewMode == DiscoverViewMode.INSTITUTIONS) {
            loadNextInstitutionsPage()
            return
        }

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
                            totalCount = page.total,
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

    private fun loadNextInstitutionsPage() {
        val current = _uiState.value
        if (current.isLoading || current.isRefreshing || current.isLoadingMoreInstitutions ||
            !current.institutionHasNext || current.isOfflineFallback
        ) {
            return
        }

        val nextPage = current.institutionCurrentPage + 1
        val rawFilter = current.filter.copy(page = nextPage)
        val effectiveQuery = listOfNotNull(
            rawFilter.query?.trim()?.takeIf { it.isNotBlank() },
            rawFilter.institution?.trim()?.takeIf { it.isNotBlank() },
        ).joinToString(" ").ifBlank { null }
        val nextFilter = rawFilter.copy(query = effectiveQuery)
        val instSort = mapInstitutionSort(nextFilter.sort)

        _uiState.update { state ->
            state.copy(
                isLoadingMoreInstitutions = true,
                loadMoreInstitutionsErrorMessage = null,
            )
        }

        loadMoreJob = viewModelScope.launch {
            when (val result = listingsRepository.fetchInstitutions(nextFilter, institutionSort = instSort)) {
                is ApiResult.Success -> {
                    val page = result.data
                    _uiState.update { state ->
                        val merged = (state.institutions + page.items)
                            .distinctBy { ListingFormatters.turkishLower(it.institution) }
                        state.copy(
                            institutions = merged,
                            institutionTotalCount = page.total,
                            institutionCurrentPage = nextPage,
                            institutionHasNext = page.hasNext,
                            isLoadingMoreInstitutions = false,
                            loadMoreInstitutionsErrorMessage = null,
                        )
                    }
                }
                is ApiResult.NetworkError -> {
                    _uiState.update { state ->
                        state.copy(
                            isLoadingMoreInstitutions = false,
                            loadMoreInstitutionsErrorMessage = result.message,
                        )
                    }
                }
                is ApiResult.Error -> {
                    _uiState.update { state ->
                        state.copy(
                            isLoadingMoreInstitutions = false,
                            loadMoreInstitutionsErrorMessage = ListingFormatters.formatApiError(result.error),
                        )
                    }
                }
            }
        }
    }

    fun toggleBookmark(listing: ListingEntity) {
        if (!authRepository.isLoggedIn()) {
            _events.tryEmit(
                DiscoverUiEvent.RequireLogin("Favorilere eklemek için giriş yapmanız gerekir."),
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
                    val newMarked = !listing.isBookmarked
                    _uiState.update { state ->
                        state.copy(
                            listings = state.listings.map {
                                if (it.id == listing.id) it.copy(isBookmarked = newMarked) else it
                            },
                        )
                    }
                    _events.tryEmit(
                        DiscoverUiEvent.ShowMessage(
                            if (newMarked) "İlan favorilere eklendi." else "İlan favorilerden kaldırıldı.",
                        ),
                    )
                }
                is ApiResult.Error -> {
                    _events.tryEmit(
                        DiscoverUiEvent.ShowMessage(ListingFormatters.formatApiError(result.error)),
                    )
                }
                is ApiResult.NetworkError -> {
                    _events.tryEmit(DiscoverUiEvent.ShowMessage(result.message))
                }
            }
        }
    }

    private fun mapInstitutionSort(listingSort: String): String = when (listingSort) {
        "listing_count_desc" -> "listing_count_desc"
        "name_asc" -> "name_asc"
        else -> "deadline_asc"
    }

    companion object {
        fun factory(
            listingsRepository: ListingsRepository,
            userDataRepository: UserDataRepository,
            authRepository: AuthRepository,
            appPreferencesStore: AppPreferencesStore = InMemoryAppPreferencesStore(),
        ): ViewModelProvider.Factory = object : ViewModelProvider.Factory {
            @Suppress("UNCHECKED_CAST")
            override fun <T : ViewModel> create(modelClass: Class<T>): T {
                return DiscoverViewModel(
                    listingsRepository = listingsRepository,
                    userDataRepository = userDataRepository,
                    authRepository = authRepository,
                    appPreferencesStore = appPreferencesStore,
                ) as T
            }
        }
    }
}
