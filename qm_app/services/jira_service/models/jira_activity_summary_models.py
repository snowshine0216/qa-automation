"""
Jira Activity Summary Data Models

Immutable dataclasses for representing Jira user activity data.
Used by JiraFetchService to fetch and aggregate issue activity for LLM summarization.

Models:
- JiraActivitySummaryRequest: Request parameters for fetching activity
- IssueCategory: Enum for issue categorization (CUSTOMER/NON_CUSTOMER)
- JiraIssueActivity: Single issue activity data (frozen/immutable)
- UserJiraActivity: Aggregated user activity across all issues (frozen/immutable)
- ProgressStage: Enum for processing stages
- ProgressUpdate: Dataclass for progress callback updates
- UserActivitySummary: LLM-generated summary of user's activity
- JiraActivitySummaryResponse: Complete response with all user summaries
- ActivitySummaryCostMetrics: LLM usage and cost tracking

Usage:
    from qm_app.services.jira_service.models.jira_activity_summary_models import (
        JiraActivitySummaryRequest,
        JiraIssueActivity,
        UserJiraActivity,
        IssueCategory,
        ProgressStage,
        ProgressUpdate,
        UserActivitySummary,
        JiraActivitySummaryResponse,
    )

    # Create a request
    request = JiraActivitySummaryRequest(
        start_time=datetime(2026, 1, 1),
        end_time=datetime(2026, 1, 10),
        user_list=["user@example.com"],
        timezone='Asia/Shanghai'
    )

    # Issue activity data
    issue = JiraIssueActivity(
        issue_key="PROJ-123",
        summary="Test Issue",
        status="Open",
        category=IssueCategory.NON_CUSTOMER
    )

    # User activity aggregation
    activity = UserJiraActivity.from_issues(
        user_email="user@example.com",
        non_customer_issues=[issue],
        customer_issues=[],
        time_range=("2026-01-01", "2026-01-10")
    )

    # Progress callback for Celery integration
    def progress_callback(update: ProgressUpdate) -> None:
        task.update_state(state=update.stage.value, meta=update.to_dict())
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any, Tuple, Callable, Protocol


class IssueCategory(Enum):
    """Category of Jira issue based on customer impact."""
    NON_CUSTOMER = "non_customer"
    CUSTOMER = "customer"


@dataclass
class JiraActivitySummaryRequest:
    """
    Request model for Jira activity summary.

    Attributes:
        start_time: Start of time range (default: today 00:00:00 in configured timezone)
        end_time: End of time range (default: today 23:59:59 in configured timezone)
        user_list: List of user emails (default: all from TeamOwnerService)
        timezone: Timezone for time interpretation (default: from config)

    Example:
        >>> request = JiraActivitySummaryRequest()  # Use defaults
        >>> request = JiraActivitySummaryRequest(
        ...     start_time=datetime(2026, 1, 1),
        ...     end_time=datetime(2026, 1, 10),
        ...     user_list=["xuyin@microstrategy.com"],
        ...     timezone='America/New_York'
        ... )
    """
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    user_list: Optional[List[str]] = None
    timezone: str = 'UTC'

    def __post_init__(self) -> None:
        """Validate parameters after initialization."""
        if self.start_time and self.end_time:
            if self.end_time < self.start_time:
                raise ValueError(
                    f"end_time must be >= start_time: "
                    f"{self.end_time.isoformat()} < {self.start_time.isoformat()}"
                )

    def validate(self) -> None:
        """
        Validate request parameters.

        Raises:
            ValueError: If end_time is before start_time
            ValueError: If timezone is not a valid IANA timezone
        """
        from qm_app.utils.timezone_utils import is_valid_iana_timezone

        if self.start_time and self.end_time:
            if self.end_time < self.start_time:
                raise ValueError("end_time must be >= start_time")

        if not is_valid_iana_timezone(self.timezone):
            raise ValueError(f"Invalid timezone: {self.timezone}")

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'start_time': self.start_time.isoformat() if self.start_time else None,
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'user_list': self.user_list,
            'timezone': self.timezone,
        }


@dataclass(frozen=True)
class JiraIssueActivity:
    """
    Immutable data model for a single Jira issue's activity.

    Attributes:
        issue_key: Jira issue key (e.g., 'PROJ-123')
        summary: Issue title/summary
        reporter: Issue reporter email
        assignee: Issue assignee email
        description: Issue description (truncated for LLM)
        status: Current issue status
        is_closed: Whether the issue is closed/resolved
        category: NON_CUSTOMER or CUSTOMER
        latest_update: Most recent update summary
        user_comments: Comments by the specific user within time range
                       (filtered by both author email and comment created timestamp)
        updated_at: Last updated timestamp (ISO format)
    """
    issue_key: str
    summary: str
    reporter: str = ""
    assignee: str = ""
    description: Optional[str] = None
    status: str = ""
    is_closed: bool = False
    category: IssueCategory = IssueCategory.NON_CUSTOMER
    latest_update: Optional[str] = None
    user_comments: Tuple[str, ...] = field(default_factory=tuple)
    updated_at: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'issue_key': self.issue_key,
            'summary': self.summary,
            'reporter': self.reporter,
            'assignee': self.assignee,
            'description': self.description,
            'status': self.status,
            'is_closed': self.is_closed,
            'category': self.category.value,
            'latest_update': self.latest_update,
            'user_comments': list(self.user_comments),
            'updated_at': self.updated_at,
        }

    def to_llm_context(self, max_length: int = 2000) -> str:
        """
        Format issue for LLM context with priority-based content selection.

        ALWAYS included:
        - issue_key and summary (title) - essential context for LLM
        - status (open/closed)

        Priority for additional content:
        1. If latest_update AND user_comments exist: use these (skip description)
        2. If only latest_update exists: use latest_update (skip description)
        3. If only user_comments exist: use user_comments + truncated description
        4. If neither: use truncated description

        Args:
            max_length: Maximum total length for context

        Returns:
            Formatted string optimized for LLM summarization
        """
        # ALWAYS include: issue_key, summary (title), and status
        lines = [
            f"**{self.issue_key}**: {self.summary}",  # summary (title) ALWAYS included
            f"  Status: {self.status} {'[CLOSED]' if self.is_closed else '[OPEN]'}",
        ]

        has_latest_update = bool(self.latest_update and self.latest_update.strip())
        has_user_comments = bool(self.user_comments and len(self.user_comments) > 0)

        # Priority-based content selection (summary already included above)
        if has_latest_update and has_user_comments:
            # Use latest_update and user_comments (skip description entirely)
            lines.append(f"  Latest Update: {self.latest_update[:max_length // 2]}")
            lines.append(f"  User Activity ({len(self.user_comments)} comments):")
            for i, comment in enumerate(self.user_comments[:3], 1):
                truncated = comment[:300] + "..." if len(comment) > 300 else comment
                lines.append(f"    {i}. {truncated}")
        elif has_latest_update:
            # Use latest_update only (skip description)
            lines.append(f"  Latest Update: {self.latest_update[:max_length]}")
        elif has_user_comments:
            # Use user_comments + truncated description
            if self.description:
                desc_truncated = self.description[:500] + "..." if len(self.description) > 500 else self.description
                lines.append(f"  Description: {desc_truncated}")
            lines.append(f"  User Activity ({len(self.user_comments)} comments):")
            for i, comment in enumerate(self.user_comments[:3], 1):
                truncated = comment[:300] + "..." if len(comment) > 300 else comment
                lines.append(f"    {i}. {truncated}")
        else:
            # Fallback: truncated description only
            if self.description:
                truncated = self.description[:max_length] + "..." if len(self.description) > max_length else self.description
                lines.append(f"  Description: {truncated}")

        return "\n".join(lines)


@dataclass(frozen=True)
class UserJiraActivity:
    """
    Immutable data model for a user's Jira activity.

    Aggregates all issues the user interacted with in the time range.

    Attributes:
        user_email: User's email address
        user_name: User's display name (from TeamOwnerService)
        time_range: Tuple of (start_time, end_time) ISO strings
        non_customer_issues: Tuple of non-customer JiraIssueActivity
        customer_issues: Tuple of customer JiraIssueActivity
    """
    user_email: str
    user_name: Optional[str] = None
    time_range: Tuple[str, str] = field(default_factory=lambda: ("", ""))
    non_customer_issues: Tuple[JiraIssueActivity, ...] = field(default_factory=tuple)
    customer_issues: Tuple[JiraIssueActivity, ...] = field(default_factory=tuple)

    @property
    def non_customer_count(self) -> int:
        """Total number of non-customer issues."""
        return len(self.non_customer_issues)

    @property
    def customer_count(self) -> int:
        """Total number of customer issues."""
        return len(self.customer_issues)

    @property
    def rca_customer_count(self) -> int:
        """Total number of customer issues with RCA update."""
        return len([
            issue for issue in self.customer_issues
            if issue.latest_update and "RCA" in issue.latest_update.upper()
        ])

    @property
    def rca_non_customer_count(self) -> int:
        """Total number of non-customer issues with RCA update."""
        return len([
            issue for issue in self.non_customer_issues
            if issue.latest_update and "RCA" in issue.latest_update.upper()
        ])

    @property
    def processed_customer_count(self) -> int:
        """Customer issues processed (without RCA update)."""
        return self.customer_count - self.rca_customer_count

    @property
    def reported_issue_count(self) -> int:
        """Total number of issues reported by the user."""
        return len([
            issue for issue in self.non_customer_issues
            if issue.reporter == self.user_email
        ])

    @property
    def closed_issue_count(self) -> int:
        """Total number of issues closed by the user as assignee."""
        return len([
            issue for issue in self.non_customer_issues
            if issue.assignee == self.user_email and issue.is_closed
        ])

    @property
    def total_issues(self) -> int:
        """Total number of issues across both categories."""
        return self.non_customer_count + self.customer_count

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'user_email': self.user_email,
            'user_name': self.user_name,
            'time_range': {
                'start_time': self.time_range[0],
                'end_time': self.time_range[1],
            },
            'non_customer_issues': [issue.to_dict() for issue in self.non_customer_issues],
            'customer_issues': [issue.to_dict() for issue in self.customer_issues],
            'non_customer_count': self.non_customer_count,
            'customer_count': self.customer_count,
            'rca_customer_count': self.rca_customer_count,
            'rca_non_customer_count': self.rca_non_customer_count,
            'processed_customer_count': self.processed_customer_count,
            'reported_issue_count': self.reported_issue_count,
            'closed_issue_count': self.closed_issue_count,
            'total_issues': self.total_issues,
        }

    @classmethod
    def from_issues(
        cls,
        user_email: str,
        non_customer_issues: List[JiraIssueActivity],
        customer_issues: List[JiraIssueActivity],
        time_range: Tuple[str, str],
        user_name: Optional[str] = None
    ) -> 'UserJiraActivity':
        """
        Factory method to create from mutable lists.

        Args:
            user_email: User's email
            non_customer_issues: List of non-customer issues
            customer_issues: List of customer issues
            time_range: Time range tuple
            user_name: Optional display name

        Returns:
            Immutable UserJiraActivity instance
        """
        return cls(
            user_email=user_email,
            user_name=user_name,
            time_range=time_range,
            non_customer_issues=tuple(non_customer_issues),
            customer_issues=tuple(customer_issues),
        )


# =============================================================================
# Progress Tracking Models (Part 2: Integration Layer)
# =============================================================================


class ProgressStage(str, Enum):
    """Stages of activity summary processing for progress tracking."""

    STARTED = "STARTED"           # Initial stage, parameters resolved
    FETCHING = "FETCHING"         # Fetching user activity from Jira
    SUMMARIZING = "SUMMARIZING"   # Generating LLM summaries (Part 3)
    COMPLETED = "COMPLETED"       # All processing completed successfully
    FAILED = "FAILED"             # Processing failed with error


@dataclass
class ProgressUpdate:
    """
    Progress update for callback reporting.

    Designed for Celery task state updates and real-time progress tracking.

    Attributes:
        stage: Current processing stage (ProgressStage enum)
        progress_percent: Progress percentage (0-100)
        current_item: Index of current item being processed (1-based)
        total_items: Total number of items to process
        current_user: Email of user currently being processed
        message: Human-readable status message
        error: Error message if stage is FAILED
        metadata: Additional context data (e.g., partial results)
    """
    stage: ProgressStage
    progress_percent: float = 0.0
    current_item: int = 0
    total_items: int = 0
    current_user: Optional[str] = None
    message: Optional[str] = None
    error: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for Celery task state meta."""
        return {
            'stage': self.stage.value,
            'progress_percent': self.progress_percent,
            'current_item': self.current_item,
            'total_items': self.total_items,
            'current_user': self.current_user,
            'message': self.message,
            'error': self.error,
            'metadata': self.metadata,
        }

    @classmethod
    def started(cls, total_items: int, message: str = "Starting activity summary") -> 'ProgressUpdate':
        """Factory for STARTED stage."""
        return cls(
            stage=ProgressStage.STARTED,
            progress_percent=0.0,
            total_items=total_items,
            message=message
        )

    @classmethod
    def fetching(
        cls,
        current_item: int,
        total_items: int,
        current_user: str
    ) -> 'ProgressUpdate':
        """Factory for FETCHING stage."""
        progress = (current_item / total_items * 50) if total_items > 0 else 0
        return cls(
            stage=ProgressStage.FETCHING,
            progress_percent=progress,
            current_item=current_item,
            total_items=total_items,
            current_user=current_user,
            message=f"Fetching activity for {current_user} ({current_item}/{total_items})"
        )

    @classmethod
    def summarizing(
        cls,
        current_item: int,
        total_items: int,
        current_user: str
    ) -> 'ProgressUpdate':
        """Factory for SUMMARIZING stage."""
        # Summarizing is 50-100% progress (after fetching)
        progress = 50 + (current_item / total_items * 50) if total_items > 0 else 50
        return cls(
            stage=ProgressStage.SUMMARIZING,
            progress_percent=progress,
            current_item=current_item,
            total_items=total_items,
            current_user=current_user,
            message=f"Summarizing activity for {current_user} ({current_item}/{total_items})"
        )

    @classmethod
    def completed(
        cls,
        total_items: int,
        metadata: Optional[Dict[str, Any]] = None
    ) -> 'ProgressUpdate':
        """Factory for COMPLETED stage."""
        return cls(
            stage=ProgressStage.COMPLETED,
            progress_percent=100.0,
            current_item=total_items,
            total_items=total_items,
            message=f"Completed summary for {total_items} users",
            metadata=metadata
        )

    @classmethod
    def failed(cls, error: str, current_user: Optional[str] = None) -> 'ProgressUpdate':
        """Factory for FAILED stage."""
        return cls(
            stage=ProgressStage.FAILED,
            error=error,
            current_user=current_user,
            message=f"Failed: {error}"
        )


# Callback type definitions
ProgressCallback = Callable[[ProgressUpdate], None]
OptionalProgressCallback = Optional[ProgressCallback]


class ProgressCallbackProtocol(Protocol):
    """
    Protocol defining the callback interface for progress updates.

    Implementations should handle updates without raising exceptions
    to avoid interrupting the main processing flow.

    Example Celery implementation:
        def celery_progress_callback(update: ProgressUpdate) -> None:
            self.update_state(
                state=update.stage.value,
                meta=update.to_dict()
            )
    """

    def __call__(self, update: ProgressUpdate) -> None:
        """
        Handle a progress update.

        Args:
            update: ProgressUpdate with current processing state

        Note:
            Should not raise exceptions. Log errors internally.
        """
        ...


# =============================================================================
# Response Models (Part 2: Integration Layer)
# =============================================================================

# Import shared cost metrics (shared between GitHub and Jira services)
from qm_app.services.shared.models.cost_metrics import ActivitySummaryCostMetrics


@dataclass
class UserActivitySummary:
    """
    LLM-generated summary of a user's Jira activity.

    Attributes:
        user_email: User's email address
        user_name: User's display name
        time_range: Tuple of (start_time, end_time) ISO strings
        non_customer_count: Number of non-customer issues
        customer_count: Number of customer issues
        rca_customer_count: Customer issues with RCA update
        rca_non_customer_count: Non-customer issues with RCA update
        processed_customer_count: Customer issues processed
        reported_issue_count: Issues reported by user
        closed_issue_count: Issues closed by user
        summary: LLM-generated natural language summary (Part 3)
        key_activities: Tuple of key activities identified (Part 3)
        non_customer_summary: Summary of non-customer work (Part 3)
        customer_summary: Summary of customer issue work (Part 3)
        success: Whether summarization succeeded
        error_message: Error description if failed
        issues: List of UserJiraActivity for reference
    """
    user_email: str
    user_name: Optional[str] = None
    time_range: Tuple[str, str] = field(default_factory=lambda: ("", ""))
    non_customer_count: int = 0
    customer_count: int = 0
    rca_customer_count: int = 0
    rca_non_customer_count: int = 0
    processed_customer_count: int = 0
    reported_issue_count: int = 0
    closed_issue_count: int = 0
    summary: Optional[str] = None
    key_activities: Tuple[str, ...] = field(default_factory=tuple)
    non_customer_summary: Optional[str] = None
    customer_summary: Optional[str] = None
    success: bool = False
    error_message: Optional[str] = None
    issues: List['UserJiraActivity'] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'user_email': self.user_email,
            'user_name': self.user_name,
            'time_range': {
                'start_time': self.time_range[0],
                'end_time': self.time_range[1],
            },
            'non_customer_count': self.non_customer_count,
            'customer_count': self.customer_count,
            'rca_customer_count': self.rca_customer_count,
            'rca_non_customer_count': self.rca_non_customer_count,
            'processed_customer_count': self.processed_customer_count,
            'reported_issue_count': self.reported_issue_count,
            'closed_issue_count': self.closed_issue_count,
            'summary': self.summary,
            'key_activities': list(self.key_activities),
            'non_customer_summary': self.non_customer_summary,
            'customer_summary': self.customer_summary,
            'success': self.success,
            'error_message': self.error_message,
        }

    @classmethod
    def from_error(cls, user_email: str, error_message: str) -> 'UserActivitySummary':
        """Factory method to create error result."""
        return cls(
            user_email=user_email,
            success=False,
            error_message=error_message
        )

    @classmethod
    def from_activity(
        cls,
        activity: 'UserJiraActivity',
        summary: Optional[str] = None,
        key_activities: Optional[List[str]] = None
    ) -> 'UserActivitySummary':
        """Factory method to create from UserJiraActivity."""
        return cls(
            user_email=activity.user_email,
            user_name=activity.user_name,
            time_range=activity.time_range,
            non_customer_count=activity.non_customer_count,
            customer_count=activity.customer_count,
            rca_customer_count=activity.rca_customer_count,
            rca_non_customer_count=activity.rca_non_customer_count,
            processed_customer_count=activity.processed_customer_count,
            reported_issue_count=activity.reported_issue_count,
            closed_issue_count=activity.closed_issue_count,
            summary=summary,
            key_activities=tuple(key_activities or []),
            success=True,
            issues=[activity]
        )


@dataclass
class JiraActivitySummaryResponse:
    """
    Complete response containing summaries for all users.

    Attributes:
        request_params: Original request parameters
        user_summaries: List of UserActivitySummary objects
        total_users: Number of users analyzed
        total_non_customer_issues: Aggregate non-customer issue count
        total_customer_issues: Aggregate customer issue count
        cost_metrics: LLM usage and cost metrics (Part 3)
        generated_at: Timestamp of response generation
        success: Overall success status
        errors: List of any errors encountered
    """
    request_params: JiraActivitySummaryRequest
    user_summaries: List[UserActivitySummary]
    total_users: int
    total_non_customer_issues: int
    total_customer_issues: int
    cost_metrics: ActivitySummaryCostMetrics
    generated_at: datetime
    success: bool
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to JSON-serializable dictionary."""
        return {
            'request_params': self.request_params.to_dict(),
            'user_summaries': [s.to_dict() for s in self.user_summaries],
            'total_users': self.total_users,
            'total_non_customer_issues': self.total_non_customer_issues,
            'total_customer_issues': self.total_customer_issues,
            'cost_metrics': self.cost_metrics.to_dict() if self.cost_metrics else None,
            'generated_at': self.generated_at.isoformat(),
            'success': self.success,
            'errors': self.errors,
        }

    def to_json(self) -> str:
        """Convert to JSON string."""
        import json
        return json.dumps(self.to_dict(), indent=2)

    @classmethod
    def from_summaries(
        cls,
        request: JiraActivitySummaryRequest,
        user_summaries: List[UserActivitySummary],
        cost_metrics: Optional[ActivitySummaryCostMetrics] = None
    ) -> 'JiraActivitySummaryResponse':
        """Factory method to create response from list of user summaries."""
        total_non_customer = sum(s.non_customer_count for s in user_summaries)
        total_customer = sum(s.customer_count for s in user_summaries)
        errors = [s.error_message for s in user_summaries if s.error_message]

        return cls(
            request_params=request,
            user_summaries=user_summaries,
            total_users=len(user_summaries),
            total_non_customer_issues=total_non_customer,
            total_customer_issues=total_customer,
            cost_metrics=cost_metrics or ActivitySummaryCostMetrics(),
            generated_at=datetime.now(),
            success=len(errors) == 0,
            errors=errors
        )
