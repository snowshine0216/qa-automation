"""
Unit Tests for QA Defects Service - Standard Tools

Tests for the Phase 2 function tools that wrap Jira and GitHub services.
Each test mocks the underlying service to avoid external API calls.

Design Reference: docs/2_DESIGN_TOOLS.md - Testing Strategy
"""


import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from dataclasses import dataclass
from typing import List, Optional

from qm_app.services.qa_service.qa_defects_service.models.qa_defects_tool_models import (
    JiraContentItem,
    BatchJiraContentResult,
    GitHubPRItem,
    BatchPRResult,
)
from qm_app.services.shared.tool_helpers import invoke_tool


# =============================================================================
# TEST FIXTURES AND HELPERS
# =============================================================================


# =============================================================================
# TESTS: fetch_defect_context_tool (Unified Context)
# =============================================================================


class TestFetchDefectContextTool:
    """
    Tests for fetch_defect_context_tool.

    Design Reference: docs/2_1_DESIGN_TOOLS_REFACTOR_UNIFIED_CONTEXT.md - Section 6
    """

    @pytest.mark.asyncio
    async def test_fetch_defect_context_basic_join(self):
        """Test basic 1:1 join of issue to PR."""
        with patch(
            "qm_app.services.qa_service.qa_defects_service.tools.standard_tools.batch_extract_jira_content",
            new_callable=AsyncMock,
        ) as mock_jira_content, patch(
            "qm_app.services.qa_service.qa_defects_service.tools.standard_tools.fetch_multiple_prs",
            new_callable=AsyncMock,
        ) as mock_fetch_prs:
            # Arrange - Mock Jira response
            mock_jira_content.return_value = BatchJiraContentResult(
                items=[
                    JiraContentItem(
                        issue_key="BCDA-001",
                        summary="Test Issue",
                        description="Description",
                        status="Open",
                        priority="High",
                        issue_link="https://jira.example.com/browse/BCDA-001",
                        comments=["Comment 1"],
                        pr_urls=["https://github.com/org/repo/pull/123"],
                        success=True,
                    )
                ],
                total_requested=1,
                successful_count=1,
                failed_count=0,
                success=True,
            )

            # Arrange - Mock PR response
            mock_fetch_prs.return_value = BatchPRResult(
                items=[
                    GitHubPRItem(
                        pr_url="https://github.com/org/repo/pull/123",
                        title="Fix bug",
                        body="Description",
                        state="merged",
                        additions=100,
                        deletions=20,
                        changed_files=5,
                        changed_files_details=[],
                        commits_summary=[],
                        comments_summary="",
                        merged=True,
                        excluded=False,
                        success=True,
                    )
                ],
                total_requested=1,
                successful_count=1,
                failed_count=0,
                excluded_count=0,
                success=True,
            )

            # Act
            from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
                fetch_defect_context,
            )

            result = await fetch_defect_context(
                issue_keys=["BCDA-001"]
            )

            # Assert unified structure
            assert result.success is True
            assert len(result.items) == 1
            assert result.items[0].issue.issue_key == "BCDA-001"
            assert len(result.items[0].related_prs) == 1
            assert result.items[0].related_prs[0].pr_url == "https://github.com/org/repo/pull/123"
            assert result.total_unique_prs_fetched == 1
            assert result.total_pr_associations == 1

    @pytest.mark.asyncio
    async def test_fetch_defect_context_one_to_many(self):
        """Test 1:N join where one issue has multiple PRs."""
        with patch(
            "qm_app.services.qa_service.qa_defects_service.tools.standard_tools.batch_extract_jira_content",
            new_callable=AsyncMock,
        ) as mock_jira_content, patch(
            "qm_app.services.qa_service.qa_defects_service.tools.standard_tools.fetch_multiple_prs",
            new_callable=AsyncMock,
        ) as mock_fetch_prs:
            # Arrange
            mock_jira_content.return_value = BatchJiraContentResult(
                items=[
                    JiraContentItem(
                        issue_key="BCDA-001",
                        summary="Test Issue",
                        description="",
                        status="Open",
                        priority="High",
                        issue_link="https://jira.example.com",
                        comments=[],
                        pr_urls=[
                            "https://github.com/org/repo/pull/123",
                            "https://github.com/org/repo/pull/124"
                        ],
                        success=True,
                    )
                ],
                total_requested=1,
                successful_count=1,
                failed_count=0,
                success=True,
            )

            mock_fetch_prs.return_value = BatchPRResult(
                items=[
                    GitHubPRItem(pr_url="https://github.com/org/repo/pull/123", title="PR 1", success=True),
                    GitHubPRItem(pr_url="https://github.com/org/repo/pull/124", title="PR 2", success=True)
                ],
                total_requested=2,
                successful_count=2,
                failed_count=0,
                excluded_count=0,
                success=True,
            )

            # Act
            from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
                fetch_defect_context,
            )

            result = await fetch_defect_context(
                issue_keys=["BCDA-001"]
            )

            # Assert
            assert len(result.items) == 1
            assert len(result.items[0].related_prs) == 2
            assert result.total_unique_prs_fetched == 2
            assert result.total_pr_associations == 2
            assert result.avg_prs_per_issue == 2.0
            assert result.max_prs_per_issue == 2

    @pytest.mark.asyncio
    async def test_fetch_defect_context_shared_pr(self):
        """Test N:1 join where multiple issues share the same PR."""
        with patch(
            "qm_app.services.qa_service.qa_defects_service.tools.standard_tools.batch_extract_jira_content",
            new_callable=AsyncMock,
        ) as mock_jira_content, patch(
            "qm_app.services.qa_service.qa_defects_service.tools.standard_tools.fetch_multiple_prs",
            new_callable=AsyncMock,
        ) as mock_fetch_prs:
            # Arrange - Two issues, both referencing the same PR
            mock_jira_content.return_value = BatchJiraContentResult(
                items=[
                    JiraContentItem(
                        issue_key="BCDA-001",
                        summary="Issue 1",
                        description="",
                        pr_urls=["https://github.com/org/repo/pull/123"],
                        success=True,
                    ),
                    JiraContentItem(
                        issue_key="BCDA-002",
                        summary="Issue 2",
                        description="",
                        pr_urls=["https://github.com/org/repo/pull/123"],
                        success=True,
                    )
                ],
                total_requested=2,
                successful_count=2,
                failed_count=0,
                success=True,
            )

            # Only ONE unique PR should be fetched
            mock_fetch_prs.return_value = BatchPRResult(
                items=[
                    GitHubPRItem(pr_url="https://github.com/org/repo/pull/123", title="Shared PR", success=True)
                ],
                total_requested=1,
                successful_count=1,
                failed_count=0,
                excluded_count=0,
                success=True,
            )

            # Act
            from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
                fetch_defect_context,
            )

            result = await fetch_defect_context(
                issue_keys=["BCDA-001", "BCDA-002"]
            )

            # Assert
            assert len(result.items) == 2
            assert result.total_unique_prs_fetched == 1  # Only 1 unique PR fetched
            assert result.total_pr_associations == 2      # But 2 associations (one per issue)

            # Both issues should have the same PR in their related_prs
            assert result.items[0].related_prs[0].pr_url == "https://github.com/org/repo/pull/123"
            assert result.items[1].related_prs[0].pr_url == "https://github.com/org/repo/pull/123"

    @pytest.mark.asyncio
    async def test_fetch_defect_context_no_prs(self):
        """Test issue with no associated PRs."""
        with patch(
            "qm_app.services.qa_service.qa_defects_service.tools.standard_tools.batch_extract_jira_content",
            new_callable=AsyncMock,
        ) as mock_jira_content:
            # Arrange
            mock_jira_content.return_value = BatchJiraContentResult(
                items=[
                    JiraContentItem(
                        issue_key="BCDA-001",
                        summary="Issue with no PRs",
                        description="",
                        pr_urls=[],  # No PRs
                        success=True,
                    )
                ],
                total_requested=1,
                successful_count=1,
                failed_count=0,
                success=True,
            )

            # Act
            from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
                fetch_defect_context,
            )

            result = await fetch_defect_context(
                issue_keys=["BCDA-001"]
            )

            # Assert
            assert len(result.items) == 1
            assert len(result.items[0].related_prs) == 0
            assert result.total_unique_prs_fetched == 0
            assert result.total_pr_associations == 0

    @pytest.mark.asyncio
    async def test_fetch_defect_context_partial_pr_failure(self):
        """Test graceful handling when some PRs fail to fetch."""
        with patch(
            "qm_app.services.qa_service.qa_defects_service.tools.standard_tools.batch_extract_jira_content",
            new_callable=AsyncMock,
        ) as mock_jira_content, patch(
            "qm_app.services.qa_service.qa_defects_service.tools.standard_tools.fetch_multiple_prs",
            new_callable=AsyncMock,
        ) as mock_fetch_prs:
            # Arrange
            mock_jira_content.return_value = BatchJiraContentResult(
                items=[
                    JiraContentItem(
                        issue_key="BCDA-001",
                        summary="Test Issue",
                        description="",
                        pr_urls=[
                            "https://github.com/org/repo/pull/123",
                            "https://github.com/org/repo/pull/999"  # This one will fail
                        ],
                        success=True,
                    )
                ],
                total_requested=1,
                successful_count=1,
                failed_count=0,
                success=True,
            )

            # PR 999 failed to fetch
            mock_fetch_prs.return_value = BatchPRResult(
                items=[
                    GitHubPRItem(pr_url="https://github.com/org/repo/pull/123", title="Success PR", success=True),
                    GitHubPRItem(pr_url="https://github.com/org/repo/pull/999", success=False, error_message="Not found")
                ],
                total_requested=2,
                successful_count=1,
                failed_count=1,
                excluded_count=0,
                success=True,  # Batch succeeds even if individual items fail
            )

            # Act
            from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
                fetch_defect_context,
            )

            result = await fetch_defect_context(
                issue_keys=["BCDA-001"]
            )

            # Assert - Should only include successful PR
            assert len(result.items[0].related_prs) == 1
            assert result.items[0].related_prs[0].pr_url == "https://github.com/org/repo/pull/123"
            assert len(result.items[0].failed_pr_urls) == 1
            assert "https://github.com/org/repo/pull/999" in result.items[0].failed_pr_urls
            assert result.total_failed_prs == 1

    @pytest.mark.asyncio
    async def test_fetch_defect_context_include_prs_false(self):
        """Test Jira-only fetch when include_prs=False."""
        with patch(
            "qm_app.services.qa_service.qa_defects_service.tools.standard_tools.batch_extract_jira_content",
            new_callable=AsyncMock,
        ) as mock_jira_content, patch(
            "qm_app.services.qa_service.qa_defects_service.tools.standard_tools.fetch_multiple_prs",
            new_callable=AsyncMock,
        ) as mock_fetch_prs:
            # Arrange
            mock_jira_content.return_value = BatchJiraContentResult(
                items=[
                    JiraContentItem(
                        issue_key="BCDA-001",
                        summary="Test Issue",
                        description="",
                        pr_urls=["https://github.com/org/repo/pull/123"],
                        success=True,
                    )
                ],
                total_requested=1,
                successful_count=1,
                failed_count=0,
                success=True,
            )

            # Act
            from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
                fetch_defect_context,
            )

            result = await fetch_defect_context(
                issue_keys=["BCDA-001"],
                include_prs=False  # Explicitly disable PR fetching
            )

            # Assert - PR tool should NOT be called
            mock_fetch_prs.assert_not_called()
            assert len(result.items) == 1
            assert len(result.items[0].related_prs) == 0  # No PRs joined
            assert result.total_unique_prs_fetched == 0

    @pytest.mark.asyncio
    async def test_fetch_defect_context_empty_issue_list(self):
        """Test with empty issue list returns empty result."""
        from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
            fetch_defect_context,
        )

        result = await fetch_defect_context(issue_keys=[])

        assert result.success is True
        assert result.total_requested == 0
        assert result.items == []

    @pytest.mark.asyncio
    async def test_fetch_defect_context_jira_failure(self):
        """Test handling when Jira fetch fails."""
        with patch(
            "qm_app.services.qa_service.qa_defects_service.tools.standard_tools.batch_extract_jira_content",
            new_callable=AsyncMock,
        ) as mock_jira_content:
            # Arrange
            mock_jira_content.return_value = BatchJiraContentResult(
                items=[],
                total_requested=1,
                successful_count=0,
                failed_count=1,
                success=False,
                error_message="Jira service unavailable"
            )

            # Act
            from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
                fetch_defect_context_tool,
            )

            result = await invoke_tool(
                fetch_defect_context_tool, issue_keys=["BCDA-001"]
            )

            # Assert
            assert result.success is False
            assert "Jira fetch failed" in result.error_message
            assert result.failed_count == 1

    @pytest.mark.asyncio
    async def test_fetch_defect_context_model_properties(self):
        """Test DefectContextItem and BatchDefectContextResult properties."""
        from qm_app.services.qa_service.qa_defects_service.models.qa_defects_tool_models import (
            DefectContextItem,
            BatchDefectContextResult,
        )

        # Create context item with PRs
        context_with_prs = DefectContextItem(
            issue=JiraContentItem(issue_key="BCDA-001", summary="Test", success=True),
            related_prs=[
                GitHubPRItem(pr_url="https://github.com/org/repo/pull/123", success=True),
                GitHubPRItem(pr_url="https://github.com/org/repo/pull/124", success=True),
            ],
            failed_pr_urls=["https://github.com/org/repo/pull/999"],
            success=True,
        )

        # Create context item without PRs
        context_no_prs = DefectContextItem(
            issue=JiraContentItem(issue_key="BCDA-002", summary="Test 2", success=True),
            related_prs=[],
            success=True,
        )

        # Create failed context
        context_failed = DefectContextItem(
            issue=JiraContentItem(issue_key="BCDA-003", summary="", success=False, error_message="Failed"),
            related_prs=[],
            success=False,
            error_message="Failed",
        )

        # Test DefectContextItem properties
        assert context_with_prs.has_prs is True
        assert context_with_prs.pr_count == 2
        assert context_with_prs.has_failed_prs is True
        assert context_no_prs.has_prs is False
        assert context_no_prs.pr_count == 0
        assert context_no_prs.has_failed_prs is False

        # Test BatchDefectContextResult
        batch_result = BatchDefectContextResult(
            items=[context_with_prs, context_no_prs, context_failed],
            total_requested=3,
            successful_count=2,
            failed_count=1,
            total_unique_prs_fetched=2,
            total_pr_associations=2,
            total_failed_prs=1,
            avg_prs_per_issue=0.67,
            max_prs_per_issue=2,
            success=True,
        )

        assert len(batch_result.successful_items) == 2
        assert len(batch_result.failed_items) == 1

        # Test get_context_by_issue_key
        ctx = batch_result.get_context_by_issue_key("BCDA-001")
        assert ctx is not None
        assert ctx.issue.issue_key == "BCDA-001"

        missing_ctx = batch_result.get_context_by_issue_key("NOT-EXISTS")
        assert missing_ctx is None


# =============================================================================
# TESTS: Helper Functions for fetch_defect_context_tool
# =============================================================================


class TestFetchDefectContextHelpers:
    """Tests for helper functions used by fetch_defect_context_tool."""

    def test_extract_all_pr_urls_deduplication(self):
        """Test that _extract_all_pr_urls deduplicates while preserving order."""
        from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
            _extract_all_pr_urls,
        )

        jira_items = [
            JiraContentItem(
                issue_key="BCDA-001",
                summary="Issue 1",
                pr_urls=["https://github.com/org/repo/pull/123", "https://github.com/org/repo/pull/124"],
                success=True,
            ),
            JiraContentItem(
                issue_key="BCDA-002",
                summary="Issue 2",
                pr_urls=["https://github.com/org/repo/pull/123"],  # Duplicate
                success=True,
            ),
            JiraContentItem(
                issue_key="BCDA-003",
                summary="Issue 3 (failed)",
                pr_urls=["https://github.com/org/repo/pull/999"],
                success=False,  # Failed issue should be skipped
            ),
        ]

        result = _extract_all_pr_urls(jira_items)

        assert len(result) == 2  # Only 2 unique URLs from successful items
        assert result[0] == "https://github.com/org/repo/pull/123"  # Order preserved
        assert result[1] == "https://github.com/org/repo/pull/124"

    def test_build_pr_lookup_map(self):
        """Test that _build_pr_lookup_map separates success/failure correctly."""
        from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
            _build_pr_lookup_map,
        )

        pr_items = [
            GitHubPRItem(pr_url="https://github.com/org/repo/pull/123", title="PR 1", success=True),
            GitHubPRItem(pr_url="https://github.com/org/repo/pull/456", title="PR 2", success=True),
            GitHubPRItem(pr_url="https://github.com/org/repo/pull/999", success=False, error_message="Not found", title=""),
        ]

        pr_map, failed_urls = _build_pr_lookup_map(pr_items)

        assert len(pr_map) == 2
        assert "https://github.com/org/repo/pull/123" in pr_map
        assert "https://github.com/org/repo/pull/456" in pr_map
        assert len(failed_urls) == 1
        assert "https://github.com/org/repo/pull/999" in failed_urls

    def test_join_prs_to_issue(self):
        """Test that _join_prs_to_issue correctly matches PRs to issues."""
        from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
            _join_prs_to_issue,
        )

        jira_item = JiraContentItem(
            issue_key="BCDA-001",
            summary="Test Issue",
            pr_urls=[
                "https://github.com/org/repo/pull/123",
                "https://github.com/org/repo/pull/999",  # Will be in failed set
                "https://github.com/org/repo/pull/888",  # Not in either set
            ],
            success=True,
        )

        pr_map = {
            "https://github.com/org/repo/pull/123": GitHubPRItem(
                pr_url="https://github.com/org/repo/pull/123",
                title="PR 1",
                success=True,
            ),
        }
        failed_urls = {"https://github.com/org/repo/pull/999"}

        related_prs, failed_prs = _join_prs_to_issue(
            jira_item, pr_map, failed_urls, include_prs=True
        )

        assert len(related_prs) == 1
        assert related_prs[0].pr_url == "https://github.com/org/repo/pull/123"
        assert len(failed_prs) == 1
        assert "https://github.com/org/repo/pull/999" in failed_prs

    def test_join_prs_to_issue_when_include_prs_false(self):
        """Test that _join_prs_to_issue returns empty when include_prs=False."""
        from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
            _join_prs_to_issue,
        )

        jira_item = JiraContentItem(
            issue_key="BCDA-001",
            summary="Test Issue",
            pr_urls=["https://github.com/org/repo/pull/123"],
            success=True,
        )

        pr_map = {
            "https://github.com/org/repo/pull/123": {"pr_url": "...", "success": True},
        }

        related_prs, failed_prs = _join_prs_to_issue(
            jira_item, pr_map, set(), include_prs=False  # Disabled
        )

        assert len(related_prs) == 0
        assert len(failed_prs) == 0

    def test_calculate_join_statistics(self):
        """Test that _calculate_join_statistics computes correctly."""
        from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
            _calculate_join_statistics,
        )
        from qm_app.services.qa_service.qa_defects_service.models.qa_defects_tool_models import (
            DefectContextItem,
        )

        unified_items = [
            DefectContextItem(
                issue=JiraContentItem(issue_key="BCDA-001", summary="", success=True),
                related_prs=[
                    GitHubPRItem(pr_url="...", success=True),
                    GitHubPRItem(pr_url="...", success=True),
                ],
                success=True,
            ),
            DefectContextItem(
                issue=JiraContentItem(issue_key="BCDA-002", summary="", success=True),
                related_prs=[
                    GitHubPRItem(pr_url="...", success=True),
                ],
                success=True,
            ),
            DefectContextItem(
                issue=JiraContentItem(issue_key="BCDA-003", summary="", success=True),
                related_prs=[],
                success=True,
            ),
        ]

        total_assoc, avg, max_prs = _calculate_join_statistics(
            unified_items, {}, set()
        )

        assert total_assoc == 3  # 2 + 1 + 0
        assert avg == 1.0  # (2+1+0)/3
        assert max_prs == 2


class TestNormalizeToolResult:
    """
    Tests for normalize_tool_result helper function.

    This function is critical because on_invoke_tool returns different types
    depending on the context:
    - JSON string when invoked through agent framework
    - Pydantic model when called directly in production
    """

    def test_normalize_json_string(self):
        """Test normalization of JSON string input."""
        from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
            normalize_tool_result,
        )

        json_str = '{"success": true, "items": []}'
        result = normalize_tool_result(json_str)

        assert isinstance(result, dict)
        assert result["success"] is True
        assert result["items"] == []

    def test_normalize_pydantic_model(self):
        """Test normalization of Pydantic model input (production behavior)."""
        from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
            normalize_tool_result,
        )

        # This simulates production behavior where on_invoke_tool returns
        # a Pydantic model directly instead of a JSON string
        pydantic_model = BatchJiraContentResult(
            items=[
                JiraContentItem(
                    issue_key="BCDA-001",
                    summary="Test",
                    success=True,
                )
            ],
            total_requested=1,
            successful_count=1,
            failed_count=0,
            success=True,
        )

        result = normalize_tool_result(pydantic_model)

        assert isinstance(result, dict)
        assert result["success"] is True
        assert len(result["items"]) == 1
        assert result["items"][0]["issue_key"] == "BCDA-001"

    def test_normalize_dict(self):
        """Test normalization of dict input (already normalized)."""
        from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
            normalize_tool_result,
        )

        dict_input = {"success": True, "items": []}
        result = normalize_tool_result(dict_input)

        assert isinstance(result, dict)
        assert result is dict_input  # Should return same object

    def test_normalize_unexpected_type_raises_error(self):
        """Test that unexpected types raise TypeError."""
        from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
            normalize_tool_result,
        )

        with pytest.raises(TypeError) as exc_info:
            normalize_tool_result(12345)  # Invalid type

        assert "Unexpected tool result type" in str(exc_info.value)


class TestFetchDefectContextToolPydanticReturn:
    """
    Regression tests for fetch_defect_context_tool when on_invoke_tool
    returns Pydantic models (production behavior).

    This class exists because the bug 'BatchJiraContentResult' object has
    no attribute 'get' was caused by mocking on_invoke_tool to return JSON
    strings, while in production it returns Pydantic models.
    """

    @pytest.mark.asyncio
    async def test_fetch_defect_context_pydantic_jira_return(self):
        """
        Test that fetch_defect_context_tool handles Pydantic model return
        from batch_extract_jira_content_tool (simulates production).
        """
        with patch(
            "qm_app.services.qa_service.qa_defects_service.tools.standard_tools.batch_extract_jira_content",
            new_callable=AsyncMock,
        ) as mock_jira_content, patch(
            "qm_app.services.qa_service.qa_defects_service.tools.standard_tools.fetch_multiple_prs",
            new_callable=AsyncMock,
        ) as mock_fetch_prs:
            # Arrange - Return PYDANTIC MODEL (not JSON string) - production behavior
            mock_jira_content.return_value = BatchJiraContentResult(
                items=[
                    JiraContentItem(
                        issue_key="BCDA-001",
                        summary="Test Issue",
                        description="Description",
                        status="Open",
                        priority="High",
                        issue_link="https://jira.example.com/browse/BCDA-001",
                        comments=["Comment 1"],
                        pr_urls=["https://github.com/org/repo/pull/123"],
                        success=True,
                    )
                ],
                total_requested=1,
                successful_count=1,
                failed_count=0,
                success=True,
            )

            # Arrange - Return PYDANTIC MODEL for PRs as well
            mock_fetch_prs.return_value = BatchPRResult(
                items=[
                    GitHubPRItem(
                        pr_url="https://github.com/org/repo/pull/123",
                        title="Fix bug",
                        body="Description",
                        state="merged",
                        additions=100,
                        deletions=20,
                        changed_files=5,
                        changed_files_details=[],
                        commits_summary=[],
                        comments_summary="",
                        merged=True,
                        excluded=False,
                        success=True,
                    )
                ],
                total_requested=1,
                successful_count=1,
                failed_count=0,
                excluded_count=0,
                success=True,
            )

            # Act
            from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
                fetch_defect_context_tool,
            )

            result = await invoke_tool(
                fetch_defect_context_tool, issue_keys=["BCDA-001"]
            )

            # Assert - Should work correctly with Pydantic models
            assert result.success is True
            assert len(result.items) == 1
            assert result.items[0].issue.issue_key == "BCDA-001"
            assert len(result.items[0].related_prs) == 1
            assert result.items[0].related_prs[0].pr_url == "https://github.com/org/repo/pull/123"
