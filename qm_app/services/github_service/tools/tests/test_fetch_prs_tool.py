"""
Unit Tests for GitHub Service - Fetch PRs Tool
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from dataclasses import dataclass
from typing import List, Optional

from qm_app.services.github_service.tools.models import (
    GitHubPRItem,
    BatchPRResult,
)
from qm_app.services.github_service.tools.fetch_prs_tool import (
    fetch_multiple_prs,
    fetch_multiple_prs_tool,
)
from qm_app.services.shared.tool_helpers import invoke_tool


# =============================================================================
# TEST FIXTURES AND HELPERS
# =============================================================================


@dataclass
class MockGitHubPRData:
    """Mock for GitHubPRData from github_pr_service."""

    success: bool
    pr_url: str
    pr_title: Optional[str] = None
    pr_body: Optional[str] = None
    file_count: int = 0
    additions: int = 0
    deletions: int = 0
    error_message: Optional[str] = None
    # Enhanced fields for file changes and commits
    state: Optional[str] = None
    excluded: bool = False
    file_details: Optional[List] = None  # List[MockFileChangeData]
    commits: Optional[List] = None  # List[MockCommitActivityData]

    def to_text(self) -> str:
        """Generate text representation for chunking support."""
        lines = [f"PR: {self.pr_url}"]
        if self.pr_title:
            lines.append(f"Title: {self.pr_title}")
        if self.pr_body:
            lines.append(f"Body: {self.pr_body}")
        lines.append(f"Stats: +{self.additions}/-{self.deletions} in {self.file_count} files")
        return "\n".join(lines)


@dataclass
class MockFileChangeData:
    """Mock for FileChangeData from github_service.models."""

    filename: str
    status: str
    additions: int = 0
    deletions: int = 0
    patch_preview: Optional[str] = None

    def to_llm_summary(self, include_preview: bool = True) -> str:
        """Generate LLM-friendly summary matching FileChangeData.to_llm_summary()."""
        lines = [f"- {self.filename} ({self.status}): +{self.additions}/-{self.deletions}"]
        if include_preview and self.patch_preview:
            preview_lines = self.patch_preview.split("\n")[:5]
            lines.append("  Preview:\n  " + "\n  ".join(preview_lines))
        return "\n".join(lines)


@dataclass
class MockCommitActivityData:
    """Mock for CommitActivityData from github_service.models."""

    sha: str
    message: str
    date: str
    repo: str
    files_changed: int = 0
    additions: int = 0
    deletions: int = 0
    file_changes: tuple = ()

    def get_llm_summary(self, max_tokens: int = 2000) -> str:
        """Generate LLM-friendly summary matching CommitActivityData.get_llm_summary()."""
        lines = [f"Commit {self.sha}: {self.message}"]
        lines.append(f"Files: {self.files_changed}, +{self.additions}/-{self.deletions}")
        return "\n".join(lines)


# =============================================================================
# TESTS: fetch_multiple_prs_tool
# =============================================================================


class TestFetchMultiplePrsTool:
    """Tests for fetch_multiple_prs_tool."""

    @pytest.mark.asyncio
    async def test_fetch_success(self):
        """Test successful PR fetching."""
        with patch(
            "qm_app.services.github_service.github_pr_service.GitHubPRService"
        ) as MockService:
            # Arrange
            mock_pr_data = MockGitHubPRData(
                success=True,
                pr_url="https://github.com/org/repo/pull/123",
                pr_title="Fix critical bug",
                pr_body="Description of the fix",
                file_count=5,
                additions=100,
                deletions=20,
                state="open",
            )

            mock_instance = MagicMock()
            mock_instance.fetch_multiple_prs_async = AsyncMock(return_value=[mock_pr_data])
            MockService.return_value = mock_instance

            # Act
            result = await invoke_tool(
                fetch_multiple_prs_tool,
                pr_urls=["https://github.com/org/repo/pull/123"],
            )

            # Assert
            assert result.success is True
            assert result.total_requested == 1
            assert result.successful_count == 1
            assert result.failed_count == 0
            assert result.excluded_count == 0
            assert len(result.items) == 1
            assert result.items[0].pr_url == "https://github.com/org/repo/pull/123"
            assert result.items[0].title == "Fix critical bug"
            assert result.items[0].additions == 100
            assert result.items[0].deletions == 20
            assert result.items[0].changed_files == 5
            # Verify new enhanced fields are present
            assert result.items[0].state == "open"
            assert result.items[0].excluded is False
            assert result.items[0].changed_files_details == []
            assert result.items[0].commits_summary == []

    @pytest.mark.asyncio
    async def test_fetch_empty_list(self):
        """Test fetching with empty URL list."""
        result = await fetch_multiple_prs(pr_urls=[])

        assert result.success is True
        assert result.total_requested == 0
        assert result.items == []

    @pytest.mark.asyncio
    async def test_fetch_deduplicate_urls(self):
        """Test that duplicate URLs are deduplicated."""
        with patch(
            "qm_app.services.github_service.github_pr_service.GitHubPRService"
        ) as MockService:
            # Arrange
            mock_pr_data = MockGitHubPRData(
                success=True,
                pr_url="https://github.com/org/repo/pull/123",
                pr_title="Fix bug",
                state="open",
            )

            mock_instance = MagicMock()
            mock_instance.fetch_multiple_prs_async = AsyncMock(return_value=[mock_pr_data])
            MockService.return_value = mock_instance

            # Act
            result = await invoke_tool(
                fetch_multiple_prs_tool,
                pr_urls=[
                    "https://github.com/org/repo/pull/123",
                    "https://github.com/org/repo/pull/123",  # duplicate
                    "https://github.com/org/repo/pull/123",  # duplicate
                ],
            )

            # Assert
            assert result.total_requested == 1  # Only 1 unique URL
            # Verify service was called with correct parameters including file_changes_config
            call_args = mock_instance.fetch_multiple_prs_async.call_args
            assert call_args.kwargs["pr_urls"] == ["https://github.com/org/repo/pull/123"]
            assert call_args.kwargs["cache_enabled"] is False
            assert call_args.kwargs["file_changes_config"] is not None

    @pytest.mark.asyncio
    async def test_fetch_partial_failure(self):
        """Test fetching with some failed PRs."""
        with patch(
            "qm_app.services.github_service.github_pr_service.GitHubPRService"
        ) as MockService:
            # Arrange
            mock_pr_data = [
                MockGitHubPRData(
                    success=True,
                    pr_url="https://github.com/org/repo/pull/123",
                    pr_title="Fix bug",
                    state="open",
                ),
                MockGitHubPRData(
                    success=False,
                    pr_url="https://github.com/org/repo/pull/456",
                    error_message="PR not found",
                ),
            ]

            mock_instance = MagicMock()
            mock_instance.fetch_multiple_prs_async = AsyncMock(return_value=mock_pr_data)
            MockService.return_value = mock_instance

            # Act
            result = await fetch_multiple_prs(
                pr_urls=[
                    "https://github.com/org/repo/pull/123",
                    "https://github.com/org/repo/pull/456",
                ],
            )

            # Assert
            assert result.success is True  # Batch succeeded
            assert result.successful_count == 1
            assert result.failed_count == 1
            assert result.excluded_count == 0  # 1 success, 1 fail, 0 excluded
            assert len(result.items) == 2  # Both items (failed items are not excluded)
            assert result.items[0].success is True
            assert result.items[1].success is False
            assert "PR not found" in result.items[1].error_message

    @pytest.mark.asyncio
    async def test_fetch_service_error(self):
        """Test handling of complete service failure."""
        with patch(
            "qm_app.services.github_service.github_pr_service.GitHubPRService"
        ) as MockService:
            # Arrange
            mock_instance = MagicMock()
            mock_instance.fetch_multiple_prs_async = AsyncMock(
                side_effect=Exception("GitHub API error")
            )
            MockService.return_value = mock_instance

            # Act
            result = await fetch_multiple_prs(
                pr_urls=["https://github.com/org/repo/pull/123"],
            )

            # Assert
            assert result.success is False
            assert "Batch PR fetch failed" in result.error_message

    @pytest.mark.asyncio
    async def test_fetch_with_file_details(self):
        """Test that file change summaries are generated using to_llm_summary()."""
        with patch(
            "qm_app.services.github_service.github_pr_service.GitHubPRService"
        ) as MockService:
            # Arrange
            mock_file = MockFileChangeData(
                filename="src/api.py",
                status="modified",
                additions=25,
                deletions=10,
                patch_preview="@@ -1,5 +1,7 @@\n+import logging",
            )
            mock_pr_data = MockGitHubPRData(
                success=True,
                pr_url="https://github.com/org/repo/pull/123",
                pr_title="Fix bug",
                state="open",
                file_count=1,
                file_details=[mock_file],
            )

            mock_instance = MagicMock()
            mock_instance.fetch_multiple_prs_async = AsyncMock(return_value=[mock_pr_data])
            MockService.return_value = mock_instance

            # Act
            result = await fetch_multiple_prs(
                pr_urls=["https://github.com/org/repo/pull/123"],
            )

            # Assert
            assert result.success is True
            assert len(result.items[0].changed_files_details) == 1
            assert "src/api.py" in result.items[0].changed_files_details[0]
            assert "(modified)" in result.items[0].changed_files_details[0]
            assert "+25/-10" in result.items[0].changed_files_details[0]

    @pytest.mark.asyncio
    async def test_fetch_with_commit_summaries(self):
        """Test that commit summaries are generated using get_llm_summary()."""
        with patch(
            "qm_app.services.github_service.github_pr_service.GitHubPRService"
        ) as MockService:
            # Arrange
            mock_commit = MockCommitActivityData(
                sha="abc1234",
                message="Fix critical bug",
                date="2026-01-18T10:00:00Z",
                repo="org/repo",
                files_changed=3,
                additions=50,
                deletions=10,
            )
            mock_pr_data = MockGitHubPRData(
                success=True,
                pr_url="https://github.com/org/repo/pull/123",
                pr_title="Fix bug",
                state="merged",
                commits=[mock_commit],
            )

            mock_instance = MagicMock()
            mock_instance.fetch_multiple_prs_async = AsyncMock(return_value=[mock_pr_data])
            MockService.return_value = mock_instance

            # Act
            result = await fetch_multiple_prs(
                pr_urls=["https://github.com/org/repo/pull/123"],
            )

            # Assert
            assert result.success is True
            assert len(result.items[0].commits_summary) == 1
            assert "abc1234" in result.items[0].commits_summary[0]
            assert "Fix critical bug" in result.items[0].commits_summary[0]
            assert result.items[0].merged is True  # State "merged" should set merged=True

    @pytest.mark.asyncio
    async def test_fetch_excluded_author(self):
        """Test that PRs from excluded authors are marked as excluded."""
        with patch(
            "qm_app.services.github_service.github_pr_service.GitHubPRService"
        ) as MockService:
            # Arrange
            mock_pr_data = MockGitHubPRData(
                success=True,
                pr_url="https://github.com/org/repo/pull/123",
                pr_title="Automated update",
                state="open",
                excluded=True,  # Marked as excluded by service
                file_details=None,  # Not fetched for excluded authors
                commits=None,  # Not fetched for excluded authors
            )

            mock_instance = MagicMock()
            mock_instance.fetch_multiple_prs_async = AsyncMock(return_value=[mock_pr_data])
            MockService.return_value = mock_instance

            # Act
            result = await fetch_multiple_prs(
                pr_urls=["https://github.com/org/repo/pull/123"],
            )

            # Assert
            assert result.success is True
            assert result.successful_count == 1
            assert result.excluded_count == 1  # Excluded PRs are filtered out
            assert len(result.items) == 0  # Excluded PRs are not in items

    @pytest.mark.asyncio
    async def test_file_changes_config_passed_to_service(self):
        """Test that FileChangesFetchConfig with exclude_authors is passed to service."""
        with patch(
            "qm_app.services.github_service.github_pr_service.GitHubPRService"
        ) as MockService:
            # Arrange
            mock_instance = MagicMock()
            mock_instance.fetch_multiple_prs_async = AsyncMock(return_value=[])
            MockService.return_value = mock_instance

            # Act
            await fetch_multiple_prs(
                pr_urls=["https://github.com/org/repo/pull/123"],
            )

            # Assert config is passed with correct exclude_authors
            call_args = mock_instance.fetch_multiple_prs_async.call_args
            config = call_args.kwargs.get("file_changes_config")
            assert config is not None
            assert config.fetch_file_changes is True
            assert "pchen_mstr" in config.exclude_authors
            assert "jying_mstr" in config.exclude_authors

    @pytest.mark.asyncio
    async def test_raw_data_config_loaded_and_applied(self):
        """Test that QADefectsRawDataConfig is loaded from YAML and applied to PR items."""
        with patch(
            "qm_app.services.github_service.github_pr_service.GitHubPRService"
        ) as MockService, patch(
            "qm_app.services.github_service.tools.fetch_prs_tool.get_config_service"
        ) as MockConfigService:
            # Arrange - Mock config service to return custom raw_data settings
            mock_config_service = MagicMock()
            mock_config_service.get_config.return_value = {
                "qa_defects": {
                    "github": {
                        "file_changes": {},
                        "raw_data": {
                            "include_pr_data": True,
                            "compute_token_count": True,
                            "auto_chunk": False,  # Disable auto-chunk for simpler test
                            "max_chunk_tokens": 5000,
                        }
                    }
                }
            }
            MockConfigService.return_value = mock_config_service

            # Create mock PR data
            mock_pr_data = MockGitHubPRData(
                success=True,
                pr_url="https://github.com/org/repo/pull/123",
                pr_title="Test PR with raw data",
                pr_body="This PR tests raw data config",
                file_count=3,
                additions=50,
                deletions=10,
                state="open",
            )

            mock_instance = MagicMock()
            mock_instance.fetch_multiple_prs_async = AsyncMock(return_value=[mock_pr_data])
            MockService.return_value = mock_instance

            # Act
            result = await fetch_multiple_prs(
                pr_urls=["https://github.com/org/repo/pull/123"],
            )

            # Assert - Verify raw data was applied
            assert result.success is True
            assert len(result.items) == 1

            pr_item = result.items[0]
            # Verify pr_data reference was included (as per raw_data config)
            assert pr_item.pr_data is not None
            assert pr_item.pr_data.pr_url == "https://github.com/org/repo/pull/123"

            # Verify token count was computed (as per raw_data config)
            assert pr_item.raw_data_token_count is not None
            assert pr_item.raw_data_token_count > 0

            # Verify chunks were created (even without auto-chunk, should have base chunk)
            assert pr_item.raw_data_chunks is not None
            assert len(pr_item.raw_data_chunks) > 0


# =============================================================================
# TESTS: Tool Output Models
# =============================================================================


class TestToolOutputModels:
    """Tests for tool output model properties and methods."""

    def test_batch_pr_result_methods(self):
        """Test BatchPRResult helper methods."""
        result = BatchPRResult(
            items=[
                GitHubPRItem(
                    pr_url="https://github.com/org/repo/pull/123",
                    title="PR 1",
                    success=True,
                ),
                GitHubPRItem(
                    pr_url="https://github.com/org/repo/pull/456",
                    title="PR 2",
                    success=True,
                ),
            ],
            total_requested=2,
            successful_count=2,
        )

        # Test get_pr_by_url
        pr = result.get_pr_by_url("https://github.com/org/repo/pull/123")
        assert pr is not None
        assert pr.title == "PR 1"

        # Test to_url_map
        url_map = result.to_url_map()
        assert len(url_map) == 2
        assert "https://github.com/org/repo/pull/123" in url_map
        assert "https://github.com/org/repo/pull/456" in url_map
