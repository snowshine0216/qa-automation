"""
QA Defects Orchestration - Phase 1: Intent Classification

This module implements the intent classification phase of the orchestrator.
It wraps the IntentClassifierAgent call and returns a typed result.

Design Reference: docs/5_DESIGN_ORCHESTRATOR.md - Section 4.1
"""

from dataclasses import dataclass
from typing import Optional

from agents import Runner

from qm_app.services.qa_service.qa_defects_service.sub_agents.intent_classifier_agent import (
    create_intent_classifier_agent,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
    UserIntent,
)


# =============================================================================
# Result Types
# =============================================================================


@dataclass(frozen=True)
class IntentResult:
    """
    Result of intent classification phase.

    Immutable dataclass containing the classification outcome.
    """

    success: bool
    intent: Optional[UserIntent] = None
    error: Optional[str] = None


# =============================================================================
# Phase Implementation
# =============================================================================


async def classify_intent_phase(user_input: str) -> IntentResult:
    """
    Phase 1: Classify user intent using IntentClassifierAgent.

    This phase:
    1. Creates IntentClassifierAgent
    2. Runs it with user input via Runner.run()
    3. Checks if intent is valid (not rejected)
    4. Returns validated intent wrapped in IntentResult

    Args:
        user_input: Raw user request string

    Returns:
        IntentResult with classification outcome

    Example:
        >>> result = await classify_intent_phase("Analyze feature BCDA-7522")
        >>> if result.success:
        ...     print(result.intent.intent_type)
        'FEATURE_ANALYSIS'
    """
    try:
        intent_agent = create_intent_classifier_agent()
        run_result = await Runner.run(intent_agent, user_input)
        intent: UserIntent = run_result.final_output

        # Check for rejection (Python decides, based on agent output)
        if not intent.is_valid_intent():
            return IntentResult(
                success=False,
                intent=intent,
                error=intent.reject_reason or "Request not supported",
            )

        return IntentResult(success=True, intent=intent)

    except Exception as e:
        return IntentResult(
            success=False,
            error=f"Intent classification failed: {str(e)}",
        )


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "IntentResult",
    "classify_intent_phase",
]
