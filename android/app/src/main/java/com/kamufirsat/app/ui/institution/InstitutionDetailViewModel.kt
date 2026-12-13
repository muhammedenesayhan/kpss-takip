package com.kamufirsat.app.ui.institution

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.kamufirsat.app.core.network.ApiResult
import com.kamufirsat.app.core.util.InstitutionDetail
import com.kamufirsat.app.core.util.InstitutionGrouper
import com.kamufirsat.app.core.util.InstitutionPosition
import com.kamufirsat.app.core.util.ListingFormatters
import com.kamufirsat.app.core.util.ListingLocalFilter
import com.kamufirsat.app.data.local.entity.ListingEntity
import com.kamufirsat.app.data.repository.ListingQueryParams
import com.kamufirsat.app.data.repository.ListingsRepository
import com.kamufirsat.app.ui.components.OFFICIAL_DISCLAIMER_TEXT
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

enum class InstitutionDetailTab(val label: String) {
    POSITIONS("Pozisyonlar"),
    PROVINCES("İller"),
}

data class InstitutionDetailUiState(
    val institutionName: String,
    val tabFilter: String = "active",
    val detail: InstitutionDetail? = null,
    val selectedTab: InstitutionDetailTab = InstitutionDetailTab.POSITIONS,
    val selectedProvince: String? = null,
    val isLoading: Boolean = false,
    val isRefreshing: Boolean = false,
    val isOfflineFallback: Boolean = false,
    val offlineBannerMessage: String? = null,
    val errorMessage: String? = null,
    val disclaimer: String = OFFICIAL_DISCLAIMER_TEXT,
) {
    val filteredPositions: List<InstitutionPosition>
        get() = InstitutionGrouper.filterPositionsByProvince(
            positions = detail?.positions.orEmpty(),
            selectedProvince = selectedProvince,
        )
}

class InstitutionDetailViewModel(
    private val institutionName: String,
    private val tabFilter: String = "active",
    private val listingsRepository: ListingsRepository,
    autoLoad: Boolean = true,
) : ViewModel() {

    private val _uiState = MutableStateFlow(
        InstitutionDetailUiState(
            institutionName = institutionName,
            tabFilter = tabFilter,
        ),
    )
    val uiState: StateFlow<InstitutionDetailUiState> = _uiState.asStateFlow()

    private var cachedListings: List<ListingEntity> = emptyList()
    private var fetchJob: Job? = null

    init {
        viewModelScope.launch {
            listingsRepository.observeListings().collect { allCached ->
                cachedListings = allCached
                if (_uiState.value.detail == null && allCached.isNotEmpty()) {
                    val local = buildOfflineDetail(allCached)
                    if (local != null) {
                        _uiState.update { state ->
                            if (state.detail == null) state.copy(detail = local) else state
                        }
                    }
                }
            }
        }

        if (autoLoad) {
            load(isPullToRefresh = false)
        }
    }

    fun selectTab(tab: InstitutionDetailTab) {
        if (_uiState.value.selectedTab == tab) return
        _uiState.update { it.copy(selectedTab = tab) }
    }

    /**
     * İller sekmesinden bir il seçildiğinde pozisyonları o ile göre süzer ve Pozisyonlar sekmesine geçer.
     */
    fun selectProvinceFilter(province: String) {
        _uiState.update { state ->
            state.copy(
                selectedProvince = province,
                selectedTab = InstitutionDetailTab.POSITIONS,
            )
        }
    }

    fun clearProvinceFilter() {
        _uiState.update { it.copy(selectedProvince = null) }
    }

    fun refresh() {
        load(isPullToRefresh = true)
    }

    fun load(isPullToRefresh: Boolean = false) {
        fetchJob?.cancel()
        val params = ListingQueryParams(tab = tabFilter)
        val localFallback = buildOfflineDetail(cachedListings)

        _uiState.update { state ->
            state.copy(
                isLoading = !isPullToRefresh && state.detail == null,
                isRefreshing = isPullToRefresh,
                errorMessage = null,
                detail = state.detail ?: localFallback,
            )
        }

        fetchJob = viewModelScope.launch {
            when (val result = listingsRepository.fetchInstitutionDetail(institutionName, params)) {
                is ApiResult.Success -> {
                    val fresh = result.data
                    _uiState.update { state ->
                        state.copy(
                            institutionName = fresh.summary.institution.ifBlank { state.institutionName },
                            detail = fresh,
                            isLoading = false,
                            isRefreshing = false,
                            isOfflineFallback = false,
                            offlineBannerMessage = null,
                            errorMessage = null,
                            disclaimer = fresh.disclaimer.ifBlank { OFFICIAL_DISCLAIMER_TEXT },
                        )
                    }
                }
                is ApiResult.NetworkError -> {
                    val fallback = buildOfflineDetail(cachedListings)
                    _uiState.update { state ->
                        state.copy(
                            detail = fallback ?: state.detail,
                            isLoading = false,
                            isRefreshing = false,
                            isOfflineFallback = true,
                            offlineBannerMessage = if (fallback != null || state.detail != null) {
                                "Çevrimdışı mod — kurumun yerel önbellekteki pozisyon ve illeri gösteriliyor."
                            } else {
                                "İnternet bağlantısı yok ve önbellekte bu kuruma ait kayıt bulunamadı."
                            },
                            errorMessage = if (fallback == null && state.detail == null) result.message else null,
                        )
                    }
                }
                is ApiResult.Error -> {
                    val fallback = buildOfflineDetail(cachedListings)
                    val formatted = ListingFormatters.formatApiError(result.error)
                    _uiState.update { state ->
                        state.copy(
                            detail = fallback ?: state.detail,
                            isLoading = false,
                            isRefreshing = false,
                            isOfflineFallback = fallback != null,
                            offlineBannerMessage = if (fallback != null) {
                                "Sunucu yanıt veremedi; yerel önbellekteki kurum verileri gösteriliyor."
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

    private fun buildOfflineDetail(allCached: List<ListingEntity>): InstitutionDetail? {
        val filtered = ListingLocalFilter.apply(
            allCached,
            ListingQueryParams(tab = tabFilter),
        )
        return InstitutionGrouper.buildInstitutionDetail(institutionName, filtered)
            ?: InstitutionGrouper.buildInstitutionDetail(institutionName, allCached)
    }

    companion object {
        fun factory(
            institutionName: String,
            tabFilter: String,
            listingsRepository: ListingsRepository,
        ): ViewModelProvider.Factory = object : ViewModelProvider.Factory {
            @Suppress("UNCHECKED_CAST")
            override fun <T : ViewModel> create(modelClass: Class<T>): T {
                return InstitutionDetailViewModel(
                    institutionName = institutionName,
                    tabFilter = tabFilter,
                    listingsRepository = listingsRepository,
                ) as T
            }
        }
    }
}
