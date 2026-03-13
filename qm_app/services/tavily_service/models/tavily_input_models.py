"""
Tavily Service - Input Models

Frozen dataclasses for function parameters with >3 arguments.
These are used internally and converted to API request bodies.

Design Rule:
- If a function has > 3 parameters, use a dataclass
- If <= 3 parameters, use individual function arguments
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class SearchInput:
    """
    Input parameters for Tavily Search API.

    Used when calling TavilyService.search() with many options.
    All parameters are optional except `query`.
    """

    query: str
    search_depth: str = "basic"  # basic, advanced
    topic: str = "general"  # general, news
    max_results: int = 10
    include_answer: bool = False
    include_raw_content: bool = False
    include_images: bool = False
    include_image_descriptions: bool = False
    include_favicon: bool = False
    include_domains: List[str] = field(default_factory=list)
    exclude_domains: List[str] = field(default_factory=list)
    time_range: Optional[str] = None  # day, week, month, year
    start_date: Optional[str] = None  # YYYY-MM-DD
    end_date: Optional[str] = None  # YYYY-MM-DD
    country: Optional[str] = None  # ISO 3166-1 alpha-2
    chunks_per_source: int = 3

    def to_request_dict(self) -> Dict[str, Any]:
        """Convert to API request payload, excluding None values."""
        result: Dict[str, Any] = {
            "query": self.query,
            "search_depth": self.search_depth,
            "topic": self.topic,
            "max_results": self.max_results,
            "include_answer": self.include_answer,
            "include_raw_content": self.include_raw_content,
            "include_images": self.include_images,
            "include_image_descriptions": self.include_image_descriptions,
            "include_favicon": self.include_favicon,
            "chunks_per_source": self.chunks_per_source,
        }
        if self.include_domains:
            result["include_domains"] = self.include_domains
        if self.exclude_domains:
            result["exclude_domains"] = self.exclude_domains
        if self.time_range:
            result["time_range"] = self.time_range
        if self.start_date:
            result["start_date"] = self.start_date
        if self.end_date:
            result["end_date"] = self.end_date
        if self.country:
            result["country"] = self.country
        return result


@dataclass(frozen=True)
class ExtractInput:
    """
    Input parameters for Tavily Extract API.

    Extracts content from one or more URLs.
    """

    urls: List[str]
    query: Optional[str] = None  # Query to rank content chunks
    extract_depth: str = "basic"  # basic, advanced
    include_images: bool = False
    include_favicon: bool = False
    format: str = "markdown"  # markdown, text
    timeout: float = 120
    chunks_per_source: int = 3

    def to_request_dict(self) -> Dict[str, Any]:
        """Convert to API request payload."""
        result: Dict[str, Any] = {
            "urls": self.urls,
            "extract_depth": self.extract_depth,
            "include_images": self.include_images,
            "include_favicon": self.include_favicon,
            "format": self.format,
            "timeout": self.timeout,
            "chunks_per_source": self.chunks_per_source,
        }
        if self.query:
            result["query"] = self.query
        return result


@dataclass(frozen=True)
class CrawlInput:
    """
    Input parameters for Tavily Crawl API.

    Crawls a website starting from a root URL.
    """

    url: str
    instructions: Optional[str] = None  # Natural language guidance
    max_depth: int = 2
    max_breadth: int = 20
    limit: int = 50
    extract_depth: str = "basic"  # basic, advanced
    include_images: bool = False
    include_favicon: bool = False
    format: str = "markdown"
    select_paths: List[str] = field(default_factory=list)  # Regex patterns
    select_domains: List[str] = field(default_factory=list)
    exclude_paths: List[str] = field(default_factory=list)
    exclude_domains: List[str] = field(default_factory=list)
    allow_external: bool = True
    timeout: float = 150.0
    chunks_per_source: int = 3

    def to_request_dict(self) -> Dict[str, Any]:
        """Convert to API request payload."""
        result: Dict[str, Any] = {
            "url": self.url,
            "max_depth": self.max_depth,
            "max_breadth": self.max_breadth,
            "limit": self.limit,
            "extract_depth": self.extract_depth,
            "include_images": self.include_images,
            "include_favicon": self.include_favicon,
            "format": self.format,
            "allow_external": self.allow_external,
            "timeout": self.timeout,
            "chunks_per_source": self.chunks_per_source,
        }
        if self.instructions:
            result["instructions"] = self.instructions
        if self.select_paths:
            result["select_paths"] = self.select_paths
        if self.select_domains:
            result["select_domains"] = self.select_domains
        if self.exclude_paths:
            result["exclude_paths"] = self.exclude_paths
        if self.exclude_domains:
            result["exclude_domains"] = self.exclude_domains
        return result


@dataclass(frozen=True)
class MapInput:
    """
    Input parameters for Tavily Map API.

    Maps a website's structure and returns discovered URLs.
    """

    url: str
    instructions: Optional[str] = None
    max_depth: int = 1
    max_breadth: int = 20
    limit: int = 50
    select_paths: List[str] = field(default_factory=list)
    select_domains: List[str] = field(default_factory=list)
    exclude_paths: List[str] = field(default_factory=list)
    exclude_domains: List[str] = field(default_factory=list)
    allow_external: bool = True
    timeout: float = 150.0

    def to_request_dict(self) -> Dict[str, Any]:
        """Convert to API request payload."""
        result: Dict[str, Any] = {
            "url": self.url,
            "max_depth": self.max_depth,
            "max_breadth": self.max_breadth,
            "limit": self.limit,
            "allow_external": self.allow_external,
            "timeout": self.timeout,
        }
        if self.instructions:
            result["instructions"] = self.instructions
        if self.select_paths:
            result["select_paths"] = self.select_paths
        if self.select_domains:
            result["select_domains"] = self.select_domains
        if self.exclude_paths:
            result["exclude_paths"] = self.exclude_paths
        if self.exclude_domains:
            result["exclude_domains"] = self.exclude_domains
        return result


@dataclass(frozen=True)
class ResearchInput:
    """
    Input parameters for Tavily Research API.

    Performs comprehensive AI-powered research on a topic.
    """

    input: str  # Research topic or question
    model: str = "auto"  # mini, pro, auto
    stream: bool = False
    output_schema: Optional[Dict[str, Any]] = None  # JSON Schema for structured output
    citation_format: str = "numbered"  # numbered, mla, apa, chicago

    def to_request_dict(self) -> Dict[str, Any]:
        """Convert to API request payload."""
        result: Dict[str, Any] = {
            "input": self.input,
            "model": self.model,
            "stream": self.stream,
            "citation_format": self.citation_format,
        }
        if self.output_schema:
            result["output_schema"] = self.output_schema
        return result
