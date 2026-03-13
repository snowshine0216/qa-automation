"""
Unit Tests for GitHub Activity Progress Models

Tests for progress tracking models used in Celery task integration.
Design Reference: 05_API_IMPLEMENTATION_TDD_PLAN.md Section 5.2
"""

import pytest

from qm_app.core.models.progress import ProgressStage, ProgressUpdate
from qm_app.services.github_service.models.activity_summary_models import (
    GitHubSummaryProgressStage,
    GitHubSummaryProgressUpdate
)


class TestProgressStage:
    """Unit tests for shared progress stage enum."""

    def test_stage_values(self):
        """Verify all expected stage values exist."""
        assert ProgressStage.STARTED.value == "STARTED"
        assert ProgressStage.FETCHING.value == "FETCHING"
        assert ProgressStage.SUMMARIZING.value == "SUMMARIZING"
        assert ProgressStage.AGGREGATING.value == "AGGREGATING"
        assert ProgressStage.COMPLETED.value == "COMPLETED"
        assert ProgressStage.FAILED.value == "FAILED"
        assert ProgressStage.TIMEOUT.value == "TIMEOUT"

    def test_stage_is_string_enum(self):
        """Verify stage enum inherits from str for JSON serialization."""
        assert isinstance(ProgressStage.STARTED, str)


class TestProgressUpdate:
    """Unit tests for shared progress update dataclass."""

    def test_to_dict_serialization(self):
        """Test that to_dict produces correct structure."""
        update = ProgressUpdate(
            stage=ProgressStage.FETCHING,
            progress_percent=35.0,
            current_user='xuyin_mstr',
            current_item=1,
            total_items=3,
            message='Fetching activity...'
        )
        result = update.to_dict()
        assert result['stage'] == 'FETCHING'
        assert result['progress_percent'] == 35.0
        assert result['current_user'] == 'xuyin_mstr'

    def test_factory_started(self):
        """Test started() factory method."""
        update = ProgressUpdate.started(total_items=5)
        assert update.stage == ProgressStage.STARTED
        assert update.progress_percent == 0.0
        assert update.total_items == 5

    def test_factory_failed(self):
        """Test failed() factory method."""
        update = ProgressUpdate.failed("Connection timeout")
        assert update.stage == ProgressStage.FAILED
        assert update.error == "Connection timeout"

    def test_factory_completed(self):
        """Test completed() factory method."""
        update = ProgressUpdate.completed(total_items=5)
        assert update.stage == ProgressStage.COMPLETED
        assert update.progress_percent == 100.0
        assert update.current_item == 5
        assert update.total_items == 5


class TestGitHubSummaryProgressStage:
    """Unit tests for GitHub-specific progress stage type alias."""

    def test_is_progress_stage_alias(self):
        """Verify GitHubSummaryProgressStage is an alias for ProgressStage."""
        assert GitHubSummaryProgressStage is ProgressStage

    def test_stage_values_accessible(self):
        """Verify stage values are accessible through the alias."""
        assert GitHubSummaryProgressStage.STARTED.value == "STARTED"
        assert GitHubSummaryProgressStage.FETCHING.value == "FETCHING"


class TestGitHubSummaryProgressUpdate:
    """Unit tests for GitHub-specific progress update dataclass."""

    def test_to_dict_includes_github_fields(self):
        """Test to_dict includes GitHub-specific fields."""
        update = GitHubSummaryProgressUpdate(
            stage=ProgressStage.FETCHING,
            progress_percent=35.0,
            current_user='xuyin_mstr',
            current_user_index=1,
            total_users=3,
            current_batch=2,
            total_batches=5,
            message='Fetching activity...'
        )
        result = update.to_dict()
        assert result['stage'] == 'FETCHING'
        assert result['progress_percent'] == 35.0
        assert result['current_user'] == 'xuyin_mstr'
        assert result['current_user_index'] == 1
        assert result['total_users'] == 3
        assert result['current_batch'] == 2
        assert result['total_batches'] == 5

    def test_to_dict_includes_timed_out_users(self):
        """Test that timed_out_users is included when present."""
        update = GitHubSummaryProgressUpdate(
            stage=ProgressStage.TIMEOUT,
            timed_out_users=['user1', 'user2']
        )
        result = update.to_dict()
        assert 'timed_out_users' in result
        assert result['timed_out_users'] == ['user1', 'user2']

    def test_to_dict_excludes_empty_timed_out_users(self):
        """Test that timed_out_users is not included when None."""
        update = GitHubSummaryProgressUpdate(
            stage=ProgressStage.STARTED
        )
        result = update.to_dict()
        assert 'timed_out_users' not in result

    def test_to_celery_state_mapping(self):
        """Test to_celery_state() correctly maps stages."""
        assert GitHubSummaryProgressUpdate(stage=ProgressStage.STARTED).to_celery_state() == 'STARTED'
        assert GitHubSummaryProgressUpdate(stage=ProgressStage.FETCHING).to_celery_state() == 'FETCHING'
        assert GitHubSummaryProgressUpdate(stage=ProgressStage.SUMMARIZING).to_celery_state() == 'SUMMARIZING'
        assert GitHubSummaryProgressUpdate(stage=ProgressStage.AGGREGATING).to_celery_state() == 'AGGREGATING'
        assert GitHubSummaryProgressUpdate(stage=ProgressStage.COMPLETED).to_celery_state() == 'SUCCESS'
        assert GitHubSummaryProgressUpdate(stage=ProgressStage.FAILED).to_celery_state() == 'FAILURE'
        assert GitHubSummaryProgressUpdate(stage=ProgressStage.TIMEOUT).to_celery_state() == 'TIMEOUT'

    def test_factory_started(self):
        """Test started() factory method."""
        update = GitHubSummaryProgressUpdate.started(total_users=5)
        assert update.stage == ProgressStage.STARTED
        assert update.progress_percent == 0.0
        assert update.total_users == 5
        assert update.total_items == 5
        assert 'activity summary for 5 users' in update.message.lower()

    def test_factory_failed(self):
        """Test failed() factory method."""
        update = GitHubSummaryProgressUpdate.failed("Connection timeout")
        assert update.stage == ProgressStage.FAILED
        assert update.error == "Connection timeout"
        assert 'failed' in update.message.lower()

    def test_factory_timeout(self):
        """Test timeout() factory method."""
        update = GitHubSummaryProgressUpdate.timeout(['user1', 'user2'])
        assert update.stage == ProgressStage.TIMEOUT
        assert update.timed_out_users == ['user1', 'user2']
        assert 'timed out' in update.message.lower()

    def test_from_summarization_progress(self):
        """Test from_summarization_progress() factory method."""
        from qm_app.services.github_service.models.llm_summarization_models import (
            SummarizationProgress,
            SummarizationStage
        )

        # Create a SummarizationProgress instance
        progress = SummarizationProgress(
            stage=SummarizationStage.FETCHING_ACTIVITY,
            current_user='test_user',
            current_user_index=2,
            total_users=5,
            current_batch=1,
            total_batches=3,
            message='Fetching activity for test_user',
            percent_complete=40.0
        )

        # Convert to GitHubSummaryProgressUpdate
        update = GitHubSummaryProgressUpdate.from_summarization_progress(progress)

        assert update.stage == ProgressStage.FETCHING
        assert update.current_user == 'test_user'
        assert update.current_user_index == 2
        assert update.total_users == 5
        assert update.current_batch == 1
        assert update.total_batches == 3
        assert update.progress_percent == 40.0

    def test_from_summarization_progress_stage_mapping(self):
        """Test stage mapping from SummarizationStage to ProgressStage."""
        from qm_app.services.github_service.models.llm_summarization_models import (
            SummarizationProgress,
            SummarizationStage
        )

        # Test each stage mapping
        stage_tests = [
            (SummarizationStage.INITIALIZING, ProgressStage.STARTED),
            (SummarizationStage.FETCHING_ACTIVITY, ProgressStage.FETCHING),
            (SummarizationStage.GENERATING_SUMMARY, ProgressStage.SUMMARIZING),
            (SummarizationStage.BATCH_PROCESSING, ProgressStage.SUMMARIZING),
            (SummarizationStage.SYNTHESIZING, ProgressStage.SUMMARIZING),
            (SummarizationStage.AGGREGATING, ProgressStage.AGGREGATING),
            (SummarizationStage.COMPLETED, ProgressStage.COMPLETED),
            (SummarizationStage.FAILED, ProgressStage.FAILED),
        ]

        for summarization_stage, expected_progress_stage in stage_tests:
            progress = SummarizationProgress(stage=summarization_stage)
            update = GitHubSummaryProgressUpdate.from_summarization_progress(progress)
            assert update.stage == expected_progress_stage, \
                f"Stage {summarization_stage} should map to {expected_progress_stage}"


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
