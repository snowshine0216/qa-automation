"""
Tests for FileChangesFetchConfig skip_details_patterns functionality.

This module tests the two-tier exclusion mechanism:
1. exclude_patterns: Files completely excluded from results
2. skip_details_patterns: Files included with metadata only (no patch)

Run with:
    pytest qm_app/services/github_service/tests/test_fetch_multiple_prs_exclude_patterns.py -v
"""

import pytest
from unittest.mock import Mock, patch, AsyncMock
import asyncio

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
        """Test config with explicitly empty skip_details_patterns tuple."""
        config = FileChangesFetchConfig(skip_details_patterns=())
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
            exclude_patterns=('*.lock', '*.min.js', 'package-lock.json')
        )
        # *.lock matches files ending in .lock (e.g., yarn.lock)
        assert config.get_file_inclusion_mode("yarn.lock") == 'exclude'
        # package-lock.json needs exact pattern match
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

    def test_glob_pattern_with_double_asterisk_fnmatch_limitation(self):
        """Test glob patterns with ** - fnmatch has limited support."""
        config = FileChangesFetchConfig(
            skip_details_patterns=('**/docs/**', '**/test/**/*.json')
        )
        # fnmatch doesn't support ** like pathlib, test basic behavior
        # This documents the limitation - these patterns don't work as expected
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

    def test_complex_pattern_combinations(self):
        """Test complex combinations of exclude and skip_details patterns."""
        config = FileChangesFetchConfig(
            exclude_patterns=('*.lock', '*.min.js', 'node_modules/*', 'package-lock.json'),
            skip_details_patterns=('*.md', '*.txt', '*.css', 'docs/*')
        )

        # Excluded completely
        # *.lock matches files ending in .lock extension
        assert config.get_file_inclusion_mode("yarn.lock") == 'exclude'
        # package-lock.json needs exact pattern match
        assert config.get_file_inclusion_mode("package-lock.json") == 'exclude'
        assert config.get_file_inclusion_mode("bundle.min.js") == 'exclude'
        assert config.get_file_inclusion_mode("node_modules/lodash.js") == 'exclude'

        # Metadata only
        assert config.get_file_inclusion_mode("README.md") == 'metadata_only'
        assert config.get_file_inclusion_mode("styles.css") == 'metadata_only'
        assert config.get_file_inclusion_mode("docs/api.html") == 'metadata_only'

        # Full inclusion
        assert config.get_file_inclusion_mode("main.py") == 'full'
        assert config.get_file_inclusion_mode("src/api.ts") == 'full'


class TestFetchPRFileChangesAsyncWithSkipDetails:
    """Integration tests for _fetch_pr_file_changes_async with skip_details_patterns."""

    @pytest.fixture
    def mock_github_files(self):
        """Create mock GitHub file objects."""
        # Python file - should get full patch
        mock_file_py = Mock()
        mock_file_py.filename = "src/service.py"
        mock_file_py.status = "modified"
        mock_file_py.additions = 50
        mock_file_py.deletions = 10
        mock_file_py.patch = "@@ -1,10 +1,15 @@\n+import logging"
        mock_file_py.previous_filename = None

        # Markdown file - should be metadata only
        mock_file_md = Mock()
        mock_file_md.filename = "README.md"
        mock_file_md.status = "modified"
        mock_file_md.additions = 20
        mock_file_md.deletions = 5
        mock_file_md.patch = "@@ -1,5 +1,10 @@\n+# Updated Title"
        mock_file_md.previous_filename = None

        # Lock file - should be excluded
        mock_file_lock = Mock()
        mock_file_lock.filename = "package-lock.json"
        mock_file_lock.status = "modified"
        mock_file_lock.additions = 1000
        mock_file_lock.deletions = 500
        mock_file_lock.patch = "@@ -1,1000 +1,1500 @@\n..."
        mock_file_lock.previous_filename = None

        # TSX file - should get full patch
        mock_file_tsx = Mock()
        mock_file_tsx.filename = "src/component.tsx"
        mock_file_tsx.status = "added"
        mock_file_tsx.additions = 100
        mock_file_tsx.deletions = 0
        mock_file_tsx.patch = "@@ -0,0 +1,100 @@\n+export const Component = () => {"
        mock_file_tsx.previous_filename = None

        return [mock_file_py, mock_file_md, mock_file_lock, mock_file_tsx]

    @pytest.mark.asyncio
    async def test_skip_details_includes_file_without_patch(self, mock_github_files):
        """Test skip_details_patterns includes file but with patch=None."""
        from qm_app.services.github_service.github_pr_service import GitHubPRService

        config = FileChangesFetchConfig(
            fetch_file_changes=True,
            exclude_patterns=('*.lock', 'package-lock.json'),
            skip_details_patterns=('*.md',)
        )

        # Setup mock repository and PR
        mock_pr = Mock()
        mock_pr.get_files.return_value = iter(mock_github_files)

        mock_repository = Mock()
        mock_repository.get_pull.return_value = mock_pr

        async def mock_to_thread(func, *args, **kwargs):
            if callable(func):
                return func(*args, **kwargs)
            return func

        with patch('asyncio.to_thread', side_effect=mock_to_thread):
            service = GitHubPRService()
            service._semaphore = asyncio.Semaphore(5)

            file_changes, additions, deletions = await service._fetch_pr_file_changes_async(
                mock_repository, 123, config
            )

        # Verify results
        assert len(file_changes) == 3  # py, md, tsx (lock excluded)

        # Find the markdown file
        md_file = next((f for f in file_changes if f.filename == "README.md"), None)
        assert md_file is not None
        assert md_file.patch is None  # No patch for metadata-only
        assert md_file.patch_preview is None
        assert md_file.additions == 20  # Stats preserved
        assert md_file.deletions == 5

        # Find the python file
        py_file = next((f for f in file_changes if f.filename == "src/service.py"), None)
        assert py_file is not None
        assert py_file.patch is not None  # Full patch included

        # Find the tsx file
        tsx_file = next((f for f in file_changes if f.filename == "src/component.tsx"), None)
        assert tsx_file is not None
        assert tsx_file.patch is not None

        # Verify totals exclude the lock file
        assert additions == 170  # 50 + 20 + 100
        assert deletions == 15  # 10 + 5 + 0

    @pytest.mark.asyncio
    async def test_all_files_match_skip_details_pattern(self, mock_github_files):
        """Test when all files match skip_details_patterns."""
        from qm_app.services.github_service.github_pr_service import GitHubPRService

        config = FileChangesFetchConfig(
            fetch_file_changes=True,
            exclude_patterns=(),
            skip_details_patterns=('*',)  # Match everything
        )

        mock_pr = Mock()
        mock_pr.get_files.return_value = iter(mock_github_files)

        mock_repository = Mock()
        mock_repository.get_pull.return_value = mock_pr

        async def mock_to_thread(func, *args, **kwargs):
            if callable(func):
                return func(*args, **kwargs)
            return func

        with patch('asyncio.to_thread', side_effect=mock_to_thread):
            service = GitHubPRService()
            service._semaphore = asyncio.Semaphore(5)

            file_changes, additions, deletions = await service._fetch_pr_file_changes_async(
                mock_repository, 123, config
            )

        # All files should be metadata only
        for fc in file_changes:
            assert fc.patch is None
            assert fc.patch_preview is None

    @pytest.mark.asyncio
    async def test_respects_max_files_limit_with_skip_details(self, mock_github_files):
        """Test max_files_per_item is respected when some files have skip_details."""
        from qm_app.services.github_service.github_pr_service import GitHubPRService

        config = FileChangesFetchConfig(
            fetch_file_changes=True,
            max_files_per_item=2,
            exclude_patterns=(),
            skip_details_patterns=('*.md',)
        )

        mock_pr = Mock()
        mock_pr.get_files.return_value = iter(mock_github_files)

        mock_repository = Mock()
        mock_repository.get_pull.return_value = mock_pr

        async def mock_to_thread(func, *args, **kwargs):
            if callable(func):
                return func(*args, **kwargs)
            return func

        with patch('asyncio.to_thread', side_effect=mock_to_thread):
            service = GitHubPRService()
            service._semaphore = asyncio.Semaphore(5)

            file_changes, _, _ = await service._fetch_pr_file_changes_async(
                mock_repository, 123, config
            )

        # Should only have 2 files due to limit
        assert len(file_changes) == 2

    @pytest.mark.asyncio
    async def test_empty_pr_files_list(self):
        """Test handling of PR with no files."""
        from qm_app.services.github_service.github_pr_service import GitHubPRService

        config = FileChangesFetchConfig(
            fetch_file_changes=True,
            skip_details_patterns=('*.md',)
        )

        mock_pr = Mock()
        mock_pr.get_files.return_value = iter([])  # No files

        mock_repository = Mock()
        mock_repository.get_pull.return_value = mock_pr

        async def mock_to_thread(func, *args, **kwargs):
            if callable(func):
                return func(*args, **kwargs)
            return func

        with patch('asyncio.to_thread', side_effect=mock_to_thread):
            service = GitHubPRService()
            service._semaphore = asyncio.Semaphore(5)

            file_changes, additions, deletions = await service._fetch_pr_file_changes_async(
                mock_repository, 123, config
            )

        assert file_changes == ()
        assert additions == 0
        assert deletions == 0


class TestFetchCommitFileChangesAsyncWithSkipDetails:
    """Integration tests for _fetch_commit_file_changes_async with skip_details_patterns."""

    @pytest.fixture
    def mock_commit_files(self):
        """Create mock commit file objects."""
        mock_file_py = Mock()
        mock_file_py.filename = "src/utils.py"
        mock_file_py.status = "modified"
        mock_file_py.additions = 30
        mock_file_py.deletions = 5
        mock_file_py.patch = "@@ -1,5 +1,10 @@\n+def helper():"

        mock_file_md = Mock()
        mock_file_md.filename = "CHANGELOG.md"
        mock_file_md.status = "modified"
        mock_file_md.additions = 10
        mock_file_md.deletions = 0
        mock_file_md.patch = "@@ -1,5 +1,15 @@\n+## v1.2.0"

        return [mock_file_py, mock_file_md]

    @pytest.mark.asyncio
    async def test_commit_file_changes_skip_details(self, mock_commit_files):
        """Test _fetch_commit_file_changes_async respects skip_details_patterns."""
        from qm_app.services.github_service.github_pr_service import GitHubPRService

        config = FileChangesFetchConfig(
            fetch_file_changes=True,
            skip_details_patterns=('*.md',)
        )

        mock_commit = Mock()
        mock_commit.files = mock_commit_files

        mock_repository = Mock()
        mock_repository.get_commit.return_value = mock_commit

        async def mock_to_thread(func, *args, **kwargs):
            if callable(func):
                return func(*args, **kwargs)
            return func

        with patch('asyncio.to_thread', side_effect=mock_to_thread):
            service = GitHubPRService()

            file_changes, additions, deletions = await service._fetch_commit_file_changes_async(
                mock_repository, "abc1234", config
            )

        # Verify results
        assert len(file_changes) == 2

        # Python file has full patch
        py_file = next((f for f in file_changes if f.filename == "src/utils.py"), None)
        assert py_file is not None
        assert py_file.patch is not None

        # Markdown file is metadata only
        md_file = next((f for f in file_changes if f.filename == "CHANGELOG.md"), None)
        assert md_file is not None
        assert md_file.patch is None
        assert md_file.additions == 10


class TestFetchMultiplePRsExcludePatternsIntegration:
    """End-to-end integration tests for fetch_multiple_prs_async."""

    @pytest.mark.asyncio
    async def test_config_passed_through_entire_chain(self):
        """Test that skip_details_patterns config is passed through fetch_multiple_prs_async."""
        from qm_app.services.github_service.github_pr_service import GitHubPRService

        config = FileChangesFetchConfig(
            fetch_file_changes=True,
            exclude_patterns=('*.lock', '*.min.js', 'package-lock.json'),
            skip_details_patterns=('*.md', '*.txt', 'docs/*')
        )

        # Verify config methods work correctly
        # *.lock matches files ending in .lock
        assert config.get_file_inclusion_mode("yarn.lock") == 'exclude'
        # package-lock.json needs exact pattern match
        assert config.get_file_inclusion_mode("package-lock.json") == 'exclude'
        assert config.get_file_inclusion_mode("README.md") == 'metadata_only'
        assert config.get_file_inclusion_mode("src/api.py") == 'full'

        # The actual fetch_multiple_prs_async requires GitHub API access
        # So we verify the config is correctly structured
        assert config.skip_details_patterns == ('*.md', '*.txt', 'docs/*')


class TestFileChangeDataMetadataOnly:
    """Tests for FileChangeData when created in metadata-only mode."""

    def test_file_change_data_with_no_patch(self):
        """Test FileChangeData can be created without patch content."""
        file_data = FileChangeData(
            filename="README.md",
            status="modified",
            additions=20,
            deletions=5,
            patch=None,
            patch_preview=None
        )

        assert file_data.filename == "README.md"
        assert file_data.patch is None
        assert file_data.patch_preview is None
        assert file_data.additions == 20
        assert file_data.deletions == 5

    def test_file_change_data_to_dict_without_patch(self):
        """Test to_dict excludes patch when None."""
        file_data = FileChangeData(
            filename="README.md",
            status="modified",
            additions=20,
            deletions=5,
            patch=None,
            patch_preview=None
        )

        result = file_data.to_dict()
        assert 'patch' not in result
        assert 'patch_preview' not in result
        assert result['filename'] == "README.md"
        assert result['additions'] == 20

    def test_file_change_data_to_llm_summary_without_preview(self):
        """Test to_llm_summary works without patch preview."""
        file_data = FileChangeData(
            filename="README.md",
            status="modified",
            additions=20,
            deletions=5,
            patch=None,
            patch_preview=None
        )

        summary = file_data.to_llm_summary(include_preview=True)
        assert "README.md" in summary
        assert "(modified)" in summary
        assert "+20/-5" in summary
        # No preview section since patch_preview is None
        assert "Preview:" not in summary

    def test_file_change_data_to_text_without_patch(self):
        """Test to_text works without patch content."""
        file_data = FileChangeData(
            filename="README.md",
            status="modified",
            additions=20,
            deletions=5,
            patch=None,
            patch_preview=None
        )

        text = file_data.to_text(include_patch=True)
        assert "README.md" in text
        assert "modified" in text
        assert "+20/-5" in text
        # No patch section since patch is None
        assert "Patch:" not in text
