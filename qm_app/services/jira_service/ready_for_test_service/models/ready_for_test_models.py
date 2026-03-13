"""
Data models for Ready for Test Defect Monitor Service.
Defines immutable dataclasses for defect analysis and lifecycle management.
"""

from dataclasses import dataclass, field
from typing import List, Optional
from datetime import datetime


@dataclass(frozen=True)
class JiraUser:
    """
    Immutable representation of a Jira user.

    Compatible with both Jira Cloud and Server/DC.
    """
    account_id: Optional[str] = None      # Cloud only
    username: Optional[str] = None        # Server/DC only
    display_name: str = ""
    email_address: str = ""               # May be empty

    @property
    def identifier_for_jql(self) -> str:
        """
        Get the appropriate identifier for JQL queries.

        Returns accountId for Cloud, username for Server/DC.
        """
        return self.account_id if self.account_id else self.username or ""


@dataclass(frozen=True)
class DefectAnalysis:
    """
    Immutable result of LLM-powered defect analysis.

    Contains analysis of fixes, influences, and test suggestions
    for a ready-for-test defect.
    """
    issue_key: str
    summary: str

    # Fix analysis
    fix_summary: str = ""
    fix_details: List[str] = field(default_factory=list)

    # Influence analysis
    influence_summary: str = ""
    influenced_areas: List[str] = field(default_factory=list)

    # Test suggestions
    test_suggestions: List[str] = field(default_factory=list)
    test_focus_areas: List[str] = field(default_factory=list)

    # Metadata
    pr_count: int = 0
    comment_count: int = 0
    success: bool = False
    error_message: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass(frozen=True)
class ReadyForTestDefect:
    """
    Immutable representation of a ready-for-test defect.

    Combines Jira issue data with analysis results.
    """
    issue_key: str
    summary: str
    description: str
    status: str
    assignee: str
    reporter: str
    ready_state: str
    updated_date: datetime

    # Analysis results (optional, populated after analysis)
    analysis: Optional[DefectAnalysis] = None

    # Original data for reference
    jira_url: str = ""
    pr_urls: List[str] = field(default_factory=list)

    success: bool = True
    error_message: Optional[str] = None


@dataclass(frozen=True)
class DefectSearchResult:
    """
    Immutable result of defect search operation.

    Contains list of defects matching the search criteria.
    """
    total_count: int
    defects: List[ReadyForTestDefect]
    jql_query: str
    search_timestamp: datetime = field(default_factory=datetime.now)
    cache_hit: bool = False


@dataclass(frozen=True)
class DefectUpdateResult:
    """
    Immutable result of defect update operation.

    Tracks success/failure of status updates and comment additions.
    """
    issue_key: str
    operation: str  # 'mark_done', 'reopen'
    success: bool
    status_updated: bool = False
    comment_added: bool = False
    assignee_updated: bool = False
    ready_state_updated: bool = False
    error_message: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass(frozen=True)
class BatchDefectUpdateResult:
    """
    Immutable result of batch defect update operations.
    """
    total_count: int
    successful_count: int
    failed_count: int
    results: List[DefectUpdateResult]
    processing_time_seconds: float = 0.0
    timestamp: datetime = field(default_factory=datetime.now)
