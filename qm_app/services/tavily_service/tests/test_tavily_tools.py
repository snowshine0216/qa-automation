"""
Unit tests for Tavily tool wrappers.

Tests the tool functions that wrap the TavilyService.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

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
from qm_app.services.tavily_service.tools.crawl_tool import tavily_crawl
from qm_app.services.tavily_service.tools.extract_tool import tavily_extract
from qm_app.services.tavily_service.tools.map_tool import tavily_map
from qm_app.services.tavily_service.tools.research_tool import tavily_research
from qm_app.services.tavily_service.tools.search_tool import tavily_search


@pytest.fixture
def mock_service():
    """Create a mock TavilyService."""
    return MagicMock()


class TestSearchTool:
    """Tests for tavily_search."""

    @pytest.mark.asyncio
    async def test_search_tool_works(self, mock_service):
        """TT-01: tavily_search() works."""
        mock_response = SearchResponse(
            query="AI news",
            results=[
                SearchResult(title="Result 1", url="https://example.com", content="Content")
            ],
        )
        mock_service.search_with_options = AsyncMock(return_value=mock_response)

        with patch(
            "qm_app.services.tavily_service.tools.search_tool.get_tavily_service",
            return_value=mock_service,
        ):
            result = await tavily_search("AI news")

        assert result.query == "AI news"
        assert result.result_count == 1

    @pytest.mark.asyncio
    async def test_search_tool_caps_max_results(self, mock_service):
        """Test max_results is capped at 20."""
        mock_service.search_with_options = AsyncMock(
            return_value=SearchResponse(query="test", results=[])
        )

        with patch(
            "qm_app.services.tavily_service.tools.search_tool.get_tavily_service",
            return_value=mock_service,
        ):
            await tavily_search("test", max_results=100)

        # Check that the input model had capped max_results
        call_args = mock_service.search_with_options.call_args
        assert call_args[0][0].max_results == 20


class TestExtractTool:
    """Tests for tavily_extract."""

    @pytest.mark.asyncio
    async def test_extract_tool_works(self, mock_service):
        """TT-02: tavily_extract() works."""
        mock_response = ExtractResponse(
            results=[ExtractResult(url="https://example.com", raw_content="Content")]
        )
        mock_service.extract_with_options = AsyncMock(return_value=mock_response)

        with patch(
            "qm_app.services.tavily_service.tools.extract_tool.get_tavily_service",
            return_value=mock_service,
        ):
            result = await tavily_extract(["https://example.com"])

        assert result.success_count == 1

    @pytest.mark.asyncio
    async def test_extract_tool_limits_urls(self, mock_service):
        """TT-02: tavily_extract() limits URLs to 10."""
        mock_service.extract_with_options = AsyncMock(
            return_value=ExtractResponse(results=[])
        )
        urls = [f"https://example.com/{i}" for i in range(15)]

        with patch(
            "qm_app.services.tavily_service.tools.extract_tool.get_tavily_service",
            return_value=mock_service,
        ):
            await tavily_extract(urls)

        # Check that only 10 URLs were passed
        call_args = mock_service.extract_with_options.call_args
        assert len(call_args[0][0].urls) == 10


class TestCrawlTool:
    """Tests for tavily_crawl."""

    @pytest.mark.asyncio
    async def test_crawl_tool_works(self, mock_service):
        """TT-03: tavily_crawl() works."""
        mock_response = CrawlResponse(
            base_url="https://docs.example.com",
            results=[CrawlResult(url="https://docs.example.com", content="Content")],
        )
        mock_service.crawl_with_options = AsyncMock(return_value=mock_response)

        with patch(
            "qm_app.services.tavily_service.tools.crawl_tool.get_tavily_service",
            return_value=mock_service,
        ):
            result = await tavily_crawl("https://docs.example.com")

        assert result.page_count == 1

    @pytest.mark.asyncio
    async def test_crawl_tool_caps_limits(self, mock_service):
        """TT-03: tavily_crawl() caps limits."""
        mock_service.crawl_with_options = AsyncMock(
            return_value=CrawlResponse(base_url="", results=[])
        )

        with patch(
            "qm_app.services.tavily_service.tools.crawl_tool.get_tavily_service",
            return_value=mock_service,
        ):
            await tavily_crawl(
                "https://example.com",
                max_depth=10,  # Should be capped to 5
                limit=500,  # Should be capped to 200
            )

        call_args = mock_service.crawl_with_options.call_args
        assert call_args[0][0].max_depth == 5
        assert call_args[0][0].limit == 200


class TestMapTool:
    """Tests for tavily_map."""

    @pytest.mark.asyncio
    async def test_map_tool_works(self, mock_service):
        """TT-04: tavily_map() works."""
        mock_response = MapResponse(
            base_url="https://docs.example.com",
            results=["https://docs.example.com/1", "https://docs.example.com/2"],
        )
        mock_service.map_with_options = AsyncMock(return_value=mock_response)

        with patch(
            "qm_app.services.tavily_service.tools.map_tool.get_tavily_service",
            return_value=mock_service,
        ):
            result = await tavily_map("https://docs.example.com")

        assert result.url_count == 2

    @pytest.mark.asyncio
    async def test_map_tool_caps_limits(self, mock_service):
        """TT-04: tavily_map() caps limits."""
        mock_service.map_with_options = AsyncMock(
            return_value=MapResponse(base_url="", results=[])
        )

        with patch(
            "qm_app.services.tavily_service.tools.map_tool.get_tavily_service",
            return_value=mock_service,
        ):
            await tavily_map(
                "https://example.com",
                max_depth=10,  # Should be capped to 5
                limit=500,  # Should be capped to 100
            )

        call_args = mock_service.map_with_options.call_args
        assert call_args[0][0].max_depth == 5
        assert call_args[0][0].limit == 100


class TestResearchTool:
    """Tests for tavily_research."""

    @pytest.mark.asyncio
    async def test_research_tool_works(self, mock_service):
        """TT-05: tavily_research() works."""
        mock_response = ResearchResponse(
            request_id="req-123",
            input="AI trends",
            model="auto",
            content="Research report",
        )
        mock_service.research_with_options = AsyncMock(return_value=mock_response)

        with patch(
            "qm_app.services.tavily_service.tools.research_tool.get_tavily_service",
            return_value=mock_service,
        ):
            result = await tavily_research("AI trends")

        assert result.content == "Research report"

    @pytest.mark.asyncio
    async def test_research_tool_with_schema(self, mock_service):
        """Test research tool with output schema."""
        mock_response = ResearchResponse(
            request_id="req-123",
            input="test",
            model="pro",
            content="{}",
        )
        mock_service.research_with_options = AsyncMock(return_value=mock_response)
        schema = {"type": "object", "properties": {"summary": {"type": "string"}}}

        with patch(
            "qm_app.services.tavily_service.tools.research_tool.get_tavily_service",
            return_value=mock_service,
        ):
            await tavily_research("test", model="pro", output_schema=schema)

        call_args = mock_service.research_with_options.call_args
        assert call_args[0][0].model == "pro"
        assert call_args[0][0].output_schema == schema
