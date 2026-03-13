"""
Data models and classes for Jira Test Set Copy operations.
Defines the data structures used throughout the test set copy workflow.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Callable
from enum import Enum
from datetime import datetime


@dataclass
class MediaMappingResult:
    old_media_id: str
    filename: str
    status: str                      # "SUCCESS" | "FAILED"
    new_media_id: Optional[str] = None
    error_message: Optional[str] = None


class CopyOperationStatus(Enum):
    """Status enum for copy operations"""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    SUCCESS = "success"
    PARTIAL_SUCCESS = "partial_success"
    WARNING = "warning"
    ERROR = "error"
    CANCELLED = "cancelled"


class ObjectType(Enum):
    """Types of Jira objects that can be resolved"""
    SPRINT = "sprint"
    VERSION = "version"
    USER = "user"
    PROJECT = "project"
    ISSUE_TYPE = "issue_type"


@dataclass
class JiraInnerContent:
    type: str = ""
    text: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        result = {}
        for key, value in self.__dict__.items():
            if hasattr(value, 'to_dict'):
                result[key] = value.to_dict()
            else:
                result[key] = value
        return result


@dataclass
class JiraContent:
    """Represents Jira content"""
    type: str = "paragraph"
    content: List[JiraInnerContent] = field(default_factory=lambda: [])

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        result = {}
        for key, value in self.__dict__.items():
            if isinstance(value, list):
                result[key] = [item.to_dict() if hasattr(item, 'to_dict') else item for item in value]
            elif hasattr(value, 'to_dict'):
                result[key] = value.to_dict()
            else:
                result[key] = value
        return result


@dataclass
class JiraDescription:
    """Represents Jira description"""
    type: str = "doc"
    version: int = 1
    content: List[JiraContent] = field(default_factory=lambda: [JiraContent()])

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        result = {}
        for key, value in self.__dict__.items():
            if isinstance(value, list):
                result[key] = [item.to_dict() if hasattr(item, 'to_dict') else item for item in value]
            elif hasattr(value, 'to_dict'):
                result[key] = value.to_dict()
            else:
                result[key] = value
        return result


@dataclass
class JiraTaskFields:
    summary: str = "Test Task Copy"
    issuetype: dict = field(default_factory=lambda: {'name': 'Task'})  # Test Set, Task
    assignee: dict = field(default_factory=lambda: {'accountId': '5c6689ca27daf22edc5dc5be', 'active': True})
    parent: dict = field(default_factory=lambda: {'key': 'QAC-215'})  # parent key
    project: dict = field(default_factory=lambda: {'key': 'QAC'})

    def to_dict(self) -> Dict[str, Any]:
        return self.__dict__

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'JiraTaskFields':
        """Convert dictionary to JiraTaskFields model"""
        return cls(**data)


@dataclass
class JiraTestSetFields:
    """
    Represents Jira Test Set fields for copy operations.

    Extended to include ADF description support:
    - description_adf: Raw ADF structure for preserving formatting
    - description_text: Plain text for display/logging

    The existing `description` field (JiraDescription) is kept for
    backward compatibility with existing code.
    """
    issuetype: dict = field(default_factory=lambda: {'name': 'Test Set'})
    assignee: Optional[dict] = None
    customfield_10039: float = 0.75
    subtasks: List[dict] = field(default_factory=lambda: [])  # key of subtasks, should be removed when prepare fields
    sprint: str = "None"  # Sprint name
    customfield_10020: int = 175  # Sprint ID as a number, not a dict
    customfield_10225: dict = field(default_factory=lambda: {'value': "Functional"})  # Type: Functional
    customfield_10322: dict = field(default_factory=lambda: {'value': "Unexecuted"})  # Result: Unexecuted
    customfield_10422: dict = field(default_factory=lambda: {'name': '25.11'})
    customfield_10423: dict = field(default_factory=lambda: {'value': "Release Validation"})  # Stage: Release Validation
    issueLinks: List[dict] = field(default_factory=lambda: [])  # store key and type_name (Groups)
    project: dict = field(default_factory=lambda: {'key': 'QAC'})
    description: JiraDescription = field(default_factory=lambda: JiraDescription())
    summary: str = "Test Copy"

    # NEW: ADF Description fields for preserving formatting
    description_adf: Optional[Dict[str, Any]] = None
    description_text: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert to dictionary for serialization.

        If description_adf exists, it takes precedence for the 'description'
        field in the output (for Jira API compatibility).
        """
        result = {}
        for key, value in self.__dict__.items():
            # Skip internal ADF fields in basic serialization
            if key in ('description_adf', 'description_text'):
                # Include them separately
                result[key] = value
                continue

            if hasattr(value, 'to_dict'):
                result[key] = value.to_dict()
            else:
                result[key] = value
        return result

    def to_dict_for_jira_api(self) -> Dict[str, Any]:
        """
        Convert to dictionary for Jira API create/update calls.

        Uses description_adf if available, otherwise falls back to
        the JiraDescription model's to_dict().
        """
        result = self.to_dict()

        # Remove internal tracking fields
        result.pop('description_adf', None)
        result.pop('description_text', None)

        # Use ADF description if available
        if self.description_adf:
            result['description'] = self.description_adf
        elif self.description and hasattr(self.description, 'to_dict'):
            result['description'] = self.description.to_dict()

        return result

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'JiraTestSetFields':
        """
        Convert dictionary to JiraTestSetFields model.

        Handles both standard dict format and Jira API response format.
        """
        # Handle description_adf if present
        description_adf = data.pop('description_adf', None)
        description_text = data.pop('description_text', '')

        # Handle JiraDescription conversion
        if 'description' in data:
            desc_data = data['description']
            if isinstance(desc_data, dict) and 'type' in desc_data:
                # It's an ADF structure - store as description_adf
                if description_adf is None:
                    description_adf = desc_data
                # Also create JiraDescription for compatibility
                data['description'] = JiraDescription(
                    type=desc_data.get('type', 'doc'),
                    version=desc_data.get('version', 1),
                    content=[]  # Content parsing handled separately
                )
            elif isinstance(desc_data, JiraDescription):
                pass  # Already a JiraDescription object
            else:
                data['description'] = JiraDescription()

        instance = cls(**data)
        instance.description_adf = description_adf
        instance.description_text = description_text
        return instance


@dataclass
class CopyResult:
    """Result of a single copy operation"""
    original_key: str
    new_key: Optional[str] = None
    status: CopyOperationStatus = CopyOperationStatus.PENDING
    error_message: Optional[str] = None
    updated_fields: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "original_key": self.original_key,
            "new_key": self.new_key,
            "status": self.status.value,
            "error_message": self.error_message,
            "updated_fields": self.updated_fields
        }


@dataclass
class BatchCopyResult:
    """Result of batch copy operations"""
    total_processed: int = 0
    successful_copies: int = 0
    failed_copies: int = 0
    results: List[CopyResult] = field(default_factory=list)
    errors: List[Dict[str, str]] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    test_set_keys: List[str] = field(default_factory=list)  # List of successfully created test set keys
    test_set_links: List[str] = field(default_factory=list)  # List of Jira links for created test sets

    def add_result(self, result: CopyResult, jira_base_url: str = "https://strategyagile.atlassian.net"):
        """Add a copy result to the batch"""
        self.results.append(result)
        self.total_processed += 1

        if result.status == CopyOperationStatus.SUCCESS:
            self.successful_copies += 1
            # Add test set key and link for successful copies
            if result.new_key:
                self.test_set_keys.append(result.new_key)
                link = f"{jira_base_url}/browse/{result.new_key}"
                self.test_set_links.append(link)
        else:
            self.failed_copies += 1
            if result.error_message:
                self.errors.append({
                    "key": result.original_key,
                    "error": result.error_message
                })

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "total_processed": self.total_processed,
            "successful_copies": self.successful_copies,
            "failed_copies": self.failed_copies,
            "results": [r.to_dict() for r in self.results],
            "errors": self.errors,
            "warnings": self.warnings,
            "test_set_keys": self.test_set_keys,
            "test_set_links": self.test_set_links
        }


@dataclass
class JiraCopyRequest:
    """Request object for test set copy operations"""
    source_test_set_key: str
    target_version: dict  # {id: str, name: str}
    sprint_mapping: dict  # {source_sprint_name: target_sprint_id} use source sprint name for jql and target sprint id for field update

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "source_test_set_key": self.source_test_set_key,
            "target_version": self.target_version,
            "sprint_mapping": self.sprint_mapping
        }


@dataclass
class JiraCopyResponse:
    """Response object for test set copy operations"""
    status: CopyOperationStatus
    new_test_set_key: Optional[str] = None
    # copied_test_cases: List[CopyResult] = field(default_factory=list)
    # resolved_objects: Optional[ResolvedObjects] = None
    # links_created: int = 0
    # filter_matches: int = 0
    operation_time: Optional[str] = None
    errors: List[Dict[str, str]] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.now)

    # Enhanced status tracking
    current_step: Optional[str] = None
    progress_percentage: int = 0
    step_details: List[Dict[str, Any]] = field(default_factory=list)
    retry_count: int = 0
    last_updated: datetime = field(default_factory=datetime.now)

    def add_error(self, error_type: str, message: str, step: Optional[str] = None):
        """Add an error to the response"""
        error = {"type": error_type, "message": message}
        if step:
            error["step"] = step
        self.errors.append(error)
        self.last_updated = datetime.now()

    def add_warning(self, message: str, step: Optional[str] = None):
        """Add a warning to the response"""
        warning = message
        if step:
            warning = f"[{step}] {message}"
        self.warnings.append(warning)
        self.last_updated = datetime.now()

    def update_step(self, step: str, progress: int, details: Optional[str] = None):
        """Update current step and progress"""
        self.current_step = step
        self.progress_percentage = progress
        self.last_updated = datetime.now()

        if details:
            self.step_details.append({
                "step": step,
                "progress": progress,
                "details": details,
                "timestamp": self.last_updated.isoformat()
            })

    def set_status(self, status: CopyOperationStatus, reason: Optional[str] = None):
        """Set the operation status with optional reason"""
        self.status = status
        self.last_updated = datetime.now()

        if reason:
            self.step_details.append({
                "status_change": status.value,
                "reason": reason,
                "timestamp": self.last_updated.isoformat()
            })

    def increment_retry(self):
        """Increment retry count"""
        self.retry_count += 1
        self.last_updated = datetime.now()

    def is_successful(self) -> bool:
        """Check if operation was successful"""
        return self.status in [CopyOperationStatus.SUCCESS, CopyOperationStatus.PARTIAL_SUCCESS]

    def has_warnings(self) -> bool:
        """Check if operation has warnings"""
        return len(self.warnings) > 0 or self.status == CopyOperationStatus.WARNING

    def has_errors(self) -> bool:
        """Check if operation has errors"""
        return len(self.errors) > 0 or self.status == CopyOperationStatus.ERROR

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "status": self.status.value,
            "new_test_set_key": self.new_test_set_key,
            # The code is creating a list of dictionaries by iterating over each `tc` object in
            # `self.copied_test_cases` and calling the `to_dict()` method on each `tc` object. This
            # will convert each `tc` object into a dictionary representation and store it in the list
            # `copied_test_cases`.
            # "copied_test_cases": [tc.to_dict() for tc in self.copied_test_cases],
            # "resolved_objects": self.resolved_objects.to_dict() if self.resolved_objects else None,
            # "links_created": self.links_created,
            # "filter_matches": self.filter_matches,
            "operation_time": self.operation_time,
            "errors": self.errors,
            "warnings": self.warnings,
            "created_at": self.created_at.isoformat(),
            "current_step": self.current_step,
            "progress_percentage": self.progress_percentage,
            "step_details": self.step_details,
            "retry_count": self.retry_count,
            "last_updated": self.last_updated.isoformat()
        }


@dataclass
class CacheConfig:
    """Configuration for caching behavior"""
    test_set_ttl: int = 3600  # 1 hour
    object_resolution_ttl: int = 1800  # 30 minutes
    filter_results_ttl: int = 900  # 15 minutes
    field_metadata_ttl: int = 86400  # 24 hours
    jql_results_ttl: int = 1800  # 30 minutes
    enable_cache: bool = True
    cache_key_prefix: str = "jira:copy_service"

    def get_cache_key(self, key_type: str, identifier: str) -> str:
        """Generate cache key with proper prefix"""
        return f"{self.cache_key_prefix}:{key_type}:{identifier}:v1"


# Cache key templates
CACHE_KEYS = {
    "test_set_data": "jira:test_set:{key}:v1",
    "test_case_links": "jira:test_set:{key}:links:v1",
    "filter_results": "jira:filter:{hash}:v1",
    "resolved_objects": "jira:objects:{type}:{identifier}:v1",
    "jql_results": "jira:jql:{hash}:results:v1",
    "field_metadata": "jira:fields:{project}:metadata:v1"
}
