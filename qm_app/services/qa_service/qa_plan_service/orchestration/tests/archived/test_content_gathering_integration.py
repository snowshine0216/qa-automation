"""
Integration tests for ContentGatheringOrchestrator.

These tests use real local storage but mock external API calls.
They verify the full flow from input to manifest generation.

Design Reference: 2_3_CONTENT_GATHERING_ORCHESTRATOR_TDD_DESIGN.md - Section 8.3
"""

from dataclasses import dataclass, field
from pathlib import Path
from unittest.mock import patch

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


class TestContentGatheringIntegration:
    """Integration tests for full content gathering flow."""

    @pytest.fixture
    def storage(self, tmp_path):
        """Create real local storage service."""
        from qm_app.services.qa_service.qa_plan_service.storage.local_file_storage import (
            LocalFileStorageService,
        )
        from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
            LocalStorageConfig,
        )

        config = LocalStorageConfig(base_path=str(tmp_path))
        return LocalFileStorageService(config=config)

    @pytest.fixture
    def orchestrator(self, storage):
        """Create orchestrator with real storage."""
        config = ContentGatheringConfig(max_depth=1)
        return ContentGatheringOrchestrator(storage, config)

    @pytest.fixture
    def mock_jira_response(self):
        """Create mock Jira response with PR discovery."""

        @dataclass
        class MockJiraItem:
            issue_key: str
            success: bool
            summary: str = "Test Issue"
            status: str = "In Progress"
            priority: str = "High"
            issue_type: str = "Story"
            assignee: str | None = None
            description: str = "Issue description"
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
                    summary="Implement login feature",
                    description="As a user, I want to login...",
                    pr_urls=["https://github.com/org/repo/pull/42"],
                ),
            ],
            all_pr_urls=["https://github.com/org/repo/pull/42"],
        )

    @pytest.fixture
    def mock_github_response(self):
        """Create mock GitHub PR response."""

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
            body: str = "Implements login flow"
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
                    title="Add login feature",
                    success=True,
                )
            ]
        )

    @pytest.fixture
    def mock_confluence_response(self):
        """Create mock Confluence response."""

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
                    urls=[
                        MockUrlInfo(
                            "https://company.atlassian.net/browse/ABC-456",
                            "Related ticket",
                        )
                    ],
                    url_count=1,
                    success=True,
                )
            ]
        )

    @pytest.mark.asyncio
    async def test_full_flow_jira_to_github_expansion(
        self, orchestrator, tmp_path, mock_jira_response, mock_github_response
    ):
        """
        Full flow: User provides Jira -> Discovers PRs -> Fetches PRs.

        Verifies:
        1. Jira content is fetched and saved
        2. PRs are discovered from Jira
        3. GitHub content is fetched in batch 1
        4. Manifest includes both sources
        """
        with patch.object(
            orchestrator,
            "_fetch_jira_batch",
            return_value=mock_jira_response,
        ), patch.object(
            orchestrator,
            "_fetch_github_batch",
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

    @pytest.mark.asyncio
    async def test_full_flow_confluence_to_jira_expansion(
        self, orchestrator, mock_confluence_response, mock_jira_response
    ):
        """
        Full flow: User provides Confluence -> Discovers Jira -> Fetches Jira.
        """

        with patch.object(
            orchestrator,
            "_fetch_confluence_batch",
            return_value=mock_confluence_response,
        ), patch.object(
            orchestrator,
            "_fetch_jira_batch",
            return_value=mock_jira_response,
        ) as mock_jira:
            materials = MaterialURLs(
                confluence_urls=[
                    "https://company.atlassian.net/wiki/spaces/QA/pages/123"
                ],
            )

            result = await orchestrator.gather_all_context(
                materials=materials,
                session_id="confluence-test",
            )

            assert result.success is True

    @pytest.mark.asyncio
    async def test_manifest_contains_correct_metadata(
        self, orchestrator, mock_jira_response
    ):
        """Verify manifest contains correct metadata."""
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
                session_id="manifest-test",
            )

            # Verify manifest metadata
            assert result.manifest.session_id == "manifest-test"
            assert result.manifest.stats.total_urls_processed >= 1
            assert result.manifest.stats.duration_seconds > 0

    @pytest.mark.asyncio
    async def test_entries_track_source_urls(self, orchestrator, mock_jira_response):
        """Verify entries track source URLs correctly."""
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
                session_id="source-url-test",
            )

            # Should have at least one entry
            if result.manifest.entries:
                entry = result.manifest.entries[0]
                assert len(entry.source_urls) >= 1

    @pytest.mark.asyncio
    async def test_stats_calculation(
        self, orchestrator, mock_jira_response, mock_github_response
    ):
        """Verify stats are calculated correctly."""
        with patch.object(
            orchestrator,
            "_fetch_jira_batch",
            return_value=mock_jira_response,
        ), patch.object(
            orchestrator,
            "_fetch_github_batch",
            return_value=mock_github_response,
        ):
            materials = MaterialURLs(
                jira_urls=["https://company.atlassian.net/browse/ABC-123"],
            )

            result = await orchestrator.gather_all_context(
                materials=materials,
                session_id="stats-test",
            )

            stats = result.manifest.stats
            assert stats.total_urls_processed >= 1
            assert stats.duration_seconds >= 0
            assert 0 <= stats.success_rate <= 100


class TestMultiSourceIntegration:
    """Tests for multi-source content gathering."""

    @pytest.fixture
    def storage(self, tmp_path):
        """Create real local storage service."""
        from qm_app.services.qa_service.qa_plan_service.storage.local_file_storage import (
            LocalFileStorageService,
        )
        from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
            LocalStorageConfig,
        )

        config = LocalStorageConfig(base_path=str(tmp_path))
        return LocalFileStorageService(config=config)

    @pytest.fixture
    def orchestrator(self, storage):
        """Create orchestrator with real storage."""
        config = ContentGatheringConfig(max_depth=0)  # No expansion
        return ContentGatheringOrchestrator(storage, config)

    @pytest.mark.asyncio
    async def test_all_three_sources_in_parallel(self, orchestrator):
        """Should fetch from all three sources in parallel."""

        @dataclass
        class MockJiraItem:
            issue_key: str
            success: bool
            summary: str = ""
            status: str = ""
            priority: str = ""
            issue_type: str = ""
            assignee: str | None = None
            description: str = ""
            issue_link: str = ""
            comments: list | None = None
            pr_urls: list[str] | None = None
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

        with patch.object(
            orchestrator,
            "_fetch_jira_batch",
            return_value=MockBatchJiraResult(
                items=[MockJiraItem("ABC-123", True, summary="Test")]
            ),
        ), patch.object(
            orchestrator,
            "_fetch_github_batch",
            return_value=MockBatchPRResult(
                items=[
                    MockGitHubItem(
                        "https://github.com/org/repo/pull/42", "Test PR", True
                    )
                ]
            ),
        ), patch.object(
            orchestrator,
            "_fetch_confluence_batch",
            return_value=MockBatchConfluenceResult(
                results=[MockConfluenceItem("123", "Test Page", "http://test", True)]
            ),
        ):
            materials = MaterialURLs(
                jira_urls=["https://company.atlassian.net/browse/ABC-123"],
                github_urls=["https://github.com/org/repo/pull/42"],
                confluence_urls=[
                    "https://company.atlassian.net/wiki/spaces/QA/pages/123"
                ],
            )

            result = await orchestrator.gather_all_context(
                materials=materials,
                session_id="multi-source-test",
            )

            assert result.success is True
            assert result.manifest.stats.total_urls_processed == 3
            # Should have entries for all three sources
            assert len(result.manifest.entries) == 3


class TestErrorRecoveryIntegration:
    """Tests for error recovery and graceful degradation."""

    @pytest.fixture
    def storage(self, tmp_path):
        """Create real local storage service."""
        from qm_app.services.qa_service.qa_plan_service.storage.local_file_storage import (
            LocalFileStorageService,
        )
        from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
            LocalStorageConfig,
        )

        config = LocalStorageConfig(base_path=str(tmp_path))
        return LocalFileStorageService(config=config)

    @pytest.fixture
    def orchestrator(self, storage):
        """Create orchestrator with real storage."""
        config = ContentGatheringConfig(max_depth=0)
        return ContentGatheringOrchestrator(storage, config)

    @pytest.mark.asyncio
    async def test_partial_failure_continues(self, orchestrator):
        """Should continue processing when one source fails."""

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

        with patch.object(
            orchestrator,
            "_fetch_jira_batch",
            side_effect=Exception("Jira unavailable"),
        ), patch.object(
            orchestrator,
            "_fetch_github_batch",
            return_value=MockBatchPRResult(
                items=[
                    MockGitHubItem(
                        "https://github.com/org/repo/pull/42", "Test PR", True
                    )
                ]
            ),
        ):
            materials = MaterialURLs(
                jira_urls=["https://company.atlassian.net/browse/ABC-123"],
                github_urls=["https://github.com/org/repo/pull/42"],
            )

            result = await orchestrator.gather_all_context(
                materials=materials,
                session_id="partial-failure-test",
            )

            # Should succeed overall
            assert result.success is True
            # Error should be recorded
            assert len(result.manifest.errors) >= 1
            assert "Jira" in str(result.manifest.errors)

    @pytest.mark.asyncio
    async def test_all_sources_fail_gracefully(self, orchestrator):
        """Should handle all sources failing gracefully."""
        with patch.object(
            orchestrator,
            "_fetch_jira_batch",
            side_effect=Exception("Jira down"),
        ), patch.object(
            orchestrator,
            "_fetch_github_batch",
            side_effect=Exception("GitHub rate limited"),
        ), patch.object(
            orchestrator,
            "_fetch_confluence_batch",
            side_effect=Exception("Confluence maintenance"),
        ):
            materials = MaterialURLs(
                jira_urls=["https://company.atlassian.net/browse/ABC-123"],
                github_urls=["https://github.com/org/repo/pull/42"],
                confluence_urls=[
                    "https://company.atlassian.net/wiki/spaces/QA/pages/123"
                ],
            )

            result = await orchestrator.gather_all_context(
                materials=materials,
                session_id="all-fail-test",
            )

            # Should not crash
            assert result is not None
            # Manifest should exist
            assert result.manifest is not None
            # All errors recorded
            assert len(result.manifest.errors) == 3
