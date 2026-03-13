"""
JQL Search Tool.

OpenAI Agent SDK function tool for executing JQL queries to retrieve Jira issue keys.

Migrated from: qm_app/services/qa_service/qa_defects_service/tools/standard_tools.py
"""

from typing import Optional

from agents import function_tool

from qm_app.services.jira_service.jira_search_service import JiraSearchService
from qm_app.services.jira_service.tools.models import JqlSearchResult

from qm_app.utils.logger import app_logger as logger


# Maximum allowed JQL query length
MAX_JQL_LENGTH = 2000


def _validate_jql_length(jql: str) -> Optional[str]:
    """
    Validate JQL query length.

    Pure function - returns error message if invalid, None if valid.

    Args:
        jql: JQL query string to validate

    Returns:
        Error message if validation fails, None otherwise
    """
    if len(jql) > MAX_JQL_LENGTH:
        return f"JQL query too long: {len(jql)} chars. Max allowed: {MAX_JQL_LENGTH}"
    return None


def _create_error_result(jql: str, error_message: str) -> JqlSearchResult:
    """
    Create an error JqlSearchResult.

    Pure function - constructs error result.

    Args:
        jql: Original JQL query
        error_message: Error description

    Returns:
        JqlSearchResult with success=False
    """
    return JqlSearchResult(
        issue_keys=[],
        total=0,
        truncated=False,
        jql_query=jql,
        success=False,
        error_message=error_message,
    )


def _apply_max_results_cap(
    issue_keys: list[str],
    max_results: Optional[int],
) -> tuple[list[str], bool]:
    """
    Apply max_results cap to issue keys list.

    Pure function - returns capped list and truncation flag.

    Args:
        issue_keys: List of issue keys from search
        max_results: Optional limit to apply

    Returns:
        Tuple of (capped issue keys, was_truncated)
    """
    if max_results is not None and len(issue_keys) > max_results:
        return issue_keys[:max_results], True
    return issue_keys, False


def _create_success_result(
    issue_keys: list[str],
    total: int,
    truncated: bool,
    jql: str,
) -> JqlSearchResult:
    """
    Create a successful JqlSearchResult.

    Pure function - constructs success result.

    Args:
        issue_keys: List of matching issue keys
        total: Total matches count
        truncated: Whether results were truncated
        jql: Original JQL query

    Returns:
        JqlSearchResult with success=True
    """
    return JqlSearchResult(
        issue_keys=issue_keys,
        total=total,
        truncated=truncated,
        jql_query=jql,
        success=True,
        error_message=None,
    )


async def fetch_issue_keys_by_jql(
    jql: str,
    max_results: Optional[int] = None,
) -> JqlSearchResult:
    """
    Execute a JQL query to retrieve Jira issue keys.

    Use this tool when you need to search for issues using JQL (Jira Query Language).
    The tool returns issue keys that can be passed to batch_extract_jira_content_tool.

    Args:
        jql: JQL query string (e.g., "project = BCDA AND status = Open")
        max_results: Optional limit on results. If None, returns all matching issues.

    Returns:
        JqlSearchResult containing issue keys and metadata.
    """
    try:
        # Validate JQL length
        validation_error = _validate_jql_length(jql)
        if validation_error:
            return _create_error_result(jql, validation_error)

        # Execute search
        search_service = JiraSearchService()
        result = await search_service.search_issues_async(custom_jql=jql)

        # Apply max_results cap if specified
        issue_keys, truncated = _apply_max_results_cap(
            result.issue_keys,
            max_results,
        )

        return _create_success_result(
            issue_keys=issue_keys,
            total=result.total,
            truncated=truncated,
            jql=jql,
        )

    except Exception as e:
        logger.error(f"JQL search failed: {str(e)}")
        return _create_error_result(jql, f"JQL search failed: {str(e)}")


# Decorated tool for OpenAI Agent SDK
fetch_issue_keys_by_jql_tool = function_tool(fetch_issue_keys_by_jql)


__all__ = [
    "fetch_issue_keys_by_jql",
    "fetch_issue_keys_by_jql_tool",
]
