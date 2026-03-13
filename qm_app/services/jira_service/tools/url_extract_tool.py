"""
Jira URL Issue Key Extraction Tool.

OpenAI Agent SDK function tool for extracting Jira issue keys from URLs.

Migrated from: qm_app/services/qa_service/qa_defects_service/tools/standard_tools.py
"""

import re
from typing import Optional, Tuple

from agents import function_tool

from qm_app.services.jira_service.tools.models import IssueKeyExtractResult


# Patterns to match issue key in various URL formats
ISSUE_KEY_PATTERNS = (
    r"/browse/([A-Z][A-Z0-9]+-\d+)",      # Standard browse URL
    r"/issues/([A-Z][A-Z0-9]+-\d+)",      # Issues URL
    r"selectedIssue=([A-Z][A-Z0-9]+-\d+)",  # Query parameter
)


def _create_success_result(issue_key: str, url: str) -> IssueKeyExtractResult:
    """
    Create a successful IssueKeyExtractResult.

    Pure function - constructs success result.

    Args:
        issue_key: Extracted issue key
        url: Original URL

    Returns:
        IssueKeyExtractResult with success=True
    """
    return IssueKeyExtractResult(
        issue_key=issue_key,
        original_url=url,
        success=True,
        error_message=None,
    )


def _create_error_result(url: str, error_message: str) -> IssueKeyExtractResult:
    """
    Create an error IssueKeyExtractResult.

    Pure function - constructs error result.

    Args:
        url: Original URL
        error_message: Error description

    Returns:
        IssueKeyExtractResult with success=False
    """
    return IssueKeyExtractResult(
        issue_key=None,
        original_url=url,
        success=False,
        error_message=error_message,
    )


def _extract_issue_key_from_url(url: str) -> Optional[str]:
    """
    Extract issue key from URL using predefined patterns.

    Pure function - performs regex matching on URL.

    Args:
        url: URL to extract issue key from

    Returns:
        Uppercased issue key if found, None otherwise
    """
    for pattern in ISSUE_KEY_PATTERNS:
        match = re.search(pattern, url, re.IGNORECASE)
        if match:
            return match.group(1).upper()
    return None


def _try_extract_issue_key(url: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Attempt to extract issue key with error handling.

    Pure function - returns issue key or error message.

    Args:
        url: URL to process

    Returns:
        Tuple of (issue_key or None, error_message or None)
    """
    try:
        issue_key = _extract_issue_key_from_url(url)
        if issue_key:
            return issue_key, None
        return None, f"No valid issue key found in URL: {url}"
    except Exception as e:
        return None, f"URL parsing failed: {str(e)}"


def extract_issue_key_from_jira_url(
    url: str,
) -> IssueKeyExtractResult:
    """
    Extract a Jira issue key from a Jira URL.

    Use this tool when you receive a Jira URL from the user and need to
    extract the issue key for further processing.

    Args:
        url: Jira URL (e.g., "https://company.atlassian.net/browse/BCDA-7997")

    Returns:
        IssueKeyExtractResult with the extracted issue key or error.
    """
    issue_key, error_message = _try_extract_issue_key(url)

    if issue_key:
        return _create_success_result(issue_key, url)
    return _create_error_result(url, error_message or "Unknown error")


# Decorated tool for OpenAI Agent SDK
extract_issue_key_from_jira_url_tool = function_tool(extract_issue_key_from_jira_url)


__all__ = [
    "extract_issue_key_from_jira_url",
    "extract_issue_key_from_jira_url_tool",
]
