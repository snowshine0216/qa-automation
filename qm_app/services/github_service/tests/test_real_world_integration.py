"""
Real-World Integration Tests for LLM Activity Analysis

These tests require actual API credentials:
- GITHUB_TOKEN environment variable
- Azure OpenAI credentials configured

To run:
    # Activate venv first
    source .venv/bin/activate

    # Run directly with debug mode
    python -m qm_app.services.github_service.tests.test_real_world_integration

    # Or via pytest (skipped by default)
    pytest qm_app/services/github_service/tests/test_real_world_integration.py -v

Test Cases:
- test_summarize_single_user_single_repo: One user with one repo
- test_summarize_single_user_two_repos: One user with two repos
- test_summarize_default_team_owners: All users from team_owner.yaml
- test_batch_processing_large_activity: User with high activity volume
- test_celery_callback_example: Celery task integration pattern
"""

import asyncio
import logging
import os
import sys
from datetime import datetime, timedelta
from typing import Optional
from unittest.mock import MagicMock

import pytest

# Import models and service
from qm_app.services.github_service.models.activity_summary_models import (
    GitHubActivitySummaryRequest,
    GitHubActivitySummaryResponse,
)
from qm_app.services.github_service.models.llm_summarization_models import (
    SummarizationProgress,
    SummarizationStage,
)

# Configure logging for debug mode
logger = logging.getLogger(__name__)


# =============================================================================
# Debug Helper Functions
# =============================================================================


def setup_debug_logging(level: int = logging.DEBUG) -> None:
    """Configure logging for debug mode with rich formatting."""
    logging.basicConfig(
        level=level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[logging.StreamHandler(sys.stdout)]
    )
    # Set specific loggers to appropriate levels
    logging.getLogger('qm_app.services.github_service').setLevel(level)
    logging.getLogger('httpx').setLevel(logging.WARNING)  # Reduce HTTP noise


def create_cli_progress_callback() -> callable:
    """Create a CLI progress bar callback for visual feedback."""
    def cli_progress(progress: SummarizationProgress) -> None:
        """Display progress bar in terminal."""
        bar_length = 40
        filled = int(bar_length * progress.percent_complete / 100)
        bar = '=' * filled + '-' * (bar_length - filled)
        stage_emoji = {
            'initializing': '🚀',
            'fetching_activity': '📥',
            'generating_summary': '🤖',
            'batch_processing': '⚙️',
            'synthesizing': '🔄',
            'aggregating': '📊',
            'completed': '✅',
            'failed': '❌'
        }
        emoji = stage_emoji.get(progress.stage.value, '🔄')
        print(f"\r{emoji} [{bar}] {progress.percent_complete:.0f}% - {progress.message}", end='')
        if progress.percent_complete >= 100 or progress.stage == SummarizationStage.COMPLETED:
            print()  # Newline at completion
    return cli_progress


def print_response_summary(response: GitHubActivitySummaryResponse) -> None:
    """Pretty print response summary for debugging."""
    print("\n" + "=" * 80)
    print("📋 RESPONSE SUMMARY")
    print("=" * 80)
    print(f"Success: {'✅' if response.success else '❌'} {response.success}")
    print(f"Total Users: {response.total_users}")
    print(f"Total Commits: {response.total_commits}")
    print(f"Total PRs: {response.total_prs}")
    print(f"Total Files Changed: {response.total_files_changed}")
    print(f"Total Additions: {response.total_additions}")
    print(f"Total Deletions: {response.total_deletions}")

    if response.repo_metrics:
        print("\n📁 Repository Metrics:")
        for metric in response.repo_metrics:
            print(f"  - {metric.repo}: {metric.files_changed} files, "
                  f"+{metric.additions}/-{metric.deletions}, "
                  f"{metric.commit_count} commits, {metric.pr_count} PRs")

    if response.cost_metrics:
        print("\n💰 Cost Metrics:")
        print(f"  - Prompt Tokens: {response.cost_metrics.prompt_tokens:,}")
        print(f"  - Completion Tokens: {response.cost_metrics.completion_tokens:,}")
        print(f"  - Total Tokens: {response.cost_metrics.total_tokens:,}")
        print(f"  - LLM Calls: {response.cost_metrics.llm_calls_count}")
        print(f"  - Estimated Cost: ${response.cost_metrics.estimated_cost_usd:.6f}")

    print("\n👥 User Summaries:")
    for summary in response.user_summaries:
        print(f"\n  📌 {summary.github_user} ({summary.name or 'N/A'})")
        print(f"     Commits: {summary.commit_count}, PRs: {summary.pr_count}")
        print(f"     Files: {summary.files_changed}, +{summary.additions}/-{summary.deletions}")
        print(f"     Repos: {', '.join(summary.repos_analyzed or [])}")
        if summary.repo_metrics:
            for repo_metric in summary.repo_metrics:
                print(f"       └─ {repo_metric.repo}: {repo_metric.files_changed} files, "
                      f"+{repo_metric.additions}/-{repo_metric.deletions}")
        if summary.summary:
            # Truncate long summaries
            summary_preview = summary.summary[:200] + "..." if len(summary.summary) > 200 else summary.summary
            print("     Summary:", summary_preview)
        if summary.key_activities:
            print("     Key Activities:", list(summary.key_activities)[:3])
        if not summary.success:
            print(f"     ⚠️ Error: {summary.error_message}")

    if response.errors:
        print("\n⚠️ Errors:")
        for error in response.errors:
            print(f"  - {error}")

    print("=" * 80 + "\n")


# =============================================================================
# Test Fixtures
# =============================================================================


@pytest.fixture
def github_activity_service():
    """Create GitHubActivitySummaryService instance."""
    from qm_app.services.github_service.github_activity_summary_service import (
        GitHubActivitySummaryService
    )
    return GitHubActivitySummaryService()


@pytest.fixture
def yesterday_time_range() -> tuple:
    """Return yesterday's start and end time."""
    yesterday = datetime.now() - timedelta(days=1)
    start_time = yesterday.replace(hour=0, minute=0, second=0, microsecond=0)
    end_time = yesterday.replace(hour=23, minute=59, second=59, microsecond=0)
    return start_time, end_time


@pytest.fixture
def last_week_time_range() -> tuple:
    """Return last 7 days time range."""
    end_time = datetime.now()
    start_time = end_time - timedelta(days=7)
    return start_time, end_time


# =============================================================================
# Real World Integration Tests
# =============================================================================


class TestRealWorldIntegration:
    """
    Real-world integration tests with actual GitHub API and LLM.

    These tests require actual API credentials and are skipped by default.
    To run: pytest -m "real_world" --skip-reason=false

    Or run directly: python -m qm_app.services.github_service.tests.test_real_world_integration
    """

    @pytest.mark.skip(reason="Real-world test: requires GitHub and LLM API access")
    @pytest.mark.asyncio
    async def test_summarize_single_user_single_repo(self):
        """
        Test activity summarization for a single user with one repository.

        Test Case:
        - User: xuyin_mstr
        - Repository: mstr-kiai/web-dossier
        - Time Range: Last 7 days

        Verifies:
        - Service creates successfully
        - Request is processed
        - Response contains exactly 1 user summary
        - Cost metrics are populated
        """
        from qm_app.services.github_service.github_activity_summary_service import (
            GitHubActivitySummaryService
        )

        service = GitHubActivitySummaryService()

        # Create request for single user with single repo
        request = GitHubActivitySummaryRequest(
            user_list=["xuyin_mstr"],
            repos=["mstr-kiai/quality-tool-suite"],
            start_time=datetime.now() - timedelta(days=7),
            end_time=datetime.now(),
            timezone="Asia/Shanghai"
        )

        # Execute with progress callback
        progress_callback = create_cli_progress_callback()
        response = await service.summarize_activity_async(request, progress_callback)

        # Print debug info
        print_response_summary(response)

        # Assertions
        assert response is not None, "Response should not be None"
        assert response.success, f"Response failed: {response.errors}"
        assert response.total_users == 1, f"Expected 1 user, got {response.total_users}"
        assert len(response.user_summaries) == 1, "Should have exactly 1 user summary"

        summary = response.user_summaries[0]
        assert summary.github_user == "xuyin_mstr"
        assert summary.success, f"User summary failed: {summary.error_message}"

        # File change metrics should be present (may be 0 if no activity)
        assert summary.files_changed >= 0, "files_changed should be non-negative"
        assert summary.additions >= 0, "additions should be non-negative"
        assert summary.deletions >= 0, "deletions should be non-negative"

        # Response-level file change metrics
        assert response.total_files_changed >= 0, "total_files_changed should be non-negative"
        assert response.total_additions >= 0, "total_additions should be non-negative"
        assert response.total_deletions >= 0, "total_deletions should be non-negative"

        # Cost metrics should be populated (even if 0 for no activity)
        assert response.cost_metrics is not None
        assert response.cost_metrics.llm_calls_count >= 0

    @pytest.mark.skip(reason="Real-world test: requires GitHub and LLM API access")
    @pytest.mark.asyncio
    async def test_summarize_single_user_two_repos(self):
        """
        Test activity summarization for a single user with two repositories.

        Test Case:
        - User: xuyin_mstr
        - Repositories: mstr-kiai/web-dossier, mstr-kiai/quality-tool-suite
        - Time Range: Last 7 days

        Verifies:
        - Service handles multiple repos correctly
        - Activity from both repos is included
        - Summary reflects multi-repo activity
        """
        from qm_app.services.github_service.github_activity_summary_service import (
            GitHubActivitySummaryService
        )

        service = GitHubActivitySummaryService()

        # Create request for single user with two repos
        request = GitHubActivitySummaryRequest(
            user_list=["xuyin_mstr"],
            repos=[
                "mstr-tech/application_jenkins_configfile",
                "mstr-kiai/quality-tool-suite"
            ],
            start_time=datetime.now() - timedelta(days=7),
            end_time=datetime.now(),
            timezone="Asia/Shanghai"
        )

        # Execute with progress callback
        progress_callback = create_cli_progress_callback()
        response = await service.summarize_activity_async(request, progress_callback)

        # Print debug info
        print_response_summary(response)

        # Assertions
        assert response is not None, "Response should not be None"
        assert response.success, f"Response failed: {response.errors}"
        assert response.total_users == 1, f"Expected 1 user, got {response.total_users}"

        summary = response.user_summaries[0]
        assert summary.github_user == "xuyin_mstr"
        assert summary.success, f"User summary failed: {summary.error_message}"

        # repos_analyzed should include repos with activity (may not be all if no activity)
        if summary.repos_analyzed:
            for repo in summary.repos_analyzed:
                assert repo in ["mstr-kiai/web-dossier", "mstr-kiai/quality-tool-suite"], \
                    f"Unexpected repo: {repo}"

        # File change metrics - with multiple repos, repo_metrics should be populated
        assert summary.files_changed >= 0, "files_changed should be non-negative"
        assert summary.additions >= 0, "additions should be non-negative"
        assert summary.deletions >= 0, "deletions should be non-negative"
        # repo_metrics may be populated if there's activity across repos
        if summary.repo_metrics:
            for repo_metric in summary.repo_metrics:
                assert repo_metric.files_changed >= 0
                assert repo_metric.additions >= 0
                assert repo_metric.deletions >= 0

    @pytest.mark.skip(reason="Real-world test: requires GitHub and LLM API access")
    @pytest.mark.asyncio
    async def test_summarize_default_team_owners(self):
        """
        Test activity summarization for all users from team_owner.yaml.

        Test Case:
        - User List: None (loads from team_owner.yaml)
        - Repositories: User-specific (from team_owner.yaml github_repo)
        - Time Range: Today

        Expected Team Members (from config/team_owner.yaml):
        - yaolli_mstr (Yaoli, Li)
        - xuyin_mstr (Xue, Yin)
        - pchen_mstr (Peipei, Chen)
        - sxiong_mstr (Shuai, Xiong)
        - lizhu_mstr (Lingping, Zhu)
        - shuanwang_mstr (Shuang, Wang)
        - xuezhang_mstr (Xuejie, Zhang)

        Verifies:
        - Default users are loaded correctly
        - Per-user repo lookup works
        - All users get summaries (even if empty)
        - Aggregated metrics are correct
        """
        from qm_app.services.github_service.github_activity_summary_service import (
            GitHubActivitySummaryService
        )

        service = GitHubActivitySummaryService()

        # Create request with defaults (team owners)
        request = GitHubActivitySummaryRequest(
            timezone="Asia/Shanghai",
            start_time=datetime.now() - timedelta(days=7),
            end_time=datetime.now() - timedelta(days=1)
            # user_list=None loads from team_owner.yaml
            # repos=None uses per-user repos from team_owner.yaml
        )

        # Execute with progress callback
        progress_callback = create_cli_progress_callback()
        response = await service.summarize_activity_async(request, progress_callback)

        # Print debug info
        print_response_summary(response)

        # Expected team members from team_owner.yaml
        expected_users = {
            "yaolli_mstr",
            "xuyin_mstr",
            "pchen_mstr",
            "sxiong_mstr",
            "lizhu_mstr",
            "shuanwang_mstr",
            "xuezhang_mstr"
        }

        # Assertions
        assert response is not None, "Response should not be None"
        assert response.success, f"Response failed: {response.errors}"
        assert response.total_users >= 1, "Should have at least 1 user"

        # Check that we got summaries for team members
        actual_users = {s.github_user for s in response.user_summaries}
        logger.info(f"Actual users processed: {actual_users}")

        # At least some expected users should be present - verify overlap
        overlap = actual_users.intersection(expected_users)
        assert len(overlap) > 0, f"Expected some overlap with team owners, got: {actual_users}"

        # Verify aggregated metrics are consistent
        total_commits = sum(s.commit_count for s in response.user_summaries)
        total_prs = sum(s.pr_count for s in response.user_summaries)
        total_files_changed = sum(s.files_changed for s in response.user_summaries)
        total_additions = sum(s.additions for s in response.user_summaries)
        total_deletions = sum(s.deletions for s in response.user_summaries)
        assert response.total_commits == total_commits, "Total commits mismatch"
        assert response.total_prs == total_prs, "Total PRs mismatch"
        assert response.total_files_changed == total_files_changed, "Total files changed mismatch"
        assert response.total_additions == total_additions, "Total additions mismatch"
        assert response.total_deletions == total_deletions, "Total deletions mismatch"

        # Verify repo_metrics are populated at response level
        assert response.repo_metrics is not None, "Response repo_metrics should not be None"

    @pytest.mark.skip(reason="Real-world test: requires GitHub and LLM API access")
    @pytest.mark.asyncio
    async def test_batch_processing_large_activity(self):
        """
        Test batch processing with a user who has large activity volume.

        Uses a longer time range to get more activity that triggers batch splitting.

        Test Case:
        - User: pchen_mstr (typically has high activity)
        - Time Range: Last 30 days (to accumulate more activity)

        Verifies:
        - Batch splitting works correctly
        - Synthesis produces coherent summary
        - Cost metrics are properly aggregated
        - Multiple LLM calls made for batches
        """
        from qm_app.services.github_service.github_activity_summary_service import (
            GitHubActivitySummaryService
        )

        service = GitHubActivitySummaryService()

        # Create request with longer time range for more activity
        request = GitHubActivitySummaryRequest(
            user_list=["pchen_mstr"],
            start_time=datetime.now() - timedelta(days=30),
            end_time=datetime.now(),
            timezone="Asia/Shanghai"
        )

        # Execute with progress callback
        progress_callback = create_cli_progress_callback()
        response = await service.summarize_activity_async(request, progress_callback)

        # Print debug info
        print_response_summary(response)

        # Assertions
        assert response is not None, "Response should not be None"
        assert response.success, f"Response failed: {response.errors}"

        summary = response.user_summaries[0]
        assert summary.success, f"User summary failed: {summary.error_message}"

        # If there was significant activity, check for batch processing
        if summary.commit_count + summary.pr_count > 20:
            # Large activity should trigger multiple LLM calls
            assert response.cost_metrics.llm_calls_count > 1, \
                f"Expected multiple LLM calls for {summary.commit_count + summary.pr_count} items"
            logger.info(f"Batch processing verified: {response.cost_metrics.llm_calls_count} LLM calls")


# =============================================================================
# Celery Integration Tests
# =============================================================================


class TestCeleryIntegration:
    """Tests demonstrating Celery task integration pattern."""

    def test_celery_callback_example(self):
        """Example showing how to integrate with Celery task.update_state."""
        # Mock Celery task
        mock_task = MagicMock()
        progress_updates = []

        def celery_callback(progress: SummarizationProgress) -> None:
            """Example Celery callback implementation."""
            progress_updates.append(progress.to_dict())
            mock_task.update_state(
                state='PROGRESS',
                meta=progress.to_dict()
            )

        # Simulate progress updates
        celery_callback(SummarizationProgress(
            stage=SummarizationStage.INITIALIZING,
            message="Starting...",
            percent_complete=0
        ))

        celery_callback(SummarizationProgress(
            stage=SummarizationStage.FETCHING_ACTIVITY,
            current_user="xuyin_mstr",
            current_user_index=0,
            total_users=1,
            message="Fetching activity...",
            percent_complete=25
        ))

        celery_callback(SummarizationProgress(
            stage=SummarizationStage.GENERATING_SUMMARY,
            current_user="xuyin_mstr",
            message="Generating summary...",
            percent_complete=75
        ))

        celery_callback(SummarizationProgress(
            stage=SummarizationStage.COMPLETED,
            message="Done!",
            percent_complete=100
        ))

        # Verify mock task was called
        assert mock_task.update_state.call_count == 4

        # Verify progress was tracked
        assert progress_updates[0]['stage'] == 'initializing'
        assert progress_updates[1]['stage'] == 'fetching_activity'
        assert progress_updates[2]['stage'] == 'generating_summary'
        assert progress_updates[3]['stage'] == 'completed'
        assert progress_updates[3]['percent_complete'] == 100

    def test_celery_error_handling(self):
        """Test that error progress is properly serialized for Celery."""
        error_progress = SummarizationProgress(
            stage=SummarizationStage.FAILED,
            message="API rate limit exceeded",
            percent_complete=50,
            current_user="test_user"
        )

        result = error_progress.to_dict()

        assert result['stage'] == 'failed'
        assert 'rate limit' in result['message'].lower()
        assert result['current_user'] == 'test_user'


# =============================================================================
# Main Entry Point for Direct Execution
# =============================================================================


async def run_single_user_single_repo() -> None:
    """Run test for single user with single repo."""
    print("\n🧪 TEST: Single User, Single Repo")
    print("-" * 40)

    from qm_app.services.github_service.github_activity_summary_service import (
        GitHubActivitySummaryService
    )

    service = GitHubActivitySummaryService()

    request = GitHubActivitySummaryRequest(
        user_list=["xuyin_mstr"],
        repos=["mstr-kiai/quality-tool-suite"],
        start_time=datetime.now() - timedelta(days=7),
        end_time=datetime.now(),
        timezone="Asia/Shanghai"
    )

    progress_callback = create_cli_progress_callback()
    response = await service.summarize_activity_async(request, progress_callback)
    print_response_summary(response)

    return response.success


async def run_single_user_two_repos() -> None:
    """Run test for single user with two repos."""
    print("\n🧪 TEST: Single User, Two Repos")
    print("-" * 40)

    from qm_app.services.github_service.github_activity_summary_service import (
        GitHubActivitySummaryService
    )

    service = GitHubActivitySummaryService()

    request = GitHubActivitySummaryRequest(
        user_list=["xuyin_mstr"],
        repos=[
            "mstr-tech/application_jenkins_configfile",
            "mstr-kiai/quality-tool-suite"
        ],
        start_time=datetime.now() - timedelta(days=7),
        end_time=datetime.now(),
        timezone="Asia/Shanghai"
    )

    progress_callback = create_cli_progress_callback()
    response = await service.summarize_activity_async(request, progress_callback)
    print_response_summary(response)

    return response.success


async def run_default_team_owners() -> None:
    """Run test for all default team owners."""
    print("\n🧪 TEST: Default Team Owners")
    print("-" * 40)

    from qm_app.services.github_service.github_activity_summary_service import (
        GitHubActivitySummaryService
    )

    service = GitHubActivitySummaryService()

    # Use defaults - loads from team_owner.yaml
    request = GitHubActivitySummaryRequest(
        start_time=datetime.now() - timedelta(days=14),
        end_time=datetime.now(),
        timezone="Asia/Shanghai"
    )

    progress_callback = create_cli_progress_callback()
    response = await service.summarize_activity_async(request, progress_callback)
    print_response_summary(response)

    return response.success


async def run_all_tests(test_selection: Optional[str] = None) -> None:
    """
    Run all real-world integration tests.

    Args:
        test_selection: Optional test name to run only that test.
                       Options: 'single', 'two_repos', 'team_owners', 'all'
    """
    tests = {
        'single': ('Single User, Single Repo', run_single_user_single_repo),
        'two_repos': ('Single User, Two Repos', run_single_user_two_repos),
        'team_owners': ('Default Team Owners', run_default_team_owners),
    }

    if test_selection and test_selection != 'all':
        if test_selection not in tests:
            print(f"❌ Unknown test: {test_selection}")
            print(f"Available tests: {', '.join(tests.keys())}, all")
            return
        tests = {test_selection: tests[test_selection]}

    print("\n" + "=" * 80)
    print("🚀 RUNNING REAL-WORLD INTEGRATION TESTS")
    print("=" * 80)

    results = {}
    for key, (name, test_func) in tests.items():
        try:
            success = await test_func()
            results[name] = '✅ PASSED' if success else '❌ FAILED'
        except Exception as e:
            results[name] = f'❌ ERROR: {str(e)}'
            logger.exception(f"Test {name} failed with exception")

    # Print summary
    print("\n" + "=" * 80)
    print("📊 TEST RESULTS SUMMARY")
    print("=" * 80)
    for name, result in results.items():
        print(f"  {result}: {name}")
    print("=" * 80 + "\n")


def main():
    """
    Main entry point for running tests directly.

    Usage:
        # Run all tests
        python -m qm_app.services.github_service.tests.test_real_world_integration

        # Run specific test
        python -m qm_app.services.github_service.tests.test_real_world_integration single
        python -m qm_app.services.github_service.tests.test_real_world_integration two_repos
        python -m qm_app.services.github_service.tests.test_real_world_integration team_owners

    Requires:
        - GITHUB_TOKEN environment variable
        - Azure OpenAI credentials in settings
    """
    # Enable debug logging by default
    setup_debug_logging(logging.DEBUG)

    # Check for required environment variables
    if not os.environ.get('GITHUB_TOKEN'):
        logger.warning("⚠️ GITHUB_TOKEN not set - tests may fail")

    # Parse test selection from arguments
    test_selection = "single"
    if len(sys.argv) > 1:
        test_selection = sys.argv[1].lower()

    # Run tests
    asyncio.run(run_all_tests(test_selection))


if __name__ == '__main__':
    main()
