"""
Unit Tests for QA Defects Orchestration Layer

Tests for the orchestration phases (Phase 1-3 and supporting models).
Phase 3.5-6 are stub implementations - tests are placeholders.

Design Reference: docs/5_DESIGN_ORCHESTRATOR.md - Section 6
"""

import pytest
from dataclasses import replace
from unittest.mock import AsyncMock, MagicMock, patch

from qm_app.services.qa_service.qa_defects_service.orchestration.models import (
    OrchestratorResult,
    PhaseContext,
)
from qm_app.services.qa_service.qa_defects_service.orchestration.phase_jql import (
    JqlResult,
    generate_jql_for_feature,
    handle_jql_phase,
)
from qm_app.services.qa_service.qa_defects_service.orchestration.phase_classify import (
    should_classify_defects,
)
from qm_app.services.qa_service.qa_defects_service.orchestration.phase_synthesize import (
    chunk_summaries,
)
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
    UserIntent,
    DefectSummary,
)


# =============================================================================
# Test OrchestratorResult Model
# =============================================================================


class TestOrchestratorResult:
    """Tests for OrchestratorResult dataclass."""

    def test_success_result_creation(self):
        """Test creating a successful OrchestratorResult."""
        result = OrchestratorResult(
            success=True,
            markdown_output="# Test Report",
        )

        assert result.success is True
        assert result.markdown_output == "# Test Report"
        assert result.error is None
        assert result.friendly_message is None

    def test_error_result_creation(self):
        """Test creating an error OrchestratorResult."""
        result = OrchestratorResult(
            success=False,
            error="Something went wrong",
            friendly_message="Please try again",
        )

        assert result.success is False
        assert result.error == "Something went wrong"
        assert result.friendly_message == "Please try again"
        assert result.report is None

    def test_result_is_immutable(self):
        """Test that OrchestratorResult is frozen (immutable)."""
        result = OrchestratorResult(success=True)

        with pytest.raises(AttributeError):
            result.success = False


# =============================================================================
# Test PhaseContext Model
# =============================================================================


class TestPhaseContext:
    """Tests for PhaseContext dataclass."""

    def test_default_context_creation(self):
        """Test creating PhaseContext with defaults."""
        ctx = PhaseContext(user_input="Analyze feature BCDA-7522")

        assert ctx.user_input == "Analyze feature BCDA-7522"
        assert ctx.intent is None
        assert ctx.jql is None
        assert ctx.issue_keys == ()
        assert ctx.context_result is None
        assert ctx.category_plan is None
        assert ctx.defect_summaries == ()
        assert ctx.focus_context is None

    def test_context_is_immutable(self):
        """Test that PhaseContext is frozen (immutable)."""
        ctx = PhaseContext(user_input="test")

        with pytest.raises(AttributeError):
            ctx.user_input = "modified"

    def test_context_replace_pattern(self):
        """Test using dataclasses.replace() for updates."""
        ctx = PhaseContext(user_input="test")

        # Create new context with updated field
        ctx2 = replace(ctx, jql="type = Defect")

        # Original is unchanged
        assert ctx.jql is None

        # New context has update
        assert ctx2.jql == "type = Defect"
        assert ctx2.user_input == "test"  # Preserved

    def test_context_replace_multiple_fields(self):
        """Test replacing multiple fields at once."""
        ctx = PhaseContext(user_input="test")

        intent = UserIntent(
            intent_type="FEATURE_ANALYSIS",
            issue_keys=["BCDA-7522"],
        )

        ctx2 = replace(
            ctx,
            intent=intent,
            focus_context="performance",
        )

        assert ctx2.intent == intent
        assert ctx2.focus_context == "performance"


# =============================================================================
# Test Phase 2: JQL Handling (Pure Functions)
# =============================================================================


class TestGenerateJqlForFeature:
    """Tests for generate_jql_for_feature pure function."""

    def test_feature_analysis_generates_jql(self):
        """Test JQL generation for FEATURE_ANALYSIS intent."""
        intent = UserIntent(
            intent_type="FEATURE_ANALYSIS",
            issue_keys=["BCDA-7522"],
            defect_scope="ALL",
        )

        jql = generate_jql_for_feature(intent)

        assert jql == 'type = Defect AND parent = "BCDA-7522"'

    def test_feature_analysis_open_scope(self):
        """Test JQL generation with OPEN defect scope."""
        intent = UserIntent(
            intent_type="FEATURE_ANALYSIS",
            issue_keys=["BCDA-7522"],
            defect_scope="OPEN",
        )

        jql = generate_jql_for_feature(intent)

        assert 'status != Done' in jql

    def test_feature_analysis_closed_scope(self):
        """Test JQL generation with CLOSED defect scope."""
        intent = UserIntent(
            intent_type="FEATURE_ANALYSIS",
            issue_keys=["BCDA-7522"],
            defect_scope="CLOSED",
        )

        jql = generate_jql_for_feature(intent)

        assert 'status = Done' in jql


class TestHandleJqlPhase:
    """Tests for handle_jql_phase function."""

    @pytest.mark.asyncio
    async def test_feature_analysis_returns_generated_jql(self):
        """Test FEATURE_ANALYSIS intent generates JQL."""
        intent = UserIntent(
            intent_type="FEATURE_ANALYSIS",
            issue_keys=["BCDA-7522"],
        )

        result = await handle_jql_phase(intent)

        assert result.success is True
        assert result.jql is not None
        assert "BCDA-7522" in result.jql

    @pytest.mark.asyncio
    async def test_issue_analysis_returns_issue_keys(self):
        """Test ISSUE_ANALYSIS intent uses issue_keys directly."""
        intent = UserIntent(
            intent_type="ISSUE_ANALYSIS",
            issue_keys=["BCDA-7997", "BCDA-7998"],
        )

        result = await handle_jql_phase(intent)

        assert result.success is True
        assert result.jql is None
        assert result.issue_keys == ("BCDA-7997", "BCDA-7998")

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_jql.validate_jql")
    async def test_jql_analysis_validates_jql(self, mock_validate):
        """Test JQL_ANALYSIS intent validates user JQL."""
        # Mock successful validation
        mock_validate.return_value = MagicMock(
            valid=True,
            exceeded_threshold=False,
        )

        intent = UserIntent(
            intent_type="JQL_ANALYSIS",
            raw_user_jql="project = TEST",
        )

        result = await handle_jql_phase(intent)

        assert result.success is True
        assert result.jql == "project = TEST"
        mock_validate.assert_called_once_with("project = TEST")

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_jql.validate_jql")
    async def test_jql_analysis_rejects_invalid_jql(self, mock_validate):
        """Test JQL_ANALYSIS rejects invalid JQL."""
        # Mock validation failure
        mock_validate.return_value = MagicMock(
            valid=False,
            error_message="Invalid JQL syntax",
        )

        intent = UserIntent(
            intent_type="JQL_ANALYSIS",
            raw_user_jql="invalid jql",
        )

        result = await handle_jql_phase(intent)

        assert result.success is False
        assert "Invalid JQL" in result.error

    @pytest.mark.asyncio
    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_jql.validate_jql")
    async def test_jql_analysis_rejects_exceeded_threshold(self, mock_validate):
        """Test JQL_ANALYSIS rejects queries exceeding threshold."""
        # Mock threshold exceeded
        mock_validate.return_value = MagicMock(
            valid=True,
            exceeded_threshold=True,
            result_count=500,
            threshold=100,
        )

        intent = UserIntent(
            intent_type="JQL_ANALYSIS",
            raw_user_jql="project = LARGE",
        )

        result = await handle_jql_phase(intent)

        assert result.success is False
        assert "exceeds the limit" in result.error


# =============================================================================
# Test Phase 4: Classification (Threshold Check)
# =============================================================================


class TestShouldClassifyDefects:
    """Tests for should_classify_defects function."""

    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_classify.get_config_service")
    def test_returns_true_above_threshold(self, mock_config):
        """Test returns True when count >= threshold."""
        mock_config.return_value.get_config.return_value = {
            "qa_defects": {"batch": {"categorize_threshold": 20}}
        }

        assert should_classify_defects(20) is True
        assert should_classify_defects(25) is True

    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_classify.get_config_service")
    def test_returns_false_below_threshold(self, mock_config):
        """Test returns False when count < threshold."""
        mock_config.return_value.get_config.return_value = {
            "qa_defects": {"batch": {"categorize_threshold": 20}}
        }

        assert should_classify_defects(19) is False
        assert should_classify_defects(10) is False

    @patch("qm_app.services.qa_service.qa_defects_service.orchestration.phase_classify.get_config_service")
    def test_uses_default_threshold(self, mock_config):
        """Test uses default threshold of 20 if not configured."""
        mock_config.return_value.get_config.return_value = {}

        assert should_classify_defects(20) is True
        assert should_classify_defects(19) is False


# =============================================================================
# Test Phase 5: Synthesis (Chunking)
# =============================================================================


class TestChunkSummaries:
    """Tests for chunk_summaries pure function."""

    def _create_mock_summary(self, key: str) -> DefectSummary:
        """Helper to create mock DefectSummary."""
        return DefectSummary(
            issue_key=key,
            issue_link=f"https://jira.example.com/browse/{key}",
            title=f"Test defect {key}",
            status="Open",
            risk_level="MEDIUM",
            risk_reasoning="Test reasoning",
            issue_summary="Test summary",
            code_change_summary="Test changes",
        )

    def test_chunks_correctly(self):
        """Test summaries are chunked correctly."""
        summaries = [self._create_mock_summary(f"TEST-{i}") for i in range(25)]

        chunks = chunk_summaries(summaries, chunk_size=10)

        assert len(chunks) == 3
        assert len(chunks[0]) == 10
        assert len(chunks[1]) == 10
        assert len(chunks[2]) == 5

    def test_single_chunk_when_under_size(self):
        """Test single chunk when count < chunk_size."""
        summaries = [self._create_mock_summary(f"TEST-{i}") for i in range(5)]

        chunks = chunk_summaries(summaries, chunk_size=10)

        assert len(chunks) == 1
        assert len(chunks[0]) == 5

    def test_empty_list(self):
        """Test empty list returns empty chunks."""
        chunks = chunk_summaries([], chunk_size=10)

        assert len(chunks) == 0

    def test_exact_chunk_size(self):
        """Test when count is exactly chunk_size."""
        summaries = [self._create_mock_summary(f"TEST-{i}") for i in range(10)]

        chunks = chunk_summaries(summaries, chunk_size=10)

        assert len(chunks) == 1
        assert len(chunks[0]) == 10


# =============================================================================
# Test DefectSummary Model
# =============================================================================


class TestDefectSummary:
    """Tests for DefectSummary model."""

    def test_create_defect_summary(self):
        """Test creating a DefectSummary."""
        summary = DefectSummary(
            issue_key="BCDA-7997",
            issue_link="https://jira.example.com/browse/BCDA-7997",
            title="Test defect",
            status="Open",
            risk_level="HIGH",
            risk_reasoning="Critical bug",
            issue_summary="Description of the bug",
            code_change_summary="Changed 3 files",
            areas_to_explore=["API", "Database"],
            test_suggestions=["Test edge cases"],
            pr_count=2,
            has_failed_prs=False,
        )

        assert summary.issue_key == "BCDA-7997"
        assert summary.risk_level == "HIGH"
        assert summary.is_high_risk() is True
        assert summary.is_medium_risk() is False
        assert summary.is_low_risk() is False

    def test_risk_level_methods(self):
        """Test risk level helper methods."""
        high = DefectSummary(
            issue_key="TEST-1",
            issue_link="http://test",
            title="Test",
            status="Open",
            risk_level="HIGH",
            risk_reasoning="test",
            issue_summary="test",
            code_change_summary="test",
        )
        medium = DefectSummary(
            issue_key="TEST-2",
            issue_link="http://test",
            title="Test",
            status="Open",
            risk_level="MEDIUM",
            risk_reasoning="test",
            issue_summary="test",
            code_change_summary="test",
        )
        low = DefectSummary(
            issue_key="TEST-3",
            issue_link="http://test",
            title="Test",
            status="Open",
            risk_level="LOW",
            risk_reasoning="test",
            issue_summary="test",
            code_change_summary="test",
        )

        assert high.is_high_risk() is True
        assert medium.is_medium_risk() is True
        assert low.is_low_risk() is True

    def test_risk_emoji(self):
        """Test risk emoji mapping."""
        summary = DefectSummary(
            issue_key="TEST-1",
            issue_link="http://test",
            title="Test",
            status="Open",
            risk_level="HIGH",
            risk_reasoning="test",
            issue_summary="test",
            code_change_summary="test",
        )

        assert summary.get_risk_emoji() == "🔴"


# =============================================================================
# Integration Tests (Placeholder for future implementation)
# =============================================================================


class TestOrchestratorIntegration:
    """Integration tests for process_user_request.

    These tests require full implementation of all phases.
    Currently placeholders.
    """

    @pytest.mark.skip(reason="Requires full implementation of Phase 3.5-6")
    @pytest.mark.asyncio
    async def test_full_flow_feature_analysis(self):
        """Test complete flow for FEATURE_ANALYSIS scenario."""
        pass

    @pytest.mark.skip(reason="Requires full implementation of Phase 3.5-6")
    @pytest.mark.asyncio
    async def test_full_flow_issue_analysis(self):
        """Test complete flow for ISSUE_ANALYSIS scenario."""
        pass

    @pytest.mark.skip(reason="Requires full implementation of Phase 3.5-6")
    @pytest.mark.asyncio
    async def test_full_flow_jql_analysis(self):
        """Test complete flow for JQL_ANALYSIS scenario."""
        pass
