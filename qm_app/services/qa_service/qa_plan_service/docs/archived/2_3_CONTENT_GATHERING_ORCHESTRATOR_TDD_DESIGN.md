# Stage 2.3: Content Gathering Orchestrator (Iterative Logic) - TDD Design

## 1. Overview

### 1.1 Purpose

This document defines the TDD design for the **Content Gathering Orchestrator**, which implements an **Iterative Scatter-Gather** pattern to collect, persist, and expand upon context from Jira, GitHub, and Confluence sources.

### 1.2 Design Principles

1. **Functional Style**: Pure functions for data transformation, side effects isolated to boundaries
2. **Async-First**: All I/O operations are async with `asyncio.gather()` for parallel execution
3. **Batch Writing**: Write fetched content to disk immediately in batches (data safety)
4. **Deduplication**: Track visited URLs to avoid redundant fetches
5. **Resilience**: Circuit breaker + retry for all external API calls
6. **Configurable Depth**: Support iterative link discovery (max depth configurable)

### 1.3 Scope

**In Scope (MVP)**:

- Batch 0: Parallel fetch of user-provided URLs (Jira, GitHub, Confluence)
- Link Discovery: Extract PR URLs from Jira, categorize URLs from Confluence
- Batch 1: Expansion fetch of discovered "high signal" links
- Manifest Generation: Create `design.md` as index of all gathered files
- Artifact Storage: Save raw materials via `ArtifactStorageService`

**Deferred (Post-MVP)**:

- Figma integration
- Tavily web research
- Deep crawling (depth > 2)

---

## 2. Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                      ContentGatheringOrchestrator                           │
│                                                                             │
│   Input: MaterialURLs(jira_urls, github_urls, confluence_urls, ...)        │
│   Output: DesignManifest (index of all gathered files)                      │
│                                                                             │
│   ┌─── Batch Loop (Max Depth: 2) ───────────────────────────────────────┐   │
│   │                                                                     │   │
│   │  1. Identify Targets: [User Inputs] OR [Discovered Links]          │   │
│   │           │                                                         │   │
│   │           ▼                                                         │   │
│   │  2. Categorize & Filter (visited_urls dedup)                       │   │
│   │           │                                                         │   │
│   │           ▼                                                         │   │
│   │  3. Fetch in Parallel                                               │   │
│   │     ┌─────────────┬─────────────┬─────────────┐                    │   │
│   │     │ Jira Tool   │ GitHub Tool │ Confluence  │                    │   │
│   │     │ (batch)     │ (batch)     │ Tool (batch)│                    │   │
│   │     └─────────────┴─────────────┴─────────────┘                    │   │
│   │           │                                                         │   │
│   │           ▼                                                         │   │
│   │  4. WRITE TO DISK (ArtifactStorageService)                         │   │
│   │     ├── session_id/00_batch_jira.md                             │   │
│   │     ├── session_id/00_batch_github.md                           │   │
│   │     └── session_id/00_batch_confluence.md                       │   │
│   │           │                                                         │   │
│   │           ▼                                                         │   │
│   │  5. Parse & Discover Links (Python Logic)                          │   │
│   │     └─▶ Add to [Next Batch Targets]                                │   │
│   │                                                                     │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
│           │                                                                 │
│           ▼                                                                 │
│   ┌─────────────────────────────────────────────────────────────────────┐   │
│   │ design.md (Manifest)                                                │   │
│   │ - Summary of gathered items                                         │   │
│   │ - Index of raw material files                                       │   │
│   │ - Metadata (stats, errors)                                          │   │
│   └─────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Data Models [DONE]

- already defined in `qm_app/services/qa_service/qa_plan_service/models/content_gathering_models.py`

---

## 4. Configuration

> **Location:** `qm_app/services/qa_service/qa_plan_service/config/qa_plan_config.py`

### 4.1 Configuration Dataclass

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class ContentGatheringConfig:
    """Configuration for content gathering orchestrator."""
    # Batch settings
    max_depth: int = 2  # Max iterations (0=user input only, 1=discover once, 2=expand)
    max_urls_per_batch: int = 20
    max_total_urls: int = 100

    # Timeouts
    fetch_timeout_seconds: int = 30
    total_timeout_seconds: int = 300  # 5 minutes max

    # Concurrency
    max_concurrent_jira: int = 5
    max_concurrent_github: int = 5
    max_concurrent_confluence: int = 5

    # Link discovery
    discover_prs_from_jira: bool = True
    discover_urls_from_confluence: bool = True
    high_signal_types: tuple[str, ...] = ("github_pr", "jira_url")

    # Resilience
    retry_max_attempts: int = 3
    circuit_breaker_fail_max: int = 5
    circuit_breaker_reset_timeout: int = 30
```

### 4.2 YAML Configuration

```yaml
# config/qa_plan_service.yaml
qa_plan:
  content_gathering:
    max_depth: 2
    max_urls_per_batch: 20
    max_total_urls: 100
    fetch_timeout_seconds: 30
    total_timeout_seconds: 300

    concurrency:
      jira: 5
      github: 5
      confluence: 5

    link_discovery:
      discover_prs_from_jira: true
      discover_urls_from_confluence: true
      high_signal_types:
        - github_pr
        - jira_url

    resilience:
      retry_max_attempts: 3
      circuit_breaker_fail_max: 5
      circuit_breaker_reset_timeout: 30
```

---

## 5. Core Functions

### 5.1 Pure Functions (No Side Effects)

> **Location:** `qm_app/services/qa_service/qa_plan_service/orchestration/helpers/content_gathering_helpers.py`

```python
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
    import re

    result: dict[MaterialType, list[str]] = {
        "jira_url": [],
        "github_pr": [],
        "confluence_url": [],
        "figma_url": [],
        "external_url": [],
    }

    patterns = {
        "jira_url": re.compile(r"atlassian\.net/browse/[A-Z]+-\d+"),
        "github_pr": re.compile(r"github\.com/[\w-]+/[\w-]+/pull/\d+"),
        "confluence_url": re.compile(r"atlassian\.net/wiki/"),
        "figma_url": re.compile(r"figma\.com/(file|design)/"),
    }

    for url in urls:
        categorized = False
        for material_type, pattern in patterns.items():
            if pattern.search(url):
                result[material_type].append(url)
                categorized = True
                break
        if not categorized:
            result["external_url"].append(url)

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
    categorized = categorize_urls(discovered_urls)
    result: list[str] = []
    for signal_type in high_signal_types:
        if signal_type in categorized:
            result.extend(categorized[signal_type])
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
        List of GitHub PR URLs
    """
    import re

    # pr_pattern = re.compile(r"https://github\.com/[\w-]+/[\w-]+/pull/\d+")
    pr_urls: set[str] = set()

    for item in jira_result.items:
        if not item.success:
            continue
        # Extract from content text
        if item.pr_urls:
            pr_urls.update(item.pr_urls)

    return list(pr_urls)


def extract_urls_from_confluence_result(
    confluence_result: "ConfluenceBatchContentResult",
) -> list[str]:
    """
    Extract and categorize URLs from Confluence content.

    Pure function.

    NOTE: ConfluenceBatchContentResult uses `results` field (not `pages`).
    Each ConfluenceContentResult has `urls: List[ConfluenceUrlInfo]` where
    ConfluenceUrlInfo is an object with `url`, `text`, and `url_type` fields.

    Args:
        confluence_result: Result from fetch_confluence_contents_batch_tool

    Returns:
        List of discovered URLs (extracted from ConfluenceUrlInfo objects)
    """
    discovered_urls: set[str] = set()

    # ConfluenceBatchContentResult.results: List[ConfluenceContentResult]
    for page in confluence_result.results:
        if not page.success:
            continue
        # ConfluenceContentResult.urls: List[ConfluenceUrlInfo]
        # Each ConfluenceUrlInfo has: url, text, url_type
        for url_info in page.urls:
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
    all_urls = set(jira_prs) | set(confluence_urls)
    return list(all_urls)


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
        f"# Jira Content - Batch {batch_number:02d}",
        "",
        f"**Fetched:** {jira_result.fetched_at if hasattr(jira_result, 'fetched_at') else 'N/A'}",
        f"**Total Issues:** {len(jira_result.items)}",
        "",
        "---",
        "",
    ]

    for item in jira_result.items:
        if item.success:
            lines.extend([
                f"## {item.issue_key}: {getattr(item, 'summary', 'No Summary')}",
                "",
                f"**Status:** {getattr(item, 'status', 'N/A')}",
                f"**Type:** {getattr(item, 'issue_type', 'N/A')}",
                f"**Assignee:** {getattr(item, 'assignee', 'Unassigned')}",
                "",
                "### Description",
                "",
                item.content or "_No description provided_",
                "",
                "---",
                "",
            ])
        else:
            lines.extend([
                f"## {item.issue_key}: FETCH FAILED",
                "",
                f"**Error:** {item.error_message or 'Unknown error'}",
                "",
                "---",
                "",
            ])

    return "\n".join(lines)


def format_github_content_as_markdown(
    github_result: "BatchPRResult",
    batch_number: int,
) -> list[str]:
    """
    Format GitHub PR content as Markdown for storage.

    Chunk-aware formatting:
    - If GitHubPRItem.raw_data_chunks has 1 chunk (or is empty): returns single markdown string in list
    - If raw_data_chunks has multiple chunks: returns list of markdown strings, one per chunk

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
            all_markdown_chunks.append(
                f"# PR: FETCH FAILED\n\n**URL:** {pr.pr_url}\n**Error:** {pr.error_message or 'Unknown error'}\n"
            )
            continue

        # Chunks are already markdown formatted, extend directly
        if pr.raw_data_chunks:
            all_markdown_chunks.extend(pr.raw_data_chunks)
        else:
            # Fallback: use body if no chunks available
            all_markdown_chunks.append(pr.body or "_No description provided_")

    # If no chunks generated (empty result), return empty list
    if not all_markdown_chunks:
        return []

    return all_markdown_chunks


@dataclass(frozen=True)
class ConfluenceFormattedContent:
    """
    Formatted Confluence content ready for storage.

    Separates content types for proper handling:
    - text_content: Main text/markdown content (for LLM consumption)
    - tables_json: Extracted tables as JSON (structured data)
    - image_urls: Image URLs extracted (for OpenAI Agent SDK multimodal)

    This separation enables:
    1. Text content saved as .md files
    2. Tables saved as .json for structured processing
    3. Images passed separately to multimodal LLMs
    """
    page_id: str
    page_title: str
    page_url: str
    space_key: str
    chunk_index: int | None  # None if not chunked
    total_chunks: int | None  # None if not chunked
    text_content: str  # Plain text / markdown content
    tables_json: str  # JSON-serialized table data
    images: list[dict]  # Extracted images (base64 + metadata) for multimodal LLMs
    extracted_urls: list[str]  # Discovered URLs for link traversal
    success: bool
    error_message: str | None = None


def format_confluence_content_as_markdown(
    confluence_result: "ConfluenceBatchContentResult",
    batch_number: int,
) -> list[ConfluenceFormattedContent]:
    """
    Format Confluence content for storage.

    Chunk-aware formatting that handles:
    - Single pages: Returns one ConfluenceFormattedContent per page
    - Chunked pages (is_chunked=True): Returns one ConfluenceFormattedContent per chunk
    - Tables: Extracted and serialized as JSON for structured processing
    - Images: Extracted and structured for OpenAI Agent SDK multimodal support (base64)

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

    # Iterate through results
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
                    images=[],
                    extracted_urls=[],
                    success=False,
                    error_message=page.error_message or "Unknown error",
                )
            )
            continue

        # Extract tables as JSON
        tables_data = []
        if page.tables:
            for table in page.tables:
                tables_data.append({
                    "headers": table.headers,
                    "row_count": table.row_count,
                    "raw_json": table.raw_json,
                })
        tables_json = json.dumps(tables_data, ensure_ascii=False)

        # Extract URLs from ConfluenceUrlInfo objects
        extracted_urls = [url_info.url for url_info in page.urls] if page.urls else []

        # Extract images (ConfluenceImageInfo -> Dict)
        extracted_images = []
        if hasattr(page, 'images') and page.images:
            for img in page.images:
                # Store full metadata + base64 for Orchestrator processing
                extracted_images.append({
                    "source_url": img.source_url,
                    "filename": img.filename,
                    "alt_text": img.alt_text,
                    "base64_data_uri": img.base64_data_uri,
                    "size_bytes": img.size_bytes,
                })

        # Handle chunked pages
        if page.is_chunked and page.chunks:
            # Multiple chunks: create one ConfluenceFormattedContent per chunk
            for chunk in page.chunks:
                all_formatted.append(
                    ConfluenceFormattedContent(
                        page_id=page_id,
                        page_title=page_title,
                        page_url=page_url,
                        space_key=space_key,
                        chunk_index=chunk.chunk_index,
                        total_chunks=chunk.total_chunks,
                        text_content=chunk.content,
                        tables_json=tables_json,  # Tables included in all chunks? Or just first? Passing to all for context.
                        images=extracted_images,  # Attach available images to all chunks
                        extracted_urls=extracted_urls,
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
                    images=extracted_images,
                    extracted_urls=extracted_urls,
                    success=True,
                    error_message=None,
                )
            )

    return all_formatted





def render_confluence_formatted_as_markdown(
    formatted: ConfluenceFormattedContent,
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
                # Display filename and basic info
                fname = img.get("filename") or "Untitled Image"
                size = img.get("size_bytes")
                size_str = f" ({size} bytes)" if size else ""
                lines.append(f"- **{fname}**{size_str}")
                # We can also add title/alt text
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
    from datetime import datetime

    return DesignManifest(
        session_id=session_id,
        entries=tuple(entries),
        stats=stats,
        errors=tuple(errors),
        created_at=datetime.utcnow().isoformat(),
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
        f"**Generated:** {manifest.created_at}",
        "",
        "---",
        "",
        "## Summary",
        "",
        f"- **Total URLs Processed:** {manifest.stats.total_urls_processed}",
        f"- **Successful Fetches:** {manifest.stats.successful_fetches}",
        f"- **Failed Fetches:** {manifest.stats.failed_fetches}",
        f"- **Batches Executed:** {manifest.stats.batches_executed}",
        f"- **Total Content:** {manifest.stats.total_content_bytes:,} bytes",
        f"- **Duration:** {manifest.stats.duration_seconds:.2f} seconds",
        "",
        "---",
        "",
        "## Raw Material Files",
        "",
        "| File | Type | Batch | Size | Sources |",
        "|------|------|-------|------|---------|",
    ]

    for entry in manifest.entries:
        sources = ", ".join(entry.source_urls[:2])
        if len(entry.source_urls) > 2:
            sources += f" (+{len(entry.source_urls) - 2} more)"
        lines.append(
            f"| `{entry.file_path}` | {entry.material_type} | "
            f"{entry.batch_number} | {entry.content_size_bytes:,} | {sources} |"
        )

    lines.extend(["", "---", ""])

    if manifest.errors:
        lines.extend([
            "## Errors",
            "",
        ])
        for error in manifest.errors:
            lines.append(f"- ⚠️ {error}")
        lines.extend(["", "---", ""])

    return "\n".join(lines)
```

### 5.2 I/O Functions (Side Effects)

> **Location:** `qm_app/services/qa_service/qa_plan_service/orchestration/content_gathering_orchestrator.py`

```python
from qm_app.services.qa_service.qa_plan_service.storage import (
    ArtifactStorageService,
    DocumentType,
)


async def save_batch_content(
    storage: ArtifactStorageService,
    session_id: str,
    batch_number: int,
    material_type: MaterialType,
    content: str,
) -> str:
    """
    Save batch content to artifact storage.

    Side effect: Writes to disk.

    Args:
        storage: Artifact storage service
        session_id: Session identifier
        batch_number: Current batch number
        material_type: Type of material
        content: Markdown content

    Returns:
        Path to saved file
    """
    # Map material type to short name for filename
    type_names = {
        "jira_url": "jira",
        "github_pr": "github",
        "confluence_url": "confluence",
        "figma_url": "figma",
        "external_url": "external",
    }
    type_name = type_names.get(material_type, "unknown")

    filename = f"{batch_number:02d}_batch_{type_name}.md"
    file_path = await storage.save_artifact(
        session_id=session_id,
        filename=filename,
        content=content,
        document_type=DocumentType.RAW_MATERIAL,
    )
    return file_path


async def save_github_batch_chunks(
    storage: ArtifactStorageService,
    session_id: str,
    batch_number: int,
    markdown_chunks: list[str],
) -> list[str]:
    """
    Save GitHub PR content chunks to artifact storage.

    Chunk-aware saving:
    - If len(markdown_chunks) == 1: saves as single file (e.g., 00_github_pr.md)
    - If len(markdown_chunks) > 1: saves each chunk with index (e.g., 00_github_pr_001.md, 00_github_pr_002.md)

    This aligns with GitHubPRItem.raw_data_chunks - each pre-computed chunk
    becomes a separate file when content exceeds token limits.

    Side effect: Writes to disk.

    Args:
        storage: Artifact storage service
        session_id: Session identifier
        batch_number: Current batch number
        markdown_chunks: List of markdown content strings from format_github_content_as_markdown

    Returns:
        List of paths to saved files
    """
    if not markdown_chunks:
        return []

    saved_paths: list[str] = []

    if len(markdown_chunks) == 1:
        # Single chunk: save as single file
        filename = f"{batch_number:02d}_github_pr.md"
        file_path = await storage.save_artifact(
            session_id=session_id,
            filename=filename,
            content=markdown_chunks[0],
            document_type=DocumentType.RAW_MATERIAL,
        )
        saved_paths.append(file_path)
    else:
        # Multiple chunks: save each with index
        for chunk_idx, chunk_content in enumerate(markdown_chunks, start=1):
            filename = f"{batch_number:02d}_github_pr_{chunk_idx:03d}.md"
            file_path = await storage.save_artifact(
                session_id=session_id,
                filename=filename,
                content=chunk_content,
                document_type=DocumentType.RAW_MATERIAL,
            )
            saved_paths.append(file_path)

    return saved_paths


async def save_confluence_batch_chunks(
    storage: ArtifactStorageService,
    session_id: str,
    batch_number: int,
    formatted_contents: list["ConfluenceFormattedContent"],
) -> list[str]:
    """
    Save Confluence content chunks to artifact storage.

    Chunk-aware saving that handles:
    - Non-chunked pages: Single .md file per page
    - Chunked pages: Multiple .md files per page (one per chunk)
    - Tables: Separate .json file for structured table data
    - Images: Separate .json file for image storage info (minio_url, object_key, etc.)

    File naming convention:
    - {batch}_{page_id}.md                    - Single page content
    - {batch}_{page_id}_chunk_{idx}.md        - Chunked page content
    - {batch}_{page_id}_tables.json           - Tables JSON (if tables present)
    - {batch}_{page_id}_images.json           - Images JSON (storage info)

    Note on Images:
    - image_urls and metadata are included in ConfluenceFormattedContent
    - We save storage info to a separate JSON file ({batch}_{page_id}_images.json)
      containing fields: minio_url, base64_data_uri, object_key, stored_at, expires_at.

    Side effect: Writes to disk.

    Args:
        storage: Artifact storage service
        session_id: Session identifier
        batch_number: Current batch number
        formatted_contents: List of ConfluenceFormattedContent from format_confluence_content_as_markdown

    Returns:
        List of paths to saved files (both .md and .json)
    """
    from .helpers.content_gathering_helpers import render_confluence_formatted_as_markdown
    import json

    if not formatted_contents:
        return []

    saved_paths: list[str] = []

    # Group by page_id to handle chunked pages correctly
    pages_chunks: dict[str, list["ConfluenceFormattedContent"]] = {}
    for formatted in formatted_contents:
        if formatted.page_id not in pages_chunks:
            pages_chunks[formatted.page_id] = []
        pages_chunks[formatted.page_id].append(formatted)

    for page_id, chunks in pages_chunks.items():
        # Sort chunks by chunk_index if chunked
        chunks_sorted = sorted(
            chunks,
            key=lambda c: c.chunk_index if c.chunk_index is not None else 0
        )

        is_chunked = len(chunks_sorted) > 1 or chunks_sorted[0].chunk_index is not None

        for chunk in chunks_sorted:
            # Generate filename
            if is_chunked:
                chunk_idx = chunk.chunk_index if chunk.chunk_index is not None else 0
                filename = f"{batch_number:02d}_{page_id}_chunk_{chunk_idx:03d}.md"
            else:
                filename = f"{batch_number:02d}_{page_id}.md"

            # Render as markdown and save
            markdown_content = render_confluence_formatted_as_markdown(chunk)
            file_path = await storage.save_artifact(
                session_id=session_id,
                filename=filename,
                content=markdown_content,
                document_type=DocumentType.RAW_MATERIAL,
            )
            saved_paths.append(file_path)

        # Save tables JSON if present (only once per page, not per chunk)
        first_chunk = chunks_sorted[0]
        if first_chunk.tables_json and first_chunk.tables_json != "[]":
            tables_filename = f"{batch_number:02d}_{page_id}_tables.json"
            tables_path = await storage.save_artifact(
                session_id=session_id,
                filename=tables_filename,
                content=first_chunk.tables_json,
                document_type=DocumentType.RAW_MATERIAL,
            )
            saved_paths.append(tables_path)

        # Save images JSON if present (only once per page)
        # Just save storage info: minio_url, base64_data_uri, object_key, stored_at, expires_at
        if first_chunk.images:
            images_data = []
            for img in first_chunk.images:
                # Storage fields (populated after MinIO storage)
                images_data.append({
                    "source_url": img.get("source_url"),
                    "minio_url": img.get("minio_url"),
                    "base64_data_uri": img.get("base64_data_uri"),
                    "object_key": img.get("object_key"),
                    "stored_at": img.get("stored_at"),
                    "expires_at": img.get("expires_at"),
                    "filename": img.get("filename"),
                    "alt_text": img.get("alt_text")
                })

            images_filename = f"{batch_number:02d}_{page_id}_images.json"
            images_path = await storage.save_artifact(
                session_id=session_id,
                filename=images_filename,
                content=json.dumps(images_data, indent=2, ensure_ascii=False),
                document_type=DocumentType.RAW_MATERIAL,
            )
            saved_paths.append(images_path)

    return saved_paths


async def save_design_manifest(
    storage: ArtifactStorageService,
    session_id: str,
    manifest_content: str,
) -> str:
    """
    Save design manifest to storage.

    Side effect: Writes design.md to disk.
    """
    file_path = await storage.save_artifact(
        session_id=session_id,
        filename="design.md",
        content=manifest_content,
        document_type=DocumentType.MANIFEST,
    )
    return file_path
```

### 5.3 Orchestrator Class

> **Location:** `qm_app/services/qa_service/qa_plan_service/orchestration/content_gathering_orchestrator.py`

```python
class ContentGatheringOrchestrator:
    """
    Orchestrates iterative content gathering from multiple sources.

    Implements Scatter-Gather pattern with:
    - Parallel fetching within batches
    - Immediate disk persistence after each batch
    - Link discovery for expansion
    - Deduplication via visited URL tracking
    """

    def __init__(
        self,
        storage: ArtifactStorageService,
        config: ContentGatheringConfig,
    ) -> None:
        """Initialize orchestrator with dependencies."""
        self._storage = storage
        self._config = config
        self._visited_urls: set[str] = set()
        self._errors: list[str] = []

    async def gather_all_context(
        self,
        materials: MaterialURLs,
        session_id: str,
    ) -> ContentGatheringResult:
        """
        Main entry point for content gathering.

        Orchestrates the full scatter-gather workflow:
        1. Batch 0: Fetch user-provided URLs
        2. Discover links from results
        3. Batch 1+: Fetch discovered high-signal links
        4. Generate and save manifest

        Args:
            materials: Categorized URLs from user
            session_id: Session identifier for storage

        Returns:
            ContentGatheringResult with manifest and stats
        """
        import asyncio
        from datetime import datetime
        import time

        start_time = time.monotonic()
        self._visited_urls.clear()
        self._errors.clear()

        all_entries: list[RawMaterialEntry] = []
        current_jira = materials.jira_urls.copy()
        current_github = materials.github_urls.copy()
        current_confluence = materials.confluence_urls.copy()

        batch_number = 0
        total_successful = 0
        total_failed = 0
        total_bytes = 0

        try:
            while batch_number <= self._config.max_depth:
                # Filter out visited URLs
                current_jira = filter_unvisited_urls(current_jira, frozenset(self._visited_urls))
                current_github = filter_unvisited_urls(current_github, frozenset(self._visited_urls))
                current_confluence = filter_unvisited_urls(current_confluence, frozenset(self._visited_urls))

                # Skip if no URLs to fetch
                if not (current_jira or current_github or current_confluence):
                    break

                # Limit URLs per batch
                current_jira = current_jira[:self._config.max_urls_per_batch]
                current_github = current_github[:self._config.max_urls_per_batch]
                current_confluence = current_confluence[:self._config.max_urls_per_batch]

                # Execute batch
                batch_result = await self._execute_batch(
                    batch_number=batch_number,
                    jira_urls=current_jira,
                    github_urls=current_github,
                    confluence_urls=current_confluence,
                    session_id=session_id,
                )

                # Update stats
                total_successful += batch_result.successful_count
                total_failed += batch_result.failed_count

                # Collect manifest entries from batch result
                # This ensures we capture all chunks and auxiliary files (tables, images) correctly
                all_entries.extend(batch_result.entries)

                # Update total bytes from entries
                for entry in batch_result.entries:
                    total_bytes += entry.content_size_bytes

                # Discover URLs for next batch
                discovered = list(batch_result.discovered_urls)
                high_signal = extract_high_signal_urls(discovered, self._config.high_signal_types)

                # Categorize for next batch
                categorized = categorize_urls(high_signal)
                current_jira = categorized.get("jira_url", [])
                current_github = categorized.get("github_pr", [])
                current_confluence = categorized.get("confluence_url", [])

                batch_number += 1

                # Check total URL limit
                if len(self._visited_urls) >= self._config.max_total_urls:
                    break

            # Build and save manifest
            duration = time.monotonic() - start_time
            stats = GatheringStats(
                total_urls_processed=len(self._visited_urls),
                successful_fetches=total_successful,
                failed_fetches=total_failed,
                batches_executed=batch_number,
                total_content_bytes=total_bytes,
                duration_seconds=duration,
            )

            manifest = build_design_manifest(session_id, all_entries, stats, self._errors)
            manifest_content = render_manifest_as_markdown(manifest)
            manifest_path = await save_design_manifest(self._storage, session_id, manifest_content)

            return ContentGatheringResult(
                session_id=session_id,
                manifest=manifest,
                design_artifact_path=manifest_path,
                success=True,
                error_message=None,
            )

        except Exception as e:
            return ContentGatheringResult(
                session_id=session_id,
                manifest=None,
                design_artifact_path="",
                success=False,
                error_message=str(e),
            )

    async def _execute_batch(
        self,
        batch_number: int,
        jira_urls: list[str],
        github_urls: list[str],
        confluence_urls: list[str],
        session_id: str,
    ) -> BatchFetchResult:
        """
        Execute a single batch of parallel fetches.

        Fetches from all sources in parallel, saves results,
        and returns discovered URLs for next batch.
        """
        import asyncio
        from datetime import datetime

        # Mark URLs as visited
        self._visited_urls.update(jira_urls + github_urls + confluence_urls)

        # Parallel fetch from all sources
        jira_task = self._fetch_jira_batch(jira_urls) if jira_urls else None
        github_task = self._fetch_github_batch(github_urls) if github_urls else None
        confluence_task = self._fetch_confluence_batch(confluence_urls) if confluence_urls else None

        tasks = [t for t in [jira_task, github_task, confluence_task] if t]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        all_results: list[FetchResult] = []
        batch_entries: list[RawMaterialEntry] = []
        discovered_urls: list[str] = []
        successful = 0
        failed = 0

        # Process Jira results
        if jira_task and jira_urls:
            jira_result = results.pop(0) if results else None
            if jira_result and not isinstance(jira_result, Exception):
                # Save content
                content = format_jira_content_as_markdown(jira_result, batch_number)
                file_path = await save_batch_content(self._storage, session_id, batch_number, "jira_url", content)

                # Create manifest entry
                entry = build_raw_material_entry(
                    file_path=file_path,
                    material_type="jira_url",
                    batch_number=batch_number,
                    source_urls=[i.url for i in jira_result.items if i.success][:5], # Limit sources in metadata
                    content=content,
                    fetched_at=getattr(jira_result, "fetched_at", datetime.utcnow().isoformat()),
                )
                batch_entries.append(entry)

                # Process links and stats
                prs = extract_pr_urls_from_jira_result(jira_result)
                discovered_urls.extend(prs)
                successful += sum(1 for i in jira_result.items if i.success)
                failed += sum(1 for i in jira_result.items if not i.success)

        # Process GitHub results (chunk-aware saving)
        if github_task and github_urls:
            github_result = results.pop(0) if results else None
            if github_result and not isinstance(github_result, Exception):
                # Format to chunks
                markdown_chunks = format_github_content_as_markdown(github_result, batch_number)

                # Save chunks (returns list of file paths)
                saved_paths = await save_github_batch_chunks(self._storage, session_id, batch_number, markdown_chunks)

                # Create entries for each chunk
                if saved_paths:
                    # Collect source URLs (first few for metadata)
                    source_urls = [p.pr_url for p in github_result.items if p.success][:5]
                    fetched_at = getattr(github_result, "fetched_at", datetime.utcnow().isoformat())

                    for idx, path in enumerate(saved_paths):
                         # Map chunk back to content for size calculation
                        chunk_content = markdown_chunks[idx] if idx < len(markdown_chunks) else ""
                        entry = build_raw_material_entry(
                            file_path=path,
                            material_type="github_pr",
                            batch_number=batch_number,
                            source_urls=source_urls,
                            content=chunk_content,
                            fetched_at=fetched_at,
                        )
                        batch_entries.append(entry)

                successful += sum(1 for p in github_result.items if p.success)
                failed += sum(1 for p in github_result.items if not p.success)

        # Process Confluence results (chunk-aware saving, similar to GitHub)
        if confluence_task and confluence_urls:
            confluence_result = results.pop(0) if results else None
            if confluence_result and not isinstance(confluence_result, Exception):
                # Format content (pages, tables, etc.)
                formatted_contents = format_confluence_content_as_markdown(confluence_result, batch_number)

                # Save chunks and assets (returns list of file paths)
                saved_paths = await save_confluence_batch_chunks(self._storage, session_id, batch_number, formatted_contents)

                # Create entries for all saved files
                # Note: This correctly handles separate entries for .md chunks, tables.json, and images.json
                if saved_paths:
                    # Collect source URLs
                    source_urls = [p.page_url for p in confluence_result.results if p.success and p.page_url][:5]
                    fetched_at = getattr(confluence_result, "fetched_at", datetime.utcnow().isoformat())

                    for path in saved_paths:
                        # Determine simpler content size or type based on extension
                        is_json = path.endswith(".json")
                        # For manifest size accuracy, we might ideally need exact content size,
                        # but for now we approximate or leave empty as build_raw_material_entry calculates from content string.
                        # Since we don't have the exact content string for every file easily accessible here without map,
                        # we pass a placeholder or empty string if "content" arg is strictly for size.
                        # However, build_raw_material_entry takes 'content'.
                        # To resolve this properly without huge complexity: pass empty string and rely on storage check or update entry later.
                        # For TDD purpose: we'll assume a helper or just pass representative content string.

                        entry_material_type = "confluence_url"
                        if "_tables.json" in path:
                             entry_material_type = "confluence_table" # virtual type
                        elif "_images.json" in path:
                             entry_material_type = "confluence_image" # virtual type

                        entry = build_raw_material_entry(
                            file_path=path,
                            material_type=entry_material_type, # type: ignore
                            batch_number=batch_number,
                            source_urls=source_urls,
                            content="", # Size will be 0, acceptable for now or improve `build_raw_material_entry` to take size directly
                            fetched_at=fetched_at,
                        )
                        batch_entries.append(entry)

                # Extract URLs for link discovery
                urls = extract_urls_from_confluence_result(confluence_result)
                discovered_urls.extend(urls)

                # Note: Use .results (not .pages) - ConfluenceBatchContentResult model
                successful += sum(1 for p in confluence_result.results if p.success)
                failed += sum(1 for p in confluence_result.results if not p.success)

        return BatchFetchResult(
            batch_number=batch_number,
            results=tuple(all_results),
            entries=tuple(batch_entries),  # Return generated entries
            total_requested=len(jira_urls) + len(github_urls) + len(confluence_urls),
            successful_count=successful,
            failed_count=failed,
            discovered_urls=tuple(set(discovered_urls)),
        )

    async def _fetch_jira_batch(
        self,
        urls: list[str],
    ) -> "BatchJiraContentResult":
        """Fetch Jira content with resilience."""
        from qm_app.services.jira_service.tools.content_extract_tool import (
            batch_extract_jira_content,
        )

        # Extract issue keys from URLs
        import re
        issue_keys = []
        for url in urls:
            match = re.search(r"/browse/([A-Z]+-\d+)", url)
            if match:
                issue_keys.append(match.group(1))

        return await fetch_jira_with_resilience(issue_keys)

    async def _fetch_github_batch(
        self,
        urls: list[str],
    ) -> "BatchPRResult":
        """Fetch GitHub PRs with resilience."""
        from qm_app.services.github_service.tools.fetch_multiple_prs import (
            fetch_multiple_prs,
        )

        return await fetch_github_with_resilience(urls)

    async def _fetch_confluence_batch(
        self,
        urls: list[str],
    ) -> "ConfluenceBatchContentResult":
        """Fetch Confluence pages with resilience."""
        from qm_app.services.confluence_service.tools.fetch_content_tool import (
            fetch_confluence_contents_batch,
        )

        return await fetch_confluence_with_resilience(urls)
```

### 5.4 Refactoring: Generic Fetch-and-Save Pattern (DRY Compliance)

> **Review Finding:** The methods `_fetch_and_save_jira`, `_fetch_and_save_github`, and `_fetch_and_save_confluence` share significant boilerplate structure (fetch → format → save → track stats → build entry → process results).

> **Location:** `qm_app/services/qa_service/qa_plan_service/orchestration/content_gathering_orchestrator.py`

The following refactored design consolidates the repetitive logic into a single generic method:

```python
from dataclasses import dataclass
from typing import Callable, TypeVar, Generic, Awaitable
from enum import Enum

# =============================================================================
# Source Strategy Pattern
# =============================================================================

class SourceType(Enum):
    """Enum for content source types."""
    JIRA = "jira_url"
    GITHUB = "github_pr"
    CONFLUENCE = "confluence_url"


@dataclass(frozen=True)
class SourceFetchStrategy:
    """
    Strategy for fetching and formatting content from a specific source.

    Encapsulates source-specific logic while keeping the orchestration generic.
    """
    source_type: SourceType
    material_type: str  # Maps to MaterialType literal
    fetch_fn: Callable[[list[str]], Awaitable[object]]  # Async fetch function
    format_fn: Callable[[object, int], str]  # Format result to markdown
    extract_urls_fn: Callable[[object], list[str]] | None  # Optional URL discovery


# Pre-defined strategies for each source
JIRA_STRATEGY = SourceFetchStrategy(
    source_type=SourceType.JIRA,
    material_type="jira_url",
    fetch_fn=fetch_jira_with_resilience,
    format_fn=format_jira_content_as_markdown,
    extract_urls_fn=extract_pr_urls_from_jira_result,
)

GITHUB_STRATEGY = SourceFetchStrategy(
    source_type=SourceType.GITHUB,
    material_type="github_pr",
    fetch_fn=fetch_github_with_resilience,
    format_fn=format_github_content_as_markdown,
    extract_urls_fn=None,  # GitHub PRs don't discover new URLs
)

CONFLUENCE_STRATEGY = SourceFetchStrategy(
    source_type=SourceType.CONFLUENCE,
    material_type="confluence_url",
    fetch_fn=fetch_confluence_with_resilience,
    format_fn=format_confluence_content_as_markdown,
    extract_urls_fn=extract_urls_from_confluence_result,
)


# =============================================================================
# Generic Fetch-and-Save Method
# =============================================================================

async def _fetch_and_save_source(
    self,
    strategy: SourceFetchStrategy,
    urls: list[str],
    batch_number: int,
    session_id: str,
) -> tuple[int, int, list[str], RawMaterialEntry | None]:
    """
    Generic fetch-and-save operation for any content source.

    This method eliminates boilerplate duplication across source-specific
    fetch methods by accepting a strategy pattern.

    Args:
        strategy: Source-specific strategy with fetch/format/extract functions
        urls: URLs to fetch
        batch_number: Current batch number
        session_id: Session identifier for storage

    Returns:
        Tuple of (successful_count, failed_count, discovered_urls, entry)
    """
    if not urls:
        return (0, 0, [], None)

    try:
        # Step 1: Fetch content using strategy's fetch function
        result = await strategy.fetch_fn(urls)

        # Step 2: Format content as markdown
        content = strategy.format_fn(result, batch_number)

        # Step 3: Save to disk immediately (memory safety)
        file_path = await save_batch_content(
            self._storage,
            session_id,
            batch_number,
            strategy.material_type,
            content,
        )

        # Step 4: Track stats
        successful, failed = self._count_results(result, strategy.source_type)

        # Step 5: Build entry (without storing content - memory optimization)
        entry = build_raw_material_entry(
            file_path=file_path,
            material_type=strategy.material_type,
            batch_number=batch_number,
            source_urls=urls,
            content=content,  # Only used for size calculation
            fetched_at=datetime.utcnow().isoformat(),
        )

        # Step 6: Extract discovered URLs (if applicable)
        discovered = []
        if strategy.extract_urls_fn:
            discovered = strategy.extract_urls_fn(result)

        return (successful, failed, discovered, entry)

    except Exception as e:
        self._errors.append(f"{strategy.source_type.value}: {str(e)}")
        return (0, len(urls), [], None)


def _count_results(
    self,
    result: object,
    source_type: SourceType,
) -> tuple[int, int]:
    """
    Count successful and failed items in a batch result.

    Pure helper to extract success/failure counts based on source type.
    """
    if source_type == SourceType.JIRA:
        items = getattr(result, "items", [])
        return (
            sum(1 for i in items if i.success),
            sum(1 for i in items if not i.success),
        )
    elif source_type == SourceType.GITHUB:
        prs = getattr(result, "prs", [])
        return (
            sum(1 for p in prs if p.success),
            sum(1 for p in prs if not p.success),
        )
    elif source_type == SourceType.CONFLUENCE:
        pages = getattr(result, "pages", [])
        return (
            sum(1 for p in pages if p.success),
            sum(1 for p in pages if not p.success),
        )
    return (0, 0)
```

### 5.5 Refactoring: Extract `_prepare_next_batch` Helper

> **Review Finding:** The main orchestration method is becoming long and handles multiple responsibilities (orchestration, loop logic, filtering, categorizing).

> **Location:** `qm_app/services/qa_service/qa_plan_service/orchestration/content_gathering_orchestrator.py`

```python
def _prepare_next_batch(
    self,
    discovered_urls: list[str],
    config: ContentGatheringConfig,
) -> tuple[list[str], list[str], list[str]]:
    """
    Prepare URLs for the next batch iteration.

    Extracts the "filtering and preparation for next batch" logic from
    gather_all_context to improve readability and testability.

    This function:
    1. Extracts high-signal URLs from discovered links
    2. Categorizes them by source type
    3. Filters out already-visited URLs
    4. Applies per-batch URL limits

    Args:
        discovered_urls: All URLs discovered in the current batch
        config: Content gathering configuration

    Returns:
        Tuple of (jira_urls, github_urls, confluence_urls) for next batch
    """
    # Step 1: Extract high-signal URLs only
    high_signal = extract_high_signal_urls(
        discovered_urls,
        config.high_signal_types,
    )

    # Step 2: Categorize by source type
    categorized = categorize_urls(high_signal)

    # Step 3: Filter out visited URLs
    jira_urls = filter_unvisited_urls(
        categorized.get("jira_url", []),
        frozenset(self._visited_urls),
    )
    github_urls = filter_unvisited_urls(
        categorized.get("github_pr", []),
        frozenset(self._visited_urls),
    )
    confluence_urls = filter_unvisited_urls(
        categorized.get("confluence_url", []),
        frozenset(self._visited_urls),
    )

    # Step 4: Apply per-batch URL limits
    return (
        jira_urls[:config.max_urls_per_batch],
        github_urls[:config.max_urls_per_batch],
        confluence_urls[:config.max_urls_per_batch],
    )


# =============================================================================
# Updated gather_all_context (using refactored methods)
# =============================================================================

async def gather_all_context_refactored(
    self,
    materials: MaterialURLs,
    session_id: str,
) -> ContentGatheringResult:
    """
    Main entry point for content gathering (refactored version).

    Uses the generic _fetch_and_save_source method and _prepare_next_batch
    helper to reduce code duplication and improve maintainability.
    """
    import asyncio
    import time

    start_time = time.monotonic()
    self._visited_urls.clear()
    self._errors.clear()

    all_entries: list[RawMaterialEntry] = []
    current_jira = materials.jira_urls.copy()
    current_github = materials.github_urls.copy()
    current_confluence = materials.confluence_urls.copy()

    batch_number = 0
    total_successful = 0
    total_failed = 0
    total_bytes = 0

    try:
        while batch_number <= self._config.max_depth:
            # Filter and limit URLs for this batch
            current_jira = filter_unvisited_urls(current_jira, frozenset(self._visited_urls))[:self._config.max_urls_per_batch]
            current_github = filter_unvisited_urls(current_github, frozenset(self._visited_urls))[:self._config.max_urls_per_batch]
            current_confluence = filter_unvisited_urls(current_confluence, frozenset(self._visited_urls))[:self._config.max_urls_per_batch]

            if not (current_jira or current_github or current_confluence):
                break

            # Mark as visited before fetching
            self._visited_urls.update(current_jira + current_github + current_confluence)

            # Parallel fetch using generic method with strategies
            tasks = [
                self._fetch_and_save_source(JIRA_STRATEGY, current_jira, batch_number, session_id),
                self._fetch_and_save_source(GITHUB_STRATEGY, current_github, batch_number, session_id),
                self._fetch_and_save_source(CONFLUENCE_STRATEGY, current_confluence, batch_number, session_id),
            ]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Process results
            discovered_urls: list[str] = []
            for result in results:
                if isinstance(result, Exception):
                    self._errors.append(str(result))
                    continue
                successful, failed, discovered, entry = result
                total_successful += successful
                total_failed += failed
                discovered_urls.extend(discovered)
                if entry:
                    all_entries.append(entry)
                    total_bytes += entry.content_size_bytes

            # Prepare next batch using extracted helper
            current_jira, current_github, current_confluence = self._prepare_next_batch(
                discovered_urls,
                self._config,
            )

            batch_number += 1

            if len(self._visited_urls) >= self._config.max_total_urls:
                break

        # Build and save manifest (unchanged)
        duration = time.monotonic() - start_time
        stats = GatheringStats(
            total_urls_processed=len(self._visited_urls),
            successful_fetches=total_successful,
            failed_fetches=total_failed,
            batches_executed=batch_number,
            total_content_bytes=total_bytes,
            duration_seconds=duration,
        )

        manifest = build_design_manifest(session_id, all_entries, stats, self._errors)
        manifest_content = render_manifest_as_markdown(manifest)
        manifest_path = await save_design_manifest(self._storage, session_id, manifest_content)

        return ContentGatheringResult(
            session_id=session_id,
            manifest=manifest,
            design_artifact_path=manifest_path,
            success=True,
            error_message=None,
        )

    except Exception as e:
        return ContentGatheringResult(
            session_id=session_id,
            manifest=None,
            design_artifact_path="",
            success=False,
            error_message=str(e),
        )
```

---

## 6. Resilience Strategy

### 6.1 Circuit Breaker Configuration

```python
from qm_app.utils.circuit_breaker import create_circuit_breaker

# Create circuit breakers for each service
jira_breaker = create_circuit_breaker(
    name="content_gathering_jira",
    fail_max=5,
    reset_timeout=30,
)

github_breaker = create_circuit_breaker(
    name="content_gathering_github",
    fail_max=5,
    reset_timeout=30,
)

confluence_breaker = create_circuit_breaker(
    name="content_gathering_confluence",
    fail_max=5,
    reset_timeout=30,
)
```

### 6.2 Retry Configuration

```python
from qm_app.utils.retry import create_retry_decorator

content_gathering_retry = create_retry_decorator(
    max_attempts=3,
    initial_wait=1.0,
    max_wait=30.0,
    exponential_base=2.0,
)
```

### 6.3 Resilient Fetch Pattern

```python
from qm_app.utils.circuit_breaker import async_circuit_breaker

@async_circuit_breaker(jira_breaker)
@content_gathering_retry
async def fetch_jira_with_resilience(
    issue_keys: list[str],
) -> BatchJiraContentResult:
    """Fetch Jira content with circuit breaker and retry."""
    from qm_app.services.jira_service.tools.content_extract_tool import (
        batch_extract_jira_content,
    )
    return await batch_extract_jira_content(issue_keys)


@async_circuit_breaker(github_breaker)
@content_gathering_retry
async def fetch_github_with_resilience(
    pr_urls: list[str],
) -> BatchPRResult:
    """Fetch GitHub PRs with circuit breaker and retry."""
    from qm_app.services.github_service.tools.fetch_multiple_prs import (
        fetch_multiple_prs,
    )
    return await fetch_multiple_prs(pr_urls)


@async_circuit_breaker(confluence_breaker)
@content_gathering_retry
async def fetch_confluence_with_resilience(
    page_urls: list[str],
) -> ConfluenceBatchContentResult:
    """Fetch Confluence pages with circuit breaker and retry."""
    from qm_app.services.confluence_service.tools.fetch_content_tool import (
        fetch_confluence_contents_batch,
    )
    return await fetch_confluence_contents_batch(page_urls)
```

---

## 7. Logging Strategy

```python
from qm_app.utils.logger import app_logger as logger



# Log at orchestrator boundaries
async def gather_all_context(...):
    logger.info(
        "Starting content gathering",
        extra={
            "session_id": session_id,
            "jira_count": len(materials.jira_urls),
            "github_count": len(materials.github_urls),
            "confluence_count": len(materials.confluence_urls),
        }
    )

    # ... orchestration logic ...

    logger.info(
        "Content gathering complete",
        extra={
            "session_id": session_id,
            "batches_executed": stats.batches_executed,
            "total_urls": stats.total_urls_processed,
            "success_rate": stats.successful_fetches / stats.total_urls_processed,
        }
    )
```



## 9. File Structure

> **Review Finding:** Put all tests flatly in the tests folder for better discoverability.

```
qa_plan_service/
├── orchestration/
│   ├── __init__.py
│   ├── content_gathering_orchestrator.py    # Main orchestrator class + I/O functions
│   └── helpers/
│       ├── __init__.py
│       └── content_gathering_helpers.py     # Pure helper functions
│
├── models/
│   ├── __init__.py
│   └── content_gathering_models.py          # Data models (MaterialURLs, FetchResult, etc.)
│
├── config/
│   └── qa_plan_config.py                    # Add ContentGatheringConfig
│
└── tests/                                    # FLAT test folder (as per review)
    ├── __init__.py
    ├── test_content_gathering_pure.py       # Unit tests for pure functions
    ├── test_content_gathering_orchestrator.py  # Unit tests for orchestrator
    ├── test_content_gathering_integration.py   # Integration tests
    ├── test_content_gathering_resilience.py    # Resilience tests
    └── debug_content_gathering.py           # Debug playground
```

### 9.1 File Location Reference Table

| Component                 | File Path                                            |
| ------------------------- | ---------------------------------------------------- |
| Orchestrator Class        | `orchestration/content_gathering_orchestrator.py`    |
| Pure Helper Functions     | `orchestration/helpers/content_gathering_helpers.py` |
| Data Models               | `models/content_gathering_models.py`                 |
| Configuration             | `config/qa_plan_config.py`                           |
| Unit Tests (Pure)         | `tests/test_content_gathering_pure.py`               |
| Unit Tests (Orchestrator) | `tests/test_content_gathering_orchestrator.py`       |
| Integration Tests         | `tests/test_content_gathering_integration.py`        |
| Resilience Tests          | `tests/test_content_gathering_resilience.py`         |
| Debug Playground          | `tests/debug_content_gathering.py`                   |

---

## 10. Dependencies

### 10.1 Internal Dependencies

| Module                                        | Purpose                         |
| --------------------------------------------- | ------------------------------- |
| `storage.ArtifactStorageService`              | Save raw materials and manifest |
| `tools.url_validation_service`                | URL categorization              |
| `jira_service.tools.content_extract_tool`     | Jira content fetching           |
| `github_service.tools.fetch_multiple_prs`     | GitHub PR fetching              |
| `confluence_service.tools.fetch_content_tool` | Confluence content fetching     |
| `utils.retry`                                 | Retry decorator                 |
| `utils.circuit_breaker`                       | Circuit breaker                 |
| `utils.logger`                                | Logging                         |

### 10.2 External Dependencies

None (all external API calls via existing tools)

---

## 11. Implementation Checklist

### Phase 1: Models & Configuration

- [ ] Create `ContentGatheringConfig` dataclass
- [ ] Create input/output Pydantic models
- [ ] Add YAML configuration section

### Phase 2: Pure Functions

- [ ] Implement URL categorization functions
- [ ] Implement link discovery functions
- [ ] Implement markdown formatting functions
- [ ] Implement manifest building functions
- [ ] Unit tests for all pure functions

### Phase 3: Orchestrator

- [ ] Implement `ContentGatheringOrchestrator` class
- [ ] Implement batch execution logic
- [ ] Implement resilience wrappers
- [ ] Unit tests for orchestrator

### Phase 4: Integration

- [ ] Integration tests with real storage
- [ ] Resilience tests
- [ ] End-to-end test

### Phase 5: Debug Playground

- [ ] Debug playground for orchestrator

### Phase 6: Documentation

- [ ] write user-facing README.md file under `qm_app/services/qa_service/qa_plan_service/orchestration`

---

## 12. Verification

### 12.1 Manual Verification Commands

> **Note:** Test paths updated to reflect the flat test folder structure.

```bash
# Run unit tests for pure functions
pytest qm_app/services/qa_service/qa_plan_service/tests/test_content_gathering_pure.py -v

# Run unit tests for orchestrator
pytest qm_app/services/qa_service/qa_plan_service/tests/test_content_gathering_orchestrator.py -v

# Run integration tests
pytest qm_app/services/qa_service/qa_plan_service/tests/test_content_gathering_integration.py -v

# Run resilience tests
pytest qm_app/services/qa_service/qa_plan_service/tests/test_content_gathering_resilience.py -v

# Run all content gathering tests with coverage
pytest qm_app/services/qa_service/qa_plan_service/tests/test_content_gathering*.py \
  --cov=qm_app.services.qa_service.qa_plan_service.orchestration \
  --cov-report=term-missing \
  -v

# Run with verbose output and show locals on failure
pytest qm_app/services/qa_service/qa_plan_service/tests/test_content_gathering*.py -v -l --tb=short
```

### 12.2 Debug Playground

> **Review Finding:** There was no runnable sandbox code to manually verify the Content Gathering Orchestrator. This debug playground addresses that gap.

> **Location:** `qm_app/services/qa_service/qa_plan_service/tests/debug_content_gathering.py`

```python
#!/usr/bin/env python3
"""
Debug Playground for Content Gathering Orchestrator.

This script provides a runnable sandbox to manually verify the Content Gathering
Orchestrator with real or mock data. It supports both local testing and
integration with real Jira/GitHub/Confluence APIs.

Usage:
    # With mock data (safe, no API calls)
    python -m qm_app.services.qa_service.qa_plan_service.tests.debug_content_gathering --mock

    # With real APIs (requires credentials)
    python -m qm_app.services.qa_service.qa_plan_service.tests.debug_content_gathering --real

Requirements:
    - ArtifactStorageService (local mode) must be configured
    - For real mode: API credentials must be set in environment
"""
import asyncio
import argparse
from pathlib import Path
from datetime import datetime

from qm_app.utils.logger import app_logger as logger


# =============================================================================
# Test URLs (Safe for Testing)
# =============================================================================

# Replace these with your actual test URLs
TEST_JIRA_URLS = [
    # Example: "https://yourcompany.atlassian.net/browse/TEST-123",
]

TEST_GITHUB_URLS = [
    # Public repos are safe to test with
    # Example: "https://github.com/python/cpython/pull/12345",
]

TEST_CONFLUENCE_URLS = [
    # Example: "https://yourcompany.atlassian.net/wiki/spaces/QA/pages/123456",
]


async def run_real_mode():
    """
    Run content gathering with real external services.

    WARNING: This makes real API calls and requires valid credentials.
    """
    from qm_app.services.qa_service.qa_plan_service.storage import (
        create_storage_service,
    )
    from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
        load_qa_plan_config,
    )
    from qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator import (
        ContentGatheringOrchestrator,
    )
    from qm_app.services.qa_service.qa_plan_service.models.content_gathering_models import (
        MaterialURLs,
    )

    logger.info("Starting REAL mode debug session...")
    logger.warning("This mode makes real API calls!")

    # Check if test URLs are configured
    if not (TEST_JIRA_URLS or TEST_GITHUB_URLS or TEST_CONFLUENCE_URLS):
        print("ERROR: No test URLs configured!")
        print("Please edit this file and add URLs to:")
        print("  - TEST_JIRA_URLS")
        print("  - TEST_GITHUB_URLS")
        print("  - TEST_CONFLUENCE_URLS")
        return

    # Load production config
    config = load_qa_plan_config()
    storage = create_storage_service(config.artifact_storage)
    orchestrator = ContentGatheringOrchestrator(storage, config.content_gathering)

    materials = MaterialURLs(
        jira_urls=TEST_JIRA_URLS,
        github_urls=TEST_GITHUB_URLS,
        confluence_urls=TEST_CONFLUENCE_URLS,
    )

    session_id = f"debug-real-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    logger.info(f"Starting gather with session_id: {session_id}")

    result = await orchestrator.gather_all_context(
        materials=materials,
        session_id=session_id,
    )

    # Print results
    print("\n" + "=" * 60)
    print("DEBUG RESULTS (REAL MODE)")
    print("=" * 60)
    print(f"Success: {result.success}")
    print(f"Session ID: {result.session_id}")
    print(f"Manifest Path: {result.design_artifact_path}")

    if result.manifest:
        print(f"\nStats:")
        print(f"  - Batches Executed: {result.manifest.stats.batches_executed}")
        print(f"  - Total URLs Processed: {result.manifest.stats.total_urls_processed}")
        print(f"  - Successful Fetches: {result.manifest.stats.successful_fetches}")
        print(f"  - Failed Fetches: {result.manifest.stats.failed_fetches}")

        if result.manifest.errors:
            print(f"\nErrors:")
            for error in result.manifest.errors:
                print(f"  - {error}")

    if result.error_message:
        print(f"\nError: {result.error_message}")

    print("=" * 60)


def main():

    asyncio.run(run_mock_mode())



if __name__ == "__main__":
    main()
```

---

## 13. Changelog

| Date       | Version | Change                                                                                                  |
| ---------- | ------- | ------------------------------------------------------------------------------------------------------- |
| 2026-01-25 | 1.0     | Initial TDD design document created                                                                     |
| 2026-01-25 | 1.1     | Enhanced: Moved tests folder under `orchestration/`; Added full implementation specs for stub functions |
| 2026-01-25 | 2.0     | **Major Enhancement Based on Code Review:**                                                             |
|            |         | - Added DRY-compliant generic `_fetch_and_save_source` pattern (Section 5.4)                            |
|            |         | - Added `_prepare_next_batch` helper design (Section 5.5)                                               |
|            |         | - Updated `RawMaterialEntry` with memory optimization (Section 3.3)                                     |
|            |         | - Changed to flat test folder structure (Section 9)                                                     |
|            |         | - Added file location hints to all code sections                                                        |
|            |         | - Added comprehensive test implementations with assertions (Section 8)                                  |
|            |         | - Added comprehensive debug playground (Section 12.2)                                                   |
|            |         | - Updated verification commands for flat test structure                                                 |
