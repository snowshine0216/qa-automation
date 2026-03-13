"""
QA Defects Service Data Models

This package contains all data models for the QA Defects & Feature Risk Analysis System.
Models are organized into:

1. Configuration Models (dataclass) - YAML configuration loading
2. LLM Models (Pydantic) - Intent, analysis, and response models for LLM interactions
3. Orchestration Models (Pydantic) - Categorization and batch processing
4. Report Models (Pydantic) - Final synthesis and markdown rendering

Design Reference: docs/1_DESIGN_MODELS.md
"""

from qm_app.services.qa_service.qa_defects_service.models.qa_defects_config_models import (
    QADefectsLLMConfig,
    QADefectsBatchConfig,
    QADefectsJiraConfig,
    QADefectsReportConfig,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
    UserIntent,
    PRQualitySignal,
    DefectSummary,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_orchestration_models import (
    IssueCategoryBucket,
    IssueCategoryPlan,
    CategoryAnalysisResult,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_report_models import (
    RiskAssessment,
    RiskDistribution,
    RiskArea,
    TestPhase,
    FeatureReport,
    RiskMatrixRow,
    ReportRenderContext,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_tool_models import (
    JqlSearchResult,
    JiraContentItem,
    BatchJiraContentResult,
    GitHubPRItem,
    BatchPRResult,
    IssueKeyExtractResult,
)

__all__ = [
    # Configuration Models
    "QADefectsLLMConfig",
    "QADefectsBatchConfig",
    "QADefectsJiraConfig",
    "QADefectsReportConfig",
    # LLM Models
    "UserIntent",
    "PRQualitySignal",
    "DefectSummary",
    # Orchestration Models
    "IssueCategoryBucket",
    "IssueCategoryPlan",
    "CategoryAnalysisResult",
    # Report Models
    "RiskAssessment",
    "RiskDistribution",
    "RiskArea",
    "TestPhase",
    "FeatureReport",
    "RiskMatrixRow",
    "ReportRenderContext",
    # Tool Output Models
    "JqlSearchResult",
    "JiraContentItem",
    "BatchJiraContentResult",
    "GitHubPRItem",
    "BatchPRResult",
    "IssueKeyExtractResult",
]
