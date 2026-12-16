package com.kamufirsat.app.core.util

import com.kamufirsat.app.data.local.entity.ListingEntity
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test

class InstitutionGrouperTest {

    private val sampleListings = listOf(
        ListingEntity(
            id = 1,
            uid = "u-1",
            source = "kariyer_kapisi",
            institution = "Sağlık Bakanlığı",
            title = "Sözleşmeli Personel Alımı",
            positionsJson = """[{"title":"Büro Personeli","count":"15","location":"Ankara"},{"title":"Destek Personeli","count":"10","location":"İstanbul"}]""",
            positionSummary = "Büro Personeli, Destek Personeli",
            totalCount = "25 kişi",
            locations = "Ankara, İstanbul",
            provincesJson = """["Ankara","İstanbul"]""",
            kpssCodesJson = """["P94"]""",
            minScoreNumeric = 65.0,
            status = "aktif",
            eligibility = "eligible",
            verified = true,
            endDate = "2026-12-18",
            daysRemaining = 5,
        ),
        ListingEntity(
            id = 2,
            uid = "u-2",
            source = "iskur",
            institution = "Sağlık Bakanlığı",
            title = "81 İl İşçi Alımı",
            positionsJson = "[]",
            positionSummary = "Temizlik Görevlisi, Güvenlik Görevlisi",
            totalCount = "40 kişi",
            locations = "Türkiye Geneli",
            provincesJson = """["TÜRKİYE GENELİ"]""",
            kpssCodesJson = """["NONE"]""",
            kpssRequired = "no",
            hasSpecialConditions = true,
            status = "aktif",
            eligibility = "attention",
            verified = true,
            endDate = "2026-12-25",
            daysRemaining = 12,
        ),
        ListingEntity(
            id = 3,
            uid = "u-3",
            source = "kariyer_kapisi",
            institution = "Adalet Bakanlığı",
            title = "Zabıt Katibi Alımı",
            positionsJson = "[]",
            positionSummary = "Zabıt Katibi",
            totalCount = "20 kişi",
            locations = "İzmir",
            provincesJson = """["İzmir"]""",
            kpssCodesJson = """["P94"]""",
            minScoreNumeric = 70.0,
            status = "aktif",
            eligibility = "eligible",
            verified = true,
            endDate = "2026-12-16",
            daysRemaining = 3,
        ),
    )

    @Test
    fun groupsByInstitutionCountsPositionsAndFormatsMonograms() {
        val grouped = InstitutionGrouper.groupInstitutions(sampleListings, sort = "deadline_asc")
        assertEquals(2, grouped.size)
        assertEquals("Adalet Bakanlığı", grouped[0].institution)
        assertEquals("Sağlık Bakanlığı", grouped[1].institution)

        val saglik = grouped[1]
        assertEquals(2, saglik.listingCount)
        assertEquals(4, saglik.positionCount)
        assertEquals("65 kişi", saglik.totalQuotaSummary)
        assertTrue(saglik.isNationwide)
        assertEquals("TÜRKİYE GENELİ", saglik.provinces.first())
        assertEquals(listOf("P94", "NONE"), saglik.kpssCodes)
        assertEquals(65.0, saglik.minScoreNumeric)

        assertEquals("SB", InstitutionGrouper.monogramFor("T.C. Sağlık Bakanlığı"))
        assertEquals("DS", InstitutionGrouper.monogramFor("DSİ Genel Müdürlüğü"))
    }

    @Test
    fun buildsSeparatePositionsAndProvincesAndFiltersPositionsByProvince() {
        val detail = InstitutionGrouper.buildInstitutionDetail("Sağlık Bakanlığı", sampleListings)
        assertNotNull(detail)
        val d = detail!!

        assertEquals(4, d.positions.size)
        assertEquals(
            listOf("Büro Personeli", "Destek Personeli", "Temizlik Görevlisi", "Güvenlik Görevlisi"),
            d.positions.map { it.positionTitle },
        )

        assertEquals(
            listOf("TÜRKİYE GENELİ", "Ankara", "İstanbul"),
            d.provinces.map { it.province },
        )
        assertTrue(d.provinces.first().isNationwide)
        assertEquals(2, d.provinces.first().positionCount)

        // Ankara seçildiğinde Ankara'daki Büro Personeli + Türkiye Geneli kadroları kalmalı; İstanbul'a özel Destek Personeli dışlanmalı
        val ankaraFiltered = InstitutionGrouper.filterPositionsByProvince(d.positions, "Ankara")
        assertEquals(3, ankaraFiltered.size)
        assertTrue(ankaraFiltered.any { it.positionTitle == "Büro Personeli" })
        assertTrue(ankaraFiltered.none { it.positionTitle == "Destek Personeli" })
    }

    @Test
    fun resolvesVerifiedHighResLogosSkipsAggregatorsAndClassifiesCategories() {
        assertEquals("saglik.gov.tr", InstitutionGrouper.resolveOfficialDomain("T.C. Sağlık Bakanlığı"))
        assertEquals("gib.gov.tr", InstitutionGrouper.resolveOfficialDomain("Gelir İdaresi Başkanlığı"))
        assertEquals("etimaden.gov.tr", InstitutionGrouper.resolveOfficialDomain("Eti Maden İşletmeleri Genel Müdürlüğü"))
        assertEquals("dsi.gov.tr", InstitutionGrouper.resolveOfficialDomain("DSİ Genel Müdürlüğü"))
        assertEquals("tarimorman.gov.tr", InstitutionGrouper.resolveOfficialDomain("Tarım ve Orman Bakanlığı"))
        assertEquals("hsk.gov.tr", InstitutionGrouper.resolveOfficialDomain("Hakimler ve Savcılar Kurulu"))
        assertEquals("atk.gov.tr", InstitutionGrouper.resolveOfficialDomain("Adli Tıp Kurumu Başkanlığı"))
        assertEquals("ab.gov.tr", InstitutionGrouper.resolveOfficialDomain("Avrupa Birliği Başkanlığı"))
        assertEquals("bandirma.edu.tr", InstitutionGrouper.resolveOfficialDomain("Bandırma Onyedi Eylül Üniversitesi"))
        assertEquals("sivas.edu.tr", InstitutionGrouper.resolveOfficialDomain("Sivas Bilim ve Teknoloji Üniversitesi"))

        // Doğrulanmış kurumlar yüksek çözünürlüklü HTTPS SVG/PNG döndürmeli ve ASLA google.com/s2/favicons kullanmamalı
        val verifiedNames = listOf(
            "Sağlık Bakanlığı",
            "Gelir İdaresi Başkanlığı",
            "Eti Maden",
            "DSİ Genel Müdürlüğü",
            "Tarım ve Orman Bakanlığı",
            "Adalet Bakanlığı",
            "Hakimler ve Savcılar Kurulu",
            "Bandırma Onyedi Eylül Üniversitesi",
            "Sivas Bilim ve Teknoloji Üniversitesi",
            "Mardin Artuklu Üniversitesi Rektörlüğünden",
            "Cumhurbaşkanlığı Siber Güvenlik Başkanlığından",
        )
        verifiedNames.forEach { name ->
            val logo = InstitutionGrouper.resolveLogoUrl(name)
            assertTrue("Doğrulanmış logo https:// olmalı ($name): $logo", logo.startsWith("https://"))
            assertTrue("s2/favicons asla kullanılmamalı ($name)", !logo.contains("s2/favicons", ignoreCase = true))
        }

        // Doğrulanmış yüksek çözünürlüklü logosu olmayan kurumlar boş logoUrl döndürmeli (keskin vektörel kategori rozeti için)
        assertEquals(
            "",
            InstitutionGrouper.resolveLogoUrl("Örnek Yerel Kamu Kurumu"),
        )

        // Doğrudan üniversite (.edu.tr) bağlantısından domain çıkarımı
        assertEquals(
            "personel.istanbul.edu.tr",
            InstitutionGrouper.resolveOfficialDomain(
                institutionName = "İstanbul Üniversitesi",
                officialUrls = listOf("https://personel.istanbul.edu.tr/ilan"),
            ),
        )

        // Genel portal/toplayıcı alan adları (kariyerkapisi.gov.tr dahil!) kesinlikle atlanmalı
        assertEquals(
            "",
            InstitutionGrouper.resolveOfficialDomain(
                institutionName = "Örnek Yerel Kurum",
                officialUrls = listOf(
                    "https://kariyerkapisi.gov.tr/isealim/123",
                    "https://isealimkariyerkapisi.cbiko.gov.tr/ilan/123",
                    "https://kariyerkapisi.cbiko.gov.tr/ilan/123",
                    "https://www.turkiye.gov.tr/kamu-ilan",
                    "https://www.resmigazete.gov.tr/ilanlar/456",
                    "https://esube.iskur.gov.tr/ilan/789",
                ),
            ),
        )
        assertEquals(
            "",
            InstitutionGrouper.resolveLogoUrl(
                institutionName = "Örnek Yerel Kurum",
                officialUrls = listOf("https://kariyerkapisi.gov.tr/isealim/123"),
            ),
        )

        // Kategori sınıflandırması (tüm 10 kategori)
        assertEquals("health", InstitutionGrouper.resolveCategory("T.C. Sağlık Bakanlığı"))
        assertEquals("justice", InstitutionGrouper.resolveCategory("Hakimler ve Savcılar Kurulu"))
        assertEquals("university", InstitutionGrouper.resolveCategory("Sivas Bilim ve Teknoloji Üniversitesi"))
        assertEquals("security", InstitutionGrouper.resolveCategory("Emniyet Genel Müdürlüğü Polis Akademisi"))
        assertEquals("economy", InstitutionGrouper.resolveCategory("Gelir İdaresi Başkanlığı"))
        assertEquals("agriculture", InstitutionGrouper.resolveCategory("Tarım ve Orman Bakanlığı"))
        assertEquals("energy_water", InstitutionGrouper.resolveCategory("Devlet Su İşleri Genel Müdürlüğü"))
        assertEquals("municipality", InstitutionGrouper.resolveCategory("Ankara Büyükşehir Belediyesi"))
        assertEquals("ministry", InstitutionGrouper.resolveCategory("Avrupa Birliği Başkanlığı"))
        assertEquals("public", InstitutionGrouper.resolveCategory("Örnek Yerel Kurum"))

        // Offline gruplama çıktısı da officialDomain, verified high-res logoUrl & institutionCategory doldurmalı
        val grouped = InstitutionGrouper.groupInstitutions(sampleListings)
        val saglikSummary = grouped.first { it.institution == "Sağlık Bakanlığı" }
        assertEquals("saglik.gov.tr", saglikSummary.officialDomain)
        assertEquals("health", saglikSummary.institutionCategory)
        assertTrue(saglikSummary.logoUrl.startsWith("https://"))
        assertTrue(!saglikSummary.logoUrl.contains("s2/favicons", ignoreCase = true))
    }

    @Test
    fun `normalizeName cleans Turkish ablative suffixes and NetworkFactory supports cold starts`() {
        assertEquals(
            "Mardin Artuklu Üniversitesi Rektörlüğü",
            InstitutionGrouper.normalizeName("Mardin Artuklu Üniversitesi Rektörlüğünden"),
        )
        assertEquals(
            "Cumhurbaşkanlığı Siber Güvenlik Başkanlığı",
            InstitutionGrouper.normalizeName("Cumhurbaşkanlığı Siber Güvenlik Başkanlığından:"),
        )
        assertEquals(
            "ORMAN GENEL MÜDÜRLÜĞÜ",
            InstitutionGrouper.normalizeName("ORMAN GENEL MÜDÜRLÜĞÜNDEN"),
        )
        assertTrue(com.kamufirsat.app.core.network.NetworkFactory.DEFAULT_READ_TIMEOUT_SECONDS >= 60L)
        assertTrue(com.kamufirsat.app.core.network.NetworkFactory.DEFAULT_CONNECT_TIMEOUT_SECONDS >= 30L)
    }
}
