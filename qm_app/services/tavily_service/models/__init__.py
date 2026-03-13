"""
Tavily Service - Data Models

This package contains all Pydantic and dataclass models for the Tavily service:
- Configuration models (frozen dataclasses)
- Input models (frozen dataclasses for complex parameters)
- Response models (Pydantic BaseModel for API responses)
"""

from qm_app.services.tavily_service.models.tavily_config_models import (
    TavilyConfig,
    TavilySearchConfig,
    TavilyExtractConfig,
    TavilyCrawlConfig,
    TavilyMapConfig,
    TavilyResearchConfig,
    TavilyCircuitBreakerConfig,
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
    TavilyErrorResponse,
)

__all__ = [
    # Config models
    "TavilyConfig",
    "TavilySearchConfig",
    "TavilyExtractConfig",
    "TavilyCrawlConfig",
    "TavilyMapConfig",
    "TavilyResearchConfig",
    "TavilyCircuitBreakerConfig",
    # Input models
    "SearchInput",
    "ExtractInput",
    "CrawlInput",
    "MapInput",
    "ResearchInput",
    # Response models
    "SearchResponse",
    "SearchResult",
    "SearchResultImage",
    "SearchUsage",
    "ExtractResponse",
    "ExtractResult",
    "ExtractFailedResult",
    "CrawlResponse",
    "CrawlResult",
    "MapResponse",
    "ResearchResponse",
    "ResearchSource",
    "TavilyErrorResponse",
]
