# TDD Plan: `fetch_multiple_prs_async` Exclude Patterns for File Details

## 1. Overview

### 1.1 Objective

Enhance the `fetch_multiple_prs_async` method in `GitHubPRService` to accept `exclude_patterns` configuration that allows skipping detailed file change fetching for files matching specified glob patterns. This optimization reduces API calls and improves performance when processing PRs with large numbers of irrelevant files (e.g., `*.md`, documentation, generated files).

### 1.2 Problem Statement

Currently, when `file_changes_config.fetch_file_changes=True`, the service fetches detailed patch content for **all** files in a PR. For PRs with many documentation files (`*.md`), test fixtures, or auto-generated files, this results in:
- Unnecessary API calls to fetch patch data
- Increased memory consumption
- Longer processing times
- Wasted LLM token budget on irrelevant content

### 1.3 Solution Summary

Introduce a **two-tier exclusion mechanism**:
1. **Metadata-only exclusion** (`skip_details_patterns`): Files matching these patterns are included in the file list for counting/stats but **without** fetching patch content.
2. **Full exclusion** (existing `exclude_patterns`): Files matching these patterns are completely excluded from results.

This allows users to:
- Track that `*.md` files exist in a PR (for context) without fetching their diffs
- Completely exclude `*.lock`, `*.min.js` files from processing (existing behavior)

---

## 2. Architecture Overview

### 2.1 Component Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           GitHubPRService                                    │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  fetch_multiple_prs_async(pr_urls, file_changes_config)                      │
│            │                                                                 │
│            ├──► For each PR URL:                                            │
│            │       fetch_pr_data_async(url, config)                         │
│            │                │                                                │
│            │                └──► _fetch_pr_data_from_api(url, config)       │
│            │                            │                                    │
│            │                            ├──► Parallel fetch:                │
│            │                            │    ├─ _fetch_pr_commits_async()   │
│            │                            │    └─ _fetch_pr_file_changes_async │
│            │                            │              │                     │
│            │                            │              │  NEW LOGIC          │
│            │                            │              ▼                     │
│            │                            │    ┌──────────────────────────────┐│
│            │                            │    │ For each file:               ││
│            │                            │    │   1. Check exclude_patterns  ││
│            │                            │    │      → Skip completely       ││
│            │                            │    │   2. Check skip_details_ptn  ││
│            │                            │    │      → Include metadata only ││
│            │                            │    │   3. Otherwise:              ││
│            │                            │    │      → Fetch full patch      ││
│            │                            │    └──────────────────────────────┘│
│            │                            │                                    │
│            │                            └──► Aggregate results              │
│            │                                                                 │
│            └──► Batch results with error isolation                          │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 Data Flow

```
FileChangesFetchConfig
    │
    ├── exclude_patterns: tuple[str, ...]     # Existing: fully exclude these files
    │                                         # e.g., ('*.lock', '*.min.js')
    │
    └── skip_details_patterns: tuple[str, ...] # NEW: skip patch fetching for these
                                               # e.g., ('*.md', '*.txt', 'docs/*')
                                               
                     │
                     ▼
         _fetch_pr_file_changes_async()
                     │
                     ├─ For file matching exclude_patterns:
                     │     → Skip entirely (not in FileChangeData list)
                     │
                     ├─ For file matching skip_details_patterns:
                     │     → Include FileChangeData with patch=None, patch_preview=None
                     │     → Still count additions/deletions from GitHub API response
                     │
                     └─ For other files:
                           → Include FileChangeData with full patch content
```

---

## 3. Data Models Enhancement

### 3.1 FileChangesFetchConfig Modifications

**Location**: `qm_app/services/github_service/models/models.py`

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
        max_commits_per_pr: Max commits to fetch per PR (safety limit)
        max_patch_size_bytes: Max patch size in bytes to include (skip large patches)
        priority_extensions: File extensions to prioritize for LLM summary
        exclude_patterns: Glob patterns for files to completely exclude
        skip_details_patterns: NEW - Glob patterns for files to include metadata only (no patch)
        exclude_authors: Author usernames to exclude (case-insensitive)
        max_llm_tokens_per_item: Token budget for LLM summary generation
    """
    fetch_file_changes: bool = False  # Opt-in to avoid N+1 by default
    include_patch: bool = True
    max_preview_lines: int = 20
    max_files_per_item: int = 50  # Safety limit
    max_commits_per_pr: int = 50  # Safety limit
    max_patch_size_bytes: int = 50000  # Safety limit
    priority_extensions: tuple = ('.py', '.ts', '.tsx', '.js', '.jsx', '.java', '.go')
    exclude_patterns: tuple = (
        '*.lock',
        'package-lock.json',
        'yarn.lock',
        '*.min.js',
        '*.min.css',
        '*.map', 
        '*.txt',
        'docs/*',
        '.xml',
        '.xlsx',
    )
    # NEW: Patterns for files to include but skip detailed patch fetching
    skip_details_patterns: tuple = ('*.md', '*.css', '*.html')  # Default empty - fetch all details
    exclude_authors: tuple = ()
    max_llm_tokens_per_item: int = 2000

    def should_include_file(self, filename: str) -> bool:
        """
        Determine if a file should be included based on exclude patterns.
        Returns False if file matches any exclude_patterns.
        """
        for pattern in self.exclude_patterns:
            if fnmatch.fnmatch(filename, pattern):
                return False
        return True

    def should_skip_file_details(self, filename: str) -> bool:
        """
        NEW METHOD: Determine if file details (patch) should be skipped.
        
        Returns True if file matches any skip_details_patterns.
        Files matching this are still included in results but without patch content.
        
        Args:
            filename: Filename to check (can include path)
            
        Returns:
            True if patch should be skipped, False otherwise
        """
        for pattern in self.skip_details_patterns:
            if fnmatch.fnmatch(filename, pattern):
                return True
        return False
    
    def get_file_inclusion_mode(self, filename: str) -> str:
        """
        NEW METHOD: Get inclusion mode for a file.
        
        Encapsulates the two-tier filtering logic into a single method
        for cleaner control flow in the service.
        
        Args:
            filename: Filename to check
            
        Returns:
            'exclude' - File should be completely excluded
            'metadata_only' - Include file but skip patch content
            'full' - Include file with full patch content
        """
        if not self.should_include_file(filename):
            return 'exclude'
        if self.should_skip_file_details(filename):
            return 'metadata_only'
        return 'full'

    # Existing methods remain unchanged
    def get_file_priority(self, filename: str) -> int:
        """Get priority score for a file (higher = more important for LLM)."""
        ext = '.' + filename.split('.')[-1] if '.' in filename else ''
        if ext in self.priority_extensions:
            return 1000
        if ext in ('.md', '.txt', '.yaml', '.yml', '.json'):
            return 50
        return 10

    def should_include_author(self, author: str) -> bool:
        """Determine if an author should be included based on exclude_authors list."""
        if not author or not self.exclude_authors:
            return True
        author_lower = author.lower()
        return not any(
            excluded.lower() == author_lower
            for excluded in self.exclude_authors
        )
```

### 3.2 FileChangeData Enhancement

**No changes required.** The existing `FileChangeData` already supports `patch=None` and `patch_preview=None` as optional fields.

---

## 4. Service Implementation

### 4.1 Modified Methods

#### 4.1.1 `_fetch_pr_file_changes_async` Enhancement

**Location**: `qm_app/services/github_service/github_pr_service.py`

```python
async def _fetch_pr_file_changes_async(
    self,
    repository,  # PyGithub Repository object
    pr_number: int,
    config: FileChangesFetchConfig
) -> tuple:
    """
    Fetch file changes for a specific PR.
    
    ENHANCED: Supports two-tier filtering via config:
    - Files matching exclude_patterns: completely excluded
    - Files matching skip_details_patterns: included with metadata only (no patch)
    - Other files: included with full patch content

    Args:
        repository: PyGithub Repository object
        pr_number: PR number
        config: File changes configuration

    Returns:
        Tuple of (file_changes_tuple, total_additions, total_deletions)
    """
    full_pr = await asyncio.to_thread(repository.get_pull, pr_number)
    pr_files = await asyncio.to_thread(list, full_pr.get_files())

    file_changes: List[FileChangeData] = []
    total_additions = 0
    total_deletions = 0
    count = 0

    for f in pr_files:
        # Get inclusion mode for this file
        inclusion_mode = config.get_file_inclusion_mode(f.filename)
        
        # Tier 1: Completely exclude matching files
        if inclusion_mode == 'exclude':
            continue

        # Check limit
        if count >= config.max_files_per_item:
            break

        # Tier 2: Include metadata only (skip patch fetching)
        if inclusion_mode == 'metadata_only':
            file_changes.append(FileChangeData(
                filename=f.filename,
                status=f.status,
                additions=f.additions,
                deletions=f.deletions,
                patch=None,  # Skip patch content
                patch_preview=None,  # Skip preview
                previous_filename=getattr(f, 'previous_filename', None)
            ))
        else:
            # Tier 3: Full inclusion with patch
            file_changes.append(FileChangeData.from_github_file(
                f,
                max_preview_lines=config.max_preview_lines
            ))
        
        total_additions += f.additions
        total_deletions += f.deletions
        count += 1

    return tuple(file_changes), total_additions, total_deletions
```

#### 4.1.2 `_fetch_commit_file_changes_async` Enhancement (Parallel Change)

Apply the same logic to commit file changes for consistency:

```python
async def _fetch_commit_file_changes_async(
    self,
    repository,  # PyGithub Repository object
    sha: str,
    config: FileChangesFetchConfig
) -> tuple:
    """
    Fetch file changes for a specific commit.
    
    ENHANCED: Supports two-tier filtering via config.
    """
    try:
        commit = await asyncio.to_thread(repository.get_commit, sha)
        files = commit.files or []

        file_changes: List[FileChangeData] = []
        total_additions = 0
        total_deletions = 0
        count = 0

        for f in files:
            # Get inclusion mode for this file
            inclusion_mode = config.get_file_inclusion_mode(f.filename)
            
            # Tier 1: Completely exclude matching files
            if inclusion_mode == 'exclude':
                continue

            # Check limit
            if count >= config.max_files_per_item:
                break

            # Tier 2: Include metadata only
            if inclusion_mode == 'metadata_only':
                file_changes.append(FileChangeData(
                    filename=f.filename,
                    status=f.status,
                    additions=f.additions,
                    deletions=f.deletions,
                    patch=None,
                    patch_preview=None,
                    previous_filename=getattr(f, 'previous_filename', None)
                ))
            else:
                # Tier 3: Full inclusion with patch
                file_changes.append(FileChangeData.from_github_file(
                    f,
                    max_preview_lines=config.max_preview_lines
                ))
            
            total_additions += f.additions
            total_deletions += f.deletions
            count += 1

        return tuple(file_changes), total_additions, total_deletions
    except Exception as e:
        logger.warning(f"Failed to fetch file changes for commit {sha[:7]}: {e}")
        return (), 0, 0
```

---

## 5. Test Strategy

### 5.1 Test File Location

`qm_app/services/github_service/tests/test_fetch_multiple_prs_exclude_patterns.py`

### 5.2 Test Cases

#### 5.2.1 Model Tests: `FileChangesFetchConfig`

```python
"""
Tests for FileChangesFetchConfig skip_details_patterns functionality.

Run with:
    pytest qm_app/services/github_service/tests/test_fetch_multiple_prs_exclude_patterns.py -v
"""

import pytest
from qm_app.services.github_service.models.models import (
    FileChangesFetchConfig,
    FileChangeData
)


class TestFileChangesFetchConfigSkipDetailsPatterns:
    """Tests for skip_details_patterns configuration."""

    # ========================================================================
    # Happy Path Tests
    # ========================================================================

    def test_default_skip_details_patterns_empty(self):
        """Test default config has empty skip_details_patterns tuple."""
        config = FileChangesFetchConfig()
        assert config.skip_details_patterns == ()

    def test_skip_details_patterns_accepts_tuple(self):
        """Test config accepts skip_details_patterns as tuple."""
        config = FileChangesFetchConfig(
            skip_details_patterns=('*.md', '*.txt', 'docs/*')
        )
        assert config.skip_details_patterns == ('*.md', '*.txt', 'docs/*')

    def test_should_skip_file_details_matches_extension(self):
        """Test should_skip_file_details matches file extension patterns."""
        config = FileChangesFetchConfig(
            skip_details_patterns=('*.md', '*.txt')
        )
        assert config.should_skip_file_details("README.md") is True
        assert config.should_skip_file_details("docs/INSTALL.md") is True
        assert config.should_skip_file_details("notes.txt") is True

    def test_should_skip_file_details_does_not_match_other_extensions(self):
        """Test should_skip_file_details returns False for non-matching files."""
        config = FileChangesFetchConfig(
            skip_details_patterns=('*.md', '*.txt')
        )
        assert config.should_skip_file_details("main.py") is False
        assert config.should_skip_file_details("component.tsx") is False
        assert config.should_skip_file_details("config.yaml") is False

    def test_should_skip_file_details_matches_path_patterns(self):
        """Test should_skip_file_details matches path-based patterns."""
        config = FileChangesFetchConfig(
            skip_details_patterns=('docs/*', 'test/fixtures/*')
        )
        assert config.should_skip_file_details("docs/api.md") is True
        assert config.should_skip_file_details("test/fixtures/sample.json") is True
        assert config.should_skip_file_details("src/docs/internal.py") is False

    def test_get_file_inclusion_mode_returns_full_by_default(self):
        """Test get_file_inclusion_mode returns 'full' for normal files."""
        config = FileChangesFetchConfig()
        assert config.get_file_inclusion_mode("main.py") == 'full'
        assert config.get_file_inclusion_mode("component.tsx") == 'full'

    def test_get_file_inclusion_mode_returns_exclude_for_excluded_files(self):
        """Test get_file_inclusion_mode returns 'exclude' for excluded files."""
        config = FileChangesFetchConfig(
            exclude_patterns=('*.lock', '*.min.js')
        )
        assert config.get_file_inclusion_mode("package-lock.json") == 'exclude'
        assert config.get_file_inclusion_mode("bundle.min.js") == 'exclude'

    def test_get_file_inclusion_mode_returns_metadata_only_for_skip_details(self):
        """Test get_file_inclusion_mode returns 'metadata_only' for skip_details files."""
        config = FileChangesFetchConfig(
            skip_details_patterns=('*.md', '*.txt')
        )
        assert config.get_file_inclusion_mode("README.md") == 'metadata_only'
        assert config.get_file_inclusion_mode("CHANGELOG.md") == 'metadata_only'

    def test_exclude_patterns_take_precedence_over_skip_details(self):
        """Test that exclude_patterns are checked before skip_details_patterns."""
        config = FileChangesFetchConfig(
            exclude_patterns=('*.lock', 'special.md'),
            skip_details_patterns=('*.md',)
        )
        # special.md matches exclude_patterns first
        assert config.get_file_inclusion_mode("special.md") == 'exclude'
        # other .md files match skip_details_patterns
        assert config.get_file_inclusion_mode("README.md") == 'metadata_only'

    # ========================================================================
    # Negative Path Tests
    # ========================================================================

    def test_should_skip_file_details_empty_patterns(self):
        """Test should_skip_file_details returns False when patterns empty."""
        config = FileChangesFetchConfig(skip_details_patterns=())
        assert config.should_skip_file_details("anything.md") is False
        assert config.should_skip_file_details("docs/file.txt") is False

    def test_should_skip_file_details_empty_filename(self):
        """Test should_skip_file_details handles empty filename."""
        config = FileChangesFetchConfig(skip_details_patterns=('*.md',))
        assert config.should_skip_file_details("") is False

    def test_get_file_inclusion_mode_empty_filename(self):
        """Test get_file_inclusion_mode handles empty filename."""
        config = FileChangesFetchConfig(
            exclude_patterns=('*.lock',),
            skip_details_patterns=('*.md',)
        )
        # Empty filename shouldn't match any pattern
        assert config.get_file_inclusion_mode("") == 'full'

    # ========================================================================
    # Edge Cases
    # ========================================================================

    def test_glob_pattern_with_double_asterisk(self):
        """Test glob patterns with ** for recursive matching."""
        config = FileChangesFetchConfig(
            skip_details_patterns=('**/docs/**', '**/test/**/*.json')
        )
        # fnmatch doesn't support ** like pathlib, but we test basic behavior
        assert config.should_skip_file_details("docs/api.md") is False  # fnmatch limitation
        
    def test_case_sensitive_matching(self):
        """Test pattern matching is case-sensitive on Unix-like systems."""
        config = FileChangesFetchConfig(
            skip_details_patterns=('*.MD', '*.TXT')
        )
        # Case-sensitive: README.md won't match *.MD
        assert config.should_skip_file_details("README.md") is False
        assert config.should_skip_file_details("README.MD") is True

    def test_config_immutability(self):
        """Test skip_details_patterns cannot be modified after creation."""
        config = FileChangesFetchConfig(skip_details_patterns=('*.md',))
        with pytest.raises(Exception):  # FrozenInstanceError
            config.skip_details_patterns = ('*.txt',)

    def test_multiple_patterns_first_match_wins(self):
        """Test first matching pattern determines result."""
        config = FileChangesFetchConfig(
            skip_details_patterns=('*.md', 'README.*')
        )
        # README.md matches both, should return True on first match
        assert config.should_skip_file_details("README.md") is True
```

#### 5.2.2 Service Tests: `_fetch_pr_file_changes_async`

```python
class TestFetchPRFileChangesAsyncWithSkipDetails:
    """Integration tests for _fetch_pr_file_changes_async with skip_details_patterns."""

    @pytest.fixture
    def mock_github_client(self):
        """Create mock GitHub client and setup."""
        from unittest.mock import Mock, AsyncMock, patch
        import asyncio
        
        # Create mock PR files
        mock_file_py = Mock()
        mock_file_py.filename = "src/service.py"
        mock_file_py.status = "modified"
        mock_file_py.additions = 50
        mock_file_py.deletions = 10
        mock_file_py.patch = "@@ -1,10 +1,15 @@\n+import logging"

        mock_file_md = Mock()
        mock_file_md.filename = "README.md"
        mock_file_md.status = "modified"
        mock_file_md.additions = 20
        mock_file_md.deletions = 5
        mock_file_md.patch = "@@ -1,5 +1,10 @@\n+# Updated Title"

        mock_file_lock = Mock()
        mock_file_lock.filename = "package-lock.json"
        mock_file_lock.status = "modified"
        mock_file_lock.additions = 1000
        mock_file_lock.deletions = 500
        mock_file_lock.patch = "@@ -1,1000 +1,1500 @@\n..."

        mock_file_tsx = Mock()
        mock_file_tsx.filename = "src/component.tsx"
        mock_file_tsx.status = "added"
        mock_file_tsx.additions = 100
        mock_file_tsx.deletions = 0
        mock_file_tsx.patch = "@@ -0,0 +1,100 @@\n+export const Component = () => {"

        return [mock_file_py, mock_file_md, mock_file_lock, mock_file_tsx]

    # ========================================================================
    # Happy Path Tests
    # ========================================================================

    @pytest.mark.asyncio
    async def test_skip_details_includes_file_without_patch(self, mock_github_client):
        """Test skip_details_patterns includes file but with patch=None."""
        from unittest.mock import Mock, patch
        import asyncio
        
        config = FileChangesFetchConfig(
            fetch_file_changes=True,
            exclude_patterns=('*.lock',),
            skip_details_patterns=('*.md',)
        )

        # Setup mock repository and PR
        mock_repository = Mock()
        mock_pr = Mock()
        mock_pr.get_files.return_value = mock_github_client

        with patch.object(asyncio, 'to_thread', side_effect=[mock_pr, mock_github_client]):
            service = GitHubPRService()
            service._semaphore = asyncio.Semaphore(5)
            
            # This would need proper async mocking
            # Simplified for design document
            pass

    @pytest.mark.asyncio
    async def test_full_integration_with_fetch_multiple_prs(self):
        """Test fetch_multiple_prs_async respects skip_details_patterns."""
        # Full integration test with mocked GitHub client
        config = FileChangesFetchConfig(
            fetch_file_changes=True,
            exclude_patterns=('*.lock',),
            skip_details_patterns=('*.md', 'docs/*')
        )

        # Expected behavior:
        # - package-lock.json: excluded completely
        # - README.md, docs/*.md: included with patch=None
        # - *.py, *.tsx: included with full patch
        pass

    # ========================================================================
    # Negative Path Tests
    # ========================================================================

    @pytest.mark.asyncio
    async def test_handles_github_api_error_gracefully(self):
        """Test service handles GitHub API errors with graceful degradation."""
        # When get_files() fails, return empty results
        pass

    @pytest.mark.asyncio
    async def test_respects_max_files_limit_with_skip_details(self):
        """Test max_files_per_item is respected when some files have skip_details."""
        config = FileChangesFetchConfig(
            fetch_file_changes=True,
            max_files_per_item=2,
            skip_details_patterns=('*.md',)
        )
        # With 4 files (py, md, lock, tsx), should only process 2
        pass

    # ========================================================================
    # Edge Cases
    # ========================================================================

    @pytest.mark.asyncio
    async def test_all_files_match_skip_details_pattern(self):
        """Test when all files match skip_details_patterns."""
        config = FileChangesFetchConfig(
            fetch_file_changes=True,
            skip_details_patterns=('*',)  # Match everything
        )
        # All files should be included with metadata only
        pass

    @pytest.mark.asyncio
    async def test_empty_pr_files_list(self):
        """Test handling of PR with no files."""
        config = FileChangesFetchConfig(
            fetch_file_changes=True,
            skip_details_patterns=('*.md',)
        )
        # Should return empty tuple, 0, 0
        pass

    @pytest.mark.asyncio
    async def test_none_filename_in_file_list(self):
        """Test handling of file with None filename attribute."""
        # Should skip file gracefully without error
        pass
```

#### 5.2.3 End-to-End Integration Test

```python
class TestFetchMultiplePRsExcludePatternsIntegration:
    """End-to-end integration tests (requires mocked GitHub API)."""

    @pytest.mark.asyncio
    async def test_fetch_multiple_prs_with_mixed_patterns(self):
        """Test complete flow with various file types."""
        from unittest.mock import AsyncMock, patch
        
        pr_urls = [
            "https://github.com/owner/repo/pull/123",
            "https://github.com/owner/repo/pull/124"
        ]
        
        config = FileChangesFetchConfig(
            fetch_file_changes=True,
            exclude_patterns=('*.lock', '*.min.js'),
            skip_details_patterns=('*.md', '*.txt', 'docs/*')
        )

        # Expected results:
        # PR 123 files: main.py (full), README.md (metadata only), package-lock.json (excluded)
        # PR 124 files: api.py (full), docs/api.md (metadata only), styles.min.css (excluded)
        pass

    @pytest.mark.asyncio
    async def test_batch_processing_respects_config(self):
        """Test that batch processing correctly applies config to all PRs."""
        # Verify config is passed through the entire call chain
        pass

    @pytest.mark.asyncio
    async def test_caching_works_with_skip_details_config(self):
        """Test that cached results include skip_details information."""
        # Cached PR data should preserve metadata-only files correctly
        pass
```

### 5.3 Test Verification Matrix

| Test Case | Happy Path | Negative Path | Edge Case | Verified By |
|:----------|:-----------|:--------------|:----------|:------------|
| Default empty skip_details_patterns | ✅ | | | Unit test |
| Pattern matching for extensions | ✅ | | | Unit test |
| Pattern matching for paths | ✅ | | | Unit test |
| Exclude takes precedence | ✅ | | | Unit test |
| Empty patterns list | | ✅ | | Unit test |
| Empty filename | | ✅ | | Unit test |
| Case sensitivity | | | ✅ | Unit test |
| Config immutability | | ✅ | | Unit test |
| File included without patch | ✅ | | | Integration test |
| Max files limit respected | | ✅ | | Integration test |
| GitHub API error handling | | ✅ | | Integration test |
| All files match skip pattern | | | ✅ | Integration test |
| Empty PR files list | | | ✅ | Integration test |
| End-to-end with multiple PRs | ✅ | | | E2E test |
| Cache preservation | ✅ | | | E2E test |

---

## 6. Implementation Order

### Phase 1: Model Enhancement
1. Add `skip_details_patterns` field to `FileChangesFetchConfig`
2. Implement `should_skip_file_details()` method
3. Implement `get_file_inclusion_mode()` method
4. Write unit tests for model changes

### Phase 2: Service Enhancement
1. Modify `_fetch_pr_file_changes_async` to use `get_file_inclusion_mode()`
2. Modify `_fetch_commit_file_changes_async` for consistency
3. Write integration tests

### Phase 3: Verification
1. Run full test suite
2. Manual testing with debug script
3. Performance benchmarking (optional)

---

## 7. Verification Plan

### 7.1 Manual Verification

Create a debug script at `qm_app/services/github_service/tests/debug_skip_details_patterns.py`:

```python
"""
Debug script to verify skip_details_patterns functionality.

Usage:
    source .venv/bin/activate
    python qm_app/services/github_service/tests/debug_skip_details_patterns.py
"""
import asyncio
import os
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[4]))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')

import django
django.setup()

from qm_app.services.github_service.github_pr_service import GitHubPRService
from qm_app.services.github_service.models.models import FileChangesFetchConfig


async def main():
    service = GitHubPRService()
    
    # Test with skip_details_patterns for markdown files
    config = FileChangesFetchConfig(
        fetch_file_changes=True,
        skip_details_patterns=('*.md', '*.txt', 'docs/*')
    )
    
    pr_urls = [
        "https://github.com/mstr-kiai/web-dossier/pull/21499"  # Example PR
    ]
    
    print(f"Fetching {len(pr_urls)} PRs with skip_details_patterns: {config.skip_details_patterns}")
    
    results = await service.fetch_multiple_prs_async(
        pr_urls=pr_urls,
        cache_enabled=False,
        file_changes_config=config
    )
    
    for pr_data in results:
        if pr_data.success and pr_data.file_details:
            print(f"\nPR: {pr_data.pr_title}")
            print(f"Total files: {len(pr_data.file_details)}")
            
            for file in pr_data.file_details:
                has_patch = file.patch is not None
                status = "FULL" if has_patch else "METADATA ONLY"
                print(f"  [{status}] {file.filename} (+{file.additions}/-{file.deletions})")


if __name__ == "__main__":
    asyncio.run(main())
```

### 7.2 Automated Verification

```bash
# Run unit tests
source .venv/bin/activate
pytest qm_app/services/github_service/tests/test_fetch_multiple_prs_exclude_patterns.py -v

# Run with coverage
pytest qm_app/services/github_service/tests/test_fetch_multiple_prs_exclude_patterns.py \
    --cov=qm_app/services/github_service/models/models \
    --cov=qm_app/services/github_service/github_pr_service \
    --cov-report=term-missing
```

---

## 8. Resilience & Error Handling

### 8.1 Existing Patterns Reused

- **Circuit Breaker**: Uses existing `@async_circuit_breaker(external_api_breaker)` decorator
- **Retry Logic**: Uses existing `@api_retry` decorator from `qm_app/utils/retry.py`
- **Graceful Degradation**: Uses existing `_extract_or_log_error()` pattern

### 8.2 New Error Scenarios

| Scenario | Handling |
|:---------|:---------|
| Invalid glob pattern | Python `fnmatch` silently treats as literal string |
| None filename | Skip file, log debug message |
| Pattern causes regex error | fnmatch handles internally, no action needed |

---

## 9. Performance Considerations

### 9.1 Expected Improvements

| Scenario | Before | After | Improvement |
|:---------|:-------|:------|:------------|
| PR with 50 files, 30 markdown | ~50 patch fetches | ~20 patch fetches | 40% reduction |
| PR with large docs folder | Full patch data | Metadata only | Significant memory savings |
| Token usage for LLM | High (all patches) | Lower (code patches only) | Token cost reduction |

### 9.2 No Additional API Calls

The implementation does **not** require additional GitHub API calls. The patch content is already included in the `get_files()` response; we're simply choosing not to store it.

---

## 10. Stub Implementation

### 10.1 Model Stub

```python
# qm_app/services/github_service/models/models.py

@dataclass(frozen=True)
class FileChangesFetchConfig:
    # ... existing fields ...
    skip_details_patterns: tuple = ()  # NEW
    
    def should_skip_file_details(self, filename: str) -> bool:
        """NEW: Determine if file details (patch) should be skipped."""
        raise NotImplementedError("To be implemented")
    
    def get_file_inclusion_mode(self, filename: str) -> str:
        """NEW: Get inclusion mode for a file."""
        raise NotImplementedError("To be implemented")
```

### 10.2 Service Stub

```python
# qm_app/services/github_service/github_pr_service.py

async def _fetch_pr_file_changes_async(
    self,
    repository,
    pr_number: int,
    config: FileChangesFetchConfig
) -> tuple:
    """ENHANCED: Supports two-tier filtering via config."""
    # TODO: Implement get_file_inclusion_mode logic
    raise NotImplementedError("To be implemented")
```

---

## 11. Acceptance Criteria

### 11.1 Functional Criteria

- [ ] `FileChangesFetchConfig` accepts `skip_details_patterns` tuple
- [ ] `should_skip_file_details()` correctly matches glob patterns
- [ ] `get_file_inclusion_mode()` returns correct mode for each file type
- [ ] `_fetch_pr_file_changes_async` includes metadata-only files without patch
- [ ] `fetch_multiple_prs_async` respects skip_details_patterns configuration
- [ ] Existing `exclude_patterns` behavior unchanged
- [ ] Config is immutable (frozen dataclass)

### 11.2 Non-Functional Criteria

- [ ] Unit test coverage ≥ 90%
- [ ] No performance regression in existing functionality
- [ ] Debug script runs successfully with real GitHub API
- [ ] All existing tests pass

---

## 12. Appendix
- highlights below in qm_app/services/github_service/README.md
### A. Glob Pattern Reference

| Pattern | Matches | Does Not Match |
|:--------|:--------|:---------------|
| `*.md` | README.md, CHANGELOG.md | src/readme.md (path) |
| `docs/*` | docs/api.md, docs/install.txt | docs/v2/api.md |
| `**/docs/*` | (fnmatch limitation) | Use alternative |
| `*.min.*` | bundle.min.js, styles.min.css | bundle.js |

### B. Example Configuration

```python
# For a typical web project, skip docs but keep code patches
config = FileChangesFetchConfig(
    fetch_file_changes=True,
    exclude_patterns=(
        '*.lock',
        'package-lock.json',
        'yarn.lock',
        '*.min.js',
        '*.min.css',
        '*.map',
        '*.png',
        '*.jpg',
        '*.svg'
    ),
    skip_details_patterns=(
        '*.md',
        '*.txt',
        'docs/*',
        'LICENSE*',
        'CHANGELOG*'
    )
)
```
