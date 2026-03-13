"""
Confluence Content Service Data Models

Data models for enriched Confluence content with analysis results.
"""

from dataclasses import dataclass
from typing import Optional, List, Dict, Any, TYPE_CHECKING
from pydantic import BaseModel, Field

# Avoid circular import - ConfluencePage is only used for type hints
if TYPE_CHECKING:
    from qm_app.services.confluence_service.models.confluence_page_model import (
        ConfluencePage,
    )


# ============================================================================
# Data Models
# ============================================================================

@dataclass
class ImageAnalysis:
    """Analysis result for a single image."""
    url: str
    description: str
    analysis_metadata: Dict[str, Any]  # Model info, tokens, etc.


@dataclass
class ContentAnalysis:
    """LLM analysis result for page content."""
    summary: str
    key_points: List[str]
    analysis_metadata: Dict[str, Any]


@dataclass
class EnrichedConfluenceContent:
    """
    Enriched Confluence page content with LLM analysis.

    Design Decision: Composition over Duplication
        - References the source ConfluencePage instead of duplicating its fields
        - Single source of truth: access page.id, page.title, page.space_key, etc.
        - This model focuses only on LLM analysis results

    Attributes:
        page: Source ConfluencePage (single source of truth for metadata)
        text_content: Content with images replaced by descriptions
        images: Image analysis results from LLM
        content_analysis: LLM content analysis (summary, key points)
        processing_timestamp: ISO timestamp of when analysis was performed
        cache_hit: Whether result was retrieved from cache

    Example:
        enriched = EnrichedConfluenceContent(
            page=confluence_page,
            text_content="Processed text...",
            images=[ImageAnalysis(...)],
            content_analysis=ContentAnalysis(...),
            processing_timestamp="2026-01-23T08:00:00Z",
            cache_hit=False,
        )
        # Access page metadata via page reference
        print(enriched.page.title)
        print(enriched.page.space_key)
        print(enriched.page.body_storage)  # Original HTML
    """
    # Single source of truth for page metadata
    page: 'ConfluencePage'

    # Processed content
    text_content: str  # Content with images replaced by descriptions

    # Analysis results
    images: List[ImageAnalysis]  # Image analysis results
    content_analysis: Optional[ContentAnalysis]  # LLM content analysis

    # Processing metadata
    processing_timestamp: str
    cache_hit: bool

    # Convenience properties for backward compatibility
    @property
    def id(self) -> str:
        """Page ID (delegates to page)."""
        return self.page.id

    @property
    def title(self) -> str:
        """Page title (delegates to page)."""
        return self.page.title

    @property
    def space_key(self) -> str:
        """Space key (delegates to page)."""
        return self.page.space_key

    @property
    def version(self) -> Optional[int]:
        """Version number (delegates to page)."""
        return self.page.version_number

    @property
    def url(self) -> Optional[str]:
        """Web UI URL (delegates to page)."""
        return self.page.web_ui_url

    @property
    def parent_id(self) -> Optional[str]:
        """Parent page ID (delegates to page)."""
        return self.page.parent_id

    @property
    def original_content(self) -> Optional[str]:
        """Original HTML content (delegates to page.body_storage)."""
        return self.page.body_storage


# ============================================================================
# Pydantic Models for LLM Output Parsing
# ============================================================================

class ContentAnalysisOutput(BaseModel):
    """Pydantic model for content analysis output."""
    summary: str = Field(description="Brief summary of the content")
    key_points: List[str] = Field(description="Key points from the content")
    topics: List[str] = Field(description="Main topics covered")
