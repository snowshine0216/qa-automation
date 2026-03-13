"""
Refactor Agent Models.

Pydantic models for QA Plan refactoring results.
Used by the Refactor Agent to track changes made to a QA Plan.

Design Reference: docs/5_EVALUATION_REFINEMENT_TDD_DESIGN.md
"""

from enum import Enum
from typing import List

from pydantic import BaseModel, Field


# =============================================================================
# Enums
# =============================================================================


class ChangeType(str, Enum):
    """Types of changes made during refactoring."""

    ADDED = "added"
    MODIFIED = "modified"
    REMOVED = "removed"


# =============================================================================
# Refactor Models
# =============================================================================


class RefactorChange(BaseModel):
    """
    A single change made during QA Plan refactoring.

    Attributes:
        section: The section of the plan that was changed
        change_type: Type of change (added, modified, removed)
        description: Description of what was changed
    """

    section: str = Field(
        ...,
        description="Section of the QA plan that was modified",
    )
    change_type: ChangeType = Field(
        ...,
        description="Type of change: added, modified, or removed",
    )
    description: str = Field(
        ...,
        description="Description of the specific change made",
    )


class RefactorResult(BaseModel):
    """
    Complete result from QA Plan refactoring.

    Tracks all changes made, issues addressed, and any remaining
    issues that couldn't be automatically resolved.

    Attributes:
        changes_made: List of changes applied to the plan
        issues_addressed: List of review items that were resolved
        remaining_issues: List of issues that couldn't be addressed
        confidence_score: Confidence in the refactoring quality (1-10)
    """

    changes_made: List[RefactorChange] = Field(
        default_factory=list,
        description="List of changes made to the QA plan",
    )
    issues_addressed: List[str] = Field(
        default_factory=list,
        description="Review action items that were resolved",
    )
    remaining_issues: List[str] = Field(
        default_factory=list,
        description="Issues that could not be automatically addressed",
    )
    confidence_score: int = Field(
        ...,
        ge=1,
        le=10,
        description="Confidence in refactoring completeness (1-10)",
    )


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "ChangeType",
    "RefactorChange",
    "RefactorResult",
]
