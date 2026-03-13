"""
Data models for RCA Automation Service
"""

from dataclasses import dataclass, field
from typing import List, Optional
from datetime import datetime


@dataclass
class GitHubPRSummary:
    """Summary of a GitHub Pull Request."""
    url: str
    title: Optional[str] = None
    summary: Optional[str] = None
    files_changed: int = 0
    additions: int = 0
    deletions: int = 0
    success: bool = False
    error_message: Optional[str] = None


@dataclass
class JiraIssueSummary:
    """Summary of Jira issue content."""
    summary: str
    description_summary: Optional[str] = None
    comment_count: int = 0
    success: bool = False
    error_message: Optional[str] = None


@dataclass
class RCAGenerationResult:
    """Result of RCA generation for a single issue."""
    issue_key: str
    success: bool
    rca_content: Optional[str] = None
    pr_urls: List[str] = field(default_factory=list)
    processing_time_seconds: float = 0.0
    error_message: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class RCABatchResult:
    """Result of batch RCA generation."""
    total_issues: int
    successful_count: int
    failed_count: int
    results: List[RCAGenerationResult]
    processing_time_seconds: float = 0.0
    error_message: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)

    def get_successful_results(self) -> List[RCAGenerationResult]:
        """Get list of successful results."""
        return [r for r in self.results if r.success]

    def get_failed_results(self) -> List[RCAGenerationResult]:
        """Get list of failed results."""
        return [r for r in self.results if not r.success]
