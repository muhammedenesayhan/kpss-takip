package com.kamufirsat.app.ui.central

import androidx.lifecycle.ViewModel
import androidx.lifecycle.ViewModelProvider
import androidx.lifecycle.viewModelScope
import com.kamufirsat.app.core.preferences.AppPreferencesStore
import com.kamufirsat.app.core.preferences.InMemoryAppPreferencesStore
import com.kamufirsat.app.data.remote.dto.CentralInstitutionSummary
import com.kamufirsat.app.data.remote.dto.CentralLevelSummaryDto
import com.kamufirsat.app.data.remote.dto.CentralPlacementBundle
import com.kamufirsat.app.data.remote.dto.CentralPosition
import com.kamufirsat.app.data.remote.dto.CentralQualificationDetail
import com.kamufirsat.app.data.repository.CentralPlacementFilterEngine
import com.kamufirsat.app.data.repository.CentralPlacementRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

enum class CentralViewMode(val label: String) {
    INSTITUTIONS("Kurumlar"),
    POSITIONS("Kadrolar"),
    QUALIFICATIONS("Kod Sözlüğü"),
}

data class CentralPlacementUiState(
    val isLoading: Boolean = true,
    val errorMessage: String? = null,
    val bundle: CentralPlacementBundle? = null,
    val viewMode: CentralViewMode = CentralViewMode.INSTITUTIONS,
    val selectedLevel: String = CentralPlacementFilterEngine.LEVEL_ORTAOGRETIM,
    val selectedInstitution: String? = null,
    val selectedProvince: String? = null,
    val selectedCode: String? = null,
    val selectedQualificationCategory: String? = null,
    val generalOnly: Boolean = false,
    val noSpecialConditions: Boolean = false,
    val query: String = "",
    val institutions: List<CentralInstitutionSummary> = emptyList(),
    val positions: List<CentralPosition> = emptyList(),
    val qualifications: List<CentralQualificationDetail> = emptyList(),
    val availableProvinces: List<String> = emptyList(),
    val selectedPosition: CentralPosition? = null,
    val showGuideSheet: Boolean = false,
) {
    val currentLevelSummary: CentralLevelSummaryDto?
        get() = bundle?.levels?.firstOrNull { it.code.equals(selectedLevel, ignoreCase = true) }

    val generalCodeForLevel: String
        get() = when (selectedLevel) {
            CentralPlacementFilterEngine.LEVEL_ONLISANS -> "3001"
            CentralPlacementFilterEngine.LEVEL_LISANS -> "4001"
            else -> "2001"
        }

    val hasActiveFilters: Boolean
        get() = !selectedInstitution.isNullOrBlank() ||
            !selectedProvince.isNullOrBlank() ||
            !selectedCode.isNullOrBlank() ||
            !selectedQualificationCategory.isNullOrBlank() ||
            generalOnly ||
            noSpecialConditions ||
            query.isNotBlank()
}

class CentralPlacementViewModel(
    private val repository: CentralPlacementRepository,
    appPreferencesStore: AppPreferencesStore = InMemoryAppPreferencesStore(),
) : ViewModel() {

    private val initialLevel = resolveInitialLevel(appPreferencesStore.localProfile.value.kpssType)

    private val _uiState = MutableStateFlow(
        CentralPlacementUiState(
            isLoading = true,
            selectedLevel = initialLevel,
        ),
    )
    val uiState: StateFlow<CentralPlacementUiState> = _uiState.asStateFlow()

    init {
        loadData(forceReload = false)
    }

    fun retryLoad() {
        loadData(forceReload = true)
    }

    private fun loadData(forceReload: Boolean) {
        _uiState.update { it.copy(isLoading = true, errorMessage = null) }
        viewModelScope.launch {
            val result = repository.loadBundle(forceReload = forceReload)
            result.fold(
                onSuccess = { bundle ->
                    _uiState.update { current ->
                        val effectiveLevel = resolveAvailableLevel(bundle, current.selectedLevel)
                        recomputeDerived(
                            current.copy(
                                isLoading = false,
                                errorMessage = null,
                                bundle = bundle,
                                selectedLevel = effectiveLevel,
                            ),
                        )
                    }
                },
                onFailure = { err ->
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = err.localizedMessage?.takeIf { msg -> msg.isNotBlank() }
                                ?: "Merkezi atama verisi yüklenemedi.",
                        )
                    }
                },
            )
        }
    }

    fun selectLevel(level: String) {
        if (_uiState.value.selectedLevel.equals(level, ignoreCase = true)) return
        _uiState.update { current ->
            recomputeDerived(
                current.copy(
                    selectedLevel = level,
                    selectedInstitution = null,
                    selectedProvince = null,
                    selectedCode = null,
                ),
            )
        }
    }

    fun selectViewMode(mode: CentralViewMode) {
        if (_uiState.value.viewMode == mode) return
        _uiState.update { current ->
            recomputeDerived(current.copy(viewMode = mode))
        }
    }

    fun updateQuery(query: String) {
        _uiState.update { current ->
            recomputeDerived(current.copy(query = query))
        }
    }

    fun selectInstitution(institution: String) {
        _uiState.update { current ->
            recomputeDerived(
                current.copy(
                    selectedInstitution = institution,
                    viewMode = CentralViewMode.POSITIONS,
                ),
            )
        }
    }

    fun clearInstitution() {
        if (_uiState.value.selectedInstitution == null) return
        _uiState.update { current ->
            recomputeDerived(current.copy(selectedInstitution = null))
        }
    }

    fun selectProvince(province: String?) {
        val cleaned = province?.trim()?.takeIf { it.isNotEmpty() }
        _uiState.update { current ->
            recomputeDerived(current.copy(selectedProvince = cleaned))
        }
    }

    fun selectQualificationCodeFilter(code: String) {
        val cleaned = code.trim().takeIf { it.isNotEmpty() } ?: return
        _uiState.update { current ->
            val targetLevel = inferLevelFromQualificationCode(cleaned) ?: current.selectedLevel
            recomputeDerived(
                current.copy(
                    selectedLevel = targetLevel,
                    selectedInstitution = null,
                    selectedCode = cleaned,
                    viewMode = CentralViewMode.POSITIONS,
                ),
            )
        }
    }

    fun clearQualificationCodeFilter() {
        if (_uiState.value.selectedCode == null) return
        _uiState.update { current ->
            recomputeDerived(current.copy(selectedCode = null))
        }
    }

    fun selectQualificationCategory(category: String?) {
        val cleaned = category?.trim()?.takeIf { it.isNotEmpty() }
        _uiState.update { current ->
            recomputeDerived(current.copy(selectedQualificationCategory = cleaned))
        }
    }

    fun toggleGeneralOnly() {
        _uiState.update { current ->
            recomputeDerived(current.copy(generalOnly = !current.generalOnly))
        }
    }

    fun toggleNoSpecialConditions() {
        _uiState.update { current ->
            recomputeDerived(current.copy(noSpecialConditions = !current.noSpecialConditions))
        }
    }

    fun clearAllFilters() {
        _uiState.update { current ->
            recomputeDerived(
                current.copy(
                    selectedInstitution = null,
                    selectedProvince = null,
                    selectedCode = null,
                    selectedQualificationCategory = null,
                    generalOnly = false,
                    noSpecialConditions = false,
                    query = "",
                ),
            )
        }
    }

    fun openPositionDetail(position: CentralPosition) {
        _uiState.update { it.copy(selectedPosition = position) }
    }

    fun dismissPositionDetail() {
        _uiState.update { it.copy(selectedPosition = null) }
    }

    fun openGuideSheet() {
        _uiState.update { it.copy(showGuideSheet = true) }
    }

    fun dismissGuideSheet() {
        _uiState.update { it.copy(showGuideSheet = false) }
    }

    private fun recomputeDerived(state: CentralPlacementUiState): CentralPlacementUiState {
        val bundle = state.bundle ?: return state
        val filteredPositions = CentralPlacementFilterEngine.filterPositions(
            bundle = bundle,
            level = state.selectedLevel,
            institution = state.selectedInstitution,
            province = state.selectedProvince,
            code = state.selectedCode,
            generalOnly = state.generalOnly,
            noSpecialConditions = state.noSpecialConditions,
            query = state.query,
        )
        val institutionSource = if (state.selectedInstitution != null) {
            CentralPlacementFilterEngine.filterPositions(
                bundle = bundle,
                level = state.selectedLevel,
                institution = null,
                province = state.selectedProvince,
                code = state.selectedCode,
                generalOnly = state.generalOnly,
                noSpecialConditions = state.noSpecialConditions,
                query = state.query,
            )
        } else {
            filteredPositions
        }
        val groupedInstitutions = CentralPlacementFilterEngine.groupByInstitution(
            positions = institutionSource,
            level = state.selectedLevel,
        )

        val levelQuals = CentralPlacementFilterEngine.searchQualifications(
            bundle = bundle,
            level = state.selectedLevel,
            category = state.selectedQualificationCategory,
            query = state.query,
            onlyUsed = false,
        )
        val commonQuals = CentralPlacementFilterEngine.searchQualifications(
            bundle = bundle,
            level = "common",
            category = state.selectedQualificationCategory,
            query = state.query,
            onlyUsed = false,
        )
        val mergedQuals = (levelQuals + commonQuals)
            .distinctBy { it.code }
            .ifEmpty {
                if (state.query.isNotBlank()) {
                    CentralPlacementFilterEngine.searchQualifications(
                        bundle = bundle,
                        level = null,
                        category = state.selectedQualificationCategory,
                        query = state.query,
                        onlyUsed = false,
                    )
                } else {
                    emptyList()
                }
            }
            .sortedWith(
                compareByDescending<CentralQualificationDetail> {
                    state.query.trim().isNotEmpty() && it.code.equals(state.query.trim(), ignoreCase = true)
                }
                    .thenByDescending { it.positionCount }
                    .thenBy { it.code },
            )

        val provinces = CentralPlacementFilterEngine.availableProvinces(
            bundle = bundle,
            level = state.selectedLevel,
        )

        return state.copy(
            positions = filteredPositions,
            institutions = groupedInstitutions,
            qualifications = mergedQuals,
            availableProvinces = provinces,
        )
    }

    private fun resolveAvailableLevel(bundle: CentralPlacementBundle, preferred: String): String {
        val availableCodes = bundle.levels.map { it.code }
        return if (availableCodes.isEmpty() || availableCodes.any { it.equals(preferred, ignoreCase = true) }) {
            preferred
        } else {
            availableCodes.first()
        }
    }

    private fun inferLevelFromQualificationCode(code: String): String? = when (code.firstOrNull()) {
        '2' -> CentralPlacementFilterEngine.LEVEL_ORTAOGRETIM
        '3' -> CentralPlacementFilterEngine.LEVEL_ONLISANS
        '4' -> CentralPlacementFilterEngine.LEVEL_LISANS
        else -> null
    }

    companion object {
        fun resolveInitialLevel(kpssType: String?): String = when (kpssType?.trim()?.uppercase()) {
            "P93" -> CentralPlacementFilterEngine.LEVEL_ONLISANS
            "P3" -> CentralPlacementFilterEngine.LEVEL_LISANS
            else -> CentralPlacementFilterEngine.LEVEL_ORTAOGRETIM
        }

        fun factory(
            repository: CentralPlacementRepository,
            appPreferencesStore: AppPreferencesStore = InMemoryAppPreferencesStore(),
        ): ViewModelProvider.Factory = object : ViewModelProvider.Factory {
            @Suppress("UNCHECKED_CAST")
            override fun <T : ViewModel> create(modelClass: Class<T>): T =
                CentralPlacementViewModel(
                    repository = repository,
                    appPreferencesStore = appPreferencesStore,
                ) as T
        }
    }
}
