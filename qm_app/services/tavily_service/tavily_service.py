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

from typing import Any, Callable, Dict, List, Optional, Tuple, TypeVar, Union

from tavily import AsyncTavilyClient

from qm_app.services.cache_service.cache_utils import (
    generate_cache_key,
    safe_cache_get,
    safe_cache_set,
)
from qm_app.services.tavily_service.exceptions import (
    TavilyCircuitBreakerError,
    TavilyValidationError,
)
from qm_app.services.tavily_service.models.tavily_config_models import TavilyConfig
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
    ExtractFailedResult,
    ExtractResponse,
    ExtractResult,
    MapResponse,
    ResearchResponse,
    ResearchSource,
    SearchResponse,
    SearchResult,
    SearchResultImage,
    SearchUsage,
)
from qm_app.utils.circuit_breaker import (
    async_circuit_breaker,
    create_circuit_breaker,
    register_circuit_breaker,
)
from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)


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
        api_base_url = (
            self.config.base_url
            if self.config.base_url != "https://api.tavily.com"
            else None
        )
        self._client = AsyncTavilyClient(
            api_key=self.config.api_key,
            api_base_url=api_base_url,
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
            cache_key = generate_cache_key(
                cache_prefix, *cache_key_args, **cache_key_kwargs
            )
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
            cache_key_kwargs={
                "depth": input.search_depth,
                "max_results": input.max_results,
            },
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
            log_message=(
                f"query='{input.query[:50]}...', "
                f"depth={input.search_depth}, max_results={input.max_results}"
            ),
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
            usage = SearchUsage(
                credits=data["usage"].get(
                    "credits_used", data["usage"].get("credits", 0)
                )
            )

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
            log_message=(
                f"urls={len(input.urls)}, "
                f"depth={input.extract_depth}, format={input.format}"
            ),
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
            log_message=(
                f"url='{input.url}', depth={input.max_depth}, "
                f"breadth={input.max_breadth}, limit={input.limit}"
            ),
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
            log_message=(
                f"url='{input.url}', depth={input.max_depth}, "
                f"breadth={input.max_breadth}, limit={input.limit}"
            ),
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
            import asyncio

            request_id = data["request_id"]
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
            if hasattr(self._client, "_client") and hasattr(
                self._client._client, "aclose"
            ):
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
                logger.debug(
                    "TavilyService: no explicit close method available on SDK client"
                )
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
