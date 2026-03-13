"""
Unit tests for Jira Activity Summary data models.

Tests:
- JiraActivitySummaryRequest: Validation and serialization
- JiraIssueActivity: Immutability and LLM context formatting
- UserJiraActivity: Aggregation and computed properties
- IssueCategory: Enum values

Run tests:
    pytest qm_app/services/jira_service/tests/test_jira_activity_summary_models.py -v
"""

import pytest
from datetime import datetime

from qm_app.services.jira_service.models.jira_activity_summary_models import (
    JiraActivitySummaryRequest,
    JiraIssueActivity,
    UserJiraActivity,
    IssueCategory
)


class TestJiraActivitySummaryRequest:
    """Tests for JiraActivitySummaryRequest model."""

    def test_default_initialization(self):
        """Verify request initializes with None defaults."""
        request = JiraActivitySummaryRequest()
        assert request.start_time is None
        assert request.end_time is None
        assert request.user_list is None
        assert request.timezone == 'UTC'

    def test_custom_parameters(self):
        """Verify request accepts custom parameters."""
        request = JiraActivitySummaryRequest(
            start_time=datetime(2026, 1, 1),
            end_time=datetime(2026, 1, 10),
            user_list=["user@example.com"],
            timezone='America/New_York'
        )
        assert request.start_time.day == 1
        assert request.end_time.day == 10
        assert len(request.user_list) == 1
        assert request.timezone == 'America/New_York'

    def test_invalid_time_range_raises_error(self):
        """Verify error when end_time < start_time."""
        with pytest.raises(ValueError) as exc_info:
            JiraActivitySummaryRequest(
                start_time=datetime(2026, 1, 10),
                end_time=datetime(2026, 1, 1)  # Before start
            )
        assert "end_time must be >= start_time" in str(exc_info.value)

    def test_to_dict_serialization(self):
        """Verify to_dict output."""
        request = JiraActivitySummaryRequest(
            start_time=datetime(2026, 1, 1),
            end_time=datetime(2026, 1, 10),
            timezone='UTC'
        )
        result = request.to_dict()
        assert "2026-01-01" in result['start_time']
        assert result['timezone'] == 'UTC'

    def test_same_time_is_valid(self):
        """Verify request is valid when start_time equals end_time."""
        same_time = datetime(2026, 1, 15, 10, 30, 0)
        request = JiraActivitySummaryRequest(
            start_time=same_time,
            end_time=same_time
        )
        assert request.start_time == request.end_time


class TestIssueCategory:
    """Tests for IssueCategory enum."""

    def test_enum_values(self):
        """Verify enum has correct values."""
        assert IssueCategory.NON_CUSTOMER.value == "non_customer"
        assert IssueCategory.CUSTOMER.value == "customer"

    def test_enum_from_value(self):
        """Verify enum can be created from value."""
        assert IssueCategory("non_customer") == IssueCategory.NON_CUSTOMER
        assert IssueCategory("customer") == IssueCategory.CUSTOMER


class TestJiraIssueActivity:
    """Tests for JiraIssueActivity model."""

    def test_frozen_immutability(self):
        """Verify dataclass is immutable (frozen=True)."""
        issue = JiraIssueActivity(
            issue_key="PROJ-123",
            summary="Test Issue"
        )
        with pytest.raises(Exception):  # FrozenInstanceError
            issue.issue_key = "PROJ-456"

    def test_default_values(self):
        """Verify default values are set correctly."""
        issue = JiraIssueActivity(issue_key="PROJ-123", summary="Test")
        assert issue.reporter == ""
        assert issue.assignee == ""
        assert issue.description is None
        assert issue.status == ""
        assert issue.is_closed is False
        assert issue.category == IssueCategory.NON_CUSTOMER
        assert issue.latest_update is None
        assert issue.user_comments == ()
        assert issue.updated_at is None

    def test_default_category_is_non_customer(self):
        """Verify default category is NON_CUSTOMER."""
        issue = JiraIssueActivity(issue_key="PROJ-123", summary="Test")
        assert issue.category == IssueCategory.NON_CUSTOMER

    def test_to_llm_context_with_latest_update(self):
        """Verify to_llm_context uses latest_update when available."""
        issue = JiraIssueActivity(
            issue_key="PROJ-123",
            summary="Test Issue",
            status="Open",
            description="Long description that should not appear...",
            latest_update="Resolution: Fixed in build 123"
        )
        context = issue.to_llm_context()
        assert "Resolution: Fixed" in context
        assert "PROJ-123" in context
        assert "Test Issue" in context
        assert "Open" in context

    def test_to_llm_context_with_description_fallback(self):
        """Verify to_llm_context uses description when latest_update is None."""
        issue = JiraIssueActivity(
            issue_key="PROJ-123",
            summary="Test Issue",
            status="Open",
            description="This is the description"
        )
        context = issue.to_llm_context()
        assert "Description:" in context
        assert "This is the description" in context

    def test_to_llm_context_truncates_description(self):
        """Verify description truncation in LLM context."""
        long_desc = "A" * 3000
        issue = JiraIssueActivity(
            issue_key="PROJ-123",
            summary="Test Issue",
            description=long_desc
        )
        context = issue.to_llm_context(max_description_length=100)
        assert len(context) < 3000
        assert "..." in context

    def test_to_llm_context_with_comments(self):
        """Verify comments are included in LLM context."""
        issue = JiraIssueActivity(
            issue_key="PROJ-123",
            summary="Test Issue",
            status="Open",
            user_comments=("Comment 1", "Comment 2", "Comment 3")
        )
        context = issue.to_llm_context()
        assert "User Comments (3):" in context
        assert "Comment 1" in context
        assert "Comment 2" in context
        assert "Comment 3" in context

    def test_to_llm_context_limits_comments_to_three(self):
        """Verify only first 3 comments are included."""
        issue = JiraIssueActivity(
            issue_key="PROJ-123",
            summary="Test Issue",
            status="Open",
            user_comments=("C1", "C2", "C3", "C4", "C5")
        )
        context = issue.to_llm_context()
        assert "C1" in context
        assert "C2" in context
        assert "C3" in context
        assert "C4" not in context
        assert "C5" not in context

    def test_to_dict_serialization(self):
        """Verify to_dict produces valid output."""
        issue = JiraIssueActivity(
            issue_key="PROJ-123",
            summary="Test Issue",
            status="Open",
            is_closed=False,
            category=IssueCategory.CUSTOMER,
            user_comments=("Comment 1", "Comment 2")
        )
        result = issue.to_dict()
        assert result['issue_key'] == "PROJ-123"
        assert result['category'] == "customer"
        assert len(result['user_comments']) == 2


class TestUserJiraActivity:
    """Tests for UserJiraActivity model."""

    def test_counts_are_correct(self):
        """Verify issue counts are calculated correctly."""
        activity = UserJiraActivity(
            user_email="user@example.com",
            non_customer_issues=(
                JiraIssueActivity(issue_key="PROJ-1", summary="Issue 1"),
                JiraIssueActivity(issue_key="PROJ-2", summary="Issue 2"),
            ),
            customer_issues=(
                JiraIssueActivity(
                    issue_key="PROJ-3", 
                    summary="Issue 3", 
                    category=IssueCategory.CUSTOMER
                ),
            )
        )
        assert activity.non_customer_count == 2
        assert activity.customer_count == 1
        assert activity.total_issues == 3

    def test_rca_count_calculation(self):
        """Verify RCA count is calculated from latest_update."""
        activity = UserJiraActivity(
            user_email="user@example.com",
            customer_issues=(
                JiraIssueActivity(
                    issue_key="PROJ-1", 
                    summary="Issue 1",
                    latest_update="RCA: Root cause identified"
                ),
                JiraIssueActivity(
                    issue_key="PROJ-2", 
                    summary="Issue 2",
                    latest_update="Pending investigation"
                ),
            )
        )
        assert activity.rca_customer_count == 1
        assert activity.processed_customer_count == 1

    def test_rca_count_case_insensitive(self):
        """Verify RCA matching is case-insensitive."""
        activity = UserJiraActivity(
            user_email="user@example.com",
            customer_issues=(
                JiraIssueActivity(issue_key="P-1", summary="I1", latest_update="rca: lowercase"),
                JiraIssueActivity(issue_key="P-2", summary="I2", latest_update="RCA: uppercase"),
                JiraIssueActivity(issue_key="P-3", summary="I3", latest_update="Rca: mixed"),
            )
        )
        assert activity.rca_customer_count == 3

    def test_from_issues_factory_method(self):
        """Verify from_issues creates immutable tuples from lists."""
        issues = [JiraIssueActivity(issue_key="PROJ-1", summary="Issue 1")]
        activity = UserJiraActivity.from_issues(
            user_email="user@example.com",
            non_customer_issues=issues,
            customer_issues=[],
            time_range=("2026-01-01", "2026-01-10")
        )
        assert isinstance(activity.non_customer_issues, tuple)
        assert isinstance(activity.customer_issues, tuple)
        assert len(activity.non_customer_issues) == 1

    def test_reported_and_closed_counts(self):
        """Verify reported and closed issue counts."""
        activity = UserJiraActivity(
            user_email="user@example.com",
            non_customer_issues=(
                JiraIssueActivity(
                    issue_key="PROJ-1", 
                    summary="Reported by user",
                    reporter="user@example.com",
                    assignee="other@example.com"
                ),
                JiraIssueActivity(
                    issue_key="PROJ-2", 
                    summary="Closed by user",
                    reporter="other@example.com",
                    assignee="user@example.com",
                    is_closed=True
                ),
            )
        )
        assert activity.reported_issue_count == 1
        assert activity.closed_issue_count == 1

    def test_empty_activity(self):
        """Verify handling of empty activity."""
        activity = UserJiraActivity(
            user_email="user@example.com",
            non_customer_issues=(),
            customer_issues=()
        )
        assert activity.non_customer_count == 0
        assert activity.customer_count == 0
        assert activity.total_issues == 0
        assert activity.rca_customer_count == 0
        assert activity.reported_issue_count == 0
        assert activity.closed_issue_count == 0

    def test_to_dict_includes_all_counts(self):
        """Verify to_dict includes all computed properties."""
        activity = UserJiraActivity(
            user_email="user@example.com",
            user_name="Test User",
            time_range=("2026-01-01", "2026-01-10"),
            non_customer_issues=(
                JiraIssueActivity(issue_key="P-1", summary="I1"),
            ),
            customer_issues=()
        )
        result = activity.to_dict()
        
        assert result['user_email'] == "user@example.com"
        assert result['user_name'] == "Test User"
        assert result['time_range']['start_time'] == "2026-01-01"
        assert result['time_range']['end_time'] == "2026-01-10"
        assert result['non_customer_count'] == 1
        assert result['customer_count'] == 0
        assert result['total_issues'] == 1
        assert 'rca_customer_count' in result
        assert 'reported_issue_count' in result
        assert 'closed_issue_count' in result
