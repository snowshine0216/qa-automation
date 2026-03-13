"""
Unit tests for TavilyService.

Tests the main service with mocked SDK to avoid API calls.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from qm_app.services.tavily_service.exceptions import TavilyValidationError
from qm_app.services.tavily_service.models.tavily_input_models import (
    ExtractInput,
    SearchInput,
)
from qm_app.services.tavily_service.tavily_service import TavilyService


@pytest.fixture
def mock_config():
    """Create a mock TavilyConfig."""
    config = MagicMock()
    config.api_key = "test-api-key"
    config.base_url = "https://api.tavily.com"
    config.timeout_seconds = 60
    config.default_max_results = 10
    return config


@pytest.fixture
def mock_sdk_response():
    """Sample SDK response data."""
    return {
        "query": "test query",
        "answer": "This is the answer",
        "results": [
            {
                "title": "Result 1",
                "url": "https://example.com/1",
                "content": "Content 1",
                "score": 0.9,
            },
            {
                "title": "Result 2",
                "url": "https://example.com/2",
                "content": "Content 2",
                "score": 0.8,
            },
        ],
        "images": [],
        "response_time": 1.5,
        "request_id": "req-123",
    }


@pytest.fixture
def service(mock_config):
    """Create a TavilyService instance with mocked config."""
    TavilyService.reset_instance()
    
    with patch.object(TavilyService, "_load_config", return_value=mock_config):
        with patch("qm_app.services.tavily_service.tavily_service.AsyncTavilyClient"):
            service = TavilyService(config=mock_config)
            yield service
    
    TavilyService.reset_instance()


class TestTavilyServiceSearch:
    """Tests for search operations."""

    @pytest.mark.asyncio
    async def test_search_returns_response(self, service, mock_sdk_response):
        """TS-01: search() returns SearchResponse."""
        service._client.search = AsyncMock(return_value=mock_sdk_response)

        with patch(
            "qm_app.services.tavily_service.tavily_service.safe_cache_get",
            return_value=None,
        ):
            with patch(
                "qm_app.services.tavily_service.tavily_service.safe_cache_set"
            ):
                result = await service.search("test query")

        assert result.query == "test query"
        assert result.answer == "This is the answer"
        assert result.result_count == 2

    @pytest.mark.asyncio
    async def test_search_empty_query_raises(self, service):
        """TS-11: Empty query raises TavilyValidationError."""
        with pytest.raises(TavilyValidationError, match="Query cannot be empty"):
            await service.search("")

    @pytest.mark.asyncio
    async def test_search_whitespace_query_raises(self, service):
        """Test whitespace-only query raises validation error."""
        with pytest.raises(TavilyValidationError, match="Query cannot be empty"):
            await service.search("   ")

    @pytest.mark.asyncio
    async def test_search_with_cache_hit(self, service, mock_sdk_response):
        """TS-13: Cache hit returns cached response."""
        with patch(
            "qm_app.services.tavily_service.tavily_service.safe_cache_get",
            return_value=mock_sdk_response,
        ):
            result = await service.search("test query")

        # SDK should not be called
        service._client.search.assert_not_called()
        assert result.query == "test query"

    @pytest.mark.asyncio
    async def test_search_caches_result(self, service, mock_sdk_response):
        """TS-14: Cache miss calls SDK and caches result."""
        service._client.search = AsyncMock(return_value=mock_sdk_response)

        with patch(
            "qm_app.services.tavily_service.tavily_service.safe_cache_get",
            return_value=None,
        ) as mock_get:
            with patch(
                "qm_app.services.tavily_service.tavily_service.safe_cache_set"
            ) as mock_set:
                result = await service.search("test query")

        mock_get.assert_called_once()
        mock_set.assert_called_once()
        assert result.result_count == 2


class TestTavilyServiceExtract:
    """Tests for extract operations."""

    @pytest.mark.asyncio
    async def test_extract_single_url(self, service):
        """TS-02: extract() with single URL."""
        mock_response = {
            "results": [
                {
                    "url": "https://example.com",
                    "raw_content": "Extracted content",
                }
            ],
            "failed_results": [],
            "response_time": 1.0,
        }
        service._client.extract = AsyncMock(return_value=mock_response)

        with patch(
            "qm_app.services.tavily_service.tavily_service.safe_cache_get",
            return_value=None,
        ):
            with patch(
                "qm_app.services.tavily_service.tavily_service.safe_cache_set"
            ):
                result = await service.extract("https://example.com")

        assert result.success_count == 1
        assert result.results[0].url == "https://example.com"

    @pytest.mark.asyncio
    async def test_extract_multiple_urls(self, service):
        """TS-03: extract() with multiple URLs."""
        mock_response = {
            "results": [
                {"url": "https://example.com/1", "raw_content": "Content 1"},
                {"url": "https://example.com/2", "raw_content": "Content 2"},
            ],
            "failed_results": [],
            "response_time": 1.5,
        }
        service._client.extract = AsyncMock(return_value=mock_response)

        with patch(
            "qm_app.services.tavily_service.tavily_service.safe_cache_get",
            return_value=None,
        ):
            with patch(
                "qm_app.services.tavily_service.tavily_service.safe_cache_set"
            ):
                result = await service.extract(
                    ["https://example.com/1", "https://example.com/2"]
                )

        assert result.success_count == 2

    @pytest.mark.asyncio
    async def test_extract_empty_urls_raises(self, service):
        """TS-12: Empty URL list raises TavilyValidationError."""
        with pytest.raises(TavilyValidationError, match="At least one URL is required"):
            await service.extract([])


class TestTavilyServiceCrawl:
    """Tests for crawl operations."""

    @pytest.mark.asyncio
    async def test_crawl_returns_response(self, service):
        """TS-04: crawl() returns CrawlResponse."""
        mock_response = {
            "base_url": "https://docs.example.com",
            "results": [
                {
                    "url": "https://docs.example.com/index.html",
                    "content": "Index content",
                    "depth": 0,
                }
            ],
            "response_time": 5.0,
        }
        service._client.crawl = AsyncMock(return_value=mock_response)

        with patch(
            "qm_app.services.tavily_service.tavily_service.safe_cache_get",
            return_value=None,
        ):
            with patch(
                "qm_app.services.tavily_service.tavily_service.safe_cache_set"
            ):
                result = await service.crawl("https://docs.example.com")

        assert result.base_url == "https://docs.example.com"
        assert result.page_count == 1

    @pytest.mark.asyncio
    async def test_crawl_empty_url_raises(self, service):
        """Test empty URL raises validation error."""
        with pytest.raises(TavilyValidationError, match="URL cannot be empty"):
            await service.crawl("")


class TestTavilyServiceMap:
    """Tests for map operations."""

    @pytest.mark.asyncio
    async def test_map_returns_response(self, service):
        """TS-05: map() returns MapResponse."""
        mock_response = {
            "base_url": "https://docs.example.com",
            "results": [
                "https://docs.example.com/index.html",
                "https://docs.example.com/api.html",
            ],
            "response_time": 2.0,
        }
        service._client.map = AsyncMock(return_value=mock_response)

        with patch(
            "qm_app.services.tavily_service.tavily_service.safe_cache_get",
            return_value=None,
        ):
            with patch(
                "qm_app.services.tavily_service.tavily_service.safe_cache_set"
            ):
                result = await service.map("https://docs.example.com")

        assert result.url_count == 2

    @pytest.mark.asyncio
    async def test_map_handles_list_response(self, service):
        """Test map handles direct list response format."""
        # Some API versions return a list directly
        mock_response = [
            "https://example.com/1",
            "https://example.com/2",
        ]
        service._client.map = AsyncMock(return_value=mock_response)

        with patch(
            "qm_app.services.tavily_service.tavily_service.safe_cache_get",
            return_value=None,
        ):
            with patch(
                "qm_app.services.tavily_service.tavily_service.safe_cache_set"
            ):
                result = await service.map("https://example.com")

        assert result.url_count == 2


class TestTavilyServiceResearch:
    """Tests for research operations."""

    @pytest.mark.asyncio
    async def test_research_returns_response(self, service):
        """TS-06: research() returns ResearchResponse."""
        mock_response = {
            "request_id": "req-research-123",
            "status": "completed",
            "content": "Research report content",
            "sources": [
                {"title": "Source 1", "url": "https://source1.com"},
            ],
            "response_time": 30.0,
        }
        service._client.research = AsyncMock(return_value=mock_response)

        with patch(
            "qm_app.services.tavily_service.tavily_service.safe_cache_get",
            return_value=None,
        ):
            with patch(
                "qm_app.services.tavily_service.tavily_service.safe_cache_set"
            ):
                result = await service.research("AI developments")

        assert result.status == "completed"
        assert result.source_count == 1

    @pytest.mark.asyncio
    async def test_research_empty_topic_raises(self, service):
        """Test empty topic raises validation error."""
        with pytest.raises(TavilyValidationError, match="Topic cannot be empty"):
            await service.research("")


class TestTavilyServiceLifecycle:
    """Tests for service lifecycle."""

    def test_singleton_pattern(self, mock_config):
        """Test singleton pattern works."""
        TavilyService.reset_instance()
        
        with patch.object(TavilyService, "_load_config", return_value=mock_config):
            with patch("qm_app.services.tavily_service.tavily_service.AsyncTavilyClient"):
                service1 = TavilyService(config=mock_config)
                service2 = TavilyService(config=mock_config)
        
        assert service1 is service2
        TavilyService.reset_instance()

    def test_reset_instance(self, mock_config):
        """Test reset_instance clears singleton."""
        TavilyService.reset_instance()
        
        with patch.object(TavilyService, "_load_config", return_value=mock_config):
            with patch("qm_app.services.tavily_service.tavily_service.AsyncTavilyClient"):
                service1 = TavilyService(config=mock_config)
                TavilyService.reset_instance()
                service2 = TavilyService(config=mock_config)
        
        assert service1 is not service2
        TavilyService.reset_instance()

    @pytest.mark.asyncio
    async def test_context_manager(self, mock_config):
        """Test async context manager."""
        TavilyService.reset_instance()
        
        with patch.object(TavilyService, "_load_config", return_value=mock_config):
            with patch("qm_app.services.tavily_service.tavily_service.AsyncTavilyClient"):
                async with TavilyService(config=mock_config) as service:
                    assert service is not None
        
        TavilyService.reset_instance()
