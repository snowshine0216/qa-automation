# Tavily Service - TDD Design Document

> **Implementation Status**: ✅ **IMPLEMENTED**
>
> Implementation completed on 2026-01-24. All components implemented per design.

## 1. Overview

### 1.1 Objective

Create a `TavilyService` to provide web search, content extraction, website crawling, site mapping, and AI-powered research capabilities. This service exposes the Tavily API endpoints as tool-compatible functions for integration with OpenAI Agent SDK.

### 1.2 Key Requirements

| Requirement                 | Details                                                           |
| --------------------------- | ----------------------------------------------------------------- |
| **API Coverage**            | Search, Extract, Crawl, Map, Research endpoints                   |
| **Pydantic Output Models**  | All response models must be Pydantic BaseModel                    |
| **Dataclass Input Models**  | Input models with >3 params use frozen dataclasses                |
| **Official SDK**            | Use `tavily-python` SDK (`AsyncTavilyClient`) instead of raw HTTP |
| **Circuit Breaker**         | Use `qm_app/utils/circuit_breaker.py` for fail-fast               |
| **Tool-Ready**              | Functions designed for OpenAI Agent SDK tool conversion           |
| **Async-First**             | All operations are async for LangGraph/Agent compatibility        |

### 1.3 Design Principles

- **Pydantic for API Boundaries**: All models touching LLM/API use Pydantic
- **Dataclass for Configuration**: Internal configuration uses frozen dataclasses
- **Functional & Pure**: Each function is testable in isolation
- **Modular**: Functions are 10-20 lines, single responsibility
- **Immutable**: Return new objects, no mutation

---

## 2. Architecture

### 2.1 Module Structure

```
qm_app/services/tavily_service/
├── __init__.py                     # Export public API
├── tavily_service.py               # Main async service using tavily-python SDK
├── exceptions.py                   # Re-export SDK exceptions + custom validation
├── models/
│   ├── __init__.py
│   ├── tavily_config_models.py     # Configuration dataclasses (frozen)
│   ├── tavily_input_models.py      # Input dataclasses for complex params
│   └── tavily_response_models.py   # Pydantic response models
├── tools/
│   ├── __init__.py
│   ├── search_tool.py              # Search tool wrapper
│   ├── extract_tool.py             # Extract tool wrapper
│   ├── crawl_tool.py               # Crawl tool wrapper
│   ├── map_tool.py                 # Map tool wrapper
│   └── research_tool.py            # Research tool wrapper
├── docs/
│   └── 01_TDD_TAVILY_SERVICE_DESIGN.md
└── tests/
    ├── __init__.py
    ├── test_tavily_service.py
    ├── test_tavily_config_models.py
    ├── test_tavily_response_models.py
    ├── test_tavily_tools.py
    └── debug_playground_tavily_service.py
```

> **Note**: We use the official `tavily-python` SDK (`AsyncTavilyClient`) instead of a custom HTTP client. This provides built-in authentication, retries, and error handling while reducing maintenance burden.

### 2.2 Data Flow

```
User Input (query/url)
          │
          ▼
    TavilyService.search/extract/crawl/map/research()
          │
          ▼
    Check Cache (Redis)  ← Cache hit returns immediately
          │
          ▼
    Validate Input (Pydantic/Dataclass)
          │
          ▼
    Circuit Breaker Check  ← Fail-fast if circuit open
          │
          ▼
    AsyncTavilyClient.search/extract/crawl/map/research()  ← Official SDK
          │
          ▼
    Parse Response → Pydantic Model
          │
          ▼
    Cache Response (Redis)
          │
          ▼
    Return typed result
```

### 2.3 Tool Integration Flow

```
OpenAI Agent SDK
       │
       ▼
  Tool Definition (via @tool decorator or function_tool)
       │
       ▼
  tavily_search_tool() / tavily_extract_tool() / etc.
       │
       ▼
  TavilyService.search() / extract() / etc.
       │
       ▼
  Pydantic Response Model (serializable for agent)
```

---

## 3. Configuration Models (Dataclasses)

### 3.1 YAML Configuration

```yaml
# config/tavily_config.yaml

tavily:
  # Authentication
  api_key: ${TAVILY_API_KEY}  # From environment
  base_url: https://api.tavily.com

  # Request settings
  timeout_seconds: 60
  default_max_results: 10

  # Search defaults
  search:
    default_search_depth: basic  # basic, advanced
    default_include_answer: false
    default_include_images: false
    default_include_raw_content: false

  # Extract defaults
  extract:
    default_extract_depth: basic  # basic, advanced
    default_format: markdown  # markdown, text
    default_chunks_per_source: 3

  # Crawl defaults
  crawl:
    default_max_depth: 2
    default_max_breadth: 20
    default_limit: 50
    default_extract_depth: basic

  # Map defaults
  map:
    default_max_depth: 1
    default_max_breadth: 20
    default_limit: 50

  # Research defaults
  research:
    default_model: auto  # mini, pro, auto

  # Circuit breaker (our addition on top of SDK)
  circuit_breaker:
    fail_max: 5
    reset_timeout: 30

  # Note: Rate limiting and retry are handled by the tavily-python SDK
```

### 3.2 Configuration Dataclasses

```python
# File: qm_app/services/tavily_service/models/tavily_config_models.py

"""
Tavily Service - Configuration Models

Frozen dataclasses for loading configuration from YAML files.
Pattern follows qa_defects_config_models.py and figma_config_models.py.

Usage:
    from qm_app.services.configuration_service import get_config_service
    config_service = get_config_service()
    tavily_config = TavilyConfig.from_config(config_service)
"""

from dataclasses import dataclass
from typing import Optional
from qm_app.services.configuration_service import ConfigurationService


@dataclass(frozen=True)
class TavilyConfig:
    """Main Tavily API configuration."""
    api_key: str
    base_url: str
    timeout_seconds: int
    default_max_results: int

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'TavilyConfig':
        """Load from config/tavily_config.yaml."""
        from django.conf import settings

        config = config_service.get_config("tavily_config")
        tavily = config.get("tavily", {})

        return cls(
            api_key=getattr(settings, "TAVILY_API_KEY", ""),
            base_url=tavily.get("base_url", "https://api.tavily.com"),
            timeout_seconds=tavily.get("timeout_seconds", 60),
            default_max_results=tavily.get("default_max_results", 10),
        )


@dataclass(frozen=True)
class TavilySearchConfig:
    """Search-specific configuration defaults."""
    default_search_depth: str
    default_include_answer: bool
    default_include_images: bool
    default_include_raw_content: bool

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'TavilySearchConfig':
        config = config_service.get_config("tavily_config")
        search = config.get("tavily", {}).get("search", {})

        return cls(
            default_search_depth=search.get("default_search_depth", "basic"),
            default_include_answer=search.get("default_include_answer", False),
            default_include_images=search.get("default_include_images", False),
            default_include_raw_content=search.get("default_include_raw_content", False),
        )


@dataclass(frozen=True)
class TavilyExtractConfig:
    """Extract-specific configuration defaults."""
    default_extract_depth: str
    default_format: str
    default_chunks_per_source: int

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'TavilyExtractConfig':
        config = config_service.get_config("tavily_config")
        extract = config.get("tavily", {}).get("extract", {})

        return cls(
            default_extract_depth=extract.get("default_extract_depth", "basic"),
            default_format=extract.get("default_format", "markdown"),
            default_chunks_per_source=extract.get("default_chunks_per_source", 3),
        )


@dataclass(frozen=True)
class TavilyCrawlConfig:
    """Crawl-specific configuration defaults."""
    default_max_depth: int
    default_max_breadth: int
    default_limit: int
    default_extract_depth: str

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'TavilyCrawlConfig':
        config = config_service.get_config("tavily_config")
        crawl = config.get("tavily", {}).get("crawl", {})

        return cls(
            default_max_depth=crawl.get("default_max_depth", 2),
            default_max_breadth=crawl.get("default_max_breadth", 20),
            default_limit=crawl.get("default_limit", 50),
            default_extract_depth=crawl.get("default_extract_depth", "basic"),
        )


@dataclass(frozen=True)
class TavilyMapConfig:
    """Map-specific configuration defaults."""
    default_max_depth: int
    default_max_breadth: int
    default_limit: int

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'TavilyMapConfig':
        config = config_service.get_config("tavily_config")
        map_config = config.get("tavily", {}).get("map", {})

        return cls(
            default_max_depth=map_config.get("default_max_depth", 1),
            default_max_breadth=map_config.get("default_max_breadth", 20),
            default_limit=map_config.get("default_limit", 50),
        )


@dataclass(frozen=True)
class TavilyResearchConfig:
    """Research-specific configuration defaults."""
    default_model: str  # mini, pro, auto

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'TavilyResearchConfig':
        config = config_service.get_config("tavily_config")
        research = config.get("tavily", {}).get("research", {})

        return cls(
            default_model=research.get("default_model", "auto"),
        )


@dataclass(frozen=True)
class TavilyCircuitBreakerConfig:
    """Circuit breaker configuration."""
    fail_max: int
    reset_timeout: int

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> 'TavilyCircuitBreakerConfig':
        config = config_service.get_config("tavily_config")
        cb = config.get("tavily", {}).get("circuit_breaker", {})

        return cls(
            fail_max=cb.get("fail_max", 5),
            reset_timeout=cb.get("reset_timeout", 30),
        )
```

---

## 4. Input Models (Dataclasses for >3 params)

```python
# File: qm_app/services/tavily_service/models/tavily_input_models.py

"""
Tavily Service - Input Models

Frozen dataclasses for function parameters with >3 arguments.
These are used internally and converted to API request bodies.

Design Rule:
- If a function has > 3 parameters, use a dataclass
- If <= 3 parameters, use individual function arguments
"""

from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any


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
        result = {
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
    timeout: float = 150.0
    chunks_per_source: int = 3

    def to_request_dict(self) -> Dict[str, Any]:
        """Convert to API request payload."""
        result = {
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
        result = {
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
        result = {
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
        result = {
            "input": self.input,
            "model": self.model,
            "stream": self.stream,
            "citation_format": self.citation_format,
        }
        if self.output_schema:
            result["output_schema"] = self.output_schema
        return result
```

---

## 5. Response Models (Pydantic)

```python
# File: qm_app/services/tavily_service/models/tavily_response_models.py

"""
Tavily Service - Response Models

Pydantic models for all API responses.
These are designed for LLM/Agent compatibility and serialization.

Design Rule:
- All response models must be Pydantic BaseModel
- Use Optional for fields that may be absent
- Provide sensible defaults with Field()
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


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
```

---

## 6. Exceptions

```python
# File: qm_app/services/tavily_service/exceptions.py

"""
Tavily Service - Exception Re-exports and Custom Validation

Re-exports the official tavily-python SDK exceptions for consistent error handling,
plus adds our own validation exception for input validation.

SDK Exceptions (from tavily.errors):
- MissingAPIKeyError: No API key provided
- InvalidAPIKeyError: API key is invalid (401)
- UsageLimitExceededError: Rate limit or quota exceeded (429/432/433)
- BadRequestError: Invalid request parameters (400)
- ForbiddenError: Access forbidden (403)
- TimeoutError: Request timed out
"""

# Re-export SDK exceptions for consistent error handling
from tavily.errors import (
    MissingAPIKeyError,
    InvalidAPIKeyError,
    UsageLimitExceededError,
    BadRequestError,
    ForbiddenError,
    TimeoutError as TavilyTimeoutError,
)


class TavilyServiceError(Exception):
    """Base exception for our service-level errors."""

    def __init__(self, message: str, request_id: str | None = None):
        self.message = message
        self.request_id = request_id
        super().__init__(message)


class TavilyValidationError(TavilyServiceError):
    """Input validation error (before API call)."""
    pass


class TavilyCircuitBreakerError(TavilyServiceError):
    """Circuit breaker is open, failing fast."""
    pass


# Aliases for backward compatibility and cleaner imports
TavilyAuthError = InvalidAPIKeyError
TavilyRateLimitError = UsageLimitExceededError
TavilyBadRequestError = BadRequestError

__all__ = [
    # SDK exceptions
    "MissingAPIKeyError",
    "InvalidAPIKeyError",
    "UsageLimitExceededError",
    "BadRequestError",
    "ForbiddenError",
    "TavilyTimeoutError",
    # Custom exceptions
    "TavilyServiceError",
    "TavilyValidationError",
    "TavilyCircuitBreakerError",
    # Aliases
    "TavilyAuthError",
    "TavilyRateLimitError",
    "TavilyBadRequestError",
]
```

---

## 7. SDK Client Wrapper (Removed - Using Official SDK)

> **Design Decision**: We use the official `tavily-python` SDK (`AsyncTavilyClient`) directly
> instead of building a custom HTTP client. The SDK handles:
> - Authentication (API key)
> - HTTP requests with proper headers
> - Error handling with typed exceptions
> - Timeout management
> - Proxy support (if needed)
>
> Our service layer (`tavily_service.py`) wraps the SDK to add:
> - Caching (Redis)
> - Circuit breaker (fail-fast)
> - Pydantic response models (type safety for agents)
> - Input validation

### 7.1 SDK Usage Pattern

```python
from tavily import AsyncTavilyClient

# Initialize (API key from env or constructor)
client = AsyncTavilyClient(api_key="tvly-YOUR_API_KEY")

# Basic search
response = await client.search("Who is Leo Messi?")

# Advanced search with options
response = await client.search(
    query="AI developments",
    search_depth="advanced",
    max_results=10,
    include_answer=True,
    include_images=False,
)

# Extract content from URLs
response = await client.extract(
    urls=["https://example.com/article"],
    extract_depth="advanced",
    format="markdown",
)

# Crawl website
response = await client.crawl(
    url="https://docs.example.com",
    max_depth=2,
    limit=50,
    instructions="Find API documentation",
)

# Map website structure
response = await client.map(
    url="https://docs.example.com",
    max_depth=2,
    limit=100,
)

# Research (async)
response = await client.research(
    input="Latest AI trends",
    model="pro",
    citation_format="apa",
)
```

### 7.2 SDK Error Handling

```python
from tavily.errors import (
    MissingAPIKeyError,
    InvalidAPIKeyError,
    UsageLimitExceededError,
    BadRequestError,
    ForbiddenError,
    TimeoutError,
)

try:
    response = await client.search("test query")
except MissingAPIKeyError:
    logger.error("No API key provided")
except InvalidAPIKeyError:
    logger.error("Invalid API key")
except UsageLimitExceededError:
    logger.error("Rate limit or quota exceeded")
except BadRequestError as e:
    logger.error(f"Bad request: {e}")
except TimeoutError:
    logger.error("Request timed out")
```

---

## 8. Main Service Implementation

### 8.1 Design Pattern: Generic Operation Execution

> **Review Fix**: The `*_with_options` methods (search, extract, crawl, map, research) share identical control flow:
> 1. Validation → 2. Logging → 3. Cache Check → 4. SDK Call via Circuit Breaker → 5. Cache Set → 6. Parsing
>
> This pattern is abstracted into `_execute_operation()` to reduce ~50-60 lines of duplicated logic.

```python
# File: qm_app/services/tavily_service/tavily_service.py

"""
Tavily Service - High-level API for web search and content extraction.

Uses the official tavily-python SDK (AsyncTavilyClient) with added:
- Caching (Redis)
- Circuit breaker (fail-fast)
- Pydantic response models (type safety for agents)
- Input validation

Usage:
    service = TavilyService()
    result = await service.search("What is the latest AI news?")

    # Or with SearchInput for complex queries
    from qm_app.services.tavily_service.models.tavily_input_models import SearchInput
    input = SearchInput(query="AI news", search_depth="advanced", max_results=20)
    result = await service.search_with_options(input)
"""

from typing import Optional, List, Union, Callable, Any, TypeVar, Dict, Tuple

from tavily import AsyncTavilyClient
from tavily.errors import UsageLimitExceededError

from qm_app.utils.logger import LoggerManager
from qm_app.utils.circuit_breaker import (
    create_circuit_breaker,
    async_circuit_breaker,
    register_circuit_breaker,
)
from qm_app.services.cache_service.cache_utils import (
    safe_cache_get,
    safe_cache_set,
    generate_cache_key,
)

from qm_app.services.tavily_service.models.tavily_config_models import TavilyConfig
from qm_app.services.tavily_service.models.tavily_input_models import (
    SearchInput,
    ExtractInput,
    CrawlInput,
    MapInput,
    ResearchInput,
)
from qm_app.services.tavily_service.models.tavily_response_models import (
    SearchResponse,
    SearchResult,
    SearchResultImage,
    SearchUsage,
    ExtractResponse,
    ExtractResult,
    ExtractFailedResult,
    CrawlResponse,
    CrawlResult,
    MapResponse,
    ResearchResponse,
    ResearchSource,
)
from qm_app.services.tavily_service.exceptions import (
    TavilyValidationError,
    TavilyCircuitBreakerError,
)
from qm_app.utils.logger import app_logger as logger


# Type variable for generic response parsing
T = TypeVar("T")

# Create Tavily-specific circuit breaker
tavily_breaker = create_circuit_breaker(
    name="tavily_api",
    fail_max=5,
    reset_timeout=30,
)
register_circuit_breaker(tavily_breaker)


class TavilyService:
    """
    High-level Tavily API service using official SDK.

    Provides typed async methods for all Tavily endpoints.
    All methods return Pydantic models for agent compatibility.

    Features:
    - Uses official tavily-python AsyncTavilyClient
    - Redis caching for responses
    - Circuit breaker for fail-fast behavior
    - Pydantic response models for type safety
    - Generic operation execution pattern (DRY)
    """

    _instance: Optional["TavilyService"] = None

    def __new__(cls, *args, **kwargs):
        """Singleton pattern."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, config: Optional[TavilyConfig] = None):
        if hasattr(self, "_initialized") and self._initialized:
            return

        self.config = config or self._load_config()

        # Initialize official SDK client
        self._client = AsyncTavilyClient(
            api_key=self.config.api_key,
            api_base_url=self.config.base_url if self.config.base_url != "https://api.tavily.com" else None,
        )

        self._initialized = True
        logger.info("TavilyService initialized with official SDK")

    def _load_config(self) -> TavilyConfig:
        from qm_app.services.configuration_service import get_config_service
        return TavilyConfig.from_config(get_config_service())

    # =========================================================================
    # Generic Operation Execution (DRY Pattern)
    # =========================================================================

    async def _execute_operation(
        self,
        operation_name: str,
        cache_prefix: str,
        cache_key_args: Tuple[Any, ...],
        cache_key_kwargs: Dict[str, Any],
        cache_ttl: int,
        use_cache: bool,
        sdk_method: Callable[..., Any],
        sdk_kwargs: Dict[str, Any],
        parser: Callable[[dict], T],
        log_message: str,
    ) -> T:
        """
        Execute a Tavily API operation with unified control flow.

        This method abstracts the common pattern across all *_with_options methods:
        1. Logging
        2. Cache check (if enabled)
        3. SDK call via circuit breaker
        4. Cache set (if enabled)
        5. Response parsing

        Args:
            operation_name: Name for logging (e.g., "search", "extract")
            cache_prefix: Redis cache key prefix (e.g., "tavily:search")
            cache_key_args: Positional args for cache key generation
            cache_key_kwargs: Keyword args for cache key generation
            cache_ttl: Cache TTL in seconds
            use_cache: Whether to use caching
            sdk_method: The AsyncTavilyClient method to call
            sdk_kwargs: Keyword arguments for the SDK method
            parser: Function to parse raw dict response to Pydantic model
            log_message: Log message for the operation

        Returns:
            Parsed Pydantic response model
        """
        logger.info(f"Tavily {operation_name}: {log_message}")

        # Step 1: Check cache
        cache_key = None
        if use_cache:
            cache_key = generate_cache_key(cache_prefix, *cache_key_args, **cache_key_kwargs)
            cached = safe_cache_get(cache_key)
            if cached is not None:
                logger.debug(f"Cache hit for {operation_name}: {cache_key}")
                return parser(cached)

        # Step 2: Call SDK with circuit breaker
        data = await self._call_with_circuit_breaker(sdk_method, **sdk_kwargs)

        # Step 3: Cache successful response
        if cache_key and data:
            safe_cache_set(cache_key, data, timeout=cache_ttl)
            logger.debug(f"Cached {operation_name} response: {cache_key}")

        # Step 4: Parse and return
        return parser(data)

    # =========================================================================
    # Search API
    # =========================================================================

    async def search(
        self,
        query: str,
        max_results: int = 10,
        include_answer: bool = False,
    ) -> SearchResponse:
        """
        Perform a basic web search.

        Simple interface for common use cases. For advanced options,
        use search_with_options().

        Args:
            query: Search query string
            max_results: Maximum number of results (default: 10)
            include_answer: Whether to include AI-generated answer

        Returns:
            SearchResponse with results and optional answer
        """
        if not query or not query.strip():
            raise TavilyValidationError("Query cannot be empty")

        input_model = SearchInput(
            query=query.strip(),
            max_results=max_results,
            include_answer=include_answer,
        )
        return await self.search_with_options(input_model)

    async def search_with_options(
        self,
        input: SearchInput,
        use_cache: bool = True,
    ) -> SearchResponse:
        """
        Perform a web search with full options.

        Args:
            input: SearchInput dataclass with all parameters
            use_cache: Whether to use/store cached results

        Returns:
            SearchResponse with results and metadata
        """
        if not input.query or not input.query.strip():
            raise TavilyValidationError("Query cannot be empty")

        return await self._execute_operation(
            operation_name="search",
            cache_prefix="tavily:search",
            cache_key_args=(input.query,),
            cache_key_kwargs={"depth": input.search_depth, "max_results": input.max_results},
            cache_ttl=3600,  # 1 hour
            use_cache=use_cache,
            sdk_method=self._client.search,
            sdk_kwargs={
                "query": input.query,
                "search_depth": input.search_depth,
                "topic": input.topic,
                "max_results": input.max_results,
                "include_answer": input.include_answer,
                "include_raw_content": input.include_raw_content,
                "include_images": input.include_images,
                "include_image_descriptions": input.include_image_descriptions,
                "include_domains": input.include_domains or None,
                "exclude_domains": input.exclude_domains or None,
                "time_range": input.time_range,
                "timeout": self.config.timeout_seconds,
            },
            parser=lambda data: self._parse_search_response(input.query, data),
            log_message=f"query='{input.query[:50]}...', depth={input.search_depth}, max_results={input.max_results}",
        )

    def _parse_search_response(self, query: str, data: dict) -> SearchResponse:
        """Parse search API response into Pydantic model."""
        results = [
            SearchResult(
                title=r.get("title", ""),
                url=r.get("url", ""),
                content=r.get("content", ""),
                raw_content=r.get("raw_content"),
                score=r.get("score", 0.0),
                published_date=r.get("published_date"),
                favicon=r.get("favicon"),
            )
            for r in data.get("results", [])
        ]

        images = [
            SearchResultImage(
                url=img.get("url", ""),
                description=img.get("description"),
            )
            for img in data.get("images", [])
        ]

        usage = None
        if "usage" in data:
            usage = SearchUsage(credits=data["usage"].get("credits_used", data["usage"].get("credits", 0)))

        return SearchResponse(
            query=query,
            answer=data.get("answer"),
            results=results,
            images=images,
            response_time=data.get("response_time", 0.0),
            request_id=data.get("request_id"),
            usage=usage,
        )

    # =========================================================================
    # Extract API
    # =========================================================================

    async def extract(
        self,
        urls: Union[str, List[str]],
    ) -> ExtractResponse:
        """
        Extract content from URLs.

        Simple interface for common use cases. For advanced options,
        use extract_with_options().

        Args:
            urls: Single URL or list of URLs to extract

        Returns:
            ExtractResponse with extracted content
        """
        url_list = [urls] if isinstance(urls, str) else urls
        if not url_list:
            raise TavilyValidationError("At least one URL is required")

        input_model = ExtractInput(urls=url_list)
        return await self.extract_with_options(input_model)

    async def extract_with_options(
        self,
        input: ExtractInput,
        use_cache: bool = True,
    ) -> ExtractResponse:
        """
        Extract content from URLs with full options.

        Args:
            input: ExtractInput dataclass with all parameters
            use_cache: Whether to use/store cached results

        Returns:
            ExtractResponse with extracted content
        """
        if not input.urls:
            raise TavilyValidationError("At least one URL is required")

        return await self._execute_operation(
            operation_name="extract",
            cache_prefix="tavily:extract",
            cache_key_args=tuple(sorted(input.urls)),
            cache_key_kwargs={"depth": input.extract_depth},
            cache_ttl=7200,  # 2 hours
            use_cache=use_cache,
            sdk_method=self._client.extract,
            sdk_kwargs={
                "urls": input.urls,
                "extract_depth": input.extract_depth,
                "include_images": input.include_images,
                "format": input.format,
                "timeout": input.timeout,
            },
            parser=self._parse_extract_response,
            log_message=f"urls={len(input.urls)}, depth={input.extract_depth}, format={input.format}",
        )

    def _parse_extract_response(self, data: dict) -> ExtractResponse:
        """Parse extract API response into Pydantic model."""
        results = [
            ExtractResult(
                url=r.get("url", ""),
                raw_content=r.get("raw_content", ""),
                images=r.get("images", []),
                favicon=r.get("favicon"),
            )
            for r in data.get("results", [])
        ]

        failed_results = [
            ExtractFailedResult(
                url=r.get("url", ""),
                error=r.get("error", "Unknown error"),
            )
            for r in data.get("failed_results", [])
        ]

        return ExtractResponse(
            results=results,
            failed_results=failed_results,
            response_time=data.get("response_time", 0.0),
            request_id=data.get("request_id"),
        )

    # =========================================================================
    # Crawl API
    # =========================================================================

    async def crawl(
        self,
        url: str,
        instructions: Optional[str] = None,
    ) -> CrawlResponse:
        """
        Crawl a website starting from a root URL.

        Simple interface for common use cases. For advanced options,
        use crawl_with_options().

        Args:
            url: Root URL to start crawling
            instructions: Optional natural language guidance

        Returns:
            CrawlResponse with crawled pages
        """
        if not url or not url.strip():
            raise TavilyValidationError("URL cannot be empty")

        input_model = CrawlInput(url=url.strip(), instructions=instructions)
        return await self.crawl_with_options(input_model)

    async def crawl_with_options(
        self,
        input: CrawlInput,
        use_cache: bool = False,
    ) -> CrawlResponse:
        """
        Crawl a website with full options.

        Args:
            input: CrawlInput dataclass with all parameters
            use_cache: Whether to use/store cached results

        Returns:
            CrawlResponse with crawled pages
        """
        if not input.url or not input.url.strip():
            raise TavilyValidationError("URL cannot be empty")

        return await self._execute_operation(
            operation_name="crawl",
            cache_prefix="tavily:crawl",
            cache_key_args=(input.url,),
            cache_key_kwargs={"depth": input.max_depth, "limit": input.limit},
            cache_ttl=3600,  # 1 hour
            use_cache=use_cache,
            sdk_method=self._client.crawl,
            sdk_kwargs={
                "url": input.url,
                "max_depth": input.max_depth,
                "max_breadth": input.max_breadth,
                "limit": input.limit,
                "instructions": input.instructions,
                "select_paths": input.select_paths or None,
                "exclude_paths": input.exclude_paths or None,
                "select_domains": input.select_domains or None,
                "exclude_domains": input.exclude_domains or None,
                "allow_external": input.allow_external,
                "include_images": input.include_images,
                "extract_depth": input.extract_depth,
                "format": input.format,
                "timeout": input.timeout,
            },
            parser=self._parse_crawl_response,
            log_message=f"url='{input.url}', depth={input.max_depth}, breadth={input.max_breadth}, limit={input.limit}",
        )

    def _parse_crawl_response(self, data: dict) -> CrawlResponse:
        """Parse crawl API response into Pydantic model."""
        results = [
            CrawlResult(
                url=r.get("url", ""),
                content=r.get("content", ""),
                raw_content=r.get("raw_content", ""),
                title=r.get("title"),
                score=r.get("score", 0.0),
                suggestions=r.get("suggestions", []),
                images=r.get("images", []),
                favicon=r.get("favicon"),
                depth=r.get("depth", 0),
            )
            for r in data.get("results", [])
        ]

        return CrawlResponse(
            base_url=data.get("base_url", ""),
            results=results,
            response_time=data.get("response_time", 0.0),
            request_id=data.get("request_id"),
            total_tokens=data.get("total_tokens"),
            total_cost=data.get("total_cost"),
        )

    # =========================================================================
    # Map API
    # =========================================================================

    async def map(
        self,
        url: str,
        instructions: Optional[str] = None,
    ) -> MapResponse:
        """
        Map a website's structure and discover URLs.

        Simple interface for common use cases. For advanced options,
        use map_with_options().

        Args:
            url: Root URL to start mapping
            instructions: Optional natural language guidance

        Returns:
            MapResponse with discovered URLs
        """
        if not url or not url.strip():
            raise TavilyValidationError("URL cannot be empty")

        input_model = MapInput(url=url.strip(), instructions=instructions)
        return await self.map_with_options(input_model)

    async def map_with_options(
        self,
        input: MapInput,
        use_cache: bool = True,
    ) -> MapResponse:
        """
        Map a website with full options.

        Args:
            input: MapInput dataclass with all parameters
            use_cache: Whether to use/store cached results

        Returns:
            MapResponse with discovered URLs
        """
        if not input.url or not input.url.strip():
            raise TavilyValidationError("URL cannot be empty")

        return await self._execute_operation(
            operation_name="map",
            cache_prefix="tavily:map",
            cache_key_args=(input.url,),
            cache_key_kwargs={"depth": input.max_depth, "limit": input.limit},
            cache_ttl=7200,  # 2 hours
            use_cache=use_cache,
            sdk_method=self._client.map,
            sdk_kwargs={
                "url": input.url,
                "max_depth": input.max_depth,
                "max_breadth": input.max_breadth,
                "limit": input.limit,
                "instructions": input.instructions,
                "select_paths": input.select_paths or None,
                "exclude_paths": input.exclude_paths or None,
                "select_domains": input.select_domains or None,
                "exclude_domains": input.exclude_domains or None,
                "allow_external": input.allow_external,
                "timeout": input.timeout,
            },
            parser=self._parse_map_response,
            log_message=f"url='{input.url}', depth={input.max_depth}, breadth={input.max_breadth}, limit={input.limit}",
        )

    def _parse_map_response(self, data: dict) -> MapResponse:
        """Parse map API response into Pydantic model."""
        # Handle both list and dict response formats
        if isinstance(data, list):
            results = data
            base_url = ""
        else:
            results = data.get("results", [])
            base_url = data.get("base_url", data.get("baseUrl", ""))

        # Extract URLs from results (may be strings or dicts)
        url_list = []
        for r in results:
            if isinstance(r, str):
                url_list.append(r)
            elif isinstance(r, dict):
                url_list.append(r.get("url", ""))

        return MapResponse(
            base_url=base_url,
            results=url_list,
            response_time=data.get("response_time", 0.0) if isinstance(data, dict) else 0.0,
            request_id=data.get("request_id") if isinstance(data, dict) else None,
        )

    # =========================================================================
    # Research API
    # =========================================================================
    #
    # NOTE: research_with_options is NOT refactored to use _execute_operation()
    # because it has unique polling logic that doesn't fit the generic pattern:
    # - Async polling loop for long-running research tasks
    # - Special status checking ("completed", "failed")
    # - get_research() follow-up calls for completion
    #

    async def research(
        self,
        topic: str,
        model: str = "auto",
    ) -> ResearchResponse:
        """
        Perform comprehensive AI-powered research on a topic.

        Simple interface for common use cases. For advanced options,
        use research_with_options().

        Args:
            topic: Research topic or question
            model: Model to use (mini, pro, auto)

        Returns:
            ResearchResponse with research report
        """
        if not topic or not topic.strip():
            raise TavilyValidationError("Topic cannot be empty")

        input_model = ResearchInput(input=topic.strip(), model=model)
        return await self.research_with_options(input_model)

    async def research_with_options(
        self,
        input: ResearchInput,
        use_cache: bool = True,
    ) -> ResearchResponse:
        """
        Perform research with full options.

        Args:
            input: ResearchInput dataclass with all parameters
            use_cache: Whether to use/store cached results

        Returns:
            ResearchResponse with research report
        """
        if not input.input or not input.input.strip():
            raise TavilyValidationError("Research topic cannot be empty")

        logger.info(
            f"Tavily research: topic='{input.input[:50]}...', model={input.model}"
        )

        # Check cache first
        cache_key = None
        if use_cache:
            cache_key = generate_cache_key(
                "tavily:research",
                input.input,
                model=input.model,
            )
            cached = safe_cache_get(cache_key)
            if cached is not None:
                logger.debug(f"Cache hit for research: {cache_key}")
                return self._parse_research_response(input.input, input.model, cached)

        # Call SDK with circuit breaker (non-streaming)
        data = await self._call_with_circuit_breaker(
            self._client.research,
            input=input.input,
            model=input.model,
            citation_format=input.citation_format,
            output_schema=input.output_schema,
        )

        # For research, we may need to poll for results
        if data.get("status") != "completed" and data.get("request_id"):
            request_id = data["request_id"]
            import asyncio
            for _ in range(60):  # Max 5 minutes polling
                await asyncio.sleep(5)
                data = await self._call_with_circuit_breaker(
                    self._client.get_research,
                    request_id=request_id,
                )
                if data.get("status") in ("completed", "failed"):
                    break

        # Cache successful response
        if cache_key and data and data.get("status") == "completed":
            safe_cache_set(cache_key, data, timeout=86400)  # 24 hours
            logger.debug(f"Cached research response: {cache_key}")

        return self._parse_research_response(input.input, input.model, data)

    def _parse_research_response(
        self, topic: str, model: str, data: dict
    ) -> ResearchResponse:
        """Parse research API response into Pydantic model."""
        sources = [
            ResearchSource(
                title=s.get("title", ""),
                url=s.get("url", ""),
            )
            for s in data.get("sources", [])
        ]

        return ResearchResponse(
            request_id=data.get("request_id", ""),
            created_at=data.get("created_at"),
            completed_at=data.get("completed_at"),
            status=data.get("status", "completed"),
            input=topic,
            model=model,
            content=data.get("content", data.get("results", "")),
            sources=sources,
            response_time=data.get("response_time", 0.0),
        )

    # =========================================================================
    # Circuit Breaker Helper
    # =========================================================================

    @async_circuit_breaker(tavily_breaker)
    async def _call_with_circuit_breaker(self, method, **kwargs):
        """
        Call SDK method with circuit breaker protection.

        Args:
            method: SDK method to call
            **kwargs: Arguments to pass to the method

        Returns:
            API response as dict

        Raises:
            TavilyCircuitBreakerError: If circuit is open
            Various SDK exceptions: On API errors
        """
        # Remove None values from kwargs
        kwargs = {k: v for k, v in kwargs.items() if v is not None}
        return await method(**kwargs)

    # =========================================================================
    # Lifecycle
    # =========================================================================

    async def close(self) -> None:
        """
        Close the service and release underlying resources.

        Note: The AsyncTavilyClient uses httpx internally.
        While the SDK may not expose an explicit close method,
        we attempt to close the underlying HTTP session to prevent
        "Unclosed client session" warnings during tests or shutdowns.
        """
        try:
            # Attempt to close the underlying httpx client if it exists
            # The tavily-python SDK may use httpx.AsyncClient internally
            if hasattr(self._client, "_client") and hasattr(self._client._client, "aclose"):
                await self._client._client.aclose()
                logger.debug("TavilyService: closed underlying httpx client")
            elif hasattr(self._client, "aclose"):
                await self._client.aclose()
                logger.debug("TavilyService: closed via SDK aclose()")
            elif hasattr(self._client, "close"):
                # Synchronous close fallback
                self._client.close()
                logger.debug("TavilyService: closed via SDK close()")
            else:
                logger.debug("TavilyService: no explicit close method available on SDK client")
        except Exception as e:
            logger.warning(f"TavilyService: error during close: {e}")
        finally:
            logger.debug("TavilyService closed")

    async def __aenter__(self) -> "TavilyService":
        """Async context manager entry for 'async with' pattern."""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Async context manager exit - ensures resources are cleaned up."""
        await self.close()

    @classmethod
    def reset_instance(cls) -> None:
        """Reset singleton instance (for testing)."""
        cls._instance = None


# =============================================================================
# Factory function
# =============================================================================

_tavily_service: Optional[TavilyService] = None


def get_tavily_service() -> TavilyService:
    """
    Get the global TavilyService instance.

    Returns:
        TavilyService singleton instance
    """
    global _tavily_service
    if _tavily_service is None:
        _tavily_service = TavilyService()
    return _tavily_service
```

---

## 9. Tool Wrappers (for OpenAI Agent SDK)

```python
# File: qm_app/services/tavily_service/tools/__init__.py

"""
Tavily Tools - Tool wrappers for OpenAI Agent SDK.

These functions are designed to be converted to tools using:
- @function_tool decorator (OpenAI Agents SDK)
- or manual tool definition

Each tool has:
- Clear docstring describing purpose and parameters
- Simple parameter interface (JSON-serializable)
- Returns Pydantic model (auto-serializable)
"""

from qm_app.services.tavily_service.tools.search_tool import tavily_search_tool
from qm_app.services.tavily_service.tools.extract_tool import tavily_extract_tool
from qm_app.services.tavily_service.tools.crawl_tool import tavily_crawl_tool
from qm_app.services.tavily_service.tools.map_tool import tavily_map_tool
from qm_app.services.tavily_service.tools.research_tool import tavily_research_tool

__all__ = [
    "tavily_search_tool",
    "tavily_extract_tool",
    "tavily_crawl_tool",
    "tavily_map_tool",
    "tavily_research_tool",
]
```

```python
# File: qm_app/services/tavily_service/tools/search_tool.py

"""
Tavily Search Tool - Web search for LLM agents.
"""

from typing import Optional, List

from qm_app.services.tavily_service.tavily_service import get_tavily_service
from qm_app.services.tavily_service.models.tavily_input_models import SearchInput
from qm_app.services.tavily_service.models.tavily_response_models import SearchResponse


async def tavily_search_tool(
    query: str,
    search_depth: str = "basic",
    max_results: int = 10,
    include_answer: bool = True,
    include_images: bool = False,
    include_domains: Optional[List[str]] = None,
    exclude_domains: Optional[List[str]] = None,
    time_range: Optional[str] = None,
) -> SearchResponse:
    """
    Search the web for information using Tavily.

    Use this tool to find current information, news, or answers to questions
    that require up-to-date web data.

    Args:
        query: The search query (what you want to find)
        search_depth: 'basic' for quick search, 'advanced' for thorough search
        max_results: Maximum number of results to return (1-20)
        include_answer: Whether to include an AI-generated answer
        include_images: Whether to include relevant images
        include_domains: Only search these domains (e.g., ["wikipedia.org"])
        exclude_domains: Exclude these domains from search
        time_range: Filter by time ('day', 'week', 'month', 'year')

    Returns:
        SearchResponse with answer, results, and metadata
    """
    service = get_tavily_service()

    input_model = SearchInput(
        query=query,
        search_depth=search_depth,
        max_results=min(max_results, 20),  # Cap at 20
        include_answer=include_answer,
        include_images=include_images,
        include_domains=include_domains or [],
        exclude_domains=exclude_domains or [],
        time_range=time_range,
    )

    return await service.search_with_options(input_model)
```

```python
# File: qm_app/services/tavily_service/tools/extract_tool.py

"""
Tavily Extract Tool - Web content extraction for LLM agents.
"""

from typing import List, Optional

from qm_app.services.tavily_service.tavily_service import get_tavily_service
from qm_app.services.tavily_service.models.tavily_input_models import ExtractInput
from qm_app.services.tavily_service.models.tavily_response_models import ExtractResponse


async def tavily_extract_tool(
    urls: List[str],
    extract_depth: str = "basic",
    format: str = "markdown",
    include_images: bool = False,
) -> ExtractResponse:
    """
    Extract content from web pages using Tavily.

    Use this tool to get the full content of specific web pages.
    Useful when you have URLs from search results and need their content.

    Args:
        urls: List of URLs to extract content from (max 10)
        extract_depth: 'basic' for fast extraction, 'advanced' for complete content
        format: Output format ('markdown' or 'text')
        include_images: Whether to extract image URLs

    Returns:
        ExtractResponse with extracted content and any failures
    """
    service = get_tavily_service()

    # Limit to 10 URLs to prevent abuse
    limited_urls = urls[:10]

    input_model = ExtractInput(
        urls=limited_urls,
        extract_depth=extract_depth,
        format=format,
        include_images=include_images,
    )

    return await service.extract_with_options(input_model)
```

```python
# File: qm_app/services/tavily_service/tools/crawl_tool.py

"""
Tavily Crawl Tool - Website crawling for LLM agents.
"""

from typing import Optional, List

from qm_app.services.tavily_service.tavily_service import get_tavily_service
from qm_app.services.tavily_service.models.tavily_input_models import CrawlInput
from qm_app.services.tavily_service.models.tavily_response_models import CrawlResponse


async def tavily_crawl_tool(
    url: str,
    instructions: Optional[str] = None,
    max_depth: int = 2,
    max_breadth: int = 20,
    limit: int = 50,
    select_paths: Optional[List[str]] = None,
    exclude_paths: Optional[List[str]] = None,
) -> CrawlResponse:
    """
    Crawl a website to extract content from multiple pages.

    Use this tool to gather content from an entire website or section.
    Useful for documentation sites, blogs, or any multi-page content.

    Args:
        url: Root URL to start crawling (e.g., "docs.example.com")
        instructions: Natural language guidance (e.g., "Find all API docs")
        max_depth: How deep to crawl (1-5, default 2)
        max_breadth: Links per page to follow (default 20)
        limit: Total pages to crawl (default 50, max 200)
        select_paths: Only crawl URLs matching these patterns (regex)
        exclude_paths: Skip URLs matching these patterns (regex)

    Returns:
        CrawlResponse with crawled pages and their content
    """
    service = get_tavily_service()

    input_model = CrawlInput(
        url=url,
        instructions=instructions,
        max_depth=min(max_depth, 5),  # Cap at 5
        max_breadth=max_breadth,
        limit=min(limit, 200),  # Cap at 200
        select_paths=select_paths or [],
        exclude_paths=exclude_paths or [],
    )

    return await service.crawl_with_options(input_model)
```

```python
# File: qm_app/services/tavily_service/tools/map_tool.py

"""
Tavily Map Tool - Website structure mapping for LLM agents.
"""

from typing import Optional, List

from qm_app.services.tavily_service.tavily_service import get_tavily_service
from qm_app.services.tavily_service.models.tavily_input_models import MapInput
from qm_app.services.tavily_service.models.tavily_response_models import MapResponse


async def tavily_map_tool(
    url: str,
    instructions: Optional[str] = None,
    max_depth: int = 1,
    limit: int = 50,
    select_paths: Optional[List[str]] = None,
) -> MapResponse:
    """
    Map a website's structure to discover available pages.

    Use this tool to understand what pages exist on a website before
    deciding which specific pages to extract or crawl.

    Args:
        url: Root URL to start mapping (e.g., "docs.example.com")
        instructions: Natural language guidance (e.g., "Find Python SDK pages")
        max_depth: How deep to map (1-5, default 1)
        limit: Maximum URLs to discover (default 50, max 100)
        select_paths: Only include URLs matching these patterns

    Returns:
        MapResponse with list of discovered URLs
    """
    service = get_tavily_service()

    input_model = MapInput(
        url=url,
        instructions=instructions,
        max_depth=min(max_depth, 5),  # Cap at 5
        limit=min(limit, 100),  # Cap at 100
        select_paths=select_paths or [],
    )

    return await service.map_with_options(input_model)
```

```python
# File: qm_app/services/tavily_service/tools/research_tool.py

"""
Tavily Research Tool - AI-powered research for LLM agents.
"""

from typing import Optional, Dict, Any

from qm_app.services.tavily_service.tavily_service import get_tavily_service
from qm_app.services.tavily_service.models.tavily_input_models import ResearchInput
from qm_app.services.tavily_service.models.tavily_response_models import ResearchResponse


async def tavily_research_tool(
    topic: str,
    model: str = "auto",
    output_schema: Optional[Dict[str, Any]] = None,
) -> ResearchResponse:
    """
    Perform comprehensive AI-powered research on a topic.

    Use this tool for in-depth research that requires multiple searches,
    source analysis, and synthesis into a coherent report.

    Args:
        topic: The research topic or question
        model: Research model ('mini' for quick, 'pro' for thorough, 'auto')
        output_schema: Optional JSON schema for structured output

    Returns:
        ResearchResponse with research report and sources
    """
    service = get_tavily_service()

    input_model = ResearchInput(
        input=topic,
        model=model,
        output_schema=output_schema,
    )

    return await service.research_with_options(input_model)
```

---

## 10. Test Strategy

### 10.1 Test File Structure

```
qm_app/services/tavily_service/tests/
├── __init__.py
├── test_tavily_config_models.py    # Unit tests for config loading
├── test_tavily_input_models.py     # Unit tests for input models
├── test_tavily_response_models.py  # Unit tests for response models
├── test_tavily_service.py          # Unit tests with mocked HTTP
├── test_tavily_tools.py            # Unit tests for tool wrappers
└── debug_playground_tavily_service.py  # Interactive testing
```

### 10.2 Test Cases

#### Config Models Tests (test_tavily_config_models.py)

| Test ID | Case Type | Description                           |
| ------- | --------- | ------------------------------------- |
| CM-01   | Happy     | Load TavilyConfig from YAML           |
| CM-02   | Happy     | Load all sub-configs (Search, etc.)   |
| CM-03   | Negative  | Handle missing config file gracefully |
| CM-04   | Edge      | Default values when keys missing      |

#### Input Models Tests (test_tavily_input_models.py)

| Test ID | Case Type | Description                               |
| ------- | --------- | ----------------------------------------- |
| IM-01   | Happy     | SearchInput.to_request_dict() correct     |
| IM-02   | Happy     | ExtractInput with multiple URLs           |
| IM-03   | Happy     | CrawlInput with all optional fields       |
| IM-04   | Edge      | Empty lists serialized correctly          |
| IM-05   | Edge      | Optional None fields excluded from dict   |

#### Response Models Tests (test_tavily_response_models.py)

| Test ID | Case Type | Description                              |
| ------- | --------- | ---------------------------------------- |
| RM-01   | Happy     | SearchResponse parses full response      |
| RM-02   | Happy     | ExtractResponse handles failed_results   |
| RM-03   | Happy     | CrawlResponse.get_urls() works           |
| RM-04   | Happy     | MapResponse.filter_by_path_pattern()     |
| RM-05   | Happy     | ResearchResponse.get_source_urls()       |
| RM-06   | Edge      | Empty results list handled               |
| RM-07   | Edge      | Missing optional fields use defaults     |

#### Service Tests (test_tavily_service.py)

| Test ID | Case Type | Description                                       |
| ------- | --------- | ------------------------------------------------- |
| TS-01   | Happy     | search() returns SearchResponse                   |
| TS-02   | Happy     | extract() with single URL                         |
| TS-03   | Happy     | extract() with multiple URLs                      |
| TS-04   | Happy     | crawl() returns CrawlResponse                     |
| TS-05   | Happy     | map() returns MapResponse                         |
| TS-06   | Happy     | research() returns ResearchResponse               |
| TS-07   | Negative  | InvalidAPIKeyError propagates correctly           |
| TS-08   | Negative  | UsageLimitExceededError propagates correctly      |
| TS-09   | Negative  | BadRequestError propagates correctly              |
| TS-10   | Negative  | Circuit breaker opens after failures              |
| TS-11   | Edge      | Empty query raises TavilyValidationError          |
| TS-12   | Edge      | Empty URL list raises TavilyValidationError       |
| TS-13   | Happy     | Cache hit returns cached response (mock cache)    |
| TS-14   | Happy     | Cache miss calls SDK and caches result            |
| TS-15   | Happy     | SDK client initialized with correct API key       |
| TS-16   | Happy     | Pydantic models correctly parse SDK responses     |

#### Tool Tests (test_tavily_tools.py)

| Test ID | Case Type | Description                                |
| ------- | --------- | ------------------------------------------ |
| TT-01   | Happy     | tavily_search_tool() works                 |
| TT-02   | Happy     | tavily_extract_tool() limits URLs          |
| TT-03   | Happy     | tavily_crawl_tool() caps limits            |
| TT-04   | Happy     | tavily_map_tool() caps limits              |
| TT-05   | Happy     | tavily_research_tool() works               |

---

## 11. Cache Strategy

### 11.1 Cache Key Generation

```python
# Pattern: "tavily:{operation}:{hash_of_params}"
cache_key = generate_cache_key(
    "tavily:search",
    query,
    depth=search_depth,
    max_results=max_results,
)
# Result: "tavily:search:a1b2c3d4..."
```

### 11.2 Cache TTL by Operation

| Operation | TTL      | Rationale                               |
| --------- | -------- | --------------------------------------- |
| Search    | 1 hour   | Web content changes frequently          |
| Extract   | 2 hours  | Page content relatively stable          |
| Crawl     | 1 hour   | Website structure may change            |
| Map       | 2 hours  | Site structure relatively stable        |
| Research  | 24 hours | Research reports are expensive to create|

### 11.3 Fetch-or-Compute Pattern

```python
async def search_with_options(self, input: SearchInput, use_cache: bool = True):
    # 1. Generate cache key
    cache_key = generate_cache_key(...) if use_cache else None

    # 2. Fetch from cache or compute
    data = await self._post(
        "/search",
        input.to_request_dict(),
        cache_key=cache_key,  # _post handles cache lookup
        cache_ttl=3600,
    )

    # 3. Parse and return
    return self._parse_search_response(data)
```

---

## 12. Logging Strategy

### 12.1 Log Levels

| Level   | Usage                                    |
| ------- | ---------------------------------------- |
| INFO    | API calls, cache hits/misses             |
| WARNING | Rate limiting, retries                   |
| ERROR   | API errors, circuit breaker trips        |
| DEBUG   | Request/response details, cache keys     |

### 12.2 Structured Logging

```python
logger.info(
    f"Tavily search: query='{input.query[:50]}...', "
    f"depth={input.search_depth}, max_results={input.max_results}",
    extra={
        "tavily_operation": "search",
        "query_length": len(input.query),
        "search_depth": input.search_depth,
    }
)
```

---

## 13. Resilience Strategy

### 13.1 SDK Built-in Handling

The official `tavily-python` SDK handles:
- **Authentication**: API key management
- **Timeouts**: Configurable per-request timeout
- **Error responses**: Typed exceptions for all error codes

### 13.2 Circuit Breaker Configuration (Our Addition)

- **Fail max**: 5 consecutive failures
- **Reset timeout**: 30 seconds
- **Excluded exceptions**: TavilyValidationError (don't count validation errors)
- **Purpose**: Fail-fast when Tavily API is experiencing issues

### 13.3 Caching Layer (Our Addition)

- **Backend**: Redis via `safe_cache_get`/`safe_cache_set`
- **TTLs**: Configured per operation type (see Section 11)
- **Purpose**: Reduce API calls and improve response time for repeated queries

### 13.4 No Custom Rate Limiting

We rely on the SDK and Tavily's API to handle rate limiting. The SDK will raise
`UsageLimitExceededError` when limits are hit. Our circuit breaker will trip
if this happens repeatedly, preventing cascading failures.

---

## 14. Verification Checklist

### Manual Verification

- [ ] Search with basic query
- [ ] Search with advanced options
- [ ] Extract single URL
- [ ] Extract multiple URLs
- [ ] Crawl documentation site
- [ ] Map website structure
- [ ] Research topic
- [ ] Verify rate limiting behavior
- [ ] Verify circuit breaker opens after failures
- [ ] Verify caching works correctly

### Automated Verification

```bash
# Run unit tests
cd /Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst
source .venv/bin/activate
pytest qm_app/services/tavily_service/tests/ -v

# Run with coverage
pytest qm_app/services/tavily_service/tests/ --cov=qm_app/services/tavily_service --cov-report=html
```

---

## 15. Implementation Order

| Phase | Component                                              | Priority |
| ----- | ------------------------------------------------------ | -------- |
| 1     | Install `tavily-python` dependency                     | P0       |
| 2     | `tavily_config_models.py` + `config/tavily_config.yaml`| P0       |
| 3     | `tavily_input_models.py`                               | P0       |
| 4     | `tavily_response_models.py`                            | P0       |
| 5     | `exceptions.py` (re-export SDK exceptions)             | P0       |
| 6     | `tavily_service.py` (using SDK) + tests                | P0       |
| 7     | `tools/*.py` + tests                                   | P1       |
| 8     | `__init__.py` exports                                  | P0       |
| 9     | Integration tests                                      | P2       |

---

## 16. Dependencies

### Existing (Reuse)

- `qm_app/utils/circuit_breaker.py` - Circuit breaker patterns
- `qm_app/utils/logger.py` - LoggerManager
- `qm_app/services/cache_service/cache_utils.py` - Safe cache operations
- `qm_app/services/configuration_service/` - YAML config loading

### New (To Install)

```bash
# Official Tavily Python SDK (REQUIRED)
pip install tavily-python

# Or with uv
uv add tavily-python
```

**Note**: This design uses the official `tavily-python` SDK (`AsyncTavilyClient`) which provides:
- Built-in authentication handling
- Typed error exceptions
- Async support
- All API endpoints (search, extract, crawl, map, research)

Our service layer adds:
- **Caching**: Redis caching for responses
- **Circuit breaker**: Fail-fast for API issues
- **Pydantic models**: Type-safe responses for agent compatibility
- **Input validation**: Validate inputs before API calls

---

## 17. Environment Variables

Add to `.env`:

```bash
# Tavily API
TAVILY_API_KEY=tvly-YOUR_API_KEY
```

---

## 18. Debug Playground

```python
# File: qm_app/services/tavily_service/tests/debug_playground_tavily_service.py

"""
Debug playground for testing TavilyService interactively.

This uses the official tavily-python SDK via our service wrapper.

Usage:
    cd qm_app
    source .venv/bin/activate
    python -m services.tavily_service.tests.debug_playground_tavily_service

Quick SDK Test (without our service layer):
    from tavily import TavilyClient
    client = TavilyClient(api_key="tvly-YOUR_API_KEY")
    response = client.search("Who is Leo Messi?")
    print(response)
"""

import asyncio
import os


async def main():
    # Quick SDK sanity check first
    print("=== SDK Sanity Check ===")
    from tavily import AsyncTavilyClient

    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        print("⚠ Set TAVILY_API_KEY environment variable to test")
        print("  export TAVILY_API_KEY=tvly-YOUR_API_KEY")
        return

    # Quick direct SDK test
    try:
        client = AsyncTavilyClient(api_key=api_key)
        response = await client.search("Who is Leo Messi?", max_results=1)
        print(f"✓ SDK works: got {len(response.get('results', []))} results")
    except Exception as e:
        print(f"✗ SDK test failed: {e}")
        return

    # Now test our service wrapper
    print("\n=== Testing TavilyService Wrapper ===")

    from qm_app.services.tavily_service.tavily_service import TavilyService
    from qm_app.services.tavily_service.models.tavily_input_models import (
        SearchInput,
        ExtractInput,
    )

    service = TavilyService()

    # Test 1: Basic Search
    print("\n--- Test 1: Basic Search ---")
    try:
        result = await service.search(
            "What are the latest developments in AI?",
            max_results=5,
            include_answer=True,
        )
        print(f"✓ Search completed: {result.result_count} results")
        print(f"  Answer: {result.answer[:100]}..." if result.answer else "  No answer")
        for r in result.results[:3]:
            print(f"  - {r.title[:50]}...")
    except Exception as e:
        print(f"✗ Search failed: {e}")

    # Test 2: Advanced Search with Options
    print("\n--- Test 2: Advanced Search ---")
    try:
        input_model = SearchInput(
            query="Python web frameworks comparison",
            search_depth="advanced",
            max_results=5,
            include_answer=True,
            include_images=False,
            time_range="month",
        )
        result = await service.search_with_options(input_model)
        print(f"✓ Advanced search: {result.result_count} results")
        if result.answer:
            print(f"  Answer: {result.answer[:150]}...")
    except Exception as e:
        print(f"✗ Advanced search failed: {e}")

    # Test 3: Extract
    print("\n--- Test 3: Extract ---")
    try:
        result = await service.extract(
            "https://en.wikipedia.org/wiki/Artificial_intelligence"
        )
        print(f"✓ Extract completed: {result.success_count} success, {result.failure_count} failed")
        if result.results:
            content_preview = result.results[0].raw_content[:200]
            print(f"  Content preview: {content_preview}...")
    except Exception as e:
        print(f"✗ Extract failed: {e}")

    # Test 4: Map (lightweight)
    print("\n--- Test 4: Map ---")
    try:
        result = await service.map(
            "https://docs.python.org/3/",
            instructions="Find tutorial pages",
        )
        print(f"✓ Map completed: {result.url_count} URLs discovered")
        for url in result.results[:5]:
            print(f"  - {url}")
    except Exception as e:
        print(f"✗ Map failed: {e}")

    # Test 5: Crawl (limited to save API credits)
    print("\n--- Test 5: Crawl (limited) ---")
    try:
        from qm_app.services.tavily_service.models.tavily_input_models import CrawlInput
        input_model = CrawlInput(
            url="https://docs.python.org/3/tutorial/",
            max_depth=1,
            max_breadth=5,
            limit=5,  # Very limited to save credits
        )
        result = await service.crawl_with_options(input_model, use_cache=True)
        print(f"✓ Crawl completed: {result.page_count} pages")
        for page in result.results[:3]:
            print(f"  - {page.title or page.url[:50]}")
    except Exception as e:
        print(f"✗ Crawl failed: {e}")

    # Test 6: Research (uses most credits, run carefully)
    print("\n--- Test 6: Research (mini model) ---")
    run_research = input("Run research test? (y/N): ").strip().lower() == "y"
    if run_research:
        try:
            result = await service.research(
                "What are the key features of Python 3.12?",
                model="mini",  # Use mini to save credits
            )
            print(f"✓ Research completed: {result.source_count} sources, status={result.status}")
            print(f"  Content preview: {result.content[:300]}...")
        except Exception as e:
            print(f"✗ Research failed: {e}")
    else:
        print("  Skipped research test")

    await service.close()
    print("\n=== All tests completed ===")


if __name__ == "__main__":
    asyncio.run(main())
```

---

## 19. API Credit Costs Reference

| Operation | Cost                                       |
| --------- | ------------------------------------------ |
| Search    | 1 credit (basic), 2 credits (advanced)     |
| Extract   | 1 credit/5 URLs (basic), 2/5 (advanced)    |
| Map       | 1 credit/10 pages, 2/10 with instructions  |
| Crawl     | Map cost + Extract cost for pages          |
| Research  | Varies by model (mini < pro)               |

---

## 20. Appendix: Complete Module Exports

```python
# File: qm_app/services/tavily_service/__init__.py

"""
Tavily Service - Web search, extraction, crawling, and research.

Uses the official tavily-python SDK with added caching, circuit breaker,
and Pydantic response models.

Usage:
    from qm_app.services.tavily_service import (
        TavilyService,
        get_tavily_service,
        tavily_search_tool,
        tavily_extract_tool,
        tavily_crawl_tool,
        tavily_map_tool,
        tavily_research_tool,
    )

    # Using service directly
    service = get_tavily_service()
    result = await service.search("AI news")

    # Using tools (for OpenAI Agent SDK)
    result = await tavily_search_tool("AI news")

    # Quick SDK test (bypassing our wrapper)
    from tavily import TavilyClient
    client = TavilyClient(api_key="tvly-YOUR_API_KEY")
    response = client.search("Who is Leo Messi?")
"""

from qm_app.services.tavily_service.tavily_service import (
    TavilyService,
    get_tavily_service,
)
from qm_app.services.tavily_service.exceptions import (
    # SDK exceptions (re-exported)
    MissingAPIKeyError,
    InvalidAPIKeyError,
    UsageLimitExceededError,
    BadRequestError,
    ForbiddenError,
    TavilyTimeoutError,
    # Custom exceptions
    TavilyServiceError,
    TavilyValidationError,
    TavilyCircuitBreakerError,
    # Aliases for compatibility
    TavilyAuthError,
    TavilyRateLimitError,
    TavilyBadRequestError,
)
from qm_app.services.tavily_service.models.tavily_input_models import (
    SearchInput,
    ExtractInput,
    CrawlInput,
    MapInput,
    ResearchInput,
)
from qm_app.services.tavily_service.models.tavily_response_models import (
    SearchResponse,
    SearchResult,
    ExtractResponse,
    ExtractResult,
    CrawlResponse,
    CrawlResult,
    MapResponse,
    ResearchResponse,
)
from qm_app.services.tavily_service.tools import (
    tavily_search_tool,
    tavily_extract_tool,
    tavily_crawl_tool,
    tavily_map_tool,
    tavily_research_tool,
)

__all__ = [
    # Service
    "TavilyService",
    "get_tavily_service",
    # SDK Exceptions (re-exported)
    "MissingAPIKeyError",
    "InvalidAPIKeyError",
    "UsageLimitExceededError",
    "BadRequestError",
    "ForbiddenError",
    "TavilyTimeoutError",
    # Custom Exceptions
    "TavilyServiceError",
    "TavilyValidationError",
    "TavilyCircuitBreakerError",
    # Aliases
    "TavilyAuthError",
    "TavilyRateLimitError",
    "TavilyBadRequestError",
    # Input Models
    "SearchInput",
    "ExtractInput",
    "CrawlInput",
    "MapInput",
    "ResearchInput",
    # Response Models
    "SearchResponse",
    "SearchResult",
    "ExtractResponse",
    "ExtractResult",
    "CrawlResponse",
    "CrawlResult",
    "MapResponse",
    "ResearchResponse",
    # Tools
    "tavily_search_tool",
    "tavily_extract_tool",
    "tavily_crawl_tool",
    "tavily_map_tool",
    "tavily_research_tool",
]
```

---

## Summary

This TDD design document provides a comprehensive implementation plan for the Tavily Service with:

1. **Official SDK Integration** - Uses `tavily-python` (`AsyncTavilyClient`) for reliable API access
2. **Pydantic Output Models** - All response models are Pydantic BaseModel for LLM compatibility
3. **Dataclass Input Models** - Complex inputs (>3 params) use frozen dataclasses
4. **Tool-Ready Architecture** - Functions designed for OpenAI Agent SDK conversion
5. **Circuit Breaker** - Fail-fast behavior for API issues
6. **Caching Strategy** - Redis caching with appropriate TTLs per operation
7. **Comprehensive Tests** - Happy path, negative, and edge case coverage

**Key Design Decision**: We use the official `tavily-python` SDK rather than raw HTTP calls. This provides:
- Built-in authentication and error handling
- Maintained by Tavily team
- All endpoints supported (search, extract, crawl, map, research)
- Reduces maintenance burden

Our service layer adds caching, circuit breaker, and Pydantic models on top of the SDK.

**Next Steps:**
1. Review and approve this design
2. Install `tavily-python`: `uv add tavily-python`
3. Create `config/tavily_config.yaml` with API key placeholder
4. Implement in phase order (Config → Models → Service → Tools)
5. Run tests and verify with debug playground
