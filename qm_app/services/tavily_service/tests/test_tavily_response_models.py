"""
Unit tests for Tavily response models.

Tests the Pydantic response models and their helper methods.
"""

import pytest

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


class TestSearchResponse:
    """Tests for SearchResponse model."""

    def test_parse_full_response(self):
        """RM-01: SearchResponse parses full response."""
        response = SearchResponse(
            query="test query",
            answer="This is the answer",
            results=[
                SearchResult(
                    title="Result 1",
                    url="https://example.com/1",
                    content="Content 1",
                    score=0.9,
                ),
                SearchResult(
                    title="Result 2",
                    url="https://example.com/2",
                    content="Content 2",
                    score=0.8,
                ),
            ],
            images=[
                SearchResultImage(url="https://example.com/img.jpg", description="Test image")
            ],
            response_time=1.5,
            request_id="req-123",
            usage=SearchUsage(credits=2),
        )

        assert response.query == "test query"
        assert response.answer == "This is the answer"
        assert response.result_count == 2
        assert len(response.images) == 1
        assert response.usage.credits == 2

    def test_get_top_urls(self):
        """Test get_top_urls method."""
        response = SearchResponse(
            query="test",
            results=[
                SearchResult(title=f"Result {i}", url=f"https://example.com/{i}", content="")
                for i in range(10)
            ],
        )

        urls = response.get_top_urls(3)

        assert len(urls) == 3
        assert urls[0] == "https://example.com/0"

    def test_get_combined_content(self):
        """Test get_combined_content method."""
        response = SearchResponse(
            query="test",
            results=[
                SearchResult(title="Result 1", url="https://example.com/1", content="Content 1"),
                SearchResult(title="Result 2", url="https://example.com/2", content="Content 2"),
            ],
        )

        combined = response.get_combined_content()

        assert "## Result 1" in combined
        assert "Content 1" in combined
        assert "---" in combined

    def test_empty_results(self):
        """RM-06: Empty results list handled."""
        response = SearchResponse(query="test", results=[])

        assert response.result_count == 0
        assert response.get_top_urls() == []
        assert response.get_combined_content() == ""

    def test_default_values(self):
        """RM-07: Missing optional fields use defaults."""
        response = SearchResponse(query="test")

        assert response.answer is None
        assert response.results == []
        assert response.images == []
        assert response.response_time == 0.0
        assert response.request_id is None
        assert response.usage is None


class TestExtractResponse:
    """Tests for ExtractResponse model."""

    def test_handles_failed_results(self):
        """RM-02: ExtractResponse handles failed_results."""
        response = ExtractResponse(
            results=[
                ExtractResult(url="https://example.com/1", raw_content="Content 1"),
            ],
            failed_results=[
                ExtractFailedResult(url="https://example.com/2", error="404 Not Found"),
            ],
        )

        assert response.success_count == 1
        assert response.failure_count == 1

    def test_get_content_by_url(self):
        """Test get_content_by_url method."""
        response = ExtractResponse(
            results=[
                ExtractResult(url="https://example.com/1", raw_content="Content 1"),
                ExtractResult(url="https://example.com/2", raw_content="Content 2"),
            ],
        )

        content = response.get_content_by_url("https://example.com/2")

        assert content == "Content 2"

    def test_get_content_by_url_not_found(self):
        """Test get_content_by_url returns None for missing URL."""
        response = ExtractResponse(results=[])

        content = response.get_content_by_url("https://missing.com")

        assert content is None


class TestCrawlResponse:
    """Tests for CrawlResponse model."""

    def test_get_urls(self):
        """RM-03: CrawlResponse.get_urls() works."""
        response = CrawlResponse(
            base_url="https://docs.example.com",
            results=[
                CrawlResult(url="https://docs.example.com/1", content="", depth=0),
                CrawlResult(url="https://docs.example.com/2", content="", depth=1),
            ],
        )

        urls = response.get_urls()

        assert len(urls) == 2
        assert "https://docs.example.com/1" in urls

    def test_filter_by_depth(self):
        """Test filter_by_depth method."""
        response = CrawlResponse(
            base_url="https://example.com",
            results=[
                CrawlResult(url="https://example.com/1", content="", depth=0),
                CrawlResult(url="https://example.com/2", content="", depth=1),
                CrawlResult(url="https://example.com/3", content="", depth=2),
            ],
        )

        filtered = response.filter_by_depth(1)

        assert len(filtered) == 2
        assert all(r.depth <= 1 for r in filtered)

    def test_page_count(self):
        """Test page_count property."""
        response = CrawlResponse(
            base_url="https://example.com",
            results=[CrawlResult(url=f"https://example.com/{i}", content="") for i in range(5)],
        )

        assert response.page_count == 5


class TestMapResponse:
    """Tests for MapResponse model."""

    def test_filter_by_path_pattern(self):
        """RM-04: MapResponse.filter_by_path_pattern()."""
        response = MapResponse(
            base_url="https://docs.python.org",
            results=[
                "https://docs.python.org/3/tutorial/index.html",
                "https://docs.python.org/3/library/index.html",
                "https://docs.python.org/3/reference/index.html",
            ],
        )

        filtered = response.filter_by_path_pattern("tutorial")

        assert len(filtered) == 1
        assert "tutorial" in filtered[0]

    def test_url_count(self):
        """Test url_count property."""
        response = MapResponse(
            base_url="https://example.com",
            results=["https://example.com/1", "https://example.com/2"],
        )

        assert response.url_count == 2


class TestResearchResponse:
    """Tests for ResearchResponse model."""

    def test_get_source_urls(self):
        """RM-05: ResearchResponse.get_source_urls()."""
        response = ResearchResponse(
            request_id="req-123",
            input="AI research",
            model="pro",
            content="Research report content",
            sources=[
                ResearchSource(title="Source 1", url="https://source1.com"),
                ResearchSource(title="Source 2", url="https://source2.com"),
            ],
        )

        urls = response.get_source_urls()

        assert len(urls) == 2
        assert "https://source1.com" in urls

    def test_source_count(self):
        """Test source_count property."""
        response = ResearchResponse(
            request_id="req-123",
            input="test",
            model="auto",
            sources=[
                ResearchSource(title="Source 1", url="https://source1.com"),
            ],
        )

        assert response.source_count == 1
