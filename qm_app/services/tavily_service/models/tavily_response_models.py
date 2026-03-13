"""
Tavily Service - Response Models

Pydantic models for all API responses.
These are designed for LLM/Agent compatibility and serialization.

Design Rule:
- All response models must be Pydantic BaseModel
- Use Optional for fields that may be absent
- Provide sensible defaults with Field()
"""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


# =============================================================================
# Search Response Models
# =============================================================================


class SearchResultImage(BaseModel):
    """Image result from search."""

    url: str
    description: Optional[str] = None


class SearchResult(BaseModel):
    """Individual search result."""

    title: str
    url: str
    content: str = ""
    raw_content: Optional[str] = None
    score: float = 0.0
    published_date: Optional[str] = None
    favicon: Optional[str] = None


class SearchUsage(BaseModel):
    """API credit usage information."""

    credits: int = 0


class SearchResponse(BaseModel):
    """
    Response from Tavily Search API.

    Optimized for LLM agent consumption with relevant metadata.
    """

    query: str
    answer: Optional[str] = None
    results: List[SearchResult] = Field(default_factory=list)
    images: List[SearchResultImage] = Field(default_factory=list)
    response_time: float = 0.0
    request_id: Optional[str] = None
    usage: Optional[SearchUsage] = None

    @property
    def result_count(self) -> int:
        """Number of results returned."""
        return len(self.results)

    def get_top_urls(self, n: int = 5) -> List[str]:
        """Get top N URLs from results."""
        return [r.url for r in self.results[:n]]

    def get_combined_content(self, max_length: int = 10000) -> str:
        """Combine all result content into a single string."""
        combined = []
        total_length = 0
        for result in self.results:
            content = result.content or result.raw_content or ""
            if total_length + len(content) > max_length:
                break
            combined.append(f"## {result.title}\n\n{content}")
            total_length += len(content)
        return "\n\n---\n\n".join(combined)


# =============================================================================
# Extract Response Models
# =============================================================================


class ExtractResult(BaseModel):
    """Individual extraction result."""

    url: str
    raw_content: str = ""
    images: List[str] = Field(default_factory=list)
    favicon: Optional[str] = None


class ExtractFailedResult(BaseModel):
    """Failed extraction result."""

    url: str
    error: str


class ExtractResponse(BaseModel):
    """
    Response from Tavily Extract API.

    Contains extracted content from URLs.
    """

    results: List[ExtractResult] = Field(default_factory=list)
    failed_results: List[ExtractFailedResult] = Field(default_factory=list)
    response_time: float = 0.0
    request_id: Optional[str] = None

    @property
    def success_count(self) -> int:
        """Number of successful extractions."""
        return len(self.results)

    @property
    def failure_count(self) -> int:
        """Number of failed extractions."""
        return len(self.failed_results)

    def get_content_by_url(self, url: str) -> Optional[str]:
        """Get extracted content for a specific URL."""
        for result in self.results:
            if result.url == url:
                return result.raw_content
        return None


# =============================================================================
# Crawl Response Models
# =============================================================================


class CrawlResult(BaseModel):
    """Individual crawl result."""

    url: str
    content: str = ""
    raw_content: str = ""
    title: Optional[str] = None
    score: float = 0.0
    suggestions: List[str] = Field(default_factory=list)
    images: List[str] = Field(default_factory=list)
    favicon: Optional[str] = None
    depth: int = 0


class CrawlResponse(BaseModel):
    """
    Response from Tavily Crawl API.

    Contains crawled pages and metadata.
    """

    base_url: str
    results: List[CrawlResult] = Field(default_factory=list)
    response_time: float = 0.0
    request_id: Optional[str] = None
    total_tokens: Optional[int] = None
    total_cost: Optional[float] = None

    @property
    def page_count(self) -> int:
        """Number of pages crawled."""
        return len(self.results)

    def get_urls(self) -> List[str]:
        """Get all crawled URLs."""
        return [r.url for r in self.results]

    def filter_by_depth(self, max_depth: int) -> List[CrawlResult]:
        """Filter results by maximum depth."""
        return [r for r in self.results if r.depth <= max_depth]


# =============================================================================
# Map Response Models
# =============================================================================


class MapResponse(BaseModel):
    """
    Response from Tavily Map API.

    Contains discovered URLs from website mapping.
    """

    base_url: str
    results: List[str] = Field(default_factory=list)  # List of discovered URLs
    response_time: float = 0.0
    request_id: Optional[str] = None

    @property
    def url_count(self) -> int:
        """Number of URLs discovered."""
        return len(self.results)

    def filter_by_path_pattern(self, pattern: str) -> List[str]:
        """Filter URLs by path pattern (simple substring match)."""
        return [url for url in self.results if pattern in url]


# =============================================================================
# Research Response Models
# =============================================================================


class ResearchSource(BaseModel):
    """Source referenced in research."""

    title: str
    url: str


class ResearchResponse(BaseModel):
    """
    Response from Tavily Research API.

    Contains comprehensive research report.
    """

    request_id: str
    created_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    status: str = "completed"
    input: str
    model: str
    content: str = ""  # The research report
    sources: List[ResearchSource] = Field(default_factory=list)
    response_time: float = 0.0

    @property
    def source_count(self) -> int:
        """Number of sources cited."""
        return len(self.sources)

    def get_source_urls(self) -> List[str]:
        """Get all source URLs."""
        return [s.url for s in self.sources]


# =============================================================================
# Error Response Model
# =============================================================================


class TavilyErrorResponse(BaseModel):
    """
    Error response from Tavily API.

    Used for consistent error handling.
    """

    error: str
    status_code: int
    request_id: Optional[str] = None
    detail: Optional[str] = None
