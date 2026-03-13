"""
Content Gathering Models.

Pydantic and dataclass models for the Content Gathering Orchestrator.
Used for input/output data structures in the scatter-gather workflow.

Design Reference: 2_3_CONTENT_GATHERING_ORCHESTRATOR_TDD_DESIGN.md - Section 3
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field


# =============================================================================
# Type Aliases
# =============================================================================

# Reuse from url_validation_service.py
MaterialType = Literal[
    "confluence_url",
    "jira_url",
    "github_pr",
    "figma_url",
    "external_url",
]


# =============================================================================
# Input Models (Pydantic - touches external APIs)
# =============================================================================


class MaterialURLs(BaseModel):
    """Categorized URLs from user input."""

    jira_urls: list[str] = Field(default_factory=list)
    github_urls: list[str] = Field(default_factory=list)
    confluence_urls: list[str] = Field(default_factory=list)
    figma_urls: list[str] = Field(default_factory=list)  # Deferred
    external_urls: list[str] = Field(default_factory=list)  # Deferred
    research_topics: list[str] = Field(default_factory=list)  # Deferred

    @property
    def total_urls(self) -> int:
        """Total number of URLs across all categories."""
        return (
            len(self.jira_urls)
            + len(self.github_urls)
            + len(self.confluence_urls)
            + len(self.figma_urls)
            + len(self.external_urls)
        )

    @property
    def is_empty(self) -> bool:
        """Check if no URLs are provided."""
        return self.total_urls == 0


class FetchTarget(BaseModel):
    """Single URL to fetch with metadata."""

    url: str
    material_type: MaterialType
    source_batch: int = 0  # Which batch discovered this URL
    source_url: str | None = None  # URL that referenced this (for tracing)


# =============================================================================
# Fetch Result Models (Frozen Dataclasses - internal use)
# =============================================================================


@dataclass(frozen=True)
class FetchResult:
    """Result of fetching a single URL."""

    url: str
    material_type: MaterialType
    success: bool
    content: str  # Markdown content
    error_message: str | None = None
    discovered_urls: tuple[str, ...] = ()  # URLs found in content
    fetched_at: str = ""  # ISO timestamp

    @classmethod
    def create_success(
        cls,
        url: str,
        material_type: MaterialType,
        content: str,
        discovered_urls: list[str] | None = None,
    ) -> "FetchResult":
        """Factory for successful fetch result."""
        return cls(
            url=url,
            material_type=material_type,
            success=True,
            content=content,
            discovered_urls=tuple(discovered_urls or []),
            fetched_at=datetime.now(timezone.utc).isoformat(),
        )

    @classmethod
    def create_failure(
        cls,
        url: str,
        material_type: MaterialType,
        error_message: str,
    ) -> "FetchResult":
        """Factory for failed fetch result."""
        return cls(
            url=url,
            material_type=material_type,
            success=False,
            content="",
            error_message=error_message,
            fetched_at=datetime.now(timezone.utc).isoformat(),
        )


@dataclass(frozen=True)
class BatchFetchResult:
    """Result of a batch fetch operation."""

    batch_number: int
    results: tuple[FetchResult, ...]
    total_requested: int
    successful_count: int
    failed_count: int
    discovered_urls: tuple[str, ...]  # All URLs found across results

    @classmethod
    def from_results(
        cls,
        batch_number: int,
        results: list[FetchResult],
    ) -> "BatchFetchResult":
        """Factory to build from list of results."""
        successful_count = sum(1 for r in results if r.success)
        failed_count = len(results) - successful_count

        # Collect all discovered URLs
        all_discovered: list[str] = []
        for result in results:
            all_discovered.extend(result.discovered_urls)

        # Deduplicate while preserving order
        seen: set[str] = set()
        unique_discovered: list[str] = []
        for url in all_discovered:
            if url not in seen:
                seen.add(url)
                unique_discovered.append(url)

        return cls(
            batch_number=batch_number,
            results=tuple(results),
            total_requested=len(results),
            successful_count=successful_count,
            failed_count=failed_count,
            discovered_urls=tuple(unique_discovered),
        )


@dataclass(frozen=True)
class GatheringStats:
    """Statistics for the gathering process."""

    total_urls_processed: int
    successful_fetches: int
    failed_fetches: int
    batches_executed: int
    total_content_bytes: int
    duration_seconds: float

    @property
    def success_rate(self) -> float:
        """Calculate success rate as a percentage."""
        if self.total_urls_processed == 0:
            return 0.0
        return (self.successful_fetches / self.total_urls_processed) * 100


# =============================================================================
# Formatted Content Models (Chunk-aware)
# =============================================================================


@dataclass(frozen=True)
class ConfluenceFormattedContent:
    """
    Formatted Confluence content ready for storage.

    Separates content types for proper handling:
    - text_content: Main text/markdown content (for LLM consumption)
    - tables_json: Extracted tables as JSON (structured data)
    - images: Image metadata extracted (for OpenAI Agent SDK multimodal)

    This separation enables:
    1. Text content saved as .md files
    2. Tables saved as .json for structured processing
    3. Images passed separately to multimodal LLMs

    Design Reference: 2_3_CONTENT_GATHERING_ORCHESTRATOR_TDD_DESIGN.md - Section 5.1
    """

    page_id: str
    page_title: str
    page_url: str
    space_key: str
    chunk_index: int | None  # None if not chunked
    total_chunks: int | None  # None if not chunked
    text_content: str  # Plain text / markdown content
    tables_json: str  # JSON-serialized table data
    images: tuple[dict, ...]  # Extracted images metadata for multimodal LLMs
    extracted_urls: tuple[str, ...]  # Discovered URLs for link traversal
    success: bool
    error_message: str | None = None


# =============================================================================
# Output Models
# =============================================================================


@dataclass(frozen=True)
class RawMaterialEntry:
    """
     Entry in the design manifest for a raw material file.

     Note: This class intentionally does NOT store the full content string.
     Content is written to disk immediately after fetch, and only metadata
     is retained to prevent memory bloat when fetching many large pages.

     Memory Optimization (from Review):
     - For 100 items @ 1MB each, storing content would consume ~100MB+ RAM
     - Content is only needed for disk writing (already done)
     - Manifest summary only needs metadata (path, size, source)
     """

    file_path: str
    material_type: MaterialType
    batch_number: int
    source_urls: tuple[str, ...]
    content_size_bytes: int
    fetched_at: str


@dataclass(frozen=True)
class DesignManifest:
    """Manifest of all gathered design materials."""
    session_id: str
    entries: tuple[RawMaterialEntry, ...]
    stats: GatheringStats
    errors: tuple[str, ...]
    created_at: str

    @property
    def total_entries(self) -> int:
        """Total number of entries in manifest."""
        return len(self.entries)

    @property
    def has_errors(self) -> bool:
        """Check if there were any errors during gathering."""
        return len(self.errors) > 0


class ContentGatheringResult(BaseModel):
    """Final result of content gathering orchestration."""
    session_id: str
    manifest: DesignManifest | None = None  # None if complete failure
    design_artifact_path: str = ""  # Path to design.md
    success: bool
    error_message: str | None = None

    model_config = {"arbitrary_types_allowed": True}

    @classmethod
    def create_success(
        cls,
        session_id: str,
        manifest: DesignManifest,
        design_artifact_path: str,
    ) -> "ContentGatheringResult":
        """Factory for successful result."""
        return cls(
            session_id=session_id,
            manifest=manifest,
            design_artifact_path=design_artifact_path,
            success=True,
        )

    @classmethod
    def create_failure(
        cls,
        session_id: str,
        error_message: str,
    ) -> "ContentGatheringResult":
        """Factory for failed result."""
        return cls(
            session_id=session_id,
            success=False,
            error_message=error_message,
        )


# =============================================================================
# Exports
# =============================================================================

__all__ = [
    # Type aliases
    "MaterialType",
    # Input models
    "MaterialURLs",
    "FetchTarget",
    # Fetch result models
    "FetchResult",
    "BatchFetchResult",
    "GatheringStats",
    # Formatted content models
    "ConfluenceFormattedContent",
    # Output models
    "RawMaterialEntry",
    "DesignManifest",
    "ContentGatheringResult",
]
