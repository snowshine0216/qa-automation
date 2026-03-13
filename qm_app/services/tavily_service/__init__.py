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

from qm_app.services.tavily_service.exceptions import (
    # Aliases
    TavilyAuthError,
    TavilyBadRequestError,
    # Custom exceptions
    TavilyCircuitBreakerError,
    TavilyRateLimitError,
    TavilyServiceError,
    TavilyValidationError,
)
from qm_app.services.tavily_service.models.tavily_input_models import (
    CrawlInput,
    ExtractInput,
    MapInput,
    ResearchInput,
    SearchInput,
)
from qm_app.services.tavily_service.models.tavily_response_models import (
    CrawlResponse,
    CrawlResult,
    ExtractResponse,
    ExtractResult,
    MapResponse,
    ResearchResponse,
    SearchResponse,
    SearchResult,
)
from qm_app.services.tavily_service.tavily_service import (
    TavilyService,
    get_tavily_service,
)
from qm_app.services.tavily_service.tools import (
    tavily_crawl,
    tavily_extract,
    tavily_map,
    tavily_research,
    tavily_search,
)

# Note: SDK exceptions are available from exceptions module but not exported
# Tool wrappers are available by importing directly from individual tool modules:
#   from qm_app.services.tavily_service.tools.search_tool import tavily_search_tool
# at top level to avoid confusion. Import them explicitly if needed:
#   from qm_app.services.tavily_service.exceptions import (
#       MissingAPIKeyError, InvalidAPIKeyError, UsageLimitExceededError,
#       BadRequestError, ForbiddenError, TavilyTimeoutError,
#   )

__all__ = [
    # Service
    "TavilyService",
    "get_tavily_service",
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
    # Tool Functions (base async functions)
    "tavily_search",
    "tavily_extract",
    "tavily_crawl",
    "tavily_map",
    "tavily_research",
]
