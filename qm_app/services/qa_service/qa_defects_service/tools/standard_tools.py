"""
QA Defects Service - Standard Tools (Phase 2)

Function tools that wrap existing services to interface with Jira and GitHub.
These tools follow the OpenAI Agents SDK @function_tool decorator pattern.

Design Reference: docs/2_DESIGN_TOOLS.md

Error Handling Strategy:
- Tools should NEVER raise exceptions that crash the agent loop
- Use `success: bool` and `error_message: Optional[str]` fields in output models
- Partial results are preferred over complete failures

Migration Notes (2026-01-24):
- Jira tools migrated to: qm_app/services/jira_service/tools/
- GitHub tools migrated to: qm_app/services/github_service/tools/
- This file now re-exports tools from their new locations
"""

import json

from typing import Any, Dict, List, Optional, Set, Union

from pydantic import BaseModel
from agents import function_tool

from qm_app.services.configuration_service import get_config_service

from qm_app.services.qa_service.qa_defects_service.models.qa_defects_config_models import (
    QADefectsUnifiedContextConfig,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_tool_models import (
    DefectContextItem,
    BatchDefectContextResult,
)

# =============================================================================
# JIRA TOOLS (migrated to jira_service/tools/)
# =============================================================================
# Re-export Jira tools from their new location for backward compatibility
from qm_app.services.jira_service.tools import (
    fetch_issue_keys_by_jql,
    fetch_issue_keys_by_jql_tool,
    batch_extract_jira_content,
    batch_extract_jira_content_tool,
    extract_issue_key_from_jira_url,
    extract_issue_key_from_jira_url_tool,
    JqlSearchResult,
    JiraContentItem,
    BatchJiraContentResult,
    IssueKeyExtractResult,
)


# =============================================================================
# GITHUB TOOLS (migrated to github_service/tools/)
# =============================================================================
# Re-export GitHub tools from their new location for backward compatibility
from qm_app.services.github_service.tools import (
    fetch_multiple_prs_tool,
    fetch_multiple_prs,
    GitHubPRItem,
)

# Export raw function as tool (renaming for backward compatibility)


from qm_app.utils.logger import app_logger as logger

# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================


def normalize_tool_result(result: Union[str, BaseModel, Dict]) -> Dict[str, Any]:
    """
    Normalize tool result to a dictionary format.

    When calling on_invoke_tool directly (bypassing agent framework),
    the result can be:
    - A JSON string (when invoked through agent framework)
    - A Pydantic model (when called directly in production)
    - A dict (when already parsed)

    This function handles all cases and returns a consistent dict.

    Args:
        result: The raw result from on_invoke_tool

    Returns:
        Dict representation of the result

    Raises:
        TypeError: If result is not a string, BaseModel, or dict
    """
    if isinstance(result, str):
        return json.loads(result)
    if isinstance(result, BaseModel):
        return result.model_dump()
    if isinstance(result, dict):
        return result
    raise TypeError(f"Unexpected tool result type: {type(result)}")


# =============================================================================
# UNIFIED CONTEXT TOOLS
# =============================================================================


def _extract_all_pr_urls(jira_items: List[JiraContentItem]) -> List[str]:
    """
    Extract all unique PR URLs from successful Jira items.

    Pure function that collects PR URLs from Jira content items,
    deduplicating while preserving order.

    Args:
        jira_items: List of JiraContentItem objects

    Returns:
        Deduplicated list of PR URLs in order of first occurrence
    """
    all_pr_urls = []
    for item in jira_items:
        if item.success:
            all_pr_urls.extend(item.pr_urls)
    # Deduplicate while preserving order
    return list(dict.fromkeys(all_pr_urls))


def _build_pr_lookup_map(
    pr_result_items: List[GitHubPRItem],
) -> tuple[Dict[str, GitHubPRItem], Set[str]]:
    """
    Build a PR URL -> PR data map for O(1) lookup during join.

    Pure function that separates successful PRs from failed PRs.

    Args:
        pr_result_items: List of GitHubPRItem objects from tool result

    Returns:
        Tuple of (pr_map for successful PRs, failed_pr_urls set)
    """
    pr_map: Dict[str, GitHubPRItem] = {}
    failed_pr_urls: Set[str] = set()

    for pr_item in pr_result_items:
        if pr_item.success:
            pr_map[pr_item.pr_url] = pr_item
        else:
            failed_pr_urls.add(pr_item.pr_url)

    return pr_map, failed_pr_urls


def _join_prs_to_issue(
    jira_item: JiraContentItem,
    pr_map: Dict[str, GitHubPRItem],
    failed_pr_urls: Set[str],
    include_prs: bool,
) -> tuple[List[GitHubPRItem], List[str]]:
    """
    Join PRs to a single Jira issue by URL matching.

    Pure function implementing the join logic:
    - For each PR URL in the issue, lookup in pr_map
    - Track failed PRs separately

    Args:
        jira_item: The Jira issue to join PRs to
        pr_map: URL -> PR data mapping
        failed_pr_urls: Set of URLs that failed to fetch
        include_prs: Whether to include PR data

    Returns:
        Tuple of (list of GitHubPRItem, list of failed PR URLs)
    """
    related_prs: List[GitHubPRItem] = []
    failed_prs_for_issue: List[str] = []

    if not jira_item.success or not include_prs:
        return related_prs, failed_prs_for_issue

    for pr_url in jira_item.pr_urls:
        if pr_url in pr_map:
            related_prs.append(pr_map[pr_url])
        elif pr_url in failed_pr_urls:
            failed_prs_for_issue.append(pr_url)

    return related_prs, failed_prs_for_issue


def _calculate_join_statistics(
    unified_items: List[DefectContextItem],
    pr_map: Dict[str, GitHubPRItem],
    failed_pr_urls: Set[str],
) -> tuple[int, float, int]:
    """
    Calculate statistics about the join operation.

    Pure function that computes:
    - Total PR associations across all issues
    - Average PRs per issue
    - Max PRs on any single issue

    Args:
        unified_items: List of DefectContextItem objects
        pr_map: URL -> PR data mapping (for counting unique PRs)
        failed_pr_urls: Set of failed PR URLs

    Returns:
        Tuple of (total_pr_associations, avg_prs_per_issue, max_prs_per_issue)
    """
    pr_counts = [item.pr_count for item in unified_items]
    total_pr_associations = sum(pr_counts)

    avg_prs = sum(pr_counts) / len(pr_counts) if pr_counts else 0.0
    max_prs = max(pr_counts) if pr_counts else 0

    return total_pr_associations, round(avg_prs, 2), max_prs


async def fetch_defect_context(
    issue_keys: List[str],
    include_prs: Optional[bool] = None,
) -> BatchDefectContextResult:
    """
    Fetches Jira content AND associated PR data, returning them as unified objects.

    This tool orchestrates the complete data gathering process:
    1. Fetches Jira content for all keys (parallel)
    2. Extracts all PR URLs from the Jira content
    3. Fetches details for all unique PR URLs (parallel, deduplicated) if include_prs=True
    4. **Joins PR details back to their respective Jira issues (Python logic)**

    Why this is better than separate fetch + LLM join:
    - Deterministic: Python join logic is 100% predictable
    - Efficient: Deduplicates PR URLs before fetching
    - Atomic: Each DefectContextItem is a complete unit of work
    - Testable: Join logic can be unit tested

    Note: Caching is NOT implemented at this level due to potentially large payload sizes.
    Lower-level caching (Jira service, GitHub service) is still active.

    Design Reference: docs/2_1_DESIGN_TOOLS_REFACTOR_UNIFIED_CONTEXT.md

    Args:
        issue_keys: List of Jira issue keys (e.g., ["BCDA-7997", "BCDA-7998"])
        include_prs: Override config default for PR fetching. If None, uses config value.

    Returns:
        BatchDefectContextResult containing unified DefectContextItems,
        where each item has its related PRs already joined.
    """
    if not issue_keys:
        return BatchDefectContextResult(
            items=[],
            total_requested=0,
            successful_count=0,
            failed_count=0,
            total_unique_prs_fetched=0,
            total_pr_associations=0,
            total_failed_prs=0,
            avg_prs_per_issue=0.0,
            max_prs_per_issue=0,
            success=True,
        )

    try:
        # ═══════════════════════════════════════════════════════════════
        # Load configuration and determine include_prs value
        # ═══════════════════════════════════════════════════════════════
        config_service = get_config_service()
        unified_config = QADefectsUnifiedContextConfig.from_config(config_service)
        should_include_prs = include_prs if include_prs is not None else unified_config.include_prs

        # ═══════════════════════════════════════════════════════════════
        # STEP 1: Fetch Jira Content (includes PR URL extraction)
        # ═══════════════════════════════════════════════════════════════
        jira_result = await batch_extract_jira_content(issue_keys=issue_keys)

        if not jira_result.success:
            return BatchDefectContextResult(
                items=[],
                total_requested=len(issue_keys),
                successful_count=0,
                failed_count=len(issue_keys),
                success=False,
                error_message=f"Jira fetch failed: {jira_result.error_message}",
            )

        jira_items = jira_result.items

        # ═══════════════════════════════════════════════════════════════
        # STEP 2: Extract ALL unique PR URLs from successful Jira items
        # ═══════════════════════════════════════════════════════════════
        unique_pr_urls = _extract_all_pr_urls(jira_items)

        # ═══════════════════════════════════════════════════════════════
        # STEP 3: Fetch PR Data (if any PR URLs found AND include_prs=True)
        # ═══════════════════════════════════════════════════════════════
        pr_map: Dict[str, GitHubPRItem] = {}
        failed_pr_urls_set: Set[str] = set()

        if unique_pr_urls and should_include_prs:
            pr_result = await fetch_multiple_prs(pr_urls=unique_pr_urls)

            if pr_result.success:
                pr_map, failed_pr_urls_set = _build_pr_lookup_map(
                    pr_result.items
                )

        # ═══════════════════════════════════════════════════════════════
        # STEP 4: JOIN Logic (Python Determinism)
        # ═══════════════════════════════════════════════════════════════
        unified_items: List[DefectContextItem] = []

        for jira_item in jira_items:
            related_prs, failed_prs_for_issue = _join_prs_to_issue(
                jira_item=jira_item,
                pr_map=pr_map,
                failed_pr_urls=failed_pr_urls_set,
                include_prs=should_include_prs,
            )

            unified_items.append(
                DefectContextItem(
                    issue=jira_item,
                    related_prs=related_prs,
                    failed_pr_urls=failed_prs_for_issue,
                    success=jira_item.success,
                    error_message=jira_item.error_message,
                )
            )

        # ═══════════════════════════════════════════════════════════════
        # STEP 5: Calculate Join Statistics & Return Unified Result
        # ═══════════════════════════════════════════════════════════════
        successful_count = sum(1 for item in unified_items if item.success)
        failed_count = len(unified_items) - successful_count

        total_pr_associations, avg_prs, max_prs = _calculate_join_statistics(
            unified_items, pr_map, failed_pr_urls_set
        )

        return BatchDefectContextResult(
            items=unified_items,
            total_requested=len(issue_keys),
            successful_count=successful_count,
            failed_count=failed_count,
            total_unique_prs_fetched=len(pr_map),
            total_pr_associations=total_pr_associations,
            total_failed_prs=len(failed_pr_urls_set),
            avg_prs_per_issue=avg_prs,
            max_prs_per_issue=max_prs,
            success=True,
        )

    except Exception as e:
        logger.error(f"Unified context fetch failed: {str(e)}")
        return BatchDefectContextResult(
            items=[],
            total_requested=len(issue_keys),
            successful_count=0,
            failed_count=len(issue_keys),
            total_unique_prs_fetched=0,
            total_pr_associations=0,
            total_failed_prs=0,
            avg_prs_per_issue=0.0,
            max_prs_per_issue=0,
            success=False,
            error_message=f"Unified context fetch failed: {str(e)}",
        )

fetch_defect_context_tool = function_tool(fetch_defect_context)

# =============================================================================
# TOOL EXPORTS
# =============================================================================

__all__ = [
    # Utility Functions
    "normalize_tool_result",
    # Jira Tools (re-exported from jira_service/tools/)
    "fetch_issue_keys_by_jql",
    "fetch_issue_keys_by_jql_tool",
    "batch_extract_jira_content",
    "batch_extract_jira_content_tool",
    "extract_issue_key_from_jira_url",
    "extract_issue_key_from_jira_url_tool",
    # Jira Models (re-exported for backward compatibility)
    "JqlSearchResult",
    "JiraContentItem",
    "BatchJiraContentResult",
    "IssueKeyExtractResult",
    # GitHub Tools
    "fetch_multiple_prs_tool",
    "fetch_multiple_prs",
    # GitHub Models
    "GitHubPRItem",
    # Unified Context Tools
    "fetch_defect_context",
    "fetch_defect_context_tool",
]
