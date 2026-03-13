"""
Confluence Service - Extracted Content Models

Immutable dataclasses for content extraction results.
These models represent the pure output of extraction operations.

Design Reference: CONTENT_EXTRACTION_REFACTOR_TDD_DESIGN.md - Section 3.2, 3.3

Usage:
    from qm_app.services.confluence_service.models.extracted_content_models import (
        ExtractedUrl,
        ExtractedTable,
        ExtractedPageContent,
        ContentExtractionRequest,
    )

NOTE: ExtractedImage has been moved to qm_app.services.storage.models.ExtractedImage
      as it's primarily used by ImageStorageService.
      Import from: from qm_app.services.storage.models import ExtractedImage
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Dict, TYPE_CHECKING

if TYPE_CHECKING:
    from qm_app.services.storage.models import ExtractedImage


# =============================================================================
# Extracted Content Models
# =============================================================================


@dataclass(frozen=True)
class ExtractedUrl:
    """
    Represents an extracted URL with context.

    Attributes:
        url: The full resolved URL
        text: Link text from the anchor tag
        url_type: Classification: 'external', 'confluence', or 'attachment'
    """

    url: str
    text: str
    url_type: str  # 'external', 'confluence', 'attachment'


@dataclass(frozen=True)
class ExtractedTable:
    """
    Represents an extracted table as compact JSON structure.

    Attributes:
        headers: List of column header strings
        rows: List of row dictionaries (header -> value mappings)
        raw_json: Compact single-line JSON representation of the table
    """

    headers: List[str]
    rows: List[Dict[str, str]]
    raw_json: str


@dataclass(frozen=True)
class ExtractedPageContent:
    """
    Pure extraction results from a Confluence page.

    This model contains ONLY extraction results - no page metadata.
    The parent ConfluencePage is the single source of truth for page identity
    (id, title, space_key, body_storage).

    Design Decision:
        - Follows Composition pattern: ConfluencePage contains ExtractedPageContent
        - No field duplication: page metadata lives only in ConfluencePage
        - Access page info via: page.title, page.id, etc.
        - Access extraction via: page.extracted_content.plain_text, etc.

    Attributes:
        plain_text: HTML stripped to readable text
        images: List of extracted images
        urls: List of extracted and deduplicated URLs
        tables: List of extracted tables
        extraction_timestamp: ISO timestamp of extraction
    """

    plain_text: str
    images: List[ExtractedImage] = field(default_factory=list)
    urls: List[ExtractedUrl] = field(default_factory=list)
    tables: List[ExtractedTable] = field(default_factory=list)
    extraction_timestamp: str = ""


# =============================================================================
# Request Models
# =============================================================================


@dataclass(frozen=True)
class ContentExtractionRequest:
    """
    Request parameters for content extraction.

    Per design guideline: >3 params = dataclass.

    Attributes:
        page_id: Confluence page ID to extract content from
        extract_plain_text: Whether to extract plain text from HTML
        extract_images: Whether to extract image URLs and convert to base64
        extract_urls: Whether to extract mentioned URLs
        extract_tables: Whether to extract tables
        use_cache: Whether to use caching
    """

    page_id: str
    extract_plain_text: bool = True
    extract_images: bool = True
    extract_urls: bool = True
    extract_tables: bool = True
    use_cache: bool = True


@dataclass(frozen=True)
class ContentExtractionOptions:
    """
    Options for content extraction in get_page_by_id_async.

    This allows fine-grained control over what content to extract
    when calling get_page_by_id_async with extract_content=True.

    Design Reference: GET_PAGE_BY_ID_REFACTOR_TDD_PLAN.md - Section 3.2

    Attributes:
        extract_plain_text: Extract plain text from HTML (default: True)
        extract_images: Extract image URLs and convert to base64 (default: True)
        extract_urls: Extract mentioned URLs (default: True)
        extract_tables: Extract tables as JSON (default: True)
        use_cache: Use cached extraction results (default: True)

    Example:
        # Only extract plain text and tables (skip images and URLs)
        options = ContentExtractionOptions(
            extract_plain_text=True,
            extract_images=False,
            extract_urls=False,
            extract_tables=True,
        )
        page = await service.get_page_by_id_async(
            "123456",
            extract_content=True,
            extraction_options=options,
        )
    """

    extract_plain_text: bool = True
    extract_images: bool = True
    extract_urls: bool = True
    extract_tables: bool = True
    use_cache: bool = True

    def to_extraction_request(self, page_id: str) -> 'ContentExtractionRequest':
        """
        Convert to ContentExtractionRequest for extract_content_async.

        Args:
            page_id: The page ID to extract content from

        Returns:
            ContentExtractionRequest with matching options
        """
        return ContentExtractionRequest(
            page_id=page_id,
            extract_plain_text=self.extract_plain_text,
            extract_images=self.extract_images,
            extract_urls=self.extract_urls,
            extract_tables=self.extract_tables,
            use_cache=self.use_cache,
        )
