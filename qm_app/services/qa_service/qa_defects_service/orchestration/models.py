"""
QA Defects Orchestration Models

Dataclass models for orchestration layer state management.
These are INTERNAL models used by Python orchestration code,
not exposed to LLM agents.

Design Reference: docs/5_DESIGN_ORCHESTRATOR.md - Section 3
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
    UserIntent,
    DefectSummary,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_orchestration_models import (
    IssueCategoryPlan,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_tool_models import (
    BatchDefectContextResult,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_report_models import (
    FeatureReport,
)


# =============================================================================
# Orchestrator Result Model
# =============================================================================


@dataclass(frozen=True)
class OrchestratorResult:
    """
    Final result from process_user_request.

    Immutable dataclass for internal orchestration state.
    """

    success: bool
    report: Optional[FeatureReport] = None
    markdown_output: Optional[str] = None
    report_file_path: Optional[Path] = None  # Path where report was saved
    error: Optional[str] = None
    friendly_message: Optional[str] = None


# =============================================================================
# Phase Context Model
# =============================================================================


@dataclass(frozen=True)
class PhaseContext:
    """
    Immutable context passed between orchestration phases.

    Each phase creates a new PhaseContext via dataclasses.replace():

        ctx = replace(ctx, intent=intent_result.intent, focus_context=intent_result.intent.focus_context)

    This pattern is explicit about which fields are updated.

    Design Decision: Use dataclasses.replace() for immutable state transitions
    instead of custom .with_field() methods. This reduces boilerplate and makes
    state transitions more explicit.
    """

    user_input: str
    intent: Optional[UserIntent] = None
    jql: Optional[str] = None
    issue_keys: tuple[str, ...] = ()  # Immutable tuple
    context_result: Optional[BatchDefectContextResult] = None
    category_plan: Optional[IssueCategoryPlan] = None
    defect_summaries: tuple[DefectSummary, ...] = ()  # Immutable tuple
    focus_context: Optional[str] = None


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "OrchestratorResult",
    "PhaseContext",
]
