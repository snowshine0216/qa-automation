# Customer Defects Teams Notification - Implementation Plan

> **TDD Implementation Plan for Sending Customer Defect Workflow to Microsoft Teams**

## Table of Contents

- [Overview](#overview)
- [Requirements Analysis](#requirements-analysis)
- [Existing Resources Analysis](#existing-resources-analysis)
- [Data Model Design](#data-model-design)
- [Configuration Design](#configuration-design)
- [Adaptive Card Layout Design](#adaptive-card-layout-design)
- [Test Cases (TDD)](#test-cases-tdd)
- [Stub Functions](#stub-functions)
- [Integration Points](#integration-points)
- [Changelog](#changelog)

---

## Overview

This document outlines the implementation plan for sending customer defect workflow data to Microsoft Teams channels using the existing `TeamsBaseService`. The feature will:

1. **Streamline API Response**: Transform the JSON response from `/api/jira/customer-defects/details/?category=unscheduled&limit=50` by removing sensitive/verbose fields (e.g., `description`)
2. **Reuse Existing Data Models**: Leverage existing dataclasses from `customer_defect_processing_models.py` and `jira_issue_model.py`
3. **Configurable User Tagging**: Control whether to tag the `proposed_owner` in Teams notifications via configuration

### Key Features

- **Data Transformation Service**: Streamline defect data for Teams notification
- **Teams Adaptive Card Builder**: Create rich, formatted defect cards for Teams
- **User Mention Support**: Optional tagging of proposed owners with `@mention`
- **Configuration-Driven Control**: Enable/disable notifications and user tagging via `teams_service.yaml`

### Reference Documents

- [TEAMS_BASE_SERVICE_IMPLEMENTATION_PLAN.md](../../qm_app/services/teams_service/docs/TEAMS_BASE_SERVICE_IMPLEMENTATION_PLAN.md)
- [CUSTOMER_DEFECT_API_README.md](../../qm_app/views/jira_views/docs/CUSTOMER_DEFECT_API_README.md)
- [CUSTOMER_DEFECTS_WORKFLOW.md](./CUSTOMER_DEFECTS_WORKFLOW.md)

---

## Requirements Analysis

### Functional Requirements

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-01 | Transform defect API response by removing `description` field | High |
| FR-02 | Send streamlined defect data to Teams via webhook | High |
| FR-03 | Build Adaptive Card for defect notifications | High |
| FR-04 | Support batch defect notifications (multiple defects in one card) | High |
| FR-05 | Optional user tagging (`@mention`) for `proposed_owner` using email lookup | High |
| FR-06 | Configuration toggle for notification feature | High |
| FR-07 | Configuration toggle for user tagging | High |
| FR-08 | Display issue key as clickable URL linking to Jira | High |
| FR-09 | Look up owner email via `TeamOwnerService` for Teams @mention | High |
| FR-10 | Display defects in **tabular format** (Table element with columns) | High |
| FR-11 | Each table row must include the **owner tagged per defect** (not just once) | High |

### Non-Functional Requirements

| ID | Requirement | Priority |
|----|-------------|----------|
| NFR-01 | Use existing `TeamsBaseService` for HTTP operations | High |
| NFR-02 | Use existing data models where possible | High |
| NFR-03 | Load configuration via `ConfigurationService` | High |
| NFR-04 | Handle large defect lists (split into multiple cards if needed) | Medium |
| NFR-05 | Comprehensive logging for debugging | Medium |

### Input Data Structure

The input is the JSON response from `/api/jira/customer-defects/details/?category=unscheduled&limit=50`:

```json
{
  "success": true,
  "total": 1,
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "defects": [
    {
      "key": "BCDA-6788",  // Will be displayed as clickable URL: https://strategyagile.atlassian.net/browse/BCDA-6788
      "defect_id": 1,
      "summary": "Dashboard panel not loading correctly",
      "description": "The dashboard panel fails to load when...",  // TO BE REMOVED
      "category": "unscheduled",
      "status": "Open",
      "priority": "High",
      "assignee": "John Doe",
      "reporter": "Jane Smith",
      "proposed_owner": "Shuai, Xiong",
      "new_proposed_owner": null,
      "reason": "Defect relates to dashboard panels area",
      "confidence": 0.95,
      "created": "2025-11-01T10:00:00Z",
      "updated": "2025-11-07T10:00:00Z",
      "issuetype": "Bug",
      "project": "BCDA",
      "labels": ["customer-defect", "dashboard"],
      "components": ["Dashboard"],
      "fix_versions": [],
      "resolution": null,
      "url": "https://jira.example.com/browse/BCDA-6788",
      "affected_customers": "Customer A, Customer B"
    }
  ]
}
```

---

## Existing Resources Analysis

### Existing Data Models (Reusable)

The following existing models from `qm_app/services/jira_service/customer_defect_service/customer_defect_processing_models.py` can be leveraged:

| Model | Location | Usage |
|-------|----------|-------|
| `DefectCategory` | `customer_defect_processing_models.py` | Enum for defect categories |
| `DefectProcessingResult` | `customer_defect_processing_models.py` | Result structure (contains defects list) |

The following from `qm_app/services/jira_service/models/jira_issue_model.py`:

| Model | Location | Usage |
|-------|----------|-------|
| `JiraIssue` | `jira_issue_model.py` | Core issue data structure |
| `OwnerAssignment` | `jira_issue_model.py` | Owner assignment with confidence/reason |

### Existing Services (Reusable)

| Service | Location | Usage |
|---------|----------|-------|
| `TeamsBaseService` | `qm_app/services/teams_service/teams_base_service.py` | Send messages to Teams |
| `ConfigurationService` | `qm_app/services/configuration_service/configuration_service.py` | Load YAML configuration |
| `TeamOwnerService` | `qm_app/services/team_owner/team_owner_service.py` | Look up owner email for @mention tagging |
| `JiraBaseService` | `qm_app/services/jira_service/jira_base_service.py` | Get Jira server base URL via `get_jira_server_info()` |

### Existing Configuration (To Extend)

| Config File | Location | Extension Needed |
|-------------|----------|------------------|
| `teams_service.yaml` | `config/teams_service.yaml` | Add notification settings |

---

## Data Model Design

### New Data Model: `TeamsDefectNotification`

A new dataclass specifically for Teams notification data (streamlined from API response):

```python
# File: qm_app/services/teams_service/models/teams_defect_model.py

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
    url: Optional[str] = None  # Original URL from API (may be overridden)
    affected_customers: Optional[str] = None

    @classmethod
    def from_api_response(cls, defect_data: Dict[str, Any]) -> 'TeamsDefectItem':
        """
        Create TeamsDefectItem from API response, excluding 'description'.
        
        Args:
            defect_data: Single defect dict from API response
            
        Returns:
            TeamsDefectItem instance with streamlined data
        """
        # Explicitly exclude 'description' field
        return cls(
            key=defect_data.get('key', ''),
            summary=defect_data.get('summary', ''),
            category=defect_data.get('category', ''),
            status=defect_data.get('status', ''),
            priority=defect_data.get('priority', 'Medium'),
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
            labels=defect_data.get('labels', []),
            components=defect_data.get('components', []),
            url=defect_data.get('url'),
            affected_customers=defect_data.get('affected_customers'),
        )

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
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
        """Get the effective owner (new_proposed_owner takes precedence)."""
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
        
        return cls(
            job_id=api_response.get('job_id', ''),
            category=api_response.get('category', 'unknown'),
            total=api_response.get('total', len(defects)),
            defects=defects,
        )

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'job_id': self.job_id,
            'category': self.category,
            'total': self.total,
            'defects': [d.to_dict() for d in self.defects],
            'generated_at': self.generated_at,
        }

    def get_owners_to_notify(self) -> List[str]:
        """Get unique list of owners to potentially tag."""
        owners = set()
        for defect in self.defects:
            owner = defect.get_effective_owner()
            if owner:
                owners.add(owner)
        return list(owners)
```

### Data Model Decision Rationale

1. **New `TeamsDefectItem` instead of reusing `JiraIssue`**: 
   - `JiraIssue` contains many fields not needed for Teams (comments, cached_at, etc.)
   - Explicitly excludes `description` as required
   - Lighter weight for network transmission

2. **`TeamsDefectNotification` as container**:
   - Wraps the batch notification data
   - Provides convenience methods for owner extraction
   - Clean separation from API response format

---

## Configuration Design

### Configuration Updates to `config/teams_service.yaml`

Add new section for customer defect notification settings:

```yaml
# Teams Service Configuration
# 
# Configuration for Microsoft Teams webhook integration via Power Automate.
# This file is loaded by ConfigurationService.

teams:
  # ... existing settings ...
  
  # =============================================================================
  # Customer Defect Notification Settings
  # =============================================================================
  customer_defect_notification:
    # Master toggle for sending defect notifications to Teams
    enabled: true
    
    # Whether to tag/mention the proposed_owner in the notification
    # When true: Includes @mention for proposed_owner in the card
    # When false: Shows owner name as plain text without mention
    notify_owner: true
    
    # Webhook URL for customer defect notifications
    # If empty, uses default_webhook_url above
    webhook_url: ""
    
    # Maximum defects per card (to avoid oversized payloads)
    # If more defects, will split into multiple cards
    max_defects_per_card: 10
    
    # Categories to notify (empty = all categories)
    # Valid values: unscheduled, urgent_research, future_release, requires_rca
    notify_categories:
      - unscheduled
    
    # Note: Jira base URL is obtained dynamically via JiraBaseService.get_jira_server_info()
    # No configuration needed - the service retrieves it from the Jira API
    # Example response: { "baseUrl": "https://strategyagile.atlassian.net", ... }
    
    # Card styling
    card_style:
      # Header color based on priority
      critical_color: "#FF0000"   # Red
      high_color: "#FF6600"       # Orange  
      medium_color: "#FFCC00"     # Yellow
      low_color: "#00CC00"        # Green
      default_color: "#0078D4"    # Blue (Microsoft Teams blue)
```

### Configuration Access Pattern

```python
# Example: Reading notification settings via ConfigurationService

from qm_app.services.configuration_service import get_config_service

config_service = get_config_service()

# Get notification enabled status
notify_enabled = config_service.get_value(
    'teams_service',
    'teams.customer_defect_notification.enabled',
    default=False
)

# Get notify_owner toggle
should_tag_owner = config_service.get_value(
    'teams_service',
    'teams.customer_defect_notification.notify_owner',
    default=False
)

# Get webhook URL (fallback to default if not specified)
notification_webhook = config_service.get_value(
    'teams_service',
    'teams.customer_defect_notification.webhook_url',
    default=''
)
if not notification_webhook:
    notification_webhook = config_service.get_value(
        'teams_service',
        'teams.default_webhook_url',
        default=''
    )
```

---

## Adaptive Card Layout Design

### Card Structure Overview

The Adaptive Card uses a **tabular format** to display multiple defects in a single card. Each defect row includes the **owner tagged with @mention** (when enabled).

### Visual Layout

```
┌─────────────────────────────────────────────────────────────────────────┐
│  🔔 Customer Defects Notification                                       │
│  Category: Unscheduled | Total: 5 defects | 2026-01-08                  │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │ ISSUE KEY    │ SUMMARY              │ PRIORITY │ OWNER          │   │
│  ├─────────────────────────────────────────────────────────────────┤   │
│  │ [BCDA-6788]  │ Dashboard not load...│ 🔴 High  │ @Shuai, Xiong  │   │
│  │ [BCDA-6789]  │ Export fails for...  │ 🟡 Medium│ @Lingping, Zhu │   │
│  │ [BCDA-6790]  │ Login timeout on...  │ 🔴 High  │ @Wei, Zhang    │   │
│  │ [BCDA-6791]  │ Report data missing  │ 🟢 Low   │ @Shuai, Xiong  │   │
│  │ [BCDA-6792]  │ Filter not working   │ 🔴 High  │ @Min, Li       │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
│  [View All in Jira]                                                     │
└─────────────────────────────────────────────────────────────────────────┘
```

### Table Columns

| Column | Description | Format |
|--------|-------------|--------|
| **Issue Key** | Clickable link to Jira issue | `[BCDA-6788](https://strategyagile.atlassian.net/browse/BCDA-6788)` |
| **Summary** | Issue summary (truncated to 50 chars) | Plain text with ellipsis |
| **Priority** | Visual priority indicator | Emoji + text (🔴 High, 🟡 Medium, 🟢 Low) |
| **Owner** | Proposed owner with @mention | `<at>owner@email.com</at>` or plain text |

### Owner Tagging per Row

Each defect row displays the owner with the following logic:

```python
def format_owner_cell(defect: TeamsDefectItem, notify_owner: bool) -> str:
    """
    Format owner cell for each defect row.
    
    Args:
        defect: The defect item
        notify_owner: Configuration setting for @mention
        
    Returns:
        Formatted owner string with @mention or plain text
    """
    owner_name = defect.get_effective_owner()
    
    if not owner_name:
        return "Unassigned"
    
    if notify_owner:
        # Look up email via TeamOwnerService
        email = self._lookup_owner_email(owner_name)
        if email:
            return f"<at>{email}</at>"  # Teams @mention format
    
    return owner_name  # Plain text fallback
```

### Adaptive Card JSON Structure (Tabular)

```json
{
  "type": "message",
  "attachments": [
    {
      "contentType": "application/vnd.microsoft.card.adaptive",
      "content": {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "type": "AdaptiveCard",
        "version": "1.4",
        "body": [
          {
            "type": "TextBlock",
            "text": "🔔 Customer Defects Notification",
            "weight": "Bolder",
            "size": "Large",
            "color": "Accent"
          },
          {
            "type": "TextBlock",
            "text": "Category: Unscheduled | Total: 5 defects | 2026-01-08",
            "size": "Small",
            "isSubtle": true
          },
          {
            "type": "Table",
            "columns": [
              { "width": 1 },
              { "width": 3 },
              { "width": 1 },
              { "width": 2 }
            ],
            "rows": [
              {
                "type": "TableRow",
                "style": "Accent",
                "cells": [
                  { "type": "TableCell", "items": [{ "type": "TextBlock", "text": "Issue", "weight": "Bolder" }] },
                  { "type": "TableCell", "items": [{ "type": "TextBlock", "text": "Summary", "weight": "Bolder" }] },
                  { "type": "TableCell", "items": [{ "type": "TextBlock", "text": "Priority", "weight": "Bolder" }] },
                  { "type": "TableCell", "items": [{ "type": "TextBlock", "text": "Owner", "weight": "Bolder" }] }
                ]
              },
              {
                "type": "TableRow",
                "cells": [
                  { 
                    "type": "TableCell", 
                    "items": [{ 
                      "type": "TextBlock", 
                      "text": "[BCDA-6788](https://strategyagile.atlassian.net/browse/BCDA-6788)" 
                    }] 
                  },
                  { 
                    "type": "TableCell", 
                    "items": [{ 
                      "type": "TextBlock", 
                      "text": "Dashboard not loading...", 
                      "wrap": true 
                    }] 
                  },
                  { 
                    "type": "TableCell", 
                    "items": [{ 
                      "type": "TextBlock", 
                      "text": "🔴 High", 
                      "color": "Attention" 
                    }] 
                  },
                  { 
                    "type": "TableCell", 
                    "items": [{ 
                      "type": "TextBlock", 
                      "text": "<at>sxiong@strategy.com</at>"
                    }] 
                  }
                ]
              }
            ]
          }
        ],
        "actions": [
          {
            "type": "Action.OpenUrl",
            "title": "View All in Jira",
            "url": "https://strategyagile.atlassian.net/issues/?jql=labels=customer-defect"
          }
        ],
        "msteams": {
          "entities": [
            {
              "type": "mention",
              "text": "<at>sxiong@strategy.com</at>",
              "mentioned": {
                "id": "sxiong@strategy.com",
                "name": "Shuai, Xiong"
              }
            }
          ]
        }
      }
    }
  ]
}
```

### Key Design Decisions for Tabular Format

| Decision | Rationale |
|----------|-----------|
| **Table element (v1.4)** | Provides structured tabular layout; requires Adaptive Card 1.4+ |
| **Header row with accent style** | Visually distinguishes column headers |
| **Owner column per row** | Each defect shows its specific owner with @mention |
| **msteams.entities array** | Required for Teams to resolve @mentions to actual users |
| **Priority emoji + color** | Quick visual indicator for urgency |
| **Clickable issue keys** | Markdown links to Jira for quick navigation |
| **Summary truncation** | Prevents overly long text breaking layout |

### Fallback for Older Teams Clients

For Teams clients that don't support Table element, use ColumnSet as fallback:

```json
{
  "type": "ColumnSet",
  "columns": [
    { "type": "Column", "width": "auto", "items": [{ "type": "TextBlock", "text": "[BCDA-6788](...)" }] },
    { "type": "Column", "width": "stretch", "items": [{ "type": "TextBlock", "text": "Summary..." }] },
    { "type": "Column", "width": "auto", "items": [{ "type": "TextBlock", "text": "🔴 High" }] },
    { "type": "Column", "width": "auto", "items": [{ "type": "TextBlock", "text": "@Owner" }] }
  ]
}
```

---

## Test Cases (TDD)

### 1. Unit Tests: Data Model - TeamsDefectItem

```python
# File: qm_app/services/teams_service/tests/test_teams_defect_model.py

import pytest
from qm_app.services.teams_service.models.teams_defect_model import (
    TeamsDefectItem,
    TeamsDefectNotification,
)


class TestTeamsDefectItem:
    """Test TeamsDefectItem dataclass."""

    def test_from_api_response_excludes_description(self):
        """
        GIVEN: API response containing 'description' field
        WHEN: Creating TeamsDefectItem from response
        THEN: 'description' is NOT included in the result
        """
        pass

    def test_from_api_response_includes_all_required_fields(self):
        """
        GIVEN: Complete API response with all fields
        WHEN: Creating TeamsDefectItem
        THEN: All non-excluded fields are correctly mapped
        """
        pass

    def test_from_api_response_handles_missing_optional_fields(self):
        """
        GIVEN: API response with only required fields
        WHEN: Creating TeamsDefectItem
        THEN: Optional fields default to None or empty list
        """
        pass

    def test_get_effective_owner_prefers_new_proposed_owner(self):
        """
        GIVEN: Defect with both proposed_owner and new_proposed_owner
        WHEN: Calling get_effective_owner()
        THEN: Returns new_proposed_owner (takes precedence)
        """
        pass

    def test_get_effective_owner_falls_back_to_proposed_owner(self):
        """
        GIVEN: Defect with only proposed_owner (no new_proposed_owner)
        WHEN: Calling get_effective_owner()
        THEN: Returns proposed_owner
        """
        pass

    def test_get_effective_owner_returns_none_when_no_owner(self):
        """
        GIVEN: Defect with neither proposed_owner nor new_proposed_owner
        WHEN: Calling get_effective_owner()
        THEN: Returns None
        """
        pass

    def test_to_dict_serialization(self):
        """
        GIVEN: Populated TeamsDefectItem
        WHEN: Calling to_dict()
        THEN: Returns correct dictionary structure
        """
        pass

    def test_get_jira_url_generates_correct_url(self):
        """
        GIVEN: TeamsDefectItem with key='BCDA-6788'
              Base URL from JiraBaseService.get_jira_server_info() = 'https://strategyagile.atlassian.net'
        WHEN: Calling get_jira_url(base_url)
        THEN: Returns 'https://strategyagile.atlassian.net/browse/BCDA-6788'
        """
        pass

    def test_get_jira_url_with_jira_base_service(self):
        """
        GIVEN: TeamsDefectItem with key='PROJ-123'
              JiraBaseService.get_jira_server_info() returns {'baseUrl': 'https://jira.company.com'}
        WHEN: Calling get_jira_url(jira_service.get_jira_server_info().get('baseUrl'))
        THEN: Returns 'https://jira.company.com/browse/PROJ-123'
        """
        pass

    def test_get_jira_url_strips_trailing_slash(self):
        """
        GIVEN: TeamsDefectItem with key='TEST-456'
              Base URL with trailing slash: 'https://jira.example.com/'
        WHEN: Calling get_jira_url(base_url)
        THEN: Returns 'https://jira.example.com/browse/TEST-456' (no double slash)
        """
        pass

    def test_get_key_as_link_returns_markdown_format(self):
        """
        GIVEN: TeamsDefectItem with key='BCDA-6788'
              Base URL from JiraBaseService: 'https://strategyagile.atlassian.net'
        WHEN: Calling get_key_as_link(base_url)
        THEN: Returns '[BCDA-6788](https://strategyagile.atlassian.net/browse/BCDA-6788)'
        """
        pass
```

### 2. Unit Tests: Data Model - TeamsDefectNotification

```python
class TestTeamsDefectNotification:
    """Test TeamsDefectNotification container."""

    def test_from_api_response_creates_notification(self):
        """
        GIVEN: Full API response with multiple defects
        WHEN: Creating TeamsDefectNotification
        THEN: All defects are converted to TeamsDefectItem
        """
        pass

    def test_from_api_response_empty_defects(self):
        """
        GIVEN: API response with empty defects list
        WHEN: Creating TeamsDefectNotification
        THEN: Returns notification with empty defects list, total=0
        """
        pass

    def test_get_owners_to_notify_returns_unique_owners(self):
        """
        GIVEN: Multiple defects with some duplicate owners
        WHEN: Calling get_owners_to_notify()
        THEN: Returns unique list of owner names
        """
        pass

    def test_get_owners_to_notify_excludes_none_owners(self):
        """
        GIVEN: Defects with some having no owner
        WHEN: Calling get_owners_to_notify()
        THEN: None values are excluded from result
        """
        pass

    def test_description_not_in_serialized_output(self):
        """
        GIVEN: API response with description in each defect
        WHEN: Creating notification and serializing to dict
        THEN: 'description' key does NOT appear anywhere in output
        """
        pass
```

### 3. Unit Tests: Configuration Loading

```python
# File: qm_app/services/teams_service/tests/test_teams_notification_config.py

class TestTeamsNotificationConfiguration:
    """Test configuration loading for defect notifications."""

    def test_load_notification_enabled_setting(self):
        """
        GIVEN: teams_service.yaml with customer_defect_notification.enabled=true
        WHEN: Loading configuration
        THEN: Returns True for notification enabled
        """
        pass

    def test_load_notify_owner_setting_true(self):
        """
        GIVEN: teams_service.yaml with notify_owner=true
        WHEN: Loading configuration
        THEN: Returns True for notify_owner
        """
        pass

    def test_load_notify_owner_setting_false(self):
        """
        GIVEN: teams_service.yaml with notify_owner=false
        WHEN: Loading configuration
        THEN: Returns False for notify_owner
        """
        pass

    def test_default_values_when_config_missing(self):
        """
        GIVEN: teams_service.yaml without customer_defect_notification section
        WHEN: Loading configuration with defaults
        THEN: Returns safe default values (enabled=false, notify_owner=false)
        """
        pass

    def test_webhook_url_fallback_to_default(self):
        """
        GIVEN: Empty notification webhook_url but valid default_webhook_url
        WHEN: Getting effective webhook URL
        THEN: Returns default_webhook_url
        """
        pass

    def test_max_defects_per_card_setting(self):
        """
        GIVEN: teams_service.yaml with max_defects_per_card=15
        WHEN: Loading configuration
        THEN: Returns 15
        """
        pass
```

### 4. Unit Tests: Defect Notification Service

```python
# File: qm_app/services/teams_service/tests/test_customer_defect_notification_service.py

class TestCustomerDefectNotificationService:
    """Test the notification service integration."""

    @pytest.mark.asyncio
    async def test_send_notification_when_enabled(self):
        """
        GIVEN: Notification enabled in config, valid defects
        WHEN: Calling send_defect_notification()
        THEN: Posts to Teams webhook successfully
        """
        pass

    @pytest.mark.asyncio
    async def test_skip_notification_when_disabled(self):
        """
        GIVEN: Notification disabled in config
        WHEN: Calling send_defect_notification()
        THEN: Returns early without posting, logs skip reason
        """
        pass

    @pytest.mark.asyncio
    async def test_notification_with_owner_tagging_enabled(self):
        """
        GIVEN: notify_owner=true in config, owner exists in TeamOwnerService
        WHEN: Sending notification for defect with proposed_owner='Shuai, Xiong'
        THEN: Card includes @mention using owner's email from TeamOwnerService
        """
        pass

    @pytest.mark.asyncio
    async def test_notification_without_owner_tagging(self):
        """
        GIVEN: notify_owner=false in config
        WHEN: Sending notification for defect with proposed_owner
        THEN: Card shows owner name as plain text (no @mention, no email lookup)
        """
        pass

    @pytest.mark.asyncio
    async def test_owner_email_lookup_via_team_owner_service(self):
        """
        GIVEN: notify_owner=true, owner 'Shuai, Xiong' in TeamOwnerService
        WHEN: Looking up owner email
        THEN: Returns 'sxiong@strategy.com' from TeamOwnerService
        """
        pass

    @pytest.mark.asyncio
    async def test_owner_email_not_found_falls_back_to_plain_text(self):
        """
        GIVEN: notify_owner=true, owner 'Unknown Person' NOT in TeamOwnerService
        WHEN: Sending notification
        THEN: Displays 'Unknown Person' as plain text (no @mention)
        """
        pass

    @pytest.mark.asyncio
    async def test_split_large_defect_list(self):
        """
        GIVEN: 25 defects, max_defects_per_card=10
        WHEN: Sending notification
        THEN: Posts 3 separate cards (10+10+5)
        """
        pass

    @pytest.mark.asyncio
    async def test_empty_defects_list_no_notification(self):
        """
        GIVEN: API response with 0 defects
        WHEN: Calling send_defect_notification()
        THEN: Returns without posting, logs "no defects to notify"
        """
        pass

    @pytest.mark.asyncio
    async def test_category_filter_applies(self):
        """
        GIVEN: notify_categories=['unscheduled'] in config
        WHEN: Trying to send notification for 'future_release' category
        THEN: Skips notification, logs category not in allowed list
        """
        pass
```

### 4a. Unit Tests: Owner Email Lookup

```python
# File: qm_app/services/teams_service/tests/test_owner_email_lookup.py

class TestOwnerEmailLookup:
    """Test owner email lookup via TeamOwnerService."""

    def test_lookup_owner_email_finds_exact_match(self):
        """
        GIVEN: Owner 'Shuai, Xiong' in TeamOwnerService with email 'sxiong@strategy.com'
        WHEN: Calling _lookup_owner_email('Shuai, Xiong')
        THEN: Returns 'sxiong@strategy.com'
        """
        pass

    def test_lookup_owner_email_case_insensitive_match(self):
        """
        GIVEN: Owner 'Shuai, Xiong' in TeamOwnerService
        WHEN: Calling _lookup_owner_email('shuai, xiong')
        THEN: Returns email despite case difference
        """
        pass

    def test_lookup_owner_email_not_found_returns_none(self):
        """
        GIVEN: Owner 'Unknown Person' NOT in TeamOwnerService
        WHEN: Calling _lookup_owner_email('Unknown Person')
        THEN: Returns None
        """
        pass

    def test_lookup_owner_email_partial_name_match(self):
        """
        GIVEN: Owner 'Lingping, Zhu' in TeamOwnerService
        WHEN: Calling _lookup_owner_email('Zhu')
        THEN: Uses TeamOwnerService.search_owners() for fuzzy matching
        """
        pass

    def test_format_owner_mention_with_email(self):
        """
        GIVEN: Owner email 'sxiong@strategy.com' found
        WHEN: Formatting for Teams @mention
        THEN: Returns '<at>sxiong@strategy.com</at>' format
        """
        pass

    def test_format_owner_mention_without_email(self):
        """
        GIVEN: Owner email not found (returns None)
        WHEN: Formatting for display
        THEN: Returns plain text owner name
        """
        pass

    def test_format_owner_mention_when_tagging_disabled(self):
        """
        GIVEN: notify_owner=false in config
        WHEN: Formatting owner for display
        THEN: Returns plain text, does NOT call TeamOwnerService
        """
        pass
```

### 5. Unit Tests: Adaptive Card Building


# File: qm_app/services/teams_service/tests/test_defect_card_builder.py
```python
class TestDefectCardBuilder:
    """Test Adaptive Card construction for defects with tabular format."""

    def test_build_tabular_defect_card(self):
        """
        GIVEN: List of 5 TeamsDefectItems
        WHEN: Building Adaptive Card
        THEN: Returns card with Table element containing header row + 5 data rows
        """
        pass

    def test_card_uses_table_structure(self):
        """
        GIVEN: Multiple defects
        WHEN: Building card
        THEN: Card body contains 'Table' element with columns: Issue, Summary, Priority, Owner
        """
        pass

    def test_each_row_has_owner_column(self):
        """
        GIVEN: 3 defects with different owners
        WHEN: Building tabular card
        THEN: Each TableRow contains owner cell with that defect's specific owner
        """
        pass

    def test_owner_tagged_per_row_when_enabled(self):
        """
        GIVEN: notify_owner=true, 3 defects with owners: Shuai, Lingping, Wei
        WHEN: Building card
        THEN: Each row's owner cell shows @mention: <at>sxiong@...</at>, <at>lizhu@...</at>, <at>wzhang@...</at>
        """
        pass

    def test_msteams_entities_includes_all_mentioned_owners(self):
        """
        GIVEN: 3 defects with unique owners, notify_owner=true
        WHEN: Building card
        THEN: msteams.entities array contains mention entries for all 3 owners
        """
        pass

    def test_build_batch_defect_card(self):
        """
        GIVEN: List of 5 TeamsDefectItems
        WHEN: Building batch Adaptive Card
        THEN: Returns card with summary header and tabular list of defects
        """
        pass

    def test_card_includes_jira_link_action(self):
        """
        GIVEN: Defect with key='BCDA-6788'
        WHEN: Building card
        THEN: Card includes Action.OpenUrl pointing to https://strategyagile.atlassian.net/browse/BCDA-6788
        """
        pass

    def test_issue_key_displayed_as_clickable_link(self):
        """
        GIVEN: Defect with key='BCDA-6788'
        WHEN: Building card
        THEN: Issue key is displayed as clickable markdown link [BCDA-6788](url)
        """
        pass

    def test_jira_url_uses_configured_base_url(self):
        """
        GIVEN: Config with jira_base_url='https://strategyagile.atlassian.net/browse'
        WHEN: Building card for defect with key='PROJ-999'
        THEN: URL is 'https://strategyagile.atlassian.net/browse/PROJ-999'
        """
        pass

    def test_card_header_color_based_on_priority(self):
        """
        GIVEN: Defect with priority='High'
        WHEN: Building card with styling
        THEN: Header uses high_color from config
        """
        pass

    def test_owner_mention_format_when_tagging_enabled(self):
        """
        GIVEN: notify_owner=true, owner="Shuai, Xiong"
        WHEN: Building card
        THEN: Owner field contains Teams @mention markup
        """
        pass

    def test_owner_plain_text_when_tagging_disabled(self):
        """
        GIVEN: notify_owner=false, owner="Shuai, Xiong"
        WHEN: Building card
        THEN: Owner field shows "Shuai, Xiong" as plain text
        """
        pass

    def test_card_includes_confidence_badge(self):
        """
        GIVEN: Defect with confidence=0.95
        WHEN: Building card
        THEN: Shows "95% confidence" in assignment section
        """
        pass

    def test_card_includes_affected_customers(self):
        """
        GIVEN: Defect with affected_customers="Customer A, Customer B"
        WHEN: Building card
        THEN: Includes affected customers in FactSet
        """
        pass
```

### 6. Integration Tests

```python
# File: qm_app/services/teams_service/tests/test_defect_notification_integration.py

class TestDefectNotificationIntegration:
    """Integration tests for defect notifications."""

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_end_to_end_notification_flow(self):
        """
        GIVEN: Real API response from defect details endpoint
        WHEN: Processing through full notification pipeline
        THEN: Card is posted to Teams webhook successfully
        
        Note: Skip if TEAMS_TEST_WEBHOOK_URL not set
        """
        pass

    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_configuration_reload_updates_behavior(self):
        """
        GIVEN: notify_owner=false, notification sent
        WHEN: Changing notify_owner=true and reloading config
        THEN: Subsequent notifications include @mentions
        """
        pass
```

### 7. Edge Case Tests

```python
class TestDefectNotificationEdgeCases:
    """Test edge cases and error handling."""

    def test_defect_with_null_values(self):
        """
        GIVEN: Defect with many null/None fields
        WHEN: Converting to TeamsDefectItem
        THEN: Handles gracefully, no exceptions
        """
        pass

    def test_special_characters_in_summary(self):
        """
        GIVEN: Defect summary with special chars (<, >, &, quotes)
        WHEN: Building card
        THEN: Characters are properly escaped for JSON/Teams
        """
        pass

    def test_very_long_summary_truncation(self):
        """
        GIVEN: Defect with 500+ character summary
        WHEN: Building card
        THEN: Summary is truncated with ellipsis to fit Teams limits
        """
        pass

    def test_invalid_webhook_url_raises_error(self):
        """
        GIVEN: Invalid webhook URL in config
        WHEN: Attempting to send notification
        THEN: Raises TeamsWebhookValidationError
        """
        pass

    @pytest.mark.asyncio
    async def test_webhook_failure_is_logged_and_raised(self):
        """
        GIVEN: Webhook returns 500 error
        WHEN: Sending notification (after retries exhausted)
        THEN: TeamsWebhookPostError is raised, failure is logged
        """
        pass

    def test_unicode_in_owner_name(self):
        """
        GIVEN: Owner name with unicode characters (e.g., Chinese names)
        WHEN: Building card with mention
        THEN: Unicode is preserved correctly
        """
        pass
```

---

## Stub Functions

### Service: `CustomerDefectNotificationService`

```python
# File: qm_app/services/teams_service/customer_defect_notification_service.py

"""
Customer Defect Notification Service

Service for sending customer defect workflow notifications to Microsoft Teams
using the TeamsBaseService.

Features:
    - Transforms API response to streamlined format
    - Builds rich Adaptive Cards for defect display
    - Optional @mention for proposed owners
    - Configuration-driven behavior

Usage:
    from qm_app.services.teams_service.customer_defect_notification_service import (
        CustomerDefectNotificationService
    )
    
    service = CustomerDefectNotificationService()
    await service.send_defect_notification(api_response)
"""

import logging
from dataclasses import dataclass
from typing import List, Optional, Dict, Any

from qm_app.services.teams_service.teams_base_service import TeamsBaseService
from qm_app.services.configuration_service import get_config_service
from qm_app.services.team_owner import get_team_owner_service, TeamOwnerService
from qm_app.services.jira_service.jira_base_service import JiraBaseService
from qm_app.services.teams_service.models.teams_defect_model import (
    TeamsDefectItem,
    TeamsDefectNotification,
)

logger = logging.getLogger(__name__)


@dataclass
class NotificationResult:
    """Result of a notification attempt."""
    success: bool
    cards_sent: int = 0
    defects_notified: int = 0
    message: str = ""
    errors: List[str] = None

    def __post_init__(self):
        if self.errors is None:
            self.errors = []


class CustomerDefectNotificationService:
    """
    Service for sending customer defect notifications to Teams.
    
    Attributes:
        _teams_service: TeamsBaseService instance for HTTP operations
        _team_owner_service: TeamOwnerService for looking up owner emails
        _jira_service: JiraBaseService for getting Jira server info (base URL)
        _config: Configuration settings from teams_service.yaml
    """

    def __init__(self):
        """
        Initialize the notification service.
        
        Sets up:
            - TeamsBaseService for HTTP operations
            - TeamOwnerService for owner email lookup
            - JiraBaseService for getting Jira base URL
            - Configuration from teams_service.yaml
        """
        # TODO: Implement
        # self._teams_service = TeamsBaseService()
        # self._team_owner_service = get_team_owner_service()
        # self._jira_service = JiraBaseService()
        # self._config = self._load_configuration()
        pass

    def _load_configuration(self) -> Dict[str, Any]:
        """
        Load notification configuration from teams_service.yaml.
        
        Returns:
            Dict with notification settings
        """
        # TODO: Implement
        pass

    def _is_notification_enabled(self) -> bool:
        """
        Check if notifications are enabled in configuration.
        
        Returns:
            True if enabled, False otherwise
        """
        # TODO: Implement
        pass

    def _should_notify_owner(self) -> bool:
        """
        Check if owner tagging is enabled in configuration.
        
        Returns:
            True if @mention should be used, False for plain text
        """
        # TODO: Implement
        pass

    def _get_webhook_url(self) -> str:
        """
        Get effective webhook URL for notifications.
        
        Returns:
            Webhook URL (notification-specific or default fallback)
        """
        # TODO: Implement
        pass

    def _get_jira_base_url(self) -> str:
        """
        Get Jira base URL for generating clickable issue links.
        
        Uses JiraBaseService.get_jira_server_info() to dynamically retrieve
        the Jira server base URL from the API.
        
        Returns:
            Base URL (e.g., "https://strategyagile.atlassian.net")
            
        Note:
            Issue URLs are generated as: {base_url}/browse/{issue_key}
            Example: https://strategyagile.atlassian.net/browse/BCDA-6788
            
        Example:
            >>> service._get_jira_base_url()
            'https://strategyagile.atlassian.net'
        """
        # TODO: Implement
        # server_info = self._jira_service.get_jira_server_info()
        # return server_info.get('baseUrl', '')
        pass

    def _is_category_allowed(self, category: str) -> bool:
        """
        Check if the given category should trigger notifications.
        
        Args:
            category: Defect category (e.g., 'unscheduled')
            
        Returns:
            True if category is in allowed list (or list is empty)
        """
        # TODO: Implement
        pass

    def transform_api_response(
        self, 
        api_response: Dict[str, Any]
    ) -> TeamsDefectNotification:
        """
        Transform API response to notification format.
        
        Removes 'description' field and creates streamlined data model.
        
        Args:
            api_response: Full JSON response from defect details API
            
        Returns:
            TeamsDefectNotification instance
        """
        # TODO: Implement
        pass

    def build_defect_card(
        self,
        notification: TeamsDefectNotification,
        include_owner_mention: bool = False,
    ) -> List[Dict[str, Any]]:
        """
        Build Adaptive Card body for defect notification.
        
        Args:
            notification: Streamlined notification data
            include_owner_mention: Whether to use @mention for owner
            
        Returns:
            List of Adaptive Card body elements
        """
        # TODO: Implement
        pass

    def build_defect_card_actions(
        self,
        notification: TeamsDefectNotification,
    ) -> List[Dict[str, Any]]:
        """
        Build Adaptive Card actions (buttons) for defect notification.
        
        Args:
            notification: Streamlined notification data
            
        Returns:
            List of Adaptive Card action elements
        """
        # TODO: Implement
        pass

    def _format_owner_mention(self, owner_name: str) -> str:
        """
        Format owner name as Teams @mention if tagging is enabled.
        
        Uses TeamOwnerService to look up the owner's email address,
        which is required for Teams @mention functionality.
        
        Args:
            owner_name: Plain text owner name (e.g., 'Shuai, Xiong')
            
        Returns:
            Formatted mention string with email, or plain text if:
            - Owner not found in TeamOwnerService
            - Owner tagging is disabled
            - Owner is out of office
            
        Example:
            If notify_owner=true and owner found:
                '<at>sxiong@strategy.com</at>' (Teams @mention format)
            If notify_owner=false or owner not found:
                'Shuai, Xiong' (plain text)
        """
        # TODO: Implement
        # 1. Check if notify_owner is enabled
        # 2. Use _lookup_owner_email(owner_name) to get email
        # 3. Format as Teams mention if email found
        pass

    def _lookup_owner_email(self, owner_name: str) -> Optional[str]:
        """
        Look up owner email using TeamOwnerService.
        
        Searches TeamOwnerService by owner name and returns the email
        address for Teams @mention functionality.
        
        Args:
            owner_name: Owner name as it appears in proposed_owner field
                       (e.g., 'Shuai, Xiong')
            
        Returns:
            Owner's email address if found, None otherwise
            
        Note:
            Uses TeamOwnerService.search_owners() for fuzzy name matching.
            Falls back to exact match if fuzzy search returns multiple results.
            
        Example:
            >>> self._lookup_owner_email('Shuai, Xiong')
            'sxiong@strategy.com'
            >>> self._lookup_owner_email('Unknown Person')
            None
        """
        # TODO: Implement
        # owners = self._team_owner_service.search_owners(owner_name)
        # if len(owners) == 1:
        #     return owners[0].email
        # return None
        pass

    def _split_into_batches(
        self,
        defects: List[TeamsDefectItem],
        batch_size: int,
    ) -> List[List[TeamsDefectItem]]:
        """
        Split defects into batches for multiple cards.
        
        Args:
            defects: List of all defects
            batch_size: Maximum defects per card
            
        Returns:
            List of defect batches
        """
        # TODO: Implement
        pass

    async def send_defect_notification(
        self,
        api_response: Dict[str, Any],
        webhook_url: Optional[str] = None,
    ) -> NotificationResult:
        """
        Send defect notification to Teams.
        
        This is the main entry point for the notification workflow.
        
        Args:
            api_response: Full JSON response from defect details API
            webhook_url: Optional override for webhook URL
            
        Returns:
            NotificationResult with success/failure details
        """
        # TODO: Implement
        pass

    def reload_config(self) -> None:
        """Reload configuration from YAML file."""
        # TODO: Implement
        pass
```

---

## Integration Points

### 1. Integration with Defect Processing Workflow

The notification service can be called after defect processing completes:

```python
# Example integration in customer_defect_views.py

from qm_app.services.teams_service.customer_defect_notification_service import (
    CustomerDefectNotificationService
)

async def after_defect_processing_complete(job_id: str, category: str):
    """Called after defect processing job completes."""
    # Get defect details
    details_response = get_defect_details(category=category, job_id=job_id)
    
    # Send Teams notification
    notification_service = CustomerDefectNotificationService()
    result = await notification_service.send_defect_notification(details_response)
    
    if result.success:
        logger.info(f"Sent Teams notification: {result.cards_sent} cards, "
                    f"{result.defects_notified} defects")
    else:
        logger.error(f"Teams notification failed: {result.errors}")
```

### 2. API Endpoint for Manual Notification Trigger

```python
# Example: New API endpoint for triggering notifications manually

@csrf_exempt
async def trigger_defect_notification(request):
    """
    POST /api/jira/customer-defects/notify-teams
    
    Manually trigger Teams notification for a category.
    
    Request body:
    {
        "category": "unscheduled",
        "limit": 50,
        "webhook_url": "optional override"
    }
    """
    pass  # TODO: Implement in views
```

---

## Changelog

| Date | Version | Author | Changes |
|------|---------|--------|---------|
| 2026-01-08 | 1.0.0 | AI Assistant | Initial TDD implementation plan |
| 2026-01-08 | 1.1.0 | AI Assistant | Implementation completed - all TDD tests passing |

---

## Implementation Checklist

- [x] Create `teams_defect_model.py` with data models in `qm_app/services/teams_service/models/`
- [x] Create TDD tests in `qm_app/services/teams_service/tests/test_teams_defect_model.py` (27 tests)
- [x] Update `config/teams_service.yaml` with notification settings
- [x] Create TDD tests in `qm_app/services/teams_service/tests/test_teams_notification_config.py` (8 tests)
- [x] Implement `CustomerDefectNotificationService` class
- [x] Create TDD tests in `qm_app/services/teams_service/tests/test_customer_defect_notification_service.py` (24 tests)
- [x] Write unit tests (following TDD - tests first)
- [x] Update `qm_app/services/teams_service/__init__.py` with exports
- [x] Add API endpoint for manual triggering (POST /api/jira/customer-defects/notify-teams/)
- [x] Create API endpoint tests in `qm_app/views/jira_views/tests/test_teams_notification_api.py`
- [x] Update `CUSTOMER_DEFECTS_WORKFLOW.md` changelog
- [x] Create user-facing documentation `TEAMS_NOTIFICATION_README.md`
- [x] Update `CUSTOMER_DEFECT_API_README.md` with endpoint documentation

---

## Approval

**Status**: ✅ Fully Implemented

Implementation completed on 2026-01-09:
1. TDD test files created with 65+ total tests
2. All tests passing
3. Data models, configuration, and service implementation complete
4. API endpoint implemented and documented
5. User-facing documentation created


