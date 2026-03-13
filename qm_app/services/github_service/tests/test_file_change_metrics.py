"""
Unit and Integration Tests for File Change Metrics Enhancement

Tests for the file change metrics (files_changed, additions, deletions) aggregation
in the GitHub Activity Summary response as defined in 04_FILE_CHANGE_METRICS_ENHANCEMENT.md.

Run tests with:
    pytest qm_app/services/github_service/tests/test_file_change_metrics.py -v
"""

import pytest
import json
from datetime import datetime
from unittest.mock import Mock, patch, AsyncMock

# Import models
from qm_app.services.github_service.models.activity_summary_models import (
    GitHubActivitySummaryRequest,
    GitHubActivitySummaryResponse,
    UserActivitySummary,
    ActivitySummaryCostMetrics,
    RepoFileMetrics,
    aggregate_user_file_metrics,
    aggregate_response_file_metrics,
)
from qm_app.services.github_service.models.llm_summarization_models import (
    LLMSummarizationRequest,
)
from qm_app.services.github_service.models.models import (
    CommitActivityData,
    PRActivityData,
    UserActivityData,
)


# =============================================================================
# Test Fixtures
# =============================================================================


@pytest.fixture
def sample_commits():
    """Create sample CommitActivityData for testing."""
    return (
        CommitActivityData(
            sha="abc123",
            message="Fix bug",
            date="2026-01-10T10:00:00Z",
            repo="org/repo1",
            files_changed=5,
            additions=50,
            deletions=20
        ),
        CommitActivityData(
            sha="def456",
            message="Add feature",
            date="2026-01-10T11:00:00Z",
            repo="org/repo2",
            files_changed=10,
            additions=100,
            deletions=30
        ),
    )


@pytest.fixture
def sample_prs():
    """Create sample PRActivityData for testing."""
    return (
        PRActivityData(
            number=123,
            title="Feature PR",
            state="merged",
            created_at="2026-01-10T09:00:00Z",
            repo="org/repo1",
            files_changed=8,
            additions=80,
            deletions=40
        ),
    )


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


# =============================================================================
# Unit Tests: RepoFileMetrics Model
# =============================================================================


class TestRepoFileMetrics:
    """Tests for RepoFileMetrics dataclass."""

    def test_initialization_with_defaults(self):
        """Verify default values are zero."""
        metrics = RepoFileMetrics(repo="org/repo")

        assert metrics.repo == "org/repo"
        assert metrics.files_changed == 0
        assert metrics.additions == 0
        assert metrics.deletions == 0
        assert metrics.commit_count == 0
        assert metrics.pr_count == 0

    def test_initialization_with_values(self):
        """Verify explicit values are preserved."""
        metrics = RepoFileMetrics(
            repo="mstr-kiai/web-dossier",
            files_changed=15,
            additions=500,
            deletions=200,
            commit_count=5,
            pr_count=2
        )

        assert metrics.files_changed == 15
        assert metrics.additions == 500
        assert metrics.deletions == 200
        assert metrics.commit_count == 5
        assert metrics.pr_count == 2

    def test_immutability(self):
        """Verify frozen dataclass is immutable."""
        metrics = RepoFileMetrics(repo="test/repo")

        with pytest.raises(AttributeError):
            metrics.files_changed = 10

    def test_to_dict_serialization(self):
        """Verify to_dict produces JSON-serializable output."""
        metrics = RepoFileMetrics(
            repo="org/repo",
            files_changed=10,
            additions=100,
            deletions=50,
            commit_count=3,
            pr_count=1
        )

        result = metrics.to_dict()

        assert result['repo'] == "org/repo"
        assert result['files_changed'] == 10
        assert result['additions'] == 100
        assert result['deletions'] == 50
        assert result['commit_count'] == 3
        assert result['pr_count'] == 1

    def test_equality(self):
        """Verify equality comparison works correctly."""
        m1 = RepoFileMetrics(repo="org/repo", files_changed=10)
        m2 = RepoFileMetrics(repo="org/repo", files_changed=10)
        m3 = RepoFileMetrics(repo="org/repo", files_changed=20)

        assert m1 == m2
        assert m1 != m3


# =============================================================================
# Unit Tests: UserActivitySummary Enhancement
# =============================================================================


class TestUserActivitySummaryFileMetrics:
    """Tests for file change metrics in UserActivitySummary."""

    def test_default_file_metrics_are_zero(self):
        """Verify default file metrics are zero."""
        summary = UserActivitySummary(github_user="test_user")

        assert summary.files_changed == 0
        assert summary.additions == 0
        assert summary.deletions == 0
        assert summary.repo_metrics == tuple()

    def test_file_metrics_with_values(self):
        """Verify file metrics can be set."""
        repo_metrics = (
            RepoFileMetrics(repo="org/repo1", files_changed=10, additions=100, deletions=50),
            RepoFileMetrics(repo="org/repo2", files_changed=5, additions=50, deletions=25),
        )

        summary = UserActivitySummary(
            github_user="test_user",
            files_changed=15,
            additions=150,
            deletions=75,
            repo_metrics=repo_metrics,
            success=True
        )

        assert summary.files_changed == 15
        assert summary.additions == 150
        assert summary.deletions == 75
        assert len(summary.repo_metrics) == 2

    def test_to_dict_includes_file_metrics(self):
        """Verify to_dict includes file change metrics."""
        summary = UserActivitySummary(
            github_user="test_user",
            files_changed=10,
            additions=100,
            deletions=50,
            repo_metrics=(
                RepoFileMetrics(repo="org/repo", files_changed=10, additions=100, deletions=50),
            ),
            success=True
        )

        result = summary.to_dict()

        assert 'files_changed' in result
        assert 'additions' in result
        assert 'deletions' in result
        assert 'repo_metrics' in result
        assert result['files_changed'] == 10
        assert result['additions'] == 100
        assert result['deletions'] == 50
        assert len(result['repo_metrics']) == 1

    def test_from_llm_response_with_file_metrics(self, sample_commits, sample_prs):
        """Verify from_llm_response_with_metrics includes aggregated file metrics."""
        llm_response = {
            'summary': 'Developer worked on feature X.',
            'key_activities': ['Feature X', 'Bug fix Y']
        }

        summary = UserActivitySummary.from_llm_response_with_metrics(
            github_user="test_user",
            llm_response=llm_response,
            commits=sample_commits,
            prs=sample_prs,
            time_range=("2026-01-10T00:00:00Z", "2026-01-10T23:59:59Z"),
            repos_analyzed=("org/repo1", "org/repo2")
        )

        # 5 + 10 + 8 = 23 files_changed
        assert summary.files_changed == 23
        # 50 + 100 + 80 = 230 additions
        assert summary.additions == 230
        # 20 + 30 + 40 = 90 deletions
        assert summary.deletions == 90
        assert len(summary.repo_metrics) == 2

        # Check per-repo breakdown
        repo1_metrics = next(m for m in summary.repo_metrics if m.repo == "org/repo1")
        assert repo1_metrics.files_changed == 13  # 5 + 8
        assert repo1_metrics.additions == 130     # 50 + 80
        assert repo1_metrics.deletions == 60      # 20 + 40
        assert repo1_metrics.commit_count == 1
        assert repo1_metrics.pr_count == 1


# =============================================================================
# Unit Tests: GitHubActivitySummaryResponse Enhancement
# =============================================================================


class TestGitHubActivitySummaryResponseFileMetrics:
    """Tests for file change metrics in GitHubActivitySummaryResponse."""

    def test_default_file_metrics_are_zero(self):
        """Verify default file metrics are zero."""
        response = GitHubActivitySummaryResponse(
            request_params={},
            user_summaries=[],
            total_users=0,
            total_commits=0,
            total_prs=0,
            cost_metrics=ActivitySummaryCostMetrics.empty(),
            generated_at=datetime.now(),
            success=True
        )

        assert response.total_files_changed == 0
        assert response.total_additions == 0
        assert response.total_deletions == 0
        assert response.repo_metrics == []

    def test_from_summaries_aggregates_file_metrics(self):
        """Verify from_summaries correctly aggregates file metrics."""
        user1_summary = UserActivitySummary(
            github_user="user1",
            commit_count=3,
            pr_count=1,
            files_changed=20,
            additions=200,
            deletions=100,
            repo_metrics=(
                RepoFileMetrics(
                    repo="org/repo1", files_changed=15, additions=150, deletions=70,
                    commit_count=2, pr_count=1
                ),
                RepoFileMetrics(
                    repo="org/repo2", files_changed=5, additions=50, deletions=30,
                    commit_count=1, pr_count=0
                ),
            ),
            success=True
        )

        user2_summary = UserActivitySummary(
            github_user="user2",
            commit_count=2,
            pr_count=2,
            files_changed=30,
            additions=300,
            deletions=150,
            repo_metrics=(
                RepoFileMetrics(
                    repo="org/repo1", files_changed=10, additions=100, deletions=50,
                    commit_count=1, pr_count=1
                ),
                RepoFileMetrics(
                    repo="org/repo3", files_changed=20, additions=200, deletions=100,
                    commit_count=1, pr_count=1
                ),
            ),
            success=True
        )

        request = GitHubActivitySummaryRequest(timezone="UTC")

        response = GitHubActivitySummaryResponse.from_summaries(
            request=request,
            user_summaries=[user1_summary, user2_summary],
            cost_metrics=ActivitySummaryCostMetrics.empty()
        )

        # Verify totals
        assert response.total_files_changed == 50  # 20 + 30
        assert response.total_additions == 500     # 200 + 300
        assert response.total_deletions == 250     # 100 + 150

        # Verify per-repo breakdown (3 unique repos)
        assert len(response.repo_metrics) == 3

        # Verify repo1 aggregation (from both users)
        repo1 = next(m for m in response.repo_metrics if m.repo == "org/repo1")
        assert repo1.files_changed == 25  # 15 + 10
        assert repo1.additions == 250     # 150 + 100
        assert repo1.deletions == 120     # 70 + 50
        assert repo1.commit_count == 3    # 2 + 1
        assert repo1.pr_count == 2        # 1 + 1

    def test_to_dict_includes_file_metrics(self):
        """Verify to_dict includes file change metrics."""
        response = GitHubActivitySummaryResponse(
            request_params={},
            user_summaries=[],
            total_users=0,
            total_commits=0,
            total_prs=0,
            total_files_changed=50,
            total_additions=500,
            total_deletions=200,
            repo_metrics=[
                RepoFileMetrics(repo="org/repo", files_changed=50, additions=500, deletions=200)
            ],
            cost_metrics=ActivitySummaryCostMetrics.empty(),
            generated_at=datetime.now(),
            success=True
        )

        result = response.to_dict()

        assert 'total_files_changed' in result
        assert 'total_additions' in result
        assert 'total_deletions' in result
        assert 'repo_metrics' in result
        assert result['total_files_changed'] == 50
        assert result['total_additions'] == 500
        assert result['total_deletions'] == 200
        assert len(result['repo_metrics']) == 1

    def test_to_json_includes_file_metrics(self):
        """Verify to_json produces valid JSON with file metrics."""
        response = GitHubActivitySummaryResponse(
            request_params={},
            user_summaries=[],
            total_users=0,
            total_commits=0,
            total_prs=0,
            total_files_changed=10,
            total_additions=100,
            total_deletions=50,
            repo_metrics=[],
            cost_metrics=ActivitySummaryCostMetrics.empty(),
            generated_at=datetime.now(),
            success=True
        )

        json_str = response.to_json()
        parsed = json.loads(json_str)

        assert parsed['total_files_changed'] == 10
        assert parsed['total_additions'] == 100
        assert parsed['total_deletions'] == 50


# =============================================================================
# Unit Tests: Aggregation Helper Functions
# =============================================================================


class TestFileMetricsAggregation:
    """Tests for file metrics aggregation helper functions."""

    def test_aggregate_user_file_metrics_empty(self):
        """Verify aggregation handles empty input."""
        files_changed, additions, deletions, repo_metrics = aggregate_user_file_metrics(
            commits=tuple(),
            prs=tuple()
        )

        assert files_changed == 0
        assert additions == 0
        assert deletions == 0
        assert repo_metrics == tuple()

    def test_aggregate_user_file_metrics_commits_only(self):
        """Verify aggregation with commits only."""
        commits = (
            CommitActivityData(
                sha="abc", message="Fix", date="2026-01-10T10:00:00Z",
                repo="org/repo1", files_changed=5, additions=50, deletions=20
            ),
            CommitActivityData(
                sha="def", message="Add", date="2026-01-10T11:00:00Z",
                repo="org/repo1", files_changed=3, additions=30, deletions=10
            ),
        )

        files_changed, additions, deletions, repo_metrics = aggregate_user_file_metrics(
            commits=commits,
            prs=tuple()
        )

        assert files_changed == 8
        assert additions == 80
        assert deletions == 30
        assert len(repo_metrics) == 1
        assert repo_metrics[0].commit_count == 2
        assert repo_metrics[0].pr_count == 0

    def test_aggregate_user_file_metrics_prs_only(self):
        """Verify aggregation with PRs only."""
        prs = (
            PRActivityData(
                number=1, title="PR 1", state="merged", created_at="2026-01-10T10:00:00Z",
                repo="org/repo1", files_changed=10, additions=100, deletions=50
            ),
        )

        files_changed, additions, deletions, repo_metrics = aggregate_user_file_metrics(
            commits=tuple(),
            prs=prs
        )

        assert files_changed == 10
        assert additions == 100
        assert deletions == 50
        assert len(repo_metrics) == 1
        assert repo_metrics[0].commit_count == 0
        assert repo_metrics[0].pr_count == 1

    def test_aggregate_user_file_metrics_multiple_repos(self):
        """Verify aggregation groups by repo correctly."""
        commits = (
            CommitActivityData(
                sha="abc", message="Fix", date="2026-01-10T10:00:00Z",
                repo="org/repo1", files_changed=5, additions=50, deletions=20
            ),
            CommitActivityData(
                sha="def", message="Add", date="2026-01-10T11:00:00Z",
                repo="org/repo2", files_changed=3, additions=30, deletions=10
            ),
        )
        prs = (
            PRActivityData(
                number=1, title="PR 1", state="merged", created_at="2026-01-10T09:00:00Z",
                repo="org/repo1", files_changed=10, additions=100, deletions=50
            ),
        )

        files_changed, additions, deletions, repo_metrics = aggregate_user_file_metrics(
            commits=commits,
            prs=prs
        )

        assert files_changed == 18  # 5 + 3 + 10
        assert additions == 180     # 50 + 30 + 100
        assert deletions == 80      # 20 + 10 + 50
        assert len(repo_metrics) == 2

        # repos should be sorted alphabetically
        assert repo_metrics[0].repo == "org/repo1"
        assert repo_metrics[1].repo == "org/repo2"

    def test_aggregate_response_file_metrics_empty(self):
        """Verify response aggregation handles empty summaries."""
        files_changed, additions, deletions, repo_metrics = aggregate_response_file_metrics(
            user_summaries=[]
        )

        assert files_changed == 0
        assert additions == 0
        assert deletions == 0
        assert repo_metrics == []

    def test_aggregate_response_file_metrics_single_user(self):
        """Verify response aggregation with single user."""
        user_summary = UserActivitySummary(
            github_user="user1",
            files_changed=20,
            additions=200,
            deletions=100,
            repo_metrics=(
                RepoFileMetrics(repo="org/repo1", files_changed=20, additions=200, deletions=100),
            ),
            success=True
        )

        files_changed, additions, deletions, repo_metrics = aggregate_response_file_metrics(
            user_summaries=[user_summary]
        )

        assert files_changed == 20
        assert additions == 200
        assert deletions == 100
        assert len(repo_metrics) == 1

    def test_aggregate_response_file_metrics_multiple_users_same_repo(self):
        """Verify response aggregation combines metrics for same repo from different users."""
        user1 = UserActivitySummary(
            github_user="user1",
            files_changed=10,
            additions=100,
            deletions=50,
            repo_metrics=(
                RepoFileMetrics(
                    repo="org/repo1", files_changed=10, additions=100, deletions=50,
                    commit_count=2, pr_count=1
                ),
            ),
            success=True
        )
        user2 = UserActivitySummary(
            github_user="user2",
            files_changed=20,
            additions=200,
            deletions=100,
            repo_metrics=(
                RepoFileMetrics(
                    repo="org/repo1", files_changed=20, additions=200, deletions=100,
                    commit_count=3, pr_count=2
                ),
            ),
            success=True
        )

        files_changed, additions, deletions, repo_metrics = aggregate_response_file_metrics(
            user_summaries=[user1, user2]
        )

        assert files_changed == 30   # 10 + 20
        assert additions == 300      # 100 + 200
        assert deletions == 150      # 50 + 100
        assert len(repo_metrics) == 1

        assert repo_metrics[0].files_changed == 30
        assert repo_metrics[0].commit_count == 5  # 2 + 3
        assert repo_metrics[0].pr_count == 3      # 1 + 2


# =============================================================================
# Edge Case Tests
# =============================================================================


class TestFileMetricsEdgeCases:
    """Edge case tests for file metrics enhancement."""

    def test_user_with_no_activity_has_zero_metrics(self):
        """Verify users with no activity have zero file metrics."""
        summary = UserActivitySummary(
            github_user="inactive_user",
            commit_count=0,
            pr_count=0,
            success=True
        )

        assert summary.files_changed == 0
        assert summary.additions == 0
        assert summary.deletions == 0
        assert summary.repo_metrics == tuple()

    def test_commit_with_zero_file_changes(self):
        """Verify commits with zero file changes are handled."""
        commits = (
            CommitActivityData(
                sha="abc", message="Empty commit", date="2026-01-10T10:00:00Z",
                repo="org/repo", files_changed=0, additions=0, deletions=0
            ),
        )

        files_changed, additions, deletions, repo_metrics = aggregate_user_file_metrics(
            commits=commits,
            prs=tuple()
        )

        assert files_changed == 0
        assert additions == 0
        assert deletions == 0
        assert len(repo_metrics) == 1
        assert repo_metrics[0].commit_count == 1  # Still counted as a commit

    def test_large_numbers_dont_overflow(self):
        """Verify large metric values don't cause overflow."""
        large_value = 1_000_000

        metrics = RepoFileMetrics(
            repo="org/repo",
            files_changed=large_value,
            additions=large_value * 10,
            deletions=large_value * 5
        )

        assert metrics.files_changed == 1_000_000
        assert metrics.additions == 10_000_000
        assert metrics.deletions == 5_000_000

    def test_failed_user_summary_preserves_zero_metrics(self):
        """Verify failed summaries have zero metrics (not None)."""
        summary = UserActivitySummary.from_error(
            github_user="failed_user",
            error_message="API error"
        )

        # Failed summaries should have zero metrics (not None)
        assert summary.files_changed == 0
        assert summary.additions == 0
        assert summary.deletions == 0

    def test_response_with_mixed_success_failure_users(self):
        """Verify response aggregates metrics only from successful users."""
        success_user = UserActivitySummary(
            github_user="success_user",
            files_changed=100,
            additions=500,
            deletions=200,
            repo_metrics=(
                RepoFileMetrics(repo="org/repo", files_changed=100, additions=500, deletions=200),
            ),
            success=True
        )
        failed_user = UserActivitySummary(
            github_user="failed_user",
            success=False,
            error_message="API error"
        )

        request = GitHubActivitySummaryRequest(timezone="UTC")
        response = GitHubActivitySummaryResponse.from_summaries(
            request=request,
            user_summaries=[success_user, failed_user],
            cost_metrics=ActivitySummaryCostMetrics.empty()
        )

        # Only successful user's metrics should be aggregated
        assert response.total_files_changed == 100
        assert response.total_additions == 500
        assert response.total_deletions == 200


# =============================================================================
# Integration Tests (Mocked Service)
# =============================================================================


class TestGitHubActivitySummaryServiceFileMetrics:
    """Integration tests for file metrics in GitHubActivitySummaryService."""

    @pytest.fixture
    def service_with_mocks(self, mock_config_service):
        """Create service instance with mocked dependencies."""
        with patch('qm_app.services.github_service.github_activity_summary_service.get_config_service') as mock_get_config:
            mock_get_config.return_value = mock_config_service

            from qm_app.services.github_service.github_activity_summary_service import GitHubActivitySummaryService

            mock_pr_service = Mock()
            mock_llm_service = Mock()

            service = GitHubActivitySummaryService(
                pr_service=mock_pr_service,
                llm_service=mock_llm_service,
                config_service=mock_config_service
            )

            return service, mock_pr_service, mock_llm_service

    @pytest.mark.asyncio
    async def test_generate_user_summary_includes_file_metrics(self, service_with_mocks, sample_commits, sample_prs):
        """Verify _generate_user_summary_async includes file metrics."""
        service, mock_pr_service, mock_llm_service = service_with_mocks

        # Setup mock LLM response
        mock_llm_service.ainvoke_with_cache = AsyncMock(return_value=json.dumps({
            'summary': 'Developer worked on features.',
            'key_activities': ['Feature A', 'Bug fix B']
        }))

        # Create request with file metrics
        summarization_request = LLMSummarizationRequest(
            github_user="test_user",
            commits=sample_commits,
            prs=sample_prs,
            time_range=("2026-01-10T00:00:00Z", "2026-01-10T23:59:59Z"),
            timezone="UTC"
        )

        summary, metrics = await service._generate_user_summary_async(summarization_request)

        # Verify file metrics are populated
        # sample_commits: (5 + 10) + sample_prs: (8) = 23 files_changed
        assert summary.files_changed == 23
        # sample_commits: (50 + 100) + sample_prs: (80) = 230 additions
        assert summary.additions == 230
        # sample_commits: (20 + 30) + sample_prs: (40) = 90 deletions
        assert summary.deletions == 90
        assert len(summary.repo_metrics) == 2

    @pytest.mark.asyncio
    async def test_summarize_activity_async_includes_file_metrics(self, service_with_mocks):
        """Verify summarize_activity_async response includes file metrics."""
        service, mock_pr_service, mock_llm_service = service_with_mocks

        # Setup mock data
        activity_data = UserActivityData.from_lists(
            commits=[
                CommitActivityData(
                    sha="abc", message="Fix", date="2026-01-10T10:00:00Z",
                    repo="org/repo", files_changed=5, additions=50, deletions=20
                ),
            ],
            prs=[
                PRActivityData(
                    number=1, title="PR", state="merged", created_at="2026-01-10T09:00:00Z",
                    repo="org/repo", files_changed=10, additions=100, deletions=40
                ),
            ],
            repos_with_activity=["org/repo"]
        )

        mock_pr_service.fetch_user_activity_async = AsyncMock(return_value=activity_data)
        mock_llm_service.ainvoke_with_cache = AsyncMock(return_value=json.dumps({
            'summary': 'Summary text.',
            'key_activities': ['Activity']
        }))

        # Mock team owner service
        with patch.object(service, '_get_default_users', return_value=["test_user"]):
            with patch.object(service, '_get_repos_for_user', return_value=["org/repo"]):
                with patch.object(service, '_get_user_info', return_value=("Test User", "test@example.com")):
                    request = GitHubActivitySummaryRequest(timezone="UTC")
                    response = await service.summarize_activity_async(request)

        # Verify response includes file metrics
        assert response.total_files_changed == 15   # 5 + 10
        assert response.total_additions == 150      # 50 + 100
        assert response.total_deletions == 60       # 20 + 40
        assert len(response.repo_metrics) >= 1


# =============================================================================
# Real World Tests (Placeholders)
# =============================================================================


class TestFileMetricsRealWorld:
    """
    Real-world integration tests for file metrics.
    
    These tests are placeholders that require real GitHub API access.
    Run with: python -m pytest ... -m "not skip_in_ci"
    """

    @pytest.mark.skip(reason="Requires real GitHub API access - placeholder test")
    @pytest.mark.asyncio
    async def test_real_user_activity_with_file_metrics(self):
        """
        Test real user activity summarization with file metrics.
        
        To run this test:
        1. Set up GitHub token in environment
        2. Configure team_owner.yaml with real users
        3. Remove the @skip decorator
        """
        # Placeholder for real-world test
        # from qm_app.services.github_service.github_activity_summary_service import (
        #     GitHubActivitySummaryService
        # )
        # 
        # service = GitHubActivitySummaryService()
        # request = GitHubActivitySummaryRequest(
        #     user_list=["xuyin_mstr"],
        #     repos=["mstr-kiai/web-dossier"],
        #     timezone="Asia/Shanghai"
        # )
        # response = await service.summarize_activity_async(request)
        # 
        # # Verify file metrics are populated
        # assert response.total_files_changed >= 0
        # assert response.total_additions >= 0
        # assert response.total_deletions >= 0
        # 
        # for summary in response.user_summaries:
        #     if summary.success:
        #         assert summary.files_changed >= 0
        #         assert summary.additions >= 0
        #         assert summary.deletions >= 0
        pass
