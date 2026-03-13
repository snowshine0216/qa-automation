"""
Data models for Jira Content Service.

This module defines immutable dataclasses for Jira content extraction
and summarization results.
"""

from dataclasses import dataclass, field
from typing import List, Optional
from datetime import datetime

from .jira_issue_model import JiraComment


@dataclass(frozen=True)
class JiraContentExtraction:
    """
    Immutable result of Jira content extraction.

    Contains raw content extracted from a Jira issue including
    description, comments, associated GitHub PR URLs, and issue metadata.

    Enhanced (2026-01-19): Added status, priority, assignee, reporter,
    fix_versions, labels, resolution, issue_type, components fields.
    """
    issue_key: str
    summary: str
    description: str
    comments: List[JiraComment]
    pr_urls: List[str]
    success: bool
    error_message: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)

    # === NEW FIELDS (backward compatible with defaults) ===
    status: Optional[str] = None
    priority: Optional[str] = None
    assignee: Optional[str] = None
    reporter: Optional[str] = None
    fix_versions: List[str] = field(default_factory=list)
    labels: List[str] = field(default_factory=list)
    resolution: Optional[str] = None
    issue_type: Optional[str] = None
    components: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class JiraContentSummary:
    """
    Immutable result of Jira content summarization.

    Contains LLM-generated summaries of Jira issue content.
    """
    issue_key: str
    issue_summary: str
    description_summary: Optional[str] = None
    comment_count: int = 0
    key_points: List[str] = field(default_factory=list)
    success: bool = False
    error_message: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass(frozen=True)
class BatchExtractionResult:
    """
    Immutable result of batch content extraction.

    Contains results for multiple Jira issues.
    """
    total_issues: int
    successful_count: int
    failed_count: int
    results: List[JiraContentExtraction]
    processing_time_seconds: float = 0.0
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass(frozen=True)
class BatchSummarizationResult:
    """
    Immutable result of batch content summarization.

    Contains summaries for multiple Jira issues.
    """
    total_issues: int
    successful_count: int
    failed_count: int
    results: List[JiraContentSummary]
    processing_time_seconds: float = 0.0
    timestamp: datetime = field(default_factory=datetime.now)
