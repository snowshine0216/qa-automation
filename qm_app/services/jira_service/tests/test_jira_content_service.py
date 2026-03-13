"""
Unit tests for JiraContentService.

Tests content extraction and summarization functionality.
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from qm_app.services.jira_service.jira_content_service import (
    JiraContentService,
    combine_comments_text,
    filter_successful_extractions,
    partition_results
)
from qm_app.services.jira_service.models.jira_content_models import (
    JiraContentExtraction,
    JiraContentSummary,
    BatchExtractionResult,
    BatchSummarizationResult
)
from qm_app.services.jira_service.models.jira_issue_model import JiraIssue, JiraComment


class TestHelperFunctions:
    """Test helper utility functions."""

    def test_combine_comments_text_empty(self):
        """Test combining empty comment list."""
        result = combine_comments_text([])
        assert result == ""

    def test_combine_comments_text_single(self):
        """Test combining single comment."""
        comments = [
            JiraComment(id="1", body="Test comment", author="John Doe")
        ]
        result = combine_comments_text(comments)
        assert "Comment 1 (by John Doe):" in result
        assert "Test comment" in result

    def test_combine_comments_text_multiple(self):
        """Test combining multiple comments."""
        comments = [
            JiraComment(id="1", body="First comment", author="John"),
            JiraComment(id="2", body="Second comment", author="Jane")
        ]
        result = combine_comments_text(comments)
        assert "Comment 1 (by John):" in result
        assert "Comment 2 (by Jane):" in result
        assert "---" in result  # Separator

    def test_filter_successful_extractions(self):
        """Test filtering successful extractions."""
        results = [
            JiraContentExtraction(
                issue_key="TEST-1",
                summary="Test",
                description="Desc",
                comments=[],
                pr_urls=[],
                success=True
            ),
            JiraContentExtraction(
                issue_key="TEST-2",
                summary="Test",
                description="Desc",
                comments=[],
                pr_urls=[],
                success=False,
                error_message="Error"
            )
        ]
        successful = filter_successful_extractions(results)
        assert len(successful) == 1
        assert successful[0].issue_key == "TEST-1"

    def test_partition_results(self):
        """Test partitioning results into successful and failed."""
        results = [
            JiraContentExtraction(
                issue_key="TEST-1",
                summary="Test",
                description="Desc",
                comments=[],
                pr_urls=[],
                success=True
            ),
            JiraContentExtraction(
                issue_key="TEST-2",
                summary="Test",
                description="Desc",
                comments=[],
                pr_urls=[],
                success=False,
                error_message="Error"
            ),
            JiraContentExtraction(
                issue_key="TEST-3",
                summary="Test",
                description="Desc",
                comments=[],
                pr_urls=[],
                success=True
            )
        ]
        successful, failed = partition_results(results)
        assert len(successful) == 2
        assert len(failed) == 1
        assert successful[0].issue_key == "TEST-1"
        assert failed[0].issue_key == "TEST-2"


class TestJiraContentExtractionEnhancedFields:
    """Tests for enhanced JiraContentExtraction fields."""

    def test_new_fields_have_defaults(self):
        """Test that new fields have sensible defaults for backward compatibility."""
        # Create with minimal required fields
        extraction = JiraContentExtraction(
            issue_key="TEST-001",
            summary="Test",
            description="Desc",
            comments=[],
            pr_urls=[],
            success=True,
        )

        # All new fields should have defaults
        assert extraction.status is None
        assert extraction.priority is None
        assert extraction.assignee is None
        assert extraction.reporter is None
        assert extraction.fix_versions == []
        assert extraction.labels == []
        assert extraction.resolution is None
        assert extraction.issue_type is None
        assert extraction.components == []

    def test_new_fields_populated(self):
        """Test that new fields can be populated."""
        extraction = JiraContentExtraction(
            issue_key="TEST-001",
            summary="Test",
            description="Desc",
            comments=[],
            pr_urls=[],
            success=True,
            status="Open",
            priority="P1",
            assignee="john.doe",
            reporter="jane.smith",
            fix_versions=["2024.1"],
            labels=["ready"],
            resolution=None,
            issue_type="Bug",
            components=["API"],
        )

        assert extraction.status == "Open"
        assert extraction.priority == "P1"
        assert extraction.assignee == "john.doe"
        assert extraction.reporter == "jane.smith"
        assert extraction.fix_versions == ["2024.1"]
        assert extraction.labels == ["ready"]
        assert extraction.issue_type == "Bug"
        assert extraction.components == ["API"]


class TestJiraContentExtraction:
    """Test content extraction functions."""

    @pytest.mark.asyncio
    async def test_extract_single_issue_success(self):
        """Test successful single issue extraction."""
        service = JiraContentService()

        # Mock the get_issue_data_async method
        mock_issue = JiraIssue(
            key="BCVE-5106",
            id="12345",
            summary="Test Issue",
            description="Test description",
            comments=[
                JiraComment(id="1", body="Test comment", author="John")
            ]
        )

        with patch.object(service, 'get_issue_data_async', return_value=mock_issue):
            result = await service.extract_jira_content_async("BCVE-5106")

        assert result.success is True
        assert result.issue_key == "BCVE-5106"
        assert result.summary == "Test Issue"
        assert result.description == "Test description"
        assert len(result.comments) == 1

    @pytest.mark.asyncio
    async def test_extract_single_issue_not_found(self):
        """Test extraction when issue not found."""
        service = JiraContentService()

        with patch.object(service, 'get_issue_data_async', return_value=None):
            result = await service.extract_jira_content_async("INVALID-123")

        assert result.success is False
        assert "not found" in result.error_message

    @pytest.mark.asyncio
    async def test_extract_with_pr_extraction(self):
        """Test extraction with PR URL extraction."""
        service = JiraContentService()

        # Mock issue with PR URLs in comments
        mock_issue = JiraIssue(
            key="BCVE-5106",
            id="12345",
            summary="Test Issue",
            description="Test description",
            comments=[
                JiraComment(
                    id="1",
                    body="Fixed in https://github.com/org/repo/pull/123",
                    author="John"
                )
            ]
        )

        with patch.object(service, 'get_issue_data_async', return_value=mock_issue):
            with patch('qm_app.services.jira_service.jira_content_service.GitHubPRService.extract_github_prs_from_comments',
                       return_value=["https://github.com/org/repo/pull/123"]):
                result = await service.extract_jira_content_async(
                    "BCVE-5106",
                    extract_prs=True
                )

        assert result.success is True
        assert len(result.pr_urls) == 1
        assert "github.com" in result.pr_urls[0]

    @pytest.mark.asyncio
    async def test_extract_batch_partial_success(self):
        """Test batch extraction with some failures."""
        service = JiraContentService()

        async def mock_get_issue(issue_key, fetch_comments=False, options=None):
            if issue_key == "VALID-1":
                return JiraIssue(
                    key="VALID-1",
                    id="1",
                    summary="Valid Issue",
                    description="Description"
                )
            return None  # Simulate not found

        with patch.object(service, 'get_issue_data_async', side_effect=mock_get_issue):
            result = await service.extract_jira_content_batch_async(
                issue_keys=["VALID-1", "INVALID-1"],
                concurrency_limit=2
            )

        assert result.total_issues == 2
        assert result.successful_count == 1
        assert result.failed_count == 1


class TestJiraContentSummarization:
    """Test content summarization functions."""

    @pytest.mark.asyncio
    async def test_summarize_single_issue_success(self):
        """Test successful single issue summarization."""
        service = JiraContentService()

        # Mock content
        content = JiraContentExtraction(
            issue_key="BCVE-5106",
            summary="Test Issue",
            description="Test description",
            comments=[],
            pr_urls=[],
            success=True
        )

        # Mock LLM response
        mock_llm_result = {
            "description_summary": "Summary of the issue",
            "key_points": ["Point 1", "Point 2"]
        }

        with patch.object(service.llm_service, 'async_cached_chain_invoke',
                          return_value=mock_llm_result):
            with patch.object(service.prompt_service, 'load_prompt_template',
                              return_value=Mock()):
                result = await service.summarize_jira_content_async(content)

        assert result.success is True
        assert result.issue_key == "BCVE-5106"
        assert result.description_summary == "Summary of the issue"
        assert len(result.key_points) == 2

    @pytest.mark.asyncio
    async def test_summarize_failed_extraction(self):
        """Test summarization of failed extraction."""
        service = JiraContentService()

        # Mock failed content
        content = JiraContentExtraction(
            issue_key="BCVE-5106",
            summary="Test Issue",
            description="",
            comments=[],
            pr_urls=[],
            success=False,
            error_message="Extraction failed"
        )

        result = await service.summarize_jira_content_async(content)

        assert result.success is False
        assert "Cannot summarize failed extraction" in result.error_message


class TestCompositeFunctions:
    """Test composite pipeline functions."""

    @pytest.mark.asyncio
    async def test_complete_pipeline_without_prs(self):
        """Test complete extraction and summarization pipeline without PRs."""
        service = JiraContentService()

        # Mock extraction
        mock_extraction = JiraContentExtraction(
            issue_key="BCVE-5106",
            summary="Test Issue",
            description="Test description",
            comments=[],
            pr_urls=[],
            success=True
        )

        # Mock summarization
        mock_summary = JiraContentSummary(
            issue_key="BCVE-5106",
            issue_summary="Test Issue",
            description_summary="Summary",
            success=True
        )

        with patch.object(service, 'extract_jira_content_async',
                          return_value=mock_extraction):
            with patch.object(service, 'summarize_jira_content_async',
                              return_value=mock_summary):
                jira_summary, pr_summaries = await service.extract_and_summarize_jira_content_async(
                    issue_key="BCVE-5106",
                    include_pr_summaries=False
                )

        assert jira_summary.success is True
        assert len(pr_summaries) == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
