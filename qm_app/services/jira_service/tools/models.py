"""
Jira Tool Output Models.

This module contains Jira-specific tool output models.
These models are imported by qa_defects_tool_models.py for unified context assembly.
"""

from pydantic import BaseModel, Field
from typing import List, Optional


# =============================================================================
# JIRA TOOL OUTPUT MODELS
# =============================================================================


class JqlSearchResult(BaseModel):
    """
    Result of fetch_issue_keys_by_jql_tool.

    Contains issue keys matching a JQL query with pagination metadata.
    """

    issue_keys: List[str] = Field(
        default_factory=list, description="List of Jira issue keys matching the query"
    )
    total: int = Field(
        ...,
        description="Total number of issues matching the query (may exceed returned count)",
    )
    truncated: bool = Field(
        False, description="True if results were truncated due to max limit"
    )
    jql_query: str = Field(..., description="The JQL query that was executed")
    success: bool = Field(True, description="Whether the search succeeded")
    error_message: Optional[str] = Field(
        None, description="Error message if search failed"
    )


class JiraContentItem(BaseModel):
    """
    Extracted content from a single Jira issue.

    Used as an element in BatchJiraContentResult.

    Enhanced (2026-01-19): Added assignee, reporter, fix_versions, labels,
    resolution, issue_type, components fields to provide complete issue context.
    """

    issue_key: str = Field(..., description="Jira issue key (e.g., BCDA-7997)")
    summary: str = Field(..., description="Issue summary/title")
    description: str = Field("", description="Issue description text")
    status: str = Field("", description="Current Jira status")
    priority: str = Field("", description="Jira priority field")
    issue_link: str = Field("", description="Full Jira URL")
    comments: List[str] = Field(default_factory=list, description="List of comment texts")
    pr_urls: List[str] = Field(
        default_factory=list, description="GitHub PR URLs extracted from description/comments"
    )
    success: bool = Field(True, description="Whether extraction succeeded for this issue")
    error_message: Optional[str] = Field(
        None, description="Error message if extraction failed"
    )

    # === NEW FIELDS ===
    assignee: str = Field("", description="Assigned user")
    reporter: str = Field("", description="Issue reporter")
    fix_versions: List[str] = Field(
        default_factory=list,
        description="Target release versions (e.g., ['2024.1', '2024.2'])"
    )
    labels: List[str] = Field(
        default_factory=list,
        description="Issue labels (may include ready state indicators)"
    )
    resolution: str = Field("", description="Resolution status if resolved")
    issue_type: str = Field("", description="Issue type (Bug, Story, Task, etc.)")
    components: List[str] = Field(
        default_factory=list,
        description="Component assignments"
    )


class BatchJiraContentResult(BaseModel):
    """
    Result of batch_extract_jira_content_tool.

    Contains extracted content for multiple Jira issues with aggregated stats.
    """

    items: List[JiraContentItem] = Field(
        default_factory=list, description="List of extracted Jira content items"
    )
    total_requested: int = Field(0, description="Number of issues requested")
    successful_count: int = Field(0, description="Number of successfully extracted issues")
    failed_count: int = Field(0, description="Number of failed extractions")
    all_pr_urls: List[str] = Field(
        default_factory=list,
        description="Deduplicated list of all PR URLs found across all issues",
    )
    success: bool = Field(True, description="Whether the batch operation succeeded overall")
    error_message: Optional[str] = Field(
        None, description="Error message if batch failed completely"
    )

    @property
    def successful_items(self) -> List[JiraContentItem]:
        """Get only successfully extracted items."""
        return [item for item in self.items if item.success]

    @property
    def failed_items(self) -> List[JiraContentItem]:
        """Get only failed items."""
        return [item for item in self.items if not item.success]


class IssueKeyExtractResult(BaseModel):
    """
    Result of extract_issue_key_from_jira_url_tool.

    Contains extracted issue key from a Jira URL.
    """

    issue_key: Optional[str] = Field(
        None,
        description="Extracted issue key (e.g., BCDA-7997), None if extraction failed",
    )
    original_url: str = Field(..., description="The original URL that was parsed")
    success: bool = Field(True, description="Whether extraction succeeded")
    error_message: Optional[str] = Field(
        None, description="Error message if extraction failed"
    )


class JqlValidationResult(BaseModel):
    """
    Result of validate_jql function.

    Used by the orchestration layer to validate user-provided JQL queries
    before execution. This is NOT an agent tool output - it's used by
    Python orchestration code.

    NOTE: validate_jql is a Python function, NOT an agent tool.
    It is called by the orchestration layer after intent classification.
    """

    jql_query: str = Field(..., description="The JQL query that was validated")
    valid: bool = Field(..., description="Whether the JQL is syntactically valid")
    result_count: int = Field(0, description="Number of issues matching the query")
    exceeded_threshold: bool = Field(
        False,
        description="True if result count exceeds max_results_threshold"
    )
    threshold: int = Field(
        100,
        description="The max_results_threshold that was used"
    )
    success: bool = Field(True, description="Whether validation completed successfully")
    error_message: Optional[str] = Field(None, description="Error message if validation failed")


__all__ = [
    "JqlSearchResult",
    "JiraContentItem",
    "BatchJiraContentResult",
    "IssueKeyExtractResult",
    "JqlValidationResult",
]
