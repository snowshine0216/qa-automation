"""
Content Gathering Pure Helper Functions.

All functions in this module are pure (no side effects) per user rule #3.
Used by ContentGatheringOrchestrator for data transformation.

Design Reference: 2_3_CONTENT_GATHERING_ORCHESTRATOR_TDD_DESIGN.md - Section 5.1
"""

import re
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from qm_app.services.qa_service.qa_plan_service.models.content_gathering_models import (
    ConfluenceFormattedContent,
    DesignManifest,
    GatheringStats,
    MaterialType,
    RawMaterialEntry,
)
from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
    categorize_url_by_domain,
)

if TYPE_CHECKING:
    from qm_app.services.confluence_service.tools.models import ConfluenceBatchContentResult
    from qm_app.services.github_service.tools.models import BatchPRResult
    from qm_app.services.jira_service.tools.models import BatchJiraContentResult


# =============================================================================
# URL Categorization & Filtering
# =============================================================================


def categorize_urls(urls: list[str]) -> dict[MaterialType, list[str]]:
    """
    Categorize URLs by material type.

    Pure function.

    Args:
        urls: List of raw URLs

    Returns:
        Dict mapping MaterialType to list of URLs
    """
    result: dict[MaterialType, list[str]] = {
        "confluence_url": [],
        "jira_url": [],
        "github_pr": [],
        "figma_url": [],
        "external_url": [],
    }

    for url in urls:
        material_type = categorize_url_by_domain(url)
        result[material_type].append(url)

    return result


def filter_unvisited_urls(
    urls: list[str],
    visited: frozenset[str],
) -> list[str]:
    """
    Filter out already-visited URLs.

    Pure function.

    Args:
        urls: URLs to filter
        visited: Set of already-visited URLs

    Returns:
        List of unvisited URLs
    """
    return [url for url in urls if url not in visited]


def extract_high_signal_urls(
    discovered_urls: list[str],
    high_signal_types: tuple[str, ...],
) -> list[str]:
    """
    Extract high-signal URLs for expansion.

    Pure function. Filters discovered URLs to only include
    types worth expanding (e.g., PRs, Jira tickets).

    Args:
        discovered_urls: All discovered URLs
        high_signal_types: Types to include

    Returns:
        Filtered list of high-signal URLs
    """
    result: list[str] = []
    for url in discovered_urls:
        material_type = categorize_url_by_domain(url)
        if material_type in high_signal_types:
            result.append(url)
    return result


# =============================================================================
# Link Discovery
# =============================================================================


def extract_pr_urls_from_jira_result(
    jira_result: "BatchJiraContentResult",
) -> list[str]:
    """
    Extract PR URLs from Jira fetch result.

    Pure function.

    Args:
        jira_result: Result from batch_extract_jira_content

    Returns:
        List of GitHub PR URLs (deduplicated)
    """
    pr_urls: set[str] = set()

    # Extract from all_pr_urls field if available
    if hasattr(jira_result, "all_pr_urls") and jira_result.all_pr_urls:
        pr_urls.update(jira_result.all_pr_urls)

    # Extract from individual items
    for item in jira_result.items:
        if item.success and hasattr(item, "pr_urls") and item.pr_urls:
            pr_urls.update(item.pr_urls)

    return list(pr_urls)


def extract_urls_from_confluence_result(
    confluence_result: "ConfluenceBatchContentResult",
) -> list[str]:
    """
    Extract and categorize URLs from Confluence content.

    Pure function.

    Args:
        confluence_result: Result from fetch_confluence_contents_batch

    Returns:
        List of discovered URLs
    """
    discovered_urls: set[str] = set()

    for result in confluence_result.results:
        if result.success and hasattr(result, "urls"):
            for url_info in result.urls:
                # Only include external URLs and confluence links that are not attachments
                if url_info.url_type in ("external", "confluence"):
                    discovered_urls.add(url_info.url)

    return list(discovered_urls)


def merge_discovered_urls(
    jira_prs: list[str],
    confluence_urls: list[str],
) -> list[str]:
    """
    Merge and deduplicate discovered URLs.

    Pure function.

    Args:
        jira_prs: PR URLs from Jira
        confluence_urls: URLs from Confluence

    Returns:
        Deduplicated list of URLs
    """
    seen: set[str] = set()
    result: list[str] = []

    for url in jira_prs + confluence_urls:
        if url not in seen:
            seen.add(url)
            result.append(url)

    return result


# =============================================================================
# Content Formatting
# =============================================================================


def format_jira_content_as_markdown(
    jira_result: "BatchJiraContentResult",
    batch_number: int,
) -> str:
    """
    Format Jira content as Markdown for storage.

    Pure function.

    Args:
        jira_result: Batch result from Jira tool
        batch_number: Current batch number

    Returns:
        Markdown-formatted content
    """
    lines: list[str] = [
        f"# Jira Content - Batch {batch_number}",
        "",
        f"**Total Issues:** {jira_result.total_requested}",
        f"**Successful:** {jira_result.successful_count}",
        f"**Failed:** {jira_result.failed_count}",
        "",
        "---",
        "",
    ]

    for item in jira_result.items:
        if not item.success:
            lines.append(f"## ⚠️ {item.issue_key} (Failed)")
            lines.append(f"**Error:** {item.error_message or 'Unknown error'}")
            lines.append("")
            continue

        lines.append(f"## {item.issue_key}: {item.summary}")
        lines.append("")

        if item.status:
            lines.append(f"**Status:** {item.status}")
        if item.priority:
            lines.append(f"**Priority:** {item.priority}")
        if item.issue_type:
            lines.append(f"**Type:** {item.issue_type}")
        if item.assignee:
            lines.append(f"**Assignee:** {item.assignee}")
        if item.issue_link:
            lines.append(f"**Link:** {item.issue_link}")

        lines.append("")

        if item.description:
            lines.append("### Description")
            lines.append("")
            lines.append(item.description)
            lines.append("")

        if item.comments:
            lines.append("### Comments")
            lines.append("")
            for i, comment in enumerate(item.comments, 1):
                lines.append(f"**Comment {i}:**")
                lines.append(comment)
                lines.append("")

        if item.pr_urls:
            lines.append("### Linked PRs")
            lines.append("")
            for pr_url in item.pr_urls:
                lines.append(f"- {pr_url}")
            lines.append("")

        lines.append("---")
        lines.append("")

    return "\n".join(lines)


def format_github_content_as_markdown(
    github_result: "BatchPRResult",
    batch_number: int,
) -> list[str]:
    """
    Format GitHub PR content as Markdown for storage.

    Chunk-aware formatting:
    - If GitHubPRItem.raw_data_chunks has multiple chunks: returns list of markdown strings
    - Otherwise: returns single markdown string in a list

    This enables the orchestrator to save each chunk as a separate file when content
    exceeds token limits.

    Pure function.

    Args:
        github_result: BatchPRResult from fetch_multiple_prs_tool
        batch_number: Current batch number for file naming

    Returns:
        list[str]: List of markdown content strings.
            - Length 1: Single file with all PR content
            - Length > 1: Multiple files, one per chunk (for large PRs)
    """
    all_markdown_chunks: list[str] = []

    for pr in github_result.items:
        if not pr.success:
            # Failed PR: add error message as single chunk
            all_markdown_chunks.append(
                f"# PR: FETCH FAILED\n\n"
                f"**URL:** {pr.pr_url}\n"
                f"**Error:** {pr.error_message or 'Unknown error'}\n"
            )
            continue

        # Check if PR has pre-computed chunks (for large PRs)
        if hasattr(pr, "raw_data_chunks") and pr.raw_data_chunks:
            # Chunks are already markdown formatted, extend directly
            all_markdown_chunks.extend(pr.raw_data_chunks)
        else:
            # Build markdown for this PR
            lines: list[str] = [
                f"## {pr.title}",
                "",
                f"**URL:** {pr.pr_url}",
                f"**State:** {pr.state}",
                f"**Merged:** {'Yes' if pr.merged else 'No'}",
                f"**Changes:** +{pr.additions} / -{pr.deletions} ({pr.changed_files} files)",
                "",
            ]

            if pr.body:
                lines.extend(["### Description", "", pr.body, ""])

            if pr.changed_files_details:
                lines.append("### Changed Files")
                lines.append("")
                for detail in pr.changed_files_details[:20]:
                    lines.append(f"- {detail}")
                if len(pr.changed_files_details) > 20:
                    lines.append(f"... and {len(pr.changed_files_details) - 20} more files")
                lines.append("")

            if hasattr(pr, "commits_summary") and pr.commits_summary:
                lines.append("### Commits")
                lines.append("")
                for commit in pr.commits_summary[:10]:
                    lines.append(f"- {commit}")
                if len(pr.commits_summary) > 10:
                    lines.append(f"... and {len(pr.commits_summary) - 10} more commits")
                lines.append("")

            if hasattr(pr, "comments_summary") and pr.comments_summary:
                lines.extend(["### Review Comments Summary", "", pr.comments_summary, ""])

            lines.extend(["---", ""])
            all_markdown_chunks.append("\n".join(lines))

    # If no chunks generated (empty result), return empty list
    if not all_markdown_chunks:
        return []

    return all_markdown_chunks


def format_confluence_content_as_markdown(
    confluence_result: "ConfluenceBatchContentResult",
    batch_number: int,
) -> str:
    """
    Format Confluence content as Markdown for storage.

    Pure function.
    """
    lines: list[str] = [
        f"# Confluence Pages - Batch {batch_number}",
        "",
        f"**Total Pages:** {confluence_result.total_requested}",
        f"**Successful:** {confluence_result.successful}",
        f"**Failed:** {confluence_result.failed}",
        "",
        "---",
        "",
    ]

    for result in confluence_result.results:
        if not result.success:
            lines.append(f"## ⚠️ Page {result.page_id} (Failed)")
            lines.append(f"**Error:** {result.error_message or 'Unknown error'}")
            lines.append("")
            continue

        lines.append(f"## {result.page_title or result.page_id}")
        lines.append("")

        if result.page_url:
            lines.append(f"**URL:** {result.page_url}")
        if result.space_key:
            lines.append(f"**Space:** {result.space_key}")
        lines.append(f"**Characters:** {result.char_count}")

        lines.append("")

        if result.plain_text:
            lines.append("### Content")
            lines.append("")
            # Truncate very long content
            content = result.plain_text
            if len(content) > 10000:
                content = content[:10000] + "\n\n... (content truncated)"
            lines.append(content)
            lines.append("")

        if result.tables:
            lines.append(f"### Tables ({result.table_count})")
            lines.append("")
            for i, table in enumerate(result.tables[:5], 1):  # Limit to 5 tables
                if table.headers:
                    lines.append(f"**Table {i}:** {', '.join(table.headers[:5])}")
                lines.append(f"Rows: {table.row_count}")
                lines.append("")
            if result.table_count > 5:
                lines.append(f"... and {result.table_count - 5} more tables")
            lines.append("")

        if result.urls:
            lines.append(f"### Embedded URLs ({result.url_count})")
            lines.append("")
            for url_info in result.urls[:20]:
                lines.append(f"- [{url_info.text or url_info.url}]({url_info.url})")
            if result.url_count > 20:
                lines.append(f"... and {result.url_count - 20} more URLs")
            lines.append("")

        lines.append("---")
        lines.append("")

    return "\n".join(lines)


def format_confluence_content_as_structured(
    confluence_result: "ConfluenceBatchContentResult",
    batch_number: int,
) -> list["ConfluenceFormattedContent"]:
    """
    Format Confluence content for storage with chunk-awareness.

    Chunk-aware formatting that handles:
    - Single pages: Returns one ConfluenceFormattedContent per page
    - Chunked pages (is_chunked=True): Returns one ConfluenceFormattedContent per chunk
    - Tables: Extracted and serialized as JSON for structured processing
    - Images: Extracted and structured for OpenAI Agent SDK multimodal support

    Model Reference (from confluence_service/tools/models.py):
    - ConfluenceBatchContentResult:
        - results: List[ConfluenceContentResult] (NOT 'pages')
    - ConfluenceContentResult:
        - page_id, page_title, page_url, space_key
        - plain_text: Main text content
        - tables: List[ConfluenceTableInfo]
        - urls: List[ConfluenceUrlInfo]
        - images: List[ConfluenceImageInfo] (source_url, base64_data_uri, etc.)
        - is_chunked, chunks

    Pure function.

    Args:
        confluence_result: ConfluenceBatchContentResult from fetch_confluence_contents_batch_tool
        batch_number: Current batch number for file naming

    Returns:
        list[ConfluenceFormattedContent]: List of formatted content items.
    """
    import json

    all_formatted: list[ConfluenceFormattedContent] = []

    for page in confluence_result.results:
        # Extract common metadata
        page_id = page.page_id
        page_title = page.page_title or "Untitled"
        page_url = page.page_url or ""
        space_key = page.space_key or ""

        # Handle failed pages
        if not page.success:
            all_formatted.append(
                ConfluenceFormattedContent(
                    page_id=page_id,
                    page_title=page_title,
                    page_url=page_url,
                    space_key=space_key,
                    chunk_index=None,
                    total_chunks=None,
                    text_content="",
                    tables_json="[]",
                    images=(),
                    extracted_urls=(),
                    success=False,
                    error_message=page.error_message or "Unknown error",
                )
            )
            continue

        # Extract tables as JSON
        tables_data = []
        if hasattr(page, "tables") and page.tables:
            for table in page.tables:
                tables_data.append({
                    "headers": table.headers if hasattr(table, "headers") else [],
                    "row_count": table.row_count if hasattr(table, "row_count") else 0,
                    "raw_json": table.raw_json if hasattr(table, "raw_json") else None,
                })
        tables_json = json.dumps(tables_data, ensure_ascii=False)

        # Extract URLs from ConfluenceUrlInfo objects
        extracted_urls: list[str] = []
        if hasattr(page, "urls") and page.urls:
            extracted_urls = [url_info.url for url_info in page.urls]

        # Extract images (ConfluenceImageInfo -> MinIO storage refs only)
        extracted_images: list[dict] = []
        if hasattr(page, "images") and page.images:
            for img in page.images:
                # Only extract MinIO storage references
                object_key = getattr(img, "object_key", "")
                minio_url = getattr(img, "minio_url", "")
                # Only include images that have been stored in MinIO
                if object_key or minio_url:
                    extracted_images.append({
                        "object_key": object_key,
                        "minio_url": minio_url,
                    })

        # Handle chunked pages
        if hasattr(page, "is_chunked") and page.is_chunked and hasattr(page, "chunks") and page.chunks:
            # Multiple chunks: create one ConfluenceFormattedContent per chunk
            for chunk in page.chunks:
                all_formatted.append(
                    ConfluenceFormattedContent(
                        page_id=page_id,
                        page_title=page_title,
                        page_url=page_url,
                        space_key=space_key,
                        chunk_index=chunk.chunk_index if hasattr(chunk, "chunk_index") else 0,
                        total_chunks=chunk.total_chunks if hasattr(chunk, "total_chunks") else 1,
                        text_content=chunk.content if hasattr(chunk, "content") else "",
                        tables_json=tables_json,
                        images=tuple(extracted_images),
                        extracted_urls=tuple(extracted_urls),
                        success=True,
                        error_message=None,
                    )
                )
        else:
            # Non-chunked: use plain_text directly
            all_formatted.append(
                ConfluenceFormattedContent(
                    page_id=page_id,
                    page_title=page_title,
                    page_url=page_url,
                    space_key=space_key,
                    chunk_index=None,
                    total_chunks=None,
                    text_content=page.plain_text or "_No content available_",
                    tables_json=tables_json,
                    images=tuple(extracted_images),
                    extracted_urls=tuple(extracted_urls),
                    success=True,
                    error_message=None,
                )
            )

    return all_formatted


def render_confluence_formatted_as_markdown(
    formatted: "ConfluenceFormattedContent",
) -> str:
    """
    Render a single ConfluenceFormattedContent as Markdown string.

    This is used when saving content to .md files.

    Pure function.

    Args:
        formatted: Single formatted content item

    Returns:
        Markdown string for file storage
    """
    lines: list[str] = []

    # Header with page info
    lines.append(f"# {formatted.page_title}")
    lines.append("")
    lines.append(f"**Page ID:** {formatted.page_id}")
    lines.append(f"**Space Key:** {formatted.space_key}")
    lines.append(f"**URL:** {formatted.page_url}")

    # Chunk info if applicable
    if formatted.chunk_index is not None:
        lines.append(f"**Chunk:** {formatted.chunk_index + 1}/{formatted.total_chunks}")

    lines.append("")
    lines.append("---")
    lines.append("")

    # Main content
    if not formatted.success:
        lines.append(f"**Error:** {formatted.error_message}")
    else:
        lines.append("## Content")
        lines.append("")
        lines.append(formatted.text_content)
        lines.append("")

        # Add tables summary if present
        if formatted.tables_json != "[]":
            lines.append("---")
            lines.append("")
            lines.append("## Tables")
            lines.append("")
            lines.append("_Tables extracted as structured JSON. See companion .json file for details._")
            lines.append("")

        # Add images summary if present
        if formatted.images:
            lines.append("---")
            lines.append("")
            lines.append("## Images")
            lines.append("")
            for img in formatted.images:
                fname = img.get("filename") or "Untitled Image"
                size = img.get("size_bytes")
                size_str = f" ({size} bytes)" if size else ""
                lines.append(f"- **{fname}**{size_str}")
                if img.get("alt_text"):
                    lines.append(f"  - Alt: {img.get('alt_text')}")
                if img.get("source_url"):
                    lines.append(f"  - Source: {img.get('source_url')}")
            lines.append("")

    lines.append("---")
    lines.append("")

    return "\n".join(lines)


# =============================================================================
# Manifest Generation
# =============================================================================


def build_raw_material_entry(
    file_path: str,
    material_type: MaterialType,
    batch_number: int,
    source_urls: list[str],
    content: str,
    fetched_at: str,
) -> RawMaterialEntry:
    """
    Build a raw material entry for the manifest.

    Pure function.
    """
    return RawMaterialEntry(
        file_path=file_path,
        material_type=material_type,
        batch_number=batch_number,
        source_urls=tuple(source_urls),
        content_size_bytes=len(content.encode("utf-8")),
        fetched_at=fetched_at,
    )


def build_design_manifest(
    session_id: str,
    entries: list[RawMaterialEntry],
    stats: GatheringStats,
    errors: list[str],
) -> DesignManifest:
    """
    Build the design manifest from gathered materials.

    Pure function.
    """
    return DesignManifest(
        session_id=session_id,
        entries=tuple(entries),
        stats=stats,
        errors=tuple(errors),
        created_at=datetime.now(timezone.utc).isoformat(),
    )


def render_manifest_as_markdown(manifest: DesignManifest) -> str:
    """
    Render design manifest as Markdown content.

    Pure function.

    Returns:
        Markdown string for design.md
    """
    lines: list[str] = [
        "# Design Materials Manifest",
        "",
        f"**Session ID:** {manifest.session_id}",
        f"**Created:** {manifest.created_at}",
        "",
        "---",
        "",
        "## Summary",
        "",
        f"- **Total Files:** {manifest.total_entries}",
        f"- **URLs Processed:** {manifest.stats.total_urls_processed}",
        f"- **Successful Fetches:** {manifest.stats.successful_fetches}",
        f"- **Failed Fetches:** {manifest.stats.failed_fetches}",
        f"- **Batches Executed:** {manifest.stats.batches_executed}",
        f"- **Total Content Size:** {manifest.stats.total_content_bytes:,} bytes",
        f"- **Duration:** {manifest.stats.duration_seconds:.2f}s",
        f"- **Success Rate:** {manifest.stats.success_rate:.1f}%",
        "",
    ]

    if manifest.has_errors:
        lines.append("## ⚠️ Errors")
        lines.append("")
        for error in manifest.errors:
            lines.append(f"- {error}")
        lines.append("")

    lines.append("---")
    lines.append("")
    lines.append("## Raw Material Files")
    lines.append("")

    # Group entries by material type
    by_type: dict[str, list[RawMaterialEntry]] = {}
    for entry in manifest.entries:
        if entry.material_type not in by_type:
            by_type[entry.material_type] = []
        by_type[entry.material_type].append(entry)

    for material_type, entries in sorted(by_type.items()):
        lines.append(f"### {material_type.replace('_', ' ').title()}")
        lines.append("")
        for entry in entries:
            lines.append(f"- **{entry.file_path}**")
            lines.append(f"  - Batch: {entry.batch_number}")
            lines.append(f"  - Size: {entry.content_size_bytes:,} bytes")
            lines.append(f"  - Sources: {len(entry.source_urls)} URLs")
            lines.append("")
        lines.append("")

    return "\n".join(lines)


# =============================================================================
# URL Extraction Helpers
# =============================================================================


def extract_github_pr_urls_from_text(text: str) -> list[str]:
    """
    Extract GitHub PR URLs from arbitrary text.

    Pure function. Used to find PR URLs in Jira descriptions/comments.

    Args:
        text: Text content to search

    Returns:
        List of GitHub PR URLs found
    """
    # Pattern for GitHub PR URLs
    pattern = r"https?://github\.com/[^/]+/[^/]+/pull/\d+"
    matches = re.findall(pattern, text)

    # Deduplicate while preserving order
    seen: set[str] = set()
    result: list[str] = []
    for url in matches:
        if url not in seen:
            seen.add(url)
            result.append(url)

    return result


def extract_jira_urls_from_text(text: str) -> list[str]:
    """
    Extract Jira issue URLs from arbitrary text.

    Pure function.

    Args:
        text: Text content to search

    Returns:
        List of Jira issue URLs found
    """
    # Pattern for Jira issue URLs
    pattern = r"https?://[^/]+\.atlassian\.net/browse/[A-Z]+-\d+"
    matches = re.findall(pattern, text)

    # Deduplicate while preserving order
    seen: set[str] = set()
    result: list[str] = []
    for url in matches:
        if url not in seen:
            seen.add(url)
            result.append(url)

    return result


# =============================================================================
# Exports
# =============================================================================

__all__ = [
    # URL Categorization & Filtering
    "categorize_urls",
    "filter_unvisited_urls",
    "extract_high_signal_urls",
    # Link Discovery
    "extract_pr_urls_from_jira_result",
    "extract_urls_from_confluence_result",
    "merge_discovered_urls",
    # Content Formatting (basic)
    "format_jira_content_as_markdown",
    "format_github_content_as_markdown",
    "format_confluence_content_as_markdown",
    # Content Formatting (chunk-aware)
    "format_confluence_content_as_structured",
    "render_confluence_formatted_as_markdown",
    # Manifest Generation
    "build_raw_material_entry",
    "build_design_manifest",
    "render_manifest_as_markdown",
    # URL Extraction
    "extract_github_pr_urls_from_text",
    "extract_jira_urls_from_text",
]
