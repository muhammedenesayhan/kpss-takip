package com.kamufirsat.app.data.repository

import com.kamufirsat.app.core.network.NetworkFactory
import com.kamufirsat.app.data.remote.dto.CentralPlacementBundleDto
import com.kamufirsat.app.data.remote.dto.CentralPositionDto
import com.kamufirsat.app.data.remote.dto.CentralQualificationDto
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.util.concurrent.atomic.AtomicInteger

class CentralPlacementFilterEngineTest {

    private val json = NetworkFactory.createJson()

    private val sampleJson = """
        {
          "schema_version": 1,
          "period_code": "KPSS-2026/2",
          "title": "KPSS-2026/2 Merkezi Yerleştirme Kılavuzu",
          "start_date": "2026-12-17",
          "end_date": "2026-12-24",
          "end_time": "23:59",
          "max_preferences": 30,
          "apply_url": "https://ais.osym.gov.tr",
          "guide_url": "https://www.osym.gov.tr",
          "exam_dates_summary": "2026 KPSS puanları geçerlidir.",
          "generated_at": "2026-12-17T12:00:00Z",
          "disclaimer": "Bağımsız bilgilendirme aracıdır.",
          "unknown_future_field": "ignored_safely",
          "required_documents": [
            {
              "id": "diploma",
              "title": "Diploma veya Geçici Mezuniyet Belgesi",
              "description": "Tercihlerin son günü itibarıyla mezuniyet şartı.",
              "mandatory": true
            }
          ],
          "guide_sections": [
            {
              "id": "genel_sartlar",
              "title": "Başvurma Genel Şartları",
              "items": ["657 sayılı Kanun 48. madde şartlarını taşımak."]
            }
          ],
          "levels": [
            {
              "code": "ortaogretim",
              "label": "Ortaöğretim (Lise)",
              "kpss_score_type": "P94",
              "table_name": "Tablo-1",
              "general_code": "2001",
              "position_count": 2,
              "total_quota": 5,
              "institution_count": 2
            },
            {
              "code": "onlisans",
              "label": "Ön Lisans",
              "kpss_score_type": "P93",
              "table_name": "Tablo-2",
              "general_code": "3001",
              "position_count": 1,
              "total_quota": 4,
              "institution_count": 1
            },
            {
              "code": "lisans",
              "label": "Lisans",
              "kpss_score_type": "P3",
              "table_name": "Tablo-3",
              "general_code": "4001",
              "position_count": 2,
              "total_quota": 7,
              "institution_count": 2
            }
          ],
          "qualifications": {
            "2001": {
              "code": "2001",
              "category": "education",
              "level": "ortaogretim",
              "summary": "Ortaöğretim kurumlarının herhangi bir alanından mezun olmak.",
              "extended_detail": "",
              "related_programs": [],
              "required_document_hint": "",
              "position_count": 2
            },
            "3001": {
              "code": "3001",
              "category": "education",
              "level": "onlisans",
              "summary": "Herhangi bir önlisans programından mezun olmak.",
              "extended_detail": "",
              "related_programs": ["Tüm Ön Lisans Programları"],
              "required_document_hint": "",
              "position_count": 1
            },
            "4001": {
              "code": "4001",
              "category": "education",
              "level": "lisans",
              "summary": "Herhangi bir lisans programından mezun olmak.",
              "extended_detail": "",
              "related_programs": [],
              "required_document_hint": "",
              "position_count": 1
            },
            "4611": {
              "code": "4611",
              "category": "education",
              "level": "lisans",
              "summary": "Elektrik-Elektronik Mühendisliği lisans programından mezun olmak.",
              "extended_detail": "",
              "related_programs": ["Elektrik Mühendisliği", "Elektronik ve Haberleşme Mühendisliği"],
              "required_document_hint": "",
              "position_count": 1
            },
            "6225": {
              "code": "6225",
              "category": "certificate",
              "level": "common",
              "summary": "M.E.B.'dan onaylı bilgisayar işletmeni sertifikasına sahip olmak.",
              "extended_detail": "Örgün eğitimde bilgisayar dersi aldığını transkript ile belgeleyenler de kabul edilir.",
              "related_programs": [],
              "required_document_hint": "MEB Onaylı Bilgisayar İşletmeni Sertifikası veya Transkript",
              "position_count": 2
            },
            "6551": {
              "code": "6551",
              "category": "driver_license",
              "level": "common",
              "summary": "B sınıfı sürücü belgesine sahip olmak.",
              "extended_detail": "",
              "related_programs": [],
              "required_document_hint": "Geçerli B Sınıfı Sürücü Belgesi",
              "position_count": 1
            },
            "7348": {
              "code": "7348",
              "category": "security",
              "level": "common",
              "summary": "Özel güvenlik görevlisi kimlik kartına sahip olmak.",
              "extended_detail": "5188 sayılı Kanun kapsamında geçerli silahlı/silahsız özel güvenlik kimlik kartı.",
              "related_programs": [],
              "required_document_hint": "Geçerli Özel Güvenlik Kimlik Kartı",
              "position_count": 1
            },
            "9999": {
              "code": "9999",
              "category": "special_condition",
              "level": "common",
              "summary": "Kullanılmayan test kodu.",
              "extended_detail": "",
              "related_programs": [],
              "required_document_hint": "",
              "position_count": 0
            }
          },
          "positions": [
            {
              "osym_code": "190001001",
              "sbb_record_no": "1001",
              "level": "ortaogretim",
              "kpss_score_type": "P94",
              "institution": "DEVLET SU İŞLERİ GENEL MÜDÜRLÜĞÜ",
              "employment_type": "657/4A",
              "title": "ŞOFÖR",
              "province": "ANKARA",
              "district": "ÇANKAYA",
              "unit_name": "Merkez Teşkilatı",
              "quota": 3,
              "qualification_codes": ["2001", "6551"],
              "is_general_education": true,
              "has_special_conditions": true
            },
            {
              "osym_code": "190001002",
              "sbb_record_no": "1002",
              "level": "ortaogretim",
              "kpss_score_type": "P94",
              "institution": "SAĞLIK BAKANLIĞI",
              "employment_type": "657/4A",
              "title": "HİZMETLİ",
              "province": "İZMİR",
              "district": "KONAK",
              "quota": 2,
              "qualification_codes": ["2001"],
              "is_general_education": true,
              "has_special_conditions": false
            },
            {
              "osym_code": "290002001",
              "sbb_record_no": "2001",
              "level": "onlisans",
              "kpss_score_type": "P93",
              "institution": "DEVLET SU İŞLERİ GENEL MÜDÜRLÜĞÜ",
              "employment_type": "399/II",
              "title": "KORUMA VE GÜVENLİK GÖREVLİSİ",
              "province": "İSTANBUL",
              "district": "FATİH",
              "quota": 4,
              "qualification_codes": ["3001", "7348", "6225"],
              "is_general_education": true,
              "has_special_conditions": true
            },
            {
              "osym_code": "390003001",
              "sbb_record_no": "3001",
              "level": "lisans",
              "kpss_score_type": "P3",
              "institution": "TCDD TAŞIMACILIK A.Ş. GENEL MÜDÜRLÜĞÜ",
              "employment_type": "399/II",
              "title": "MÜHENDİS",
              "province": "ÇANAKKALE",
              "district": "MERKEZ",
              "quota": 5,
              "qualification_codes": ["4611"],
              "is_general_education": false,
              "has_special_conditions": false
            },
            {
              "osym_code": "390003002",
              "sbb_record_no": "3002",
              "level": "lisans",
              "kpss_score_type": "P3",
              "institution": "SAĞLIK BAKANLIĞI",
              "employment_type": "657/4A",
              "title": "VERİ HAZIRLAMA VE KONTROL İŞLETMENİ",
              "province": "ŞANLIURFA",
              "district": "HALİLİYE",
              "quota": 2,
              "qualification_codes": ["4001", "6225"],
              "is_general_education": true,
              "has_special_conditions": true
            }
          ]
        }
    """.trimIndent()

    private fun parseSampleBundle() =
        CentralPlacementFilterEngine.buildBundle(
            json.decodeFromString<CentralPlacementBundleDto>(sampleJson),
        )

    @Test
    fun deserializesJsonAndRepositoryCachesSingleLoadOnJvm() = runBlocking {
        val readCalls = AtomicInteger(0)
        val repository = CentralPlacementRepository(
            dataSource = CentralPlacementDataSource {
                readCalls.incrementAndGet()
                sampleJson
            },
            json = json,
        )

        val first = repository.loadBundle()
        assertTrue(first.isSuccess)
        val bundle = first.getOrThrow()
        assertEquals("KPSS-2026/2", bundle.periodCode)
        assertEquals(30, bundle.maxPreferences)
        assertEquals(5, bundle.totalPositions)
        assertEquals(16, bundle.totalQuota)
        assertEquals(8, bundle.qualifications.size)
        assertEquals(1, readCalls.get())

        // Second call hits in-memory cache (0 extra reads)
        val second = repository.loadBundle()
        assertTrue(second.isSuccess)
        assertEquals(1, readCalls.get())
        assertNotNull(repository.getCachedBundleOrNull())

        // In-memory bundle constructor works directly for ViewModel tests
        val inMemoryRepo = CentralPlacementRepository(inMemoryBundle = bundle)
        assertEquals("KPSS-2026/2", inMemoryRepo.loadBundle().getOrThrow().periodCode)
    }

    @Test
    fun repositoryReturnsFailureOnInvalidJsonWithoutThrowing() = runBlocking {
        val repository = CentralPlacementRepository(
            dataSource = CentralPlacementDataSource { "{ not-valid-json" },
            json = json,
        )
        val result = repository.loadBundle()
        assertTrue(result.isFailure)
    }

    @Test
    fun hydratesQualificationsSynthesizesDocumentsAndHandlesUnknownCodeGracefully() {
        val qualMap = mapOf(
            "3001" to CentralQualificationDto(
                code = "3001",
                category = "education",
                level = "onlisans",
                summary = "Herhangi bir önlisans programından mezun olmak.",
            ),
            "7348" to CentralQualificationDto(
                code = "7348",
                category = "security",
                level = "common",
                summary = "Özel güvenlik görevlisi kimlik kartı.",
                extendedDetail = "5188 sayılı Kanun kapsamında geçerli kart.",
                requiredDocumentHint = "Geçerli Özel Güvenlik Kimlik Kartı",
            ),
            "6225" to CentralQualificationDto(
                code = "6225",
                category = "certificate",
                level = "common",
                summary = "Bilgisayar işletmeni sertifikası.",
                requiredDocumentHint = "Geçerli Özel Güvenlik Kimlik Kartı", // duplicate test
            ),
        )
        val raw = CentralPositionDto(
            osymCode = "290099999",
            sbbRecordNo = "999",
            level = "onlisans",
            kpssScoreType = "P93",
            institution = "DEVLET SU İŞLERİ GENEL MÜDÜRLÜĞÜ",
            employmentType = "399/II",
            title = "GÜVENLİK GÖREVLİSİ",
            province = "ANKARA",
            district = "MERKEZ",
            quota = 2,
            qualificationCodes = listOf("3001", "7348", "6225", "7999"),
        )

        val hydrated = CentralPlacementFilterEngine.hydratePosition(raw, qualMap)

        assertEquals(listOf("3001", "7348", "6225", "7999"), hydrated.qualifications.map { it.code })
        assertEquals("5188 sayılı Kanun kapsamında geçerli kart.", hydrated.qualifications[1].extendedDetail)
        assertTrue(hydrated.qualifications[3].summary.contains("7999"))
        assertTrue(hydrated.isGeneralEducation)
        assertTrue(hydrated.hasSpecialConditions)

        // Diploma always first, followed by deduplicated requiredDocumentHint values
        assertEquals(2, hydrated.requiredDocuments.size)
        assertTrue(hydrated.requiredDocuments[0].contains("Ön Lisans"))
        assertEquals("Geçerli Özel Güvenlik Kimlik Kartı", hydrated.requiredDocuments[1])

        // Institution domain, verified logo, and category resolved via InstitutionGrouper
        assertEquals("dsi.gov.tr", hydrated.officialDomain)
        assertTrue(hydrated.logoUrl.startsWith("https://"))
        assertEquals("energy_water", hydrated.institutionCategory)
    }

    @Test
    fun filtersPositionsByLevelGeneralOnlyNoSpecialConditionsCodeAndTurkishQuery() {
        val bundle = parseSampleBundle()

        // Level filter
        assertEquals(2, CentralPlacementFilterEngine.filterPositions(bundle, level = "ortaogretim").size)
        assertEquals(1, CentralPlacementFilterEngine.filterPositions(bundle, level = "onlisans").size)
        assertEquals(2, CentralPlacementFilterEngine.filterPositions(bundle, level = "lisans").size)

        // generalOnly (2001/3001/4001) excludes Mühendis (4611)
        val lisansGeneral = CentralPlacementFilterEngine.filterPositions(
            bundle = bundle,
            level = "lisans",
            generalOnly = true,
        )
        assertEquals(listOf("390003002"), lisansGeneral.map { it.osymCode })

        // noSpecialConditions keeps only positions without 1xxx/6xxx/7xxx codes
        val noSpecial = CentralPlacementFilterEngine.filterPositions(
            bundle = bundle,
            noSpecialConditions = true,
        )
        assertEquals(setOf("190001002", "390003001"), noSpecial.map { it.osymCode }.toSet())

        // Code filter
        val by6225 = CentralPlacementFilterEngine.filterPositions(bundle, code = "6225")
        assertEquals(setOf("290002001", "390003002"), by6225.map { it.osymCode }.toSet())

        // Turkish-aware query matching province (İZMİR -> izmir), title (ŞOFÖR -> şoför),
        // osymCode, and decoded qualification summary/extended_detail (5188 / sürücü)
        assertEquals(
            listOf("190001002"),
            CentralPlacementFilterEngine.filterPositions(bundle, query = "izmir hizmetli").map { it.osymCode },
        )
        assertEquals(
            listOf("190001001"),
            CentralPlacementFilterEngine.filterPositions(bundle, query = "sürücü").map { it.osymCode },
        )
        assertEquals(
            listOf("290002001"),
            CentralPlacementFilterEngine.filterPositions(bundle, query = "5188 istanbul").map { it.osymCode },
        )
        assertEquals(
            listOf("390003001"),
            CentralPlacementFilterEngine.filterPositions(bundle, query = "390003001").map { it.osymCode },
        )
    }

    @Test
    fun groupsByInstitutionSortedByQuotaWithLogosAndProvinces() {
        val bundle = parseSampleBundle()
        val summaries = CentralPlacementFilterEngine.groupByInstitution(bundle.positions)

        // Expected order by totalQuota desc:
        // 1) DSİ: 3 + 4 = 7 quota (2 positions)
        // 2) TCDD: 5 quota (1 position)
        // 3) Sağlık Bakanlığı: 2 + 2 = 4 quota (2 positions)
        assertEquals(3, summaries.size)
        assertEquals("DEVLET SU İŞLERİ GENEL MÜDÜRLÜĞÜ", summaries[0].institution)
        assertEquals(7, summaries[0].totalQuota)
        assertEquals(2, summaries[0].positionCount)
        assertTrue(summaries[0].hasGeneralEducation)
        assertEquals("dsi.gov.tr", summaries[0].officialDomain)
        assertTrue(summaries[0].logoUrl.isNotEmpty())
        assertEquals("energy_water", summaries[0].institutionCategory)
        assertEquals(listOf("ANKARA", "İSTANBUL"), summaries[0].provinces)

        assertEquals("TCDD TAŞIMACILIK A.Ş. GENEL MÜDÜRLÜĞÜ", summaries[1].institution)
        assertEquals(5, summaries[1].totalQuota)
        assertFalse(summaries[1].hasGeneralEducation)
        assertEquals("tcdd.gov.tr", summaries[1].officialDomain)

        assertEquals("SAĞLIK BAKANLIĞI", summaries[2].institution)
        assertEquals(4, summaries[2].totalQuota)
        assertEquals("saglik.gov.tr", summaries[2].officialDomain)
        assertEquals("health", summaries[2].institutionCategory)
    }

    @Test
    fun searchesQualificationDictionaryAndSortsAvailableProvinces() {
        val bundle = parseSampleBundle()

        // onlyUsed filters out 9999 (positionCount == 0)
        val used = CentralPlacementFilterEngine.searchQualifications(bundle, onlyUsed = true)
        assertEquals(7, used.size)
        assertFalse(used.any { it.code == "9999" })

        // Search inside relatedPrograms
        val byProgram = CentralPlacementFilterEngine.searchQualifications(
            bundle = bundle,
            query = "Haberleşme",
        )
        assertEquals(listOf("4611"), byProgram.map { it.code })

        // Search inside extendedDetail + category filter
        val byExtended = CentralPlacementFilterEngine.searchQualifications(
            bundle = bundle,
            category = "certificate",
            query = "transkript",
        )
        assertEquals(listOf("6225"), byExtended.map { it.code })

        // Level filter
        val lisansQuals = CentralPlacementFilterEngine.searchQualifications(bundle, level = "lisans")
        assertEquals(setOf("4001", "4611"), lisansQuals.map { it.code }.toSet())

        // Exact code match ranked first
        val exact = CentralPlacementFilterEngine.searchQualifications(bundle, query = "7348")
        assertEquals("7348", exact.first().code)

        // Available provinces sorted in Turkish lowercase order
        val allProvinces = CentralPlacementFilterEngine.availableProvinces(bundle)
        assertEquals(5, allProvinces.size)
        assertEquals("ANKARA", allProvinces.first())
        assertEquals(
            listOf("ANKARA", "İZMİR"),
            CentralPlacementFilterEngine.availableProvinces(bundle, level = "ortaogretim"),
        )
    }
}
