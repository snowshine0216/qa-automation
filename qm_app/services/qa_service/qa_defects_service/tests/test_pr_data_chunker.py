"""
Unit Tests for PR Data Chunker.

Tests for the PRDataChunker utility including oversized line handling.
"""

import pytest
from unittest.mock import MagicMock

from qm_app.services.github_service.utils.pr_data_chunker import (
    PRDataChunker,
    ChunkingConfig,
    OversizedLineStrategy,
    get_pr_data_chunker,
)
from qm_app.services.github_service.models.models import (
    GitHubPRData,
    FileChangeData,
    CommitActivityData,
)


class TestChunkingConfig:
    """Tests for ChunkingConfig."""

    def test_default_values(self):
        """Test default configuration values."""
        config = ChunkingConfig()
        assert config.max_chunk_tokens == 8000
        assert config.overlap_tokens == 200
        assert config.include_header_in_each_chunk is True
        assert config.oversized_line_strategy == OversizedLineStrategy.TRUNCATE
        assert config.oversized_line_context_chars == 500

    def test_custom_values(self):
        """Test custom configuration values."""
        config = ChunkingConfig(
            max_chunk_tokens=4000,
            overlap_tokens=100,
            include_header_in_each_chunk=False,
            oversized_line_strategy=OversizedLineStrategy.PLACEHOLDER,
            oversized_line_context_chars=200,
        )
        assert config.max_chunk_tokens == 4000
        assert config.overlap_tokens == 100
        assert config.include_header_in_each_chunk is False
        assert config.oversized_line_strategy == OversizedLineStrategy.PLACEHOLDER
        assert config.oversized_line_context_chars == 200


class TestPRDataChunker:
    """Tests for PRDataChunker."""

    @pytest.fixture
    def mock_llm_service(self):
        """Mock LLMService for testing."""
        mock = MagicMock()
        # Simple token count: 1 token per 4 characters
        mock.count_tokens.side_effect = lambda text: len(text) // 4
        return mock

    @pytest.fixture
    def chunker(self, mock_llm_service):
        """Create chunker with mock LLM service."""
        config = ChunkingConfig(max_chunk_tokens=100)  # Small limit for testing
        return PRDataChunker(config=config, llm_service=mock_llm_service)

    def test_small_pr_single_chunk(self, chunker):
        """Test that small PRs return single chunk."""
        pr_data = GitHubPRData(
            success=True,
            pr_url="https://github.com/org/repo/pull/1",
            pr_title="Small fix",
            pr_body="Fix bug",
            file_count=1,
        )

        chunks, total_tokens = chunker.chunk(pr_data)

        assert len(chunks) == 1
        assert total_tokens > 0

    def test_large_pr_multiple_chunks(self, chunker, mock_llm_service):
        """Test that large PRs are chunked."""
        # Create large raw data
        large_patch = "+" * 1000  # Large patch content
        pr_data = GitHubPRData(
            success=True,
            pr_url="https://github.com/org/repo/pull/1",
            pr_title="Large PR",
            pr_body="A" * 500,  # Large body
            file_count=3,
            file_details=[
                FileChangeData(
                    filename=f"src/file{i}.py",
                    status="modified",
                    additions=100,
                    patch=large_patch,
                )
                for i in range(3)
            ],
        )

        chunks, total_tokens = chunker.chunk(pr_data)

        assert len(chunks) > 1
        assert total_tokens > chunker.config.max_chunk_tokens

    def test_chunk_token_limit_respected(self, mock_llm_service):
        """Test that chunks respect token limit."""
        config = ChunkingConfig(max_chunk_tokens=500)
        chunker = PRDataChunker(config=config, llm_service=mock_llm_service)

        pr_data = GitHubPRData(
            success=True,
            pr_url="https://github.com/org/repo/pull/1",
            pr_title="PR",
            pr_body="Body",
            file_details=[
                FileChangeData(
                    filename=f"src/file{i}.py",
                    status="modified",
                    patch="x" * 200,
                )
                for i in range(10)
            ],
        )

        chunks, _ = chunker.chunk(pr_data)

        for chunk in chunks:
            chunk_tokens = mock_llm_service.count_tokens(chunk)
            # Allow some margin for headers
            assert chunk_tokens <= config.max_chunk_tokens + 50


class TestOversizedLineHandling:
    """
    Tests for oversized line handling (minified JS/CSS).

    CRITICAL: These tests verify the fix for the MODERATE severity
    risk identified in the review.
    """

    @pytest.fixture
    def mock_llm_service(self):
        """Mock LLMService for testing."""
        mock = MagicMock()
        mock.count_tokens.side_effect = lambda text: len(text) // 4
        return mock

    def test_oversized_line_truncate_strategy(self, mock_llm_service):
        """Test TRUNCATE strategy for oversized lines."""
        config = ChunkingConfig(
            max_chunk_tokens=100,
            oversized_line_strategy=OversizedLineStrategy.TRUNCATE,
            oversized_line_context_chars=50,
        )
        chunker = PRDataChunker(config=config, llm_service=mock_llm_service)

        # Create file with oversized line (simulating minified JS)
        minified_line = "a" * 2000  # Way over 100 token limit
        pr_data = GitHubPRData(
            success=True,
            pr_url="https://github.com/org/repo/pull/1",
            pr_title="PR with minified JS",
            pr_body="Contains minified code",
            file_details=[
                FileChangeData(
                    filename="dist/bundle.min.js",
                    status="modified",
                    patch=f"+{minified_line}",
                ),
            ],
        )

        chunks, _ = chunker.chunk(pr_data)

        # Should contain truncation marker
        all_content = "\n".join(chunks)
        assert "truncated" in all_content.lower() or "..." in all_content

    def test_oversized_line_placeholder_strategy(self, mock_llm_service):
        """Test PLACEHOLDER strategy for oversized lines."""
        config = ChunkingConfig(
            max_chunk_tokens=100,
            oversized_line_strategy=OversizedLineStrategy.PLACEHOLDER,
        )
        chunker = PRDataChunker(config=config, llm_service=mock_llm_service)

        minified_line = "x" * 2000
        pr_data = GitHubPRData(
            success=True,
            pr_url="https://github.com/org/repo/pull/1",
            pr_title="PR",
            file_details=[
                FileChangeData(
                    filename="dist/app.min.css",
                    status="modified",
                    patch=f"+{minified_line}",
                ),
            ],
        )

        chunks, _ = chunker.chunk(pr_data)

        # Should contain placeholder
        all_content = "\n".join(chunks)
        assert "Content too long" in all_content
        assert "tokens" in all_content

    def test_oversized_line_force_split_strategy(self, mock_llm_service):
        """Test FORCE_SPLIT strategy for oversized lines."""
        # Use a larger limit so header fits, but minified line still exceeds it
        config = ChunkingConfig(
            max_chunk_tokens=300,
            oversized_line_strategy=OversizedLineStrategy.FORCE_SPLIT,
        )
        chunker = PRDataChunker(config=config, llm_service=mock_llm_service)

        minified_line = "y" * 4000  # 4000 chars = ~1000 tokens, well over limit
        pr_data = GitHubPRData(
            success=True,
            pr_url="https://github.com/org/repo/pull/1",
            pr_title="PR",
            file_details=[
                FileChangeData(
                    filename="dist/vendor.min.js",
                    status="modified",
                    patch=f"+{minified_line}",
                ),
            ],
        )

        chunks, _ = chunker.chunk(pr_data)

        # Force split should create multiple chunks with part markers
        all_content = "\n".join(chunks)
        assert "part" in all_content.lower() or "oversized" in all_content.lower()

    def test_normal_lines_not_affected(self, mock_llm_service):
        """Test that normal-sized lines are not modified."""
        config = ChunkingConfig(
            max_chunk_tokens=500,
            oversized_line_strategy=OversizedLineStrategy.PLACEHOLDER,
        )
        chunker = PRDataChunker(config=config, llm_service=mock_llm_service)

        normal_patch = "@@ -1,5 +1,7 @@\n+import logging\n+from typing import List"
        pr_data = GitHubPRData(
            success=True,
            pr_url="https://github.com/org/repo/pull/1",
            pr_title="Normal PR",
            file_details=[
                FileChangeData(
                    filename="src/api.py",
                    status="modified",
                    patch=normal_patch,
                ),
            ],
        )

        chunks, _ = chunker.chunk(pr_data)

        all_content = "\n".join(chunks)
        # Should NOT contain placeholder for normal content
        assert "Content too long" not in all_content
        # Original content should be present
        assert "import logging" in all_content


class TestGetPRDataChunker:
    """Tests for singleton factory."""

    def test_returns_default_instance(self):
        """Test that factory returns consistent instance."""
        chunker1 = get_pr_data_chunker()
        chunker2 = get_pr_data_chunker()
        assert chunker1 is not None
        assert chunker2 is not None

    def test_returns_custom_instance_with_config(self):
        """Test that factory returns new instance with custom config."""
        config = ChunkingConfig(
            max_chunk_tokens=4000,
            oversized_line_strategy=OversizedLineStrategy.FORCE_SPLIT,
        )
        chunker = get_pr_data_chunker(config=config)
        assert chunker.config.max_chunk_tokens == 4000
        assert chunker.config.oversized_line_strategy == OversizedLineStrategy.FORCE_SPLIT


class TestGitHubPRDataToText:
    """Tests for enhanced GitHubPRData.to_text() method."""

    @pytest.fixture
    def sample_pr_data(self) -> GitHubPRData:
        """Create sample PR data for testing."""
        return GitHubPRData(
            success=True,
            pr_url="https://github.com/org/repo/pull/123",
            pr_title="Add new feature",
            pr_body="This PR adds a new feature for...",
            author="developer",
            state="open",
            additions=100,
            deletions=20,
            file_count=5,
            file_details=[
                FileChangeData(
                    filename="src/feature.py",
                    status="added",
                    additions=80,
                    patch="@@ -0,0 +1,80 @@\n+# New feature\n...",
                ),
            ],
            commits=[
                CommitActivityData(
                    sha="abc1234",
                    message="Initial implementation",
                    date="2026-01-24T10:00:00Z",
                    repo="org/repo",
                    files_changed=3,
                ),
            ],
        )

    def test_to_text_full(self, sample_pr_data):
        """Test full text conversion."""
        text = sample_pr_data.to_text()
        assert "# Pull Request: Add new feature" in text
        assert "https://github.com/org/repo/pull/123" in text
        assert "developer" in text
        assert "## Description" in text
        assert "## File Changes" in text
        assert "## Commits" in text

    def test_to_text_no_patches(self, sample_pr_data):
        """Test text conversion without patches."""
        text = sample_pr_data.to_text(include_patches=False)
        assert "src/feature.py" in text
        assert "@@" not in text  # No patch content

    def test_to_text_no_commits(self, sample_pr_data):
        """Test text conversion without commits."""
        text = sample_pr_data.to_text(include_commits=False)
        assert "## Commits" not in text

    def test_to_summary_text(self, sample_pr_data):
        """Test summary text conversion."""
        summary = sample_pr_data.to_summary_text()
        assert "Add new feature" in summary
        assert "@@" not in summary  # No patch content


class TestFileChangeDataToText:
    """Tests for enhanced FileChangeData.to_text() method."""

    def test_to_text_basic(self):
        """Test basic text conversion."""
        fc = FileChangeData(
            filename="src/api.py",
            status="modified",
            additions=10,
            deletions=5,
        )
        text = fc.to_text()
        assert "src/api.py" in text
        assert "modified" in text
        assert "+10/-5" in text

    def test_to_text_with_patch(self):
        """Test text conversion with patch content."""
        fc = FileChangeData(
            filename="src/api.py",
            status="modified",
            additions=10,
            deletions=5,
            patch="@@ -1,5 +1,7 @@\n+import logging\n",
        )
        text = fc.to_text(include_patch=True)
        assert "Patch:" in text
        assert "@@ -1,5 +1,7 @@" in text

    def test_to_text_without_patch(self):
        """Test text conversion without patch."""
        fc = FileChangeData(
            filename="src/api.py",
            status="modified",
            additions=10,
            deletions=5,
            patch="@@ -1,5 +1,7 @@\n+import logging\n",
        )
        text = fc.to_text(include_patch=False)
        assert "Patch:" not in text
        assert "@@" not in text

    def test_to_text_with_rename(self):
        """Test text conversion for renamed file."""
        fc = FileChangeData(
            filename="src/new_api.py",
            status="renamed",
            previous_filename="src/old_api.py",
        )
        text = fc.to_text()
        assert "Renamed from: src/old_api.py" in text


class TestCommitActivityDataToText:
    """Tests for enhanced CommitActivityData.to_text() method."""

    def test_to_text_basic(self):
        """Test basic text conversion."""
        commit = CommitActivityData(
            sha="abc1234567890",
            message="Fix critical bug",
            date="2026-01-24T10:00:00Z",
            repo="org/repo",
            files_changed=3,
            additions=25,
            deletions=10,
        )
        text = commit.to_text()
        assert "abc1234" in text
        assert "Fix critical bug" in text
        assert "3 files" in text

    def test_to_text_with_file_changes(self):
        """Test text conversion with file changes."""
        commit = CommitActivityData(
            sha="abc1234567890",
            message="Add feature",
            date="2026-01-24T10:00:00Z",
            repo="org/repo",
            file_changes=(
                FileChangeData(filename="src/a.py", status="added", additions=50),
                FileChangeData(filename="src/b.py", status="modified", additions=10, deletions=5),
            ),
        )
        text = commit.to_text(include_file_details=True)
        assert "src/a.py" in text
        assert "src/b.py" in text


# =============================================================================
# Tests: ChunkableGitHubPR Adapter & Generic Chunker Integration
# =============================================================================


class TestChunkableGitHubPRAdapter:
    """Tests for ChunkableGitHubPR adapter (Phase 6)."""

    @pytest.fixture
    def sample_pr_data(self) -> GitHubPRData:
        """Create sample PR data for testing."""
        return GitHubPRData(
            success=True,
            pr_url="https://github.com/org/repo/pull/123",
            pr_title="Add new feature",
            pr_body="This PR adds a new feature",
            author="developer",
            state="open",
            additions=100,
            deletions=20,
            file_count=2,
            file_details=[
                FileChangeData(
                    filename="src/feature.py",
                    status="added",
                    additions=80,
                    deletions=0,
                    patch="@@ -0,0 +1,80 @@\n+# New feature\n...",
                ),
                FileChangeData(
                    filename="src/test_feature.py",
                    status="added",
                    additions=20,
                    deletions=0,
                    patch="@@ -0,0 +1,20 @@\n+import pytest\n...",
                ),
            ],
            commits=[
                CommitActivityData(
                    sha="abc1234567890",
                    message="Initial implementation",
                    date="2026-01-24T10:00:00Z",
                    repo="org/repo",
                ),
            ],
        )

    def test_get_header(self, sample_pr_data):
        """Test that adapter returns proper header."""
        from qm_app.services.github_service.utils.pr_content_adapter import (
            ChunkableGitHubPR,
        )

        adapter = ChunkableGitHubPR(pr_data=sample_pr_data)
        header = adapter.get_header()

        assert "Add new feature" in header
        assert "https://github.com/org/repo/pull/123" in header
        assert "developer" in header
        assert "open" in header

    def test_get_sections(self, sample_pr_data):
        """Test that adapter returns file and commit sections."""
        from qm_app.services.github_service.utils.pr_content_adapter import (
            ChunkableGitHubPR,
        )

        adapter = ChunkableGitHubPR(pr_data=sample_pr_data)
        sections = adapter.get_sections()

        # Should have 2 files + 1 commit = 3 sections
        assert len(sections) == 3

        # Check file sections
        file_sections = [s for s in sections if s.name.startswith("file:")]
        assert len(file_sections) == 2
        assert any("feature.py" in s.name for s in file_sections)

        # Check commit sections
        commit_sections = [s for s in sections if s.name.startswith("commit:")]
        assert len(commit_sections) == 1
        assert "abc1234" in commit_sections[0].name

    def test_get_identifier(self, sample_pr_data):
        """Test that adapter returns PR URL as identifier."""
        from qm_app.services.github_service.utils.pr_content_adapter import (
            ChunkableGitHubPR,
        )

        adapter = ChunkableGitHubPR(pr_data=sample_pr_data)
        identifier = adapter.get_identifier()

        assert identifier == "https://github.com/org/repo/pull/123"

    def test_section_priorities(self, sample_pr_data):
        """Test that files have higher priority than commits."""
        from qm_app.services.github_service.utils.pr_content_adapter import (
            ChunkableGitHubPR,
        )

        adapter = ChunkableGitHubPR(pr_data=sample_pr_data)
        sections = adapter.get_sections()

        file_sections = [s for s in sections if s.name.startswith("file:")]
        commit_sections = [s for s in sections if s.name.startswith("commit:")]

        # Files should have priority 0, commits should have priority 1
        for fs in file_sections:
            assert fs.priority == 0
        for cs in commit_sections:
            assert cs.priority == 1


class TestGenericChunkerIntegration:
    """Tests for chunk_with_generic_chunker method."""

    @pytest.fixture
    def mock_llm_service(self):
        """Mock LLMService for testing."""
        mock = MagicMock()
        mock.count_tokens.side_effect = lambda text: len(text) // 4
        return mock

    @pytest.fixture
    def small_pr_data(self) -> GitHubPRData:
        """Create small PR data that fits in one chunk."""
        return GitHubPRData(
            success=True,
            pr_url="https://github.com/org/repo/pull/1",
            pr_title="Small fix",
            pr_body="Quick bug fix",
            file_count=1,
            file_details=[
                FileChangeData(
                    filename="src/fix.py",
                    status="modified",
                    additions=5,
                    deletions=2,
                    patch="+fix line",
                ),
            ],
        )

    def test_small_pr_single_chunk(self, mock_llm_service, small_pr_data):
        """Test that small PRs return single chunk with generic chunker."""
        config = ChunkingConfig(max_chunk_tokens=1000)
        chunker = PRDataChunker(config=config, llm_service=mock_llm_service)

        chunks, total_tokens = chunker.chunk_with_generic_chunker(small_pr_data)

        assert len(chunks) == 1
        assert total_tokens > 0
        assert "Small fix" in chunks[0]

    def test_consistency_with_original_chunker(self, mock_llm_service, small_pr_data):
        """Test that both chunk methods produce similar results for small PRs."""
        config = ChunkingConfig(max_chunk_tokens=1000)
        chunker = PRDataChunker(config=config, llm_service=mock_llm_service)

        # Get results from both methods
        original_chunks, original_tokens = chunker.chunk(small_pr_data)
        generic_chunks, generic_tokens = chunker.chunk_with_generic_chunker(small_pr_data)

        # Both should produce single chunk for small PR
        assert len(original_chunks) == 1
        assert len(generic_chunks) == 1

        # Content should contain the same key elements
        assert "Small fix" in original_chunks[0]
        assert "Small fix" in generic_chunks[0]
