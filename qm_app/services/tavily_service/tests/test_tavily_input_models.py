"""
Unit tests for Tavily input models.

Tests the input dataclasses and their serialization methods.
"""

import pytest

from qm_app.services.tavily_service.models.tavily_input_models import (
    CrawlInput,
    ExtractInput,
    MapInput,
    ResearchInput,
    SearchInput,
)


class TestSearchInput:
    """Tests for SearchInput dataclass."""

    def test_to_request_dict_basic(self):
        """IM-01: SearchInput.to_request_dict() correct."""
        input_model = SearchInput(
            query="test query",
            search_depth="basic",
            max_results=5,
        )

        result = input_model.to_request_dict()

        assert result["query"] == "test query"
        assert result["search_depth"] == "basic"
        assert result["max_results"] == 5
        assert "include_domains" not in result
        assert "exclude_domains" not in result

    def test_to_request_dict_with_domains(self):
        """Test domains are included when provided."""
        input_model = SearchInput(
            query="test",
            include_domains=["example.com"],
            exclude_domains=["spam.com"],
        )

        result = input_model.to_request_dict()

        assert result["include_domains"] == ["example.com"]
        assert result["exclude_domains"] == ["spam.com"]

    def test_to_request_dict_with_time_range(self):
        """Test time range is included when provided."""
        input_model = SearchInput(
            query="test",
            time_range="week",
            start_date="2024-01-01",
            end_date="2024-12-31",
        )

        result = input_model.to_request_dict()

        assert result["time_range"] == "week"
        assert result["start_date"] == "2024-01-01"
        assert result["end_date"] == "2024-12-31"

    def test_empty_lists_excluded(self):
        """IM-04: Empty lists serialized correctly (excluded)."""
        input_model = SearchInput(
            query="test",
            include_domains=[],
            exclude_domains=[],
        )

        result = input_model.to_request_dict()

        assert "include_domains" not in result
        assert "exclude_domains" not in result

    def test_none_fields_excluded(self):
        """IM-05: Optional None fields excluded from dict."""
        input_model = SearchInput(
            query="test",
            time_range=None,
            country=None,
        )

        result = input_model.to_request_dict()

        assert "time_range" not in result
        assert "country" not in result


class TestExtractInput:
    """Tests for ExtractInput dataclass."""

    def test_to_request_dict_multiple_urls(self):
        """IM-02: ExtractInput with multiple URLs."""
        input_model = ExtractInput(
            urls=["https://example1.com", "https://example2.com"],
            extract_depth="advanced",
            format="text",
        )

        result = input_model.to_request_dict()

        assert len(result["urls"]) == 2
        assert result["extract_depth"] == "advanced"
        assert result["format"] == "text"

    def test_to_request_dict_with_query(self):
        """Test query is included when provided."""
        input_model = ExtractInput(
            urls=["https://example.com"],
            query="find pricing info",
        )

        result = input_model.to_request_dict()

        assert result["query"] == "find pricing info"

    def test_to_request_dict_without_query(self):
        """Test query is excluded when None."""
        input_model = ExtractInput(
            urls=["https://example.com"],
            query=None,
        )

        result = input_model.to_request_dict()

        assert "query" not in result


class TestCrawlInput:
    """Tests for CrawlInput dataclass."""

    def test_to_request_dict_all_fields(self):
        """IM-03: CrawlInput with all optional fields."""
        input_model = CrawlInput(
            url="https://docs.example.com",
            instructions="Find API documentation",
            max_depth=3,
            max_breadth=25,
            limit=100,
            extract_depth="advanced",
            select_paths=["/api/.*"],
            exclude_paths=["/blog/.*"],
            select_domains=["docs.example.com"],
            exclude_domains=["old.example.com"],
            allow_external=False,
        )

        result = input_model.to_request_dict()

        assert result["url"] == "https://docs.example.com"
        assert result["instructions"] == "Find API documentation"
        assert result["max_depth"] == 3
        assert result["select_paths"] == ["/api/.*"]
        assert result["exclude_domains"] == ["old.example.com"]
        assert result["allow_external"] is False

    def test_to_request_dict_minimal(self):
        """Test minimal CrawlInput."""
        input_model = CrawlInput(url="https://example.com")

        result = input_model.to_request_dict()

        assert result["url"] == "https://example.com"
        assert "instructions" not in result
        assert "select_paths" not in result


class TestMapInput:
    """Tests for MapInput dataclass."""

    def test_to_request_dict_basic(self):
        """Test MapInput serialization."""
        input_model = MapInput(
            url="https://docs.python.org",
            max_depth=2,
            limit=100,
        )

        result = input_model.to_request_dict()

        assert result["url"] == "https://docs.python.org"
        assert result["max_depth"] == 2
        assert result["limit"] == 100

    def test_to_request_dict_with_instructions(self):
        """Test MapInput with instructions."""
        input_model = MapInput(
            url="https://example.com",
            instructions="Find tutorial pages",
        )

        result = input_model.to_request_dict()

        assert result["instructions"] == "Find tutorial pages"


class TestResearchInput:
    """Tests for ResearchInput dataclass."""

    def test_to_request_dict_basic(self):
        """Test ResearchInput serialization."""
        input_model = ResearchInput(
            input="What are the latest AI developments?",
            model="pro",
        )

        result = input_model.to_request_dict()

        assert result["input"] == "What are the latest AI developments?"
        assert result["model"] == "pro"
        assert result["stream"] is False

    def test_to_request_dict_with_schema(self):
        """Test ResearchInput with output schema."""
        schema = {"type": "object", "properties": {"summary": {"type": "string"}}}
        input_model = ResearchInput(
            input="AI research",
            output_schema=schema,
        )

        result = input_model.to_request_dict()

        assert result["output_schema"] == schema

    def test_to_request_dict_without_schema(self):
        """Test schema excluded when None."""
        input_model = ResearchInput(
            input="AI research",
            output_schema=None,
        )

        result = input_model.to_request_dict()

        assert "output_schema" not in result
