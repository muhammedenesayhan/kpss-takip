package com.kamufirsat.app.data.remote.dto

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

// --- JSON DTO'ları (assets/central_placement_kpss_2026_2.json & /api/v1/central-placement/*) ---

@Serializable
data class CentralRequiredDocumentDto(
    val id: String = "",
    val title: String = "",
    val description: String = "",
    val mandatory: Boolean = true,
)

@Serializable
data class CentralGuideSectionDto(
    val id: String = "",
    val title: String = "",
    val items: List<String> = emptyList(),
)

@Serializable
data class CentralLevelSummaryDto(
    val code: String = "",
    val label: String = "",
    @SerialName("kpss_score_type") val kpssScoreType: String = "",
    @SerialName("table_name") val tableName: String = "",
    @SerialName("general_code") val generalCode: String = "",
    @SerialName("position_count") val positionCount: Int = 0,
    @SerialName("total_quota") val totalQuota: Int = 0,
    @SerialName("institution_count") val institutionCount: Int = 0,
)

@Serializable
data class CentralQualificationDto(
    val code: String = "",
    val category: String = "",
    val level: String = "",
    val summary: String = "",
    @SerialName("extended_detail") val extendedDetail: String = "",
    @SerialName("related_programs") val relatedPrograms: List<String> = emptyList(),
    @SerialName("required_document_hint") val requiredDocumentHint: String = "",
    @SerialName("position_count") val positionCount: Int = 0,
)

@Serializable
data class CentralPositionDto(
    @SerialName("osym_code") val osymCode: String = "",
    @SerialName("sbb_record_no") val sbbRecordNo: String = "",
    val level: String = "",
    @SerialName("kpss_score_type") val kpssScoreType: String = "",
    val institution: String = "",
    @SerialName("employment_type") val employmentType: String = "",
    val title: String = "",
    val province: String = "",
    val district: String = "",
    @SerialName("unit_name") val unitName: String = "",
    val organization: String = "",
    @SerialName("service_class") val serviceClass: String = "",
    val degree: String = "",
    val quota: Int = 1,
    @SerialName("qualification_codes") val qualificationCodes: List<String> = emptyList(),
    @SerialName("is_general_education") val isGeneralEducation: Boolean = false,
    @SerialName("has_special_conditions") val hasSpecialConditions: Boolean = false,
)

@Serializable
data class CentralPlacementBundleDto(
    @SerialName("schema_version") val schemaVersion: Int = 1,
    @SerialName("period_code") val periodCode: String = "",
    val title: String = "",
    @SerialName("start_date") val startDate: String = "",
    @SerialName("end_date") val endDate: String = "",
    @SerialName("end_time") val endTime: String = "23:59",
    @SerialName("max_preferences") val maxPreferences: Int = 30,
    @SerialName("apply_url") val applyUrl: String = "",
    @SerialName("guide_url") val guideUrl: String = "",
    @SerialName("exam_dates_summary") val examDatesSummary: String = "",
    @SerialName("generated_at") val generatedAt: String = "",
    val disclaimer: String = "",
    @SerialName("required_documents") val requiredDocuments: List<CentralRequiredDocumentDto> = emptyList(),
    @SerialName("guide_sections") val guideSections: List<CentralGuideSectionDto> = emptyList(),
    val levels: List<CentralLevelSummaryDto> = emptyList(),
    val qualifications: Map<String, CentralQualificationDto> = emptyMap(),
    val positions: List<CentralPositionDto> = emptyList(),
)

/**
 * `GET /api/v1/central-placement/overview` yanıt şeması.
 */
@Serializable
data class CentralPlacementOverviewDto(
    @SerialName("schema_version") val schemaVersion: Int = 1,
    @SerialName("period_code") val periodCode: String = "",
    val title: String = "",
    @SerialName("start_date") val startDate: String = "",
    @SerialName("end_date") val endDate: String = "",
    @SerialName("end_time") val endTime: String = "23:59",
    @SerialName("max_preferences") val maxPreferences: Int = 30,
    @SerialName("apply_url") val applyUrl: String = "",
    @SerialName("guide_url") val guideUrl: String = "",
    @SerialName("exam_dates_summary") val examDatesSummary: String = "",
    @SerialName("generated_at") val generatedAt: String = "",
    val disclaimer: String = "",
    @SerialName("required_documents") val requiredDocuments: List<CentralRequiredDocumentDto> = emptyList(),
    @SerialName("guide_sections") val guideSections: List<CentralGuideSectionDto> = emptyList(),
    val levels: List<CentralLevelSummaryDto> = emptyList(),
    @SerialName("total_positions") val totalPositions: Int = 0,
    @SerialName("total_quota") val totalQuota: Int = 0,
    @SerialName("total_institutions") val totalInstitutions: Int = 0,
    @SerialName("total_qualifications") val totalQualifications: Int = 0,
)

// --- Domain Modelleri (bellekte çözümlenmiş ve zenginleştirilmiş) ---

data class CentralQualificationDetail(
    val code: String,
    val category: String,
    val level: String,
    val summary: String,
    val extendedDetail: String = "",
    val relatedPrograms: List<String> = emptyList(),
    val requiredDocumentHint: String = "",
    val positionCount: Int = 0,
)

data class CentralPosition(
    val osymCode: String,
    val sbbRecordNo: String,
    val level: String,
    val kpssScoreType: String,
    val institution: String,
    val employmentType: String,
    val title: String,
    val province: String,
    val district: String,
    val unitName: String = "",
    val organization: String = "",
    val serviceClass: String = "",
    val degree: String = "",
    val quota: Int = 1,
    val qualificationCodes: List<String> = emptyList(),
    val isGeneralEducation: Boolean = false,
    val hasSpecialConditions: Boolean = false,
    val qualifications: List<CentralQualificationDetail> = emptyList(),
    val requiredDocuments: List<String> = emptyList(),
    val officialDomain: String = "",
    val logoUrl: String = "",
    val institutionCategory: String = "public",
)

data class CentralInstitutionSummary(
    val institution: String,
    val level: String,
    val positionCount: Int,
    val totalQuota: Int,
    val provinces: List<String>,
    val sampleTitles: List<String>,
    val hasGeneralEducation: Boolean,
    val officialDomain: String = "",
    val logoUrl: String = "",
    val institutionCategory: String = "public",
)

data class CentralPlacementBundle(
    val schemaVersion: Int = 1,
    val periodCode: String = "",
    val title: String = "",
    val startDate: String = "",
    val endDate: String = "",
    val endTime: String = "23:59",
    val maxPreferences: Int = 30,
    val applyUrl: String = "",
    val guideUrl: String = "",
    val examDatesSummary: String = "",
    val generatedAt: String = "",
    val disclaimer: String = "",
    val requiredDocuments: List<CentralRequiredDocumentDto> = emptyList(),
    val guideSections: List<CentralGuideSectionDto> = emptyList(),
    val levels: List<CentralLevelSummaryDto> = emptyList(),
    val qualifications: Map<String, CentralQualificationDetail> = emptyMap(),
    val positions: List<CentralPosition> = emptyList(),
) {
    val totalPositions: Int
        get() = positions.size

    val totalQuota: Int
        get() = positions.sumOf { it.quota }
}
