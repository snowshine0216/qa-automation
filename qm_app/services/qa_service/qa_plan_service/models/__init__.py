"""
Pydantic Data Models

Defines all data models for the QA Plan Service:
- Intent: Intent classification models
- Materials: Material URLs and references
- QAPlan: QA Plan output models
- ConversationState: Session state tracking
- Review: Review feedback models
- ContentGathering: Content gathering data structures
- ConfigModels: Configuration dataclasses
- Evaluation: Evaluation agent result models
- Refactor: Refactor agent result models
"""

from qm_app.services.qa_service.qa_plan_service.models.conversation_state import (
    ConversationPhase,
    ConversationState,
    VALID_PHASE_TRANSITIONS,
    validate_phase_transition,
    create_initial_state,
)

from qm_app.services.qa_service.qa_plan_service.models.intent import (
    IntentType,
    MaterialReference,
    QAPlanIntent,
)

from qm_app.services.qa_service.qa_plan_service.models.content_gathering_models import (
    MaterialType,
    MaterialURLs,
    FetchTarget,
    FetchResult,
    BatchFetchResult,
    GatheringStats,
    RawMaterialEntry,
    DesignManifest,
    ContentGatheringResult,
)

from qm_app.services.qa_service.qa_plan_service.models.evaluation_agent import (
    QualityDimension,
    RecommendationType,
    DimensionScore,
    EvaluationResult,
)

from qm_app.services.qa_service.qa_plan_service.models.refactor_agent import (
    ChangeType,
    RefactorChange,
    RefactorResult,
)

__all__ = [
    # Conversation State
    "ConversationPhase",
    "ConversationState",
    "VALID_PHASE_TRANSITIONS",
    "validate_phase_transition",
    "create_initial_state",
    # Intent Classification Models
    "IntentType",
    "MaterialReference",
    "QAPlanIntent",
    # Content Gathering Models
    "MaterialType",
    "MaterialURLs",
    "FetchTarget",
    "FetchResult",
    "BatchFetchResult",
    "GatheringStats",
    "RawMaterialEntry",
    "DesignManifest",
    "ContentGatheringResult",
    # Evaluation Agent Models
    "QualityDimension",
    "RecommendationType",
    "DimensionScore",
    "EvaluationResult",
    # Refactor Agent Models
    "ChangeType",
    "RefactorChange",
    "RefactorResult",
]
