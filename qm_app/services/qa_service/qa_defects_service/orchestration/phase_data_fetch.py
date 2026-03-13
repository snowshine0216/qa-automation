"""
QA Defects Orchestration - Phase 3: Data Fetching

This module implements the data fetching phase of the orchestrator.
It fetches Jira content and associated PR data using the unified context tool.

Design Reference: docs/5_DESIGN_ORCHESTRATOR.md - Section 4.3
"""

import json
from dataclasses import dataclass
from typing import Optional, Dict, Any

from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
    fetch_issue_keys_by_jql_tool,
    fetch_defect_context_tool,
    normalize_tool_result,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_tool_models import (
    BatchDefectContextResult,
)


# =============================================================================
# Result Types
# =============================================================================


@dataclass(frozen=True)
class DataFetchResult:
    """
    Result of data fetching phase.

    Immutable dataclass containing unified context (Jira + PRs joined).
    """

    success: bool
    context_result: Optional[BatchDefectContextResult] = None
    issue_keys: tuple[str, ...] = ()
    error: Optional[str] = None


# =============================================================================
# Helper Functions
# =============================================================================


def _extract_error_message(result_data: Dict[str, Any]) -> str:
    """
    Extract error message from tool result data.

    Args:
        result_data: Dictionary from tool result

    Returns:
        Error message string
    """
    return result_data.get("error_message") or "Unknown error"


# =============================================================================
# Phase Implementation
# =============================================================================


async def fetch_issue_keys_from_jql(jql: str) -> tuple[bool, tuple[str, ...], Optional[str]]:
    """
    Fetch issue keys using JQL query.

    Calls the tool using on_invoke_tool pattern for direct Python invocation.

    Args:
        jql: JQL query string

    Returns:
        Tuple of (success, issue_keys tuple, error message)

    Example:
        >>> success, keys, error = await fetch_issue_keys_from_jql('type = Defect')
        >>> if success:
        ...     print(f"Found {len(keys)} issues")
    """
    result = await fetch_issue_keys_by_jql_tool.on_invoke_tool(
        ctx=None,
        input=json.dumps({"jql": jql})
    )
    result_data = normalize_tool_result(result)

    if not result_data.get("success"):
        return False, (), _extract_error_message(result_data)

    return True, tuple(result_data.get("issue_keys", [])), None


async def fetch_unified_context(
    issue_keys: tuple[str, ...],
) -> tuple[bool, Optional[BatchDefectContextResult], Optional[str]]:
    """
    Fetch unified defect context (Jira + PRs joined).

    Calls fetch_defect_context_tool and reconstructs the result model.

    Args:
        issue_keys: Tuple of Jira issue keys

    Returns:
        Tuple of (success, BatchDefectContextResult, error message)
    """
    result = await fetch_defect_context_tool.on_invoke_tool(
        ctx=None,
        input=json.dumps({"issue_keys": list(issue_keys)})
    )
    result_data = normalize_tool_result(result)

    if not result_data.get("success"):
        return False, None, _extract_error_message(result_data)

    # Reconstruct BatchDefectContextResult from dict
    context_result = BatchDefectContextResult.model_validate(result_data)
    return True, context_result, None


async def fetch_data_phase(
    jql: Optional[str],
    issue_keys: tuple[str, ...],
) -> DataFetchResult:
    """
    Phase 3: Fetch Jira content and PR data.

    This phase:
    1. If JQL provided: Fetch issue keys via JQL first
    2. Fetch unified defect context (Jira + PRs joined)

    Args:
        jql: Optional JQL query (from FEATURE_ANALYSIS or JQL_ANALYSIS)
        issue_keys: Direct issue keys (from ISSUE_ANALYSIS)

    Returns:
        DataFetchResult with unified context

    Example:
        >>> # With JQL
        >>> result = await fetch_data_phase(
        ...     jql='type = Defect AND parent = "BCDA-7522"',
        ...     issue_keys=()
        ... )

        >>> # With direct issue keys
        >>> result = await fetch_data_phase(
        ...     jql=None,
        ...     issue_keys=('BCDA-7997', 'BCDA-7998')
        ... )
    """
    # Step 1: Resolve issue keys from JQL if needed
    final_keys = issue_keys

    if jql:
        success, fetched_keys, error = await fetch_issue_keys_from_jql(jql)
        if not success:
            return DataFetchResult(success=False, error=error)
        final_keys = fetched_keys

    if not final_keys:
        return DataFetchResult(
            success=False,
            error="No issues found to analyze",
        )

    # Step 2: Fetch unified context (Jira + PRs joined)
    success, context_result, error = await fetch_unified_context(final_keys)

    if not success:
        return DataFetchResult(success=False, error=error)

    return DataFetchResult(
        success=True,
        context_result=context_result,
        issue_keys=final_keys,
    )


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "DataFetchResult",
    "fetch_issue_keys_from_jql",
    "fetch_unified_context",
    "fetch_data_phase",
]
