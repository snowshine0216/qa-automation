"""
Guardrail Output Models for QA Plan Service.

Pydantic models for LLM-facing guardrail outputs.
Following code style: Pydantic for LLM/API, dataclass for internal config.

Design Reference: docs/2_INPUT_GUARDRAILS_ORCHESTRATION_SHELL_TDD_DESIGN.md
Stage: 2.1 - Input Guardrails & Orchestration Shell
"""

from pydantic import BaseModel, Field


# =============================================================================
# WorkRelevanceOutput (LLM Structured Output)
# =============================================================================


class WorkRelevanceOutput(BaseModel):
    """
    Output from work relevance guardrail check.

    Used as structured output type for OpenAI Agents SDK guardrail agent.
    The guardrail LLM returns this model to indicate whether user input
    is relevant to MicroStrategy QA/Dev work.

    Attributes:
        is_relevant: True if input relates to MicroStrategy QA/Dev work
        reasoning: Brief explanation of the relevance decision
        confidence: Confidence score from 0.0 to 1.0
    """

    is_relevant: bool = Field(
        ...,
        description="True if input is related to MicroStrategy QA/Dev work",
    )
    reasoning: str = Field(
        ...,
        description="Brief explanation of the relevance decision",
    )
    confidence: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Confidence score (0.0 to 1.0)",
    )


# =============================================================================
# GuardrailRejection (User-Facing Response)
# =============================================================================


class GuardrailRejection(BaseModel):
    """
    Response when guardrail rejects the request.

    Provides a polite refusal with context for the user.
    Used when WorkRelevanceOutput.is_relevant is False.
    """

    rejected: bool = Field(default=True)
    reasoning: str = Field(..., description="Why the request was rejected")
    refusal_message: str = Field(
        ...,
        description="User-friendly message explaining the service scope",
    )

    @classmethod
    def from_work_relevance(cls, output: WorkRelevanceOutput) -> "GuardrailRejection":
        """
        Create rejection from WorkRelevanceOutput.

        Factory method to create a user-friendly rejection response
        from the LLM's relevance check output.

        Args:
            output: WorkRelevanceOutput with is_relevant=False

        Returns:
            GuardrailRejection with polite refusal message
        """
        return cls(
            rejected=True,
            reasoning=output.reasoning,
            refusal_message=(
                "I'm sorry, but I can only help with MicroStrategy software development "
                "and Quality Assurance tasks. Your request appears to be outside this scope. "
                "Please provide a Jira ticket, GitHub PR, or Confluence page related to "
                "MicroStrategy work."
            ),
        )


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "WorkRelevanceOutput",
    "GuardrailRejection",
]
