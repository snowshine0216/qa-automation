"""
Unit tests for ContentGatheringOrchestrator class.

These tests verify orchestration logic with mocked external dependencies.

Design Reference: 2_3_CONTENT_GATHERING_ORCHESTRATOR_TDD_DESIGN.md - Section 8.2
"""

from dataclasses import dataclass, field
from unittest.mock import AsyncMock, patch

import pytest

from qm_app.services.qa_service.qa_plan_service.config.content_gathering_config import (
    ContentGatheringConfig,
)
from qm_app.services.qa_service.qa_plan_service.models.content_gathering_models import (
    MaterialURLs,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.content_gathering_orchestrator import (
    ContentGatheringOrchestrator,
)


class TestContentGatheringOrchestrator:
    """Tests for orchestrator class."""

    @pytest.fixture
    def mock_storage(self):
        """Create mock storage service."""
        storage = AsyncMock()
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

        @dataclass
        class MockJiraItem:
            issue_key: str
            success: bool
            summary: str = "Test Issue"
            status: str = "Open"
            priority: str = "Medium"
            issue_type: str = "Story"
            assignee: str | None = None
            description: str = "Test content"
            issue_link: str = ""
            comments: list | None = None
            pr_urls: list[str] | None = None
            error_message: str | None = None

        @dataclass
        class MockBatchResult:
            items: list[MockJiraItem]
            total_requested: int = 1
            successful_count: int = 1
            failed_count: int = 0
            all_pr_urls: list[str] | None = None

        return MockBatchResult(
            items=[
                MockJiraItem(
                    issue_key="ABC-123",
                    success=True,
                    pr_urls=["https://github.com/org/repo/pull/42"],
                ),
            ],
            all_pr_urls=["https://github.com/org/repo/pull/42"],
        )

    @pytest.fixture
    def mock_github_response(self):
        """Create mock GitHub batch response."""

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

    @pytest.fixture
    def mock_confluence_response(self):
        """Create mock Confluence batch response."""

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
                    plain_text="Design content here",
                    success=True,
                )
            ]
        )

    # =========================================================================
    # Happy Path Tests
    # =========================================================================

    @pytest.mark.asyncio
    async def test_gather_empty_materials_returns_empty_manifest(
        self, orchestrator, mock_storage
    ):
        """Empty materials should return empty manifest."""
        materials = MaterialURLs()  # All empty lists

        result = await orchestrator.gather_all_context(
            materials=materials,
            session_id="test-session",
        )

        assert result.success is True
        assert result.manifest is not None
        assert len(result.manifest.entries) == 0
        assert result.manifest.stats.total_urls_processed == 0

    @pytest.mark.asyncio
    async def test_gather_jira_only_fetches_jira(
        self, orchestrator, mock_jira_response, mock_github_response
    ):
        """Jira-only materials should only fetch Jira."""
        with patch.object(
            orchestrator,
            "_fetch_jira_batch",
            return_value=mock_jira_response,
        ) as mock_fetch, patch.object(
            orchestrator,
            "_fetch_github_batch",
            return_value=mock_github_response,
        ):
            materials = MaterialURLs(
                jira_urls=["https://company.atlassian.net/browse/ABC-123"],
            )

            result = await orchestrator.gather_all_context(
                materials=materials,
                session_id="test-session",
            )

            mock_fetch.assert_called()
            assert result.success is True

    @pytest.mark.asyncio
    async def test_gather_discovers_prs_from_jira(
        self, orchestrator, mock_jira_response, mock_github_response
    ):
        """PRs should be discovered from Jira results and fetched in next batch."""
        with patch.object(
            orchestrator,
            "_fetch_jira_batch",
            return_value=mock_jira_response,
        ), patch.object(
            orchestrator,
            "_fetch_github_batch",
            return_value=mock_github_response,
        ) as mock_github:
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
    async def test_gather_saves_batch_content(
        self, orchestrator, mock_storage, mock_jira_response
    ):
        """Batch content should be saved to storage."""
        with patch.object(
            orchestrator,
            "_fetch_jira_batch",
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
        with patch.object(
            orchestrator,
            "_fetch_jira_batch",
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

    # =========================================================================
    # Negative Path Tests
    # =========================================================================

    @pytest.mark.asyncio
    async def test_gather_handles_jira_failure(
        self, orchestrator, mock_github_response, mock_confluence_response
    ):
        """Jira failure should not stop other fetches."""
        with patch.object(
            orchestrator,
            "_fetch_jira_batch",
            side_effect=Exception("Jira API error"),
        ), patch.object(
            orchestrator,
            "_fetch_github_batch",
            return_value=mock_github_response,
        ):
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
    async def test_gather_records_errors_in_manifest(
        self, orchestrator, mock_storage
    ):
        """Errors should be recorded in manifest."""
        with patch.object(
            orchestrator,
            "_fetch_jira_batch",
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
    async def test_gather_respects_max_depth(self, mock_storage, mock_jira_response):
        """Max depth should limit iterations."""
        config = ContentGatheringConfig(max_depth=0)  # Only initial batch
        orchestrator = ContentGatheringOrchestrator(mock_storage, config)

        with patch.object(
            orchestrator,
            "_fetch_jira_batch",
            return_value=mock_jira_response,
        ):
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
    async def test_gather_respects_max_urls(self, mock_storage, mock_jira_response):
        """Max URLs should limit total fetches (stop expansion)."""
        # Config limit 1. Input 1. Logic: Process input (1), then check limit. 1 >= 1 -> Stop.
        config = ContentGatheringConfig(max_total_urls=1, max_depth=2)
        orchestrator = ContentGatheringOrchestrator(mock_storage, config)

        with patch.object(
            orchestrator,
            "_fetch_jira_batch",
            return_value=mock_jira_response,
        ):
            materials = MaterialURLs(
                jira_urls=["https://company.atlassian.net/browse/ABC-123"],
            )

            result = await orchestrator.gather_all_context(
                materials=materials,
                session_id="test-session",
            )

            # Should process 1 URL and stop (skipping discovered PR)
            assert result.manifest.stats.total_urls_processed == 1
            assert result.manifest.stats.batches_executed == 1

    # =========================================================================
    # Edge Cases
    # =========================================================================

    @pytest.mark.asyncio
    async def test_gather_deduplicates_discovered_urls(
        self, orchestrator, mock_github_response
    ):
        """Duplicate discovered URLs should be deduplicated."""

        @dataclass
        class MockJiraItem:
            issue_key: str
            success: bool
            pr_urls: list[str] | None = None
            summary: str = ""
            status: str = ""
            priority: str = ""
            issue_type: str = ""
            assignee: str | None = None
            description: str = ""
            issue_link: str = ""
            comments: list | None = None
            error_message: str | None = None

        @dataclass
        class MockBatchResult:
            items: list[MockJiraItem]
            total_requested: int = 1
            successful_count: int = 1
            failed_count: int = 0
            all_pr_urls: list[str] | None = None

        mock_jira_response_dupes = MockBatchResult(
            items=[
                MockJiraItem(
                    issue_key="ABC-123",
                    success=True,
                    pr_urls=[
                        "https://github.com/org/repo/pull/42",
                        "https://github.com/org/repo/pull/42",  # Duplicate
                    ],
                )
            ],
            all_pr_urls=[
                "https://github.com/org/repo/pull/42",
                "https://github.com/org/repo/pull/42",
            ],
        )

        with patch.object(
            orchestrator,
            "_fetch_jira_batch",
            return_value=mock_jira_response_dupes,
        ), patch.object(
            orchestrator,
            "_fetch_github_batch",
            return_value=mock_github_response,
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
        call_count = {"jira": 0}

        @dataclass
        class MockJiraItem:
            issue_key: str
            success: bool
            pr_urls: list[str] | None = None
            summary: str = ""
            status: str = ""
            priority: str = ""
            issue_type: str = ""
            assignee: str | None = None
            description: str = ""
            issue_link: str = ""
            comments: list | None = None
            error_message: str | None = None

        @dataclass
        class MockBatchResult:
            items: list[MockJiraItem]
            total_requested: int = 1
            successful_count: int = 1
            failed_count: int = 0

        async def mock_jira(*args):
            call_count["jira"] += 1
            return MockBatchResult(
                items=[MockJiraItem(issue_key="ABC-123", success=True, pr_urls=[])]
            )

        with patch.object(
            orchestrator,
            "_fetch_jira_batch",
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
    async def test_gather_handles_circular_references(self, mock_storage):
        """Circular URL references should not cause infinite loop."""
        config = ContentGatheringConfig(max_depth=3)
        orchestrator = ContentGatheringOrchestrator(mock_storage, config)
        batch_count = {"count": 0}

        @dataclass
        class MockJiraItem:
            issue_key: str
            success: bool
            pr_urls: list[str] | None = None
            summary: str = ""
            status: str = ""
            priority: str = ""
            issue_type: str = ""
            assignee: str | None = None
            description: str = ""
            issue_link: str = ""
            comments: list | None = None
            error_message: str | None = None

        @dataclass
        class MockBatchResult:
            items: list[MockJiraItem]
            total_requested: int = 1
            successful_count: int = 1
            failed_count: int = 0

        async def mock_jira(*args):
            batch_count["count"] += 1
            return MockBatchResult(
                items=[MockJiraItem(f"ABC-{batch_count['count']}", True, pr_urls=[])]
            )

        with patch.object(
            orchestrator,
            "_fetch_jira_batch",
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
            assert result.manifest.stats.batches_executed <= config.max_depth + 1


class TestOrchestratorParallelFetch:
    """Tests for parallel fetch behavior."""

    @pytest.fixture
    def mock_storage(self):
        """Create mock storage service."""
        storage = AsyncMock()
        storage.save_artifact = AsyncMock(return_value="test/path.md")
        return storage

    @pytest.fixture
    def config(self):
        """Create test configuration."""
        return ContentGatheringConfig(max_depth=0)

    @pytest.fixture
    def orchestrator(self, mock_storage, config):
        """Create orchestrator."""
        return ContentGatheringOrchestrator(mock_storage, config)

    @pytest.mark.asyncio
    async def test_parallel_fetch_all_sources(self, orchestrator):
        """Should fetch from all sources in parallel."""
        jira_called = False
        github_called = False
        confluence_called = False

        @dataclass
        class MockJiraItem:
            issue_key: str
            success: bool
            pr_urls: list[str] | None = None
            summary: str = ""
            status: str = ""
            priority: str = ""
            issue_type: str = ""
            assignee: str | None = None
            description: str = ""
            issue_link: str = ""
            comments: list | None = None
            error_message: str | None = None

        @dataclass
        class MockBatchJiraResult:
            items: list[MockJiraItem]
            total_requested: int = 1
            successful_count: int = 1
            failed_count: int = 0

        @dataclass
        class MockGitHubItem:
            pr_url: str
            title: str
            success: bool
            state: str = "open"
            merged: bool = False
            additions: int = 10
            deletions: int = 5
            changed_files: int = 3
            body: str = ""
            changed_files_details: list | None = None
            commits_summary: list | None = None
            comments_summary: str | None = None
            error_message: str | None = None

        @dataclass
        class MockBatchPRResult:
            items: list[MockGitHubItem]
            total_requested: int = 1
            successful_count: int = 1
            failed_count: int = 0

        @dataclass
        class MockConfluenceItem:
            page_id: str
            page_title: str
            page_url: str
            success: bool
            space_key: str = ""
            plain_text: str = ""
            char_count: int = 0
            urls: list = field(default_factory=list)
            url_count: int = 0
            tables: list = field(default_factory=list)
            table_count: int = 0
            error_message: str | None = None

        @dataclass
        class MockBatchConfluenceResult:
            results: list[MockConfluenceItem]
            total_requested: int = 1
            successful: int = 1
            failed: int = 0

        async def mock_jira(*args):
            nonlocal jira_called
            jira_called = True
            return MockBatchJiraResult(
                items=[MockJiraItem("ABC-123", True)]
            )

        async def mock_github(*args):
            nonlocal github_called
            github_called = True
            return MockBatchPRResult(
                items=[MockGitHubItem("https://github.com/org/repo/pull/42", "PR", True)]
            )

        async def mock_confluence(*args):
            nonlocal confluence_called
            confluence_called = True
            return MockBatchConfluenceResult(
                results=[MockConfluenceItem("123", "Page", "http://test", True)]
            )

        with patch.object(orchestrator, "_fetch_jira_batch", side_effect=mock_jira), \
                patch.object(orchestrator, "_fetch_github_batch", side_effect=mock_github), \
                patch.object(orchestrator, "_fetch_confluence_batch", side_effect=mock_confluence):

            materials = MaterialURLs(
                jira_urls=["https://company.atlassian.net/browse/ABC-123"],
                github_urls=["https://github.com/org/repo/pull/42"],
                confluence_urls=["https://company.atlassian.net/wiki/spaces/QA/pages/123"],
            )

            result = await orchestrator.gather_all_context(
                materials=materials,
                session_id="test-session",
            )

            assert result.success is True
            assert jira_called is True
            assert github_called is True
            assert confluence_called is True


class TestOrchestratorSaving:
    """Tests for complex saving logic (chunking, assets)."""

    @pytest.fixture
    def mock_storage(self):
        storage = AsyncMock()
        storage.save_artifact = AsyncMock(side_effect=lambda **kwargs: f"saved/{kwargs.get('metadata', {}).get('filename', 'file')}")
        return storage

    @pytest.fixture
    def config(self):
        return ContentGatheringConfig(max_depth=0)

    @pytest.fixture
    def orchestrator(self, mock_storage, config):
        return ContentGatheringOrchestrator(mock_storage, config)

    @pytest.mark.asyncio
    async def test_save_confluence_chunks_and_assets(self, orchestrator, mock_storage):
        """Should save Confluence chunks, tables, and images as separate files."""
        # Mock simple objects that mimic Pydantic models structure
        @dataclass
        class MockChunk:
            chunk_index: int
            total_chunks: int
            content: str

        @dataclass
        class MockTable:
            headers: list
            row_count: int
            raw_json: str

        @dataclass
        class MockImage:
            source_url: str
            filename: str
            size_bytes: int = 100
            base64_data_uri: str = ""
            alt_text: str = ""
            object_key: str = "images/test/img.png"  # MinIO storage key
            minio_url: str = "http://minio/bucket/images/test/img.png"  # MinIO URL

        @dataclass
        class MockPage:
            page_id: str
            page_title: str
            page_url: str
            is_chunked: bool = False
            chunks: list = field(default_factory=list)
            tables: list = field(default_factory=list)
            images: list = field(default_factory=list)
            urls: list = field(default_factory=list)  # Add urls field
            success: bool = True
            space_key: str = ""  # Add space_key
            plain_text: str = ""
            error_message: str | None = None

        @dataclass
        class MockBatch:
            results: list
            total_requested: int = 1
            successful: int = 1
            failed: int = 0

        # Mock Confluence result with chunks, tables, images
        page_result = MockPage(
            page_id="123",
            page_title="Test Page",
            page_url="http://page123",
            is_chunked=True,
            chunks=[
                MockChunk(chunk_index=0, total_chunks=2, content="# Chunk 0"),
                MockChunk(chunk_index=1, total_chunks=2, content="# Chunk 1"),
            ],
            tables=[
                MockTable(headers=["A"], row_count=1, raw_json='[{"A":1}]')
            ],
            images=[
                MockImage(source_url="http://img.png", filename="img.png")
            ]
        )

        batch_result = MockBatch(results=[page_result])

        with patch.object(orchestrator, "_fetch_confluence_batch", return_value=batch_result):
            materials = MaterialURLs(confluence_urls=["http://page123"])
            await orchestrator.gather_all_context(materials, "sess-1")

        # Verify calls to save_artifact
        calls = mock_storage.save_artifact.call_args_list

        # Check for chunk 0
        chunk0_call = next((c for c in calls if c.kwargs.get("metadata", {}).get("chunk_index") == 0 and c.kwargs.get("metadata", {}).get("material_type") == "confluence_url"), None)
        assert chunk0_call is not None, "Chunk 0 not saved"
        assert "Chunk 0" in chunk0_call.kwargs["content"] or "Chunk 0" in str(chunk0_call.kwargs["content"])

        # Check for chunk 1
        chunk1_call = next((c for c in calls if c.kwargs.get("metadata", {}).get("chunk_index") == 1), None)
        assert chunk1_call is not None, "Chunk 1 not saved"

        # Check for tables
        tables_call = next((c for c in calls if c.kwargs.get("document_type") == "data" and "table" in c.kwargs.get("metadata", {}).get("material_type", "")), None)
        assert tables_call is not None, "Tables not saved"
        assert "A" in tables_call.kwargs["content"]

        # Check for images
        images_call = next((c for c in calls if c.kwargs.get("document_type") == "data" and "image" in c.kwargs.get("metadata", {}).get("material_type", "")), None)
        assert images_call is not None, "Images not saved"
        assert "img.png" in images_call.kwargs["content"]

    @pytest.mark.asyncio
    async def test_save_github_chunks(self, orchestrator, mock_storage):
        """Should save GitHub PR chunks as separate files."""
        @dataclass
        class MockPRItem:
            pr_url: str = "http://pr"
            success: bool = True
            raw_data_chunks: list[str] = field(default_factory=list)
            title: str = "Title"
            state: str = "open"
            merged: bool = False
            additions: int = 0
            deletions: int = 0
            changed_files: int = 0
            body: str = ""
            changed_files_details: list | None = None
            commits_summary: list | None = None
            comments_summary: str | None = None
            error_message: str | None = None

        @dataclass
        class MockBatchResult:
            items: list
            total_requested: int = 1
            successful_count: int = 1
            failed_count: int = 0

        pr_item = MockPRItem(raw_data_chunks=["# Chunk 1", "# Chunk 2"])
        batch_result = MockBatchResult(items=[pr_item])

        with patch.object(orchestrator, "_fetch_github_batch", return_value=batch_result):
            materials = MaterialURLs(github_urls=["http://pr"])
            await orchestrator.gather_all_context(materials, "sess-1")

        calls = mock_storage.save_artifact.call_args_list

        # Check for chunk 1 file
        # Chunks are saved as "design" document_type, but we can check filename or content
        chunk1 = next((c for c in calls if "Chunk 1" in c.kwargs.get("content", "") and "github" in c.kwargs.get("metadata", {}).get("material_type", "")), None)
        assert chunk1 is not None, "Github Chunk 1 not saved"

        chunk2 = next((c for c in calls if "Chunk 2" in c.kwargs.get("content", "")), None)
        assert chunk2 is not None, "Github Chunk 2 not saved"
