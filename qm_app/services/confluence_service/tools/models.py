"""
Confluence Tools - Pydantic Output Models.

Models for tool input/output that interface with the OpenAI Agent SDK.
These models provide structured responses with error handling support.

Design Reference: CONFLUENCE_CONTENT_TOOL_TDD_PLAN.md - Section 5
"""

from typing import List, Optional
from datetime import datetime, timezone

from pydantic import BaseModel, Field


class ConfluenceImageInfo(BaseModel):
    """
    Image extracted from Confluence page content.

    Contains essential image data for LLM vision processing.
    Matches ExtractedImage model structure with full storage info.
    """
    source_url: str
    filename: Optional[str] = None
    alt_text: Optional[str] = None
    content_type: Optional[str] = None

    # Storage fields (populated after MinIO storage)
    minio_url: Optional[str] = None
    base64_data_uri: Optional[str] = None
    object_key: Optional[str] = None
    stored_at: Optional[str] = None
    expires_at: Optional[str] = None

    # Size and status tracking
    size_bytes: Optional[int] = None
    skip_reason: Optional[str] = None  # None if success, reason if failed/skipped

    model_config = {"extra": "ignore"}


class ConfluenceUrlInfo(BaseModel):
    """URL extracted from Confluence page content."""
    url: str
    text: str
    url_type: str  # 'external', 'confluence', 'attachment'


class ConfluenceTableInfo(BaseModel):
    """Table extracted from Confluence page."""
    headers: List[str] = Field(default_factory=list)
    row_count: int = 0
    raw_json: str = ""


class ConfluenceContentChunk(BaseModel):
    """
    A single chunk of Confluence page content.

    Used when page content is too large for a single response.
    """
    chunk_index: int
    total_chunks: int
    content: str
    token_count: int = 0


class ConfluenceContentResult(BaseModel):
    """
    Result from fetch_confluence_content_tool.

    Contains extracted content optimized for LLM consumption.
    Large pages are automatically chunked.
    """
    # Page identification
    page_id: str
    page_title: Optional[str] = None
    page_url: Optional[str] = None
    space_key: Optional[str] = None

    # Content (for single chunk or small pages)
    plain_text: str = ""
    tables: List[ConfluenceTableInfo] = Field(default_factory=list)
    urls: List[ConfluenceUrlInfo] = Field(default_factory=list)
    images: List[ConfluenceImageInfo] = Field(default_factory=list)

    # Chunking info (for large pages)
    is_chunked: bool = False
    chunks: List[ConfluenceContentChunk] = Field(default_factory=list)
    total_tokens: int = 0

    # Metadata
    extraction_timestamp: str = ""
    char_count: int = 0
    table_count: int = 0
    url_count: int = 0
    image_count: int = 0

    # Error handling
    success: bool = True
    error_message: Optional[str] = None

    model_config = {"extra": "ignore"}

    @classmethod
    def create_error_result(
        cls,
        page_id: str,
        error_message: str,
    ) -> "ConfluenceContentResult":
        """Factory method to create an error result."""
        return cls(
            page_id=page_id,
            success=False,
            error_message=error_message,
            extraction_timestamp=datetime.now(timezone.utc).isoformat(),
        )


class ConfluenceBatchContentResult(BaseModel):
    """
    Result from fetch_confluence_contents_batch_tool.

    Contains results for multiple pages in a single response.
    """
    # Summary
    total_requested: int
    successful: int
    failed: int

    # Results
    results: List[ConfluenceContentResult] = Field(default_factory=list)

    # Aggregated stats
    total_tokens: int = 0
    total_chars: int = 0

    # Error handling
    success: bool = True
    error_message: Optional[str] = None

    model_config = {"extra": "ignore"}

    @classmethod
    def create_error_result(
        cls,
        total_requested: int,
        error_message: str,
    ) -> "ConfluenceBatchContentResult":
        """Factory method to create an error result."""
        return cls(
            total_requested=total_requested,
            successful=0,
            failed=total_requested,
            success=False,
            error_message=error_message,
        )
