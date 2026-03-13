"""
Draft Agent Data Models.

Contains Pydantic and dataclass models for the QAPlanDraftAgent.

- DraftAgentContext: Pydantic model for LLM interface (used in prompt templates)
- DraftAgentResult: Frozen dataclass for internal result handling

Design Reference: docs/4_DRAFT_AGENT_TDD_DESIGN.md
"""

from dataclasses import dataclass
from typing import List, Optional

from pydantic import BaseModel, Field


# =============================================================================
# Pydantic Models (LLM Interface)
# =============================================================================


class DraftAgentContext(BaseModel):
    """Context passed to draft agent for QA plan generation.

    This model is serialized and passed to the agent system prompt
    or used in structured output parsing.

    Attributes:
        session_id: Unique session identifier for tracking
        user_input: Original user request text
        focus_areas: List of areas to focus on (e.g., ['security', 'performance'])
        special_instructions: Additional instructions provided by user
    """

    session_id: str = Field(..., description="Unique session identifier")
    user_input: str = Field(..., description="Original user request")
    focus_areas: List[str] = Field(
        default_factory=list,
        description="Focus areas for QA (e.g., security, performance)",
    )
    special_instructions: Optional[str] = Field(
        None,
        description="Special instructions from user",
    )


# =============================================================================
# Dataclass Models (Internal Use)
# =============================================================================


@dataclass(frozen=True)
class DraftAgentResult:
    """Result from draft agent execution.

    Immutable dataclass for internal result handling.
    Provides a clean interface for orchestrator consumption.

    Attributes:
        qa_plan_content: Generated QA plan markdown content
        artifact_path: Path where artifact was saved (if save_artifact was called)
        tokens_used: Total tokens used by the agent
        model_id: Model identifier used for generation
    """

    qa_plan_content: str
    artifact_path: Optional[str] = None
    tokens_used: int = 0
    model_id: str = ""

    def has_artifact(self) -> bool:
        """Check if artifact was saved successfully."""
        return self.artifact_path is not None and len(self.artifact_path) > 0


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "DraftAgentContext",
    "DraftAgentResult",
]
