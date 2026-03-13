"""
GitHub Service - Fetch Multiple PRs Tool.

OpenAI Agent SDK function tool for fetching GitHub Pull Request details.

This tool provides:
- Batch PR fetching with detailed file changes and commits
- LLM-friendly summaries for file changes and commits
- Author-based exclusion filtering
- Raw data access with optional chunking

Design Reference: qa_defects_service/docs/16_TDD_GITHUB_TOOLS_MIGRATION.md
"""

from typing import List, Optional

from qm_app.services.configuration_service import get_config_service
from qm_app.services.github_service.tools.models import (
    GitHubPRItem,
    BatchPRResult,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_config_models import (
    QADefectsGitHubConfig,
    QADefectsRawDataConfig,
)
from agents import function_tool


# =============================================================================
# PURE HELPER FUNCTIONS
# =============================================================================


def _generate_file_change_summaries(file_details: Optional[List]) -> List[str]:
    """
    Generate LLM-friendly file change summaries using FileChangeData.to_llm_summary().

    Args:
        file_details: List of FileChangeData objects or None

    Returns:
        List of formatted file change summary strings
    """
    if not file_details:
        return []
    return [fd.to_llm_summary(include_preview=True) for fd in file_details]


def _generate_commit_summaries(commits: Optional[List]) -> List[str]:
    """
    Generate LLM-friendly commit summaries using CommitActivityData.get_llm_summary().

    Args:
        commits: List of CommitActivityData objects or None

    Returns:
        List of formatted commit summary strings
    """
    if not commits:
        return []
    return [commit.get_llm_summary(max_tokens=500) for commit in commits]


def _build_base_pr_item(pr_data) -> GitHubPRItem:
    """
    Build the base GitHubPRItem with core fields from PR data.

    Pure function - no side effects.

    Args:
        pr_data: GitHubPRData with success=True

    Returns:
        GitHubPRItem with basic fields populated.
    """
    return GitHubPRItem(
        pr_url=pr_data.pr_url,
        title=pr_data.pr_title or "",
        body=pr_data.pr_body or "",
        state=pr_data.state or "",
        additions=pr_data.additions or 0,
        deletions=pr_data.deletions or 0,
        changed_files=pr_data.file_count or 0,
        changed_files_details=_generate_file_change_summaries(pr_data.file_details),
        commits_summary=_generate_commit_summaries(pr_data.commits),
        comments_summary="",  # Not fetched in current implementation
        merged=pr_data.state == "merged",
        excluded=pr_data.excluded or False,
        success=True,
        error_message=None,
    )


def _compute_raw_data_token_count(pr_data, chunker) -> int:
    """
    Compute token count for PR raw data.

    Pure function - returns token count.

    Args:
        pr_data: GitHubPRData to count tokens for
        chunker: PRDataChunker for token counting

    Returns:
        Token count for pr_data.to_text()
    """
    return chunker.count_tokens(pr_data.to_text())


def _build_chunking_config(raw_data_config):
    """
    Build ChunkingConfig from QADefectsRawDataConfig.

    Pure function - constructs config object.

    Args:
        raw_data_config: Raw data configuration

    Returns:
        ChunkingConfig for the chunker.
    """
    from qm_app.services.github_service.utils.pr_data_chunker import (
        ChunkingConfig,
    )

    return ChunkingConfig(
        max_chunk_tokens=raw_data_config.max_chunk_tokens,
        overlap_tokens=raw_data_config.chunk_overlap_tokens,
        oversized_line_strategy=raw_data_config.get_oversized_strategy_enum(),
        oversized_line_context_chars=raw_data_config.oversized_line_context_chars,
    )


def _apply_raw_data_enhancements(
    item: GitHubPRItem,
    pr_data,
    raw_data_config,
) -> GitHubPRItem:
    """
    Apply raw data enhancements to GitHubPRItem.

    Adds pr_data reference, token count, and chunking.
    Uses functional approach - returns modified item.

    Args:
        item: Base GitHubPRItem to enhance
        pr_data: Original GitHubPRData
        raw_data_config: Configuration for enhancements

    Returns:
        Enhanced GitHubPRItem (same instance, modified)
    """
    from qm_app.services.github_service.utils.pr_data_chunker import (
        get_pr_data_chunker,
    )

    if not raw_data_config.include_pr_data:
        return item

    item.pr_data = pr_data

    if not raw_data_config.compute_token_count:
        return item

    chunker = get_pr_data_chunker()
    item.raw_data_token_count = _compute_raw_data_token_count(pr_data, chunker)

    # Auto-chunk if configured and exceeds limit
    exceeds_limit = item.raw_data_token_count > raw_data_config.max_chunk_tokens
    should_chunk = raw_data_config.auto_chunk and exceeds_limit

    if should_chunk:
        config = _build_chunking_config(raw_data_config)
        chunker = get_pr_data_chunker(config=config)
        chunks, _ = chunker.chunk(pr_data)
        item.raw_data_chunks = chunks
        item.raw_data_chunk_token_limit = raw_data_config.max_chunk_tokens
    else:
        item.raw_data_chunks = [pr_data.to_text()]

    return item


def _create_successful_pr_item(
    pr_data,
    raw_data_config=None,
) -> GitHubPRItem:
    """
    Create a GitHubPRItem from successful PR data.

    Orchestrator function - delegates to pure helper functions.

    Args:
        pr_data: GitHubPRData with success=True
        raw_data_config: Configuration for raw data handling (uses defaults if None)

    Returns:
        GitHubPRItem populated with PR data, LLM summaries, and optionally pr_data reference

    NOTE: Uses GitHubPRData.to_text() directly instead of creating a separate
    GitHubPRRawData model. This avoids memory duplication.
    """
    # Build base item
    item = _build_base_pr_item(pr_data)

    # Apply raw data config (use defaults if not provided)
    config = raw_data_config or QADefectsRawDataConfig()

    # Apply raw data enhancements
    return _apply_raw_data_enhancements(item, pr_data, config)


def _create_failed_pr_item(pr_data) -> GitHubPRItem:
    """
    Create a GitHubPRItem from failed PR data.

    Args:
        pr_data: GitHubPRData with success=False

    Returns:
        GitHubPRItem with error information
    """
    return GitHubPRItem(
        pr_url=pr_data.pr_url,
        title="",
        body="",
        state="",
        additions=0,
        deletions=0,
        changed_files=0,
        changed_files_details=[],
        commits_summary=[],
        comments_summary="",
        merged=False,
        excluded=False,
        success=False,
        error_message=pr_data.error_message,
    )


def _transform_pr_data_list(
    pr_data_list: List,
    raw_data_config: Optional["QADefectsRawDataConfig"] = None,
) -> List[GitHubPRItem]:
    """
    Transform a list of GitHubPRData objects to GitHubPRItem output models.

    Pure function that maps each PR data to the appropriate output format
    based on success/failure status.

    Args:
        pr_data_list: List of GitHubPRData objects from service
        raw_data_config: Configuration for raw data handling (optional)

    Returns:
        List of GitHubPRItem objects for tool output
    """
    return [
        _create_successful_pr_item(pr_data, raw_data_config) if pr_data.success else _create_failed_pr_item(pr_data)
        for pr_data in pr_data_list
    ]


def _filter_excluded_pr_data_list(pr_data_list: List) -> List[GitHubPRItem]:
    """
    Filter out excluded PRs from the list.

    Args:
        pr_data_list: List of GitHubPRItem objects

    Returns:
        List[GitHubPRItem]: Filtered list without excluded PRs
    """
    return [
        pr_data for pr_data in pr_data_list if not pr_data.excluded
    ]


# =============================================================================
# MAIN TOOL
# =============================================================================


async def fetch_multiple_prs(
    pr_urls: List[str],
) -> BatchPRResult:
    """
    Fetch details for multiple GitHub Pull Requests with detailed file changes and commits.

    Use this tool after extracting PR URLs from Jira content to get
    the full PR details including:
    - Title, body, diff stats
    - Detailed file changes with LLM-friendly summaries
    - Commit history with LLM-friendly summaries

    Note: PRs from excluded authors (QA automation accounts) are marked as excluded
    and will not have file_details or commits fetched.

    Args:
        pr_urls: List of GitHub PR URLs (e.g., ["https://github.com/org/repo/pull/123"])

    Returns:
        BatchPRResult with PR data for each URL, including detailed file and commit summaries.
    """
    if not pr_urls:
        return BatchPRResult(
            items=[],
            total_requested=0,
            successful_count=0,
            failed_count=0,
            success=True,
            error_message=None,
            excluded_count=0,
        )

    # Deduplicate URLs while preserving order
    unique_urls = list(dict.fromkeys(pr_urls))

    # Load GitHub config from YAML and create FileChangesFetchConfig
    config_service = get_config_service()
    github_config = QADefectsGitHubConfig.from_config(config_service)
    file_changes_config = github_config.to_file_changes_fetch_config()

    # Load raw data config from YAML
    raw_data_config = QADefectsRawDataConfig.from_config(config_service)

    try:
        # Import here to avoid circular dependency
        from qm_app.services.github_service.github_pr_service import GitHubPRService

        pr_service = GitHubPRService()
        pr_data_list = await pr_service.fetch_multiple_prs_async(
            pr_urls=unique_urls,
            cache_enabled=False,
            file_changes_config=file_changes_config,
        )

        # Transform to output model with LLM-friendly summaries
        items: List[GitHubPRItem] = _transform_pr_data_list(pr_data_list, raw_data_config)
        filtered_items: List[GitHubPRItem] = _filter_excluded_pr_data_list(items)

        successful_count = sum(1 for item in items if item.success)
        failed_count = len(items) - successful_count
        excluded_count = sum(1 for item in items if item.success and item.excluded)

        return BatchPRResult(
            items=filtered_items,
            total_requested=len(unique_urls),
            successful_count=successful_count,
            failed_count=failed_count,
            excluded_count=excluded_count,
            success=True,
            error_message=None,
        )

    except Exception as e:
        return BatchPRResult(
            items=[],
            total_requested=len(unique_urls),
            successful_count=0,
            failed_count=len(unique_urls),
            excluded_count=0,
            success=False,
            error_message=f"Batch PR fetch failed: {str(e)}",
        )

fetch_multiple_prs_tool = function_tool(fetch_multiple_prs)

# =============================================================================
# EXPORTS
# =============================================================================


__all__ = [
    # Tool
    "fetch_multiple_prs",
    "fetch_multiple_prs_tool",
    # Helper functions (exported for testing)
    "_generate_file_change_summaries",
    "_generate_commit_summaries",
    "_build_base_pr_item",
    "_compute_raw_data_token_count",
    "_build_chunking_config",
    "_apply_raw_data_enhancements",
    "_create_successful_pr_item",
    "_create_failed_pr_item",
    "_transform_pr_data_list",
    "_filter_excluded_pr_data_list",
]
