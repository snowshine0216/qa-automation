"""
Jira Content Extraction Tool.

OpenAI Agent SDK function tool for extracting content from multiple Jira issues.

Migrated from: qm_app/services/qa_service/qa_defects_service/tools/standard_tools.py
"""


from typing import List

from agents import function_tool

from qm_app.services.jira_service.tools.models import (
    JiraContentItem,
    BatchJiraContentResult,
)
from qm_app.utils.logger import app_logger as logger


def _create_empty_batch_result() -> BatchJiraContentResult:
    """
    Create an empty batch result for empty input.

    Pure function - returns empty success result.

    Returns:
        Empty BatchJiraContentResult with success=True
    """
    return BatchJiraContentResult(
        items=[],
        total_requested=0,
        successful_count=0,
        failed_count=0,
        all_pr_urls=[],
        success=True,
        error_message=None,
    )


def _create_error_batch_result(
    issue_keys_count: int,
    error_message: str,
) -> BatchJiraContentResult:
    """
    Create an error batch result.

    Pure function - constructs error result.

    Args:
        issue_keys_count: Number of issues that were requested
        error_message: Error description

    Returns:
        BatchJiraContentResult with success=False
    """
    return BatchJiraContentResult(
        items=[],
        total_requested=issue_keys_count,
        successful_count=0,
        failed_count=issue_keys_count,
        all_pr_urls=[],
        success=False,
        error_message=error_message,
    )


def _build_successful_content_item(
    extraction,
    jira_base_url: str,
) -> JiraContentItem:
    """
    Build a JiraContentItem from a successful extraction.

    Pure function - transforms extraction result to output model.

    Args:
        extraction: JiraContentExtraction with success=True
        jira_base_url: Base URL of Jira server

    Returns:
        JiraContentItem populated with extraction data
    """
    comment_texts = (
        [c.body for c in extraction.comments]
        if extraction.comments
        else []
    )
    pr_urls = list(extraction.pr_urls) if extraction.pr_urls else []

    return JiraContentItem(
        issue_key=extraction.issue_key,
        summary=extraction.summary or "",
        description=extraction.description or "",
        status=extraction.status or "",
        priority=extraction.priority or "",
        issue_link=(
            f"{jira_base_url}/browse/{extraction.issue_key}"
            if jira_base_url
            else ""
        ),
        comments=comment_texts,
        pr_urls=pr_urls,
        success=True,
        error_message=None,
        assignee=extraction.assignee or "",
        reporter=extraction.reporter or "",
        fix_versions=list(extraction.fix_versions) if extraction.fix_versions else [],
        labels=list(extraction.labels) if extraction.labels else [],
        resolution=extraction.resolution or "",
        issue_type=extraction.issue_type or "",
        components=list(extraction.components) if extraction.components else [],
    )


def _build_failed_content_item(extraction) -> JiraContentItem:
    """
    Build a JiraContentItem from a failed extraction.

    Pure function - creates error item.

    Args:
        extraction: JiraContentExtraction with success=False

    Returns:
        JiraContentItem with error information
    """
    return JiraContentItem(
        issue_key=extraction.issue_key,
        summary="",
        description="",
        status="",
        priority="",
        issue_link="",
        comments=[],
        pr_urls=[],
        success=False,
        error_message=extraction.error_message,
        assignee="",
        reporter="",
        fix_versions=[],
        labels=[],
        resolution="",
        issue_type="",
        components=[],
    )


def _transform_extractions_to_items(
    extractions: list,
    jira_base_url: str,
) -> tuple[list[JiraContentItem], set[str]]:
    """
    Transform extraction results to content items and collect PR URLs.

    Pure function - maps extractions to items and collects PR URLs.

    Args:
        extractions: List of JiraContentExtraction results
        jira_base_url: Base URL of Jira server

    Returns:
        Tuple of (list of JiraContentItem, set of all PR URLs)
    """
    items: list[JiraContentItem] = []
    all_pr_urls: set[str] = set()

    for extraction in extractions:
        if extraction.success:
            item = _build_successful_content_item(extraction, jira_base_url)
            items.append(item)
            all_pr_urls.update(item.pr_urls)
        else:
            items.append(_build_failed_content_item(extraction))

    return items, all_pr_urls


def _calculate_counts(items: list[JiraContentItem]) -> tuple[int, int]:
    """
    Calculate successful and failed counts from items.

    Pure function - counts by success status.

    Args:
        items: List of JiraContentItem

    Returns:
        Tuple of (successful_count, failed_count)
    """
    successful_count = sum(1 for item in items if item.success)
    failed_count = len(items) - successful_count
    return successful_count, failed_count


async def batch_extract_jira_content(
    issue_keys: List[str],
) -> BatchJiraContentResult:
    """
    Extract content from multiple Jira issues in parallel.

    Use this tool when you have a list of issue keys and need to fetch their
    full content including description, comments, and linked PR URLs.
    This is the preferred tool when issue keys are already known.

    Args:
        issue_keys: List of Jira issue keys (e.g., ["BCDA-7997", "BCDA-7998"])

    Returns:
        BatchJiraContentResult with extracted content for each issue.
    """
    if not issue_keys:
        return _create_empty_batch_result()

    try:
        # Lazy import to avoid circular dependency
        from qm_app.services.jira_service.jira_content_service import JiraContentService

        content_service = JiraContentService()
        batch_result = await content_service.extract_jira_content_batch_async(
            issue_keys=issue_keys,
            fetch_comments=True,
            extract_prs=True,
        )

        # Get Jira base URL from server info
        jira_base_url = content_service.get_jira_server_info().get("baseUrl", "")

        # Transform extractions to items
        items, all_pr_urls = _transform_extractions_to_items(
            batch_result.results,
            jira_base_url,
        )

        # Calculate counts
        successful_count, failed_count = _calculate_counts(items)

        return BatchJiraContentResult(
            items=items,
            total_requested=len(issue_keys),
            successful_count=successful_count,
            failed_count=failed_count,
            all_pr_urls=list(all_pr_urls),
            success=True,
            error_message=None,
        )

    except Exception as e:
        logger.error(f"Batch extraction failed: {str(e)}")
        return _create_error_batch_result(
            len(issue_keys),
            f"Batch extraction failed: {str(e)}",
        )


# Decorated tool for OpenAI Agent SDK
batch_extract_jira_content_tool = function_tool(batch_extract_jira_content)


__all__ = [
    "batch_extract_jira_content",
    "batch_extract_jira_content_tool",
]
