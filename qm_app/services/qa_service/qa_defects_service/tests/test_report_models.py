"""
Unit Tests for QA Defects Service Report Models

Tests for Pydantic models used in final report synthesis and markdown rendering.
"""

import pytest
from pydantic import ValidationError

from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import DefectSummary
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_report_models import (
    RiskAssessment,
    RiskDistribution,
    RiskArea,
    TestPhase,
    FeatureReport,
    RiskMatrixRow,
)


def _create_defect(issue_key: str, risk_level: str) -> DefectSummary:
    """Helper to create a DefectSummary for testing.
    
    Note: DefectSummary uses uppercase risk levels (HIGH, MEDIUM, LOW).
    """
    return DefectSummary(
        issue_key=issue_key,
        issue_link=f"https://example.com/{issue_key}",
        title=f"Defect {issue_key}",
        status="Open",
        priority="P1",
        risk_level=risk_level,
        risk_reasoning="Test rationale",
        issue_summary=f"Summary for {issue_key}",
        code_change_summary="N/A",
        areas_to_explore=["Test area"],
        test_suggestions=["Test suggestion"],
    )


class TestRiskAssessment:
    """Tests for RiskAssessment Pydantic model."""

    def test_valid_assessment(self) -> None:
        assessment = RiskAssessment(
            level="HIGH",
            reasoning="Systematic issues affecting core functionality"
        )
        assert assessment.level == "HIGH"
        assert assessment.get_emoji() == "🔴"

    def test_to_display_string(self) -> None:
        assessment = RiskAssessment(level="MEDIUM", reasoning="Some issues")
        result = assessment.to_display_string(include_emoji=True)
        assert "🟡" in result
        assert "**MEDIUM**" in result

    def test_invalid_level(self) -> None:
        with pytest.raises(ValidationError):
            RiskAssessment(level="CRITICAL", reasoning="Test")


class TestRiskDistribution:
    """Tests for RiskDistribution Pydantic model."""

    def test_from_defects(self) -> None:
        defects = [
            _create_defect("BCDA-1", "HIGH"),
            _create_defect("BCDA-2", "HIGH"),
            _create_defect("BCDA-3", "MEDIUM"),
            _create_defect("BCDA-4", "LOW"),
        ]
        dist = RiskDistribution.from_defects(defects)
        assert dist.high_count == 2
        assert dist.medium_count == 1
        assert dist.low_count == 1
        assert dist.total == 4

    def test_markdown_table(self) -> None:
        dist = RiskDistribution(
            high_count=2,
            medium_count=1,
            low_count=1,
            high_issue_keys=["BCDA-1", "BCDA-2"],
            medium_issue_keys=["BCDA-3"],
            low_issue_keys=["BCDA-4"]
        )
        table = dist.to_markdown_table()
        assert "| Risk Level |" in table
        assert "BCDA-1, BCDA-2" in table


class TestRiskArea:
    """Tests for RiskArea Pydantic model."""

    def test_to_markdown(self) -> None:
        area = RiskArea(
            area_name="State Management",
            risk_level="High",
            details="Context synchronization issues",
            related_defects=["BCDA-1", "BCDA-2"],
            test_scenarios=["Test context propagation", "Test state persistence"]
        )
        md = area.to_markdown(include_emoji=True)
        assert "#### State Management 🔴" in md
        assert "Test context propagation" in md


class TestTestPhase:
    """Tests for TestPhase Pydantic model."""

    def test_to_markdown(self) -> None:
        phase = TestPhase(
            phase_number=1,
            name="Foundational Testing",
            description="Core functionality tests",
            tasks=["Test auth flow", "Test data persistence"]
        )
        md = phase.to_markdown()
        assert "### Phase 1: Foundational Testing" in md
        assert "Test auth flow" in md


class TestFeatureReport:
    """Tests for FeatureReport Pydantic model."""

    def test_flat_mode(self) -> None:
        defects = [_create_defect("BCDA-1", "HIGH")]
        report = FeatureReport(
            feature_id="BCDA-7522",
            feature_summary="Test feature",
            current_status="In Progress",
            overall_risk=RiskAssessment(level="HIGH", reasoning="Test"),
            defects=defects
        )
        assert report.is_categorized is False
        assert report.total_defect_count == 1

    def test_get_all_defects(self) -> None:
        defects = [_create_defect("BCDA-1", "HIGH"), _create_defect("BCDA-2", "LOW")]
        report = FeatureReport(
            feature_id="BCDA-7522",
            feature_summary="Test",
            current_status="Open",
            overall_risk=RiskAssessment(level="MEDIUM", reasoning="Test"),
            defects=defects
        )
        all_defects = report.get_all_defects()
        assert len(all_defects) == 2

    def test_compute_risk_distribution(self) -> None:
        defects = [
            _create_defect("BCDA-1", "HIGH"),
            _create_defect("BCDA-2", "MEDIUM"),
        ]
        report = FeatureReport(
            feature_id="BCDA-7522",
            feature_summary="Test",
            current_status="Open",
            overall_risk=RiskAssessment(level="HIGH", reasoning="Test"),
            defects=defects
        )
        dist = report.compute_risk_distribution()
        assert dist.high_count == 1
        assert dist.medium_count == 1


class TestRiskMatrixRow:
    """Tests for RiskMatrixRow Pydantic model."""

    def test_from_defect_summary(self) -> None:
        defect = _create_defect("BCDA-1", "HIGH")
        row = RiskMatrixRow.from_defect_summary(defect)
        assert row.issue_key == "BCDA-1"
        assert row.risk_level == "High"  # Normalized to title case

    def test_to_table_row(self) -> None:
        row = RiskMatrixRow(
            issue_key="BCDA-1",
            summary="Test summary",
            status="Open",
            risk_level="High",
            why_risky="Critical issue",
            area_to_explore="Core functionality"
        )
        table_row = row.to_table_row(include_emoji=True)
        assert "| BCDA-1 |" in table_row
        assert "🔴 High" in table_row

    def test_escape_pipe_characters(self) -> None:
        row = RiskMatrixRow(
            issue_key="BCDA-1",
            summary="Test | with pipe",
            status="Open",
            risk_level="High",
            why_risky="Critical",
            area_to_explore="Test"
        )
        table_row = row.to_table_row()
        assert "Test \\| with pipe" in table_row
