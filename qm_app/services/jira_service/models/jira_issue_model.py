"""
Jira data models using dataclasses for type safety and better structure.
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any

from qm_app.services.jira_service.models.jira_data_model import JiraDescription


@dataclass
class JiraComment:
    """Represents a Jira issue comment."""
    id: str
    body: str
    author: Optional[str] = None
    created: Optional[str] = None
    updated: Optional[str] = None

    @classmethod
    def from_dict(cls, comment_data: Dict[str, Any]) -> 'JiraComment':
        """Create JiraComment from dictionary data."""
        return cls(
            id=comment_data.get('id', ''),
            body=comment_data.get('body', ''),
            author=comment_data.get('author'),
            created=comment_data.get('created'),
            updated=comment_data.get('updated')
        )

    def to_dict(self) -> Dict[str, Any]:
        """Convert JiraComment to dictionary."""
        return {
            'id': self.id,
            'body': self.body,
            'author': self.author,
            'created': self.created,
            'updated': self.updated
        }


@dataclass
class JiraLatestStatus:
    """
    Represents the Latest Status field with both raw ADF and extracted text.

    Preserves the raw Atlassian Document Format (ADF) structure for style retention
    when updating the field, while also providing extracted plain text for display/analysis.

    Attributes:
        raw_adf: Raw Atlassian Document Format structure (for updates)
        text: Extracted plain text (for display/analysis)
        type: ADF document type (default: "doc")
        version: ADF version (default: 1)
    """
    raw_adf: Optional[Dict[str, Any]] = None
    text: str = ""
    type: str = "doc"
    version: int = 1

    @classmethod
    def from_adf(cls, adf_data: Dict[str, Any], extracted_text: str = "") -> 'JiraLatestStatus':
        """
        Create JiraLatestStatus from raw ADF data.

        Args:
            adf_data: Raw Atlassian Document Format dictionary
            extracted_text: Pre-extracted plain text content

        Returns:
            JiraLatestStatus instance
        """
        if not adf_data:
            return cls()

        return cls(
            raw_adf=adf_data,
            text=extracted_text,
            type=adf_data.get('type', 'doc'),
            version=adf_data.get('version', 1)
        )

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'JiraLatestStatus':
        """Create JiraLatestStatus from dictionary data."""
        if not data:
            return cls()
        return cls(
            raw_adf=data.get('raw_adf'),
            text=data.get('text', ''),
            type=data.get('type', 'doc'),
            version=data.get('version', 1)
        )

    def to_dict(self) -> Dict[str, Any]:
        """Convert JiraLatestStatus to dictionary."""
        return {
            'raw_adf': self.raw_adf,
            'text': self.text,
            'type': self.type,
            'version': self.version
        }

    def get_adf_for_update(self) -> Optional[Dict[str, Any]]:
        """
        Get the ADF structure for Jira API update.

        Returns:
            Raw ADF dictionary suitable for Jira API updates
        """
        return self.raw_adf

    def has_content(self) -> bool:
        """Check if the latest status has any content."""
        return bool(self.raw_adf or self.text)


@dataclass
class JiraADFField:
    """
    Represents a Jira field with ADF (Atlassian Document Format) content.

    Similar to JiraLatestStatus but more generic for any ADF-based custom field.

    Attributes:
        raw_adf: Raw Atlassian Document Format structure (for updates)
        text: Extracted plain text (for display/analysis)
        field_id: The custom field ID (e.g., 'customfield_10049')
    """
    raw_adf: Optional[Dict[str, Any]] = None
    text: str = ""
    field_id: str = ""

    @classmethod
    def from_adf(cls, adf_data: Dict[str, Any], extracted_text: str = "", field_id: str = "") -> 'JiraADFField':
        """Create JiraADFField from raw ADF data."""
        if not adf_data:
            return cls(field_id=field_id)

        return cls(
            raw_adf=adf_data,
            text=extracted_text,
            field_id=field_id
        )

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'JiraADFField':
        """Create JiraADFField from dictionary data."""
        if not data:
            return cls()
        return cls(
            raw_adf=data.get('raw_adf'),
            text=data.get('text', ''),
            field_id=data.get('field_id', '')
        )

    def to_dict(self) -> Dict[str, Any]:
        """Convert JiraADFField to dictionary."""
        return {
            'raw_adf': self.raw_adf,
            'text': self.text,
            'field_id': self.field_id
        }

    def has_content(self) -> bool:
        """Check if the field has any content."""
        return bool(self.raw_adf or self.text)


@dataclass
class JiraCustomFields:
    """
    Represents a collection of Jira custom fields.

    This dataclass provides a flexible container for storing custom field values
    fetched from Jira. Each custom field can be configured in jira_custom_field.yaml.

    Attributes:
        affected_customers: Affected customers field (ADF format with extracted text)
        additional_fields: Dictionary for future custom fields
    """
    affected_customers: Optional['JiraADFField'] = None
    additional_fields: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'JiraCustomFields':
        """Create JiraCustomFields from dictionary data."""
        if not data:
            return cls()

        affected_customers = None
        if 'affected_customers' in data and data['affected_customers']:
            affected_customers = JiraADFField.from_dict(data['affected_customers'])

        return cls(
            affected_customers=affected_customers,
            additional_fields=data.get('additional_fields', {})
        )

    def to_dict(self) -> Dict[str, Any]:
        """Convert JiraCustomFields to dictionary."""
        result = {
            'additional_fields': self.additional_fields
        }
        if self.affected_customers:
            result['affected_customers'] = self.affected_customers.to_dict()
        return result

    def has_content(self) -> bool:
        """Check if any custom fields have content."""
        has_affected = self.affected_customers is not None and self.affected_customers.has_content()
        has_additional = len(self.additional_fields) > 0
        return has_affected or has_additional


@dataclass
class JiraIssue:
    """
    Represents a complete Jira issue with all fields and comments.
    This dataclass wraps the dictionary structure for better type safety.
    """
    key: str
    id: str
    summary: str
    description: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[str] = None
    assignee: Optional[str] = None
    reporter: Optional[str] = None
    created: Optional[str] = None
    updated: Optional[str] = None
    issuetype: Optional[str] = None
    project: Optional[str] = None
    labels: List[str] = field(default_factory=list)
    components: List[str] = field(default_factory=list)
    fixVersions: List[str] = field(default_factory=list)
    resolution: Optional[str] = None
    url: str = ""
    comments: List[JiraComment] = field(default_factory=list)
    proposed_owner: Optional[str] = None  # suggested owner based on analysis for customer defects

    # Owner assignment details (from LLM analysis)
    owner_assignment: Optional['OwnerAssignment'] = None  # Full assignment details including reason

    # Latest Status field (preserves ADF structure for style retention)
    latest_status: Optional['JiraLatestStatus'] = None

    # Custom fields container for extensible field storage
    custom_fields: Optional['JiraCustomFields'] = None

    # Additional metadata fields
    cached_at: Optional[float] = None
    fetch_timestamp: Optional[float] = None

    @property
    def extract_description(self) -> JiraDescription:
        """
        Extract description text from Jira PropertyHolder or string field.

        Uses the universal ADF parser utilities for consistent parsing.

        Returns:
            JiraDescription object with structured content
        """
        # Import here to avoid circular imports
        from qm_app.services.jira_service.utils.adf_parser import parse_adf_description
        return parse_adf_description(self.description)

    @property
    def description_text(self) -> str:
        """
        Get plain text description (flattened).

        Convenience property for getting description as plain text
        without ADF structure.

        Returns:
            Plain text string of description content
        """
        # Import here to avoid circular imports
        from qm_app.services.jira_service.utils.adf_parser import extract_text_flat
        return extract_text_flat(self.description)

    @classmethod
    def from_dict(cls, issue_data: Dict[str, Any]) -> 'JiraIssue':
        """
        Create JiraIssue from dictionary data (from API response).
        Args:
            issue_data: Dictionary containing issue data from Jira API
        Returns:
            JiraIssue instance
        """
        # Convert comments from dict to JiraComment objects
        comments = []
        if 'comments' in issue_data:
            comments = [
                JiraComment.from_dict(comment)
                for comment in issue_data['comments']
            ]

        # Parse owner_assignment if present
        owner_assignment = None
        if 'owner_assignment' in issue_data:
            assignment_data = issue_data['owner_assignment']
            if assignment_data:
                owner_assignment = OwnerAssignment.from_dict(assignment_data)

        # Parse latest_status if present
        latest_status = None
        if 'latest_status' in issue_data:
            status_data = issue_data['latest_status']
            if status_data:
                latest_status = JiraLatestStatus.from_dict(status_data)

        # Parse custom_fields if present
        custom_fields = None
        if 'custom_fields' in issue_data:
            custom_fields_data = issue_data['custom_fields']
            if custom_fields_data:
                custom_fields = JiraCustomFields.from_dict(custom_fields_data)

        return cls(
            key=issue_data.get('key', ''),
            id=issue_data.get('id', ''),
            summary=issue_data.get('summary', ''),
            description=issue_data.get('description'),
            status=issue_data.get('status'),
            priority=issue_data.get('priority'),
            assignee=issue_data.get('assignee'),
            reporter=issue_data.get('reporter'),
            created=issue_data.get('created'),
            updated=issue_data.get('updated'),
            issuetype=issue_data.get('issuetype'),
            project=issue_data.get('project'),
            labels=issue_data.get('labels', []),
            components=issue_data.get('components', []),
            fixVersions=issue_data.get('fixVersions', []),
            resolution=issue_data.get('resolution'),
            url=issue_data.get('url', ''),
            comments=comments,
            proposed_owner=issue_data.get('proposed_owner'),
            owner_assignment=owner_assignment,
            latest_status=latest_status,
            custom_fields=custom_fields,
            cached_at=issue_data.get('cached_at'),
            fetch_timestamp=issue_data.get('fetch_timestamp')
        )

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert JiraIssue to dictionary format.
        Returns:
            Dictionary representation of the issue
        """
        result = {
            'key': self.key,
            'id': self.id,
            'summary': self.summary,
            'description': self.description,
            'status': self.status,
            'priority': self.priority,
            'assignee': self.assignee,
            'reporter': self.reporter,
            'created': self.created,
            'updated': self.updated,
            'issuetype': self.issuetype,
            'project': self.project,
            'labels': self.labels,
            'components': self.components,
            'fixVersions': self.fixVersions,
            'resolution': self.resolution,
            'url': self.url,
            'comments': [comment.to_dict() for comment in self.comments],
            'proposed_owner': self.proposed_owner,
            'cached_at': self.cached_at,
            'fetch_timestamp': self.fetch_timestamp
        }

        # Include owner_assignment if present
        if self.owner_assignment:
            result['owner_assignment'] = self.owner_assignment.to_dict()

        # Include latest_status if present
        if self.latest_status:
            result['latest_status'] = self.latest_status.to_dict()

        # Include custom_fields if present
        if self.custom_fields:
            result['custom_fields'] = self.custom_fields.to_dict()

        return result

    def add_comment(self, comment: JiraComment) -> None:
        """Add a comment to the issue."""
        self.comments.append(comment)

    def get_comment_count(self) -> int:
        """Get the number of comments on this issue."""
        return len(self.comments)

    def get_latest_comment(self) -> Optional[JiraComment]:
        """Get the most recent comment on this issue."""
        if not self.comments:
            return None

        # Sort by created date if available, otherwise return the last one
        try:
            sorted_comments = sorted(
                self.comments,
                key=lambda c: c.created or '',
                reverse=True
            )
            return sorted_comments[0]
        except (TypeError, ValueError):
            # Fallback to last comment if sorting fails
            return self.comments[-1]

    def has_assignee(self) -> bool:
        """Check if the issue has an assignee."""
        return self.assignee is not None and self.assignee.strip() != ''

    def is_resolved(self) -> bool:
        """Check if the issue is resolved."""
        return self.resolution is not None

    def get_age_days(self) -> Optional[int]:
        """
        Get the age of the issue in days since creation.
        Returns:
            Number of days since creation, or None if created date is not available
        """
        if not self.created:
            return None

        try:
            # Parse Jira date format (ISO 8601)
            from datetime import datetime
            created_date = datetime.fromisoformat(self.created.replace('Z', '+00:00'))
            now = datetime.now(created_date.tzinfo)
            return (now - created_date).days
        except (ValueError, AttributeError):
            return None


@dataclass
class JiraBatchResult:
    """
    Represents the result of a batch operation on Jira issues.
    """
    total_requested: int
    successfully_fetched: int
    successfully_saved: int = 0
    errors: int = 0
    success_rate: float = 0.0
    issues: List[JiraIssue] = field(default_factory=list)
    error_messages: List[str] = field(default_factory=list)
    processing_time_seconds: float = 0.0

    def __post_init__(self):
        """Calculate derived fields after initialization."""
        self.errors = self.total_requested - self.successfully_fetched
        if self.total_requested > 0:
            self.success_rate = (self.successfully_fetched / self.total_requested) * 100
        else:
            self.success_rate = 0.0

    def add_issue(self, issue: JiraIssue) -> None:
        """Add a successfully fetched issue to the results."""
        self.issues.append(issue)
        self.successfully_fetched = len(self.issues)

    def add_error(self, error_message: str) -> None:
        """Add an error message to the results."""
        self.error_messages.append(error_message)

    def to_dict(self) -> Dict[str, Any]:
        """Convert batch result to dictionary format."""
        return {
            'total_requested': self.total_requested,
            'successfully_fetched': self.successfully_fetched,
            'successfully_saved': self.successfully_saved,
            'errors': self.errors,
            'success_rate': self.success_rate,
            'issues': [issue.to_dict() for issue in self.issues],
            'error_messages': self.error_messages,
            'processing_time_seconds': self.processing_time_seconds
        }

    def get_successful_keys(self) -> List[str]:
        """Get list of successfully fetched issue keys."""
        return [issue.key for issue in self.issues]

    def get_summary(self) -> str:
        """Get a human-readable summary of the batch operation."""
        return (
            f"Batch Result: {self.successfully_fetched}/{self.total_requested} issues "
            f"({self.success_rate:.1f}% success rate) in {self.processing_time_seconds:.2f}s"
        )


@dataclass
class OwnerAssignment:
    """Represents an owner assignment result from LLM analysis."""
    owner_name: Optional[str]
    confidence: float = 0.5
    reason: str = 'Auto-assigned by LLM'

    def to_dict(self) -> Dict[str, Any]:
        """Convert owner assignment to dictionary."""
        return {
            'owner_name': self.owner_name,
            'confidence': self.confidence,
            'reason': self.reason
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'OwnerAssignment':
        """Create OwnerAssignment from dictionary data."""
        return cls(
            owner_name=data.get('owner_name'),
            confidence=float(data.get('confidence', 0.5)),
            reason=data.get('reason', 'Auto-assigned by LLM')
        )


@dataclass
class JiraAssignmentRecord:
    """Represents a single issue assignment record."""
    issue_key: str
    assigned_to: Optional[str] = None
    status: str = 'pending'  # 'success', 'failed', 'skipped'
    error_message: Optional[str] = None
    timestamp: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert assignment record to dictionary."""
        return {
            'issue_key': self.issue_key,
            'assigned_to': self.assigned_to,
            'status': self.status,
            'error_message': self.error_message,
            'timestamp': self.timestamp
        }


@dataclass
class JiraAssignmentStats:
    """
    Represents statistics for Jira issue assignment operations.
    Tracks total issues processed, success/failure counts, and individual assignments.
    """
    total: int
    assigned: int = 0
    failed: int = 0
    skipped: int = 0
    assignments: List[JiraAssignmentRecord] = field(default_factory=list)

    def add_assignment(self, record: JiraAssignmentRecord) -> None:
        """Add an assignment record and update counters."""
        self.assignments.append(record)
        if record.status == 'success':
            self.assigned += 1
        elif record.status == 'failed':
            self.failed += 1
        elif record.status == 'skipped':
            self.skipped += 1

    def merge(self, other: 'JiraAssignmentStats') -> None:
        """
        Merge another JiraAssignmentStats into this one.
        Used for combining batch statistics.

        Args:
            other: Another JiraAssignmentStats object to merge
        """
        self.total += other.total
        self.assigned += other.assigned
        self.failed += other.failed
        self.skipped += other.skipped
        self.assignments.extend(other.assignments)

    def get_success_rate(self) -> float:
        """Calculate the success rate as a percentage."""
        if self.total == 0:
            return 0.0
        return (self.assigned / self.total) * 100

    def to_dict(self) -> Dict[str, Any]:
        """Convert assignment stats to dictionary format."""
        return {
            'total': self.total,
            'assigned': self.assigned,
            'failed': self.failed,
            'skipped': self.skipped,
            'assignments': [record.to_dict() for record in self.assignments]
        }

    @classmethod
    def from_dict(cls, stats_data: Dict[str, Any]) -> 'JiraAssignmentStats':
        """Create JiraAssignmentStats from dictionary data."""
        assignments = []
        if 'assignments' in stats_data:
            assignments = [
                JiraAssignmentRecord(
                    issue_key=a.get('issue_key', ''),
                    assigned_to=a.get('assigned_to'),
                    status=a.get('status', 'pending'),
                    error_message=a.get('error_message'),
                    timestamp=a.get('timestamp')
                )
                for a in stats_data['assignments']
            ]

        return cls(
            total=stats_data.get('total', 0),
            assigned=stats_data.get('assigned', 0),
            failed=stats_data.get('failed', 0),
            skipped=stats_data.get('skipped', 0),
            assignments=assignments
        )

    def get_summary(self) -> str:
        """Get a human-readable summary of the assignment operation."""
        return (
            f"Assignment Stats: {self.assigned}/{self.total} assigned "
            f"({self.get_success_rate():.1f}% success), "
            f"{self.failed} failed, {self.skipped} skipped"
        )


@dataclass
class JiraSyncResult:
    """
    Represents the result of a sync operation (fetch from Jira + save to database).
    """
    batch_result: JiraBatchResult
    database_operations: Dict[str, Any] = field(default_factory=dict)
    cache_operations: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert sync result to dictionary format."""
        result = self.batch_result.to_dict()
        result.update({
            'database_operations': self.database_operations,
            'cache_operations': self.cache_operations
        })
        return result

    def get_summary(self) -> str:
        """Get a human-readable summary of the sync operation."""
        base_summary = self.batch_result.get_summary()
        db_saved = self.database_operations.get('saved_count', 0)
        return f"{base_summary}, {db_saved} saved to database"
