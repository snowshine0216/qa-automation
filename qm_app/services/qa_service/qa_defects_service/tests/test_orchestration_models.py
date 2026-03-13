"""
Unit Tests for QA Defects Service Orchestration Models

Tests for Pydantic models used in categorization and batch processing.
"""

import pytest
from pydantic import ValidationError

from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import DefectSummary
from qm_app.services.qa_service.qa_defects_service.models.qa_defects_orchestration_models import (
    IssueCategoryBucket,
    IssueCategoryPlan,
    CategoryAnalysisResult,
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


class TestIssueCategoryBucket:
    """Tests for IssueCategoryBucket Pydantic model."""

    def test_valid_bucket(self) -> None:
        bucket = IssueCategoryBucket(
            category_name="State Management",
            issue_keys=["BCDA-1", "BCDA-2", "BCDA-3"],
            rationale="State-related issues",
            priority_order=1
        )
        assert bucket.category_name == "State Management"
        assert bucket.issue_count == 3

    def test_contains_issue(self) -> None:
        bucket = IssueCategoryBucket(
            category_name="Export",
            issue_keys=["BCDA-10", "BCDA-11"],
            rationale="Export issues",
            priority_order=2
        )
        assert bucket.contains_issue("BCDA-10") is True
        assert bucket.contains_issue("BCDA-99") is False


class TestIssueCategoryPlan:
    """Tests for IssueCategoryPlan Pydantic model."""

    def test_from_buckets_factory(self) -> None:
        buckets = [
            IssueCategoryBucket(category_name="A", issue_keys=["BCDA-1"], rationale="R", priority_order=1),
            IssueCategoryBucket(category_name="B", issue_keys=["BCDA-2", "BCDA-3"], rationale="R", priority_order=2),
        ]
        plan = IssueCategoryPlan.from_buckets(buckets)
        assert plan.category_count == 2
        assert plan.total_issues == 3

    def test_get_ordered_buckets(self) -> None:
        buckets = [
            IssueCategoryBucket(category_name="B", issue_keys=["BCDA-2"], rationale="R", priority_order=2),
            IssueCategoryBucket(category_name="A", issue_keys=["BCDA-1"], rationale="R", priority_order=1),
        ]
        plan = IssueCategoryPlan(buckets=buckets, total_issues=2)
        ordered = plan.get_ordered_buckets()
        assert [b.priority_order for b in ordered] == [1, 2]


class TestCategoryAnalysisResult:
    """Tests for CategoryAnalysisResult Pydantic model."""

    def test_from_defects_factory(self) -> None:
        defects = [
            _create_defect("BCDA-1", "HIGH"),
            _create_defect("BCDA-2", "MEDIUM"),
            _create_defect("BCDA-3", "LOW"),
        ]
        result = CategoryAnalysisResult.from_defects(
            category_name="Test",
            category_rationale="Test",
            defects=defects,
            category_risk_level="High",
            category_risk_rationale="Test",
            category_summary="Test"
        )
        assert result.total_defects == 3
        assert result.high_risk_count == 1
        assert result.medium_risk_count == 1
        assert result.low_risk_count == 1

    def test_risk_level_emojis(self) -> None:
        for level, emoji in [("High", "🔴"), ("Medium", "🟡"), ("Low", "🟢")]:
            result = CategoryAnalysisResult(
                category_name="Test",
                category_rationale="Test",
                defects=[],
                category_risk_level=level,
                category_risk_rationale="Test",
                category_summary="Test"
            )
            assert result.get_risk_emoji() == emoji
