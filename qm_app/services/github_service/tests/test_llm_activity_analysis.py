"""
Unit and Integration Tests for LLM Activity Analysis

Tests for the LLM-based activity summarization functionality of
GitHubActivitySummaryService as defined in 02_LLM_ACTIVITY_ANALYSIS.md.

Run tests with: pytest qm_app/services/github_service/tests/test_llm_activity_analysis.py -v
"""

import pytest
import asyncio
from datetime import datetime
from unittest.mock import Mock, patch, AsyncMock
from typing import List, Dict, Any, Optional

# Import models and service
from qm_app.services.github_service.models.activity_summary_models import (
    GitHubActivitySummaryRequest,
    GitHubActivitySummaryResponse,
    UserActivitySummary,
    ActivitySummaryCostMetrics
)
from qm_app.services.github_service.models.llm_summarization_models import (
    GitHubSummaryLLMConfig,
    GitHubSummaryBatchingConfig,
    GitHubSummaryFileChangesConfig,
    LLMSummarizationRequest,
    BatchSummarizationContext,
    SummarizationStage,
    SummarizationProgress,
    ProgressCallback
)
from qm_app.services.github_service.models.models import (
    CommitActivityData,
    PRActivityData,
    UserActivityData
)


# =============================================================================
# Test Fixtures
# =============================================================================


@pytest.fixture
def mock_config_service():
    """Create a mock ConfigurationService with default config."""
    config_service = Mock()
    config_service.get_config.return_value = {
        "github_summary": {
            "llm": {
                "model": "gpt-4o",
                "max_input_tokens": 128000,
                "safety_margin": 0.9,
                "prompt_overhead_tokens": 2000,
                "cache_prefix": "test_github_summary",
                "cache_ttl_seconds": 3600,
            },
            "batching": {
                "max_items_per_batch": 20,
                "max_batches_warning": 10,
                "synthesis": {
                    "max_partial_summaries": 20,
                }
            },
            "fetching": {
                "file_changes": {
                    "enabled": True,
                    "include_patch": True,
                    "max_preview_lines": 20,
                    "max_files_per_item": 50,
                    "max_llm_tokens_per_item": 2000,
                    "priority_extensions": [".py", ".ts", ".tsx"],
                    "exclude_patterns": ["*.lock", "package-lock.json"],
                }
            }
        }
    }
    return config_service


@pytest.fixture
def sample_commits() -> tuple:
    """Create sample CommitActivityData for testing."""
    return (
        CommitActivityData(
            sha="abc1234",
            message="Fix timezone handling in activity summary",
            date="2026-01-10T10:30:00+08:00",
            repo="mstr-kiai/web-dossier",
            files_changed=3,
            additions=45,
            deletions=12
        ),
        CommitActivityData(
            sha="def5678",
            message="Add progress callback support",
            date="2026-01-10T14:00:00+08:00",
            repo="mstr-kiai/web-dossier",
            files_changed=5,
            additions=120,
            deletions=30
        ),
    )


@pytest.fixture
def sample_prs() -> tuple:
    """Create sample PRActivityData for testing."""
    return (
        PRActivityData(
            number=123,
            title="Feature: GitHub Activity Summary",
            state="merged",
            created_at="2026-01-09T09:00:00+08:00",
            repo="mstr-kiai/web-dossier",
            merged_at="2026-01-10T16:00:00+08:00",
            files_changed=10,
            additions=500,
            deletions=100
        ),
        PRActivityData(
            number=124,
            title="Fix: Timezone handling",
            state="open",
            created_at="2026-01-10T11:00:00+08:00",
            repo="mstr-tech/Yati",
            files_changed=2,
            additions=20,
            deletions=5
        ),
    )


@pytest.fixture
def sample_summarization_request(sample_commits, sample_prs) -> LLMSummarizationRequest:
    """Create a sample LLMSummarizationRequest for testing."""
    return LLMSummarizationRequest(
        github_user="xuyin_mstr",
        commits=sample_commits,
        prs=sample_prs,
        time_range=("2026-01-10T00:00:00+08:00", "2026-01-10T23:59:59+08:00"),
        timezone="Asia/Shanghai",
        name="Xue, Yin",
        email="xuyin@microstrategy.com"
    )


# =============================================================================
# Configuration Loading Tests
# =============================================================================


class TestConfigurationLoading:
    """Tests for configuration loading from github_service.yaml."""

    def test_llm_config_from_yaml(self, mock_config_service):
        """Verify GitHubSummaryLLMConfig loads from github_service.yaml."""
        config = GitHubSummaryLLMConfig.from_config(mock_config_service)

        assert config.model == "gpt-4o"
        assert config.max_input_tokens == 128000
        assert config.safety_margin == 0.9
        assert config.prompt_overhead_tokens == 2000
        assert config.cache_prefix == "test_github_summary"
        assert config.cache_ttl_seconds == 3600

    def test_batching_config_from_yaml(self, mock_config_service):
        """Verify GitHubSummaryBatchingConfig loads from github_service.yaml."""
        config = GitHubSummaryBatchingConfig.from_config(mock_config_service)

        assert config.max_items_per_batch == 20
        assert config.max_batches_warning == 10
        assert config.max_partial_summaries == 20

    def test_file_changes_config_from_yaml(self, mock_config_service):
        """Verify GitHubSummaryFileChangesConfig loads from github_service.yaml."""
        config = GitHubSummaryFileChangesConfig.from_config(mock_config_service)

        assert config.enabled is True
        assert config.include_patch is True
        assert config.max_preview_lines == 20
        assert config.max_files_per_item == 50
        assert ".py" in config.priority_extensions
        assert "*.lock" in config.exclude_patterns

    def test_config_defaults_when_missing(self):
        """Verify default values are used when config keys are missing."""
        empty_config_service = Mock()
        empty_config_service.get_config.return_value = {}

        llm_config = GitHubSummaryLLMConfig.from_config(empty_config_service)
        assert llm_config.model == "gpt-4o"
        assert llm_config.max_input_tokens == 128000

        batching_config = GitHubSummaryBatchingConfig.from_config(empty_config_service)
        assert batching_config.max_items_per_batch == 20

    def test_file_changes_config_to_fetch_config(self, mock_config_service):
        """Verify to_fetch_config creates valid FileChangesFetchConfig."""
        config = GitHubSummaryFileChangesConfig.from_config(mock_config_service)
        fetch_config = config.to_fetch_config()

        assert fetch_config.fetch_file_changes is True
        assert fetch_config.max_preview_lines == 20
        assert fetch_config.max_files_per_item == 50


# =============================================================================
# LLMSummarizationRequest Tests
# =============================================================================


class TestLLMSummarizationRequest:
    """Tests for LLMSummarizationRequest dataclass."""

    def test_commit_count_property(self, sample_summarization_request):
        """Verify commit_count returns correct count from activity_data."""
        assert sample_summarization_request.commit_count == 2

    def test_pr_count_property(self, sample_summarization_request):
        """Verify pr_count returns correct count from activity_data."""
        assert sample_summarization_request.pr_count == 2

    def test_total_items_property(self, sample_summarization_request):
        """Verify total_items returns sum of commits and PRs."""
        assert sample_summarization_request.total_items == 4

    def test_to_dict_serialization(self, sample_summarization_request):
        """Verify to_dict produces expected output."""
        result = sample_summarization_request.to_dict()

        assert result['github_user'] == "xuyin_mstr"
        assert result['name'] == "Xue, Yin"
        assert result['email'] == "xuyin@microstrategy.com"
        assert result['commit_count'] == 2
        assert result['pr_count'] == 2
        assert result['timezone'] == "Asia/Shanghai"
        assert 'time_range' in result

    def test_immutability(self, sample_summarization_request):
        """Verify frozen dataclass is immutable."""
        with pytest.raises(AttributeError):
            sample_summarization_request.github_user = "new_user"

    def test_from_user_activity_factory(self, sample_commits, sample_prs):
        """Verify from_user_activity creates valid request."""
        user_activity = UserActivityData.from_lists(
            commits=list(sample_commits),
            prs=list(sample_prs),
            repos_with_activity=["mstr-kiai/web-dossier", "mstr-tech/Yati"]
        )

        request = LLMSummarizationRequest.from_user_activity(
            github_user="test_user",
            user_activity=user_activity,
            time_range=("2026-01-10T00:00:00Z", "2026-01-10T23:59:59Z"),
            timezone="UTC",
            name="Test User",
            email="test@example.com"
        )

        assert request.github_user == "test_user"
        assert request.commit_count == 2
        assert request.pr_count == 2
        assert request.name == "Test User"


# =============================================================================
# BatchSummarizationContext Tests
# =============================================================================


class TestBatchSummarizationContext:
    """Tests for BatchSummarizationContext dataclass."""

    def test_batch_activity_data_property(self, sample_summarization_request, sample_commits, sample_prs):
        """Verify batch properties return scoped commits/PRs."""
        context = BatchSummarizationContext(
            request=sample_summarization_request,
            batch_index=0,
            total_batches=2,
            batch_commits=(sample_commits[0],),
            batch_prs=(sample_prs[0],)
        )

        assert context.batch_commit_count == 1
        assert context.batch_pr_count == 1
        assert context.batch_total_items == 2

    def test_batch_metadata(self, sample_summarization_request, sample_commits):
        """Verify batch metadata is correctly stored."""
        context = BatchSummarizationContext(
            request=sample_summarization_request,
            batch_index=1,
            total_batches=3,
            batch_commits=sample_commits,
            batch_prs=tuple()
        )

        assert context.batch_index == 1
        assert context.total_batches == 3


# =============================================================================
# ActivitySummaryCostMetrics Tests
# =============================================================================


class TestActivitySummaryCostMetrics:
    """Tests for ActivitySummaryCostMetrics dataclass."""

    def test_add_metrics_aggregation(self):
        """Verify add_metrics correctly sums all fields."""
        metrics1 = ActivitySummaryCostMetrics(
            prompt_tokens=1000,
            completion_tokens=500,
            total_tokens=1500,
            llm_calls_count=1,
            response_time_total_ms=2000,
            model_used="gpt-4o",
            input_cost_usd=0.01,
            output_cost_usd=0.02,
            estimated_cost_usd=0.03
        )

        metrics2 = ActivitySummaryCostMetrics(
            prompt_tokens=800,
            completion_tokens=400,
            total_tokens=1200,
            llm_calls_count=1,
            response_time_total_ms=1500,
            model_used="gpt-4o",
            input_cost_usd=0.008,
            output_cost_usd=0.016,
            estimated_cost_usd=0.024
        )

        metrics1.add_metrics(metrics2)

        assert metrics1.prompt_tokens == 1800
        assert metrics1.completion_tokens == 900
        assert metrics1.total_tokens == 2700
        assert metrics1.llm_calls_count == 2
        assert metrics1.response_time_total_ms == 3500
        assert abs(metrics1.estimated_cost_usd - 0.054) < 0.001

    def test_to_dict_format(self):
        """Verify to_dict output matches expected format."""
        metrics = ActivitySummaryCostMetrics(
            prompt_tokens=1000,
            completion_tokens=500,
            total_tokens=1500,
            llm_calls_count=1,
            response_time_total_ms=2000,
            model_used="gpt-4o"
        )

        result = metrics.to_dict()

        assert result['prompt_tokens'] == 1000
        assert result['completion_tokens'] == 500
        assert result['total_tokens'] == 1500
        assert result['llm_calls_count'] == 1
        assert result['model_used'] == "gpt-4o"

    def test_empty_factory(self):
        """Verify empty() creates zeroed metrics."""
        metrics = ActivitySummaryCostMetrics.empty()

        assert metrics.prompt_tokens == 0
        assert metrics.completion_tokens == 0
        assert metrics.llm_calls_count == 0
        assert metrics.estimated_cost_usd == 0.0

    def test_from_llm_response_factory(self):
        """Verify from_llm_response creates correct metrics."""
        response_metadata = {
            'usage': {
                'prompt_tokens': 1000,
                'completion_tokens': 500
            }
        }

        metrics = ActivitySummaryCostMetrics.from_llm_response(
            response_metadata=response_metadata,
            response_time_ms=2000,
            model="gpt-4o"
        )

        assert metrics.prompt_tokens == 1000
        assert metrics.completion_tokens == 500
        assert metrics.total_tokens == 1500
        assert metrics.response_time_total_ms == 2000
        assert metrics.model_used == "gpt-4o"


# =============================================================================
# UserActivitySummary Tests
# =============================================================================


class TestUserActivitySummary:
    """Tests for UserActivitySummary dataclass."""

    def test_to_dict_serialization(self):
        """Verify to_dict produces valid JSON-serializable output."""
        summary = UserActivitySummary(
            github_user="xuyin_mstr",
            name="Xue, Yin",
            email="xuyin@test.com",
            time_range=("2026-01-10T00:00:00Z", "2026-01-10T23:59:59Z"),
            repos_analyzed=("mstr-kiai/web-dossier",),
            commit_count=5,
            pr_count=2,
            summary="Developer focused on feature development.",
            key_activities=("Feature A", "Bug fix B"),
            success=True
        )

        result = summary.to_dict()

        assert result['github_user'] == "xuyin_mstr"
        assert result['name'] == "Xue, Yin"
        assert result['commit_count'] == 5
        assert result['pr_count'] == 2
        assert isinstance(result['key_activities'], list)
        assert result['success'] is True

    def test_frozen_immutability(self):
        """Verify dataclass is immutable (frozen=True)."""
        summary = UserActivitySummary(github_user="test")

        with pytest.raises(AttributeError):
            summary.github_user = "modified"

    def test_from_error_factory(self):
        """Verify from_error creates error state summary."""
        summary = UserActivitySummary.from_error(
            github_user="test_user",
            error_message="API rate limit exceeded"
        )

        assert summary.github_user == "test_user"
        assert summary.success is False
        assert summary.error_message == "API rate limit exceeded"

    def test_from_llm_response_factory(self):
        """Verify from_llm_response creates complete summary."""
        llm_response = {
            'summary': 'Developer worked on feature X.',
            'key_activities': ['Feature X', 'Bug fix Y']
        }
        activity_data = {
            'commits': [{'sha': 'abc123'}] * 5,
            'prs': [{'number': 1}] * 2
        }

        summary = UserActivitySummary.from_llm_response(
            github_user="test_user",
            llm_response=llm_response,
            activity_data=activity_data,
            time_range=("2026-01-10T00:00:00Z", "2026-01-10T23:59:59Z"),
            repos_analyzed=("repo/test",),
            name="Test User"
        )

        assert summary.github_user == "test_user"
        assert summary.summary == 'Developer worked on feature X.'
        assert summary.commit_count == 5
        assert summary.pr_count == 2
        assert summary.success is True


# =============================================================================
# Progress Callback Tests
# =============================================================================


class TestProgressCallback:
    """Tests for progress callback functionality."""

    def test_summarization_progress_to_dict(self):
        """Verify SummarizationProgress.to_dict() produces valid JSON."""
        progress = SummarizationProgress(
            stage=SummarizationStage.GENERATING_SUMMARY,
            current_user="xuyin_mstr",
            current_user_index=2,
            total_users=5,
            message="Generating summary...",
            percent_complete=45.5
        )

        result = progress.to_dict()

        assert result['stage'] == "generating_summary"
        assert result['current_user'] == "xuyin_mstr"
        assert result['current_user_index'] == 2
        assert result['total_users'] == 5
        assert result['percent_complete'] == 45.5

    def test_summarization_stage_enum_values(self):
        """Verify all SummarizationStage enum values."""
        expected_stages = {
            "initializing",
            "fetching_activity",
            "generating_summary",
            "batch_processing",
            "synthesizing",
            "aggregating",
            "completed",
            "failed"
        }

        actual_stages = {stage.value for stage in SummarizationStage}

        assert actual_stages == expected_stages

    def test_batch_processing_progress(self):
        """Verify batch processing progress details."""
        progress = SummarizationProgress(
            stage=SummarizationStage.BATCH_PROCESSING,
            current_user="test_user",
            current_batch=2,
            total_batches=5,
            message="Processing batch 3/5..."
        )

        assert progress.current_batch == 2
        assert progress.total_batches == 5


# =============================================================================
# Integration Tests (Mocked)
# =============================================================================


class TestItemBasedBatching:
    """Tests for item-based batch splitting."""

    @pytest.fixture
    def service_with_mocks(self, mock_config_service):
        """Create service instance with mocked dependencies."""
        with patch('qm_app.services.github_service.github_activity_summary_service.get_config_service') as mock_get_config:
            mock_get_config.return_value = mock_config_service

            from qm_app.services.github_service.github_activity_summary_service import GitHubActivitySummaryService

            service = GitHubActivitySummaryService(
                config_service=mock_config_service,
                llm_service=Mock()
            )
            # Override config for smaller batch size
            service._batching_config = GitHubSummaryBatchingConfig(
                max_items_per_batch=2,
                max_batches_warning=3,
                max_partial_summaries=10
            )
            return service

    def test_should_split_request_under_limit(self, service_with_mocks, sample_summarization_request):
        """Test that small activity data doesn't trigger split."""
        # Our sample has 4 items, batch limit is 2
        assert service_with_mocks._should_split_request(sample_summarization_request) is True

    def test_should_split_request_within_limit(self, service_with_mocks, sample_commits):
        """Test that activity within limit doesn't trigger split."""
        # Create request with only 1 commit, within batch limit of 2
        request = LLMSummarizationRequest(
            github_user="test",
            commits=(sample_commits[0],),
            prs=tuple(),
            time_range=("2026-01-10T00:00:00Z", "2026-01-10T23:59:59Z"),
            timezone="UTC"
        )

        assert service_with_mocks._should_split_request(request) is False

    def test_split_activity_into_batches_basic(self, service_with_mocks, sample_summarization_request):
        """Test batch splitting produces correct BatchSummarizationContext list."""
        batches = service_with_mocks._split_activity_into_batches(sample_summarization_request)

        # 4 items, batch size 2 = 2 batches
        assert len(batches) == 2
        assert all(isinstance(b, BatchSummarizationContext) for b in batches)

    def test_split_activity_into_batches_metadata(self, service_with_mocks, sample_summarization_request):
        """Verify batch metadata (batch_index, total_batches) is set."""
        batches = service_with_mocks._split_activity_into_batches(sample_summarization_request)

        assert batches[0].batch_index == 0
        assert batches[0].total_batches == 2
        assert batches[1].batch_index == 1
        assert batches[1].total_batches == 2


class TestGitHubActivitySummaryResponse:
    """Tests for GitHubActivitySummaryResponse."""

    def test_from_summaries_factory(self):
        """Verify factory method creates correct response."""
        request = GitHubActivitySummaryRequest(
            user_list=["user1", "user2"],
            timezone="UTC"
        )

        summaries = [
            UserActivitySummary(
                github_user="user1",
                commit_count=5,
                pr_count=2,
                success=True
            ),
            UserActivitySummary(
                github_user="user2",
                commit_count=3,
                pr_count=1,
                success=True
            )
        ]

        metrics = ActivitySummaryCostMetrics(
            prompt_tokens=2000,
            completion_tokens=1000,
            total_tokens=3000,
            llm_calls_count=2
        )

        response = GitHubActivitySummaryResponse.from_summaries(
            request=request,
            user_summaries=summaries,
            cost_metrics=metrics
        )

        assert response.total_users == 2
        assert response.total_commits == 8  # 5 + 3
        assert response.total_prs == 3  # 2 + 1
        assert response.success is True

    def test_to_json_produces_valid_json(self):
        """Verify to_json produces valid JSON string."""
        import json

        request = GitHubActivitySummaryRequest(timezone="UTC")
        response = GitHubActivitySummaryResponse.from_summaries(
            request=request,
            user_summaries=[UserActivitySummary(github_user="test", success=True)],
            cost_metrics=ActivitySummaryCostMetrics.empty()
        )

        json_str = response.to_json()

        # Should be valid JSON
        parsed = json.loads(json_str)
        assert 'user_summaries' in parsed
        assert 'cost_metrics' in parsed
        assert 'success' in parsed


# =============================================================================
# Real World Tests: See test_real_world_integration.py
# =============================================================================
# Real-world integration tests have been moved to a separate file:
# qm_app/services/github_service/tests/test_real_world_integration.py
#
# To run real-world tests:
#   python -m qm_app.services.github_service.tests.test_real_world_integration
#
# Test cases available:
#   - Single user with single repo
#   - Single user with two repos
#   - Default team owners (from team_owner.yaml)
#   - Batch processing for large activity
#   - Celery integration examples
