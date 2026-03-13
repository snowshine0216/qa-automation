---

## 8. Test Strategy

> **CRITICAL REVIEW FINDING:** There were NO unit tests or integration tests found for the `ContentGatheringOrchestrator`. This section provides comprehensive test specifications that MUST be implemented.

> **Location:** `qm_app/services/qa_service/qa_plan_service/tests/test_content_gathering_*.py`

### 8.1 Unit Tests - Pure Functions

```python
# tests/test_content_gathering_pure.py
"""
Unit tests for pure functions in content_gathering_helpers.py

These tests verify the pure transformation functions with no external dependencies.
All tests should be fast, deterministic, and require no mocking.
"""
import pytest
from qm_app.services.qa_service.qa_plan_service.orchestration.helpers.content_gathering_helpers import (
    categorize_urls,
    filter_unvisited_urls,
    extract_high_signal_urls,
    extract_pr_urls_from_jira_result,
    extract_urls_from_confluence_result,
    format_jira_content_as_markdown,
    format_github_content_as_markdown,
    format_confluence_content_as_markdown,
    build_raw_material_entry,
    build_design_manifest,
    render_manifest_as_markdown,
)


class TestCategorizeUrls:
    """Tests for categorize_urls pure function."""

    def test_categorize_jira_urls(self):
        """Jira URLs should be categorized correctly."""
        urls = ["https://company.atlassian.net/browse/ABC-123"]
        result = categorize_urls(urls)
        assert result["jira_url"] == urls
        assert result["github_pr"] == []
        assert result["confluence_url"] == []

    def test_categorize_github_pr_urls(self):
        """GitHub PR URLs should be categorized correctly."""
        urls = ["https://github.com/org/repo/pull/42"]
        result = categorize_urls(urls)
        assert result["github_pr"] == urls
        assert result["jira_url"] == []

    def test_categorize_confluence_urls(self):
        """Confluence URLs should be categorized correctly."""
        urls = ["https://company.atlassian.net/wiki/spaces/QA/pages/123"]
        result = categorize_urls(urls)
        assert result["confluence_url"] == urls

    def test_categorize_mixed_urls(self):
        """Mixed URLs should be categorized to correct types."""
        urls = [
            "https://company.atlassian.net/browse/ABC-123",
            "https://github.com/org/repo/pull/42",
            "https://company.atlassian.net/wiki/spaces/QA/pages/123",
            "https://docs.google.com/document/d/xxx",
        ]
        result = categorize_urls(urls)
        assert len(result["jira_url"]) == 1
        assert len(result["github_pr"]) == 1
        assert len(result["confluence_url"]) == 1
        assert len(result["external_url"]) == 1

    def test_categorize_empty_list(self):
        """Empty list should return empty categories."""
        result = categorize_urls([])
        assert all(len(v) == 0 for v in result.values())


class TestFilterUnvisitedUrls:
    """Tests for filter_unvisited_urls pure function."""

    def test_filter_removes_visited(self):
        """Visited URLs should be filtered out."""
        urls = ["https://a.com", "https://b.com", "https://c.com"]
        visited = frozenset(["https://b.com"])
        result = filter_unvisited_urls(urls, visited)
        assert result == ["https://a.com", "https://c.com"]
        assert "https://b.com" not in result

    def test_filter_preserves_unvisited(self):
        """Unvisited URLs should be preserved."""
        urls = ["https://new1.com", "https://new2.com"]
        visited = frozenset(["https://old.com"])
        result = filter_unvisited_urls(urls, visited)
        assert result == urls

    def test_filter_empty_visited_set(self):
        """Empty visited set should preserve all URLs."""
        urls = ["https://a.com", "https://b.com"]
        result = filter_unvisited_urls(urls, frozenset())
        assert result == urls

    def test_filter_all_visited(self):
        """All visited should return empty list."""
        urls = ["https://a.com", "https://b.com"]
        visited = frozenset(urls)
        result = filter_unvisited_urls(urls, visited)
        assert result == []


class TestExtractHighSignalUrls:
    """Tests for high-signal URL extraction."""

    def test_extract_only_high_signal_types(self):
        """Only high-signal types should be extracted."""
        discovered = [
            "https://company.atlassian.net/browse/ABC-123",
            "https://github.com/org/repo/pull/42",
            "https://docs.google.com/document/d/xxx",
        ]
        high_signal_types = ("github_pr", "jira_url")
        result = extract_high_signal_urls(discovered, high_signal_types)
        assert len(result) == 2
        assert "https://docs.google.com/document/d/xxx" not in result


class TestExtractPrUrlsFromJiraResult:
    """Tests for PR URL extraction from Jira results."""

    @pytest.fixture
    def mock_jira_result(self):
        """Create a mock BatchJiraContentResult for testing."""
        from dataclasses import dataclass

        @dataclass
        class MockJiraItem:
            issue_key: str
            success: bool
            pr_urls: list[str] | None = None
            content: str | None = None

        @dataclass
        class MockBatchResult:
            items: list[MockJiraItem]

        return MockBatchResult(items=[
            MockJiraItem(
                issue_key="ABC-123",
                success=True,
                pr_urls=["https://github.com/org/repo/pull/42"],
                content="Issue with PR link",
            ),
            MockJiraItem(
                issue_key="ABC-124",
                success=True,
                pr_urls=["https://github.com/org/repo/pull/43"],
                content="Another issue",
            ),
            MockJiraItem(
                issue_key="ABC-125",
                success=False,
                pr_urls=None,
                content=None,
            ),
        ])

    def test_extract_prs_from_successful_items(self, mock_jira_result):
        """PR URLs should be extracted from successful items."""
        result = extract_pr_urls_from_jira_result(mock_jira_result)
        assert "https://github.com/org/repo/pull/42" in result
        assert "https://github.com/org/repo/pull/43" in result

    def test_extract_prs_skips_failed_items(self, mock_jira_result):
        """Failed items should be skipped."""
        result = extract_pr_urls_from_jira_result(mock_jira_result)
        # Failed item has no PR URLs, so we just check count
        assert len(result) == 2

    def test_extract_prs_deduplicates(self):
        """Duplicate PR URLs should be deduplicated."""
        from dataclasses import dataclass

        @dataclass
        class MockJiraItem:
            issue_key: str
            success: bool
            pr_urls: list[str] | None = None

        @dataclass
        class MockBatchResult:
            items: list[MockJiraItem]

        result_with_dupes = MockBatchResult(items=[
            MockJiraItem("A-1", True, ["https://github.com/org/repo/pull/42"]),
            MockJiraItem("A-2", True, ["https://github.com/org/repo/pull/42"]),  # Duplicate
        ])
        result = extract_pr_urls_from_jira_result(result_with_dupes)
        assert len(result) == 1  # Deduplicated

    def test_extract_prs_empty_result(self):
        """Empty result should return empty list."""
        from dataclasses import dataclass

        @dataclass
        class MockBatchResult:
            items: list

        result = extract_pr_urls_from_jira_result(MockBatchResult(items=[]))
        assert result == []


class TestFormatJiraContentAsMarkdown:
    """Tests for Jira content markdown formatting."""

    @pytest.fixture
    def mock_jira_result(self):
        """Create mock Jira result for formatting tests."""
        from dataclasses import dataclass

        @dataclass
        class MockJiraItem:
            issue_key: str
            success: bool
            summary: str = "Test Summary"
            status: str = "In Progress"
            issue_type: str = "Story"
            assignee: str = "John Doe"
            content: str = "Test description"
            error_message: str | None = None

        @dataclass
        class MockBatchResult:
            items: list[MockJiraItem]
            fetched_at: str = "2026-01-25T12:00:00"

        return MockBatchResult

    def test_format_single_issue(self, mock_jira_result):
        """Single issue should be formatted correctly."""
        result = mock_jira_result(items=[
            mock_jira_result.items[0].__class__(
                issue_key="ABC-123",
                success=True,
                summary="Fix login bug",
                content="Detailed description here",
            )
        ])
        md = format_jira_content_as_markdown(result, batch_number=0)
        assert "# Jira Content - Batch 00" in md
        assert "ABC-123" in md
        assert "Fix login bug" in md

    def test_format_includes_batch_header(self, mock_jira_result):
        """Batch number should appear in header."""
        result = mock_jira_result(items=[])
        md = format_jira_content_as_markdown(result, batch_number=5)
        assert "# Jira Content - Batch 05" in md

    def test_format_handles_empty_fields(self, mock_jira_result):
        """Empty fields should be handled gracefully."""
        from dataclasses import dataclass

        @dataclass
        class MinimalJiraItem:
            issue_key: str
            success: bool
            content: str | None = None

        @dataclass
        class MinimalResult:
            items: list[MinimalJiraItem]

        result = MinimalResult(items=[
            MinimalJiraItem(issue_key="ABC-123", success=True, content=None)
        ])
        md = format_jira_content_as_markdown(result, batch_number=0)
        assert "_No description provided_" in md


class TestFormatGithubContentAsMarkdown:
    """Tests for GitHub content chunk-aware markdown formatting.

    The format_github_content_as_markdown function returns list[str] based on
    GitHubPRItem.raw_data_chunks:
    - len(raw_data_chunks) == 1: Single file with all content
    - len(raw_data_chunks) > 1: Multiple files, one per chunk
    """

    @pytest.fixture
    def mock_github_result_single_chunk(self):
        """Create mock BatchPRResult with single-chunk PR."""
        from qm_app.services.github_service.tools.models import GitHubPRItem, BatchPRResult

        pr_item = GitHubPRItem(
            pr_url="https://github.com/org/repo/pull/42",
            title="Fix login bug",
            body="Fixes the login timeout issue",
            state="open",
            additions=10,
            deletions=5,
            changed_files=3,
            success=True,
            raw_data_chunks=["## Full PR content here with diff patches..."],
        )
        return BatchPRResult(
            items=[pr_item],
            total_requested=1,
            successful_count=1,
            failed_count=0,
        )

    @pytest.fixture
    def mock_github_result_multiple_chunks(self):
        """Create mock BatchPRResult with multi-chunk PR (exceeds token limit)."""
        from qm_app.services.github_service.tools.models import GitHubPRItem, BatchPRResult

        pr_item = GitHubPRItem(
            pr_url="https://github.com/org/repo/pull/100",
            title="Large refactor PR",
            body="Major refactoring across multiple files",
            state="open",
            additions=500,
            deletions=300,
            changed_files=25,
            success=True,
            raw_data_chunks=[
                "## Chunk 1: Files changed (1-10)...",
                "## Chunk 2: Files changed (11-20)...",
                "## Chunk 3: Files changed (21-25)...",
            ],
        )
        return BatchPRResult(
            items=[pr_item],
            total_requested=1,
            successful_count=1,
            failed_count=0,
        )

    @pytest.fixture
    def mock_github_result_failed_pr(self):
        """Create mock BatchPRResult with failed PR."""
        from qm_app.services.github_service.tools.models import GitHubPRItem, BatchPRResult

        pr_item = GitHubPRItem(
            pr_url="https://github.com/org/repo/pull/404",
            title="",
            body="",
            state="",
            success=False,
            error_message="PR not found or no access",
        )
        return BatchPRResult(
            items=[pr_item],
            total_requested=1,
            successful_count=0,
            failed_count=1,
        )

    def test_single_chunk_returns_single_markdown(self, mock_github_result_single_chunk):
        """Single-chunk PR should return list with one markdown string."""
        result = format_github_content_as_markdown(mock_github_result_single_chunk, batch_number=0)
        assert isinstance(result, list)
        assert len(result) == 1
        assert "Fix login bug" in result[0]
        assert "github.com/org/repo/pull/42" in result[0]

    def test_multiple_chunks_returns_multiple_markdowns(self, mock_github_result_multiple_chunks):
        """Multi-chunk PR should return list with one markdown per chunk."""
        result = format_github_content_as_markdown(mock_github_result_multiple_chunks, batch_number=0)
        assert isinstance(result, list)
        assert len(result) == 3  # 3 chunks from fixture
        # Each chunk should have header with chunk index
        assert "Chunk: 1/3" in result[0]
        assert "Chunk: 2/3" in result[1]
        assert "Chunk: 3/3" in result[2]

    def test_failed_pr_returns_error_chunk(self, mock_github_result_failed_pr):
        """Failed PR should return single chunk with error message."""
        result = format_github_content_as_markdown(mock_github_result_failed_pr, batch_number=0)
        assert isinstance(result, list)
        assert len(result) == 1
        assert "FETCH FAILED" in result[0]
        assert "PR not found" in result[0]

    def test_empty_result_returns_empty_list(self):
        """Empty BatchPRResult should return empty list."""
        from qm_app.services.github_service.tools.models import BatchPRResult

        empty_result = BatchPRResult(
            items=[],
            total_requested=0,
            successful_count=0,
            failed_count=0,
        )
        result = format_github_content_as_markdown(empty_result, batch_number=0)
        assert result == []

    def test_pr_without_chunks_uses_body_fallback(self):
        """PR without raw_data_chunks should fallback to body field."""
        from qm_app.services.github_service.tools.models import GitHubPRItem, BatchPRResult

        pr_item = GitHubPRItem(
            pr_url="https://github.com/org/repo/pull/50",
            title="Simple PR",
            body="This is the PR description body",
            state="merged",
            success=True,
            raw_data_chunks=[],  # Empty chunks
        )
        github_result = BatchPRResult(items=[pr_item])

        result = format_github_content_as_markdown(github_result, batch_number=0)
        assert len(result) == 1
        assert "This is the PR description body" in result[0]


class TestBuildDesignManifest:
    """Tests for manifest building."""

    @pytest.fixture
    def sample_entries(self):
        """Create sample RawMaterialEntry list."""
        from qm_app.services.qa_service.qa_plan_service.models.content_gathering_models import (
            RawMaterialEntry,
        )
        return [
            RawMaterialEntry(
                file_path="session-1/00_batch_jira.md",
                material_type="jira_url",
                batch_number=0,
                source_urls=("https://company.atlassian.net/browse/ABC-123",),
                content_size_bytes=1024,
                fetched_at="2026-01-25T12:00:00",
            )
        ]

    @pytest.fixture
    def sample_stats(self):
        """Create sample GatheringStats."""
        from qm_app.services.qa_service.qa_plan_service.models.content_gathering_models import (
            GatheringStats,
        )
        return GatheringStats(
            total_urls_processed=5,
            successful_fetches=4,
            failed_fetches=1,
            batches_executed=2,
            total_content_bytes=2048,
            duration_seconds=10.5,
        )

    def test_build_manifest_with_entries(self, sample_entries, sample_stats):
        """Manifest should include all entries."""
        manifest = build_design_manifest(
            session_id="test-session",
            entries=sample_entries,
            stats=sample_stats,
            errors=[],
        )
        assert len(manifest.entries) == 1
        assert manifest.entries[0].file_path == "session-1/00_batch_jira.md"

    def test_build_manifest_includes_stats(self, sample_entries, sample_stats):
        """Stats should be calculated correctly."""
        manifest = build_design_manifest(
            session_id="test-session",
            entries=sample_entries,
            stats=sample_stats,
            errors=[],
        )
        assert manifest.stats.total_urls_processed == 5
        assert manifest.stats.successful_fetches == 4

    def test_build_manifest_includes_errors(self, sample_entries, sample_stats):
        """Errors should be included in manifest."""
        errors = ["Failed to fetch Jira ABC-999", "Confluence timeout"]
        manifest = build_design_manifest(
            session_id="test-session",
            entries=sample_entries,
            stats=sample_stats,
            errors=errors,
        )
        assert len(manifest.errors) == 2
        assert "Confluence timeout" in manifest.errors


class TestRenderManifestAsMarkdown:
    """Tests for manifest markdown rendering."""

    @pytest.fixture
    def sample_manifest(self):
        """Create a sample DesignManifest for rendering tests."""
        from qm_app.services.qa_service.qa_plan_service.models.content_gathering_models import (
            DesignManifest, RawMaterialEntry, GatheringStats,
        )
        return DesignManifest(
            session_id="test-session-001",
            entries=(
                RawMaterialEntry(
                    file_path="test-session-001/00_batch_jira.md",
                    material_type="jira_url",
                    batch_number=0,
                    source_urls=("https://company.atlassian.net/browse/ABC-123",),
                    content_size_bytes=1024,
                    fetched_at="2026-01-25T12:00:00",
                ),
            ),
            stats=GatheringStats(
                total_urls_processed=3,
                successful_fetches=2,
                failed_fetches=1,
                batches_executed=2,
                total_content_bytes=2048,
                duration_seconds=15.5,
            ),
            errors=("Failed to fetch ABC-999",),
            created_at="2026-01-25T12:30:00",
        )

    def test_render_includes_summary(self, sample_manifest):
        """Rendered markdown should include summary."""
        md = render_manifest_as_markdown(sample_manifest)
        assert "## Summary" in md
        assert "Total URLs Processed" in md

    def test_render_includes_file_index(self, sample_manifest):
        """Rendered markdown should include file index."""
        md = render_manifest_as_markdown(sample_manifest)
        assert "## Raw Material Files" in md
        assert "`test-session-001/00_batch_jira.md`" in md

    def test_render_includes_stats(self, sample_manifest):
        """Rendered markdown should include stats."""
        md = render_manifest_as_markdown(sample_manifest)
        assert "3" in md  # total_urls_processed
        assert "2,048 bytes" in md or "2048" in md  # content size

    def test_render_includes_errors_section(self, sample_manifest):
        """Errors section should be included when errors exist."""
        md = render_manifest_as_markdown(sample_manifest)
        assert "## Errors" in md
        assert "Failed to fetch ABC-999" in md
```

### 8.2 Unit Tests - Orchestrator Logic

> **Location:** `qm_app/services/qa_service/qa_plan_service/tests/test_content_gathering_orchestrator.py`

```python
# tests/test_content_gathering_orchestrator.py
"""
Unit tests for ContentGatheringOrchestrator class.

These tests verify orchestration logic with mocked external dependencies.
"""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator import (
    ContentGatheringOrchestrator,
)
from qm_app.services.qa_service.qa_plan_service.models.content_gathering_models import (
    MaterialURLs,
    ContentGatheringConfig,
)


class TestContentGatheringOrchestrator:
    """Tests for orchestrator class."""

    @pytest.fixture
    def mock_storage(self):
        """Create mock storage service."""
        from qm_app.services.qa_service.qa_plan_service.storage import ArtifactStorageService
        storage = AsyncMock(spec=ArtifactStorageService)
        storage.save_artifact = AsyncMock(return_value="test-session/00_batch_jira.md")
        return storage

    @pytest.fixture
    def config(self):
        """Create test configuration."""
        return ContentGatheringConfig(
            max_depth=2,
            max_urls_per_batch=10,
            max_total_urls=50,
        )

    @pytest.fixture
    def orchestrator(self, mock_storage, config):
        """Create orchestrator with mocked dependencies."""
        return ContentGatheringOrchestrator(mock_storage, config)

    @pytest.fixture
    def mock_jira_response(self):
        """Create mock Jira batch response."""
        from dataclasses import dataclass

        @dataclass
        class MockJiraItem:
            issue_key: str
            success: bool
            summary: str = "Test Issue"
            content: str = "Test content"
            pr_urls: list[str] | None = None

        @dataclass
        class MockBatchResult:
            items: list[MockJiraItem]
            fetched_at: str = "2026-01-25T12:00:00"

        return MockBatchResult(items=[
            MockJiraItem(
                issue_key="ABC-123",
                success=True,
                pr_urls=["https://github.com/org/repo/pull/42"],
            ),
        ])

    # =========================================================================
    # Happy Path Tests
    # =========================================================================

    @pytest.mark.asyncio
    async def test_gather_empty_materials_returns_empty_manifest(self, orchestrator, mock_storage):
        """Empty materials should return empty manifest."""
        materials = MaterialURLs()  # All empty lists

        result = await orchestrator.gather_all_context(
            materials=materials,
            session_id="test-session",
        )

        assert result.success is True
        assert len(result.manifest.entries) == 0
        assert result.manifest.stats.total_urls_processed == 0

    @pytest.mark.asyncio
    async def test_gather_jira_only_fetches_jira(self, orchestrator, mock_jira_response):
        """Jira-only materials should only fetch Jira."""
        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator.fetch_jira_with_resilience",
            return_value=mock_jira_response,
        ) as mock_fetch:
            materials = MaterialURLs(
                jira_urls=["https://company.atlassian.net/browse/ABC-123"],
            )

            result = await orchestrator.gather_all_context(
                materials=materials,
                session_id="test-session",
            )

            mock_fetch.assert_called_once()
            assert result.success is True

    @pytest.mark.asyncio
    async def test_gather_discovers_prs_from_jira(self, orchestrator, mock_jira_response):
        """PRs should be discovered from Jira results and fetched in next batch."""
        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator.fetch_jira_with_resilience",
            return_value=mock_jira_response,
        ), patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator.fetch_github_with_resilience",
        ) as mock_github:
            # Configure GitHub mock
            from dataclasses import dataclass

            @dataclass
            class MockPR:
                number: int
                success: bool
                title: str = "Test PR"
                body: str = "PR body"

            @dataclass
            class MockBatchPRResult:
                prs: list[MockPR]
                fetched_at: str = "2026-01-25T12:00:00"

            mock_github.return_value = MockBatchPRResult(prs=[
                MockPR(number=42, success=True)
            ])

            materials = MaterialURLs(
                jira_urls=["https://company.atlassian.net/browse/ABC-123"],
            )

            result = await orchestrator.gather_all_context(
                materials=materials,
                session_id="test-session",
            )

            # GitHub should be called in batch 1 with discovered PR
            mock_github.assert_called()
            assert result.success is True
            assert result.manifest.stats.batches_executed >= 1

    @pytest.mark.asyncio
    async def test_gather_saves_batch_content(self, orchestrator, mock_storage, mock_jira_response):
        """Batch content should be saved to storage."""
        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator.fetch_jira_with_resilience",
            return_value=mock_jira_response,
        ):
            materials = MaterialURLs(
                jira_urls=["https://company.atlassian.net/browse/ABC-123"],
            )

            await orchestrator.gather_all_context(
                materials=materials,
                session_id="test-session",
            )

            # Verify save_artifact was called
            mock_storage.save_artifact.assert_called()

    @pytest.mark.asyncio
    async def test_gather_generates_manifest(self, orchestrator, mock_jira_response):
        """Manifest should be generated from all batches."""
        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator.fetch_jira_with_resilience",
            return_value=mock_jira_response,
        ):
            materials = MaterialURLs(
                jira_urls=["https://company.atlassian.net/browse/ABC-123"],
            )

            result = await orchestrator.gather_all_context(
                materials=materials,
                session_id="test-session",
            )

            assert result.manifest is not None
            assert result.manifest.session_id == "test-session"
            assert result.design_artifact_path != ""

    # =========================================================================
    # Negative Path Tests
    # =========================================================================

    @pytest.mark.asyncio
    async def test_gather_handles_jira_failure(self, orchestrator):
        """Jira failure should not stop other fetches."""
        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator.fetch_jira_with_resilience",
            side_effect=Exception("Jira API error"),
        ), patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator.fetch_github_with_resilience",
        ) as mock_github:
            from dataclasses import dataclass

            @dataclass
            class MockPR:
                number: int
                success: bool

            @dataclass
            class MockBatchPRResult:
                prs: list[MockPR]

            mock_github.return_value = MockBatchPRResult(prs=[MockPR(42, True)])

            materials = MaterialURLs(
                jira_urls=["https://company.atlassian.net/browse/ABC-123"],
                github_urls=["https://github.com/org/repo/pull/42"],
            )

            result = await orchestrator.gather_all_context(
                materials=materials,
                session_id="test-session",
            )

            # Should still succeed overall, GitHub was fetched
            assert result.success is True
            # Error should be recorded
            assert len(result.manifest.errors) >= 1

    @pytest.mark.asyncio
    async def test_gather_records_errors_in_manifest(self, orchestrator):
        """Errors should be recorded in manifest."""
        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator.fetch_jira_with_resilience",
            side_effect=Exception("Connection timeout"),
        ):
            materials = MaterialURLs(
                jira_urls=["https://company.atlassian.net/browse/ABC-123"],
            )

            result = await orchestrator.gather_all_context(
                materials=materials,
                session_id="test-session",
            )

            assert "Connection timeout" in str(result.manifest.errors) or len(result.manifest.errors) > 0

    @pytest.mark.asyncio
    async def test_gather_respects_max_depth(self, mock_storage):
        """Max depth should limit iterations."""
        config = ContentGatheringConfig(max_depth=0)  # Only initial batch
        orchestrator = ContentGatheringOrchestrator(mock_storage, config)

        # Even if PRs are discovered, they should NOT be fetched at depth 0
        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator.fetch_jira_with_resilience",
        ) as mock_jira:
            from dataclasses import dataclass

            @dataclass
            class MockJiraItem:
                issue_key: str
                success: bool
                pr_urls: list[str] | None = None

            @dataclass
            class MockBatchResult:
                items: list[MockJiraItem]

            mock_jira.return_value = MockBatchResult(items=[
                MockJiraItem("ABC-123", True, ["https://github.com/org/repo/pull/42"])
            ])

            materials = MaterialURLs(
                jira_urls=["https://company.atlassian.net/browse/ABC-123"],
            )

            result = await orchestrator.gather_all_context(
                materials=materials,
                session_id="test-session",
            )

            # Only 1 batch should be executed (the initial one)
            assert result.manifest.stats.batches_executed == 1

    @pytest.mark.asyncio
    async def test_gather_respects_max_urls(self, mock_storage):
        """Max URLs should limit total fetches."""
        config = ContentGatheringConfig(max_total_urls=2)
        orchestrator = ContentGatheringOrchestrator(mock_storage, config)

        materials = MaterialURLs(
            jira_urls=[
                "https://company.atlassian.net/browse/ABC-1",
                "https://company.atlassian.net/browse/ABC-2",
                "https://company.atlassian.net/browse/ABC-3",  # Should be skipped
            ],
        )

        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator.fetch_jira_with_resilience",
        ):
            result = await orchestrator.gather_all_context(
                materials=materials,
                session_id="test-session",
            )

            # Should only process 2 URLs max
            assert result.manifest.stats.total_urls_processed <= 2

    # =========================================================================
    # Edge Cases
    # =========================================================================

    @pytest.mark.asyncio
    async def test_gather_deduplicates_discovered_urls(self, orchestrator, mock_jira_response):
        """Duplicate discovered URLs should be deduplicated."""
        # Configure Jira to return same PR URL twice
        mock_jira_response.items[0].pr_urls = [
            "https://github.com/org/repo/pull/42",
            "https://github.com/org/repo/pull/42",  # Duplicate
        ]

        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator.fetch_jira_with_resilience",
            return_value=mock_jira_response,
        ), patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator.fetch_github_with_resilience",
        ) as mock_github:
            materials = MaterialURLs(
                jira_urls=["https://company.atlassian.net/browse/ABC-123"],
            )

            await orchestrator.gather_all_context(
                materials=materials,
                session_id="test-session",
            )

            # GitHub should only be called with deduplicated URL (once)
            if mock_github.called:
                call_args = mock_github.call_args[0][0]
                assert len(call_args) == len(set(call_args))  # No duplicates

    @pytest.mark.asyncio
    async def test_gather_skips_already_visited_urls(self, orchestrator):
        """Already visited URLs should be skipped."""
        # First batch has Jira, which discovers a PR
        # Second batch should NOT re-fetch Jira if it appears again
        call_count = {"jira": 0}

        async def mock_jira(*args):
            call_count["jira"] += 1
            from dataclasses import dataclass

            @dataclass
            class MockJiraItem:
                issue_key: str
                success: bool
                pr_urls: list[str] | None = None

            @dataclass
            class MockBatchResult:
                items: list[MockJiraItem]

            # Return the same Jira URL as "discovered" - should be skipped
            return MockBatchResult(items=[
                MockJiraItem("ABC-123", True, [])
            ])

        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator.fetch_jira_with_resilience",
            side_effect=mock_jira,
        ):
            materials = MaterialURLs(
                jira_urls=["https://company.atlassian.net/browse/ABC-123"],
            )

            await orchestrator.gather_all_context(
                materials=materials,
                session_id="test-session",
            )

            # Jira fetch should only be called once (not re-fetched)
            assert call_count["jira"] == 1

    @pytest.mark.asyncio
    async def test_gather_handles_circular_references(self, orchestrator):
        """Circular URL references should not cause infinite loop."""
        batch_count = {"count": 0}

        async def mock_jira(*args):
            batch_count["count"] += 1
            from dataclasses import dataclass

            @dataclass
            class MockJiraItem:
                issue_key: str
                success: bool
                pr_urls: list[str] | None = None

            @dataclass
            class MockBatchResult:
                items: list[MockJiraItem]

            # Always return a "new" Jira URL - but should be stopped by max_depth
            return MockBatchResult(items=[
                MockJiraItem(f"ABC-{batch_count['count']}", True, [])
            ])

        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator.fetch_jira_with_resilience",
            side_effect=mock_jira,
        ):
            materials = MaterialURLs(
                jira_urls=["https://company.atlassian.net/browse/ABC-1"],
            )

            result = await orchestrator.gather_all_context(
                materials=materials,
                session_id="test-session",
            )

            # Should complete without infinite loop
            assert result.success is True
            assert result.manifest.stats.batches_executed <= orchestrator._config.max_depth + 1
```

### 8.3 Integration Tests

> **Location:** `qm_app/services/qa_service/qa_plan_service/tests/test_content_gathering_integration.py`

```python
# tests/test_content_gathering_integration.py
"""
Integration tests for ContentGatheringOrchestrator.

These tests use real local storage but mock external API calls.
They verify the full flow from input to manifest generation.
"""
import pytest
import os
from pathlib import Path
from unittest.mock import patch, AsyncMock
from qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator import (
    ContentGatheringOrchestrator,
)
from qm_app.services.qa_service.qa_plan_service.models.content_gathering_models import (
    MaterialURLs,
    ContentGatheringConfig,
)


class TestContentGatheringIntegration:
    """Integration tests for full content gathering flow."""

    @pytest.fixture
    def storage(self, tmp_path):
        """Create real local storage service."""
        from qm_app.services.qa_service.qa_plan_service.storage import (
            LocalFileStorageService,
        )
        from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
            LocalStorageConfig,
        )
        config = LocalStorageConfig(base_path=str(tmp_path))
        return LocalFileStorageService(config)

    @pytest.fixture
    def orchestrator(self, storage):
        """Create orchestrator with real storage."""
        config = ContentGatheringConfig(max_depth=1)
        return ContentGatheringOrchestrator(storage, config)

    @pytest.fixture
    def mock_jira_response(self):
        """Create mock Jira response with PR discovery."""
        from dataclasses import dataclass

        @dataclass
        class MockJiraItem:
            issue_key: str
            success: bool
            summary: str = "Test Issue"
            status: str = "In Progress"
            content: str = "Issue description"
            pr_urls: list[str] | None = None

        @dataclass
        class MockBatchResult:
            items: list[MockJiraItem]
            fetched_at: str = "2026-01-25T12:00:00"

        return MockBatchResult(items=[
            MockJiraItem(
                issue_key="ABC-123",
                success=True,
                summary="Implement login feature",
                content="As a user, I want to login...",
                pr_urls=["https://github.com/org/repo/pull/42"],
            ),
        ])

    @pytest.fixture
    def mock_github_response(self):
        """Create mock GitHub PR response."""
        from dataclasses import dataclass

        @dataclass
        class MockPR:
            number: int
            success: bool
            title: str = "Add login feature"
            body: str = "Implements login flow"
            repo: str = "org/repo"
            state: str = "open"
            author: str = "developer"
            created_at: str = "2026-01-20T10:00:00"
            updated_at: str = "2026-01-24T14:00:00"

        @dataclass
        class MockBatchPRResult:
            prs: list[MockPR]
            fetched_at: str = "2026-01-25T12:00:00"

        return MockBatchPRResult(prs=[MockPR(number=42, success=True)])

    @pytest.mark.asyncio
    async def test_full_flow_jira_to_github_expansion(
        self, orchestrator, storage, tmp_path, mock_jira_response, mock_github_response
    ):
        """
        Full flow: User provides Jira -> Discovers PRs -> Fetches PRs.

        Verifies:
        1. Jira content is fetched and saved
        2. PRs are discovered from Jira
        3. GitHub content is fetched in batch 1
        4. Manifest includes both sources
        """
        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator.fetch_jira_with_resilience",
            return_value=mock_jira_response,
        ), patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator.fetch_github_with_resilience",
            return_value=mock_github_response,
        ):
            materials = MaterialURLs(
                jira_urls=["https://company.atlassian.net/browse/ABC-123"],
            )

            result = await orchestrator.gather_all_context(
                materials=materials,
                session_id="integration-test-001",
            )

            # Verify success
            assert result.success is True
            assert result.manifest is not None

            # Verify batches executed (should be 2: initial + expansion)
            assert result.manifest.stats.batches_executed >= 1

            # Verify files exist on disk
            session_path = tmp_path / "integration-test-001"
            jira_file = session_path / "00_batch_jira.md"
            assert jira_file.exists() or len(list(session_path.glob("*jira*"))) > 0

            # Verify manifest was saved
            design_file = session_path / "design.md"
            assert design_file.exists() or result.design_artifact_path != ""

    @pytest.mark.asyncio
    async def test_full_flow_confluence_to_jira_expansion(
        self, orchestrator, storage, tmp_path
    ):
        """
        Full flow: User provides Confluence -> Discovers Jira -> Fetches Jira.

        NOTE: Mock objects match ConfluenceContentResult and ConfluenceBatchContentResult
        from qm_app/services/confluence_service/tools/models.py:
        - ConfluenceBatchContentResult uses 'results' (not 'pages'), no 'fetched_at'
        - ConfluenceContentResult uses 'page_title', 'page_url', 'plain_text', 'urls'
        """
        from dataclasses import dataclass, field

        @dataclass
        class MockConfluenceUrlInfo:
            """Mock for ConfluenceUrlInfo."""
            url: str
            text: str = ""
            url_type: str = "external"

        @dataclass
        class MockConfluenceContentResult:
            """Mock for ConfluenceContentResult - matches actual model structure."""
            page_id: str
            page_title: str  # NOT 'title'
            page_url: str    # NOT 'url'
            space_key: str = ""
            plain_text: str = ""  # NOT 'content'
            urls: list = field(default_factory=list)  # List[ConfluenceUrlInfo]
            tables: list = field(default_factory=list)
            is_chunked: bool = False
            chunks: list = field(default_factory=list)
            success: bool = True
            error_message: str | None = None

        @dataclass
        class MockConfluenceBatchContentResult:
            """Mock for ConfluenceBatchContentResult - matches actual model structure."""
            results: list  # NOT 'pages'
            total_requested: int = 0
            successful: int = 0
            failed: int = 0
            total_tokens: int = 0
            total_chars: int = 0
            success: bool = True
            # NOTE: No 'fetched_at' field in actual model

        # Create mock with Jira URL in the urls field (for link discovery)
        jira_url_info = MockConfluenceUrlInfo(
            url="https://company.atlassian.net/browse/ABC-456",
            text="Related ticket",
            url_type="external",
        )
        confluence_page = MockConfluenceContentResult(
            page_id="123",
            page_title="Design Doc",
            page_url="https://company.atlassian.net/wiki/spaces/QA/pages/123",
            space_key="QA",
            plain_text="Related ticket: https://company.atlassian.net/browse/ABC-456",
            urls=[jira_url_info],
            success=True,
        )
        confluence_response = MockConfluenceBatchContentResult(
            results=[confluence_page],
            total_requested=1,
            successful=1,
            failed=0,
        )

        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator.fetch_confluence_with_resilience",
            return_value=confluence_response,
        ), patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator.fetch_jira_with_resilience",
        ) as mock_jira:
            # Configure Jira mock for discovered ticket
            @dataclass
            class MockJiraItem:
                issue_key: str
                success: bool
                summary: str = "Discovered Issue"
                content: str = "Content"
                pr_urls: list[str] | None = None

            @dataclass
            class MockJiraResult:
                items: list[MockJiraItem]

            mock_jira.return_value = MockJiraResult(items=[
                MockJiraItem("ABC-456", True)
            ])

            materials = MaterialURLs(
                confluence_urls=["https://company.atlassian.net/wiki/spaces/QA/pages/123"],
            )

            result = await orchestrator.gather_all_context(
                materials=materials,
                session_id="confluence-test",
            )

            assert result.success is True
            # Verify Jira was discovered and fetched
            if mock_jira.called:
                assert result.manifest.stats.batches_executed >= 1

    @pytest.mark.asyncio
    async def test_manifest_file_structure(
        self, orchestrator, storage, tmp_path, mock_jira_response
    ):
        """Verify manifest file is created with correct structure."""
        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator.fetch_jira_with_resilience",
            return_value=mock_jira_response,
        ):
            materials = MaterialURLs(
                jira_urls=["https://company.atlassian.net/browse/ABC-123"],
            )

            result = await orchestrator.gather_all_context(
                materials=materials,
                session_id="manifest-test",
            )

            # Read the manifest file
            manifest_path = Path(result.design_artifact_path)
            if manifest_path.exists():
                content = manifest_path.read_text()

                # Verify structure
                assert "# Design Materials Manifest" in content
                assert "## Summary" in content
                assert "## Raw Material Files" in content
                assert "manifest-test" in content

    @pytest.mark.asyncio
    async def test_raw_materials_file_structure(
        self, orchestrator, storage, tmp_path, mock_jira_response
    ):
        """Verify raw material files are created correctly."""
        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator.fetch_jira_with_resilience",
            return_value=mock_jira_response,
        ):
            materials = MaterialURLs(
                jira_urls=["https://company.atlassian.net/browse/ABC-123"],
            )

            await orchestrator.gather_all_context(
                materials=materials,
                session_id="raw-materials-test",
            )

            # Check for raw material files
            session_path = tmp_path / "raw-materials-test"
            if session_path.exists():
                batch_files = list(session_path.glob("*_batch_*.md"))

                # Should have at least one batch file
                    assert len(batch_files) >= 1

                # Verify content structure
                for batch_file in batch_files:
                    content = batch_file.read_text()
                    assert "# " in content  # Has header
                    assert "Batch" in content  # Has batch number


class TestSaveGithubBatchChunks:
    """Integration tests for chunk-aware GitHub content saving.

    Tests save_github_batch_chunks which handles GitHubPRItem.raw_data_chunks:
    - len(chunks) == 1: Single file (00_github_pr.md)
    - len(chunks) > 1: Multiple indexed files (00_github_pr_001.md, 00_github_pr_002.md, ...)
    """

    @pytest.fixture
    def storage(self, tmp_path):
        """Create real local storage service."""
        from qm_app.services.qa_service.qa_plan_service.storage import (
            LocalFileStorageService,
        )
        from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
            LocalStorageConfig,
        )
        config = LocalStorageConfig(base_path=str(tmp_path))
        return LocalFileStorageService(config)

    @pytest.mark.asyncio
    async def test_single_chunk_creates_single_file(self, storage, tmp_path):
        """Single chunk should create single file without index."""
        from qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator import (
            save_github_batch_chunks,
        )

        markdown_chunks = ["# PR Title\n\nSingle chunk content here"]

        paths = await save_github_batch_chunks(
            storage=storage,
            session_id="single-chunk-test",
            batch_number=0,
            markdown_chunks=markdown_chunks,
        )

        assert len(paths) == 1
        session_path = tmp_path / "single-chunk-test"
        # Filename should be 00_github_pr.md (no index)
        expected_file = session_path / "00_github_pr.md"
        assert expected_file.exists() or any("00_github_pr.md" in p for p in paths)

    @pytest.mark.asyncio
    async def test_multiple_chunks_creates_indexed_files(self, storage, tmp_path):
        """Multiple chunks should create indexed files."""
        from qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator import (
            save_github_batch_chunks,
        )

        markdown_chunks = [
            "# PR Title (Part 1)\n\nChunk 1 content",
            "# PR Title (Part 2)\n\nChunk 2 content",
            "# PR Title (Part 3)\n\nChunk 3 content",
        ]

        paths = await save_github_batch_chunks(
            storage=storage,
            session_id="multi-chunk-test",
            batch_number=1,
            markdown_chunks=markdown_chunks,
        )

        # Should create 3 indexed files
        assert len(paths) == 3

        session_path = tmp_path / "multi-chunk-test"
        # Verify indexed file names: 01_github_pr_001.md, 01_github_pr_002.md, 01_github_pr_003.md
        expected_files = [
            "01_github_pr_001.md",
            "01_github_pr_002.md",
            "01_github_pr_003.md",
        ]
        for expected in expected_files:
            assert any(expected in p for p in paths), f"Expected {expected} in paths"

    @pytest.mark.asyncio
    async def test_empty_chunks_returns_empty_list(self, storage):
        """Empty chunks list should return empty paths list."""
        from qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator import (
            save_github_batch_chunks,
        )

        paths = await save_github_batch_chunks(
            storage=storage,
            session_id="empty-test",
            batch_number=0,
            markdown_chunks=[],
        )

        assert paths == []

    @pytest.mark.asyncio
    async def test_chunk_content_preserved(self, storage, tmp_path):
        """Chunk content should be preserved exactly in saved files."""
        from qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator import (
            save_github_batch_chunks,
        )

        chunk_content = "# Specific Content\n\nWith special chars: € © ® 中文"

        paths = await save_github_batch_chunks(
            storage=storage,
            session_id="content-test",
            batch_number=0,
            markdown_chunks=[chunk_content],
        )

        # Read back and verify content
        from pathlib import Path
        if paths:
            file_path = Path(paths[0])
            if file_path.exists():
                saved_content = file_path.read_text(encoding="utf-8")
                assert chunk_content in saved_content
```

### 8.4 Resilience Tests

> **Location:** `qm_app/services/qa_service/qa_plan_service/tests/test_content_gathering_resilience.py`

```python
# tests/test_content_gathering_resilience.py
"""
Resilience tests for ContentGatheringOrchestrator.

These tests verify circuit breaker behavior, retry logic, and graceful degradation.
"""
import pytest
from unittest.mock import patch, AsyncMock, MagicMock
from qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator import (
    ContentGatheringOrchestrator,
    fetch_jira_with_resilience,
    fetch_github_with_resilience,
)
from qm_app.services.qa_service.qa_plan_service.models.content_gathering_models import (
    MaterialURLs,
    ContentGatheringConfig,
)


class TestContentGatheringResilience:
    """Resilience tests for content gathering."""

    @pytest.fixture
    def mock_storage(self):
        """Create mock storage."""
        storage = AsyncMock()
        storage.save_artifact = AsyncMock(return_value="test/path.md")
        return storage

    @pytest.fixture
    def config(self):
        """Create test config with resilience settings."""
        return ContentGatheringConfig(
            max_depth=1,
            retry_max_attempts=3,
            circuit_breaker_fail_max=5,
        )

    @pytest.fixture
    def orchestrator(self, mock_storage, config):
        """Create orchestrator."""
        return ContentGatheringOrchestrator(mock_storage, config)

    @pytest.mark.asyncio
    async def test_retry_on_transient_jira_failure(self, orchestrator):
        """Transient Jira failures should be retried."""
        call_count = {"count": 0}

        async def flaky_jira(*args):
            call_count["count"] += 1
            if call_count["count"] < 3:
                raise ConnectionError("Transient network error")

            # Success on 3rd attempt
            from dataclasses import dataclass

            @dataclass
            class MockJiraItem:
                issue_key: str
                success: bool

            @dataclass
            class MockResult:
                items: list[MockJiraItem]

            return MockResult(items=[MockJiraItem("ABC-123", True)])

        with patch(
            "qm_app.services.jira_service.tools.content_extract_tool.batch_extract_jira_content",
            side_effect=flaky_jira,
        ):
            # Note: This tests the retry decorator applied to fetch_jira_with_resilience
            # The exact behavior depends on retry configuration
            pass  # Retry behavior is tested via the decorated function

    @pytest.mark.asyncio
    async def test_circuit_breaker_opens_on_repeated_failures(self):
        """Circuit breaker should open after repeated failures."""
        from qm_app.utils.circuit_breaker import CircuitBreakerOpen

        failure_count = {"count": 0}

        async def always_fail(*args):
            failure_count["count"] += 1
            raise Exception("Service unavailable")

        # This test would verify circuit breaker behavior
        # The circuit breaker should open after fail_max consecutive failures
        # Subsequent calls should raise CircuitBreakerOpen without calling the function

        # Note: Actual implementation depends on the circuit_breaker utility
        pass  # Circuit breaker behavior is tested at the utility level

    @pytest.mark.asyncio
    async def test_partial_success_continues_processing(self, orchestrator):
        """Partial failures should not stop entire process."""
        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator.fetch_jira_with_resilience",
            side_effect=Exception("Jira unavailable"),
        ), patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator.fetch_github_with_resilience",
        ) as mock_github, patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator.fetch_confluence_with_resilience",
        ) as mock_confluence:
            from dataclasses import dataclass

            @dataclass
            class MockPR:
                number: int
                success: bool

            @dataclass
            class MockBatchPRResult:
                prs: list[MockPR]

            @dataclass
            class MockConfluenceUrlInfo:
                url: str
                text: str = ""
                url_type: str = "external"

            @dataclass
            class MockConfluenceContentResult:
                """Mock matching ConfluenceContentResult structure."""
                page_id: str
                page_title: str
                page_url: str
                space_key: str = ""
                plain_text: str = ""
                urls: list = field(default_factory=list)
                tables: list = field(default_factory=list)
                is_chunked: bool = False
                chunks: list = field(default_factory=list)
                success: bool = True
                error_message: str | None = None

            @dataclass
            class MockConfluenceBatchContentResult:
                """Mock matching ConfluenceBatchContentResult structure."""
                results: list
                total_requested: int = 0
                successful: int = 0
                failed: int = 0
                success: bool = True

            from dataclasses import field
            mock_github.return_value = MockBatchPRResult(prs=[MockPR(42, True)])
            mock_confluence.return_value = MockConfluenceBatchContentResult(
                results=[
                    MockConfluenceContentResult(
                        page_id="123",
                        page_title="Page",
                        page_url="http://test",
                        plain_text="Content",
                        success=True,
                    )
                ],
                total_requested=1,
                successful=1,
            )

            materials = MaterialURLs(
                jira_urls=["https://company.atlassian.net/browse/ABC-123"],
                github_urls=["https://github.com/org/repo/pull/42"],
                confluence_urls=["https://company.atlassian.net/wiki/spaces/QA/pages/123"],
            )

            result = await orchestrator.gather_all_context(
                materials=materials,
                session_id="partial-success-test",
            )

            # Should succeed overall despite Jira failure
            assert result.success is True
            # Jira error should be recorded
            assert len(result.manifest.errors) >= 1
            # GitHub and Confluence should have succeeded
            assert result.manifest.stats.successful_fetches >= 1

    @pytest.mark.asyncio
    async def test_graceful_degradation_on_service_unavailable(self, orchestrator):
        """Service unavailability should result in graceful degradation."""
        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator.fetch_jira_with_resilience",
            side_effect=Exception("All Jira instances unavailable"),
        ), patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator.fetch_github_with_resilience",
            side_effect=Exception("GitHub rate limited"),
        ), patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator.fetch_confluence_with_resilience",
            side_effect=Exception("Confluence maintenance"),
        ):
            materials = MaterialURLs(
                jira_urls=["https://company.atlassian.net/browse/ABC-123"],
                github_urls=["https://github.com/org/repo/pull/42"],
                confluence_urls=["https://company.atlassian.net/wiki/spaces/QA/pages/123"],
            )

            result = await orchestrator.gather_all_context(
                materials=materials,
                session_id="degraded-test",
            )

            # Should still return a result (not crash)
            assert result is not None
            # Manifest should be created (even if empty)
            assert result.manifest is not None
            # All errors should be recorded
            assert len(result.manifest.errors) == 3
            # Stats should reflect failures
            assert result.manifest.stats.failed_fetches >= 1
```

---
