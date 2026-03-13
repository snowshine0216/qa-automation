"""
Unit Tests for Jira Service Tools

Tests for the Jira-specific function tools.
Moved from qm_app/services/qa_service/qa_defects_service/tests/test_standard_tools.py
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from dataclasses import dataclass
from typing import List, Optional

from qm_app.services.qa_service.qa_defects_service.models.qa_defects_tool_models import (
    JiraContentItem,
    BatchJiraContentResult,
)
from qm_app.services.shared.tool_helpers import invoke_tool


# =============================================================================
# TEST FIXTURES AND HELPERS
# =============================================================================


@dataclass
class MockJiraSearchResult:
    """Mock for JiraSearchResult from jira_search_service."""

    issue_keys: List[str]
    total: int
    has_more: bool = False
    start_at: int = 0
    jql_query: str = ""
    cached: bool = False


@dataclass
class MockJiraContentExtraction:
    """Mock for JiraContentExtraction from jira_content_service."""

    issue_key: str
    summary: str
    description: str
    comments: List
    pr_urls: List[str]
    success: bool
    error_message: Optional[str] = None
    # === NEW FIELDS ===
    status: Optional[str] = None
    priority: Optional[str] = None
    assignee: Optional[str] = None
    reporter: Optional[str] = None
    fix_versions: List[str] = None  # type: ignore
    labels: List[str] = None  # type: ignore
    resolution: Optional[str] = None
    issue_type: Optional[str] = None
    components: List[str] = None  # type: ignore

    def __post_init__(self):
        # Initialize list fields properly for dataclass
        if self.fix_versions is None:
            object.__setattr__(self, 'fix_versions', [])
        if self.labels is None:
            object.__setattr__(self, 'labels', [])
        if self.components is None:
            object.__setattr__(self, 'components', [])


@dataclass
class MockBatchExtractionResult:
    """Mock for BatchExtractionResult from jira_content_service."""

    total_issues: int
    successful_count: int
    failed_count: int
    results: List[MockJiraContentExtraction]
    processing_time_seconds: float = 0.0


@dataclass
class MockJiraComment:
    """Mock for JiraComment."""

    body: str


# =============================================================================
# TESTS: extract_issue_key_from_jira_url_tool (synchronous, no mocking needed)
# =============================================================================


class TestExtractIssueKeyFromJiraUrlTool:
    """Tests for extract_issue_key_from_jira_url_tool."""

    @pytest.mark.asyncio
    async def test_extract_from_browse_url(self):
        """Test extraction from standard /browse/ URL."""
        from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
            extract_issue_key_from_jira_url_tool,
        )

        result = await invoke_tool(
            extract_issue_key_from_jira_url_tool,
            url="https://jira.company.com/browse/BCDA-7997",
        )

        assert result.success is True
        assert result.issue_key == "BCDA-7997"
        assert result.original_url == "https://jira.company.com/browse/BCDA-7997"
        assert result.error_message is None

    @pytest.mark.asyncio
    async def test_extract_from_issues_url(self):
        """Test extraction from /issues/ URL."""
        from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
            extract_issue_key_from_jira_url_tool,
        )

        result = await invoke_tool(
            extract_issue_key_from_jira_url_tool,
            url="https://jira.company.com/issues/PROJ-123",
        )

        assert result.success is True
        assert result.issue_key == "PROJ-123"

    @pytest.mark.asyncio
    async def test_extract_from_query_parameter(self):
        """Test extraction from selectedIssue query parameter."""
        from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
            extract_issue_key_from_jira_url_tool,
        )

        result = await invoke_tool(
            extract_issue_key_from_jira_url_tool,
            url="https://jira.company.com/board?selectedIssue=TEST-456",
        )

        assert result.success is True
        assert result.issue_key == "TEST-456"

    @pytest.mark.asyncio
    async def test_extract_case_insensitive(self):
        """Test that extraction normalizes to uppercase."""
        from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
            extract_issue_key_from_jira_url_tool,
        )

        result = await invoke_tool(
            extract_issue_key_from_jira_url_tool,
            url="https://jira.company.com/browse/bcda-7997",
        )

        assert result.success is True
        assert result.issue_key == "BCDA-7997"

    @pytest.mark.asyncio
    async def test_extract_no_issue_key_found(self):
        """Test handling when no issue key is found."""
        from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
            extract_issue_key_from_jira_url_tool,
        )

        result = await invoke_tool(
            extract_issue_key_from_jira_url_tool,
            url="https://jira.company.com/dashboard",
        )

        assert result.success is False
        assert result.issue_key is None
        assert "No valid issue key found" in result.error_message

    @pytest.mark.asyncio
    async def test_extract_invalid_url(self):
        """Test handling of malformed URL."""
        from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
            extract_issue_key_from_jira_url_tool,
        )

        result = await invoke_tool(
            extract_issue_key_from_jira_url_tool,
            url="not-a-valid-url"
        )

        assert result.success is False
        assert result.issue_key is None


# =============================================================================
# TESTS: fetch_issue_keys_by_jql_tool
# =============================================================================


class TestFetchIssueKeysByJqlTool:
    """Tests for fetch_issue_keys_by_jql_tool."""

    @pytest.mark.asyncio
    async def test_fetch_success(self):
        """Test successful JQL search."""
        with patch(
            "qm_app.services.jira_service.tools.jql_search_tool.JiraSearchService"
        ) as MockService:
            # Arrange
            mock_instance = MagicMock()
            mock_instance.search_issues_async = AsyncMock(
                return_value=MockJiraSearchResult(
                    issue_keys=["BCDA-001", "BCDA-002", "BCDA-003"],
                    total=3,
                    has_more=False,
                )
            )
            MockService.return_value = mock_instance

            # Act
            from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
                fetch_issue_keys_by_jql_tool,
            )

            result = await invoke_tool(
                fetch_issue_keys_by_jql_tool, jql="project = BCDA")

            # Assert
            assert result.success is True
            assert result.issue_keys == ["BCDA-001", "BCDA-002", "BCDA-003"]
            assert result.total == 3
            assert result.truncated is False
            assert result.jql_query == "project = BCDA"

    @pytest.mark.asyncio
    async def test_fetch_with_max_results(self):
        """Test JQL search with max_results limit."""
        with patch(
            "qm_app.services.jira_service.tools.jql_search_tool.JiraSearchService"
        ) as MockService:
            # Arrange
            mock_instance = MagicMock()
            mock_instance.search_issues_async = AsyncMock(
                return_value=MockJiraSearchResult(
                    issue_keys=[
                        "BCDA-001",
                        "BCDA-002",
                        "BCDA-003",
                        "BCDA-004",
                        "BCDA-005",
                    ],
                    total=5,
                    has_more=False,
                )
            )
            MockService.return_value = mock_instance

            # Act
            from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
                fetch_issue_keys_by_jql,
            )

            result = await fetch_issue_keys_by_jql(
                jql="project = BCDA", max_results=3
            )

            # Assert
            assert result.success is True
            assert len(result.issue_keys) == 3
            assert result.truncated is True
            assert result.total == 5

    @pytest.mark.asyncio
    async def test_fetch_jql_too_long(self):
        """Test JQL length validation."""
        from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
            fetch_issue_keys_by_jql,
        )

        # Act - create JQL longer than 2000 chars
        long_jql = "x" * 2001
        result = await fetch_issue_keys_by_jql(jql=long_jql)

        # Assert
        assert result.success is False
        assert "too long" in result.error_message
        assert result.issue_keys == []

    @pytest.mark.asyncio
    async def test_fetch_service_error(self):
        """Test handling of service exceptions."""
        with patch(
            "qm_app.services.jira_service.tools.jql_search_tool.JiraSearchService"
        ) as MockService:
            # Arrange
            mock_instance = MagicMock()
            mock_instance.search_issues_async = AsyncMock(
                side_effect=Exception("Jira connection failed")
            )
            MockService.return_value = mock_instance

            # Act
            from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
                fetch_issue_keys_by_jql,
            )

            result = await fetch_issue_keys_by_jql(jql="project = BCDA")

            # Assert
            assert result.success is False
            assert "JQL search failed" in result.error_message
            assert result.issue_keys == []


# =============================================================================
# TESTS: batch_extract_jira_content_tool
# =============================================================================


class TestBatchExtractJiraContentTool:
    """Tests for batch_extract_jira_content_tool."""

    @pytest.mark.asyncio
    async def test_extract_success(self):
        """Test successful batch extraction."""
        with patch(
            "qm_app.services.jira_service.jira_content_service.JiraContentService"
        ) as MockService:
            # Arrange
            mock_extraction = MockJiraContentExtraction(
                issue_key="BCDA-001",
                summary="Test issue summary",
                description="Test description",
                comments=[MockJiraComment(body="Comment 1")],
                pr_urls=["https://github.com/org/repo/pull/123"],
                success=True,
            )
            mock_batch_result = MockBatchExtractionResult(
                total_issues=1,
                successful_count=1,
                failed_count=0,
                results=[mock_extraction],
            )

            mock_instance = MagicMock()
            mock_instance.extract_jira_content_batch_async = AsyncMock(
                return_value=mock_batch_result
            )
            mock_instance.get_jira_server_info = MagicMock(
                return_value={"baseUrl": "https://jira.example.com"}
            )
            MockService.return_value = mock_instance

            # Act
            from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
                batch_extract_jira_content_tool,
            )

            result = await invoke_tool(
                batch_extract_jira_content_tool, issue_keys=["BCDA-001"]
            )

            # Assert
            assert result.success is True
            assert result.total_requested == 1
            assert result.successful_count == 1
            assert result.failed_count == 0
            assert len(result.items) == 1
            assert result.items[0].issue_key == "BCDA-001"
            assert result.items[0].summary == "Test issue summary"
            assert result.items[0].comments == ["Comment 1"]
            assert result.items[0].pr_urls == ["https://github.com/org/repo/pull/123"]
            assert (
                "https://jira.example.com/browse/BCDA-001" in result.items[0].issue_link
            )
            assert result.all_pr_urls == ["https://github.com/org/repo/pull/123"]

    @pytest.mark.asyncio
    async def test_extract_empty_list(self):
        """Test extraction with empty issue list."""
        from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
            batch_extract_jira_content,
        )

        result = await batch_extract_jira_content(issue_keys=[])

        assert result.success is True
        assert result.total_requested == 0
        assert result.items == []

    @pytest.mark.asyncio
    async def test_extract_partial_failure(self):
        """Test extraction with some failed items."""
        with patch(
            "qm_app.services.jira_service.jira_content_service.JiraContentService"
        ) as MockService:
            # Arrange
            mock_extractions = [
                MockJiraContentExtraction(
                    issue_key="BCDA-001",
                    summary="Success",
                    description="",
                    comments=[],
                    pr_urls=[],
                    success=True,
                ),
                MockJiraContentExtraction(
                    issue_key="BCDA-002",
                    summary="",
                    description="",
                    comments=[],
                    pr_urls=[],
                    success=False,
                    error_message="Issue not found",
                ),
            ]
            mock_batch_result = MockBatchExtractionResult(
                total_issues=2,
                successful_count=1,
                failed_count=1,
                results=mock_extractions,
            )

            mock_instance = MagicMock()
            mock_instance.extract_jira_content_batch_async = AsyncMock(
                return_value=mock_batch_result
            )
            mock_instance.get_jira_server_info = MagicMock(
                return_value={"baseUrl": "https://jira.example.com"}
            )
            MockService.return_value = mock_instance

            # Act
            from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
                batch_extract_jira_content_tool,
            )

            result = await invoke_tool(
                batch_extract_jira_content_tool, issue_keys=["BCDA-001", "BCDA-002"]
            )

            # Assert
            assert result.success is True  # Batch succeeded even with partial failures
            assert result.successful_count == 1
            assert result.failed_count == 1
            assert len(result.items) == 2
            assert result.items[0].success is True
            assert result.items[1].success is False
            assert "Issue not found" in result.items[1].error_message

    @pytest.mark.asyncio
    async def test_extract_service_error(self):
        """Test handling of complete service failure."""
        with patch(
            "qm_app.services.jira_service.jira_content_service.JiraContentService"
        ) as MockService:
            # Arrange
            mock_instance = MagicMock()
            mock_instance.extract_jira_content_batch_async = AsyncMock(
                side_effect=Exception("Service unavailable")
            )
            MockService.return_value = mock_instance

            # Act
            from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
                batch_extract_jira_content_tool,
            )

            result = await invoke_tool(
                batch_extract_jira_content_tool, issue_keys=["BCDA-001", "BCDA-002"]
            )

            # Assert
            assert result.success is False
            assert "Batch extraction failed" in result.error_message
            assert result.failed_count == 2


# =============================================================================
# TESTS: batch_extract_jira_content_tool Enhanced Fields
# =============================================================================


class TestBatchExtractJiraContentToolEnhancedFields:
    """Tests for enhanced fields in batch_extract_jira_content_tool."""

    @pytest.mark.asyncio
    async def test_extract_with_all_metadata_fields(self):
        """Test that all metadata fields are extracted and mapped correctly."""
        with patch(
            "qm_app.services.jira_service.jira_content_service.JiraContentService"
        ) as MockService:
            # Arrange
            mock_extraction = MockJiraContentExtraction(
                issue_key="BCDA-001",
                summary="Test issue summary",
                description="Test description",
                comments=[MockJiraComment(body="Comment 1")],
                pr_urls=["https://github.com/org/repo/pull/123"],
                success=True,
                # New fields
                status="In Progress",
                priority="P1",
                assignee="john.doe",
                reporter="jane.smith",
                fix_versions=["2024.1", "2024.2"],
                labels=["ready-for-dev", "critical"],
                resolution=None,
                issue_type="Bug",
                components=["Backend", "API"],
            )
            mock_batch_result = MockBatchExtractionResult(
                total_issues=1,
                successful_count=1,
                failed_count=0,
                results=[mock_extraction],
            )

            mock_instance = MagicMock()
            mock_instance.extract_jira_content_batch_async = AsyncMock(
                return_value=mock_batch_result
            )
            mock_instance.get_jira_server_info = MagicMock(
                return_value={"baseUrl": "https://jira.example.com"}
            )
            MockService.return_value = mock_instance

            # Act
            from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
                batch_extract_jira_content_tool,
            )

            result = await invoke_tool(
                batch_extract_jira_content_tool, issue_keys=["BCDA-001"]
            )

            # Assert
            assert result.success is True
            item = result.items[0]
            assert item.status == "In Progress"
            assert item.priority == "P1"
            assert item.assignee == "john.doe"
            assert item.reporter == "jane.smith"
            assert item.fix_versions == ["2024.1", "2024.2"]
            assert item.labels == ["ready-for-dev", "critical"]
            assert item.resolution == ""  # None -> ""
            assert item.issue_type == "Bug"
            assert item.components == ["Backend", "API"]

    @pytest.mark.asyncio
    async def test_extract_with_missing_optional_fields(self):
        """Test that missing optional fields default to empty strings/lists."""
        with patch(
            "qm_app.services.jira_service.jira_content_service.JiraContentService"
        ) as MockService:
            # Arrange
            mock_extraction = MockJiraContentExtraction(
                issue_key="BCDA-002",
                summary="Minimal issue",
                description="",
                comments=[],
                pr_urls=[],
                success=True,
                # All new fields left as None/empty
            )
            mock_batch_result = MockBatchExtractionResult(
                total_issues=1,
                successful_count=1,
                failed_count=0,
                results=[mock_extraction],
            )

            mock_instance = MagicMock()
            mock_instance.extract_jira_content_batch_async = AsyncMock(
                return_value=mock_batch_result
            )
            mock_instance.get_jira_server_info = MagicMock(
                return_value={"baseUrl": "https://jira.example.com"}
            )
            MockService.return_value = mock_instance

            # Act
            from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
                batch_extract_jira_content,
            )

            result = await batch_extract_jira_content(
                issue_keys=["BCDA-002"]
            )

            # Assert - all new fields should have safe defaults
            item = result.items[0]
            assert item.status == ""
            assert item.priority == ""
            assert item.assignee == ""
            assert item.reporter == ""
            assert item.fix_versions == []
            assert item.labels == []
            assert item.resolution == ""
            assert item.issue_type == ""
            assert item.components == []

    @pytest.mark.asyncio
    async def test_extract_failed_item_has_empty_fields(self):
        """Test that failed extractions have empty metadata fields."""
        with patch(
            "qm_app.services.jira_service.jira_content_service.JiraContentService"
        ) as MockService:
            # Arrange
            mock_extraction = MockJiraContentExtraction(
                issue_key="BCDA-999",
                summary="",
                description="",
                comments=[],
                pr_urls=[],
                success=False,
                error_message="Issue not found",
            )
            mock_batch_result = MockBatchExtractionResult(
                total_issues=1,
                successful_count=0,
                failed_count=1,
                results=[mock_extraction],
            )

            mock_instance = MagicMock()
            mock_instance.extract_jira_content_batch_async = AsyncMock(
                return_value=mock_batch_result
            )
            mock_instance.get_jira_server_info = MagicMock(
                return_value={"baseUrl": "https://jira.example.com"}
            )
            MockService.return_value = mock_instance

            # Act
            from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
                batch_extract_jira_content,
            )

            result = await batch_extract_jira_content(
                issue_keys=["BCDA-999"]
            )

            # Assert
            item = result.items[0]
            assert item.success is False
            assert item.status == ""
            assert item.priority == ""
            assert item.assignee == ""
            assert item.reporter == ""
            assert item.fix_versions == []
            assert item.labels == []


# =============================================================================
# TESTS: Tool Output Models
# =============================================================================


class TestJiraToolOutputModels:
    """Tests for Jira tool output model properties and methods."""

    def test_batch_jira_content_result_properties(self):
        """Test BatchJiraContentResult computed properties."""
        result = BatchJiraContentResult(
            items=[
                JiraContentItem(issue_key="BCDA-001", summary="Success", success=True),
                JiraContentItem(
                    issue_key="BCDA-002",
                    summary="",
                    success=False,
                    error_message="Failed",
                ),
            ],
            total_requested=2,
            successful_count=1,
            failed_count=1,
        )

        assert len(result.successful_items) == 1
        assert len(result.failed_items) == 1
        assert result.successful_items[0].issue_key == "BCDA-001"
        assert result.failed_items[0].issue_key == "BCDA-002"
