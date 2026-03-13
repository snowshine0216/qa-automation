"""
GitHub Tool Output Models.

This module contains GitHub-specific tool output models.
These models are imported by qa_defects_tool_models.py for unified context assembly.
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Any


# =============================================================================
# GITHUB TOOL OUTPUT MODELS
# =============================================================================


class GitHubPRItem(BaseModel):
    """
    Data extracted from a single GitHub Pull Request.

    Used as an element in BatchPRResult.

    Enhanced with:
    - changed_files_details: LLM-friendly file change summaries
    - commits_summary: LLM-friendly commit summaries
    - excluded: Whether PR was excluded due to author filtering
    - pr_data: Optional reference to original GitHubPRData (for raw text access)
    - raw_data_token_count: Token count for pr_data.to_text() (0 if not computed)
    - raw_data_chunks: Pre-computed chunks when data exceeds token limit

    NOTE: We store a reference to GitHubPRData directly instead of creating
    a duplicate GitHubPRRawData model. Use pr_data.to_text() for raw access.
    """

    # Existing fields
    pr_url: str = Field(..., description="GitHub PR URL")
    title: str = Field("", description="PR title")
    body: str = Field("", description="PR description/body")
    state: str = Field("", description="PR state (open, closed, merged)")
    additions: int = Field(0, description="Lines added")
    deletions: int = Field(0, description="Lines deleted")
    changed_files: int = Field(0, description="Number of changed files")
    # Enhanced: Detailed file changes using FileChangeData.to_llm_summary()
    changed_files_details: List[str] = Field(
        default_factory=list,
        description="LLM-friendly summaries of each file change (from FileChangeData.to_llm_summary())",
    )
    # Enhanced: Commit summaries using CommitActivityData.get_llm_summary()
    commits_summary: List[str] = Field(
        default_factory=list,
        description="LLM-friendly summaries of commits (from CommitActivityData.get_llm_summary())",
    )
    comments_summary: str = Field("", description="Summary of PR review comments")
    merged: bool = Field(False, description="Whether PR was merged")
    # Enhanced: Track excluded authors
    excluded: bool = Field(False, description="Whether PR was excluded due to author filtering")
    success: bool = Field(True, description="Whether fetch succeeded for this PR")
    error_message: Optional[str] = Field(
        None, description="Error message if fetch failed"
    )

    # === NEW FIELDS FOR RAW DATA AND CHUNKING ===
    # NOTE: We use GitHubPRData directly, not a separate GitHubPRRawData
    pr_data: Optional[Any] = Field(
        None,
        description="Reference to original GitHubPRData for raw text access via to_text(). "
                    "Type is Any to avoid circular import; runtime type is GitHubPRData."
    )
    raw_data_token_count: int = Field(
        0,
        description="Token count for pr_data.to_text(). 0 if not computed or pr_data is None."
    )
    raw_data_chunks: List[str] = Field(
        default_factory=list,
        description="Pre-computed chunks when raw data exceeds token limit. Empty if within limit."
    )
    raw_data_chunk_token_limit: int = Field(
        0,
        description="Token limit used for chunking. 0 if not chunked."
    )

    model_config = {"arbitrary_types_allowed": True}  # Allow GitHubPRData dataclass

    # === COMPUTED PROPERTIES ===
    @property
    def has_raw_data(self) -> bool:
        """Check if raw data is available (pr_data is set)."""
        return self.pr_data is not None

    @property
    def is_chunked(self) -> bool:
        """Check if raw data was chunked."""
        return len(self.raw_data_chunks) > 1

    @property
    def chunk_count(self) -> int:
        """Number of chunks (0 if not chunked, 1 if within limit)."""
        return len(self.raw_data_chunks)

    def get_raw_data_text(self) -> str:
        """Get full raw data text. Returns empty string if no pr_data."""
        if self.pr_data is None:
            return ""
        return self.pr_data.to_text()

    def get_raw_data_summary(self) -> str:
        """Get summary text (no patches). Returns empty string if no pr_data."""
        if self.pr_data is None:
            return ""
        return self.pr_data.to_summary_text()


class BatchPRResult(BaseModel):
    """
    Result of fetch_multiple_prs_tool.

    Contains PR data for multiple GitHub PRs with aggregated stats.
    """

    items: List[GitHubPRItem] = Field(
        default_factory=list, description="List of fetched PR data items"
    )
    total_requested: int = Field(0, description="Number of PRs requested")
    successful_count: int = Field(0, description="Number of successfully fetched PRs")
    failed_count: int = Field(0, description="Number of failed PR fetches")
    excluded_count: int = Field(0, description="Number of excluded PRs")
    success: bool = Field(True, description="Whether the batch operation succeeded overall")
    error_message: Optional[str] = Field(
        None, description="Error message if batch failed completely"
    )

    def get_pr_by_url(self, url: str) -> Optional[GitHubPRItem]:
        """Get PR data by URL."""
        return next((item for item in self.items if item.pr_url == url), None)

    def to_url_map(self) -> dict[str, GitHubPRItem]:
        """Convert to URL -> PRItem mapping for lookup."""
        return {item.pr_url: item for item in self.items if item.success}


__all__ = [
    "GitHubPRItem",
    "BatchPRResult",
]
