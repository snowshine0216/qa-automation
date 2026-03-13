"""
Unit tests for pure functions in content_gathering_helpers.py

These tests verify the pure transformation functions with no external dependencies.
All tests should be fast, deterministic, and require no mocking.

Design Reference: 2_3_CONTENT_GATHERING_ORCHESTRATOR_TDD_DESIGN.md - Section 8.1
"""

from dataclasses import dataclass, field

import pytest

from qm_app.services.qa_service.qa_plan_service.orchestration.helpers.content_gathering_helpers import (
    build_design_manifest,
    build_raw_material_entry,
    categorize_urls,
    extract_github_pr_urls_from_text,
    extract_high_signal_urls,
    extract_jira_urls_from_text,
    extract_pr_urls_from_jira_result,
    extract_urls_from_confluence_result,
    filter_unvisited_urls,
    format_confluence_content_as_markdown,
    format_github_content_as_markdown,
    format_jira_content_as_markdown,
    merge_discovered_urls,
    render_manifest_as_markdown,
)
from qm_app.services.qa_service.qa_plan_service.models.content_gathering_models import (
    DesignManifest,
    GatheringStats,
    RawMaterialEntry,
)


# =============================================================================
# Test Categorize URLs
# =============================================================================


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

    def test_categorize_figma_urls(self):
        """Figma URLs should be categorized correctly."""
        urls = ["https://www.figma.com/file/abc123/Design-File"]
        result = categorize_urls(urls)
        assert result["figma_url"] == urls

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


# =============================================================================
# Test Filter Unvisited URLs
# =============================================================================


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


# =============================================================================
# Test Extract High Signal URLs
# =============================================================================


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

    def test_extract_github_only(self):
        """Should extract only GitHub PRs when specified."""
        discovered = [
            "https://company.atlassian.net/browse/ABC-123",
            "https://github.com/org/repo/pull/42",
        ]
        high_signal_types = ("github_pr",)
        result = extract_high_signal_urls(discovered, high_signal_types)
        assert len(result) == 1
        assert "https://github.com/org/repo/pull/42" in result

    def test_extract_empty_discovered(self):
        """Empty discovered list should return empty."""
        result = extract_high_signal_urls([], ("github_pr", "jira_url"))
        assert result == []


# =============================================================================
# Test Extract PR URLs from Jira Result
# =============================================================================


class TestExtractPrUrlsFromJiraResult:
    """Tests for PR URL extraction from Jira results."""

    @pytest.fixture
    def mock_jira_result(self):
        """Create a mock BatchJiraContentResult for testing."""

        @dataclass
        class MockJiraItem:
            issue_key: str
            success: bool
            pr_urls: list[str] | None = None
            content: str | None = None

        @dataclass
        class MockBatchResult:
            items: list[MockJiraItem]
            all_pr_urls: list[str] | None = None

        return MockBatchResult(
            items=[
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
            ],
            all_pr_urls=[
                "https://github.com/org/repo/pull/42",
                "https://github.com/org/repo/pull/43",
            ],
        )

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

        @dataclass
        class MockJiraItem:
            issue_key: str
            success: bool
            pr_urls: list[str] | None = None

        @dataclass
        class MockBatchResult:
            items: list[MockJiraItem]

        result_with_dupes = MockBatchResult(
            items=[
                MockJiraItem("A-1", True, ["https://github.com/org/repo/pull/42"]),
                MockJiraItem(
                    "A-2", True, ["https://github.com/org/repo/pull/42"]
                ),  # Duplicate
            ]
        )
        result = extract_pr_urls_from_jira_result(result_with_dupes)
        assert len(result) == 1  # Deduplicated

    def test_extract_prs_empty_result(self):
        """Empty result should return empty list."""

        @dataclass
        class MockBatchResult:
            items: list

        result = extract_pr_urls_from_jira_result(MockBatchResult(items=[]))
        assert result == []


# =============================================================================
# Test Extract URLs from Confluence Result
# =============================================================================


class TestExtractUrlsFromConfluenceResult:
    """Tests for URL extraction from Confluence results."""

    @pytest.fixture
    def mock_confluence_result(self):
        """Create mock Confluence result."""

        @dataclass
        class MockUrlInfo:
            url: str
            text: str = ""
            url_type: str = "external"

        @dataclass
        class MockConfluenceContentResult:
            page_id: str
            page_title: str
            page_url: str
            space_key: str = ""
            plain_text: str = ""
            urls: list = field(default_factory=list)
            success: bool = True

        @dataclass
        class MockConfluenceBatchResult:
            results: list

        return MockConfluenceBatchResult(
            results=[
                MockConfluenceContentResult(
                    page_id="123",
                    page_title="Design Doc",
                    page_url="https://company.atlassian.net/wiki/spaces/QA/pages/123",
                    urls=[
                        MockUrlInfo("https://github.com/org/repo/pull/42", "PR Link"),
                        MockUrlInfo(
                            "https://company.atlassian.net/wiki/spaces/QA/pages/456",
                            "Related Page",
                            "confluence",
                        ),
                    ],
                    success=True,
                )
            ]
        )

    def test_extract_urls_from_confluence(self, mock_confluence_result):
        """Should extract URLs from Confluence result."""
        result = extract_urls_from_confluence_result(mock_confluence_result)
        assert "https://github.com/org/repo/pull/42" in result
        assert "https://company.atlassian.net/wiki/spaces/QA/pages/456" in result

    def test_extract_urls_skips_failed_pages(self):
        """Should skip failed pages."""

        @dataclass
        class MockConfluenceContentResult:
            page_id: str
            success: bool

        @dataclass
        class MockConfluenceBatchResult:
            results: list

        result = MockConfluenceBatchResult(
            results=[MockConfluenceContentResult(page_id="123", success=False)]
        )
        urls = extract_urls_from_confluence_result(result)
        assert urls == []


# =============================================================================
# Test Merge Discovered URLs
# =============================================================================


class TestMergeDiscoveredUrls:
    """Tests for merge_discovered_urls."""

    def test_merge_deduplicates(self):
        """Should deduplicate URLs."""
        jira_prs = ["https://github.com/org/repo/pull/42"]
        confluence_urls = [
            "https://github.com/org/repo/pull/42",
            "https://example.com/page",
        ]
        result = merge_discovered_urls(jira_prs, confluence_urls)
        assert len(result) == 2  # Deduplicated

    def test_merge_preserves_order(self):
        """Should preserve order (jira first, then confluence)."""
        jira_prs = ["https://a.com"]
        confluence_urls = ["https://b.com"]
        result = merge_discovered_urls(jira_prs, confluence_urls)
        assert result == ["https://a.com", "https://b.com"]


# =============================================================================
# Test Format Jira Content as Markdown
# =============================================================================


class TestFormatJiraContentAsMarkdown:
    """Tests for Jira content markdown formatting."""

    def test_format_single_issue(self):
        """Single issue should be formatted correctly."""

        @dataclass
        class MockJiraItem:
            issue_key: str
            success: bool
            summary: str = "Test Summary"
            status: str = "In Progress"
            priority: str = "High"
            issue_type: str = "Story"
            assignee: str = "John Doe"
            description: str = "Test description"
            issue_link: str = ""
            comments: list | None = None
            pr_urls: list | None = None
            error_message: str | None = None

        @dataclass
        class MockBatchResult:
            items: list[MockJiraItem]
            total_requested: int = 1
            successful_count: int = 1
            failed_count: int = 0

        result = MockBatchResult(
            items=[
                MockJiraItem(
                    issue_key="ABC-123",
                    success=True,
                    summary="Fix login bug",
                    description="Detailed description here",
                )
            ]
        )
        md = format_jira_content_as_markdown(result, batch_number=0)
        assert "# Jira Content - Batch 0" in md
        assert "ABC-123" in md
        assert "Fix login bug" in md

    def test_format_includes_batch_header(self):
        """Batch number should appear in header."""

        @dataclass
        class MockJiraItem:
            issue_key: str
            success: bool

        @dataclass
        class MockBatchResult:
            items: list[MockJiraItem]
            total_requested: int = 0
            successful_count: int = 0
            failed_count: int = 0

        result = MockBatchResult(items=[])
        md = format_jira_content_as_markdown(result, batch_number=5)
        assert "# Jira Content - Batch 5" in md

    def test_format_failed_issue(self):
        """Failed issues should show error."""

        @dataclass
        class MockJiraItem:
            issue_key: str
            success: bool
            error_message: str | None = None

        @dataclass
        class MockBatchResult:
            items: list[MockJiraItem]
            total_requested: int = 1
            successful_count: int = 0
            failed_count: int = 1

        result = MockBatchResult(
            items=[
                MockJiraItem(
                    issue_key="ABC-123", success=False, error_message="Access denied"
                )
            ]
        )
        md = format_jira_content_as_markdown(result, batch_number=0)
        assert "Failed" in md
        assert "Access denied" in md


# =============================================================================
# Test Format GitHub Content as Markdown
# =============================================================================


class TestFormatGithubContentAsMarkdown:
    """Tests for GitHub content markdown formatting."""

    @pytest.fixture
    def mock_github_result(self):
        """Create mock GitHub result."""

        @dataclass
        class MockGitHubPRItem:
            pr_url: str
            title: str
            success: bool
            state: str = "open"
            merged: bool = False
            additions: int = 10
            deletions: int = 5
            changed_files: int = 3
            body: str = "PR description"
            changed_files_details: list | None = None
            commits_summary: list | None = None
            comments_summary: str | None = None
            error_message: str | None = None

        @dataclass
        class MockBatchPRResult:
            items: list[MockGitHubPRItem]
            total_requested: int = 1
            successful_count: int = 1
            failed_count: int = 0

        return MockBatchPRResult(
            items=[
                MockGitHubPRItem(
                    pr_url="https://github.com/org/repo/pull/42",
                    title="Fix login bug",
                    success=True,
                )
            ]
        )

    def test_format_pr_content(self, mock_github_result):
        """PR content should be formatted correctly."""
        md_chunks = format_github_content_as_markdown(mock_github_result, batch_number=0)
        # Function now returns list[str] for chunk-aware handling
        assert isinstance(md_chunks, list)
        assert len(md_chunks) > 0
        # Join chunks for content verification
        md_combined = "\n".join(md_chunks)
        assert "Fix login bug" in md_combined
        assert "github.com/org/repo/pull/42" in md_combined

    def test_format_pr_stats(self, mock_github_result):
        """PR should include change statistics."""
        md_chunks = format_github_content_as_markdown(mock_github_result, batch_number=0)
        md_combined = "\n".join(md_chunks)
        assert "+10" in md_combined
        assert "-5" in md_combined


# =============================================================================
# Test Format Confluence Content as Markdown
# =============================================================================


class TestFormatConfluenceContentAsMarkdown:
    """Tests for Confluence content markdown formatting."""

    @pytest.fixture
    def mock_confluence_result(self):
        """Create mock Confluence result."""

        @dataclass
        class MockUrlInfo:
            url: str
            text: str = ""
            url_type: str = "external"

        @dataclass
        class MockConfluenceContentResult:
            page_id: str
            page_title: str
            page_url: str
            space_key: str = ""
            plain_text: str = ""
            char_count: int = 100
            urls: list = field(default_factory=list)
            url_count: int = 0
            tables: list = field(default_factory=list)
            table_count: int = 0
            success: bool = True
            error_message: str | None = None

        @dataclass
        class MockConfluenceBatchResult:
            results: list
            total_requested: int = 1
            successful: int = 1
            failed: int = 0

        return MockConfluenceBatchResult(
            results=[
                MockConfluenceContentResult(
                    page_id="123",
                    page_title="Design Doc",
                    page_url="https://company.atlassian.net/wiki/spaces/QA/pages/123",
                    space_key="QA",
                    plain_text="This is the design document content.",
                    success=True,
                )
            ]
        )

    def test_format_confluence_content(self, mock_confluence_result):
        """Confluence content should be formatted correctly."""
        md = format_confluence_content_as_markdown(mock_confluence_result, batch_number=0)
        assert "# Confluence Pages - Batch 0" in md
        assert "Design Doc" in md


# =============================================================================
# Test Build Raw Material Entry
# =============================================================================


class TestBuildRawMaterialEntry:
    """Tests for build_raw_material_entry."""

    def test_build_entry(self):
        """Should build entry with correct fields."""
        entry = build_raw_material_entry(
            file_path="session/00_batch_jira.md",
            material_type="jira_url",
            batch_number=0,
            source_urls=["https://example.com/ABC-123"],
            content="# Test Content",
            fetched_at="2026-01-25T12:00:00Z",
        )
        assert entry.file_path == "session/00_batch_jira.md"
        assert entry.material_type == "jira_url"
        assert entry.batch_number == 0
        assert entry.content_size_bytes > 0

    def test_content_size_calculated(self):
        """Content size should be calculated in bytes."""
        content = "Hello World"  # 11 bytes
        entry = build_raw_material_entry(
            file_path="test.md",
            material_type="jira_url",
            batch_number=0,
            source_urls=[],
            content=content,
            fetched_at="2026-01-25T12:00:00Z",
        )
        assert entry.content_size_bytes == 11

    def test_unicode_content_size(self):
        """Should handle unicode content size correctly."""
        content = "你好世界"  # 12 bytes in UTF-8
        entry = build_raw_material_entry(
            file_path="test.md",
            material_type="jira_url",
            batch_number=0,
            source_urls=[],
            content=content,
            fetched_at="2026-01-25T12:00:00Z",
        )
        assert entry.content_size_bytes == 12


# =============================================================================
# Test Build Design Manifest
# =============================================================================


class TestBuildDesignManifest:
    """Tests for manifest building."""

    @pytest.fixture
    def sample_entries(self):
        """Create sample RawMaterialEntry list."""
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


# =============================================================================
# Test Render Manifest as Markdown
# =============================================================================


class TestRenderManifestAsMarkdown:
    """Tests for manifest markdown rendering."""

    @pytest.fixture
    def sample_manifest(self):
        """Create a sample DesignManifest for rendering tests."""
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
        assert "URLs Processed" in md

    def test_render_includes_file_index(self, sample_manifest):
        """Rendered markdown should include file index."""
        md = render_manifest_as_markdown(sample_manifest)
        assert "## Raw Material Files" in md
        assert "test-session-001/00_batch_jira.md" in md

    def test_render_includes_stats(self, sample_manifest):
        """Rendered markdown should include stats."""
        md = render_manifest_as_markdown(sample_manifest)
        assert "3" in md  # total_urls_processed
        assert "2,048" in md or "2048" in md  # content size

    def test_render_includes_errors_section(self, sample_manifest):
        """Errors section should be included when errors exist."""
        md = render_manifest_as_markdown(sample_manifest)
        assert "Errors" in md
        assert "Failed to fetch ABC-999" in md


# =============================================================================
# Test URL Extraction Helpers
# =============================================================================


class TestExtractGithubPrUrlsFromText:
    """Tests for extracting GitHub PR URLs from text."""

    def test_extract_pr_from_text(self):
        """Should extract PR URLs from text."""
        text = "Related PR: https://github.com/org/repo/pull/42 and another"
        result = extract_github_pr_urls_from_text(text)
        assert "https://github.com/org/repo/pull/42" in result

    def test_extract_multiple_prs(self):
        """Should extract multiple PR URLs."""
        text = """
        PR 1: https://github.com/org/repo/pull/42
        PR 2: https://github.com/org/repo/pull/43
        """
        result = extract_github_pr_urls_from_text(text)
        assert len(result) == 2

    def test_deduplicates_prs(self):
        """Should deduplicate PR URLs."""
        text = """
        PR: https://github.com/org/repo/pull/42
        Same PR: https://github.com/org/repo/pull/42
        """
        result = extract_github_pr_urls_from_text(text)
        assert len(result) == 1


class TestExtractJiraUrlsFromText:
    """Tests for extracting Jira URLs from text."""

    def test_extract_jira_from_text(self):
        """Should extract Jira URLs from text."""
        text = "Related: https://company.atlassian.net/browse/ABC-123"
        result = extract_jira_urls_from_text(text)
        assert "https://company.atlassian.net/browse/ABC-123" in result

    def test_extract_multiple_jira(self):
        """Should extract multiple Jira URLs."""
        text = """
        Issue 1: https://company.atlassian.net/browse/ABC-123
        Issue 2: https://company.atlassian.net/browse/XYZ-456
        """
        result = extract_jira_urls_from_text(text)
        assert len(result) == 2


# =============================================================================
# Test Format Confluence Content as Structured
# =============================================================================


class TestFormatConfluenceContentAsStructured:
    """Tests for Confluence structured content formatting (chunk-aware)."""

    @pytest.fixture
    def mock_table_info(self):
        """Create mock table info."""
        @dataclass
        class MockTableInfo:
            headers: list[str]
            row_count: int
            raw_json: str
        return MockTableInfo(
            headers=["Col1", "Col2"],
            row_count=5,
            raw_json='[{"Col1": "Val1", "Col2": "Val2"}]'
        )

    @pytest.fixture
    def mock_image_info(self):
        """Create mock image info with MinIO storage references."""
        @dataclass
        class MockImageInfo:
            object_key: str
            minio_url: str
        return MockImageInfo(
            object_key="confluence/images/1.png",
            minio_url="http://minio:9000/confluence/images/1.png"
        )

    @pytest.fixture
    def mock_chunk(self):
        """Create mock content chunk."""
        @dataclass
        class MockContentChunk:
            chunk_index: int
            total_chunks: int
            content: str
        return MockContentChunk(
            chunk_index=0,
            total_chunks=2,
            content="Chunk 1 content"
        )

    @pytest.fixture
    def mock_confluence_result_complex(self, mock_table_info, mock_image_info, mock_chunk):
        """Create mock Confluence result with complex data."""

        @dataclass
        class MockConfluenceUrlInfo:
            url: str
            text: str = ""
            url_type: str = "external"

        @dataclass
        class MockConfluenceContentResult:
            page_id: str
            page_title: str
            page_url: str
            space_key: str = ""
            plain_text: str = ""
            tables: list = field(default_factory=list)
            urls: list = field(default_factory=list)
            images: list = field(default_factory=list)
            is_chunked: bool = False
            chunks: list = field(default_factory=list)
            success: bool = True
            error_message: str | None = None

        @dataclass
        class MockContentChunk:
            chunk_index: int
            total_chunks: int
            content: str

        @dataclass
        class MockConfluenceBatchResult:
            results: list
            total_requested: int = 1
            successful: int = 1
            failed: int = 0

        # Page 1: Single chunk, has tables and images
        page1 = MockConfluenceContentResult(
            page_id="101",
            page_title="Page with Assets",
            page_url="http://page1",
            plain_text="Content 1",
            tables=[mock_table_info],
            images=[mock_image_info],
            urls=[MockConfluenceUrlInfo("http://ext.com", "External")],
        )

        # Page 2: Chunked content
        page2 = MockConfluenceContentResult(
            page_id="102",
            page_title="Large Page",
            page_url="http://page2",
            is_chunked=True,
            chunks=[
                MockContentChunk(0, 2, "Chunk A"),
                MockContentChunk(1, 2, "Chunk B"),
            ],
            plain_text="Full Content (ignored)",
            success=True
        )

        return MockConfluenceBatchResult(
            results=[page1, page2]
        )

    def test_format_single_page_structure(self, mock_confluence_result_complex):
        """Single page should preserve tables and images in structured format."""
        from qm_app.services.qa_service.qa_plan_service.orchestration.helpers.content_gathering_helpers import (
            format_confluence_content_as_structured,
        )

        formatted = format_confluence_content_as_structured(mock_confluence_result_complex, batch_number=0)

        # Should have 3 items: Page1 (1 chunk implicit), Page2 (2 chunks)
        assert len(formatted) == 3

        # Check Page 1
        p1 = formatted[0]
        assert p1.page_id == "101"
        assert p1.chunk_index is None
        assert p1.text_content == "Content 1"
        assert len(p1.images) == 1
        assert p1.images[0]["object_key"] == "confluence/images/1.png"
        assert p1.images[0]["minio_url"] == "http://minio:9000/confluence/images/1.png"
        assert "Col1" in p1.tables_json
        assert len(p1.extracted_urls) == 1

    def test_format_chunked_page_structure(self, mock_confluence_result_complex):
        """Chunked page should result in multiple formatted objects."""
        from qm_app.services.qa_service.qa_plan_service.orchestration.helpers.content_gathering_helpers import (
            format_confluence_content_as_structured,
        )

        formatted = format_confluence_content_as_structured(mock_confluence_result_complex, batch_number=0)

        # Check Page 2 chunks
        # Filter for page 102
        p2_chunks = [f for f in formatted if f.page_id == "102"]
        assert len(p2_chunks) == 2

        # Sort by chunk index
        p2_chunks.sort(key=lambda x: x.chunk_index)

        assert p2_chunks[0].chunk_index == 0
        assert p2_chunks[0].text_content == "Chunk A"
        assert p2_chunks[0].total_chunks == 2

        assert p2_chunks[1].chunk_index == 1
        assert p2_chunks[1].text_content == "Chunk B"

    def test_format_failed_page(self):
        """Failed page should be formatted as error."""
        from qm_app.services.qa_service.qa_plan_service.orchestration.helpers.content_gathering_helpers import (
            format_confluence_content_as_structured,
        )

        @dataclass
        class MockResult:
            page_id: str = "999"
            page_title: str = ""
            page_url: str = ""
            space_key: str = ""
            success: bool = False
            error_message: str = "Fetch failed"

        @dataclass
        class MockBatch:
            results: list

        batch = MockBatch(results=[MockResult()])
        formatted = format_confluence_content_as_structured(batch, 0)

        assert len(formatted) == 1
        assert formatted[0].success is False
        assert formatted[0].error_message == "Fetch failed"
        assert formatted[0].text_content == ""
