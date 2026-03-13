"""
QA Defects Orchestration - Phase 2: JQL Handling

This module implements the JQL handling phase of the orchestrator.
It handles JQL generation (FEATURE_ANALYSIS), validation (JQL_ANALYSIS),
and direct issue key handling (ISSUE_ANALYSIS).

Design Reference: docs/5_DESIGN_ORCHESTRATOR.md - Section 4.2
"""

from dataclasses import dataclass
from typing import Optional

from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
    UserIntent,
)
from qm_app.services.jira_service.utils.jql_validation import (
    validate_jql,
)


# =============================================================================
# Result Types
# =============================================================================


@dataclass(frozen=True)
class JqlResult:
    """
    Result of JQL handling phase.

    Immutable dataclass containing JQL or issue keys based on intent type.
    """

    success: bool
    jql: Optional[str] = None
    issue_keys: tuple[str, ...] = ()
    error: Optional[str] = None


# =============================================================================
# Pure Functions
# =============================================================================


def generate_jql_for_feature(intent: UserIntent) -> str:
    """
    Generate JQL for FEATURE_ANALYSIS intent.

    Pure function that delegates to UserIntent.generate_jql().
    This is the ONLY way to get JQL - ensuring deterministic generation.

    Args:
        intent: UserIntent with FEATURE_ANALYSIS type

    Returns:
        Generated JQL string
    """
    return intent.generate_jql()


# =============================================================================
# Phase Implementation
# =============================================================================


async def handle_jql_phase(intent: UserIntent) -> JqlResult:
    """
    Phase 2: Handle JQL generation or validation.

    This phase:
    1. For FEATURE_ANALYSIS: Generate JQL using UserIntent.generate_jql()
    2. For JQL_ANALYSIS: Validate user-provided JQL via validate_jql()
    3. For ISSUE_ANALYSIS: Skip JQL, use issue_keys directly

    Args:
        intent: Classified user intent from Phase 1

    Returns:
        JqlResult with JQL or issue keys

    Example:
        >>> # For FEATURE_ANALYSIS
        >>> result = await handle_jql_phase(feature_intent)
        >>> print(result.jql)
        'type = Defect AND parent = "BCDA-7522"'

        >>> # For ISSUE_ANALYSIS
        >>> result = await handle_jql_phase(issue_intent)
        >>> print(result.issue_keys)
        ('BCDA-7997', 'BCDA-7998')
    """
    if intent.intent_type == "JQL_ANALYSIS":
        return await _handle_jql_analysis(intent)

    if intent.intent_type == "FEATURE_ANALYSIS":
        return _handle_feature_analysis(intent)

    if intent.intent_type == "ISSUE_ANALYSIS":
        return _handle_issue_analysis(intent)

    return JqlResult(
        success=False,
        error=f"Unknown intent type: {intent.intent_type}",
    )


async def _handle_jql_analysis(intent: UserIntent) -> JqlResult:
    """
    Handle JQL_ANALYSIS intent by validating user-provided JQL.

    Args:
        intent: UserIntent with JQL_ANALYSIS type

    Returns:
        JqlResult with validated JQL or error
    """
    validation = await validate_jql(intent.raw_user_jql)

    if not validation.valid:
        return JqlResult(
            success=False,
            error=validation.error_message,
        )

    if validation.exceeded_threshold:
        return JqlResult(
            success=False,
            error=(
                f"Query would return {validation.result_count} issues, "
                f"which exceeds the limit of {validation.threshold}. "
                "Please narrow your search."
            ),
        )

    return JqlResult(success=True, jql=intent.raw_user_jql)


def _handle_feature_analysis(intent: UserIntent) -> JqlResult:
    """
    Handle FEATURE_ANALYSIS intent by generating JQL.

    Args:
        intent: UserIntent with FEATURE_ANALYSIS type

    Returns:
        JqlResult with generated JQL
    """
    jql = generate_jql_for_feature(intent)
    return JqlResult(success=True, jql=jql)


def _handle_issue_analysis(intent: UserIntent) -> JqlResult:
    """
    Handle ISSUE_ANALYSIS intent by using issue_keys directly.

    Args:
        intent: UserIntent with ISSUE_ANALYSIS type

    Returns:
        JqlResult with issue_keys tuple
    """
    return JqlResult(
        success=True,
        issue_keys=tuple(intent.issue_keys),
    )


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "JqlResult",
    "generate_jql_for_feature",
    "handle_jql_phase",
]
