"""
Content Gathering Orchestrator.

Orchestrates iterative content gathering from multiple sources (Jira, GitHub, Confluence).
Implements Scatter-Gather pattern with parallel fetching, immediate disk persistence,
link discovery, and deduplication.

Design Reference: 2_3_CONTENT_GATHERING_ORCHESTRATOR_TDD_DESIGN.md - Section 5.3
"""

import asyncio
import time
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from qm_app.services.qa_service.qa_plan_service.config.content_gathering_config import (
    ContentGatheringConfig,
)
from qm_app.services.qa_service.qa_plan_service.models.content_gathering_models import (
    BatchFetchResult,
    ContentGatheringResult,
    FetchResult,
    GatheringStats,
    MaterialURLs,
    RawMaterialEntry,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.helpers.content_gathering_helpers import (
    build_design_manifest,
    build_raw_material_entry,
    extract_high_signal_urls,
    extract_pr_urls_from_jira_result,
    extract_urls_from_confluence_result,
    filter_unvisited_urls,
    format_confluence_content_as_structured,
    format_github_content_as_markdown,
    format_jira_content_as_markdown,
    render_manifest_as_markdown,
)
from qm_app.services.qa_service.qa_plan_service.storage.artifact_storage_service import (
    ArtifactStorageService,
)
from qm_app.services.qa_service.qa_plan_service.storage.local_file_storage import LocalFileStorageService
from qm_app.utils.logger import app_logger as logger

if TYPE_CHECKING:
    from qm_app.services.confluence_service.tools.models import ConfluenceBatchContentResult
    from qm_app.services.github_service.tools.models import BatchPRResult
    from qm_app.services.jira_service.tools.models import BatchJiraContentResult


# =============================================================================
# I/O Functions (Side Effects)
# =============================================================================


async def save_batch_content(
    storage: ArtifactStorageService,
    session_id: str,
    batch_number: int,
    material_type: str,
    content: str,
) -> str:
    """
    Save batch content to artifact storage.

    Side effect: Writes to disk.

    Args:
        storage: Artifact storage service
        session_id: Session identifier
        batch_number: Current batch number
        material_type: Type of material (jira, github, confluence)
        content: Markdown content

    Returns:
        Path to saved file
    """
    # Use "design" document type for raw materials
    # The filename pattern: batch_{N}_{type}.md
    filename = f"batch_{batch_number:02d}_{material_type}"

    # Save as design artifact (raw materials)
    path = await storage.save_artifact(
        session_id=session_id,
        stage="gathering",
        document_type="design",
        content=content,
        metadata={
            "batch_number": batch_number,
            "material_type": material_type,
            "filename": filename,
        },
    )

    return path


async def save_design_manifest(
    storage: ArtifactStorageService,
    session_id: str,
    manifest_content: str,
) -> str:
    """
    Save design manifest to storage.

    Side effect: Writes design.md to disk.
    """
    path = await storage.save_artifact(
        session_id=session_id,
        stage="gathering",
        document_type="design",
        content=manifest_content,
        metadata={
            "is_manifest": True,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "filename": "design",
        },
    )

    return path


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
    - If len(markdown_chunks) > 1: saves each chunk with index (e.g., 00_github_pr_001.md)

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
        path = await storage.save_artifact(
            session_id=session_id,
            stage="gathering",
            document_type="design",
            content=markdown_chunks[0],
            metadata={
                "batch_number": batch_number,
                "material_type": "github_pr",
                "filename": f"batch_{batch_number:02d}_github_pr",
            },
        )
        saved_paths.append(path)
    else:
        # Multiple chunks: save each with index
        for chunk_idx, chunk_content in enumerate(markdown_chunks, start=1):
            path = await storage.save_artifact(
                session_id=session_id,
                stage="gathering",
                document_type="design",
                content=chunk_content,
                metadata={
                    "batch_number": batch_number,
                    "material_type": "github_pr",
                    "chunk_index": chunk_idx,
                    "filename": f"batch_{batch_number:02d}_github_pr_{chunk_idx:03d}",
                },
            )
            saved_paths.append(path)

    return saved_paths


async def save_confluence_batch_chunks(
    storage: ArtifactStorageService,
    session_id: str,
    batch_number: int,
    formatted_contents: list,  # list[ConfluenceFormattedContent]
) -> list[str]:
    """
    Save Confluence content chunks to artifact storage.

    Chunk-aware saving that handles:
    - Non-chunked pages: Single .md file per page
    - Chunked pages: Multiple .md files per page (one per chunk)
    - Tables: Separate .json file for structured table data
    - Images: Separate .json file for image storage info

    File naming convention:
    - {batch}_{page_id}.md                    - Single page content
    - {batch}_{page_id}_chunk_{idx}.md        - Chunked page content
    - {batch}_{page_id}_tables.json           - Tables JSON (if tables present)
    - {batch}_{page_id}_images.json           - Images JSON (storage info)

    Side effect: Writes to disk.

    Args:
        storage: Artifact storage service
        session_id: Session identifier
        batch_number: Current batch number
        formatted_contents: List of ConfluenceFormattedContent from format_confluence_content_as_structured

    Returns:
        List of paths to saved files (both .md and .json)
    """
    import json

    from qm_app.services.qa_service.qa_plan_service.orchestration.helpers.content_gathering_helpers import (
        render_confluence_formatted_as_markdown,
    )

    if not formatted_contents:
        return []

    saved_paths: list[str] = []

    # Group by page_id to handle chunked pages correctly
    pages_chunks: dict[str, list] = {}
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
                filename = f"batch_{batch_number:02d}_{page_id}_chunk_{chunk_idx:03d}"
            else:
                filename = f"batch_{batch_number:02d}_{page_id}"

            # Render as markdown and save
            markdown_content = render_confluence_formatted_as_markdown(chunk)
            path = await storage.save_artifact(
                session_id=session_id,
                stage="gathering",
                document_type="design",
                content=markdown_content,
                metadata={
                    "batch_number": batch_number,
                    "material_type": "confluence_url",
                    "page_id": page_id,
                    "chunk_index": chunk.chunk_index,
                    "filename": filename,
                },
            )
            saved_paths.append(path)

        # Save tables JSON if present (only once per page, not per chunk)
        first_chunk = chunks_sorted[0]
        if first_chunk.tables_json and first_chunk.tables_json != "[]":
            tables_filename = f"batch_{batch_number:02d}_{page_id}_tables"
            tables_path = await storage.save_artifact(
                session_id=session_id,
                stage="gathering",
                document_type="data",
                content=first_chunk.tables_json,
                metadata={
                    "batch_number": batch_number,
                    "material_type": "confluence_table",
                    "page_id": page_id,
                    "filename": tables_filename,
                },
            )
            saved_paths.append(tables_path)

        # Save images JSON if present (only once per page)
        if first_chunk.images:
            images_data = list(first_chunk.images)  # Convert tuple to list for JSON
            images_filename = f"batch_{batch_number:02d}_{page_id}_images"
            images_path = await storage.save_artifact(
                session_id=session_id,
                stage="gathering",
                document_type="data",
                content=json.dumps(images_data, indent=2, ensure_ascii=False),
                metadata={
                    "batch_number": batch_number,
                    "material_type": "confluence_image",
                    "page_id": page_id,
                    "filename": images_filename,
                },
            )
            saved_paths.append(images_path)

    return saved_paths


# =============================================================================
# Orchestrator Class
# =============================================================================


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
        storage: LocalFileStorageService,
        config: ContentGatheringConfig,
    ) -> None:
        """Initialize orchestrator with dependencies."""
        self._storage = storage
        self._config = config
        self._visited_urls: set[str] = set()
        self._errors: list[str] = []
        self._entries: list[RawMaterialEntry] = []
        self._total_content_bytes: int = 0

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
        start_time = time.time()

        logger.info(
            "Starting content gathering",
            extra={
                "session_id": session_id,
                "jira_count": len(materials.jira_urls),
                "github_count": len(materials.github_urls),
                "confluence_count": len(materials.confluence_urls),
            },
        )

        # Reset state for this gathering session
        self._visited_urls.clear()
        self._errors.clear()
        self._entries.clear()
        self._total_content_bytes = 0

        try:
            # Handle empty input
            if materials.is_empty:
                return self._build_empty_result(session_id, start_time)

            # Execute batch 0: User-provided URLs
            batch_0_result = await self._execute_batch(
                batch_number=0,
                jira_urls=materials.jira_urls,
                github_urls=materials.github_urls,
                confluence_urls=materials.confluence_urls,
                session_id=session_id,
            )

            # Iterative expansion for remaining batches
            discovered_urls = list(batch_0_result.discovered_urls)
            batches_executed = 1

            for depth in range(1, self._config.max_depth + 1):
                # Check if we've exhausted URLs to expand
                if not discovered_urls:
                    break

                # Check total URL limit
                if len(self._visited_urls) >= self._config.max_total_urls:
                    logger.info(
                        f"Reached max_total_urls limit ({self._config.max_total_urls}), stopping expansion"
                    )
                    break

                # Filter to high-signal URLs only
                high_signal_urls = extract_high_signal_urls(
                    discovered_urls,
                    self._config.high_signal_types,
                )

                # Filter out already visited URLs
                new_urls = filter_unvisited_urls(
                    high_signal_urls,
                    frozenset(self._visited_urls),
                )

                # Limit per batch
                new_urls = new_urls[: self._config.max_urls_per_batch]

                if not new_urls:
                    break

                # Categorize for next batch
                from qm_app.services.qa_service.qa_plan_service.orchestration.helpers.content_gathering_helpers import (
                    categorize_urls,
                )

                categorized = categorize_urls(new_urls)

                # Execute expansion batch
                batch_result = await self._execute_batch(
                    batch_number=depth,
                    jira_urls=categorized.get("jira_url", []),
                    github_urls=categorized.get("github_pr", []),
                    confluence_urls=categorized.get("confluence_url", []),
                    session_id=session_id,
                )

                discovered_urls = list(batch_result.discovered_urls)
                batches_executed += 1

            # Build and save manifest
            duration = time.time() - start_time
            stats = GatheringStats(
                total_urls_processed=len(self._visited_urls),
                successful_fetches=sum(1 for e in self._entries if e.content_size_bytes > 0),
                failed_fetches=len(self._errors),
                batches_executed=batches_executed,
                total_content_bytes=self._total_content_bytes,
                duration_seconds=duration,
            )

            manifest = build_design_manifest(
                session_id=session_id,
                entries=self._entries,
                stats=stats,
                errors=self._errors,
            )

            # Render and save manifest
            manifest_content = render_manifest_as_markdown(manifest)
            manifest_path = await save_design_manifest(
                self._storage,
                session_id,
                manifest_content,
            )

            logger.info(
                "Content gathering complete",
                extra={
                    "session_id": session_id,
                    "batches_executed": batches_executed,
                    "total_urls": len(self._visited_urls),
                    "success_rate": stats.success_rate,
                    "duration_seconds": duration,
                },
            )

            return ContentGatheringResult.create_success(
                session_id=session_id,
                manifest=manifest,
                design_artifact_path=manifest_path,
            )

        except Exception as e:
            logger.error(f"Content gathering failed: {e}")
            return ContentGatheringResult.create_failure(
                session_id=session_id,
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
        results: list[FetchResult] = []
        discovered_urls: list[str] = []

        # Mark URLs as visited
        all_urls = jira_urls + github_urls + confluence_urls
        for url in all_urls:
            self._visited_urls.add(url)

        # Parallel fetch from all sources
        tasks = []

        if jira_urls:
            tasks.append(
                self._fetch_and_save_jira(jira_urls, batch_number, session_id)
            )

        if github_urls:
            tasks.append(
                self._fetch_and_save_github(github_urls, batch_number, session_id)
            )

        if confluence_urls:
            tasks.append(
                self._fetch_and_save_confluence(
                    confluence_urls, batch_number, session_id
                )
            )

        if tasks:
            # Execute all fetches in parallel
            batch_results = await asyncio.gather(*tasks, return_exceptions=True)

            for result in batch_results:
                if isinstance(result, Exception):
                    self._errors.append(str(result))
                    continue

                if isinstance(result, tuple):
                    fetch_results, urls = result
                    results.extend(fetch_results)
                    discovered_urls.extend(urls)

        return BatchFetchResult.from_results(batch_number, results)

    async def _fetch_and_save_jira(
        self,
        urls: list[str],
        batch_number: int,
        session_id: str,
    ) -> tuple[list[FetchResult], list[str]]:
        """Fetch Jira content, save to storage, and return discovered URLs."""
        results: list[FetchResult] = []
        discovered_urls: list[str] = []

        try:
            jira_result = await self._fetch_jira_batch(urls)

            # Format and save
            markdown_content = format_jira_content_as_markdown(jira_result, batch_number)
            file_path = await save_batch_content(
                self._storage,
                session_id,
                batch_number,
                "jira",
                markdown_content,
            )

            # Track content size
            content_bytes = len(markdown_content.encode("utf-8"))
            self._total_content_bytes += content_bytes

            # Build entry
            entry = build_raw_material_entry(
                file_path=file_path,
                material_type="jira_url",
                batch_number=batch_number,
                source_urls=urls,
                content=markdown_content,
                fetched_at=datetime.now(timezone.utc).isoformat(),
            )
            self._entries.append(entry)

            # Create fetch results
            for item in jira_result.items:
                if item.success:
                    results.append(
                        FetchResult.create_success(
                            url=item.issue_link or item.issue_key,
                            material_type="jira_url",
                            content=item.description or "",
                            discovered_urls=item.pr_urls,
                        )
                    )
                else:
                    results.append(
                        FetchResult.create_failure(
                            url=item.issue_key,
                            material_type="jira_url",
                            error_message=item.error_message or "Unknown error",
                        )
                    )

            # Extract discovered PR URLs
            if self._config.discover_prs_from_jira:
                discovered_urls = extract_pr_urls_from_jira_result(jira_result)

        except Exception as e:
            self._errors.append(f"Jira batch {batch_number} failed: {e}")
            for url in urls:
                results.append(
                    FetchResult.create_failure(
                        url=url,
                        material_type="jira_url",
                        error_message=str(e),
                    )
                )

        return results, discovered_urls

    async def _fetch_and_save_github(
        self,
        urls: list[str],
        batch_number: int,
        session_id: str,
    ) -> tuple[list[FetchResult], list[str]]:
        """Fetch GitHub PR content, save to storage with chunk awareness."""
        results: list[FetchResult] = []
        discovered_urls: list[str] = []

        try:
            github_result = await self._fetch_github_batch(urls)

            # Format as chunks (now returns list[str])
            markdown_chunks = format_github_content_as_markdown(
                github_result, batch_number
            )

            # Save chunks (returns list of file paths)
            saved_paths = await save_github_batch_chunks(
                self._storage,
                session_id,
                batch_number,
                markdown_chunks,
            )

            # Create entries for each saved chunk
            if saved_paths:
                source_urls = [p.pr_url for p in github_result.items if p.success][:5]
                fetched_at = datetime.now(timezone.utc).isoformat()

                for idx, path in enumerate(saved_paths):
                    # Get chunk content for size calculation
                    chunk_content = markdown_chunks[idx] if idx < len(markdown_chunks) else ""
                    content_bytes = len(chunk_content.encode("utf-8"))
                    self._total_content_bytes += content_bytes

                    entry = build_raw_material_entry(
                        file_path=path,
                        material_type="github_pr",
                        batch_number=batch_number,
                        source_urls=source_urls,
                        content=chunk_content,
                        fetched_at=fetched_at,
                    )
                    self._entries.append(entry)

            # Create fetch results
            for item in github_result.items:
                if item.success:
                    results.append(
                        FetchResult.create_success(
                            url=item.pr_url,
                            material_type="github_pr",
                            content=item.body or "",
                        )
                    )
                else:
                    results.append(
                        FetchResult.create_failure(
                            url=item.pr_url,
                            material_type="github_pr",
                            error_message=item.error_message or "Unknown error",
                        )
                    )

        except Exception as e:
            self._errors.append(f"GitHub batch {batch_number} failed: {e}")
            for url in urls:
                results.append(
                    FetchResult.create_failure(
                        url=url,
                        material_type="github_pr",
                        error_message=str(e),
                    )
                )

        return results, discovered_urls

    async def _fetch_and_save_confluence(
        self,
        urls: list[str],
        batch_number: int,
        session_id: str,
    ) -> tuple[list[FetchResult], list[str]]:
        """Fetch Confluence content, save to storage with chunk awareness, and return discovered URLs."""
        results: list[FetchResult] = []
        discovered_urls: list[str] = []

        try:
            confluence_result = await self._fetch_confluence_batch(urls)

            # Format as structured content (chunk-aware)

            formatted_contents = format_confluence_content_as_structured(
                confluence_result, batch_number
            )

            # Save chunks and auxiliary files (tables, images)
            saved_paths = await save_confluence_batch_chunks(
                self._storage,
                session_id,
                batch_number,
                formatted_contents,
            )

            # Create entries for saved files
            if saved_paths:
                source_urls_list = [r.page_url for r in confluence_result.results if r.success and r.page_url][:5]
                fetched_at = datetime.now(timezone.utc).isoformat()

                # Track content size from formatted contents
                for formatted in formatted_contents:
                    if formatted.success:
                        content_bytes = len(formatted.text_content.encode("utf-8"))
                        self._total_content_bytes += content_bytes

                # Build entries for each saved path
                for path in saved_paths:
                    # Determine material type based on path
                    if "_tables" in path:
                        material_type = "confluence_url"  # Keep as confluence_url for consistency
                    elif "_images" in path:
                        material_type = "confluence_url"
                    else:
                        material_type = "confluence_url"

                    entry = build_raw_material_entry(
                        file_path=path,
                        material_type=material_type,
                        batch_number=batch_number,
                        source_urls=source_urls_list,
                        content="",  # Content already saved, size tracked above
                        fetched_at=fetched_at,
                    )
                    self._entries.append(entry)

            # Create fetch results
            for result in confluence_result.results:
                if result.success:
                    fetch_result = FetchResult.create_success(
                        url=result.page_url or result.page_id,
                        material_type="confluence_url",
                        content=result.plain_text or "",
                    )
                    results.append(fetch_result)
                else:
                    results.append(
                        FetchResult.create_failure(
                            url=result.page_id,
                            material_type="confluence_url",
                            error_message=result.error_message or "Unknown error",
                        )
                    )

            # Extract discovered URLs
            if self._config.discover_urls_from_confluence:
                discovered_urls = extract_urls_from_confluence_result(confluence_result)

        except Exception as e:
            self._errors.append(f"Confluence batch {batch_number} failed: {e}")
            for url in urls:
                results.append(
                    FetchResult.create_failure(
                        url=url,
                        material_type="confluence_url",
                        error_message=str(e),
                    )
                )

        return results, discovered_urls

    async def _fetch_jira_batch(
        self,
        urls: list[str],
    ) -> "BatchJiraContentResult":
        """Fetch Jira content with resilience."""
        from qm_app.services.jira_service.tools.content_extract_tool import (
            batch_extract_jira_content,
        )
        from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
            extract_metadata,
        )

        # Extract issue keys from URLs
        issue_keys: list[str] = []
        for url in urls:
            metadata = extract_metadata(url, "jira_url")
            if "issue_key" in metadata:
                issue_keys.append(metadata["issue_key"])

        return await batch_extract_jira_content(issue_keys=issue_keys)

    async def _fetch_github_batch(
        self,
        urls: list[str],
    ) -> "BatchPRResult":
        """Fetch GitHub PRs with resilience."""
        from qm_app.services.github_service.tools.fetch_prs_tool import (
            fetch_multiple_prs,
        )

        return await fetch_multiple_prs(pr_urls=urls)

    async def _fetch_confluence_batch(
        self,
        urls: list[str],
    ) -> "ConfluenceBatchContentResult":
        """Fetch Confluence pages with resilience."""
        from qm_app.services.confluence_service.tools.fetch_content_tool import (
            fetch_confluence_contents_batch,
        )

        return await fetch_confluence_contents_batch(page_identifiers=urls)

    def _build_empty_result(
        self,
        session_id: str,
        start_time: float,
    ) -> ContentGatheringResult:
        """Build result for empty input."""
        duration = time.time() - start_time
        stats = GatheringStats(
            total_urls_processed=0,
            successful_fetches=0,
            failed_fetches=0,
            batches_executed=0,
            total_content_bytes=0,
            duration_seconds=duration,
        )

        manifest = build_design_manifest(
            session_id=session_id,
            entries=[],
            stats=stats,
            errors=[],
        )

        return ContentGatheringResult.create_success(
            session_id=session_id,
            manifest=manifest,
            design_artifact_path="",
        )


# =============================================================================
# Exports
# =============================================================================

__all__ = [
    "ContentGatheringOrchestrator",
    "save_batch_content",
    "save_design_manifest",
    "save_github_batch_chunks",
    "save_confluence_batch_chunks",
]
