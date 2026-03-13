"""
QA Defects Tool Models - Unified Context Assembly.

This module imports service-specific models and defines unified context models
for defect analysis that combine Jira issues with GitHub PRs.

Model Organization:
- Jira models: Imported from qm_app.services.jira_service.tools.models
- GitHub models: Imported from qm_app.services.github_service.tools.models
- Unified models: Defined here (DefectContextItem, BatchDefectContextResult, etc.)

Design Reference: docs/2_1_DESIGN_TOOLS_REFACTOR_UNIFIED_CONTEXT.md
"""

from pydantic import BaseModel, Field
from typing import List, Optional

# Import Jira models from jira_service
from qm_app.services.jira_service.tools.models import (
    JqlSearchResult,
    JiraContentItem,
    BatchJiraContentResult,
    IssueKeyExtractResult,
    JqlValidationResult,
)

# Import GitHub models from github_service
from qm_app.services.github_service.tools.models import (
    GitHubPRItem,
    BatchPRResult,
)


# Re-export imported models for backward compatibility
__all__ = [
    # Jira models
    "JqlSearchResult",
    "JiraContentItem",
    "BatchJiraContentResult",
    "IssueKeyExtractResult",
    # GitHub models
    "GitHubPRItem",
    "BatchPRResult",
    # Validation models
    "JqlValidationResult",
    # Unified context models
    "DefectContextItem",
    "BatchDefectContextResult",
]


# =============================================================================
# UNIFIED DEFECT CONTEXT MODELS
# =============================================================================


class DefectContextItem(BaseModel):
    """
    A unified object containing the Jira issue and its resolved PR details.

    This is what the LLM should see: a complete, self-contained unit of work.
    No cross-referencing needed. The PRs are already joined to the issue.

    Design Reference: docs/2_1_DESIGN_TOOLS_REFACTOR_UNIFIED_CONTEXT.md

    Example:
        {
            "issue": JiraContentItem(issue_key="BCDA-001", ...),
            "related_prs": [
                GitHubPRItem(pr_url="https://github.com/org/repo/pull/123", ...),
            ],
            "failed_pr_urls": [],
            "success": True
        }
    """

    issue: JiraContentItem = Field(
        ...,
        description="The Jira issue content"
    )
    related_prs: List[GitHubPRItem] = Field(
        default_factory=list,
        description="List of fully fetched GitHub PRs linked to this issue (already joined)"
    )
    failed_pr_urls: List[str] = Field(
        default_factory=list,
        description="List of PR URLs that failed to fetch (allows LLM to acknowledge missing data)"
    )
    success: bool = Field(
        True,
        description="Whether context assembly succeeded for this item"
    )
    error_message: Optional[str] = Field(
        None,
        description="Error message if context assembly failed"
    )

    @property
    def has_prs(self) -> bool:
        """Check if this defect has associated PRs."""
        return len(self.related_prs) > 0

    @property
    def pr_count(self) -> int:
        """Number of associated PRs."""
        return len(self.related_prs)

    @property
    def has_failed_prs(self) -> bool:
        """Check if any PRs failed to fetch."""
        return len(self.failed_pr_urls) > 0


class BatchDefectContextResult(BaseModel):
    """
    Result of fetch_defect_context_tool.

    Contains unified defect contexts (Jira + PRs) for multiple issues.
    This is the main output of the unified context fetching tool.

    Design Reference: docs/2_1_DESIGN_TOOLS_REFACTOR_UNIFIED_CONTEXT.md
    """

    items: List[DefectContextItem] = Field(
        default_factory=list,
        description="List of unified defect contexts"
    )
    total_requested: int = Field(
        0,
        description="Number of issues requested"
    )
    successful_count: int = Field(
        0,
        description="Number of successfully assembled contexts"
    )
    failed_count: int = Field(
        0,
        description="Number of failed contexts"
    )

    # Enhanced join statistics
    total_unique_prs_fetched: int = Field(
        0,
        description="Total number of unique PRs fetched across all issues"
    )
    total_pr_associations: int = Field(
        0,
        description="Total number of PR-to-issue associations (may exceed unique PRs if PRs are shared)"
    )
    total_failed_prs: int = Field(
        0,
        description="Total number of PRs that failed to fetch"
    )
    avg_prs_per_issue: float = Field(
        0.0,
        description="Average number of PRs per issue (for performance monitoring)"
    )
    max_prs_per_issue: int = Field(
        0,
        description="Maximum number of PRs found on a single issue"
    )

    success: bool = Field(
        True,
        description="Whether the batch operation succeeded overall"
    )
    error_message: Optional[str] = Field(
        None,
        description="Error message if batch failed"
    )

    @property
    def successful_items(self) -> List[DefectContextItem]:
        """Get only successfully assembled contexts."""
        return [item for item in self.items if item.success]

    @property
    def failed_items(self) -> List[DefectContextItem]:
        """Get only failed contexts."""
        return [item for item in self.items if not item.success]

    def get_context_by_issue_key(self, issue_key: str) -> Optional[DefectContextItem]:
        """Get context for a specific issue key."""
        return next(
            (item for item in self.items if item.issue.issue_key == issue_key),
            None
        )
