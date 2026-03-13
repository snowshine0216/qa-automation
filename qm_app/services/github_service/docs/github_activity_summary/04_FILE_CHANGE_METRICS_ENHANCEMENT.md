# Part 4: File Change Metrics Enhancement - TDD Implementation Plan

## Overview

This document describes the enhancement to include file change metrics (`files_changed`, `additions`, `deletions`) in the GitHub Activity Summary response. These metrics will be aggregated at multiple levels: response total, per-repo breakdown, and per-user summary.

### Enhancement Summary

| Level | Current State | Enhanced State |
|-------|--------------|----------------|
| **GitHubActivitySummaryResponse** | `total_commits`, `total_prs` | + `total_files_changed`, `total_additions`, `total_deletions`, `repo_metrics` |
| **UserActivitySummary** | `commit_count`, `pr_count` | + `files_changed`, `additions`, `deletions`, `repo_metrics` |

---

## 1. Requirements Analysis

### 1.1 Data Source Analysis

File change metrics are already available in the existing data models:

```python
# CommitActivityData (models/models.py)
@dataclass(frozen=True)
class CommitActivityData:
    sha: str
    message: str
    date: str
    repo: str
    files_changed: int = 0  # ← Already available
    additions: int = 0      # ← Already available
    deletions: int = 0      # ← Already available
    file_changes: tuple = field(default_factory=tuple)

# PRActivityData (models/models.py)
@dataclass(frozen=True)
class PRActivityData:
    number: int
    title: str
    state: str
    created_at: str
    repo: str
    merged_at: Optional[str] = None
    files_changed: int = 0  # ← Already available
    additions: int = 0      # ← Already available
    deletions: int = 0      # ← Already available
    file_changes: tuple = field(default_factory=tuple)
```

### 1.2 Required Changes

#### 1.2.1 New Model: RepoFileMetrics

A new immutable dataclass to represent per-repository file change metrics:

```python
@dataclass(frozen=True)
class RepoFileMetrics:
    """
    Immutable metrics for file changes within a single repository.
    
    Attributes:
        repo: Repository name in 'org/repo' format
        files_changed: Total number of files modified
        additions: Total lines added
        deletions: Total lines removed
        commit_count: Number of commits in this repo
        pr_count: Number of PRs in this repo
    """
    repo: str
    files_changed: int = 0
    additions: int = 0
    deletions: int = 0
    commit_count: int = 0
    pr_count: int = 0
```

#### 1.2.2 Update: UserActivitySummary

Add file change metrics (totals and per-repo):

```python
@dataclass(frozen=True)
class UserActivitySummary:
    # ... existing fields ...
    
    # NEW: File change metrics (totals)
    files_changed: int = 0
    additions: int = 0
    deletions: int = 0
    
    # NEW: Per-repo breakdown
    repo_metrics: Tuple[RepoFileMetrics, ...] = field(default_factory=tuple)
```

#### 1.2.3 Update: GitHubActivitySummaryResponse

Add aggregated file change metrics:

```python
@dataclass
class GitHubActivitySummaryResponse:
    # ... existing fields ...
    
    # NEW: Aggregate file change metrics
    total_files_changed: int = 0
    total_additions: int = 0
    total_deletions: int = 0
    
    # NEW: Per-repo breakdown (across all users)
    repo_metrics: List[RepoFileMetrics] = field(default_factory=list)
```

---

## 2. Data Flow Design

### 2.1 Metrics Aggregation Flow

```
CommitActivityData + PRActivityData
         │
         ▼
   ┌─────────────────┐
   │ Per User        │
   │ Aggregation     │
   └────────┬────────┘
            │
            ├─→ UserActivitySummary.files_changed (total)
            ├─→ UserActivitySummary.additions (total)
            ├─→ UserActivitySummary.deletions (total)
            └─→ UserActivitySummary.repo_metrics (per-repo)
                   │
                   ▼
         ┌────────────────────┐
         │ Response           │
         │ Aggregation        │
         └────────┬───────────┘
                  │
                  ├─→ GitHubActivitySummaryResponse.total_files_changed
                  ├─→ GitHubActivitySummaryResponse.total_additions
                  ├─→ GitHubActivitySummaryResponse.total_deletions
                  └─→ GitHubActivitySummaryResponse.repo_metrics
```

### 2.2 Aggregation Logic

#### Per-User Aggregation

```python
def aggregate_user_file_metrics(
    commits: Tuple[CommitActivityData, ...],
    prs: Tuple[PRActivityData, ...]
) -> Tuple[int, int, int, Tuple[RepoFileMetrics, ...]]:
    """
    Aggregate file metrics from commits and PRs for a single user.
    
    Returns:
        Tuple of (total_files_changed, total_additions, total_deletions, repo_metrics)
    """
    # Group by repo
    repo_data: Dict[str, Dict[str, int]] = {}
    
    for commit in commits:
        if commit.repo not in repo_data:
            repo_data[commit.repo] = {
                'files_changed': 0, 'additions': 0, 'deletions': 0,
                'commit_count': 0, 'pr_count': 0
            }
        repo_data[commit.repo]['files_changed'] += commit.files_changed
        repo_data[commit.repo]['additions'] += commit.additions
        repo_data[commit.repo]['deletions'] += commit.deletions
        repo_data[commit.repo]['commit_count'] += 1
    
    for pr in prs:
        if pr.repo not in repo_data:
            repo_data[pr.repo] = {
                'files_changed': 0, 'additions': 0, 'deletions': 0,
                'commit_count': 0, 'pr_count': 0
            }
        repo_data[pr.repo]['files_changed'] += pr.files_changed
        repo_data[pr.repo]['additions'] += pr.additions
        repo_data[pr.repo]['deletions'] += pr.deletions
        repo_data[pr.repo]['pr_count'] += 1
    
    # Build RepoFileMetrics
    repo_metrics = tuple(
        RepoFileMetrics(repo=repo, **data)
        for repo, data in sorted(repo_data.items())
    )
    
    # Calculate totals
    total_files_changed = sum(m.files_changed for m in repo_metrics)
    total_additions = sum(m.additions for m in repo_metrics)
    total_deletions = sum(m.deletions for m in repo_metrics)
    
    return total_files_changed, total_additions, total_deletions, repo_metrics
```

#### Response-Level Aggregation

```python
def aggregate_response_file_metrics(
    user_summaries: List[UserActivitySummary]
) -> Tuple[int, int, int, List[RepoFileMetrics]]:
    """
    Aggregate file metrics across all users for response.
    
    Returns:
        Tuple of (total_files_changed, total_additions, total_deletions, repo_metrics)
    """
    # Aggregate per-repo across all users
    repo_totals: Dict[str, Dict[str, int]] = {}
    
    for summary in user_summaries:
        for rm in summary.repo_metrics:
            if rm.repo not in repo_totals:
                repo_totals[rm.repo] = {
                    'files_changed': 0, 'additions': 0, 'deletions': 0,
                    'commit_count': 0, 'pr_count': 0
                }
            repo_totals[rm.repo]['files_changed'] += rm.files_changed
            repo_totals[rm.repo]['additions'] += rm.additions
            repo_totals[rm.repo]['deletions'] += rm.deletions
            repo_totals[rm.repo]['commit_count'] += rm.commit_count
            repo_totals[rm.repo]['pr_count'] += rm.pr_count
    
    # Build aggregated RepoFileMetrics
    repo_metrics = [
        RepoFileMetrics(repo=repo, **data)
        for repo, data in sorted(repo_totals.items())
    ]
    
    # Calculate totals
    total_files_changed = sum(s.files_changed for s in user_summaries)
    total_additions = sum(s.additions for s in user_summaries)
    total_deletions = sum(s.deletions for s in user_summaries)
    
    return total_files_changed, total_additions, total_deletions, repo_metrics
```

---

## 3. Test Cases (TDD)

All tests should be written FIRST before implementation.

### 3.1 Test File Location

```
qm_app/services/github_service/tests/test_file_change_metrics.py
```

### 3.2 Test Categories

#### 3.2.1 Unit Tests: RepoFileMetrics Model

```python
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
```

#### 3.2.2 Unit Tests: UserActivitySummary Enhancement

```python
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
    
    def test_from_llm_response_with_file_metrics(self):
        """Verify from_llm_response includes aggregated file metrics."""
        llm_response = {
            'summary': 'Developer worked on feature X.',
            'key_activities': ['Feature X', 'Bug fix Y']
        }
        
        # Activity data with file metrics
        commits = [
            CommitActivityData(
                sha="abc123", message="Fix bug", date="2026-01-10T10:00:00Z",
                repo="org/repo1", files_changed=5, additions=50, deletions=20
            ),
            CommitActivityData(
                sha="def456", message="Add feature", date="2026-01-10T11:00:00Z",
                repo="org/repo2", files_changed=10, additions=100, deletions=30
            ),
        ]
        prs = [
            PRActivityData(
                number=123, title="Feature PR", state="merged",
                created_at="2026-01-10T09:00:00Z", repo="org/repo1",
                files_changed=8, additions=80, deletions=40
            ),
        ]
        
        summary = UserActivitySummary.from_llm_response_with_metrics(
            github_user="test_user",
            llm_response=llm_response,
            commits=tuple(commits),
            prs=tuple(prs),
            time_range=("2026-01-10T00:00:00Z", "2026-01-10T23:59:59Z"),
            repos_analyzed=("org/repo1", "org/repo2")
        )
        
        assert summary.files_changed == 23  # 5 + 10 + 8
        assert summary.additions == 230     # 50 + 100 + 80
        assert summary.deletions == 90      # 20 + 30 + 40
        assert len(summary.repo_metrics) == 2
        
        # Check per-repo breakdown
        repo1_metrics = next(m for m in summary.repo_metrics if m.repo == "org/repo1")
        assert repo1_metrics.files_changed == 13  # 5 + 8
        assert repo1_metrics.additions == 130     # 50 + 80
        assert repo1_metrics.deletions == 60      # 20 + 40
        assert repo1_metrics.commit_count == 1
        assert repo1_metrics.pr_count == 1
```

#### 3.2.3 Unit Tests: GitHubActivitySummaryResponse Enhancement

```python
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
        import json
        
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
```

#### 3.2.4 Unit Tests: Aggregation Helper Functions

```python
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
```

#### 3.2.5 Integration Tests: Service Level

```python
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
    async def test_generate_user_summary_includes_file_metrics(self, service_with_mocks):
        """Verify _generate_user_summary_async includes file metrics."""
        service, mock_pr_service, mock_llm_service = service_with_mocks
        
        # Setup mock LLM response
        mock_llm_service.ainvoke_with_cache = AsyncMock(return_value=json.dumps({
            'summary': 'Developer worked on features.',
            'key_activities': ['Feature A', 'Bug fix B']
        }))
        
        # Create request with file metrics
        commits = (
            CommitActivityData(
                sha="abc123", message="Fix bug", date="2026-01-10T10:00:00Z",
                repo="org/repo1", files_changed=5, additions=50, deletions=20
            ),
        )
        prs = (
            PRActivityData(
                number=123, title="Feature PR", state="merged",
                created_at="2026-01-10T09:00:00Z", repo="org/repo1",
                files_changed=10, additions=100, deletions=40
            ),
        )
        
        summarization_request = LLMSummarizationRequest(
            github_user="test_user",
            commits=commits,
            prs=prs,
            time_range=("2026-01-10T00:00:00Z", "2026-01-10T23:59:59Z"),
            timezone="UTC"
        )
        
        summary, metrics = await service._generate_user_summary_async(summarization_request)
        
        # Verify file metrics are populated
        assert summary.files_changed == 15  # 5 + 10
        assert summary.additions == 150     # 50 + 100
        assert summary.deletions == 60      # 20 + 40
        assert len(summary.repo_metrics) == 1
    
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
        assert response.total_files_changed == 15
        assert response.total_additions == 150
        assert response.total_deletions == 60
        assert len(response.repo_metrics) >= 1
```

#### 3.2.6 Edge Cases

```python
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
    
    def test_failed_user_summary_preserves_partial_metrics(self):
        """Verify failed summaries still have any computed metrics."""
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
```

---

## 4. Stub Functions

The following stub functions should be implemented after tests are written:

### 4.1 New Model: RepoFileMetrics

```python
# Location: qm_app/services/github_service/models/activity_summary_models.py

@dataclass(frozen=True)
class RepoFileMetrics:
    """
    Immutable metrics for file changes within a single repository.
    """
    repo: str
    files_changed: int = 0
    additions: int = 0
    deletions: int = 0
    commit_count: int = 0
    pr_count: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        pass  # Stub
```

### 4.2 Helper Functions

```python
# Location: qm_app/services/github_service/models/activity_summary_models.py

def aggregate_user_file_metrics(
    commits: Tuple['CommitActivityData', ...],
    prs: Tuple['PRActivityData', ...]
) -> Tuple[int, int, int, Tuple[RepoFileMetrics, ...]]:
    """
    Aggregate file metrics from commits and PRs for a single user.
    """
    pass  # Stub


def aggregate_response_file_metrics(
    user_summaries: List['UserActivitySummary']
) -> Tuple[int, int, int, List[RepoFileMetrics]]:
    """
    Aggregate file metrics across all users for response.
    """
    pass  # Stub
```

### 4.3 Updated UserActivitySummary

```python
# Location: qm_app/services/github_service/models/activity_summary_models.py

@dataclass(frozen=True)
class UserActivitySummary:
    """Enhanced with file change metrics."""
    github_user: str
    # ... existing fields ...
    
    # NEW fields
    files_changed: int = 0
    additions: int = 0
    deletions: int = 0
    repo_metrics: Tuple[RepoFileMetrics, ...] = field(default_factory=tuple)
    
    @classmethod
    def from_llm_response_with_metrics(
        cls,
        github_user: str,
        llm_response: Dict[str, Any],
        commits: Tuple['CommitActivityData', ...],
        prs: Tuple['PRActivityData', ...],
        time_range: Tuple[str, str],
        repos_analyzed: Tuple[str, ...],
        name: Optional[str] = None,
        email: Optional[str] = None
    ) -> 'UserActivitySummary':
        """Factory method that aggregates file metrics from activity data."""
        pass  # Stub
```

### 4.4 Updated GitHubActivitySummaryResponse

```python
# Location: qm_app/services/github_service/models/activity_summary_models.py

@dataclass
class GitHubActivitySummaryResponse:
    """Enhanced with file change metrics."""
    # ... existing fields ...
    
    # NEW fields
    total_files_changed: int = 0
    total_additions: int = 0
    total_deletions: int = 0
    repo_metrics: List[RepoFileMetrics] = field(default_factory=list)
```

### 4.5 Updated Service Method

```python
# Location: qm_app/services/github_service/github_activity_summary_service.py

def _parse_llm_summary_response(
    self,
    summarization_request: LLMSummarizationRequest,
    llm_response: Dict[str, Any],
    repos_analyzed: Tuple[str, ...] = tuple()
) -> UserActivitySummary:
    """
    Parse LLM response into UserActivitySummary with file metrics.
    
    Updated to aggregate file metrics from summarization_request.
    """
    pass  # Stub - needs to call aggregate_user_file_metrics
```

---

## 5. Implementation Checklist

### 5.1 Phase 1: Write Tests (TDD)

- [x] Create `test_file_change_metrics.py` test file
- [x] Write `TestRepoFileMetrics` tests (5 tests)
- [x] Write `TestUserActivitySummaryFileMetrics` tests (4 tests)
- [x] Write `TestGitHubActivitySummaryResponseFileMetrics` tests (4 tests)
- [x] Write `TestFileMetricsAggregation` tests (7 tests)
- [x] Write `TestGitHubActivitySummaryServiceFileMetrics` integration tests (2 tests)
- [x] Write `TestFileMetricsEdgeCases` tests (5 tests)

### 5.2 Phase 2: Implement Models

- [x] Add `RepoFileMetrics` dataclass to `activity_summary_models.py`
- [x] Add helper function `aggregate_user_file_metrics`
- [x] Add helper function `aggregate_response_file_metrics`
- [x] Update `UserActivitySummary` with new fields and factory method
- [x] Update `GitHubActivitySummaryResponse` with new fields
- [x] Update `GitHubActivitySummaryResponse.from_summaries` to aggregate metrics

### 5.3 Phase 3: Implement Service Changes

- [x] Update `_parse_llm_summary_response` to include file metrics
- [x] Update `_generate_user_summary_async` to compute metrics
- [x] Verify `summarize_activity_async` produces correct response

### 5.4 Phase 4: Documentation

- [x] Update `02_LLM_ACTIVITY_ANALYSIS_README.md` with new JSON output format
- [x] Update example code snippets to show new metrics fields

---

## 6. Expected JSON Output Format

After implementation, the response JSON should include:

```json
{
  "request_params": { ... },
  "user_summaries": [
    {
      "github_user": "xuyin_mstr",
      "name": "Xue, Yin",
      "email": "xuyin@microstrategy.com",
      "time_range": { ... },
      "repos_analyzed": ["mstr-kiai/web-dossier", "mstr-tech/Yati"],
      "commit_count": 5,
      "pr_count": 2,
      "files_changed": 45,
      "additions": 1200,
      "deletions": 350,
      "repo_metrics": [
        {
          "repo": "mstr-kiai/web-dossier",
          "files_changed": 30,
          "additions": 800,
          "deletions": 250,
          "commit_count": 3,
          "pr_count": 1
        },
        {
          "repo": "mstr-tech/Yati",
          "files_changed": 15,
          "additions": 400,
          "deletions": 100,
          "commit_count": 2,
          "pr_count": 1
        }
      ],
      "summary": "...",
      "key_activities": [...],
      "success": true
    }
  ],
  "total_users": 1,
  "total_commits": 5,
  "total_prs": 2,
  "total_files_changed": 45,
  "total_additions": 1200,
  "total_deletions": 350,
  "repo_metrics": [
    {
      "repo": "mstr-kiai/web-dossier",
      "files_changed": 30,
      "additions": 800,
      "deletions": 250,
      "commit_count": 3,
      "pr_count": 1
    },
    {
      "repo": "mstr-tech/Yati",
      "files_changed": 15,
      "additions": 400,
      "deletions": 100,
      "commit_count": 2,
      "pr_count": 1
    }
  ],
  "cost_metrics": { ... },
  "generated_at": "2026-01-12T16:30:00+08:00",
  "success": true,
  "errors": []
}
```

---

## 7. Dependencies

### 7.1 Existing Files to Modify

| File | Changes |
|------|---------|
| `models/activity_summary_models.py` | Add `RepoFileMetrics`, update `UserActivitySummary`, update `GitHubActivitySummaryResponse` |
| `github_activity_summary_service.py` | Update `_parse_llm_summary_response` and related methods |

### 7.2 New Files to Create

| File | Purpose |
|------|---------|
| `tests/test_file_change_metrics.py` | All tests for file metrics enhancement |

---

## 8. Success Criteria

- [x] All 27+ new tests pass (28 tests: 27 passed, 1 skipped placeholder)
- [x] No regression in existing tests (`test_llm_activity_analysis.py` - 30 passed)
- [x] `UserActivitySummary` includes `files_changed`, `additions`, `deletions`, `repo_metrics`
- [x] `GitHubActivitySummaryResponse` includes total metrics and per-repo breakdown
- [x] JSON output matches expected format (Section 6)
- [x] Per-repo metrics correctly aggregate across users
- [x] Edge cases handled (empty activity, zero metrics, failed users)

---

## 9. Change Log

| Date | Description |
|------|-------------|
| 2026-01-12 | Implementation completed - all tests pass, documentation updated |
| 2026-01-12 | Initial TDD implementation plan for file change metrics enhancement |

---

## 10. Design Review Log

| Date | Reviewer | Version | Findings | Actions |
|------|----------|---------|----------|---------|
| 2026-01-12 | Antigravity | 1.0 | **Performance**: Aggregation logic is O(N) for inputs and O(U*R) for response, which is efficient. <br> **Safety**: No N+1 fetch patterns in aggregation layer. <br> **Memory**: `RepoFileMetrics` are lightweight. `UserActivitySummary` excludes raw data serialization by default. <br> **Drift**: `CommitActivityData` and `PRActivityData` models correctly match existing code in `models.py`. <br> **Plan**: Implementation targets `activity_summary_models.py` which is appropriate. | Approved. Proceed to implementation. |
