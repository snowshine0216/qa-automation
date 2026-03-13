"""
Resilience tests for ContentGatheringOrchestrator.

These tests verify circuit breaker behavior, retry logic, and graceful degradation.

Design Reference: 2_3_CONTENT_GATHERING_ORCHESTRATOR_TDD_DESIGN.md - Section 8.4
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
    async def test_partial_success_continues_processing(self, orchestrator):
        """Partial failures should not stop entire process."""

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
        ), patch.object(
            orchestrator,
            "_fetch_confluence_batch",
            return_value=MockBatchConfluenceResult(
                results=[
                    MockConfluenceItem(
                        "123",
                        "Page",
                        "http://test",
                        True,
                        plain_text="Content",
                    )
                ]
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
        with patch.object(
            orchestrator,
            "_fetch_jira_batch",
            side_effect=Exception("All Jira instances unavailable"),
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

    @pytest.mark.asyncio
    async def test_timeout_handling(self, orchestrator):
        """Timeouts should be handled gracefully."""
        import asyncio

        async def slow_jira(*args):
            await asyncio.sleep(0.1)  # Small delay for test
            raise TimeoutError("Request timed out")

        with patch.object(
            orchestrator,
            "_fetch_jira_batch",
            side_effect=slow_jira,
        ):
            materials = MaterialURLs(
                jira_urls=["https://company.atlassian.net/browse/ABC-123"],
            )

            result = await orchestrator.gather_all_context(
                materials=materials,
                session_id="timeout-test",
            )

            assert result is not None
            assert result.manifest is not None
            # Timeout error should be recorded
            assert "timed out" in str(result.manifest.errors).lower() or len(result.manifest.errors) >= 1

    @pytest.mark.asyncio
    async def test_network_error_handling(self, orchestrator):
        """Network errors should be handled gracefully."""
        with patch.object(
            orchestrator,
            "_fetch_jira_batch",
            side_effect=ConnectionError("Network unreachable"),
        ):
            materials = MaterialURLs(
                jira_urls=["https://company.atlassian.net/browse/ABC-123"],
            )

            result = await orchestrator.gather_all_context(
                materials=materials,
                session_id="network-error-test",
            )

            assert result is not None
            assert result.manifest is not None
            assert len(result.manifest.errors) >= 1

    @pytest.mark.asyncio
    async def test_empty_response_handling(self, orchestrator):
        """Empty responses should be handled gracefully."""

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
        class MockBatchResult:
            items: list[MockJiraItem]
            total_requested: int = 0
            successful_count: int = 0
            failed_count: int = 0

        with patch.object(
            orchestrator,
            "_fetch_jira_batch",
            return_value=MockBatchResult(items=[]),  # Empty response
        ):
            materials = MaterialURLs(
                jira_urls=["https://company.atlassian.net/browse/ABC-123"],
            )

            result = await orchestrator.gather_all_context(
                materials=materials,
                session_id="empty-response-test",
            )

            assert result.success is True
            assert result.manifest is not None


class TestBatchExpansionResilience:
    """Tests for resilience during batch expansion."""

    @pytest.fixture
    def mock_storage(self):
        """Create mock storage."""
        storage = AsyncMock()
        storage.save_artifact = AsyncMock(return_value="test/path.md")
        return storage

    @pytest.fixture
    def config(self):
        """Create test config."""
        return ContentGatheringConfig(max_depth=2)

    @pytest.fixture
    def orchestrator(self, mock_storage, config):
        """Create orchestrator."""
        return ContentGatheringOrchestrator(mock_storage, config)

    @pytest.mark.asyncio
    async def test_expansion_batch_failure_doesnt_break_result(self, orchestrator):
        """Failure in expansion batch should not break overall result."""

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
        class MockBatchResult:
            items: list[MockJiraItem]
            total_requested: int = 1
            successful_count: int = 1
            failed_count: int = 0
            all_pr_urls: list[str] | None = None

        github_call_count = {"count": 0}

        async def failing_github(*args):
            github_call_count["count"] += 1
            raise Exception("GitHub failed in expansion batch")

        with patch.object(
            orchestrator,
            "_fetch_jira_batch",
            return_value=MockBatchResult(
                items=[
                    MockJiraItem(
                        "ABC-123",
                        True,
                        pr_urls=["https://github.com/org/repo/pull/42"],
                    )
                ],
                all_pr_urls=["https://github.com/org/repo/pull/42"],
            ),
        ), patch.object(
            orchestrator,
            "_fetch_github_batch",
            side_effect=failing_github,
        ):
            materials = MaterialURLs(
                jira_urls=["https://company.atlassian.net/browse/ABC-123"],
            )

            result = await orchestrator.gather_all_context(
                materials=materials,
                session_id="expansion-failure-test",
            )

            # Should succeed - batch 0 (Jira) succeeded
            assert result.success is True
            # GitHub error should be recorded
            assert len(result.manifest.errors) >= 1
            # At least batch 0 data should be available
            assert result.manifest.stats.batches_executed >= 1


class TestConcurrentRequestsResilience:
    """Tests for resilience with concurrent requests."""

    @pytest.fixture
    def mock_storage(self):
        """Create mock storage."""
        storage = AsyncMock()
        storage.save_artifact = AsyncMock(return_value="test/path.md")
        return storage

    @pytest.fixture
    def config(self):
        """Create test config."""
        return ContentGatheringConfig(max_depth=0)

    @pytest.fixture
    def orchestrator(self, mock_storage, config):
        """Create orchestrator."""
        return ContentGatheringOrchestrator(mock_storage, config)

    @pytest.mark.asyncio
    async def test_mixed_success_and_failure_in_batch(self, orchestrator):
        """Mixed success and failure in same batch should be handled."""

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
            total_requested: int = 2
            successful_count: int = 1
            failed_count: int = 1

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
            total_requested: int = 2
            successful_count: int = 1
            failed_count: int = 1

        with patch.object(
            orchestrator,
            "_fetch_jira_batch",
            return_value=MockBatchJiraResult(
                items=[
                    MockJiraItem("ABC-123", True, summary="Success"),
                    MockJiraItem(
                        "ABC-124", False, error_message="Not found"
                    ),
                ]
            ),
        ), patch.object(
            orchestrator,
            "_fetch_github_batch",
            return_value=MockBatchPRResult(
                items=[
                    MockGitHubItem(
                        "https://github.com/org/repo/pull/42", "PR 1", True
                    ),
                    MockGitHubItem(
                        "https://github.com/org/repo/pull/43",
                        "PR 2",
                        False,
                        error_message="Access denied",
                    ),
                ]
            ),
        ):
            materials = MaterialURLs(
                jira_urls=[
                    "https://company.atlassian.net/browse/ABC-123",
                    "https://company.atlassian.net/browse/ABC-124",
                ],
                github_urls=[
                    "https://github.com/org/repo/pull/42",
                    "https://github.com/org/repo/pull/43",
                ],
            )

            result = await orchestrator.gather_all_context(
                materials=materials,
                session_id="mixed-result-test",
            )

            assert result.success is True
            # Successful items should be tracked
            assert result.manifest.stats.successful_fetches >= 1
