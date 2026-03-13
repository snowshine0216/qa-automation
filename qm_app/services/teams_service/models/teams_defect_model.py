# File: qm_app/services/teams_service/models/teams_defect_model.py
"""
Teams Defect Notification Data Models

Data models for streamlining customer defect data for Microsoft Teams notifications.

This module provides:
    - TeamsDefectItem: Streamlined defect data (excludes 'description')
    - TeamsDefectNotification: Container for batch defect notifications
    - NotificationPriority: Priority levels for notification styling

Usage:
    from qm_app.services.teams_service.models.teams_defect_model import (
        TeamsDefectItem,
        TeamsDefectNotification,
    )
    
    # Transform API response
    notification = TeamsDefectNotification.from_api_response(api_response)
    
    # Get Jira URL for an item
    jira_base_url = jira_service.get_jira_server_info().get('baseUrl')
    url = notification.defects[0].get_jira_url(jira_base_url)

See Also:
    - CUSTOMER_DEFECTS_TEAMS_NOTIFICATION_PLAN.md
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from enum import Enum


class NotificationPriority(str, Enum):
    """Priority levels for notification styling."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


# Note: Jira base URL is obtained dynamically from JiraBaseService.get_jira_server_info()
# Example: jira_base_url = jira_service.get_jira_server_info().get('baseUrl')
# Returns: "https://strategyagile.atlassian.net"
# Browse URL: f"{jira_base_url}/browse/{issue_key}"


@dataclass
class TeamsDefectItem:
    """
    Streamlined defect data for Teams notification.

    This model excludes verbose fields like 'description' that are not
    suitable for Teams card display.

    Note:
        The `key` field is used to generate a clickable Jira URL.
        The base URL is obtained dynamically from JiraBaseService.get_jira_server_info()
        Format: {baseUrl}/browse/{issue-key}
        Example: https://strategyagile.atlassian.net/browse/BCDA-6788

    Attributes:
        key: Jira issue key (e.g., 'BCDA-6788')
        summary: Issue summary/title
        category: Defect category (e.g., 'unscheduled')
        status: Issue status (e.g., 'Open', 'In Progress')
        priority: Issue priority (e.g., 'High', 'Medium', 'Low')
        assignee: Current assignee name
        reporter: Issue reporter name
        proposed_owner: AI-proposed owner for the defect
        new_proposed_owner: User override of proposed owner
        reason: Reason for owner assignment
        confidence: AI confidence score (0.0 - 1.0)
        created: Issue creation timestamp
        updated: Last update timestamp
        issuetype: Jira issue type (e.g., 'Bug')
        project: Jira project key
        labels: List of issue labels
        components: List of component names
        url: Original URL from API response
        affected_customers: Comma-separated list of affected customers
    """
    key: str
    summary: str
    category: str
    status: str
    priority: str
    assignee: Optional[str] = None
    reporter: Optional[str] = None
    proposed_owner: Optional[str] = None
    new_proposed_owner: Optional[str] = None
    reason: Optional[str] = None
    confidence: Optional[float] = None
    created: Optional[str] = None
    updated: Optional[str] = None
    issuetype: Optional[str] = None
    project: Optional[str] = None
    labels: List[str] = field(default_factory=list)
    components: List[str] = field(default_factory=list)
    url: Optional[str] = None
    affected_customers: Optional[str] = None

    @classmethod
    def from_api_response(cls, defect_data: Dict[str, Any]) -> 'TeamsDefectItem':
        """
        Create TeamsDefectItem from API response, excluding 'description'.

        Args:
            defect_data: Single defect dict from API response

        Returns:
            TeamsDefectItem instance with streamlined data

        Note:
            The 'description' field is explicitly NOT included in the result.
        """
        # Handle labels - ensure it's a list
        labels = defect_data.get('labels', [])
        if isinstance(labels, str):
            labels = [labels] if labels else []

        # Handle components - ensure it's a list
        components = defect_data.get('components', [])
        if isinstance(components, str):
            components = [components] if components else []

        # Explicitly exclude 'description' field
        return cls(
            key=defect_data.get('key', ''),
            summary=defect_data.get('summary') or '',
            category=defect_data.get('category') or '',
            status=defect_data.get('status') or '',
            priority=defect_data.get('priority') or 'Medium',
            assignee=defect_data.get('assignee'),
            reporter=defect_data.get('reporter'),
            proposed_owner=defect_data.get('proposed_owner'),
            new_proposed_owner=defect_data.get('new_proposed_owner'),
            reason=defect_data.get('reason'),
            confidence=defect_data.get('confidence'),
            created=defect_data.get('created'),
            updated=defect_data.get('updated'),
            issuetype=defect_data.get('issuetype'),
            project=defect_data.get('project'),
            labels=labels,
            components=components,
            url=defect_data.get('url'),
            affected_customers=defect_data.get('affected_customers'),
        )

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert to dictionary for JSON serialization.

        Returns:
            Dictionary representation (without 'description' field)
        """
        return {
            'key': self.key,
            'summary': self.summary,
            'category': self.category,
            'status': self.status,
            'priority': self.priority,
            'assignee': self.assignee,
            'reporter': self.reporter,
            'proposed_owner': self.proposed_owner,
            'new_proposed_owner': self.new_proposed_owner,
            'reason': self.reason,
            'confidence': self.confidence,
            'created': self.created,
            'updated': self.updated,
            'issuetype': self.issuetype,
            'project': self.project,
            'labels': self.labels,
            'components': self.components,
            'url': self.url,
            'affected_customers': self.affected_customers,
        }

    def get_effective_owner(self) -> Optional[str]:
        """
        Get the effective owner (new_proposed_owner takes precedence).

        Returns:
            Owner name, with new_proposed_owner taking priority over proposed_owner.
            Returns None if neither is set.
        """
        return self.new_proposed_owner or self.proposed_owner

    def get_jira_url(self, base_url: str) -> str:
        """
        Generate the Jira URL for this defect.

        Args:
            base_url: Jira base URL obtained from JiraBaseService.get_jira_server_info()
                      Example: "https://strategyagile.atlassian.net"

        Returns:
            Full Jira URL in format: {base_url}/browse/{key}

        Example:
            >>> jira_base = jira_service.get_jira_server_info().get('baseUrl')
            >>> # jira_base = "https://strategyagile.atlassian.net"
            >>> item = TeamsDefectItem(key="BCDA-6788", ...)
            >>> item.get_jira_url(jira_base)
            'https://strategyagile.atlassian.net/browse/BCDA-6788'
        """
        # Ensure base_url doesn't have trailing slash
        base_url = base_url.rstrip('/')
        return f"{base_url}/browse/{self.key}"

    def get_key_as_link(self, base_url: str) -> str:
        """
        Get the issue key formatted as a markdown link for Teams.

        Args:
            base_url: Jira base URL from JiraBaseService.get_jira_server_info()

        Returns:
            Markdown-formatted link: [BCDA-6788](https://strategyagile.atlassian.net/browse/BCDA-6788)
        """
        url = self.get_jira_url(base_url)
        return f"[{self.key}]({url})"

    def get_priority_emoji(self) -> str:
        """
        Get emoji representation of priority.

        Returns:
            Priority emoji: 🔴 (High/Critical), 🟡 (Medium), 🟢 (Low)
        """
        priority_lower = (self.priority or '').lower()
        if priority_lower in ('critical', 'highest', 'high'):
            return "🔴"
        elif priority_lower in ('medium', 'normal'):
            return "🟡"
        else:
            return "🟢"

    def get_formatted_priority(self) -> str:
        """
        Get priority with emoji for display.

        Returns:
            Formatted priority string: "🔴 High", "🟡 Medium", etc.
        """
        return f"{self.get_priority_emoji()} {self.priority}"


@dataclass
class TeamsDefectNotification:
    """
    Container for batch defect notification to Teams.

    Attributes:
        job_id: Processing job identifier
        category: Defect category (e.g., 'unscheduled')
        total: Total number of defects
        defects: List of streamlined defect items
        generated_at: Timestamp when notification was created
    """
    job_id: str
    category: str
    total: int
    defects: List[TeamsDefectItem] = field(default_factory=list)
    generated_at: Optional[str] = None

    @classmethod
    def from_api_response(cls, api_response: Dict[str, Any]) -> 'TeamsDefectNotification':
        """
        Create TeamsDefectNotification from full API response.

        Automatically streamlines each defect by removing 'description'.

        Args:
            api_response: Full JSON response from defect details API

        Returns:
            TeamsDefectNotification instance
        """
        defects = [
            TeamsDefectItem.from_api_response(defect)
            for defect in api_response.get('defects', [])
        ]

        # Try to get category from first defect if not in response
        category = api_response.get('category', '')
        if not category and defects:
            category = defects[0].category

        return cls(
            job_id=api_response.get('job_id', ''),
            category=category or 'unknown',
            total=api_response.get('total', len(defects)),
            defects=defects,
        )

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert to dictionary for JSON serialization.

        Returns:
            Dictionary representation with all defects (no 'description')
        """
        return {
            'job_id': self.job_id,
            'category': self.category,
            'total': self.total,
            'defects': [d.to_dict() for d in self.defects],
            'generated_at': self.generated_at,
        }

    def get_owners_to_notify(self) -> List[str]:
        """
        Get unique list of owners to potentially tag.

        Uses the effective owner (new_proposed_owner takes precedence).

        Returns:
            Unique list of owner names (excludes None values)
        """
        owners = set()
        for defect in self.defects:
            owner = defect.get_effective_owner()
            if owner:
                owners.add(owner)
        return list(owners)

    def get_defects_by_owner(self) -> Dict[str, List[TeamsDefectItem]]:
        """
        Group defects by effective owner.

        Returns:
            Dictionary mapping owner name to list of their defects
        """
        result: Dict[str, List[TeamsDefectItem]] = {}
        for defect in self.defects:
            owner = defect.get_effective_owner() or "Unassigned"
            if owner not in result:
                result[owner] = []
            result[owner].append(defect)
        return result

    def get_high_priority_defects(self) -> List[TeamsDefectItem]:
        """
        Get defects with high or critical priority.

        Returns:
            List of high priority defect items
        """
        high_priorities = {'critical', 'highest', 'high'}
        return [
            d for d in self.defects
            if (d.priority or '').lower() in high_priorities
        ]
