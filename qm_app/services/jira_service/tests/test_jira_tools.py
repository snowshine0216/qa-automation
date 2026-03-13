"""
Tests for Jira Tools.

Test coverage for:
- fetch_issue_keys_by_jql
- batch_extract_jira_content
- extract_issue_key_from_jira_url

All tests use minimal mocking to ensure real behavior is tested.
The tests use the raw functions (without @function_tool decorator) for direct calling.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from qm_app.services.jira_service.tools import (
    # Raw functions for testing
    fetch_issue_keys_by_jql,
    batch_extract_jira_content,
    extract_issue_key_from_jira_url,
    # Models
    JqlSearchResult,
    JiraContentItem,
    BatchJiraContentResult,
    IssueKeyExtractResult,
)

# Import the internal helper functions for unit testing
from qm_app.services.jira_service.tools.jql_search_tool import (
    _validate_jql_length,
    _create_error_result,
    _apply_max_results_cap,
    _create_success_result,
    MAX_JQL_LENGTH,
)

from qm_app.services.jira_service.tools.content_extract_tool import (
    _create_empty_batch_result,
    _create_error_batch_result,
    _calculate_counts,
)

from qm_app.services.jira_service.tools.url_extract_tool import (
    _extract_issue_key_from_url,
    _try_extract_issue_key,
)


# =============================================================================
# JQL SEARCH TOOL TESTS
# =============================================================================


class TestValidateJqlLength:
    """Tests for _validate_jql_length pure function."""

    def test_valid_jql_returns_none(self):
        """Valid length JQL should return None (no error)."""
        jql = "project = TEST"
        result = _validate_jql_length(jql)
        assert result is None

    def test_exactly_max_length_returns_none(self):
        """JQL at exactly max length should be valid."""
        jql = "a" * MAX_JQL_LENGTH
        result = _validate_jql_length(jql)
        assert result is None

    def test_exceeds_max_length_returns_error(self):
        """JQL exceeding max length should return error message."""
        jql = "a" * (MAX_JQL_LENGTH + 1)
        result = _validate_jql_length(jql)
        assert result is not None
        assert "too long" in result
        assert str(MAX_JQL_LENGTH + 1) in result


class TestApplyMaxResultsCap:
    """Tests for _apply_max_results_cap pure function."""

    def test_no_cap_applied_when_none(self):
        """When max_results is None, return all keys unchanged."""
        keys = ["KEY-1", "KEY-2", "KEY-3"]
        result_keys, truncated = _apply_max_results_cap(keys, None)
        assert result_keys == keys
        assert truncated is False

    def test_no_truncation_when_within_limit(self):
        """When within limit, return all keys."""
        keys = ["KEY-1", "KEY-2"]
        result_keys, truncated = _apply_max_results_cap(keys, 5)
        assert result_keys == keys
        assert truncated is False

    def test_truncation_when_exceeds_limit(self):
        """When exceeds limit, truncate and mark as truncated."""
        keys = ["KEY-1", "KEY-2", "KEY-3", "KEY-4"]
        result_keys, truncated = _apply_max_results_cap(keys, 2)
        assert result_keys == ["KEY-1", "KEY-2"]
        assert truncated is True

    def test_exact_limit_no_truncation(self):
        """When exactly at limit, no truncation."""
        keys = ["KEY-1", "KEY-2"]
        result_keys, truncated = _apply_max_results_cap(keys, 2)
        assert result_keys == keys
        assert truncated is False


class TestCreateSuccessResult:
    """Tests for _create_success_result pure function."""

    def test_creates_correct_result(self):
        """Should create JqlSearchResult with correct fields."""
        result = _create_success_result(
            issue_keys=["KEY-1", "KEY-2"],
            total=10,
            truncated=True,
            jql="project = TEST",
        )
        assert result.issue_keys == ["KEY-1", "KEY-2"]
        assert result.total == 10
        assert result.truncated is True
        assert result.jql_query == "project = TEST"
        assert result.success is True
        assert result.error_message is None


class TestCreateErrorResult:
    """Tests for _create_error_result pure function."""

    def test_creates_correct_error_result(self):
        """Should create error JqlSearchResult."""
        result = _create_error_result("project = TEST", "Some error")
        assert result.issue_keys == []
        assert result.total == 0
        assert result.truncated is False
        assert result.jql_query == "project = TEST"
        assert result.success is False
        assert result.error_message == "Some error"


@pytest.mark.asyncio
class TestFetchIssueKeysByJql:
    """Integration tests for fetch_issue_keys_by_jql function."""

    async def test_jql_too_long_returns_error(self):
        """Should return error when JQL is too long."""
        long_jql = "a" * (MAX_JQL_LENGTH + 1)
        result = await fetch_issue_keys_by_jql(long_jql)
        assert result.success is False
        assert "too long" in result.error_message

    @patch("qm_app.services.jira_service.tools.jql_search_tool.JiraSearchService")
    async def test_valid_jql_returns_results(self, mock_service_class):
        """Should return issue keys from search service."""
        mock_service = MagicMock()
        mock_service_class.return_value = mock_service

        mock_result = MagicMock()
        mock_result.issue_keys = ["KEY-1", "KEY-2"]
        mock_result.total = 2
        mock_service.search_issues_async = AsyncMock(return_value=mock_result)

        result = await fetch_issue_keys_by_jql("project = TEST")

        assert result.success is True
        assert result.issue_keys == ["KEY-1", "KEY-2"]
        assert result.total == 2

    @patch("qm_app.services.jira_service.tools.jql_search_tool.JiraSearchService")
    async def test_max_results_caps_output(self, mock_service_class):
        """Should apply max_results cap to output."""
        mock_service = MagicMock()
        mock_service_class.return_value = mock_service

        mock_result = MagicMock()
        mock_result.issue_keys = ["KEY-1", "KEY-2", "KEY-3"]
        mock_result.total = 10
        mock_service.search_issues_async = AsyncMock(return_value=mock_result)

        result = await fetch_issue_keys_by_jql("project = TEST", max_results=2)

        assert result.success is True
        assert result.issue_keys == ["KEY-1", "KEY-2"]
        assert result.truncated is True

    @patch("qm_app.services.jira_service.tools.jql_search_tool.JiraSearchService")
    async def test_empty_results(self, mock_service_class):
        """Should handle empty JQL results."""
        mock_service = MagicMock()
        mock_service_class.return_value = mock_service

        mock_result = MagicMock()
        mock_result.issue_keys = []
        mock_result.total = 0
        mock_service.search_issues_async = AsyncMock(return_value=mock_result)

        result = await fetch_issue_keys_by_jql("project = NONEXISTENT")

        assert result.success is True
        assert result.issue_keys == []
        assert result.total == 0

    @patch("qm_app.services.jira_service.tools.jql_search_tool.JiraSearchService")
    async def test_service_exception_returns_error(self, mock_service_class):
        """Should return error result when service throws."""
        mock_service = MagicMock()
        mock_service_class.return_value = mock_service
        mock_service.search_issues_async = AsyncMock(
            side_effect=Exception("Connection failed")
        )

        result = await fetch_issue_keys_by_jql("project = TEST")

        assert result.success is False
        assert "Connection failed" in result.error_message


# =============================================================================
# CONTENT EXTRACT TOOL TESTS
# =============================================================================


class TestCreateEmptyBatchResult:
    """Tests for _create_empty_batch_result pure function."""

    def test_creates_empty_success_result(self):
        """Should create empty success result."""
        result = _create_empty_batch_result()
        assert result.items == []
        assert result.total_requested == 0
        assert result.successful_count == 0
        assert result.failed_count == 0
        assert result.all_pr_urls == []
        assert result.success is True
        assert result.error_message is None


class TestCreateErrorBatchResult:
    """Tests for _create_error_batch_result pure function."""

    def test_creates_error_result_with_counts(self):
        """Should create error result with correct counts."""
        result = _create_error_batch_result(5, "Batch failed")
        assert result.items == []
        assert result.total_requested == 5
        assert result.failed_count == 5
        assert result.success is False
        assert result.error_message == "Batch failed"


class TestCalculateCounts:
    """Tests for _calculate_counts pure function."""

    def test_counts_successful_and_failed(self):
        """Should correctly count successful and failed items."""
        items = [
            JiraContentItem(issue_key="KEY-1", summary="Test 1", success=True),
            JiraContentItem(issue_key="KEY-2", summary="Test 2", success=False),
            JiraContentItem(issue_key="KEY-3", summary="Test 3", success=True),
        ]
        successful, failed = _calculate_counts(items)
        assert successful == 2
        assert failed == 1

    def test_all_successful(self):
        """Should handle all successful items."""
        items = [
            JiraContentItem(issue_key="KEY-1", summary="Test 1", success=True),
            JiraContentItem(issue_key="KEY-2", summary="Test 2", success=True),
        ]
        successful, failed = _calculate_counts(items)
        assert successful == 2
        assert failed == 0

    def test_empty_list(self):
        """Should handle empty list."""
        successful, failed = _calculate_counts([])
        assert successful == 0
        assert failed == 0


@pytest.mark.asyncio
class TestBatchExtractJiraContent:
    """Integration tests for batch_extract_jira_content function."""

    async def test_empty_issue_keys_returns_empty_result(self):
        """Should return empty success result for empty input."""
        result = await batch_extract_jira_content([])
        assert result.success is True
        assert result.items == []
        assert result.total_requested == 0

    @patch("qm_app.services.jira_service.tools.content_extract_tool.JiraContentService")
    async def test_single_issue_extraction(self, mock_service_class):
        """Should extract content for a single issue."""
        mock_service = MagicMock()
        mock_service_class.return_value = mock_service
        mock_service.get_jira_server_info.return_value = {"baseUrl": "https://jira.test"}

        mock_extraction = MagicMock()
        mock_extraction.issue_key = "KEY-1"
        mock_extraction.summary = "Test Issue"
        mock_extraction.description = "Description"
        mock_extraction.status = "Open"
        mock_extraction.priority = "High"
        mock_extraction.comments = []
        mock_extraction.pr_urls = ["https://github.com/org/repo/pull/1"]
        mock_extraction.success = True
        mock_extraction.assignee = "user1"
        mock_extraction.reporter = "user2"
        mock_extraction.fix_versions = ["v1.0"]
        mock_extraction.labels = ["bug"]
        mock_extraction.resolution = ""
        mock_extraction.issue_type = "Bug"
        mock_extraction.components = ["Core"]

        mock_batch_result = MagicMock()
        mock_batch_result.results = [mock_extraction]
        mock_service.extract_jira_content_batch_async = AsyncMock(
            return_value=mock_batch_result
        )

        result = await batch_extract_jira_content(["KEY-1"])

        assert result.success is True
        assert len(result.items) == 1
        assert result.items[0].issue_key == "KEY-1"
        assert result.items[0].summary == "Test Issue"
        assert result.items[0].success is True

    @patch("qm_app.services.jira_service.tools.content_extract_tool.JiraContentService")
    async def test_mixed_results(self, mock_service_class):
        """Should handle mixed success/failure results."""
        mock_service = MagicMock()
        mock_service_class.return_value = mock_service
        mock_service.get_jira_server_info.return_value = {"baseUrl": "https://jira.test"}

        mock_success = MagicMock()
        mock_success.issue_key = "KEY-1"
        mock_success.summary = "Test"
        mock_success.description = ""
        mock_success.status = "Open"
        mock_success.priority = "High"
        mock_success.comments = []
        mock_success.pr_urls = []
        mock_success.success = True
        mock_success.assignee = ""
        mock_success.reporter = ""
        mock_success.fix_versions = []
        mock_success.labels = []
        mock_success.resolution = ""
        mock_success.issue_type = "Bug"
        mock_success.components = []

        mock_failure = MagicMock()
        mock_failure.issue_key = "KEY-2"
        mock_failure.success = False
        mock_failure.error_message = "Not found"

        mock_batch_result = MagicMock()
        mock_batch_result.results = [mock_success, mock_failure]
        mock_service.extract_jira_content_batch_async = AsyncMock(
            return_value=mock_batch_result
        )

        result = await batch_extract_jira_content(["KEY-1", "KEY-2"])

        assert result.success is True
        assert result.successful_count == 1
        assert result.failed_count == 1


# =============================================================================
# URL EXTRACT TOOL TESTS
# =============================================================================


class TestExtractIssueKeyFromUrl:
    """Tests for _extract_issue_key_from_url pure function."""

    def test_browse_url(self):
        """Should extract from /browse/ URL."""
        url = "https://jira.test/browse/PROJ-123"
        result = _extract_issue_key_from_url(url)
        assert result == "PROJ-123"

    def test_issues_url(self):
        """Should extract from /issues/ URL."""
        url = "https://jira.test/issues/PROJ-456"
        result = _extract_issue_key_from_url(url)
        assert result == "PROJ-456"

    def test_selected_issue_param(self):
        """Should extract from selectedIssue query param."""
        url = "https://jira.test/board?selectedIssue=PROJ-789"
        result = _extract_issue_key_from_url(url)
        assert result == "PROJ-789"

    def test_lowercase_gets_uppercased(self):
        """Should uppercase lowercase issue keys."""
        url = "https://jira.test/browse/proj-123"
        result = _extract_issue_key_from_url(url)
        assert result == "PROJ-123"

    def test_no_match_returns_none(self):
        """Should return None for non-matching URL."""
        url = "https://jira.test/something/else"
        result = _extract_issue_key_from_url(url)
        assert result is None

    def test_multi_digit_project(self):
        """Should handle projects with numbers."""
        url = "https://jira.test/browse/PROJ2-999"
        result = _extract_issue_key_from_url(url)
        assert result == "PROJ2-999"


class TestTryExtractIssueKey:
    """Tests for _try_extract_issue_key pure function."""

    def test_success_returns_key_and_no_error(self):
        """Successful extraction returns key and None error."""
        url = "https://jira.test/browse/KEY-123"
        key, error = _try_extract_issue_key(url)
        assert key == "KEY-123"
        assert error is None

    def test_failure_returns_none_and_error(self):
        """Failed extraction returns None and error message."""
        url = "https://invalid.url/nothing"
        key, error = _try_extract_issue_key(url)
        assert key is None
        assert error is not None
        assert "No valid issue key" in error


class TestExtractIssueKeyFromJiraUrl:
    """Integration tests for extract_issue_key_from_jira_url function."""

    def test_browse_url_success(self):
        """Should successfully extract from browse URL."""
        result = extract_issue_key_from_jira_url(
            "https://company.atlassian.net/browse/BCDA-7997"
        )
        assert result.success is True
        assert result.issue_key == "BCDA-7997"
        assert result.original_url == "https://company.atlassian.net/browse/BCDA-7997"
        assert result.error_message is None

    def test_issues_url_success(self):
        """Should successfully extract from issues URL."""
        result = extract_issue_key_from_jira_url(
            "https://jira.test/issues/PROJ-123"
        )
        assert result.success is True
        assert result.issue_key == "PROJ-123"

    def test_selected_issue_param_success(self):
        """Should successfully extract from query param."""
        result = extract_issue_key_from_jira_url(
            "https://jira.test/board?selectedIssue=PROJ-456"
        )
        assert result.success is True
        assert result.issue_key == "PROJ-456"

    def test_invalid_url_returns_error(self):
        """Should return error for invalid URL."""
        result = extract_issue_key_from_jira_url(
            "https://not-a-jira-url.com/page"
        )
        assert result.success is False
        assert result.issue_key is None
        assert "No valid issue key" in result.error_message

    def test_lowercase_key_uppercased(self):
        """Should uppercase lowercase keys."""
        result = extract_issue_key_from_jira_url(
            "https://jira.test/browse/bcda-1234"
        )
        assert result.success is True
        assert result.issue_key == "BCDA-1234"


# =============================================================================
# MODEL TESTS
# =============================================================================


class TestJqlSearchResult:
    """Tests for JqlSearchResult model."""

    def test_successful_result(self):
        """Should create valid success result."""
        result = JqlSearchResult(
            issue_keys=["KEY-1"],
            total=1,
            truncated=False,
            jql_query="project = TEST",
            success=True,
        )
        assert result.success is True
        assert len(result.issue_keys) == 1

    def test_error_result(self):
        """Should create valid error result."""
        result = JqlSearchResult(
            issue_keys=[],
            total=0,
            truncated=False,
            jql_query="invalid",
            success=False,
            error_message="Parse error",
        )
        assert result.success is False
        assert result.error_message == "Parse error"


class TestBatchJiraContentResult:
    """Tests for BatchJiraContentResult model."""

    def test_successful_items_property(self):
        """Should filter successful items."""
        result = BatchJiraContentResult(
            items=[
                JiraContentItem(issue_key="KEY-1", summary="Test", success=True),
                JiraContentItem(issue_key="KEY-2", summary="Test", success=False),
            ],
            total_requested=2,
            successful_count=1,
            failed_count=1,
        )
        assert len(result.successful_items) == 1
        assert result.successful_items[0].issue_key == "KEY-1"

    def test_failed_items_property(self):
        """Should filter failed items."""
        result = BatchJiraContentResult(
            items=[
                JiraContentItem(issue_key="KEY-1", summary="Test", success=True),
                JiraContentItem(issue_key="KEY-2", summary="Test", success=False),
            ],
            total_requested=2,
            successful_count=1,
            failed_count=1,
        )
        assert len(result.failed_items) == 1
        assert result.failed_items[0].issue_key == "KEY-2"


class TestIssueKeyExtractResult:
    """Tests for IssueKeyExtractResult model."""

    def test_success_result(self):
        """Should create valid success result."""
        result = IssueKeyExtractResult(
            issue_key="KEY-123",
            original_url="https://jira.test/browse/KEY-123",
            success=True,
        )
        assert result.issue_key == "KEY-123"
        assert result.success is True

    def test_error_result(self):
        """Should create valid error result."""
        result = IssueKeyExtractResult(
            issue_key=None,
            original_url="invalid",
            success=False,
            error_message="No key found",
        )
        assert result.issue_key is None
        assert result.success is False
        assert result.error_message == "No key found"
