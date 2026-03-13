"""
Unit Tests for QA Defects Orchestration - Phase 3.5: Per-Defect Summarization

Tests for DefectAnalyzerAgent, analyze_single_defect, and analyze_defects_phase.

Design Reference: docs/7_TDD_PHASE_35_ANALYZE.md
"""

import asyncio
import json
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze import (
    AnalyzeResult,
    analyze_single_defect,
    analyze_defects_parallel,
    analyze_defects_phase,
    format_context_for_llm,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
    DefectSummary,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_tool_models import (
    DefectContextItem,
    JiraContentItem,
    GitHubPRItem,
    BatchDefectContextResult,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_config_models import (
    QADefectsOrchestrationConfig,
)


# =============================================================================
# Test Fixtures
# =============================================================================


@pytest.fixture
def sample_jira_content() -> JiraContentItem:
    """Create sample JiraContentItem with all metadata fields."""
    return JiraContentItem(
        issue_key="BCDA-7997",
        summary="Fix critical performance issue",
        description="API experiencing slow response times under load. Users report timeouts.",
        status="In Progress",
        priority="High",
        issue_link="https://jira.example.com/browse/BCDA-7997",
        comments=["Blocking release", "Check DB queries", "Need to optimize indexes"],
        pr_urls=["https://github.com/org/repo/pull/123"],
        success=True,
        # === New metadata fields ===
        assignee="john.doe",
        reporter="jane.smith",
        fix_versions=["2024.2"],
        labels=["performance", "critical"],
        resolution="",
        issue_type="Bug",
        components=["API", "Database"],
    )


@pytest.fixture
def sample_pr() -> GitHubPRItem:
    """Create sample GitHubPRItem."""
    return GitHubPRItem(
        pr_url="https://github.com/org/repo/pull/123",
        title="Fix slow queries",
        body="Optimizes database queries",
        state="open",
        additions=150,
        deletions=30,
        changed_files=5,
        changed_files_details=[
            "- src/db/queries.py (modified): +100/-20",
            "- src/api/handlers.py (modified): +50/-10",
        ],
        commits_summary=["Commit abc123: Optimize query execution"],
        success=True,
    )


@pytest.fixture
def sample_context_item(sample_jira_content, sample_pr) -> DefectContextItem:
    """Create sample DefectContextItem."""
    return DefectContextItem(
        issue=sample_jira_content,
        related_prs=[sample_pr],
        failed_pr_urls=[],
        success=True,
    )


@pytest.fixture
def sample_context_item_no_prs(sample_jira_content) -> DefectContextItem:
    """Create DefectContextItem with no PRs."""
    return DefectContextItem(
        issue=sample_jira_content,
        related_prs=[],
        failed_pr_urls=[],
        success=True,
    )


@pytest.fixture
def sample_context_item_with_failed_prs(sample_jira_content, sample_pr) -> DefectContextItem:
    """Create DefectContextItem with failed PRs."""
    return DefectContextItem(
        issue=sample_jira_content,
        related_prs=[sample_pr],
        failed_pr_urls=["https://github.com/org/repo/pull/456"],
        success=True,
    )


@pytest.fixture
def sample_batch_result(sample_context_item) -> BatchDefectContextResult:
    """Create sample BatchDefectContextResult."""
    return BatchDefectContextResult(
        items=[sample_context_item],
        total_requested=1,
        successful_count=1,
        failed_count=0,
        success=True,
    )


@pytest.fixture
def mock_defect_summary() -> DefectSummary:
    """Create mock DefectSummary for agent response (with all metadata fields)."""
    return DefectSummary(
        issue_key="BCDA-7997",
        issue_link="https://jira.example.com/browse/BCDA-7997",
        title="Fix critical performance issue",
        status="In Progress",
        priority="High",
        # === New metadata fields ===
        assignee="john.doe",
        reporter="jane.smith",
        fix_versions=["2024.2"],
        labels=["performance", "critical"],
        resolution="",
        issue_type="Bug",
        components=["API", "Database"],
        # === LLM-generated analysis ===
        risk_level="HIGH",
        risk_reasoning="Critical issue with large changes affecting core API",
        issue_summary="API slow response under load, users report timeouts",
        code_change_summary="Optimized queries, added indexes",
        areas_to_explore=["Load testing", "Database monitoring"],
        test_suggestions=["Test concurrent users", "Monitor query times"],
        pr_count=1,
        has_failed_prs=False,
    )


@pytest.fixture
def default_orch_config() -> QADefectsOrchestrationConfig:
    """Create QADefectsOrchestrationConfig with default values for testing."""
    return QADefectsOrchestrationConfig(
        categorize_threshold=20,
        schema_sample_threshold=200,
        classification_batch_size=100,
        classify_max_concurrency=5,
        analyze_max_concurrency=10,
        analyze_timeout_seconds=30,
        synthesis_chunk_size=10,
        synthesis_max_chunks=20,
        synthesis_max_categories_parallel=5,
        # Phase 3.5: LLM Input Truncation Limits
        analyze_max_description_chars=2000,
        analyze_max_comments=10,
        analyze_max_pr_files=20,
    )


@pytest.fixture
def custom_orch_config() -> QADefectsOrchestrationConfig:
    """Create QADefectsOrchestrationConfig with custom values for testing truncation."""
    return QADefectsOrchestrationConfig(
        categorize_threshold=20,
        schema_sample_threshold=200,
        classification_batch_size=100,
        classify_max_concurrency=5,
        analyze_max_concurrency=5,  # Reduced for testing
        analyze_timeout_seconds=15,  # Reduced for testing
        synthesis_chunk_size=10,
        synthesis_max_chunks=20,
        synthesis_max_categories_parallel=5,
        # Phase 3.5: Custom truncation limits for testing
        analyze_max_description_chars=500,  # Custom smaller limit
        analyze_max_comments=3,  # Custom smaller limit
        analyze_max_pr_files=5,  # Custom smaller limit
    )


# =============================================================================
# Tests: format_context_for_llm (Pure Function)
# =============================================================================


class TestFormatContextForLlm:
    """Tests for format_context_for_llm pure function."""

    def test_happy_path(self, sample_context_item, default_orch_config):
        """Test formatting context with MINIMAL fields for LLM."""
        result = format_context_for_llm(sample_context_item, default_orch_config)

        assert isinstance(result, str)
        data = json.loads(result)

        # Verify minimal issue fields
        assert data["issue"]["issue_key"] == "BCDA-7997"
        assert data["issue"]["summary"] == "Fix critical performance issue"
        assert "description" in data["issue"]
        assert "comments" in data["issue"]

        # Verify metadata fields are EXCLUDED from LLM input
        assert "status" not in data["issue"]
        assert "priority" not in data["issue"]
        assert "assignee" not in data["issue"]
        assert "reporter" not in data["issue"]
        assert "fix_versions" not in data["issue"]
        assert "labels" not in data["issue"]
        assert "resolution" not in data["issue"]
        assert "issue_type" not in data["issue"]
        assert "components" not in data["issue"]

        # Verify minimal PR fields
        assert len(data["prs"]) == 1
        assert "title" in data["prs"][0]
        assert "changed_files_details" in data["prs"][0]

        # Verify PR metadata is EXCLUDED
        assert "pr_url" not in data["prs"][0]
        assert "body" not in data["prs"][0]
        assert "state" not in data["prs"][0]
        assert "additions" not in data["prs"][0]
        assert "deletions" not in data["prs"][0]
        assert "commits_summary" not in data["prs"][0]

        # Verify failed_prs is EXCLUDED from minimal format
        assert "failed_prs" not in data

    def test_truncates_long_description(self, sample_jira_content, sample_pr, custom_orch_config):
        """Test that long description is truncated."""
        # Create issue with very long description
        sample_jira_content_dict = sample_jira_content.model_dump()
        sample_jira_content_dict["description"] = "x" * 5000
        jira_item = JiraContentItem(**sample_jira_content_dict)

        context = DefectContextItem(
            issue=jira_item,
            related_prs=[sample_pr],
            success=True,
        )

        result = format_context_for_llm(context, custom_orch_config)
        data = json.loads(result)

        # Should be truncated to custom limit (500 chars)
        assert len(data["issue"]["description"]) == 500

    def test_truncates_comments(self, sample_jira_content, sample_pr, custom_orch_config):
        """Test that comments are truncated to max_comments."""
        # Create issue with many comments
        sample_jira_content_dict = sample_jira_content.model_dump()
        sample_jira_content_dict["comments"] = [f"Comment {i}" for i in range(10)]
        jira_item = JiraContentItem(**sample_jira_content_dict)

        context = DefectContextItem(
            issue=jira_item,
            related_prs=[sample_pr],
            success=True,
        )

        result = format_context_for_llm(context, custom_orch_config)
        data = json.loads(result)

        # Should be truncated to custom limit (3 comments)
        assert len(data["issue"]["comments"]) == 3

    def test_truncates_pr_files(self, sample_jira_content, custom_orch_config):
        """Test that PR file details are truncated."""
        # Create PR with many file changes
        pr = GitHubPRItem(
            pr_url="https://github.com/org/repo/pull/123",
            title="Large PR",
            changed_files_details=[f"- file{i}.py" for i in range(30)],
            success=True,
        )

        context = DefectContextItem(
            issue=sample_jira_content,
            related_prs=[pr],
            success=True,
        )

        result = format_context_for_llm(context, custom_orch_config)
        data = json.loads(result)

        # Should be truncated to custom limit (5 files)
        assert len(data["prs"][0]["changed_files_details"]) == 5

    def test_empty_prs(self, sample_jira_content, default_orch_config):
        """Test context with no PRs."""
        context = DefectContextItem(
            issue=sample_jira_content,
            related_prs=[],
            success=True,
        )

        result = format_context_for_llm(context, default_orch_config)
        data = json.loads(result)

        assert data["prs"] == []

    def test_empty_description(self, sample_jira_content, default_orch_config):
        """Test context with empty description."""
        sample_jira_content_dict = sample_jira_content.model_dump()
        sample_jira_content_dict["description"] = ""
        jira_item = JiraContentItem(**sample_jira_content_dict)

        context = DefectContextItem(
            issue=jira_item,
            related_prs=[],
            success=True,
        )

        result = format_context_for_llm(context, default_orch_config)
        data = json.loads(result)

        assert data["issue"]["description"] == ""

    def test_empty_comments(self, sample_jira_content, default_orch_config):
        """Test context with no comments."""
        sample_jira_content_dict = sample_jira_content.model_dump()
        sample_jira_content_dict["comments"] = []
        jira_item = JiraContentItem(**sample_jira_content_dict)

        context = DefectContextItem(
            issue=jira_item,
            related_prs=[],
            success=True,
        )

        result = format_context_for_llm(context, default_orch_config)
        data = json.loads(result)

        assert data["issue"]["comments"] == []

    def test_failed_prs_not_in_llm_input(
        self, sample_context_item_with_failed_prs, default_orch_config
    ):
        """Test that failed PR URLs are NOT included in LLM input (but tracked in context)."""
        result = format_context_for_llm(sample_context_item_with_failed_prs, default_orch_config)
        data = json.loads(result)

        # failed_prs is tracked in context but NOT sent to LLM
        assert "failed_prs" not in data
        # The context still has the info for has_failed_prs computation
        assert sample_context_item_with_failed_prs.has_failed_prs is True


# =============================================================================
# Tests: analyze_single_defect
# =============================================================================


class TestAnalyzeSingleDefect:
    """Tests for analyze_single_defect function."""

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.Runner")
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.create_defect_analyzer_agent")
    async def test_happy_path(
        self,
        mock_create_agent,
        mock_runner,
        sample_context_item,
        mock_defect_summary,
        default_orch_config,
    ):
        """Test analyzing single defect returns DefectSummary."""
        # Arrange
        mock_agent = MagicMock()
        mock_create_agent.return_value = mock_agent
        mock_runner.run = AsyncMock(return_value=MagicMock(final_output=mock_defect_summary))

        # Act
        result = await analyze_single_defect(
            sample_context_item, focus_context=None, orch_config=default_orch_config
        )

        # Assert
        assert isinstance(result, DefectSummary)
        assert result.issue_key == "BCDA-7997"
        assert result.risk_level == "HIGH"
        mock_create_agent.assert_called_once_with(focus_context=None)

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.Runner")
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.create_defect_analyzer_agent")
    async def test_with_focus_context(
        self,
        mock_create_agent,
        mock_runner,
        sample_context_item,
        mock_defect_summary,
        default_orch_config,
    ):
        """Test that focus_context is passed to agent factory."""
        mock_agent = MagicMock()
        mock_create_agent.return_value = mock_agent
        mock_runner.run = AsyncMock(return_value=MagicMock(final_output=mock_defect_summary))

        await analyze_single_defect(
            sample_context_item, focus_context="performance", orch_config=default_orch_config
        )

        mock_create_agent.assert_called_once_with(focus_context="performance")

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.Runner")
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.create_defect_analyzer_agent")
    async def test_preserves_metadata(
        self,
        mock_create_agent,
        mock_runner,
        sample_context_item,
        mock_defect_summary,
        default_orch_config,
    ):
        """Test that metadata from context is preserved in result."""
        mock_runner.run = AsyncMock(return_value=MagicMock(final_output=mock_defect_summary))

        result = await analyze_single_defect(
            sample_context_item, focus_context=None, orch_config=default_orch_config
        )

        # Metadata should match input context, not LLM output
        assert result.issue_key == sample_context_item.issue.issue_key
        assert result.issue_link == sample_context_item.issue.issue_link
        assert result.status == sample_context_item.issue.status
        assert result.priority == sample_context_item.issue.priority
        assert result.assignee == sample_context_item.issue.assignee
        assert result.reporter == sample_context_item.issue.reporter
        assert result.fix_versions == sample_context_item.issue.fix_versions
        assert result.labels == sample_context_item.issue.labels
        assert result.resolution == sample_context_item.issue.resolution
        assert result.issue_type == sample_context_item.issue.issue_type
        assert result.components == sample_context_item.issue.components
        assert result.pr_count == len(sample_context_item.related_prs)

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.Runner")
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.create_defect_analyzer_agent")
    async def test_no_prs_pr_count_zero(
        self,
        mock_create_agent,
        mock_runner,
        sample_context_item_no_prs,
        mock_defect_summary,
        default_orch_config,
    ):
        """Test that pr_count is 0 when there are no PRs."""
        mock_runner.run = AsyncMock(return_value=MagicMock(final_output=mock_defect_summary))

        result = await analyze_single_defect(
            sample_context_item_no_prs, focus_context=None, orch_config=default_orch_config
        )

        assert result.pr_count == 0
        assert result.has_failed_prs is False

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.Runner")
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.create_defect_analyzer_agent")
    async def test_has_failed_prs_flag(
        self,
        mock_create_agent,
        mock_runner,
        sample_context_item_with_failed_prs,
        mock_defect_summary,
        default_orch_config,
    ):
        """Test that has_failed_prs is True when there are failed PRs."""
        mock_runner.run = AsyncMock(return_value=MagicMock(final_output=mock_defect_summary))

        result = await analyze_single_defect(
            sample_context_item_with_failed_prs,
            focus_context=None,
            orch_config=default_orch_config,
        )

        assert result.has_failed_prs is True

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.Runner")
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.create_defect_analyzer_agent")
    async def test_agent_failure(
        self,
        mock_create_agent,
        mock_runner,
        sample_context_item,
        default_orch_config,
    ):
        """Test that agent failures are propagated."""
        mock_runner.run = AsyncMock(side_effect=Exception("LLM API error"))

        with pytest.raises(Exception, match="LLM API error"):
            await analyze_single_defect(
                sample_context_item, focus_context=None, orch_config=default_orch_config
            )


# =============================================================================
# Tests: analyze_defects_parallel
# =============================================================================


class TestAnalyzeDefectsParallel:
    """Tests for analyze_defects_parallel function."""

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.analyze_single_defect")
    async def test_success(
        self, mock_analyze, sample_context_item, mock_defect_summary, default_orch_config
    ):
        """Test parallel analysis of multiple defects."""
        mock_analyze.return_value = mock_defect_summary
        items = [sample_context_item, sample_context_item, sample_context_item]

        results = await analyze_defects_parallel(
            items, focus_context=None, orch_config=default_orch_config
        )

        assert len(results) == 3
        assert mock_analyze.call_count == 3

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.analyze_single_defect")
    async def test_partial_failure(
        self, mock_analyze, sample_context_item, mock_defect_summary, default_orch_config
    ):
        """Test that partial failures return successful results."""
        # First call succeeds, second fails, third succeeds
        mock_analyze.side_effect = [
            mock_defect_summary,
            Exception("Failed"),
            mock_defect_summary,
        ]
        items = [sample_context_item] * 3

        results = await analyze_defects_parallel(
            items, focus_context=None, orch_config=default_orch_config
        )

        assert len(results) == 2  # Only successful ones

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.analyze_single_defect")
    async def test_all_fail(self, mock_analyze, sample_context_item, default_orch_config):
        """Test that complete failure returns empty list."""
        mock_analyze.side_effect = Exception("All failed")
        items = [sample_context_item] * 3

        results = await analyze_defects_parallel(
            items, focus_context=None, orch_config=default_orch_config
        )

        assert len(results) == 0

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.analyze_single_defect")
    async def test_empty_list(self, mock_analyze, default_orch_config):
        """Test empty input returns empty output."""
        results = await analyze_defects_parallel(
            [], focus_context=None, orch_config=default_orch_config
        )

        assert results == []
        mock_analyze.assert_not_called()

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.analyze_single_defect")
    async def test_single_item(
        self, mock_analyze, sample_context_item, mock_defect_summary, default_orch_config
    ):
        """Test single item (no parallelism needed)."""
        mock_analyze.return_value = mock_defect_summary

        results = await analyze_defects_parallel(
            [sample_context_item], focus_context=None, orch_config=default_orch_config
        )

        assert len(results) == 1

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.analyze_single_defect")
    async def test_respects_concurrency(
        self, mock_analyze, sample_context_item, mock_defect_summary, custom_orch_config
    ):
        """Test that concurrency limit is respected."""
        # Track concurrent executions
        concurrent_count = 0
        max_concurrent = 0

        async def tracked_analyze(*args, **kwargs):
            nonlocal concurrent_count, max_concurrent
            concurrent_count += 1
            max_concurrent = max(max_concurrent, concurrent_count)
            await asyncio.sleep(0.01)  # Simulate work
            concurrent_count -= 1
            return mock_defect_summary

        mock_analyze.side_effect = tracked_analyze
        items = [sample_context_item] * 10

        # custom_orch_config has max_concurrency=5
        await analyze_defects_parallel(
            items, focus_context=None, orch_config=custom_orch_config
        )

        assert max_concurrent <= 5

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.analyze_single_defect")
    async def test_timeout_handling(
        self, mock_analyze, sample_context_item, mock_defect_summary
    ):
        """Test that timeout is properly handled."""
        # Create config with very short timeout
        short_timeout_config = QADefectsOrchestrationConfig(
            categorize_threshold=20,
            schema_sample_threshold=200,
            classification_batch_size=100,
            classify_max_concurrency=5,
            analyze_max_concurrency=10,
            analyze_timeout_seconds=1,  # Very short timeout
            synthesis_chunk_size=10,
            synthesis_max_chunks=20,
            synthesis_max_categories_parallel=5,
            analyze_max_description_chars=2000,
            analyze_max_comments=10,
            analyze_max_pr_files=20,
        )

        async def slow_analyze(*args, **kwargs):
            await asyncio.sleep(5)  # Takes longer than timeout
            return mock_defect_summary

        mock_analyze.side_effect = slow_analyze

        results = await analyze_defects_parallel(
            [sample_context_item], focus_context=None, orch_config=short_timeout_config
        )

        # Should timeout and return empty (failure)
        assert len(results) == 0


# =============================================================================
# Tests: analyze_defects_phase
# =============================================================================


class TestAnalyzeDefectsPhase:
    """Tests for analyze_defects_phase function."""

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.analyze_defects_parallel")
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze._get_orchestration_config")
    async def test_success(
        self,
        mock_config,
        mock_parallel,
        sample_batch_result,
        mock_defect_summary,
        default_orch_config,
    ):
        """Test successful phase execution."""
        mock_config.return_value = default_orch_config
        mock_parallel.return_value = [mock_defect_summary]

        result = await analyze_defects_phase(sample_batch_result, focus_context=None)

        assert result.success is True
        assert len(result.summaries) == 1
        assert result.error is None

    @pytest.mark.asyncio
    async def test_empty_context(self):
        """Test phase with no successful items."""
        empty_result = BatchDefectContextResult(
            items=[],
            total_requested=0,
            successful_count=0,
            failed_count=0,
            success=True,
        )

        result = await analyze_defects_phase(empty_result, focus_context=None)

        assert result.success is False
        assert "No successful defect contexts" in result.error

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.analyze_defects_parallel")
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze._get_orchestration_config")
    async def test_all_analyses_fail(
        self,
        mock_config,
        mock_parallel,
        sample_batch_result,
        default_orch_config,
    ):
        """Test phase when all analyses fail."""
        mock_config.return_value = default_orch_config
        mock_parallel.return_value = []  # All failed

        result = await analyze_defects_phase(sample_batch_result, focus_context=None)

        assert result.success is False
        assert "All defect analyses failed" in result.error

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.analyze_defects_parallel")
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze._get_orchestration_config")
    async def test_passes_focus_context(
        self,
        mock_config,
        mock_parallel,
        sample_batch_result,
        mock_defect_summary,
        default_orch_config,
    ):
        """Test that focus_context is passed to parallel analysis."""
        mock_config.return_value = default_orch_config
        mock_parallel.return_value = [mock_defect_summary]

        await analyze_defects_phase(sample_batch_result, focus_context="mobile testing")

        mock_parallel.assert_called_once()
        call_kwargs = mock_parallel.call_args[1]
        assert call_kwargs["focus_context"] == "mobile testing"

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.analyze_defects_parallel")
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze._get_orchestration_config")
    async def test_partial_success(
        self,
        mock_config,
        mock_parallel,
        mock_defect_summary,
        default_orch_config,
        sample_context_item,
    ):
        """Test phase with partial success (some items succeed)."""
        # Create batch with multiple items
        batch_result = BatchDefectContextResult(
            items=[sample_context_item, sample_context_item, sample_context_item],
            total_requested=3,
            successful_count=3,
            failed_count=0,
            success=True,
        )

        mock_config.return_value = default_orch_config
        # Only 2 of 3 succeed
        mock_parallel.return_value = [mock_defect_summary, mock_defect_summary]

        result = await analyze_defects_phase(batch_result, focus_context=None)

        # Should still succeed with partial results
        assert result.success is True
        assert len(result.summaries) == 2

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.analyze_defects_parallel")
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze._get_orchestration_config")
    async def test_exception_handling(
        self,
        mock_config,
        mock_parallel,
        sample_batch_result,
        default_orch_config,
    ):
        """Test phase handles unexpected exceptions."""
        mock_config.return_value = default_orch_config
        mock_parallel.side_effect = Exception("Unexpected error")

        result = await analyze_defects_phase(sample_batch_result, focus_context=None)

        assert result.success is False
        assert "Defect analysis failed" in result.error

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze.analyze_defects_parallel")
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_analyze._get_orchestration_config")
    async def test_returns_immutable_tuple(
        self,
        mock_config,
        mock_parallel,
        sample_batch_result,
        mock_defect_summary,
        default_orch_config,
    ):
        """Test that summaries are returned as immutable tuple."""
        mock_config.return_value = default_orch_config
        mock_parallel.return_value = [mock_defect_summary]

        result = await analyze_defects_phase(sample_batch_result, focus_context=None)

        assert isinstance(result.summaries, tuple)

    @pytest.mark.asyncio
    async def test_only_processes_successful_items(self, sample_jira_content):
        """Test that only successful items are processed."""
        # Create batch with both successful and failed items
        failed_item = DefectContextItem(
            issue=sample_jira_content,
            related_prs=[],
            success=False,
            error_message="Failed to fetch",
        )
        successful_item = DefectContextItem(
            issue=sample_jira_content,
            related_prs=[],
            success=True,
        )

        batch_result = BatchDefectContextResult(
            items=[failed_item, successful_item],
            total_requested=2,
            successful_count=1,
            failed_count=1,
            success=True,
        )

        # Verify that successful_items property works correctly
        assert len(batch_result.successful_items) == 1
        assert batch_result.successful_items[0].success is True


# =============================================================================
# Tests: DefectAnalyzerAgent Factory
# =============================================================================


class TestDefectAnalyzerAgentFactory:
    """Tests for create_defect_analyzer_agent factory function."""

    @patch("qm_app.services.qa_service.qa_defects_service.sub_agents.defect_analyzer_agent.ensure_openai_client_initialized")
    @patch("qm_app.services.qa_service.qa_defects_service.sub_agents.defect_analyzer_agent.get_config_service")
    @patch("qm_app.services.qa_service.qa_defects_service.sub_agents.defect_analyzer_agent.Jinja2PromptTemplateService")
    @patch("qm_app.services.qa_service.qa_defects_service.sub_agents.defect_analyzer_agent.Agent")
    def test_creates_agent_with_correct_config(
        self, mock_agent, mock_template_service, mock_config_service, mock_ensure_client
    ):
        """Test that agent is created with correct configuration."""
        from qm_app.services.qa_service.qa_defects_service.sub_agents.defect_analyzer_agent import (
            create_defect_analyzer_agent,
        )

        # Mock configuration
        mock_config = MagicMock()
        mock_config.get_config.return_value = {
            "qa_defects": {
                "summarize": {"model": {"default": "openai/gpt-4o"}}
            }
        }
        mock_config_service.return_value = mock_config
        mock_template_service.load_jinja2_template.return_value = "System instructions"

        # Call factory
        create_defect_analyzer_agent(focus_context=None)

        # Verify client initialization
        mock_ensure_client.assert_called_once()

        # Verify Agent creation
        mock_agent.assert_called_once()
        call_kwargs = mock_agent.call_args[1]
        assert call_kwargs["name"] == "DefectAnalyzerAgent"
        assert call_kwargs["output_type"].__name__ == "DefectSummary"

    @patch("qm_app.services.qa_service.qa_defects_service.sub_agents.defect_analyzer_agent.ensure_openai_client_initialized")
    @patch("qm_app.services.qa_service.qa_defects_service.sub_agents.defect_analyzer_agent.get_config_service")
    @patch("qm_app.services.qa_service.qa_defects_service.sub_agents.defect_analyzer_agent.Jinja2PromptTemplateService")
    @patch("qm_app.services.qa_service.qa_defects_service.sub_agents.defect_analyzer_agent.Agent")
    def test_passes_focus_context_to_template(
        self, mock_agent, mock_template_service, mock_config_service, mock_ensure_client
    ):
        """Test that focus_context is passed to Jinja2 template."""
        from qm_app.services.qa_service.qa_defects_service.sub_agents.defect_analyzer_agent import (
            create_defect_analyzer_agent,
        )

        mock_config = MagicMock()
        mock_config.get_config.return_value = {
            "qa_defects": {
                "summarize": {"model": {"default": "openai/gpt-4o"}}
            }
        }
        mock_config_service.return_value = mock_config
        mock_template_service.load_jinja2_template.return_value = "System instructions"

        create_defect_analyzer_agent(focus_context="performance testing")

        # Verify template was called with focus_context
        mock_template_service.load_jinja2_template.assert_called_once()
        call_kwargs = mock_template_service.load_jinja2_template.call_args[1]
        assert call_kwargs["context"] == {"focus_context": "performance testing"}
