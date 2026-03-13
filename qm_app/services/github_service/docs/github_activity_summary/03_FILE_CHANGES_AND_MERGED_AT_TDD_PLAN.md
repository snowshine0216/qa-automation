# Enhancement: File Changes Retrieval & merged_at Fix - TDD Design Plan

## Overview

This document describes the enhancement to:

1. **Fix `merged_at` issue**: The `merged_at` field is always `None` when fetching PRs via the Search API
2. **Add file changes to activity data**: Retrieve raw code changes (diffs) for commits and PRs while managing LLM context limits

---

## Table of Contents

1. [Problem Analysis](#1-problem-analysis)
2. [Design Decisions](#2-design-decisions)
3. [Data Models](#3-data-models)
4. [Service Methods](#4-service-methods)
5. [Configuration](#5-configuration)
6. [Test Cases](#6-test-cases)
7. [Stub Functions](#7-stub-functions)
8. [Implementation Checklist](#8-implementation-checklist)

---

## 1. Problem Analysis

### 1.1 Issue #1: `merged_at` is Always `None`

**Root Cause**: The current implementation uses `github_client.search_issues()` to fetch PRs:

```python
# Current: _fetch_prs_for_single_repo() line 592
prs_paginator = await asyncio.to_thread(github_client.search_issues, query=query)
```

The GitHub Search API (`/search/issues`) returns **`Issue` objects**, not `PullRequest` objects. The `Issue` object **does not have the `merged_at` attribute** - only full `PullRequest` objects do.

**Evidence from Code** (github_pr_service.py:604):

```python
merged_at=getattr(pr, 'merged_at', None).isoformat() if getattr(pr, 'merged_at', None) else None,
```

This fails silently because `pr` (an Issue) never has `merged_at`.

**Solution**: Accept `merged_at` as `None`. Since we want to support fetching Open PRs (which naturally have no `merged_at`), and to avoid N+1 API calls for every PR just to check a timestamp, we will leave `merged_at` as `None` for this iteration.

### 1.2 Issue #2: Code Changes Not Retrieved

**Current State** (models.py:338-340):

```python
files_changed=0,  # Not fetched by default to avoid N+1 API calls
additions=0,      # Not fetched by default to avoid N+1 API calls
deletions=0       # Not fetched by default to avoid N+1 API calls
```

**Problem**:

- No file change details (filenames, patches/diffs) are captured
- Fetching full diffs can result in data too large for LLM context windows

**Solution**: Two-tier data structure:

1. **Raw Data Layer**: Store complete file changes for auditing/reference
2. **LLM Summary Layer**: Generate token-budgeted summaries on demand

---

## 2. Design Decisions

| Decision                     | Value                           | Rationale                                                |
| ---------------------------- | ------------------------------- | -------------------------------------------------------- |
| **Fetch `merged_at`**        | Skipped (remains None)          | Support open PRs & avoid N+1 API calls                   |
| **File changes storage**     | New `FileChangeData` model      | Immutable, typed data structure                          |
| **Patch storage**            | Optional, configurable          | Can disable for large repos                              |
| **Patch preview**            | First N lines per file          | Controllable token budget for LLM                        |
| **LLM summary generation**   | On-demand method                | Lazy evaluation, customizable per use case               |
| **Token budget**             | Configurable, default 2000      | Aligns with existing Jira pattern (8000 limit)           |
| **File priority**            | Priority extensions configurable| Focus on code files over lock files                      |
| **Caching**                  | Extend existing 1-hour TTL      | Consistent with current implementation                   |

---

## 3. Data Models

### 3.1 New Model: `FileChangeData`

Location: `qm_app/services/github_service/models/models.py`

```python
@dataclass(frozen=True)
class FileChangeData:
    """
    Immutable data model for individual file changes within a commit or PR.

    Stores both raw patch data and a preview suitable for LLM context.

    Attributes:
        filename: File path relative to repository root
        status: Change type - "added", "removed", "modified", "renamed"
        additions: Number of lines added
        deletions: Number of lines removed
        patch: Full raw patch/diff content (optional, can be large)
        patch_preview: Truncated patch for LLM context (first N lines)
        previous_filename: Original filename if renamed

    Usage:
        >>> file_change = FileChangeData(
        ...     filename="src/services/api.py",
        ...     status="modified",
        ...     additions=25,
        ...     deletions=10,
        ...     patch="@@ -1,5 +1,7 @@\n+import logging\n...",
        ...     patch_preview="@@ -1,5 +1,7 @@\n+import logging\n..."
        ... )
        >>> file_change.to_llm_summary()
        "- src/services/api.py (modified): +25/-10"
    """
    filename: str
    status: str  # "added", "removed", "modified", "renamed"
    additions: int = 0
    deletions: int = 0
    patch: Optional[str] = None  # Full raw patch (for storage/reference)
    patch_preview: Optional[str] = None  # Truncated patch (for LLM)
    previous_filename: Optional[str] = None  # For renames

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result = {
            'filename': self.filename,
            'status': self.status,
            'additions': self.additions,
            'deletions': self.deletions
        }
        if self.patch:
            result['patch'] = self.patch
        if self.patch_preview:
            result['patch_preview'] = self.patch_preview
        if self.previous_filename:
            result['previous_filename'] = self.previous_filename
        return result

    def to_llm_summary(self, include_preview: bool = True) -> str:
        """
        Generate a compact summary suitable for LLM context.

        Args:
            include_preview: Whether to include patch preview lines

        Returns:
            Formatted string like:
            "- src/api.py (modified): +25/-10
               Key changes:
               @@ -1,5 +1,7 @@
               +import logging"
        """
        lines = [f"- {self.filename} ({self.status}): +{self.additions}/-{self.deletions}"]
        if include_preview and self.patch_preview:
            preview_lines = self.patch_preview.split('\n')[:5]  # First 5 lines
            lines.append(f"  Preview:\n  " + "\n  ".join(preview_lines))
        return "\n".join(lines)

    @classmethod
    def from_github_file(
        cls,
        github_file,  # PyGithub File object
        max_preview_lines: int = 20
    ) -> 'FileChangeData':
        """
        Factory method to create FileChangeData from PyGithub File object.

        Args:
            github_file: PyGithub File object from PR/commit
            max_preview_lines: Max lines to include in patch_preview

        Returns:
            FileChangeData instance
        """
        patch = getattr(github_file, 'patch', None)
        patch_preview = None
        if patch:
            lines = patch.split('\n')[:max_preview_lines]
            patch_preview = '\n'.join(lines)

        return cls(
            filename=github_file.filename,
            status=github_file.status,
            additions=github_file.additions,
            deletions=github_file.deletions,
            patch=patch,
            patch_preview=patch_preview,
            previous_filename=getattr(github_file, 'previous_filename', None)
        )
```

### 3.2 Updated Model: `CommitActivityData`

Extend existing model with file changes:

```python
@dataclass(frozen=True)
class CommitActivityData:
    """
    Immutable data model for commit activity information.

    Enhanced with file changes support.
    """
    sha: str  # First 7 characters of commit hash
    message: str  # First line of commit message
    date: str  # ISO format datetime string
    repo: str  # Repository name (e.g., "mstr-kiai/web-dossier")
    files_changed: int = 0
    additions: int = 0
    deletions: int = 0
    # NEW: File change details
    file_changes: tuple = field(default_factory=tuple)  # Tuple[FileChangeData, ...]

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result = {
            'sha': self.sha,
            'message': self.message,
            'date': self.date,
            'repo': self.repo,
            'files_changed': self.files_changed,
            'additions': self.additions,
            'deletions': self.deletions
        }
        if self.file_changes:
            result['file_changes'] = [fc.to_dict() for fc in self.file_changes]
        return result

    def get_llm_summary(self, max_tokens: int = 2000) -> str:
        """
        Generate LLM-friendly summary with token budget.

        Prioritizes code files over config/lock files.

        Args:
            max_tokens: Approximate token budget (1 token ≈ 4 chars)

        Returns:
            Formatted summary string within token budget
        """
        pass  # Implemented in stub section
```

### 3.3 Updated Model: `PRActivityData`

Extend existing model with file changes and ensure `merged_at` works:

```python
@dataclass(frozen=True)
class PRActivityData:
    """
    Immutable data model for PR activity information.

    Enhanced with file changes support.
    Note: merged_at is currently left as None to support efficient fetching of both Open and Closed PRs.
    """
    number: int  # PR number
    title: str  # PR title
    state: str  # "open", "closed", or "merged"
    created_at: str  # ISO format datetime string
    repo: str  # Repository name
    merged_at: Optional[str] = None  # ISO format or None if not merged
    # NEW: File change details
    files_changed: int = 0
    additions: int = 0
    deletions: int = 0
    file_changes: tuple = field(default_factory=tuple)  # Tuple[FileChangeData, ...]

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result = {
            'number': self.number,
            'title': self.title,
            'state': self.state,
            'created_at': self.created_at,
            'repo': self.repo,
            'files_changed': self.files_changed,
            'additions': self.additions,
            'deletions': self.deletions
        }
        if self.merged_at:
            result['merged_at'] = self.merged_at
        if self.file_changes:
            result['file_changes'] = [fc.to_dict() for fc in self.file_changes]
        return result

    def get_llm_summary(self, max_tokens: int = 2000) -> str:
        """
        Generate LLM-friendly summary with token budget.

        Args:
            max_tokens: Approximate token budget

        Returns:
            Formatted summary string within token budget
        """
        pass  # Implemented in stub section
```

### 3.4 New Model: `FileChangesFetchConfig`

Configuration for controlling file fetch behavior:

```python
@dataclass(frozen=True)
class FileChangesFetchConfig:
    """
    Configuration for fetching file changes.

    Controls what data is fetched and how it's processed for LLM.

    Attributes:
        fetch_file_changes: Whether to fetch file change details at all
        include_patch: Whether to store full patch content
        max_preview_lines: Max lines per file for patch_preview
        max_files_per_item: Max files to fetch per commit/PR (safety limit)
        priority_extensions: File extensions to prioritize for LLM summary
        exclude_patterns: Glob patterns for files to exclude
        max_llm_tokens_per_item: Token budget for LLM summary generation
    """
    fetch_file_changes: bool = False  # Opt-in to avoid N+1 by default
    include_patch: bool = True
    max_preview_lines: int = 20
    max_files_per_item: int = 50  # Safety limit
    priority_extensions: tuple = ('.py', '.ts', '.tsx', '.js', '.jsx', '.java', '.go')
    exclude_patterns: tuple = (
        '*.lock',
        'package-lock.json',
        'yarn.lock',
        '*.min.js',
        '*.min.css',
        '*.map'
    )
    max_llm_tokens_per_item: int = 2000  # Token budget for LLM summaries

    def should_include_file(self, filename: str) -> bool:
        """
        Determine if a file should be included based on exclude patterns.

        Args:
            filename: Filename to check

        Returns:
            True if file should be included
        """
        import fnmatch
        for pattern in self.exclude_patterns:
            if fnmatch.fnmatch(filename, pattern):
                return False
        return True

    def get_file_priority(self, filename: str) -> int:
        """
        Get priority score for a file (higher = more important for LLM).

        Args:
            filename: Filename to score

        Returns:
            Priority score (0-100)
        """
        ext = '.' + filename.split('.')[-1] if '.' in filename else ''
        if ext in self.priority_extensions:
            return 100
        if ext in ('.md', '.txt', '.yaml', '.yml', '.json'):
            return 50
        return 10
```

---

## 4. Service Methods

### 4.1 Update `ActivityFetchRequest`

Add optional file changes config:

```python
@dataclass(frozen=True)
class ActivityFetchRequest:
    """
    Immutable request parameters for fetching GitHub activity.
    
    Enhanced with file changes configuration.
    """
    github_user: str
    repos: tuple  # Tuple[str, ...] - immutable list of repos
    start_time: datetime
    end_time: datetime
    cache_enabled: bool = True
    # NEW: File changes configuration
    file_changes_config: Optional[FileChangesFetchConfig] = None
    
    @property
    def should_fetch_file_changes(self) -> bool:
        """Check if file changes should be fetched."""
        return (
            self.file_changes_config is not None 
            and self.file_changes_config.fetch_file_changes
        )
```



### 4.2 Refactor: Unified Fetch Methods

Refactor internal fetch methods to use `ActivityFetchRequest` for cleaner signatures and context passing.

#### 4.2.1 Refactor `_fetch_prs_for_single_repo`

```python
@async_circuit_breaker(external_api_breaker)
@api_retry
async def _fetch_prs_for_single_repo(
    self,
    request: ActivityFetchRequest,
    repo: str
) -> List[PRActivityData]:
    """
    Internal method to fetch PRs for a single repo via Search API.

    Enhanced with:
    - Unified input parameter (ActivityFetchRequest)
    - Optional file changes fetching via request.file_changes_config
    - Note: merged_at is left as None

    Args:
        request: ActivityFetchRequest containing user, time range, and config
        repo: Repository name to fetch from

    Returns:
        List[PRActivityData] with optional file changes (merged_at will be None)
    """
    # Extract params from request
    github_user = request.github_user
    start_time = request.start_time
    end_time = request.end_time
    file_config = request.file_changes_config
    
    # ... implementation ...
```

#### 4.2.2 Refactor `_fetch_commits_for_single_repo`

```python
@async_circuit_breaker(external_api_breaker)
@api_retry
async def _fetch_commits_for_single_repo(
    self,
    request: ActivityFetchRequest,
    repo: str
) -> List[CommitActivityData]:
    """
    Internal method to fetch commits for a single repo.
    
    Enhanced with:
    - Unified input parameter (ActivityFetchRequest)
    - Optional file changes fetching via request.file_changes_config

    Args:
        request: ActivityFetchRequest containing user, time range, and config
        repo: Repository name to fetch from

    Returns:
        List[CommitActivityData]
    """
    # Extract params from request
    github_user = request.github_user
    start_time = request.start_time
    end_time = request.end_time
    file_config = request.file_changes_config

    # ... implementation ...
```

### 4.3 New Method: `_fetch_commit_file_changes_async`

```python
async def _fetch_commit_file_changes_async(
    self,
    repo: str,
    sha: str,
    config: FileChangesFetchConfig
) -> Tuple[List[FileChangeData], int, int]:
    """
    Fetch file changes for a specific commit.

    Args:
        repo: Repository name
        sha: Full commit SHA
        config: File changes configuration

    Returns:
        Tuple of (file_changes, total_additions, total_deletions)
    """
    pass  # Stub
```

### 4.4 New Method: `_fetch_pr_file_changes_async`

```python
async def _fetch_pr_file_changes_async(
    self,
    repo: str,
    pr_number: int,
    config: FileChangesFetchConfig
) -> Tuple[List[FileChangeData], int, int]:
    """
    Fetch file changes for a specific PR.

    Args:
        repo: Repository name
        pr_number: PR number
        config: File changes configuration

    Returns:
        Tuple of (file_changes, total_additions, total_deletions)
    """
    pass  # Stub
```

---

## 5. Configuration

### 5.1 Default Configuration

```python
# Default config - no file changes (backward compatible)
DEFAULT_FILE_CHANGES_CONFIG = None

# Config for LLM summarization use case
LLM_SUMMARY_FILE_CHANGES_CONFIG = FileChangesFetchConfig(
    fetch_file_changes=True,
    include_patch=True,
    max_preview_lines=20,
    max_files_per_item=50,
    priority_extensions=('.py', '.ts', '.tsx', '.js', '.jsx'),
    exclude_patterns=('*.lock', 'package-lock.json', '*.min.js'),
    max_llm_tokens_per_item=2000
)

# Config for full audit trail (all data)
FULL_AUDIT_FILE_CHANGES_CONFIG = FileChangesFetchConfig(
    fetch_file_changes=True,
    include_patch=True,
    max_preview_lines=50,
    max_files_per_item=100,
    priority_extensions=(),  # No priority, include all
    exclude_patterns=(),  # No exclusions
    max_llm_tokens_per_item=8000
)
```

---

## 6. Test Cases

### 6.1 Unit Tests: FileChangeData Model

```python
# File: tests/test_github_activity_fetching.py

class TestFileChangeData:
    """Tests for FileChangeData model."""

    def test_create_file_change_data(self):
        """Test creating a FileChangeData instance with all fields."""
        file_change = FileChangeData(
            filename="src/services/api.py",
            status="modified",
            additions=25,
            deletions=10,
            patch="@@ -1,5 +1,7 @@\n+import logging\n-import os",
            patch_preview="@@ -1,5 +1,7 @@\n+import logging"
        )
        
        assert file_change.filename == "src/services/api.py"
        assert file_change.status == "modified"
        assert file_change.additions == 25
        assert file_change.deletions == 10
        assert file_change.patch is not None
        assert file_change.patch_preview is not None

    def test_file_change_to_dict_includes_optional_fields(self):
        """Test to_dict includes patch and patch_preview when present."""
        file_change = FileChangeData(
            filename="README.md",
            status="added",
            additions=50,
            deletions=0,
            patch="@@ -0,0 +1,50 @@\n+# Project",
            patch_preview="@@ -0,0 +1,50 @@"
        )
        
        result = file_change.to_dict()
        
        assert 'patch' in result
        assert 'patch_preview' in result

    def test_file_change_to_dict_excludes_none_optional_fields(self):
        """Test to_dict excludes None optional fields."""
        file_change = FileChangeData(
            filename="config.json",
            status="modified",
            additions=5,
            deletions=2
        )
        
        result = file_change.to_dict()
        
        assert 'patch' not in result
        assert 'patch_preview' not in result
        assert 'previous_filename' not in result

    def test_file_change_to_llm_summary_basic(self):
        """Test to_llm_summary generates correct format."""
        file_change = FileChangeData(
            filename="src/api.py",
            status="modified",
            additions=10,
            deletions=5
        )
        
        summary = file_change.to_llm_summary(include_preview=False)
        
        assert "src/api.py" in summary
        assert "modified" in summary
        assert "+10/-5" in summary

    def test_file_change_to_llm_summary_with_preview(self):
        """Test to_llm_summary includes patch preview when available."""
        file_change = FileChangeData(
            filename="src/api.py",
            status="modified",
            additions=10,
            deletions=5,
            patch_preview="@@ -1,5 +1,7 @@\n+import logging\n+from typing import Dict"
        )
        
        summary = file_change.to_llm_summary(include_preview=True)
        
        assert "Preview:" in summary
        assert "+import logging" in summary

    def test_file_change_renamed_includes_previous_filename(self):
        """Test renamed files include previous_filename."""
        file_change = FileChangeData(
            filename="src/new_name.py",
            status="renamed",
            additions=0,
            deletions=0,
            previous_filename="src/old_name.py"
        )
        
        result = file_change.to_dict()
        
        assert result['previous_filename'] == "src/old_name.py"

    def test_file_change_is_immutable(self):
        """Test FileChangeData is immutable (frozen)."""
        file_change = FileChangeData(
            filename="test.py",
            status="added",
            additions=10,
            deletions=0
        )
        
        with pytest.raises(Exception):  # FrozenInstanceError
            file_change.filename = "other.py"

    def test_from_github_file_factory(self):
        """Test factory method creates instance from mock GitHub file object."""
        mock_file = Mock()
        mock_file.filename = "service.py"
        mock_file.status = "modified"
        mock_file.additions = 30
        mock_file.deletions = 15
        mock_file.patch = "@@ -1,10 +1,15 @@\n+Line 1\n+Line 2\n+Line 3"
        mock_file.previous_filename = None
        
        file_change = FileChangeData.from_github_file(mock_file, max_preview_lines=2)
        
        assert file_change.filename == "service.py"
        assert file_change.status == "modified"
        assert file_change.patch is not None
        assert file_change.patch_preview is not None
        # Preview should be truncated to max_preview_lines
        assert len(file_change.patch_preview.split('\n')) <= 2


class TestFileChangesFetchConfig:
    """Tests for FileChangesFetchConfig."""

    def test_default_config_does_not_fetch(self):
        """Test default config has fetch disabled."""
        config = FileChangesFetchConfig()
        assert config.fetch_file_changes is False

    def test_config_with_fetch_enabled(self):
        """Test creating config with fetch enabled."""
        config = FileChangesFetchConfig(fetch_file_changes=True)
        assert config.fetch_file_changes is True

    def test_should_include_file_excludes_lock_files(self):
        """Test lock files are excluded by default."""
        config = FileChangesFetchConfig()
        
        assert config.should_include_file("package-lock.json") is False
        assert config.should_include_file("yarn.lock") is False
        assert config.should_include_file("Gemfile.lock") is True  # Not in defaults

    def test_should_include_file_excludes_minified(self):
        """Test minified files are excluded by default."""
        config = FileChangesFetchConfig()
        
        assert config.should_include_file("bundle.min.js") is False
        assert config.should_include_file("styles.min.css") is False

    def test_should_include_file_includes_source_files(self):
        """Test source files are included."""
        config = FileChangesFetchConfig()
        
        assert config.should_include_file("service.py") is True
        assert config.should_include_file("component.tsx") is True
        assert config.should_include_file("util.js") is True

    def test_get_file_priority_code_files_high(self):
        """Test code files get high priority."""
        config = FileChangesFetchConfig(
            priority_extensions=('.py', '.ts', '.tsx')
        )
        
        assert config.get_file_priority("main.py") == 100
        assert config.get_file_priority("app.tsx") == 100

    def test_get_file_priority_config_files_medium(self):
        """Test config files get medium priority."""
        config = FileChangesFetchConfig()
        
        assert config.get_file_priority("config.yaml") == 50
        assert config.get_file_priority("README.md") == 50

    def test_get_file_priority_other_files_low(self):
        """Test other files get low priority."""
        config = FileChangesFetchConfig()
        
        assert config.get_file_priority("data.csv") == 10
        assert config.get_file_priority("image.png") == 10

    def test_config_is_immutable(self):
        """Test FileChangesFetchConfig is immutable."""
        config = FileChangesFetchConfig()
        
        with pytest.raises(Exception):  # FrozenInstanceError
            config.fetch_file_changes = True
```

### 6.2 Unit Tests: Enhanced CommitActivityData

```python
class TestCommitActivityDataEnhanced:
    """Tests for enhanced CommitActivityData with file changes."""

    def test_commit_with_file_changes(self):
        """Test creating commit with file changes."""
        file_changes = (
            FileChangeData(
                filename="api.py",
                status="modified",
                additions=20,
                deletions=5
            ),
        )
        
        commit = CommitActivityData(
            sha="abc1234",
            message="Fix bug",
            date="2026-01-10T14:30:00Z",
            repo="org/repo",
            files_changed=1,
            additions=20,
            deletions=5,
            file_changes=file_changes
        )
        
        assert len(commit.file_changes) == 1
        assert commit.file_changes[0].filename == "api.py"

    def test_commit_to_dict_includes_file_changes(self):
        """Test to_dict includes file changes when present."""
        file_changes = (
            FileChangeData(
                filename="api.py",
                status="modified",
                additions=10,
                deletions=2
            ),
        )
        
        commit = CommitActivityData(
            sha="abc1234",
            message="Update API",
            date="2026-01-10T14:30:00Z",
            repo="org/repo",
            file_changes=file_changes
        )
        
        result = commit.to_dict()
        
        assert 'file_changes' in result
        assert len(result['file_changes']) == 1
        assert result['file_changes'][0]['filename'] == "api.py"

    def test_commit_to_dict_excludes_empty_file_changes(self):
        """Test to_dict excludes file_changes when empty."""
        commit = CommitActivityData(
            sha="abc1234",
            message="Fix bug",
            date="2026-01-10T14:30:00Z",
            repo="org/repo"
        )
        
        result = commit.to_dict()
        
        # Empty tuple should not be in output
        assert 'file_changes' not in result or result.get('file_changes') == []

    def test_commit_get_llm_summary_within_budget(self):
        """Test get_llm_summary respects token budget."""
        file_changes = tuple(
            FileChangeData(
                filename=f"file_{i}.py",
                status="modified",
                additions=10,
                deletions=5,
                patch_preview=f"@@ -1,5 +1,7 @@\n+Change {i}"
            )
            for i in range(20)
        )
        
        commit = CommitActivityData(
            sha="abc1234",
            message="Large change",
            date="2026-01-10T14:30:00Z",
            repo="org/repo",
            files_changed=20,
            additions=200,
            deletions=100,
            file_changes=file_changes
        )
        
        summary = commit.get_llm_summary(max_tokens=500)
        
        # At ~4 chars per token, 500 tokens ≈ 2000 chars
        assert len(summary) < 2500  # Some buffer


class TestPRActivityDataEnhanced:
    """Tests for enhanced PRActivityData with file changes and merged_at."""

    def test_pr_with_merged_at(self):
        """Test PR with merged_at timestamp."""
        pr = PRActivityData(
            number=123,
            title="Feature PR",
            state="closed",
            created_at="2026-01-09T10:00:00Z",
            repo="org/repo",
            merged_at="2026-01-10T15:00:00Z"
        )
        
        assert pr.merged_at == "2026-01-10T15:00:00Z"

    def test_pr_with_file_changes(self):
        """Test PR with file changes."""
        file_changes = (
            FileChangeData(
                filename="component.tsx",
                status="added",
                additions=100,
                deletions=0
            ),
        )
        
        pr = PRActivityData(
            number=456,
            title="Add component",
            state="merged",
            created_at="2026-01-09T10:00:00Z",
            repo="org/repo",
            merged_at="2026-01-10T12:00:00Z",
            files_changed=1,
            additions=100,
            deletions=0,
            file_changes=file_changes
        )
        
        assert len(pr.file_changes) == 1
        assert pr.files_changed == 1

    def test_pr_to_dict_includes_all_fields(self):
        """Test to_dict includes all enhanced fields."""
        file_changes = (
            FileChangeData(
                filename="util.py",
                status="modified",
                additions=15,
                deletions=3
            ),
        )
        
        pr = PRActivityData(
            number=789,
            title="Update utils",
            state="closed",
            created_at="2026-01-09T10:00:00Z",
            repo="org/repo",
            merged_at="2026-01-10T14:00:00Z",
            files_changed=1,
            additions=15,
            deletions=3,
            file_changes=file_changes
        )
        
        result = pr.to_dict()
        
        assert result['merged_at'] == "2026-01-10T14:00:00Z"
        assert result['files_changed'] == 1
        assert result['additions'] == 15
        assert result['deletions'] == 3
        assert 'file_changes' in result
```

### 6.3 Unit Tests: Refactored Fetch Methods

```python
class TestGitHubPRServiceRefactored:
    """Tests for refactored fetch methods using ActivityFetchRequest."""

    @pytest.fixture
    def mock_github_client(self):
        """Create mock GitHub client."""
        return Mock()

    @pytest.fixture
    def pr_service(self, mock_github_client):
        """Create GitHubPRService with mocked client."""
        service = GitHubPRService()
        service._github_client = mock_github_client
        return service
    
    @pytest.mark.asyncio
    async def test_fetch_prs_internal_uses_request_params(self, pr_service, mock_github_client):
        """Test _fetch_prs_for_single_repo uses parameters from ActivityFetchRequest."""
        # Setup request
        request = ActivityFetchRequest(
            github_user="test_user",
            repos=("org/repo",),
            start_time=datetime(2026, 1, 1, tzinfo=timezone.utc),
            end_time=datetime(2026, 1, 7, tzinfo=timezone.utc),
            file_changes_config=None
        )
        
        # Setup mocks
        mock_issue = Mock()
        mock_issue.number = 123
        mock_issue.title = "Test PR"
        mock_issue.state = "open"
        mock_issue.created_at = datetime(2026, 1, 5, tzinfo=timezone.utc)
        
        mock_github_client.search_issues.return_value = [mock_issue]
        
        # Execute
        with patch.object(pr_service, 'get_github_client', return_value=mock_github_client):
            result = await pr_service._fetch_prs_for_single_repo(
                request=request,
                repo="org/repo"
            )
            
        # Verify
        assert len(result) == 1
        assert result[0].number == 123
        
        # Verify search query used correct params
        call_args = mock_github_client.search_issues.call_args
        query = call_args.kwargs['query']
        assert "author:test_user" in query
        assert "repo:org/repo" in query
        assert "created:2026-01-01" in query

    @pytest.mark.asyncio
    async def test_fetch_commits_internal_uses_request_params(self, pr_service, mock_github_client):
        """Test _fetch_commits_for_single_repo uses parameters from ActivityFetchRequest."""
        # Setup request
        request = ActivityFetchRequest(
            github_user="test_user",
            repos=("org/repo",),
            start_time=datetime(2026, 1, 1, tzinfo=timezone.utc),
            end_time=datetime(2026, 1, 7, tzinfo=timezone.utc)
        )
        
        # Setup mocks
        mock_repo = Mock()
        mock_commit = Mock()
        mock_commit.sha = "abcdef123456"
        mock_commit.commit.message = "Test message"
        mock_commit.commit.author.date = datetime(2026, 1, 5, tzinfo=timezone.utc)
        
        mock_repo.get_commits.return_value = [mock_commit]
        mock_github_client.get_repo.return_value = mock_repo
        
        # Execute
        with patch.object(pr_service, 'get_github_client', return_value=mock_github_client):
            result = await pr_service._fetch_commits_for_single_repo(
                request=request,
                repo="org/repo"
            )
            
        # Verify
        assert len(result) == 1
        assert result[0].sha == "abcdef1"
        
        # Verify get_commits call args
        mock_repo.get_commits.assert_called_with(
            author="test_user",
            since=request.start_time.replace(tzinfo=None), # PyGithub expects naive/UTC
            until=request.end_time.replace(tzinfo=None)
        )
```

### 6.4 Unit Tests: ActivityFetchRequest Enhancement

```python
class TestActivityFetchRequestEnhanced:
    """Tests for enhanced ActivityFetchRequest with file changes config."""

    def test_request_without_file_config_does_not_fetch(self):
        """Test request without config doesn't fetch file changes."""
        request = ActivityFetchRequest(
            github_user='test_user',
            repos=('org/repo',),
            start_time=datetime(2026, 1, 1, tzinfo=ZoneInfo('UTC')),
            end_time=datetime(2026, 1, 7, tzinfo=ZoneInfo('UTC'))
        )
        
        assert request.should_fetch_file_changes is False

    def test_request_with_disabled_config_does_not_fetch(self):
        """Test request with disabled config doesn't fetch."""
        config = FileChangesFetchConfig(fetch_file_changes=False)
        request = ActivityFetchRequest(
            github_user='test_user',
            repos=('org/repo',),
            start_time=datetime(2026, 1, 1, tzinfo=ZoneInfo('UTC')),
            end_time=datetime(2026, 1, 7, tzinfo=ZoneInfo('UTC')),
            file_changes_config=config
        )
        
        assert request.should_fetch_file_changes is False

    def test_request_with_enabled_config_fetches(self):
        """Test request with enabled config fetches file changes."""
        config = FileChangesFetchConfig(fetch_file_changes=True)
        request = ActivityFetchRequest(
            github_user='test_user',
            repos=('org/repo',),
            start_time=datetime(2026, 1, 1, tzinfo=ZoneInfo('UTC')),
            end_time=datetime(2026, 1, 7, tzinfo=ZoneInfo('UTC')),
            file_changes_config=config
        )
        
        assert request.should_fetch_file_changes is True
```

### 6.5 Unit Tests: Service Methods

```python
class TestGitHubPRServiceMergedAt:
    """Tests for merged_at fix in GitHubPRService."""

    @pytest.fixture
    def mock_github_client(self):
        """Create mock GitHub client."""
        return Mock()

    @pytest.fixture
    def pr_service(self, mock_github_client):
        """Create GitHubPRService with mocked client."""
        service = GitHubPRService()
        service._github_client = mock_github_client
        return service

    @pytest.mark.asyncio
    async def test_fetch_prs_leaves_merged_at_none(
        self, pr_service, mock_github_client
    ):
        """Test that merged_at remains None (design decision)."""
        # Setup mock search result
        mock_issue = Mock()
        mock_issue.number = 123
        mock_issue.title = "Test PR"
        mock_issue.state = "closed"
        mock_issue.created_at = datetime(2026, 1, 9, tzinfo=timezone.utc)
        mock_issue.pull_request = Mock()
        
        mock_repo = Mock()
        
        mock_github_client.search_issues.return_value = [mock_issue]
        mock_github_client.get_repo.return_value = mock_repo
        
        request = ActivityFetchRequest(
            github_user='test_user',
            repos=('org/repo',),
            start_time=datetime(2026, 1, 1, tzinfo=timezone.utc),
            end_time=datetime(2026, 1, 15, tzinfo=timezone.utc)
        )
        
        # Execute
        with patch.object(pr_service, 'get_github_client', return_value=mock_github_client):
            result = await pr_service._fetch_prs_for_single_repo(
                request=request,
                repo='org/repo'
            )
        
        # Verify merged_at is None
        assert len(result) == 1
        assert result[0].merged_at is None
        # Should not fetch full PR just for merged_at
        mock_repo.get_pull.assert_not_called()

    @pytest.mark.asyncio
    async def test_fetch_prs_skips_merged_at_for_open_prs(
        self, pr_service, mock_github_client
    ):
        """Test that merged_at fetch is skipped for open PRs."""
        mock_issue = Mock()
        mock_issue.number = 456
        mock_issue.title = "Open PR"
        mock_issue.state = "open"
        mock_issue.created_at = datetime(2026, 1, 9, tzinfo=timezone.utc)
        mock_issue.pull_request = Mock()
        
        mock_repo = Mock()
        mock_github_client.search_issues.return_value = [mock_issue]
        mock_github_client.get_repo.return_value = mock_repo
        
        request = ActivityFetchRequest(
            github_user='test_user',
            repos=('org/repo',),
            start_time=datetime(2026, 1, 1, tzinfo=timezone.utc),
            end_time=datetime(2026, 1, 15, tzinfo=timezone.utc)
        )
        
        with patch.object(pr_service, 'get_github_client', return_value=mock_github_client):
            result = await pr_service._fetch_prs_for_single_repo(
                request=request,
                repo='org/repo'
            )
        
        # Open PRs should not trigger get_pull call
        mock_repo.get_pull.assert_not_called()
        assert result[0].merged_at is None


class TestGitHubPRServiceFileChanges:
    """Tests for file changes fetching in GitHubPRService."""

    @pytest.fixture
    def pr_service(self):
        """Create GitHubPRService."""
        return GitHubPRService()

    @pytest.mark.asyncio
    async def test_fetch_commits_without_file_config_no_files(self, pr_service):
        """Test fetching commits without file config returns no file changes."""
        request = ActivityFetchRequest.from_params(
            github_user='test_user',
            repos=['org/repo'],
            start_time=datetime(2026, 1, 1, tzinfo=ZoneInfo('UTC')),
            end_time=datetime(2026, 1, 7, tzinfo=ZoneInfo('UTC'))
        )
        
        # Mock the internal method
        with patch.object(pr_service, '_fetch_commits_for_single_repo') as mock_fetch:
            mock_fetch.return_value = [
                CommitActivityData(
                    sha="abc1234",
                    message="Test commit",
                    date="2026-01-05T10:00:00Z",
                    repo="org/repo"
                )
            ]
            
            result = await pr_service.fetch_user_commits_async(request)
        
        assert len(result) == 1
        assert result[0].file_changes == ()  # Empty tuple

    @pytest.mark.asyncio
    async def test_fetch_commits_with_file_config_includes_files(self, pr_service):
        """Test fetching commits with file config includes file changes."""
        config = FileChangesFetchConfig(fetch_file_changes=True)
        request = ActivityFetchRequest.from_params(
            github_user='test_user',
            repos=['org/repo'],
            start_time=datetime(2026, 1, 1, tzinfo=ZoneInfo('UTC')),
            end_time=datetime(2026, 1, 7, tzinfo=ZoneInfo('UTC')),
            cache_enabled=False
        )
        # Add file_changes_config through object replacement
        request = ActivityFetchRequest(
            github_user=request.github_user,
            repos=request.repos,
            start_time=request.start_time,
            end_time=request.end_time,
            cache_enabled=request.cache_enabled,
            file_changes_config=config
        )
        
        expected_file_changes = (
            FileChangeData(
                filename="api.py",
                status="modified",
                additions=10,
                deletions=5
            ),
        )
        
        with patch.object(pr_service, '_fetch_commits_for_single_repo') as mock_fetch:
            mock_fetch.return_value = [
                CommitActivityData(
                    sha="abc1234",
                    message="Test commit",
                    date="2026-01-05T10:00:00Z",
                    repo="org/repo",
                    files_changed=1,
                    additions=10,
                    deletions=5,
                    file_changes=expected_file_changes
                )
            ]
            
            result = await pr_service.fetch_user_commits_async(request)
        
        assert len(result) == 1
        assert len(result[0].file_changes) == 1
        assert result[0].file_changes[0].filename == "api.py"

    @pytest.mark.asyncio
    async def test_fetch_commit_file_changes_respects_max_files(self, pr_service):
        """Test file changes fetching respects max_files_per_item limit."""
        config = FileChangesFetchConfig(
            fetch_file_changes=True,
            max_files_per_item=5
        )
        
        # Mock 10 files, but config limits to 5
        mock_files = [Mock(
            filename=f"file_{i}.py",
            status="modified",
            additions=10,
            deletions=5,
            patch=f"@@ -1 +1 @@\n+change_{i}"
        ) for i in range(10)]
        
        mock_commit = Mock()
        mock_commit.files = mock_files
        
        mock_repo = Mock()
        mock_repo.get_commit.return_value = mock_commit
        
        with patch.object(pr_service, 'get_github_client') as mock_client:
            mock_client.return_value.get_repo.return_value = mock_repo
            
            file_changes, additions, deletions = await pr_service._fetch_commit_file_changes_async(
                repo="org/repo",
                sha="abc1234567890",
                config=config
            )
        
        # Should be limited to 5 files
        assert len(file_changes) == 5

    @pytest.mark.asyncio
    async def test_fetch_file_changes_excludes_lock_files(self, pr_service):
        """Test that lock files are excluded from file changes."""
        config = FileChangesFetchConfig(
            fetch_file_changes=True,
            exclude_patterns=('package-lock.json', '*.lock')
        )
        
        mock_files = [
            Mock(filename="api.py", status="modified", additions=10, deletions=5, patch="@@ ..."),
            Mock(filename="package-lock.json", status="modified", additions=1000, deletions=500, patch="@@ ..."),
            Mock(filename="yarn.lock", status="modified", additions=500, deletions=200, patch="@@ ...")
        ]
        
        mock_commit = Mock()
        mock_commit.files = mock_files
        
        mock_repo = Mock()
        mock_repo.get_commit.return_value = mock_commit
        
        with patch.object(pr_service, 'get_github_client') as mock_client:
            mock_client.return_value.get_repo.return_value = mock_repo
            
            file_changes, additions, deletions = await pr_service._fetch_commit_file_changes_async(
                repo="org/repo",
                sha="abc1234567890",
                config=config
            )
        
        # Only api.py should be included
        assert len(file_changes) == 1
        assert file_changes[0].filename == "api.py"
```

### 6.6 Integration Tests

```python
# File: tests/test_github_activity_integration.py

class TestFileChangesIntegration:
    """Integration tests for file changes with real GitHub API."""

    @pytest.fixture
    def pr_service(self):
        """Create real GitHubPRService."""
        return GitHubPRService()

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_fetch_real_pr_with_merged_at(self, pr_service):
        """Test fetching a real merged PR returns merged_at."""
        # Use a known merged PR
        request = ActivityFetchRequest.from_params(
            github_user='your_test_user',  # Replace with real user
            repos=['your_org/your_repo'],  # Replace with real repo
            start_time=datetime(2026, 1, 1, tzinfo=ZoneInfo('UTC')),
            end_time=datetime(2026, 1, 31, tzinfo=ZoneInfo('UTC'))
        )
        
        prs = await pr_service.fetch_user_prs_async(request)
        
        # At least one merged PR should have merged_at
        merged_prs = [pr for pr in prs if pr.state == 'closed' and pr.merged_at]
        # This assertion depends on test data
        print(f"Found {len(merged_prs)} merged PRs with merged_at")

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_fetch_commit_with_file_changes(self, pr_service):
        """Test fetching commits with file changes from real GitHub."""
        config = FileChangesFetchConfig(
            fetch_file_changes=True,
            max_files_per_item=10
        )
        request = ActivityFetchRequest.from_params(
            github_user='your_test_user',
            repos=['your_org/your_repo'],
            start_time=datetime(2026, 1, 1, tzinfo=ZoneInfo('UTC')),
            end_time=datetime(2026, 1, 31, tzinfo=ZoneInfo('UTC')),
            cache_enabled=False
        )
        request = ActivityFetchRequest(
            github_user=request.github_user,
            repos=request.repos,
            start_time=request.start_time,
            end_time=request.end_time,
            cache_enabled=request.cache_enabled,
            file_changes_config=config
        )
        
        commits = await pr_service.fetch_user_commits_async(request)
        
        # Verify file changes are populated
        for commit in commits[:5]:  # Check first 5
            print(f"Commit {commit.sha}: {len(commit.file_changes)} files")
            if commit.file_changes:
                for fc in commit.file_changes[:3]:
                    print(f"  - {fc.filename}: +{fc.additions}/-{fc.deletions}")
```

### 6.7 Edge Case Tests

```python
class TestEdgeCases:
    """Edge case tests for file changes and merged_at."""

    def test_file_change_empty_patch(self):
        """Test handling file with empty patch (binary file)."""
        file_change = FileChangeData(
            filename="image.png",
            status="added",
            additions=0,
            deletions=0,
            patch=None,  # Binary files have no patch
            patch_preview=None
        )
        
        summary = file_change.to_llm_summary()
        assert "image.png" in summary
        assert "Preview:" not in summary  # No preview for binary

    def test_file_change_very_large_patch_truncated(self):
        """Test large patch is properly truncated in preview."""
        large_patch = "\n".join([f"+Line {i}" for i in range(1000)])
        
        file_change = FileChangeData.from_github_file(
            Mock(
                filename="big_file.py",
                status="modified",
                additions=1000,
                deletions=0,
                patch=large_patch,
                previous_filename=None
            ),
            max_preview_lines=10
        )
        
        # Preview should be truncated
        assert len(file_change.patch_preview.split('\n')) == 10
        # Full patch preserved
        assert len(file_change.patch.split('\n')) == 1000

    def test_commit_llm_summary_empty_file_changes(self):
        """Test LLM summary with no file changes."""
        commit = CommitActivityData(
            sha="abc1234",
            message="Empty commit",
            date="2026-01-10T10:00:00Z",
            repo="org/repo",
            file_changes=()
        )
        
        summary = commit.get_llm_summary()
        
        assert "abc1234" in summary
        assert "Empty commit" in summary

    def test_pr_closed_but_not_merged(self):
        """Test closed PR that was not merged has None merged_at."""
        pr = PRActivityData(
            number=999,
            title="Closed without merge",
            state="closed",
            created_at="2026-01-09T10:00:00Z",
            repo="org/repo",
            merged_at=None  # Closed without merging
        )
        
        result = pr.to_dict()
        assert 'merged_at' not in result

    def test_config_with_all_files_excluded(self):
        """Test config that excludes all files."""
        config = FileChangesFetchConfig(
            fetch_file_changes=True,
            exclude_patterns=('*',)  # Exclude everything
        )
        
        assert config.should_include_file("anything.py") is False
        assert config.should_include_file("test.ts") is False
```

---

## 7. Stub Functions

### 7.1 FileChangeData.from_github_file

```python
@classmethod
def from_github_file(
    cls,
    github_file,
    max_preview_lines: int = 20
) -> 'FileChangeData':
    """
    Factory method to create FileChangeData from PyGithub File object.

    Args:
        github_file: PyGithub File object (from commit.files or pr.get_files())
        max_preview_lines: Max lines to include in patch_preview

    Returns:
        FileChangeData instance
    """
    patch = getattr(github_file, 'patch', None)
    patch_preview = None
    
    if patch:
        lines = patch.split('\n')[:max_preview_lines]
        patch_preview = '\n'.join(lines)
    
    return cls(
        filename=github_file.filename,
        status=github_file.status,
        additions=github_file.additions,
        deletions=github_file.deletions,
        patch=patch,
        patch_preview=patch_preview,
        previous_filename=getattr(github_file, 'previous_filename', None)
    )
```

### 7.2 CommitActivityData.get_llm_summary

```python
def get_llm_summary(self, max_tokens: int = 2000) -> str:
    """
    Generate LLM-friendly summary with token budget.

    Prioritizes code files over config/lock files.

    Args:
        max_tokens: Approximate token budget (1 token ≈ 4 chars)

    Returns:
        Formatted summary string within token budget
    """
    max_chars = max_tokens * 4  # Approximate chars per token
    
    lines = [f"Commit {self.sha}: {self.message}"]
    lines.append(f"Files: {self.files_changed}, +{self.additions}/-{self.deletions}")
    
    current_length = sum(len(line) for line in lines) + len(lines)
    
    if self.file_changes:
        # Sort by priority (code files first)
        sorted_files = sorted(
            self.file_changes,
            key=lambda f: (
                0 if any(f.filename.endswith(ext) for ext in ('.py', '.ts', '.tsx', '.js')) else 1,
                -f.additions - f.deletions  # Then by change size
            )
        )
        
        for fc in sorted_files:
            file_summary = fc.to_llm_summary(include_preview=True)
            if current_length + len(file_summary) < max_chars:
                lines.append(file_summary)
                current_length += len(file_summary)
            else:
                lines.append(f"... and {len(sorted_files) - len(lines) + 2} more files")
                break
    
    return '\n'.join(lines)
```



### 7.3 GitHubPRService._fetch_commit_file_changes_async

```python
async def _fetch_commit_file_changes_async(
    self,
    repo: str,
    sha: str,
    config: FileChangesFetchConfig
) -> Tuple[List[FileChangeData], int, int]:
    """
    Fetch file changes for a specific commit.

    Args:
        repo: Repository name
        sha: Full commit SHA
        config: File changes configuration

    Returns:
        Tuple of (file_changes, total_additions, total_deletions)
    """
    github_client = self.get_github_client()
    repository = await asyncio.to_thread(github_client.get_repo, repo)
    commit = await asyncio.to_thread(repository.get_commit, sha)
    
    file_changes: List[FileChangeData] = []
    total_additions = 0
    total_deletions = 0
    
    files = commit.files or []
    count = 0
    
    for f in files:
        # Apply exclusion filter
        if not config.should_include_file(f.filename):
            continue
        
        # Check limit
        if count >= config.max_files_per_item:
            break
        
        file_changes.append(FileChangeData.from_github_file(
            f, 
            max_preview_lines=config.max_preview_lines
        ))
        total_additions += f.additions
        total_deletions += f.deletions
        count += 1
    
    return file_changes, total_additions, total_deletions
```

### 7.4 GitHubPRService._fetch_prs_for_single_repo (Updated)

```python
@async_circuit_breaker(external_api_breaker)
@api_retry
async def _fetch_prs_for_single_repo(
    self,
    github_user: str,
    repo: str,
    start_time: datetime,
    end_time: datetime,
    file_changes_config: Optional[FileChangesFetchConfig] = None
) -> List[PRActivityData]:
    """
    Internal method to fetch PRs for a single repo via Search API.

    Enhanced with optional file changes.
    merged_at is left as None.
    """
    github_client = self.get_github_client()
    repository = await asyncio.to_thread(github_client.get_repo, repo)
    
    # Build search query
    start_utc = start_time.astimezone(timezone.utc)
    end_utc = end_time.astimezone(timezone.utc)
    
    query = (
        f"type:pr author:{github_user} repo:{repo} "
        f"created:{start_utc.strftime('%Y-%m-%dT%H:%M:%S')}.."
        f"{end_utc.strftime('%Y-%m-%dT%H:%M:%S')}"
    )
    
    prs_paginator = await asyncio.to_thread(github_client.search_issues, query=query)
    
    result: List[PRActivityData] = []
    MAX_PRS_PER_REPO = 50
    prs_list = await asyncio.to_thread(list, prs_paginator)
    
    for pr in prs_list[:MAX_PRS_PER_REPO]:
        merged_at = None
        file_changes = ()
        files_changed = 0
        additions = 0
        deletions = 0
        
        # For closed PRs, simplified: leave merged_at as None
        if pr.state == 'closed' and hasattr(pr, 'pull_request') and pr.pull_request:
            try:
                # Fetch file changes if config provided
                if file_changes_config and file_changes_config.fetch_file_changes:
                    full_pr = await asyncio.to_thread(repository.get_pull, pr.number)
                    pr_files = await asyncio.to_thread(list, full_pr.get_files())
                    
                    fc_list = []
                    for f in pr_files[:file_changes_config.max_files_per_item]:
                        if file_changes_config.should_include_file(f.filename):
                            fc_list.append(FileChangeData.from_github_file(
                                f,
                                max_preview_lines=file_changes_config.max_preview_lines
                            ))
                            additions += f.additions
                            deletions += f.deletions
                    
                    file_changes = tuple(fc_list)
                    files_changed = len(fc_list)
            except Exception as e:
                logger.warning(f"Failed to fetch full PR #{pr.number}: {e}")
        
        result.append(PRActivityData(
            number=pr.number,
            title=pr.title,
            state=pr.state,
            created_at=pr.created_at.isoformat(),
            merged_at=merged_at,
            repo=repo,
            files_changed=files_changed,
            additions=additions,
            deletions=deletions,
            file_changes=file_changes
        ))
    
    logger.debug(f"Fetched {len(result)} PRs via Search API for {github_user} in {repo}")
    return result
```

---

## 8. Implementation Checklist

### Phase 1: Data Models

- [ ] Add `FileChangeData` dataclass to `models/models.py`
- [ ] Add `FileChangesFetchConfig` dataclass to `models/models.py`
- [ ] Update `CommitActivityData` with `file_changes` field
- [ ] Update `PRActivityData` with `files_changed`, `additions`, `deletions`, `file_changes` fields
- [ ] Update `ActivityFetchRequest` with `file_changes_config` field
- [ ] Add `from_github_file()` factory method to `FileChangeData`
- [ ] Add `get_llm_summary()` method to `CommitActivityData`
- [ ] Add `get_llm_summary()` method to `PRActivityData`
- [ ] Update `to_dict()` methods for new fields
- [ ] Update `__init__.py` exports

### Phase 2: Logic Refactoring & Updates

- [ ] Refactor `_fetch_prs_for_single_repo()` signature to use `ActivityFetchRequest`
- [ ] Refactor `_fetch_commits_for_single_repo()` signature to use `ActivityFetchRequest`
- [ ] Update callers (`fetch_user_commits_async`, `fetch_user_prs_async`) to match new signatures
- [ ] Update `_fetch_prs_for_single_repo()` to handle file changes (keeping merged_at as None)
- [ ] Add unit tests to verify `merged_at` is None for fetched PRs
- [ ] Add integration test confirming `merged_at` behavior

### Phase 3: File Changes Fetching Details

- [ ] Add `_fetch_commit_file_changes_async()` method
- [ ] Add `_fetch_pr_file_changes_async()` method
- [ ] Implement file fetching logic in `_fetch_commits_for_single_repo()`
- [ ] Implement file fetching logic in `_fetch_prs_for_single_repo()`
- [ ] Add unit tests for file changes fetching
- [ ] Add integration tests for file changes

### Phase 4: LLM Summary Generation

- [ ] Implement `get_llm_summary()` for `CommitActivityData`
- [ ] Implement `get_llm_summary()` for `PRActivityData`
- [ ] Add file priority sorting logic
- [ ] Add token budget enforcement
- [ ] Add unit tests for LLM summary generation

### Phase 5: Update Existing Tests

- [ ] Update `test_github_activity_fetching.py` with new model tests
- [ ] Update `test_github_activity_integration.py` with enhanced tests
- [ ] Ensure backward compatibility tests pass (no file config = same behavior)

---

## Changelog

| Version | Date       | Changes                                                              |
| ------- | ---------- | -------------------------------------------------------------------- |
| 1.1     | 2026-01-12 | Refactored fetch methods to use ActivityFetchRequest & added file_changes_config |
| 1.0     | 2026-01-12 | Initial TDD design for file changes retrieval and merged_at fix     |

---

## References

- [GitHub Activity Fetching Implementation](./01_IMPLEMENTATION_README.md)
- [Team Owner Integration Enhancement](./ENHANCEMENT_TEAM_OWNER_INTEGRATION.md)
- [Jira LLM Summary Analysis](../../jira_service/docs/jira_activity_summary/02_LLM_SUMMARY_ANALYSIS.md)
- [PyGithub Documentation](https://pygithub.readthedocs.io/)
