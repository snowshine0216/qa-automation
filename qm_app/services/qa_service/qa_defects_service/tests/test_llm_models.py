"""
Unit Tests for QA Defects Service LLM Models

Tests for Pydantic models used as LLM structured outputs.
Following TDD principles with validation and edge case testing.
"""

import pytest
from pydantic import ValidationError

from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
    UserIntent,
    PRQualitySignal,
)


# =============================================================================
# UserIntent Tests
# =============================================================================


class TestUserIntent:
    """Tests for UserIntent Pydantic model (v3)."""

    def test_valid_feature_analysis_intent(self) -> None:
        """Test creating a valid feature analysis intent."""
        intent = UserIntent(
            intent_type="FEATURE_ANALYSIS",
            scenario="SCENARIO_1_FEATURE_LINK",
            jira_url="https://strategyagile.atlassian.net/browse/BCDA-7522",
            issue_keys=["BCDA-7522"],
            defect_scope="OPEN",
            focus_tags=["performance", "mobile"],
            focus_context="Focus on performance and mobile UX risks",
        )

        assert intent.intent_type == "FEATURE_ANALYSIS"
        assert intent.scenario == "SCENARIO_1_FEATURE_LINK"
        assert intent.issue_keys == ["BCDA-7522"]
        assert intent.get_primary_issue_key() == "BCDA-7522"
        assert intent.defect_scope == "OPEN"
        assert len(intent.focus_tags) == 2
        assert intent.is_valid_intent() is True

    def test_reject_intent(self) -> None:
        """Test creating a reject intent."""
        intent = UserIntent(
            intent_type="REJECT",
            reject_reason="Request does not match supported scenarios"
        )

        assert intent.intent_type == "REJECT"
        assert intent.is_valid_intent() is False

    def test_defect_scope_defaults_to_all(self) -> None:
        """Test that defect_scope defaults to ALL when not specified (v3)."""
        intent = UserIntent(
            intent_type="FEATURE_ANALYSIS",
            issue_keys=["BCDA-7522"],
        )

        assert intent.defect_scope == "ALL"

    def test_issue_key_validation_valid(self) -> None:
        """Test valid issue key formats."""
        valid_keys = ["BCDA-7522", "ABC-1", "PROJECT123-999", "A1-1"]
        for key in valid_keys:
            intent = UserIntent(
                intent_type="ISSUE_ANALYSIS",
                issue_keys=[key]
            )
            assert intent.issue_keys == [key]
            assert intent.get_primary_issue_key() == key

    def test_multiple_issue_keys(self) -> None:
        """Test multiple issue keys support."""
        intent = UserIntent(
            intent_type="ISSUE_ANALYSIS",
            issue_keys=["ABC-123", "ABC-124", "DEF-456"],
        )
        assert len(intent.issue_keys) == 3
        assert intent.has_single_issue() is False
        assert intent.get_primary_issue_key() == "ABC-123"

    def test_issue_key_validation_invalid(self) -> None:
        """Test invalid issue key formats."""
        invalid_keys = ["bcda-7522", "BCDA7522", "123-ABC", "-123", "BCDA-", "bcda-"]
        for key in invalid_keys:
            with pytest.raises(ValidationError) as exc_info:
                UserIntent(
                    intent_type="ISSUE_ANALYSIS",
                    issue_keys=[key]
                )
            assert "Invalid issue key format" in str(exc_info.value)

    def test_raw_user_jql_length_validation_valid(self) -> None:
        """Test valid raw_user_jql length (v3)."""
        jql = "project = BCDA AND status = Open"
        intent = UserIntent(
            intent_type="JQL_ANALYSIS",
            scenario="SCENARIO_3_JQL",
            raw_user_jql=jql
        )
        assert intent.raw_user_jql == jql

    def test_raw_user_jql_length_validation_too_long(self) -> None:
        """Test raw_user_jql exceeding max length (v3)."""
        long_jql = "a" * 2001
        with pytest.raises(ValidationError) as exc_info:
            UserIntent(
                intent_type="JQL_ANALYSIS",
                raw_user_jql=long_jql
            )
        assert "JQL query too long" in str(exc_info.value)

    def test_invalid_intent_type(self) -> None:
        """Test invalid intent type."""
        with pytest.raises(ValidationError):
            UserIntent(intent_type="INVALID_TYPE")  # type: ignore

    # =========================================================================
    # generate_jql() Tests (v3)
    # =========================================================================

    def test_generate_jql_feature_analysis_all(self) -> None:
        """Test generate_jql for FEATURE_ANALYSIS with ALL scope (v3)."""
        intent = UserIntent(
            intent_type="FEATURE_ANALYSIS",
            issue_keys=["BCDA-7522"],
            defect_scope="ALL",
        )
        jql = intent.generate_jql()
        assert jql == 'type = Defect AND parent = "BCDA-7522"'

    def test_generate_jql_feature_analysis_open(self) -> None:
        """Test generate_jql for FEATURE_ANALYSIS with OPEN scope (v3)."""
        intent = UserIntent(
            intent_type="FEATURE_ANALYSIS",
            issue_keys=["BCDA-7522"],
            defect_scope="OPEN",
        )
        jql = intent.generate_jql()
        assert jql == 'type = Defect AND parent = "BCDA-7522" AND status != Done'

    def test_generate_jql_feature_analysis_closed(self) -> None:
        """Test generate_jql for FEATURE_ANALYSIS with CLOSED scope (v3)."""
        intent = UserIntent(
            intent_type="FEATURE_ANALYSIS",
            issue_keys=["BCDA-7522"],
            defect_scope="CLOSED",
        )
        jql = intent.generate_jql()
        assert jql == 'type = Defect AND parent = "BCDA-7522" AND status = Done'

    def test_generate_jql_jql_analysis(self) -> None:
        """Test generate_jql for JQL_ANALYSIS returns raw_user_jql (v3)."""
        intent = UserIntent(
            intent_type="JQL_ANALYSIS",
            raw_user_jql="project = ABC AND status = Open",
        )
        jql = intent.generate_jql()
        assert jql == "project = ABC AND status = Open"

    def test_generate_jql_issue_analysis_returns_none(self) -> None:
        """Test generate_jql for ISSUE_ANALYSIS returns None (no JQL needed) (v3)."""
        intent = UserIntent(
            intent_type="ISSUE_ANALYSIS",
            issue_keys=["ABC-123"],
        )
        jql = intent.generate_jql()
        assert jql is None

    def test_generate_jql_reject_returns_none(self) -> None:
        """Test generate_jql for REJECT returns None (v3)."""
        intent = UserIntent(
            intent_type="REJECT",
            reject_reason="Unsupported request",
        )
        jql = intent.generate_jql()
        assert jql is None

    def test_has_single_issue(self) -> None:
        """Test has_single_issue helper method."""
        single = UserIntent(
            intent_type="ISSUE_ANALYSIS",
            issue_keys=["ABC-123"],
        )
        assert single.has_single_issue() is True

        multiple = UserIntent(
            intent_type="ISSUE_ANALYSIS",
            issue_keys=["ABC-123", "ABC-124"],
        )
        assert multiple.has_single_issue() is False

        empty = UserIntent(
            intent_type="JQL_ANALYSIS",
            raw_user_jql="project = ABC",
            issue_keys=[],
        )
        assert empty.has_single_issue() is False

    def test_get_primary_issue_key_empty(self) -> None:
        """Test get_primary_issue_key returns None when list is empty."""
        intent = UserIntent(
            intent_type="JQL_ANALYSIS",
            raw_user_jql="project = ABC",
            issue_keys=[],
        )
        assert intent.get_primary_issue_key() is None


# =============================================================================
# PRQualitySignal Tests
# =============================================================================


class TestPRQualitySignal:
    """Tests for PRQualitySignal Pydantic model."""

    def test_valid_pr_signal(self) -> None:
        """Test creating a valid PR quality signal."""
        signal = PRQualitySignal(
            pr_url="https://github.com/org/repo/pull/123",
            pr_summary="Refactored data layer for better performance",
            area_to_explore="Test data migration and caching behavior",
            complexity_score=7,
            unit_test_note="Good test coverage for core logic",
            discussion_hotspots=["Performance impact", "Backward compatibility"]
        )

        assert signal.pr_url == "https://github.com/org/repo/pull/123"
        assert signal.complexity_score == 7
        assert signal.is_high_complexity() is True
        assert len(signal.discussion_hotspots) == 2

    def test_complexity_score_bounds(self) -> None:
        """Test complexity score must be 1-10."""
        # Valid bounds
        signal_min = PRQualitySignal(
            pr_url="https://github.com/org/repo/pull/1",
            pr_summary="Minor fix",
            area_to_explore="Basic testing",
            complexity_score=1,
            unit_test_note="N/A"
        )
        assert signal_min.complexity_score == 1
        assert signal_min.is_high_complexity() is False

        signal_max = PRQualitySignal(
            pr_url="https://github.com/org/repo/pull/1",
            pr_summary="Major refactor",
            area_to_explore="Extensive testing",
            complexity_score=10,
            unit_test_note="Comprehensive tests added"
        )
        assert signal_max.complexity_score == 10
        assert signal_max.is_high_complexity() is True

    def test_complexity_score_out_of_bounds(self) -> None:
        """Test complexity score out of bounds."""
        with pytest.raises(ValidationError):
            PRQualitySignal(
                pr_url="https://github.com/org/repo/pull/1",
                pr_summary="Test",
                area_to_explore="Test",
                complexity_score=0,  # Too low
                unit_test_note="N/A"
            )

        with pytest.raises(ValidationError):
            PRQualitySignal(
                pr_url="https://github.com/org/repo/pull/1",
                pr_summary="Test",
                area_to_explore="Test",
                complexity_score=11,  # Too high
                unit_test_note="N/A"
            )

    def test_has_test_concerns(self) -> None:
        """Test detecting test coverage concerns."""
        signal_with_concerns = PRQualitySignal(
            pr_url="https://github.com/org/repo/pull/1",
            pr_summary="Test",
            area_to_explore="Test",
            complexity_score=5,
            unit_test_note="Missing tests for edge cases"
        )
        assert signal_with_concerns.has_test_concerns() is True

        signal_without_concerns = PRQualitySignal(
            pr_url="https://github.com/org/repo/pull/1",
            pr_summary="Test",
            area_to_explore="Test",
            complexity_score=5,
            unit_test_note="Good coverage with comprehensive tests"
        )
        assert signal_without_concerns.has_test_concerns() is False
