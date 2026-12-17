package com.kamufirsat.app.ui.central

import com.kamufirsat.app.core.preferences.InMemoryAppPreferencesStore
import com.kamufirsat.app.core.preferences.LocalUserProfile
import com.kamufirsat.app.data.remote.dto.CentralGuideSectionDto
import com.kamufirsat.app.data.remote.dto.CentralLevelSummaryDto
import com.kamufirsat.app.data.remote.dto.CentralPlacementBundleDto
import com.kamufirsat.app.data.remote.dto.CentralPositionDto
import com.kamufirsat.app.data.remote.dto.CentralQualificationDto
import com.kamufirsat.app.data.remote.dto.CentralRequiredDocumentDto
import com.kamufirsat.app.data.repository.CentralPlacementFilterEngine
import com.kamufirsat.app.data.repository.CentralPlacementRepository
import com.kamufirsat.app.testutil.MainDispatcherRule
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class)
class CentralPlacementViewModelTest {

    @get:Rule
    val mainDispatcherRule = MainDispatcherRule()

    private fun buildSampleBundle() = CentralPlacementFilterEngine.buildBundle(
        CentralPlacementBundleDto(
            periodCode = "KPSS-2026/2",
            title = "KPSS-2026/2 Merkezi Yerleştirme",
            startDate = "2026-12-17",
            endDate = "2026-12-24",
            endTime = "23:59",
            maxPreferences = 30,
            applyUrl = "https://ais.osym.gov.tr",
            guideUrl = "https://www.osym.gov.tr",
            examDatesSummary = "2026 KPSS puanları geçerlidir.",
            requiredDocuments = listOf(
                CentralRequiredDocumentDto(
                    id = "diploma",
                    title = "Diploma veya Geçici Mezuniyet Belgesi",
                    description = "Tercih son günü itibarıyla mezuniyet şartı.",
                    mandatory = true,
                ),
            ),
            guideSections = listOf(
                CentralGuideSectionDto(
                    id = "general",
                    title = "Başvurma Genel Şartları",
                    items = listOf("657 sayılı Kanun genel şartları."),
                ),
            ),
            levels = listOf(
                CentralLevelSummaryDto(
                    code = CentralPlacementFilterEngine.LEVEL_ORTAOGRETIM,
                    label = "Ortaöğretim",
                    kpssScoreType = "P94",
                    tableName = "Tablo-1",
                    generalCode = "2001",
                    positionCount = 2,
                    totalQuota = 5,
                    institutionCount = 2,
                ),
                CentralLevelSummaryDto(
                    code = CentralPlacementFilterEngine.LEVEL_ONLISANS,
                    label = "Ön Lisans",
                    kpssScoreType = "P93",
                    tableName = "Tablo-2",
                    generalCode = "3001",
                    positionCount = 1,
                    totalQuota = 3,
                    institutionCount = 1,
                ),
                CentralLevelSummaryDto(
                    code = CentralPlacementFilterEngine.LEVEL_LISANS,
                    label = "Lisans",
                    kpssScoreType = "P3",
                    tableName = "Tablo-3",
                    generalCode = "4001",
                    positionCount = 1,
                    totalQuota = 4,
                    institutionCount = 1,
                ),
            ),
            qualifications = mapOf(
                "2001" to CentralQualificationDto(
                    code = "2001",
                    category = "education",
                    level = CentralPlacementFilterEngine.LEVEL_ORTAOGRETIM,
                    summary = "Ortaöğretim kurumlarının herhangi bir alanından mezun olmak.",
                    positionCount = 1,
                ),
                "2023" to CentralQualificationDto(
                    code = "2023",
                    category = "education",
                    level = CentralPlacementFilterEngine.LEVEL_ORTAOGRETIM,
                    summary = "Elektrik-Elektronik Teknolojisi alanından mezun olmak.",
                    relatedPrograms = listOf("Elektrik Tesisatları", "Endüstriyel Bakım"),
                    positionCount = 1,
                ),
                "3001" to CentralQualificationDto(
                    code = "3001",
                    category = "education",
                    level = CentralPlacementFilterEngine.LEVEL_ONLISANS,
                    summary = "Herhangi bir önlisans programından mezun olmak.",
                    positionCount = 1,
                ),
                "4001" to CentralQualificationDto(
                    code = "4001",
                    category = "education",
                    level = CentralPlacementFilterEngine.LEVEL_LISANS,
                    summary = "Herhangi bir lisans programından mezun olmak.",
                    positionCount = 1,
                ),
                "7348" to CentralQualificationDto(
                    code = "7348",
                    category = "special_condition",
                    level = "common",
                    summary = "Destek personeli özel şartlarını taşımak.",
                    extendedDetail = "Vardiyalı çalışmaya engel sağlık sorunu bulunmamak.",
                    requiredDocumentHint = "Sağlık Kurulu Raporu",
                    positionCount = 1,
                ),
            ),
            positions = listOf(
                CentralPositionDto(
                    osymCode = "102010101",
                    sbbRecordNo = "1",
                    level = CentralPlacementFilterEngine.LEVEL_ORTAOGRETIM,
                    kpssScoreType = "P94",
                    institution = "DSİ Genel Müdürlüğü",
                    employmentType = "Sözleşmeli",
                    title = "Destek Personeli",
                    province = "Ankara",
                    district = "Çankaya",
                    quota = 3,
                    qualificationCodes = listOf("2001", "7348"),
                    isGeneralEducation = true,
                    hasSpecialConditions = true,
                ),
                CentralPositionDto(
                    osymCode = "102010102",
                    sbbRecordNo = "2",
                    level = CentralPlacementFilterEngine.LEVEL_ORTAOGRETIM,
                    kpssScoreType = "P94",
                    institution = "Eti Maden İşletmeleri",
                    employmentType = "Memur",
                    title = "Teknisyen",
                    province = "İzmir",
                    district = "Bornova",
                    quota = 2,
                    qualificationCodes = listOf("2023"),
                    isGeneralEducation = false,
                    hasSpecialConditions = false,
                ),
                CentralPositionDto(
                    osymCode = "202010201",
                    sbbRecordNo = "3",
                    level = CentralPlacementFilterEngine.LEVEL_ONLISANS,
                    kpssScoreType = "P93",
                    institution = "Gelir İdaresi Başkanlığı",
                    employmentType = "Memur",
                    title = "Büro Personeli",
                    province = "İstanbul",
                    district = "Fatih",
                    quota = 3,
                    qualificationCodes = listOf("3001"),
                    isGeneralEducation = true,
                    hasSpecialConditions = false,
                ),
                CentralPositionDto(
                    osymCode = "302010301",
                    sbbRecordNo = "4",
                    level = CentralPlacementFilterEngine.LEVEL_LISANS,
                    kpssScoreType = "P3",
                    institution = "Adalet Bakanlığı",
                    employmentType = "Memur",
                    title = "Uzman Yardımcısı",
                    province = "Ankara",
                    district = "Yenimahalle",
                    quota = 4,
                    qualificationCodes = listOf("4001"),
                    isGeneralEducation = true,
                    hasSpecialConditions = false,
                ),
            ),
        ),
    )

    private suspend fun awaitUntil(timeoutMs: Long = 3_000L, predicate: () -> Boolean) {
        val deadline = System.currentTimeMillis() + timeoutMs
        while (!predicate() && System.currentTimeMillis() < deadline) {
            delay(15L)
        }
        assertTrue("Beklenen durum ${timeoutMs}ms içinde oluşmadı", predicate())
    }

    @Test
    fun autoSelectsInitialLevelFromUserKpssProfile() = runBlocking {
        val bundle = buildSampleBundle()

        val vmP93 = CentralPlacementViewModel(
            repository = CentralPlacementRepository(bundle),
            appPreferencesStore = InMemoryAppPreferencesStore(initialProfile = LocalUserProfile(kpssType = "P93")),
        )
        awaitUntil { !vmP93.uiState.value.isLoading }
        assertEquals(CentralPlacementFilterEngine.LEVEL_ONLISANS, vmP93.uiState.value.selectedLevel)
        assertEquals("3001", vmP93.uiState.value.generalCodeForLevel)
        assertEquals(1, vmP93.uiState.value.positions.size)

        val vmP3 = CentralPlacementViewModel(
            repository = CentralPlacementRepository(bundle),
            appPreferencesStore = InMemoryAppPreferencesStore(initialProfile = LocalUserProfile(kpssType = "P3")),
        )
        awaitUntil { !vmP3.uiState.value.isLoading }
        assertEquals(CentralPlacementFilterEngine.LEVEL_LISANS, vmP3.uiState.value.selectedLevel)
        assertEquals("4001", vmP3.uiState.value.generalCodeForLevel)

        val vmDefault = CentralPlacementViewModel(
            repository = CentralPlacementRepository(bundle),
            appPreferencesStore = InMemoryAppPreferencesStore(initialProfile = LocalUserProfile(kpssType = null)),
        )
        awaitUntil { !vmDefault.uiState.value.isLoading }
        assertEquals(CentralPlacementFilterEngine.LEVEL_ORTAOGRETIM, vmDefault.uiState.value.selectedLevel)
        assertEquals("2001", vmDefault.uiState.value.generalCodeForLevel)
        assertEquals(2, vmDefault.uiState.value.positions.size)
    }

    @Test
    fun modeSwitchingInstitutionDrillDownAndFiltersWorkCorrectly() = runBlocking {
        val vm = CentralPlacementViewModel(
            repository = CentralPlacementRepository(buildSampleBundle()),
            appPreferencesStore = InMemoryAppPreferencesStore(initialProfile = LocalUserProfile(kpssType = "P94")),
        )
        awaitUntil { !vm.uiState.value.isLoading }

        assertEquals(CentralViewMode.INSTITUTIONS, vm.uiState.value.viewMode)
        assertEquals(2, vm.uiState.value.institutions.size)

        // Kuruma tıklandığında Kadrolar moduna geçip sadece o kurumu listelemeli
        vm.selectInstitution("DSİ Genel Müdürlüğü")
        assertEquals(CentralViewMode.POSITIONS, vm.uiState.value.viewMode)
        assertEquals("DSİ Genel Müdürlüğü", vm.uiState.value.selectedInstitution)
        assertEquals(1, vm.uiState.value.positions.size)
        assertEquals("102010101", vm.uiState.value.positions.first().osymCode)

        vm.clearInstitution()
        assertNull(vm.uiState.value.selectedInstitution)
        assertEquals(2, vm.uiState.value.positions.size)

        // Sadece 2001 filtresi
        vm.toggleGeneralOnly()
        assertTrue(vm.uiState.value.generalOnly)
        assertEquals(1, vm.uiState.value.positions.size)
        assertEquals("102010101", vm.uiState.value.positions.first().osymCode)

        // Özel şartsız + 2001 kesişimi boş; 2001 kapatılınca sadece özel şartsız kadro kalır
        vm.toggleNoSpecialConditions()
        assertEquals(0, vm.uiState.value.positions.size)
        vm.toggleGeneralOnly()
        assertEquals(1, vm.uiState.value.positions.size)
        assertEquals("102010102", vm.uiState.value.positions.first().osymCode)

        vm.clearAllFilters()
        assertFalse(vm.uiState.value.hasActiveFilters)
        assertEquals(2, vm.uiState.value.positions.size)
    }

    @Test
    fun qualificationDictionarySearchCodeDrillDownAndSheetsWork() = runBlocking {
        val vm = CentralPlacementViewModel(
            repository = CentralPlacementRepository(buildSampleBundle()),
            appPreferencesStore = InMemoryAppPreferencesStore(initialProfile = LocalUserProfile(kpssType = "P94")),
        )
        awaitUntil { !vm.uiState.value.isLoading }

        // Kod sözlüğünde 7348 arama
        vm.selectViewMode(CentralViewMode.QUALIFICATIONS)
        vm.updateQuery("7348")
        assertEquals(1, vm.uiState.value.qualifications.size)
        assertEquals("7348", vm.uiState.value.qualifications.first().code)

        // "Bu kodu isteyen kadroları gör" akışı
        vm.updateQuery("")
        vm.selectQualificationCodeFilter("7348")
        assertEquals(CentralViewMode.POSITIONS, vm.uiState.value.viewMode)
        assertEquals("7348", vm.uiState.value.selectedCode)
        assertEquals(1, vm.uiState.value.positions.size)

        // Kadro detay ve rehber alt sayfaları
        val pos = vm.uiState.value.positions.first()
        vm.openPositionDetail(pos)
        assertNotNull(vm.uiState.value.selectedPosition)
        assertEquals("102010101", vm.uiState.value.selectedPosition?.osymCode)
        vm.dismissPositionDetail()
        assertNull(vm.uiState.value.selectedPosition)

        vm.openGuideSheet()
        assertTrue(vm.uiState.value.showGuideSheet)
        vm.dismissGuideSheet()
        assertFalse(vm.uiState.value.showGuideSheet)
    }
}
