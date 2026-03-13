"""
Jira Search Result Models

This module defines data models for Jira search results and fetch options.
"""

from typing import List
from dataclasses import dataclass, field


@dataclass
class JiraFetchOptions:
    """
    Configuration options for fetching Jira issue data.

    This dataclass consolidates all fetch options into a single object,
    making it easy to add new options without changing method signatures.

    Usage:
        # Default options (fetch nothing extra)
        options = JiraFetchOptions()

        # Fetch specific fields
        options = JiraFetchOptions(
            comments=True,
            latest_status=True,
            custom_fields=['affected_customers', 'release']
        )

        # Use preset for customer defects
        options = JiraFetchOptions.for_customer_defects()

        # Use preset for RCA workflow
        options = JiraFetchOptions.for_rca_workflow()

    Attributes:
        comments: Whether to fetch issue comments
        latest_status: Whether to fetch the Latest Status[Paragraph] field
        custom_fields: List of custom field keys to fetch (from jira_custom_field.yaml)
                       E.g., ['affected_customers', 'release', 'my_custom_field']
        include_raw_adf: Whether to include raw ADF structure (for update operations)
    """
    comments: bool = False
    latest_status: bool = False
    custom_fields: List[str] = field(default_factory=list)
    include_raw_adf: bool = True  # Include raw ADF for custom fields by default

    def __post_init__(self):
        """Validate and normalize options."""
        # Convert custom_fields to list if it's a set or tuple
        if isinstance(self.custom_fields, (set, tuple)):
            self.custom_fields = list(self.custom_fields)

    @property
    def fetch_any_custom_fields(self) -> bool:
        """Check if any custom fields are requested."""
        return len(self.custom_fields) > 0

    @property
    def fetch_affected_customers(self) -> bool:
        """Check if affected_customers field is requested."""
        return 'affected_customers' in self.custom_fields

    def with_custom_field(self, field_name: str) -> 'JiraFetchOptions':
        """
        Return a new JiraFetchOptions with an additional custom field.
        Fluent builder pattern for chaining.

        Args:
            field_name: Custom field key from jira_custom_field.yaml

        Returns:
            New JiraFetchOptions instance with the field added
        """
        new_fields = self.custom_fields.copy()
        if field_name not in new_fields:
            new_fields.append(field_name)
        return JiraFetchOptions(
            comments=self.comments,
            latest_status=self.latest_status,
            custom_fields=new_fields,
            include_raw_adf=self.include_raw_adf
        )

    def with_comments(self) -> 'JiraFetchOptions':
        """Return a new JiraFetchOptions with comments enabled."""
        return JiraFetchOptions(
            comments=True,
            latest_status=self.latest_status,
            custom_fields=self.custom_fields.copy(),
            include_raw_adf=self.include_raw_adf
        )

    def with_latest_status(self) -> 'JiraFetchOptions':
        """Return a new JiraFetchOptions with latest_status enabled."""
        return JiraFetchOptions(
            comments=self.comments,
            latest_status=True,
            custom_fields=self.custom_fields.copy(),
            include_raw_adf=self.include_raw_adf
        )

    # ============================================================
    # FACTORY METHODS (Presets for common use cases)
    # Add new presets here when adding new workflows
    # ============================================================

    @classmethod
    def default(cls) -> 'JiraFetchOptions':
        """Default options - fetch basic issue data only."""
        return cls()

    @classmethod
    def for_customer_defects(cls) -> 'JiraFetchOptions':
        """
        Preset for Customer Defects workflow.
        Fetches affected_customers custom field.
        """
        return cls(
            comments=False,
            latest_status=False,
            custom_fields=['affected_customers']
        )

    @classmethod
    def for_rca_workflow(cls) -> 'JiraFetchOptions':
        """
        Preset for RCA (Root Cause Analysis) workflow.
        Fetches comments and latest_status for RCA generation.
        """
        return cls(
            comments=True,
            latest_status=True,
            custom_fields=['affected_customers']
        )

    @classmethod
    def for_full_details(cls) -> 'JiraFetchOptions':
        """
        Preset for fetching full issue details.
        Use sparingly as this is more expensive.
        """
        return cls(
            comments=True,
            latest_status=True,
            custom_fields=['affected_customers', 'release']
        )

    def to_cache_key_suffix(self) -> str:
        """
        Generate a cache key suffix based on fetch options.
        This ensures different fetch configurations have different cache entries.

        Returns:
            String suffix for cache key
        """
        parts = []
        if self.comments:
            parts.append('comments')
        if self.latest_status:
            parts.append('latest_status')
        if self.custom_fields:
            # Sort for consistent cache keys
            parts.append(f"cf:{','.join(sorted(self.custom_fields))}")

        return '_'.join(parts) if parts else 'basic'

    def __repr__(self) -> str:
        """String representation for debugging."""
        return (
            f"JiraFetchOptions(comments={self.comments}, "
            f"latest_status={self.latest_status}, "
            f"custom_fields={self.custom_fields})"
        )


@dataclass
class JiraSearchResult:
    """
    Model representing the result of a Jira search query.

    Attributes:
        total: Total number of issues matching the query
        start_at: Starting index for pagination
        issue_keys: List of issue keys in the result set
        jql_query: The JQL query that was executed
        has_more: Whether there are more results available
        cached: Whether the result was retrieved from cache
    """
    total: int
    start_at: int
    issue_keys: List[str]
    jql_query: str
    has_more: bool
    cached: bool = False

    def to_dict(self):
        """Convert the model to a dictionary."""
        return {
            'total': self.total,
            'start_at': self.start_at,
            'issue_keys': self.issue_keys,
            'jql_query': self.jql_query,
            'has_more': self.has_more,
            'cached': self.cached
        }

    @classmethod
    def from_dict(cls, data: dict):
        """Create a JiraSearchResult from a dictionary."""
        return cls(
            total=data.get('total', 0),
            start_at=data.get('start_at', 0),
            issue_keys=data.get('issue_keys', []),
            jql_query=data.get('jql_query', ''),
            has_more=data.get('has_more', False),
            cached=data.get('cached', False)
        )
