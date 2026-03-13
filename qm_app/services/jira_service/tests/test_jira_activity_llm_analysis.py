"""
Unit tests for JiraActivitySummaryService LLM methods.

Covers:
- Parallel user processing (_generate_summaries_async with asyncio.gather)
- Separate category LLM calls (_generate_category_summary_async)
- Combined summary generation (_build_combined_summary)
- Category prompt building (_build_category_prompt_input)
- Token management and batching
- Cost metrics aggregation
"""

import pytest
import asyncio
from unittest.mock import patch, MagicMock, AsyncMock
from qm_app.services.jira_service.models.jira_activity_summary_models import (
    JiraActivitySummaryRequest,
    UserJiraActivity,
    JiraIssueActivity,
    UserActivitySummary,
    IssueCategory
)
from qm_app.services.shared.models.cost_metrics import ActivitySummaryCostMetrics


class TestBuildCategoryPromptInput:
    """Tests for _build_category_prompt_input method."""

    @pytest.fixture
    def service(self):
        """Create service with mocked dependencies."""
        with patch('qm_app.services.jira_service.jira_activity_summary_service.get_jira_fetch_service'):
            with patch('qm_app.services.jira_service.jira_activity_summary_service.get_config_service'):
                with patch('qm_app.services.jira_service.jira_activity_summary_service.get_llm_service'):
                    from qm_app.services.jira_service.jira_activity_summary_service import JiraActivitySummaryService
                    return JiraActivitySummaryService()

    def test_builds_category_context(self, service):
        """Test category-specific prompt input structure."""
        issues = (
            JiraIssueActivity(issue_key="PROJ-1", summary="Issue 1", is_closed=True),
            JiraIssueActivity(issue_key="PROJ-2", summary="Issue 2", latest_update="RCA: Found root cause"),
        )
        base_context = {
            'user_email': 'user@example.com',
            'user_name': 'Test User',
            'start_time': '2026-01-01',
            'end_time': '2026-01-10',
        }

        result = service._build_category_prompt_input(issues, base_context, 'non_customer')

        assert result['category_type'] == 'non_customer'
        assert result['issue_count'] == 2
        assert result['rca_count'] == 1  # One issue has RCA
        assert result['closed_count'] == 1  # One issue closed
        assert 'PROJ-1' in result['issues_text']
        assert 'PROJ-2' in result['issues_text']

    def test_preserves_issues_tuple(self, service):
        """Verify original issues tuple is preserved for potential re-batching."""
        issues = (
            JiraIssueActivity(issue_key="PROJ-1", summary="Issue 1"),
            JiraIssueActivity(issue_key="PROJ-2", summary="Issue 2"),
        )
        base_context = {
            'user_email': 'user@example.com',
            'user_name': 'Test User',
            'start_time': '2026-01-01',
            'end_time': '2026-01-10',
        }

        result = service._build_category_prompt_input(issues, base_context, 'non_customer')

        assert 'issues' in result
        assert result['issues'] == issues
        assert isinstance(result['issues'], tuple)


class TestBuildCombinedSummary:
    """Tests for _build_combined_summary method."""

    @pytest.fixture
    def service(self):
        with patch('qm_app.services.jira_service.jira_activity_summary_service.get_jira_fetch_service'):
            with patch('qm_app.services.jira_service.jira_activity_summary_service.get_config_service'):
                with patch('qm_app.services.jira_service.jira_activity_summary_service.get_llm_service'):
                    from qm_app.services.jira_service.jira_activity_summary_service import JiraActivitySummaryService
                    return JiraActivitySummaryService()

    def test_combines_both_summaries(self, service):
        """Test combined summary includes both categories."""
        activity = UserJiraActivity(
            user_email="user@example.com",
            user_name="Test User",
            non_customer_issues=(JiraIssueActivity(issue_key="PROJ-1", summary="Bug"),),
            customer_issues=(JiraIssueActivity(issue_key="CUST-1", summary="Issue", category=IssueCategory.CUSTOMER),)
        )

        combined = service._build_combined_summary(
            user_activity=activity,
            non_customer_summary="Fixed 1 internal bug",
            customer_summary="Resolved 1 customer issue"
        )

        assert "internal" in combined.lower() or "defects" in combined.lower()
        assert "customer" in combined.lower()
        assert "Test User" in combined or "user@example.com" in combined

    def test_only_non_customer(self, service):
        """Test combined summary with only non-customer."""
        activity = UserJiraActivity(
            user_email="user@example.com",
            non_customer_issues=(JiraIssueActivity(issue_key="PROJ-1", summary="Bug"),),
            customer_issues=()
        )

        combined = service._build_combined_summary(
            user_activity=activity,
            non_customer_summary="Fixed internal bugs",
            customer_summary=None
        )

        assert "internal" in combined.lower() or "defects" in combined.lower()

    def test_no_summaries(self, service):
        """Test when no summaries are available."""
        activity = UserJiraActivity(
            user_email="user@example.com",
            non_customer_issues=(),
            customer_issues=()
        )

        combined = service._build_combined_summary(
            user_activity=activity,
            non_customer_summary=None,
            customer_summary=None
        )

        assert "No activity" in combined or "not available" in combined.lower()


class TestActivitySummaryCostMetricsAggregation:
    """Tests for ActivitySummaryCostMetrics methods."""

    def test_add_metrics_aggregation(self):
        """Verify add_metrics correctly sums all fields."""
        metrics1 = ActivitySummaryCostMetrics(
            prompt_tokens=100,
            completion_tokens=50,
            total_tokens=150,
            llm_calls_count=1,
            estimated_cost_usd=0.001,
            model_used="gpt-4o"
        )
        metrics2 = ActivitySummaryCostMetrics(
            prompt_tokens=200,
            completion_tokens=100,
            total_tokens=300,
            llm_calls_count=1,
            estimated_cost_usd=0.002,
            model_used="gpt-4o"
        )

        metrics1.add_metrics(metrics2)

        assert metrics1.prompt_tokens == 300
        assert metrics1.completion_tokens == 150
        assert metrics1.total_tokens == 450
        assert metrics1.llm_calls_count == 2
        assert metrics1.estimated_cost_usd == 0.003

    def test_to_dict_format(self):
        """Verify to_dict output matches expected format."""
        metrics = ActivitySummaryCostMetrics(
            prompt_tokens=100,
            model_used="gpt-4o"
        )
        result = metrics.to_dict()

        assert 'prompt_tokens' in result
        assert 'model_used' in result
        assert result['model_used'] == "gpt-4o"

    def test_from_llm_response(self):
        """Verify metrics creation from LLM response."""
        response_metadata = {
            'usage': {
                'prompt_tokens': 500,
                'completion_tokens': 200
            }
        }
        metrics = ActivitySummaryCostMetrics.from_llm_response(
            response_metadata=response_metadata,
            response_time_ms=1500,
            model="gpt-4o"
        )

        assert metrics.prompt_tokens == 500
        assert metrics.completion_tokens == 200
        assert metrics.total_tokens == 700
        assert metrics.llm_calls_count == 1


class TestTokenManagement:
    """Tests for token counting and OBJECT-BASED batch splitting."""

    @pytest.fixture
    def service(self):
        """Create service with mocked dependencies."""
        with patch('qm_app.services.jira_service.jira_activity_summary_service.get_jira_fetch_service'):
            with patch('qm_app.services.jira_service.jira_activity_summary_service.get_config_service'):
                with patch('qm_app.services.jira_service.jira_activity_summary_service.get_llm_service'):
                    from qm_app.services.jira_service.jira_activity_summary_service import JiraActivitySummaryService
                    return JiraActivitySummaryService()

    def test_count_tokens_returns_positive(self, service):
        """Test token counting returns positive value for non-empty text."""
        tokens = service._count_tokens("This is a test sentence with some words.")
        assert tokens > 0

    def test_count_tokens_empty_returns_zero(self, service):
        """Test token counting returns zero for empty text."""
        tokens = service._count_tokens("")
        assert tokens == 0

    def test_split_issues_creates_multiple_batches(self, service):
        """Test that large issue list is split into multiple batches (OBJECT-BASED)."""
        # Create 20 issues, each with substantial content
        issues = tuple(
            JiraIssueActivity(
                issue_key=f"PROJ-{i}",
                summary=f"Issue {i} with some text " * 20,  # ~100 tokens each
                category=IssueCategory.NON_CUSTOMER
            )
            for i in range(20)
        )

        # Split with low limit to force multiple batches
        batches = service._split_issues_into_batches(issues, effective_limit=500)

        assert len(batches) > 1

        # Verify batches contain JiraIssueActivity objects, not text
        for batch in batches:
            assert isinstance(batch, tuple)
            assert all(isinstance(issue, JiraIssueActivity) for issue in batch)

    def test_split_issues_preserves_all_issues(self, service):
        """Verify OBJECT-BASED splitting doesn't lose any issues."""
        issues = tuple(
            JiraIssueActivity(
                issue_key=f"PROJ-{i}",
                summary=f"Issue {i}",
                category=IssueCategory.NON_CUSTOMER
            )
            for i in range(10)
        )

        batches = service._split_issues_into_batches(issues, effective_limit=200)

        # Count total issues across all batches
        total_in_batches = sum(len(batch) for batch in batches)

        assert total_in_batches == 10

        # Verify all original issue keys are present
        all_keys = set()
        for batch in batches:
            for issue in batch:
                all_keys.add(issue.issue_key)

        expected_keys = {f"PROJ-{i}" for i in range(10)}
        assert all_keys == expected_keys

    def test_split_issues_handles_newlines_in_content(self, service):
        """
        CRITICAL: Verify OBJECT-BASED batching handles issues with newlines.

        This is the key fix - text-based splitting by '\\n\\n' would corrupt
        data if issues contain newlines. Object-based batching avoids this.
        """
        # Create issues with newlines in their content (would break text-based split)
        issues = tuple([
            JiraIssueActivity(
                issue_key="PROJ-1",
                summary="Issue with newlines",
                description="This issue has\n\nmultiple paragraphs\n\nwith newlines",
                latest_update="Update also has\n\nnewlines in it"
            ),
            JiraIssueActivity(
                issue_key="PROJ-2",
                summary="Another issue with newlines",
                description="Description\n\nwith\n\nmany\n\nnewlines"
            ),
        ])

        batches = service._split_issues_into_batches(issues, effective_limit=200)

        # Verify issues are intact (not corrupted by newline splitting)
        all_issues = [issue for batch in batches for issue in batch]

        assert len(all_issues) == 2
        assert all_issues[0].issue_key == "PROJ-1"
        assert all_issues[1].issue_key == "PROJ-2"
        # Verify content with newlines is preserved
        assert "\n\nmultiple paragraphs" in all_issues[0].description
        assert "\n\nmany\n\nnewlines" in all_issues[1].description

    def test_split_issues_empty_input(self, service):
        """Test splitting empty issue list."""
        batches = service._split_issues_into_batches((), effective_limit=500)
        assert batches == []


class TestAggregateCostMetrics:
    """Tests for _aggregate_cost_metrics method."""

    @pytest.fixture
    def service(self):
        with patch('qm_app.services.jira_service.jira_activity_summary_service.get_jira_fetch_service'):
            with patch('qm_app.services.jira_service.jira_activity_summary_service.get_config_service'):
                with patch('qm_app.services.jira_service.jira_activity_summary_service.get_llm_service'):
                    from qm_app.services.jira_service.jira_activity_summary_service import JiraActivitySummaryService
                    return JiraActivitySummaryService()

    def test_aggregates_multiple_metrics(self, service):
        """Test aggregation of multiple metrics objects."""
        metrics_list = [
            ActivitySummaryCostMetrics(
                prompt_tokens=100,
                completion_tokens=50,
                total_tokens=150,
                llm_calls_count=1,
                estimated_cost_usd=0.001
            ),
            ActivitySummaryCostMetrics(
                prompt_tokens=200,
                completion_tokens=100,
                total_tokens=300,
                llm_calls_count=1,
                estimated_cost_usd=0.002
            ),
            ActivitySummaryCostMetrics(
                prompt_tokens=150,
                completion_tokens=75,
                total_tokens=225,
                llm_calls_count=1,
                estimated_cost_usd=0.0015
            )
        ]

        result = service._aggregate_cost_metrics(metrics_list)

        assert result.prompt_tokens == 450
        assert result.completion_tokens == 225
        assert result.llm_calls_count == 3
        assert abs(result.estimated_cost_usd - 0.0045) < 0.0001

    def test_aggregates_empty_list(self, service):
        """Test aggregation of empty list returns empty metrics."""
        result = service._aggregate_cost_metrics([])

        assert result.prompt_tokens == 0
        assert result.llm_calls_count == 0


class TestBuildActivityPromptInput:
    """Tests for _build_activity_prompt_input legacy method."""

    @pytest.fixture
    def service(self):
        """Create service with mocked dependencies."""
        with patch('qm_app.services.jira_service.jira_activity_summary_service.get_jira_fetch_service'):
            with patch('qm_app.services.jira_service.jira_activity_summary_service.get_config_service'):
                with patch('qm_app.services.jira_service.jira_activity_summary_service.get_llm_service'):
                    from qm_app.services.jira_service.jira_activity_summary_service import JiraActivitySummaryService
                    return JiraActivitySummaryService()

    def test_builds_correct_structure(self, service):
        """Test that prompt input has all required keys."""
        activity = UserJiraActivity(
            user_email="user@example.com",
            user_name="Test User",
            time_range=("2026-01-01T00:00:00", "2026-01-10T23:59:59"),
            non_customer_issues=(
                JiraIssueActivity(
                    issue_key="PROJ-1",
                    summary="Fix null pointer",
                    status="Resolved",
                    is_closed=True
                ),
            ),
            customer_issues=(
                JiraIssueActivity(
                    issue_key="CUST-1",
                    summary="Customer data issue",
                    status="In Progress",
                    category=IssueCategory.CUSTOMER
                ),
            )
        )

        result = service._build_activity_prompt_input(activity)

        assert result['user_email'] == "user@example.com"
        assert result['user_name'] == "Test User"
        assert result['non_customer_count'] == 1
        assert result['customer_count'] == 1
        assert 'PROJ-1' in result['non_customer_issues_text']
        assert 'CUST-1' in result['customer_issues_text']

    def test_empty_activity_produces_default_text(self, service):
        """Test prompt input with no activity."""
        empty_activity = UserJiraActivity(
            user_email="user@example.com",
            time_range=("2026-01-01", "2026-01-10")
        )

        result = service._build_activity_prompt_input(empty_activity)

        assert result['non_customer_count'] == 0
        assert result['customer_count'] == 0
        assert 'No non-customer issues' in result['non_customer_issues_text']
        assert 'No customer issues' in result['customer_issues_text']
