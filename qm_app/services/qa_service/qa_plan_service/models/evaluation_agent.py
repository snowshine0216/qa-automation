"""
Evaluation Agent Models.

Pydantic models for QA Plan evaluation results.
Used by the Evaluation Agent to structure quality assessments.

Design Reference: docs/5_EVALUATION_REFINEMENT_TDD_DESIGN.md
"""

from enum import Enum
from typing import List

from pydantic import BaseModel, Field


# =============================================================================
# Enums
# =============================================================================


class QualityDimension(str, Enum):
    """Quality dimensions for QA Plan evaluation."""

    COMPLETENESS = "completeness"
    TECHNICAL_DEPTH = "technical_depth"
    RISK_COVERAGE = "risk_coverage"
    TEST_STRATEGY = "test_strategy"
    CLARITY = "clarity"


class RecommendationType(str, Enum):
    """Recommendation types for evaluation results."""

    APPROVE = "approve"
    MINOR_REVISIONS = "minor_revisions"
    MAJOR_REVISIONS = "major_revisions"


# =============================================================================
# Evaluation Models
# =============================================================================


class DimensionScore(BaseModel):
    """
    Score for a single quality dimension.

    Attributes:
        dimension: The quality dimension being scored
        score: Score from 1-10
        reasoning: Explanation for the score
        suggestions: List of improvement suggestions
    """

    dimension: QualityDimension = Field(
        ...,
        description="Quality dimension being evaluated",
    )
    score: int = Field(
        ...,
        ge=1,
        le=10,
        description="Score from 1 (poor) to 10 (excellent)",
    )
    reasoning: str = Field(
        ...,
        description="Explanation for the assigned score",
    )
    suggestions: List[str] = Field(
        default_factory=list,
        description="Specific improvement suggestions for this dimension",
    )


class EvaluationResult(BaseModel):
    """
    Complete evaluation result for a QA Plan.

    Captures overall assessment along with per-dimension scores
    and actionable feedback.

    Attributes:
        overall_score: Aggregate score from 1-10
        dimension_scores: Scores for each quality dimension
        strengths: Positive aspects of the plan
        weaknesses: Areas needing improvement
        missing_elements: Elements that should be added
        recommendation: Final recommendation (approve/revisions needed)
    """

    overall_score: int = Field(
        ...,
        ge=1,
        le=10,
        description="Overall quality score from 1-10",
    )
    dimension_scores: List[DimensionScore] = Field(
        default_factory=list,
        description="Individual dimension scores",
    )
    strengths: List[str] = Field(
        default_factory=list,
        description="Positive aspects of the QA plan",
    )
    weaknesses: List[str] = Field(
        default_factory=list,
        description="Areas needing improvement",
    )
    missing_elements: List[str] = Field(
        default_factory=list,
        description="Elements that should be added to the plan",
    )
    recommendation: RecommendationType = Field(
        ...,
        description="Final recommendation: approve, minor_revisions, or major_revisions",
    )


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "QualityDimension",
    "RecommendationType",
    "DimensionScore",
    "EvaluationResult",
]
