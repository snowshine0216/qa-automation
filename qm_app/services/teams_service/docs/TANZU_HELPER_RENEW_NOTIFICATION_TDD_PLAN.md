# Tanzu Helper Renewal Notification - TDD Implementation Plan

> **TDD Implementation Plan for Sending Tanzu Renewal PR Notifications to Microsoft Teams**

## Table of Contents

- [Overview](#overview)
- [Requirements Analysis](#requirements-analysis)
- [Architecture Overview](#architecture-overview)
- [Data Models](#data-models)
- [Configuration Strategy](#configuration-strategy)
- [API/Interface Specs](#apiinterface-specs)
- [Adaptive Card Layout Design](#adaptive-card-layout-design)
- [Implementation Details](#implementation-details)
- [Logging Strategy](#logging-strategy)
- [Resilience Strategy](#resilience-strategy)
- [Cache Strategy](#cache-strategy)
- [Test Strategy](#test-strategy)
- [Playground Script](#playground-script)
- [Changelog](#changelog)

---

## Overview

This document outlines the TDD implementation plan for sending Tanzu renewal PR notifications to the "tanzu_helper" Microsoft Teams channel. The feature consumes the response from `POST /api/tanzu-renewal/trigger` and creates rich Adaptive Cards listing PRs waiting for approval.

### Key Features

- **Consume Trigger Response**: Accept the API response from `/api/tanzu-renewal/trigger`
- **New API Endpoint**: `POST /api/tanzu-renewal/notify` to receive and process notifications
- **Dual Notification Strategy**: 
  - Success PRs → `tanzu_helper_renew_notification.webhook_url`
  - Failed renewals → `teams.default_webhook_url` with `@mention` for `default_notifier`
- **Conditional Approver Display**: Show 3 approvers in footer (as plain text if `notify_owner: false`)
- **Dry Run Skip**: No notification sent in dry_run mode
- **Color-coded Status**: Green for success, Red for failed

### Reference Documents

- [TANZU_AUTO_RENEWAL_BACKEND_DESIGN.md](../../github_service/docs/TANZU_AUTO_RENEWAL_BACKEND_DESIGN.md)
- [CUSTOMER_DEFECTS_TEAMS_NOTIFICATION_PLAN.md](./CUSTOMER_DEFECTS_TEAMS_NOTIFICATION_PLAN.md)
- [TEAMS_BASE_SERVICE_IMPLEMENTATION_PLAN.md](./TEAMS_BASE_SERVICE_IMPLEMENTATION_PLAN.md)

---

## Requirements Analysis

### Functional Requirements

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-01 | Create new endpoint `POST /api/tanzu-renewal/notify` | High |
| FR-02 | Consume response from `/api/tanzu-renewal/trigger` | High |
| FR-03 | Build Adaptive Card with header "Tanzu Renewal PRs Waiting for Merge" | High |
| FR-04 | List all successful PRs with clickable links | High |
| FR-05 | Show 3 approvers in footer from config (plain text if `notify_owner: false`) | High |
| FR-06 | Tag approvers with @mention only if `notify_owner: true` | High |
| FR-07 | Send failed renewals to `default_webhook_url` with `@mention` for `default_notifier` | High |
| FR-08 | Skip notification entirely in dry_run mode | High |
| FR-09 | Use different colors for successful (green) vs failed (red) renewals | Medium |
| FR-10 | Create playground script for testing with fake responses | Medium |

### Non-Functional Requirements

| ID | Requirement | Priority |
|----|-------------|----------|
| NFR-01 | Use existing `TeamsBaseService` for HTTP operations | High |
| NFR-02 | Use Pydantic for API models (touches external API) | High |
| NFR-03 | Use dataclasses for internal configuration | High |
| NFR-04 | Load configuration via `ConfigurationService` | High |
| NFR-05 | Comprehensive logging with context | Medium |
| NFR-06 | Retry mechanism for Teams webhook failures | Medium |

### Input Data Structure

The input is the JSON response from `POST /api/tanzu-renewal/trigger`:

```json
{
  "success": true,
  "triggered_at": "2025-12-24T05:00:00Z",
  "environments_checked": 3,
  "renewals_triggered": 2,
  "dry_run": false,
  "details": [
    {
      "environment_name": "mci-u6btx-dev",
      "success": true,
      "status": "pr_created",
      "pr_url": "https://github.com/mstr-kiai/tanzu-whitelist/pull/124",
      "pr_number": 124,
      "new_expiry": "2026-02-21",
      "error_message": null,
      "skipped": false,
      "skip_reason": null
    },
    {
      "environment_name": "mci-ac4b2-dev",
      "success": false,
      "status": "failed",
      "pr_url": null,
      "pr_number": null,
      "new_expiry": null,
      "error_message": "GitHub API rate limit exceeded",
      "skipped": false,
      "skip_reason": null
    }
  ]
}
```

---

## Architecture Overview

### Component Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           Tanzu Renewal Notify Flow                         │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────┐     ┌──────────────────────────────────────────┐      │
│  │   Jenkins/API   │────▶│  POST /api/tanzu-renewal/trigger         │      │
│  │   (Scheduled)   │     └──────────────────────────────────────────┘      │
│  └─────────────────┘                        │                               │
│                                             ▼                               │
│                              ┌──────────────────────────────────────┐      │
│                              │  POST /api/tanzu-renewal/notify       │      │
│                              │  (New Endpoint)                       │      │
│                              └──────────────────────────────────────┘      │
│                                             │                               │
│                                             ▼                               │
│                    ┌────────────────────────────────────────────────┐      │
│                    │     TanzuHelperRenewNotificationService        │      │
│                    │                                                 │      │
│                    │  • Transform trigger response → Notification    │      │
│                    │  • Build Adaptive Cards (success/failure)       │      │
│                    │  • Route to appropriate webhook                 │      │
│                    │  • Handle @mentions for approvers               │      │
│                    └────────────────────────────────────────────────┘      │
│                                             │                               │
│                         ┌───────────────────┴────────────────────┐         │
│                         │                                        │         │
│                         ▼                                        ▼         │
│            ┌────────────────────────┐          ┌────────────────────────┐  │
│            │  Success Notification  │          │  Failure Notification  │  │
│            │                        │          │                        │  │
│            │  → tanzu_helper webhook│          │  → default_webhook_url │  │
│            │  → List PRs (green)    │          │  → @mention notifier   │  │
│            │  → Approvers (footer)  │          │  → Failed details (red)│  │
│            └────────────────────────┘          └────────────────────────┘  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### Sequence Diagram

```
Jenkins          API Endpoint              Service                 Teams
   │                  │                       │                       │
   │  POST /trigger   │                       │                       │
   │─────────────────▶│                       │                       │
   │                  │                       │                       │
   │  Response JSON   │                       │                       │
   │◀─────────────────│                       │                       │
   │                  │                       │                       │
   │  POST /notify    │                       │                       │
   │─────────────────▶│                       │                       │
   │                  │  send_notification()  │                       │
   │                  │──────────────────────▶│                       │
   │                  │                       │                       │
   │                  │                       │ [Check dry_run]       │
   │                  │                       │                       │
   │                  │                       │ [If dry_run: skip]    │
   │                  │                       │                       │
   │                  │                       │ [Split success/fail]  │
   │                  │                       │                       │
   │                  │                       │  POST success card    │
   │                  │                       │──────────────────────▶│
   │                  │                       │                   200 │
   │                  │                       │◀──────────────────────│
   │                  │                       │                       │
   │                  │                       │  POST failure card    │
   │                  │                       │──────────────────────▶│
   │                  │                       │                   200 │
   │                  │                       │◀──────────────────────│
   │                  │                       │                       │
   │                  │  NotificationResult   │                       │
   │◀─────────────────│◀──────────────────────│                       │
```

---

## Data Models

### Pydantic Models (API-facing)

```python
# File: qm_app/services/teams_service/models/tanzu_renewal_notification_model.py
"""
Pydantic models for Tanzu Renewal Notification API.

Uses Pydantic for API-facing models as per project convention:
"Always use Pydantic for anything that touches an LLM or an API"
"""

from pydantic import BaseModel, Field
from typing import List, Optional
from enum import Enum


class RenewalStatus(str, Enum):
    """Status of a renewal attempt."""
    PR_CREATED = "pr_created"
    FAILED = "failed"
    DRY_RUN = "dry_run"
    SKIPPED = "skipped"


class RenewalDetailItem(BaseModel):
    """
    Single environment renewal detail from trigger response.
    
    Maps directly to items in the 'details' array of trigger response.
    """
    environment_name: str = Field(description="Full environment name (e.g., mci-u6btx-dev)")
    success: bool = Field(description="Whether renewal was successful")
    status: RenewalStatus = Field(description="Status of the renewal attempt")
    pr_url: Optional[str] = Field(default=None, description="URL of created PR")
    pr_number: Optional[int] = Field(default=None, description="PR number in repository")
    new_expiry: Optional[str] = Field(default=None, description="New expiration date after renewal")
    error_message: Optional[str] = Field(default=None, description="Error message if failed")
    skipped: bool = Field(default=False, description="Whether renewal was skipped")
    skip_reason: Optional[str] = Field(default=None, description="Reason for skipping")
    
    def get_pr_link_markdown(self) -> str:
        """
        Generate markdown link for PR.
        
        Returns:
            Markdown formatted PR link, e.g., "[#124](https://...)"
        """
        if self.pr_url and self.pr_number:
            return f"[#{self.pr_number}]({self.pr_url})"
        return "—"
    
    def is_pr_created(self) -> bool:
        """Check if this renewal resulted in a PR creation."""
        return self.status == RenewalStatus.PR_CREATED and self.success


class TanzuRenewalTriggerResponse(BaseModel):
    """
    Response from POST /api/tanzu-renewal/trigger.
    
    This is the input to the notification service.
    """
    success: bool = Field(description="Overall success status")
    triggered_at: str = Field(description="Timestamp when renewal was triggered")
    environments_checked: int = Field(description="Total environments checked")
    renewals_triggered: int = Field(description="Number of renewals triggered")
    dry_run: bool = Field(default=False, description="Whether this was a dry run")
    details: List[RenewalDetailItem] = Field(default_factory=list, description="Details per environment")
    
    def get_successful_prs(self) -> List[RenewalDetailItem]:
        """Get list of successfully created PRs."""
        return [d for d in self.details if d.is_pr_created()]
    
    def get_distinct_prs(self) -> List[RenewalDetailItem]:
        """
        Get list of distinct successfully created PRs.
        
        Deduplicates PRs by pr_url to ensure the adaptive card shows
        unique PRs only. This handles cases where the same PR might
        appear multiple times in the trigger response.
        
        Returns:
            List of RenewalDetailItem with unique pr_url values
        """
        seen_urls: set[str] = set()
        distinct_prs: List[RenewalDetailItem] = []
        
        for detail in self.details:
            if not detail.is_pr_created():
                continue
            if detail.pr_url and detail.pr_url not in seen_urls:
                seen_urls.add(detail.pr_url)
                distinct_prs.append(detail)
        
        return distinct_prs
    
    def get_failed_renewals(self) -> List[RenewalDetailItem]:
        """Get list of failed renewals."""
        return [d for d in self.details if not d.success and not d.skipped]
    
    def get_skipped_renewals(self) -> List[RenewalDetailItem]:
        """Get list of skipped renewals."""
        return [d for d in self.details if d.skipped]
    
    def has_successful_prs(self) -> bool:
        """Check if there are any successful PRs to notify about."""
        return len(self.get_distinct_prs()) > 0
    
    def has_failures(self) -> bool:
        """Check if there are any failures to report."""
        return len(self.get_failed_renewals()) > 0
    
    def is_dry_run(self) -> bool:
        """Check if this was a dry run (should skip notification)."""
        return self.dry_run


class TanzuNotifyRequest(BaseModel):
    """
    Request body for POST /api/tanzu-renewal/notify.
    
    Wraps the trigger response for the notification endpoint.
    """
    trigger_response: TanzuRenewalTriggerResponse = Field(
        description="The full response from /api/tanzu-renewal/trigger"
    )
    
    # Optional override for testing
    force_send: bool = Field(
        default=False, 
        description="Force send notification even in dry_run mode (for testing)"
    )
```

### Result Dataclass (Internal)

```python
# File: qm_app/services/teams_service/models/tanzu_renewal_notification_model.py
# (continued)

from dataclasses import dataclass, field
from typing import List


@dataclass
class TanzuNotificationResult:
    """
    Result of a Tanzu renewal notification attempt.
    
    Uses dataclass as it's internal configuration, not API-facing.
    """
    success: bool
    success_cards_sent: int = 0
    failure_cards_sent: int = 0
    prs_notified: int = 0
    failures_notified: int = 0
    message: str = ""
    errors: List[str] = field(default_factory=list)
    skipped_dry_run: bool = False
```

---

## Configuration Strategy

### Configuration Updates to `config/teams_service.yaml`

The configuration is already added at line 89-97. Here's the complete section:

```yaml
# config/teams_service.yaml

teams:
  # ... existing settings ...
  
  # Default notifier for system alerts and failures
  default_notifier: xuyin@microstrategy.com
  
  # =============================================================================
  # Tanzu Helper Renewal Notification Settings
  # =============================================================================
  tanzu_helper_renew_notification:
    # Master toggle for sending renewal notifications to Teams
    enabled: true
    
    # Whether to tag/mention the approvers in the notification
    # When true: Includes @mention for approvers in the card
    # When false: Shows approver names as plain text without mention
    notify_owner: false
    
    # Webhook URL for Tanzu renewal notifications (tanzu_helper channel)
    webhook_url: "https://..."
    
    # List of approvers to display in footer (emails for @mention resolution)
    approver:
      - jmao@microstrategy.com
      - daoli@microstrategy.com
      - yumao@microstrategy.com
```

### Configuration Dataclass

```python
# File: qm_app/services/teams_service/models/tanzu_notification_config.py
"""
Configuration dataclass for Tanzu Helper Renewal Notification.

Uses dataclass for internal configuration as per project convention.
"""

from dataclasses import dataclass, field
from typing import List


@dataclass(frozen=True)
class TanzuNotificationConfig:
    """
    Configuration for Tanzu renewal notifications.
    
    Loaded from config/teams_service.yaml via ConfigurationService.
    Uses frozen=True for immutability.
    """
    enabled: bool = False
    notify_owner: bool = False
    webhook_url: str = ""
    approvers: List[str] = field(default_factory=list)
    default_webhook_url: str = ""
    default_notifier: str = ""
    
    def should_tag_approvers(self) -> bool:
        """Check if approvers should be @mentioned."""
        return self.notify_owner
    
    def get_success_webhook_url(self) -> str:
        """Get webhook URL for success notifications."""
        return self.webhook_url or self.default_webhook_url
    
    def get_failure_webhook_url(self) -> str:
        """Get webhook URL for failure notifications (always default)."""
        return self.default_webhook_url
```

### Configuration Loading Function

```python
def load_tanzu_notification_config() -> TanzuNotificationConfig:
    """
    Load Tanzu notification configuration from YAML.
    
    Returns:
        TanzuNotificationConfig instance with settings from teams_service.yaml
    """
    config_service = get_config_service()
    config_name = "teams_service"
    prefix = "teams.tanzu_helper_renew_notification"
    
    return TanzuNotificationConfig(
        enabled=config_service.get_value(config_name, f"{prefix}.enabled", default=False),
        notify_owner=config_service.get_value(config_name, f"{prefix}.notify_owner", default=False),
        webhook_url=config_service.get_value(config_name, f"{prefix}.webhook_url", default=""),
        approvers=config_service.get_value(config_name, f"{prefix}.approver", default=[]),
        default_webhook_url=config_service.get_value(config_name, "teams.default_webhook_url", default=""),
        default_notifier=config_service.get_value(config_name, "teams.default_notifier", default=""),
    )
```

---

## API/Interface Specs

### New Endpoint: `POST /api/tanzu-renewal/notify`

**File**: `qm_app/urls/tanzu_renewal_urls.py` (update existing)

```python
# Add to existing urlpatterns:
path(
    'api/tanzu-renewal/notify',
    TanzuRenewalNotifyView.as_view(),
    name='notify_renewal'
),
```

**View Implementation**:

```python
# File: qm_app/views/tanzu_renewal_views/__init__.py (add to existing)

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from pydantic import ValidationError

from qm_app.services.teams_service.tanzu_helper_renew_notification_service import (
    TanzuHelperRenewNotificationService,
    get_tanzu_helper_notification_service,
)
from qm_app.services.teams_service.models.tanzu_renewal_notification_model import (
    TanzuNotifyRequest,
)


class TanzuRenewalNotifyView(APIView):
    """
    API endpoint to send Tanzu renewal notifications to Teams.
    
    POST /api/tanzu-renewal/notify
    
    Accepts the response from /api/tanzu-renewal/trigger and sends
    appropriate notifications to Teams channels.
    """
    
    async def post(self, request):
        """
        Send Tanzu renewal notification to Teams.
        
        Request Body:
            {
                "trigger_response": { ... response from /trigger ... },
                "force_send": false  // optional, for testing
            }
        
        Response:
            {
                "success": true,
                "success_cards_sent": 1,
                "failure_cards_sent": 0,
                "prs_notified": 2,
                "message": "Sent 1 success card with 2 PRs"
            }
        """
        try:
            # Validate request with Pydantic
            notify_request = TanzuNotifyRequest.model_validate(request.data)
        except ValidationError as e:
            return Response(
                {"error": "Invalid request", "details": e.errors()},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Get service and send notification
        service = get_tanzu_helper_notification_service()
        result = await service.send_renewal_notification(
            trigger_response=notify_request.trigger_response,
            force_send=notify_request.force_send,
        )
        
        return Response({
            "success": result.success,
            "success_cards_sent": result.success_cards_sent,
            "failure_cards_sent": result.failure_cards_sent,
            "prs_notified": result.prs_notified,
            "failures_notified": result.failures_notified,
            "message": result.message,
            "skipped_dry_run": result.skipped_dry_run,
            "errors": result.errors,
        })
```

---

## Adaptive Card Layout Design

### Success Card Layout

```
┌─────────────────────────────────────────────────────────────────────────┐
│  🔔 Tanzu Renewal PRs Waiting for Merge                                 │
│  Triggered: 2026-02-08 | Renewals: 2 PRs                                │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │ ENVIRONMENT         │ PR LINK           │ NEW EXPIRY           │   │
│  ├─────────────────────────────────────────────────────────────────┤   │
│  │ mci-u6btx-dev       │ #124              │ 2026-02-21          │   │ (green)
│  │ mci-ac4b2-dev       │ #125              │ 2026-02-21          │   │ (green)
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
│  ─────────────────────────────────────────────────────────────────────  │
│  👤 Approvers: Jian Mao, Dao Li, Yu Mao                                 │
│                                                                         │
│  [View All PRs in GitHub]                                               │
└─────────────────────────────────────────────────────────────────────────┘
```

### Failure Card Layout

```
┌─────────────────────────────────────────────────────────────────────────┐
│  ⚠️ Tanzu Renewal Failures                                              │
│  Triggered: 2026-02-08 | Failures: 1                                    │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │ ENVIRONMENT         │ ERROR                                     │   │
│  ├─────────────────────────────────────────────────────────────────┤   │
│  │ mci-xyz99-dev       │ GitHub API rate limit exceeded           │   │ (red)
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
│  ─────────────────────────────────────────────────────────────────────  │
│  🔔 @xuyin                                                              │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

### Card Color Coding

| Status | Background Style | Text Color |
|--------|-----------------|------------|
| Success (PR Created) | Container.good | TextColor.Good (green) |
| Failed | Container.attention | TextColor.Attention (red) |

---

## Implementation Details

### Main Service Class

```python
# File: qm_app/services/teams_service/tanzu_helper_renew_notification_service.py
"""
Tanzu Helper Renewal Notification Service

Service for sending Tanzu environment renewal PR notifications to Microsoft Teams.

Features:
    - Consumes /api/tanzu-renewal/trigger response
    - Sends success PRs to tanzu_helper channel
    - Sends failures to default webhook with @mention
    - Conditionally tags approvers
    - Skips notification in dry_run mode
"""

import logging
from typing import Optional

from qm_app.services.teams_service.teams_base_service import TeamsBaseService
from qm_app.services.configuration_service import get_config_service
from qm_app.services.teams_service.models.tanzu_renewal_notification_model import (
    TanzuRenewalTriggerResponse,
    TanzuNotificationResult,
    RenewalDetailItem,
)
from qm_app.services.teams_service.models.tanzu_notification_config import (
    TanzuNotificationConfig,
    load_tanzu_notification_config,
)
from qm_app.services.teams_service.models import MentionEntity
from qm_app.services.teams_service.adaptive_card_elements import (
    TextBlock,
    Column,
    ColumnSet,
    Container,
    Spacing,
)

logger = logging.getLogger(__name__)


class TanzuHelperRenewNotificationService:
    """
    Service for sending Tanzu renewal notifications to Teams.
    
    Follows the same pattern as CustomerDefectNotificationService.
    """
    
    # GitHub repository URL for the "View All PRs" button
    GITHUB_REPO_URL = "https://github.com/mstr-kiai/tanzu-whitelist/pulls"
    
    def __init__(self):
        """Initialize the notification service."""
        self._teams_service = TeamsBaseService()
        self._config = load_tanzu_notification_config()
        logger.info("TanzuHelperRenewNotificationService initialized")
    
    # =========================================================================
    # Public API
    # =========================================================================
    
    async def send_renewal_notification(
        self,
        trigger_response: TanzuRenewalTriggerResponse,
        force_send: bool = False,
    ) -> TanzuNotificationResult:
        """
        Send renewal notification to Teams.
        
        Args:
            trigger_response: Response from /api/tanzu-renewal/trigger
            force_send: Force send even in dry_run mode (for testing)
        
        Returns:
            TanzuNotificationResult with success/failure details
        """
        # Check if we should skip
        should_skip, skip_reason = self._should_skip_notification(
            trigger_response, force_send
        )
        if should_skip:
            logger.info(f"Skipping notification: {skip_reason}")
            return TanzuNotificationResult(
                success=True,
                message=skip_reason,
                skipped_dry_run=trigger_response.is_dry_run() and not force_send,
            )
        
        errors: list[str] = []
        success_cards_sent = 0
        failure_cards_sent = 0
        prs_notified = 0
        failures_notified = 0
        
        # Send success card for distinct PRs
        distinct_prs = trigger_response.get_distinct_prs()
        if distinct_prs:
            try:
                card_body = self._build_success_card_body(
                    distinct_prs, trigger_response.triggered_at
                )
                card_actions = self._build_success_card_actions()
                msteams_entities = self._build_approvers_entities() if self._config.should_tag_approvers() else None
                
                posted = await self._post_success_card(
                    card_body, card_actions, msteams_entities
                )
                if posted:
                    success_cards_sent += 1
                    prs_notified = len(distinct_prs)
                else:
                    errors.append("Failed to post success card")
            except Exception as e:
                logger.exception("Error posting success card")
                errors.append(f"Success card error: {str(e)}")
        
        # Send failure card
        failed_renewals = trigger_response.get_failed_renewals()
        if failed_renewals:
            try:
                card_body = self._build_failure_card_body(
                    failed_renewals, trigger_response.triggered_at
                )
                notifier_block, notifier_entities = self._build_notifier_mention()
                card_body.append(notifier_block)
                
                posted = await self._post_failure_card(card_body, notifier_entities)
                if posted:
                    failure_cards_sent += 1
                    failures_notified = len(failed_renewals)
                else:
                    errors.append("Failed to post failure card")
            except Exception as e:
                logger.exception("Error posting failure card")
                errors.append(f"Failure card error: {str(e)}")
        
        message = self._build_result_message(
            success_cards_sent, failure_cards_sent, prs_notified, failures_notified
        )
        
        return TanzuNotificationResult(
            success=len(errors) == 0,
            success_cards_sent=success_cards_sent,
            failure_cards_sent=failure_cards_sent,
            prs_notified=prs_notified,
            failures_notified=failures_notified,
            message=message,
            errors=errors,
        )
    
    def _build_result_message(
        self,
        success_cards: int,
        failure_cards: int,
        prs: int,
        failures: int,
    ) -> str:
        """Build human-readable result message."""
        parts = []
        if success_cards > 0:
            parts.append(f"Sent {success_cards} success card with {prs} PRs")
        if failure_cards > 0:
            parts.append(f"Sent {failure_cards} failure card with {failures} failures")
        if not parts:
            return "No cards sent"
        return "; ".join(parts)
    
    # =========================================================================
    # Private: Notification Decision Logic
    # =========================================================================
    
    def _should_skip_notification(
        self, 
        trigger_response: TanzuRenewalTriggerResponse,
        force_send: bool,
    ) -> tuple[bool, str]:
        """
        Determine if notification should be skipped.
        
        Returns:
            Tuple of (should_skip, reason)
        """
        if not self._is_notification_enabled():
            return True, "Notifications disabled in configuration"
        
        if trigger_response.is_dry_run() and not force_send:
            return True, "Dry run mode - notification skipped"
        
        if not trigger_response.has_successful_prs() and not trigger_response.has_failures():
            return True, "No PRs or failures to notify"
        
        return False, ""
    
    def _is_notification_enabled(self) -> bool:
        """Check if notifications are enabled in configuration."""
        return self._config.enabled
    
    # =========================================================================
    # Private: Card Building - Success
    # =========================================================================
    
    def _build_success_card_body(
        self,
        successful_prs: list[RenewalDetailItem],
        triggered_at: str,
    ) -> list[dict]:
        """
        Build Adaptive Card body for successful PR notifications.
        
        Args:
            successful_prs: List of successfully created PRs (already distinct)
            triggered_at: Timestamp when renewal was triggered
        
        Returns:
            List of Adaptive Card body elements
        """
        card_body = []
        
        # Header
        card_body.append(
            TextBlock("🔔 Tanzu Renewal PRs Waiting for Merge")
            .bold()
            .large()
            .accent()
            .build()
        )
        
        # Subtitle with metadata
        triggered_date = triggered_at[:10] if len(triggered_at) >= 10 else triggered_at
        subtitle = f"Triggered: {triggered_date} | Renewals: {len(successful_prs)} PRs"
        card_body.append(
            TextBlock(subtitle).small().subtle().build()
        )
        
        # Separator
        card_body.append({"type": "TextBlock", "text": " ", "spacing": "Medium"})
        
        # PR rows
        for pr_detail in successful_prs:
            pr_row = self._build_pr_row(pr_detail)
            card_body.append(pr_row)
        
        # Separator before footer
        card_body.append({"type": "TextBlock", "text": "─" * 40, "spacing": "Medium"})
        
        # Approvers footer
        approvers_footer = self._build_approvers_footer()
        card_body.append(approvers_footer)
        
        return card_body
    
    def _build_pr_row(
        self,
        pr_detail: RenewalDetailItem,
    ) -> dict:
        """
        Build a single PR row for the card.
        
        Uses green color for success status.
        """
        pr_link = pr_detail.get_pr_link_markdown()
        new_expiry = pr_detail.new_expiry or "—"
        
        row = (
            ColumnSet()
            .add_column(
                Column()
                .width("1")
                .add_item(TextBlock(pr_detail.environment_name).build())
            )
            .add_column(
                Column()
                .auto_width()
                .add_item(TextBlock(pr_link).good().build())
            )
            .add_column(
                Column()
                .auto_width()
                .add_item(TextBlock(new_expiry).subtle().build())
            )
        )
        
        return row.build()
    
    def _build_approvers_footer(self) -> dict:
        """
        Build approvers footer section.
        
        Shows approver names, with @mention if notify_owner is true.
        """
        approvers = self._config.approvers
        if not approvers:
            return TextBlock("👤 Approvers: Not configured").subtle().build()
        
        if self._config.should_tag_approvers():
            # Format approvers with @mention tags
            approver_tags = ", ".join(
                f"<at>{self._email_to_name(email)}</at>" for email in approvers
            )
            text = f"👤 Approvers: {approver_tags}"
        else:
            # Plain text approver names
            approver_names = ", ".join(
                self._email_to_name(email) for email in approvers
            )
            text = f"👤 Approvers: {approver_names}"
        
        return TextBlock(text).build()
    
    def _email_to_name(self, email: str) -> str:
        """
        Convert email to display name.
        
        Examples:
            jmao@microstrategy.com -> Jian Mao
            daoli@microstrategy.com -> Daoli
        """
        username = email.split("@")[0]
        # Simple capitalization for display
        return username.title()
    
    def _build_approvers_entities(self) -> list[dict]:
        """Build msteams.entities for approver @mentions."""
        entities = []
        for email in self._config.approvers:
            name = self._email_to_name(email)
            entities.append(
                MentionEntity.from_owner(name, email).build()
            )
        return entities
    
    def _build_success_card_actions(self) -> list[dict]:
        """Build action buttons for success card."""
        return [
            {
                "type": "Action.OpenUrl",
                "title": "View All PRs in GitHub",
                "url": self.GITHUB_REPO_URL,
            }
        ]
    
    # =========================================================================
    # Private: Card Building - Failure
    # =========================================================================
    
    def _build_failure_card_body(
        self,
        failed_renewals: list[RenewalDetailItem],
        triggered_at: str,
    ) -> list[dict]:
        """
        Build Adaptive Card body for failure notifications.
        
        Args:
            failed_renewals: List of failed renewal attempts
            triggered_at: Timestamp when renewal was triggered
        
        Returns:
            List of Adaptive Card body elements (red-styled)
        """
        card_body = []
        
        # Header (red/attention style)
        card_body.append(
            TextBlock("⚠️ Tanzu Renewal Failures")
            .bold()
            .large()
            .attention()
            .build()
        )
        
        # Subtitle
        triggered_date = triggered_at[:10] if len(triggered_at) >= 10 else triggered_at
        subtitle = f"Triggered: {triggered_date} | Failures: {len(failed_renewals)}"
        card_body.append(
            TextBlock(subtitle).small().subtle().build()
        )
        
        # Separator
        card_body.append({"type": "TextBlock", "text": " ", "spacing": "Medium"})
        
        # Failure rows
        for failure in failed_renewals:
            failure_row = self._build_failure_row(failure)
            card_body.append(failure_row)
        
        # Separator before notifier
        card_body.append({"type": "TextBlock", "text": "─" * 40, "spacing": "Medium"})
        
        return card_body
    
    def _build_failure_row(
        self,
        failure_detail: RenewalDetailItem,
    ) -> dict:
        """
        Build a single failure row for the card.
        
        Uses red color for failure status.
        """
        error = failure_detail.error_message or "Unknown error"
        
        row = (
            ColumnSet()
            .add_column(
                Column()
                .width("1")
                .add_item(TextBlock(failure_detail.environment_name).build())
            )
            .add_column(
                Column()
                .width("2")
                .add_item(TextBlock(error).attention().build())
            )
        )
        
        return row.build()
    
    def _build_notifier_mention(self) -> tuple[dict, list[dict]]:
        """
        Build @mention for default_notifier.
        
        Returns:
            Tuple of (TextBlock dict, msteams.entities list)
        """
        notifier_email = self._config.default_notifier
        if not notifier_email:
            return (
                TextBlock("🔔 No notifier configured").subtle().build(),
                [],
            )
        
        notifier_name = self._email_to_name(notifier_email)
        text_block = TextBlock(f"🔔 <at>{notifier_name}</at>").build()
        
        entities = [
            MentionEntity.from_owner(notifier_name, notifier_email).build()
        ]
        
        return text_block, entities
    
    # =========================================================================
    # Private: Webhook Posting
    # =========================================================================
    
    # Note: _post_success_card and _post_failure_card are very similar. They could 
    # technically be merged into a generic _post_card(body, actions, entities, webhook_url), 
    # but keeping them separate allows for distinct logging contexts ("success" vs "failure"), 
    # which is valuable operationally.
    async def _post_success_card(
        self,
        card_body: list[dict],
        card_actions: list[dict],
        msteams_entities: Optional[list[dict]] = None,
    ) -> bool:
        """Post success notification to tanzu_helper webhook."""
        webhook_url = self._config.get_success_webhook_url()
        if not webhook_url:
            logger.error("No webhook URL configured for success notification")
            return False
        
        logger.info(
            "Posting success card to tanzu_helper channel",
            extra={"webhook": webhook_url[:50] + "..."},
        )
        
        return await self._teams_service.post_adaptive_card(
            webhook_url=webhook_url,
            card_body=card_body,
            card_actions=card_actions,
            msteams_entities=msteams_entities,
        )
    
    async def _post_failure_card(
        self,
        card_body: list[dict],
        msteams_entities: list[dict],
    ) -> bool:
        """Post failure notification to default webhook with @mention."""
        webhook_url = self._config.get_failure_webhook_url()
        if not webhook_url:
            logger.error("No default webhook URL configured for failure notification")
            return False
        
        logger.warning(
            "Posting failure card with @mention",
            extra={"webhook": webhook_url[:50] + "..."},
        )
        
        return await self._teams_service.post_adaptive_card(
            webhook_url=webhook_url,
            card_body=card_body,
            card_actions=[],
            msteams_entities=msteams_entities,
        )
    
    # =========================================================================
    # Configuration
    # =========================================================================
    
    def reload_config(self) -> None:
        """Reload configuration from YAML file."""
        self._config = load_tanzu_notification_config()
        logger.info("TanzuHelperRenewNotificationService configuration reloaded")


# =============================================================================
# Module-level Singleton
# =============================================================================

_notification_service: Optional[TanzuHelperRenewNotificationService] = None


def get_tanzu_helper_notification_service() -> TanzuHelperRenewNotificationService:
    """
    Get the global TanzuHelperRenewNotificationService instance.
    
    Returns:
        TanzuHelperRenewNotificationService singleton instance
    """
    global _notification_service
    if _notification_service is None:
        _notification_service = TanzuHelperRenewNotificationService()
    return _notification_service
```

### Function Breakdown (10-20 lines each)

Each function is designed to be small and testable:

| Function | Lines | Responsibility |
|----------|-------|----------------|
| `send_renewal_notification` | ~50 | Main orchestration with error handling |
| `_build_result_message` | ~10 | Build human-readable result message |
| `_should_skip_notification` | ~10 | Decision logic for skip |
| `_is_notification_enabled` | ~3 | Check config enabled flag |
| `_build_success_card_body` | ~25 | Assemble success card |
| `_build_pr_row` | ~20 | Single PR row with green style |
| `_build_approvers_footer` | ~15 | Approver list (mention or plain) |
| `_email_to_name` | ~5 | Convert email to display name |
| `_build_approvers_entities` | ~10 | Build @mention entities for approvers |
| `_build_success_card_actions` | ~8 | Build "View All PRs" button |
| `_build_failure_card_body` | ~25 | Assemble failure card |
| `_build_failure_row` | ~15 | Single failure row with red style |
| `_build_notifier_mention` | ~12 | @mention for default_notifier |
| `_post_success_card` | ~15 | Post to success webhook |
| `_post_failure_card` | ~15 | Post to failure webhook |

---

## Logging Strategy

```python
# Logging examples in the service

logger.info(
    "Processing Tanzu renewal notification",
    extra={
        "triggered_at": trigger_response.triggered_at,
        "total_prs": len(trigger_response.get_successful_prs()),
        "total_failures": len(trigger_response.get_failed_renewals()),
        "dry_run": trigger_response.is_dry_run(),
    }
)

logger.info(
    "Skipping notification - dry run mode",
    extra={"triggered_at": trigger_response.triggered_at}
)

logger.info(
    "Success card posted to tanzu_helper channel",
    extra={
        "prs_count": len(successful_prs),
        "webhook": self._config.get_success_webhook_url()[:50] + "...",
    }
)

logger.warning(
    "Failure card posted with @mention",
    extra={
        "failures_count": len(failed_renewals),
        "notifier": self._config.default_notifier,
    }
)

logger.error(
    "Failed to post notification card",
    extra={"error": str(e), "webhook_type": "success"},
    exc_info=True
)
```

---

## Resilience Strategy

### Retry Configuration

The service uses `TeamsBaseService` which already has retry and circuit breaker configured in `teams_service.yaml`:

```yaml
teams:
  retry:
    max_attempts: 5
    min_wait: 0.5
    max_wait: 60.0
    jitter: 2.0
  
  circuit_breaker:
    enabled: true
    failure_threshold: 5
    recovery_timeout: 30
    half_open_max_calls: 3
```

### Error Handling Strategy

```python
async def send_renewal_notification(...) -> TanzuNotificationResult:
    """Main method with comprehensive error handling."""
    errors = []
    
    try:
        # Send success card
        if trigger_response.has_successful_prs():
            success = await self._post_success_card(...)
            if not success:
                errors.append("Failed to post success card")
    except Exception as e:
        logger.exception("Error posting success card")
        errors.append(f"Success card error: {str(e)}")
    
    try:
        # Send failure card
        if trigger_response.has_failures():
            success = await self._post_failure_card(...)
            if not success:
                errors.append("Failed to post failure card")
    except Exception as e:
        logger.exception("Error posting failure card")
        errors.append(f"Failure card error: {str(e)}")
    
    return TanzuNotificationResult(
        success=len(errors) == 0,
        errors=errors,
        # ... other fields
    )
```

---

## Cache Strategy

This service does not require caching as:
1. Each notification is a one-time event
2. Configuration is loaded once at service initialization
3. No expensive repeated lookups

If needed in the future, configuration can be cached using:

```python
from qm_app.services.cache_service.cache_utils import fetch_or_compute

def _get_cached_config(self) -> TanzuNotificationConfig:
    """Get configuration with caching."""
    return fetch_or_compute(
        cache_key="tanzu_notification_config",
        compute_fn=load_tanzu_notification_config,
        ttl_seconds=300,  # 5 minutes
    )
```

---

## Test Strategy

### Test File Structure

```
qm_app/services/teams_service/tests/
├── test_tanzu_renewal_notification_model.py    # Pydantic model tests
├── test_tanzu_notification_config.py           # Config dataclass tests
├── test_tanzu_helper_notification_service.py   # Service tests
└── test_tanzu_notify_view.py                   # API endpoint tests
```

### Test Cases

#### 1. Unit Tests: Data Models

```python
# File: qm_app/services/teams_service/tests/test_tanzu_renewal_notification_model.py

import pytest
from qm_app.services.teams_service.models.tanzu_renewal_notification_model import (
    RenewalDetailItem,
    RenewalStatus,
    TanzuRenewalTriggerResponse,
    TanzuNotifyRequest,
)


class TestRenewalDetailItem:
    """Test RenewalDetailItem Pydantic model."""
    
    def test_get_pr_link_markdown_with_valid_pr(self):
        """
        GIVEN: RenewalDetailItem with pr_url and pr_number
        WHEN: Calling get_pr_link_markdown()
        THEN: Returns markdown formatted link "[#124](https://...)"
        """
        pass
    
    def test_get_pr_link_markdown_without_pr(self):
        """
        GIVEN: RenewalDetailItem without pr_url
        WHEN: Calling get_pr_link_markdown()
        THEN: Returns "—" dash
        """
        pass
    
    def test_is_pr_created_success(self):
        """
        GIVEN: RenewalDetailItem with status=PR_CREATED and success=True
        WHEN: Calling is_pr_created()
        THEN: Returns True
        """
        pass
    
    def test_is_pr_created_failed(self):
        """
        GIVEN: RenewalDetailItem with status=FAILED
        WHEN: Calling is_pr_created()
        THEN: Returns False
        """
        pass


class TestTanzuRenewalTriggerResponse:
    """Test TanzuRenewalTriggerResponse Pydantic model."""
    
    def test_get_successful_prs_filters_correctly(self):
        """
        GIVEN: Response with 2 success PRs and 1 failure
        WHEN: Calling get_successful_prs()
        THEN: Returns list with only 2 successful items
        """
        pass
    
    def test_get_failed_renewals_excludes_skipped(self):
        """
        GIVEN: Response with 1 failure and 1 skipped
        WHEN: Calling get_failed_renewals()
        THEN: Returns list with only 1 failed item (excludes skipped)
        """
        pass
    
    def test_is_dry_run_returns_correct_value(self):
        """
        GIVEN: Response with dry_run=True
        WHEN: Calling is_dry_run()
        THEN: Returns True
        """
        pass
    
    def test_has_successful_prs_true_when_exists(self):
        """
        GIVEN: Response with at least one successful PR
        WHEN: Calling has_successful_prs()
        THEN: Returns True
        """
        pass
    
    def test_has_successful_prs_false_when_empty(self):
        """
        GIVEN: Response with no successful PRs
        WHEN: Calling has_successful_prs()
        THEN: Returns False
        """
        pass
    
    def test_get_distinct_prs_deduplicates_by_url(self):
        """
        GIVEN: Response with 2 environments pointing to same PR URL
        WHEN: Calling get_distinct_prs()
        THEN: Returns only 1 distinct PR
        """
        pass
    
    def test_get_distinct_prs_returns_all_unique_prs(self):
        """
        GIVEN: Response with 3 environments each with different PR URLs
        WHEN: Calling get_distinct_prs()
        THEN: Returns all 3 distinct PRs
        """
        pass
    
    def test_get_distinct_prs_preserves_order(self):
        """
        GIVEN: Response with multiple PRs including duplicates
        WHEN: Calling get_distinct_prs()
        THEN: Returns PRs in their original order (first occurrence kept)
        """
        pass
```

#### 2. Unit Tests: Configuration

```python
# File: qm_app/services/teams_service/tests/test_tanzu_notification_config.py

import pytest
from qm_app.services.teams_service.models.tanzu_notification_config import (
    TanzuNotificationConfig,
    load_tanzu_notification_config,
)


class TestTanzuNotificationConfig:
    """Test TanzuNotificationConfig dataclass."""
    
    def test_should_tag_approvers_returns_notify_owner_value(self):
        """
        GIVEN: Config with notify_owner=True
        WHEN: Calling should_tag_approvers()
        THEN: Returns True
        """
        pass
    
    def test_get_success_webhook_url_prefers_specific_url(self):
        """
        GIVEN: Config with specific webhook_url set
        WHEN: Calling get_success_webhook_url()
        THEN: Returns the specific URL (not default)
        """
        pass
    
    def test_get_success_webhook_url_falls_back_to_default(self):
        """
        GIVEN: Config with empty webhook_url
        WHEN: Calling get_success_webhook_url()
        THEN: Returns default_webhook_url
        """
        pass
    
    def test_get_failure_webhook_url_always_returns_default(self):
        """
        GIVEN: Config with both webhook_url and default_webhook_url
        WHEN: Calling get_failure_webhook_url()
        THEN: Always returns default_webhook_url
        """
        pass


class TestLoadTanzuNotificationConfig:
    """Test configuration loading from YAML."""
    
    def test_load_config_from_yaml(self):
        """
        GIVEN: Valid teams_service.yaml with tanzu_helper_renew_notification
        WHEN: Calling load_tanzu_notification_config()
        THEN: Returns correctly populated TanzuNotificationConfig
        """
        pass
    
    def test_load_config_uses_defaults_for_missing_values(self):
        """
        GIVEN: YAML with missing optional fields
        WHEN: Calling load_tanzu_notification_config()
        THEN: Uses default values for missing fields
        """
        pass
```

#### 3. Unit Tests: Service Logic

```python
# File: qm_app/services/teams_service/tests/test_tanzu_helper_notification_service.py

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from qm_app.services.teams_service.tanzu_helper_renew_notification_service import (
    TanzuHelperRenewNotificationService,
)
from qm_app.services.teams_service.models.tanzu_renewal_notification_model import (
    TanzuRenewalTriggerResponse,
    RenewalDetailItem,
    RenewalStatus,
)


class TestTanzuHelperNotificationServiceSkipLogic:
    """Test notification skip logic."""
    
    @pytest.mark.asyncio
    async def test_skips_notification_in_dry_run_mode(self):
        """
        GIVEN: Trigger response with dry_run=True
        WHEN: Calling send_renewal_notification()
        THEN: Returns result with skipped_dry_run=True and no cards sent
        """
        pass
    
    @pytest.mark.asyncio
    async def test_force_send_overrides_dry_run(self):
        """
        GIVEN: Trigger response with dry_run=True and force_send=True
        WHEN: Calling send_renewal_notification()
        THEN: Sends notification despite dry_run
        """
        pass
    
    @pytest.mark.asyncio
    async def test_skips_when_disabled_in_config(self):
        """
        GIVEN: Config with enabled=False
        WHEN: Calling send_renewal_notification()
        THEN: Returns result with message about disabled
        """
        pass


class TestTanzuHelperNotificationServiceSuccessCards:
    """Test success card building and posting."""
    
    @pytest.mark.asyncio
    async def test_sends_success_card_to_tanzu_helper_webhook(self):
        """
        GIVEN: Trigger response with 2 successful PRs
        WHEN: Calling send_renewal_notification()
        THEN: Posts card to tanzu_helper_renew_notification.webhook_url
        """
        pass
    
    def test_build_success_card_includes_header(self):
        """
        GIVEN: List of successful PRs
        WHEN: Calling _build_success_card_body()
        THEN: Card contains header "Tanzu Renewal PRs Waiting for Merge"
        """
        pass
    
    def test_build_success_card_lists_all_prs(self):
        """
        GIVEN: List of 3 successful PRs
        WHEN: Calling _build_success_card_body()
        THEN: Card body contains 3 PR rows
        """
        pass
    
    def test_build_pr_row_uses_green_color(self):
        """
        GIVEN: Successful PR detail
        WHEN: Calling _build_pr_row()
        THEN: Row uses "Good" color (green)
        """
        pass
    
    def test_build_approvers_footer_shows_all_approvers(self):
        """
        GIVEN: Config with 3 approvers
        WHEN: Calling _build_approvers_footer()
        THEN: Footer contains all 3 approver names
        """
        pass
    
    def test_build_approvers_footer_plain_text_when_notify_owner_false(self):
        """
        GIVEN: Config with notify_owner=False
        WHEN: Calling _build_approvers_footer()
        THEN: Approvers shown as plain text (no @mention)
        """
        pass
    
    def test_build_approvers_footer_with_mention_when_notify_owner_true(self):
        """
        GIVEN: Config with notify_owner=True
        WHEN: Calling _build_approvers_footer()
        THEN: Approvers shown with <at> tags for @mention
        """
        pass


class TestTanzuHelperNotificationServiceFailureCards:
    """Test failure card building and posting."""
    
    @pytest.mark.asyncio
    async def test_sends_failure_card_to_default_webhook(self):
        """
        GIVEN: Trigger response with 1 failed renewal
        WHEN: Calling send_renewal_notification()
        THEN: Posts card to teams.default_webhook_url
        """
        pass
    
    def test_build_failure_card_uses_red_color(self):
        """
        GIVEN: Failed renewal detail
        WHEN: Calling _build_failure_row()
        THEN: Row uses "Attention" color (red)
        """
        pass
    
    def test_build_failure_card_includes_error_message(self):
        """
        GIVEN: Failed renewal with error_message
        WHEN: Calling _build_failure_row()
        THEN: Row includes the error message
        """
        pass
    
    def test_build_notifier_mention_creates_correct_entities(self):
        """
        GIVEN: Config with default_notifier
        WHEN: Calling _build_notifier_mention()
        THEN: Returns correct msteams.entities structure for @mention
        """
        pass


class TestTanzuHelperNotificationServiceIntegration:
    """Integration tests for full notification flow."""
    
    @pytest.mark.asyncio
    async def test_full_flow_with_both_success_and_failure(self):
        """
        GIVEN: Trigger response with 2 successes and 1 failure
        WHEN: Calling send_renewal_notification()
        THEN: Sends 1 success card and 1 failure card
        """
        pass
    
    @pytest.mark.asyncio
    async def test_handles_webhook_failure_gracefully(self):
        """
        GIVEN: TeamsBaseService.post_adaptive_card raises exception
        WHEN: Calling send_renewal_notification()
        THEN: Returns result with errors list populated
        """
        pass
    
    @pytest.mark.asyncio
    async def test_no_cards_sent_when_no_prs_and_no_failures(self):
        """
        GIVEN: Trigger response with all skipped (no PRs, no failures)
        WHEN: Calling send_renewal_notification()
        THEN: Returns result with 0 cards sent
        """
        pass
```

#### 4. API Endpoint Tests

```python
# File: qm_app/services/teams_service/tests/test_tanzu_notify_view.py

import pytest
from django.test import AsyncClient
from unittest.mock import patch, AsyncMock


class TestTanzuRenewalNotifyView:
    """Test POST /api/tanzu-renewal/notify endpoint."""
    
    @pytest.mark.asyncio
    async def test_valid_request_returns_success(self):
        """
        GIVEN: Valid TanzuNotifyRequest body
        WHEN: POST to /api/tanzu-renewal/notify
        THEN: Returns 200 with success result
        """
        pass
    
    @pytest.mark.asyncio
    async def test_invalid_request_returns_400(self):
        """
        GIVEN: Invalid request body (missing required fields)
        WHEN: POST to /api/tanzu-renewal/notify
        THEN: Returns 400 with validation error
        """
        pass
    
    @pytest.mark.asyncio
    async def test_dry_run_request_returns_skipped(self):
        """
        GIVEN: Request with trigger_response.dry_run=True
        WHEN: POST to /api/tanzu-renewal/notify
        THEN: Returns 200 with skipped_dry_run=True
        """
        pass
```

### Test Verification Methods

| Verification Type | Method |
|-------------------|--------|
| **Manual** | Use playground script with fake responses |
| **Automated** | pytest with mocked TeamsBaseService |
| **Integration** | Call real endpoint with dry_run=True first |
| **Visual** | Check Teams channel for card appearance |

---

## Playground Script

```python
# File: qm_app/services/teams_service/debug_playground_tanzu_notify.py
"""
Playground script for testing Tanzu Helper Renewal Notifications.

This script allows testing the notification service with customized
fake responses without triggering actual Tanzu renewals.

Usage:
    # Activate virtual environment
    source .venv/bin/activate
    
    # Run playground
    python -m qm_app.services.teams_service.debug_playground_tanzu_notify
    
    # Or with Django shell
    python manage.py shell
    >>> from qm_app.services.teams_service.debug_playground_tanzu_notify import run_test
    >>> await run_test()
"""

import asyncio
import logging
from datetime import datetime

# Setup Django (if running standalone)
import django
django.setup()

from qm_app.services.teams_service.tanzu_helper_renew_notification_service import (
    get_tanzu_helper_notification_service,
)
from qm_app.services.teams_service.models.tanzu_renewal_notification_model import (
    TanzuRenewalTriggerResponse,
    RenewalDetailItem,
    RenewalStatus,
)

logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)


# =============================================================================
# Fake Response Generators
# =============================================================================

def create_fake_success_response(pr_count: int = 2) -> TanzuRenewalTriggerResponse:
    """
    Create a fake trigger response with successful PRs.
    
    Args:
        pr_count: Number of successful PRs to include
    
    Returns:
        TanzuRenewalTriggerResponse with fake data and distinct PRs
    
    Note:
        Each PR has a unique environment name, cluster ID, and PR number
        to demonstrate the distinct PR feature clearly.
    """
    # Define distinctly different environment configurations
    environments = [
        {
            "name": "mci-u6btx-dev",
            "pr_number": 124,
            "expiry": "2026-04-08",
        },
        {
            "name": "mci-ac4b2-prod",
            "pr_number": 127,
            "expiry": "2026-04-15",
        },
        {
            "name": "mci-k9x3m-staging",
            "pr_number": 131,
            "expiry": "2026-04-22",
        },
        {
            "name": "mci-p7w2n-dev",
            "pr_number": 135,
            "expiry": "2026-05-01",
        },
    ]
    
    # Use only the requested number of environments
    selected = environments[:pr_count]
    
    details = [
        RenewalDetailItem(
            environment_name=env["name"],
            success=True,
            status=RenewalStatus.PR_CREATED,
            pr_url=f"https://github.com/mstr-kiai/tanzu-whitelist/pull/{env['pr_number']}",
            pr_number=env["pr_number"],
            new_expiry=env["expiry"],
            error_message=None,
            skipped=False,
            skip_reason=None,
        )
        for env in selected
    ]
    
    return TanzuRenewalTriggerResponse(
        success=True,
        triggered_at=datetime.now().isoformat(),
        environments_checked=len(selected),
        renewals_triggered=len(selected),
        dry_run=False,
        details=details,
    )


def create_fake_failure_response(failure_count: int = 1) -> TanzuRenewalTriggerResponse:
    """
    Create a fake trigger response with failures.
    
    Args:
        failure_count: Number of failures to include
    
    Returns:
        TanzuRenewalTriggerResponse with fake failure data
    """
    details = [
        RenewalDetailItem(
            environment_name=f"mci-fail{i}-dev",
            success=False,
            status=RenewalStatus.FAILED,
            pr_url=None,
            pr_number=None,
            new_expiry=None,
            error_message=f"Test error {i}: GitHub API rate limit exceeded",
            skipped=False,
            skip_reason=None,
        )
        for i in range(failure_count)
    ]
    
    return TanzuRenewalTriggerResponse(
        success=False,
        triggered_at=datetime.now().isoformat(),
        environments_checked=failure_count,
        renewals_triggered=0,
        dry_run=False,
        details=details,
    )


def create_fake_mixed_response(
    success_count: int = 2, 
    failure_count: int = 1
) -> TanzuRenewalTriggerResponse:
    """
    Create a fake trigger response with both successes and failures.
    
    Args:
        success_count: Number of successful PRs
        failure_count: Number of failures
    
    Returns:
        TanzuRenewalTriggerResponse with mixed data
    """
    success_details = [
        RenewalDetailItem(
            environment_name=f"mci-ok{i}-dev",
            success=True,
            status=RenewalStatus.PR_CREATED,
            pr_url=f"https://github.com/mstr-kiai/tanzu-whitelist/pull/{200 + i}",
            pr_number=200 + i,
            new_expiry="2026-04-08",
            error_message=None,
            skipped=False,
            skip_reason=None,
        )
        for i in range(success_count)
    ]
    
    failure_details = [
        RenewalDetailItem(
            environment_name=f"mci-err{i}-dev",
            success=False,
            status=RenewalStatus.FAILED,
            pr_url=None,
            pr_number=None,
            new_expiry=None,
            error_message=f"Test error: Connection timeout",
            skipped=False,
            skip_reason=None,
        )
        for i in range(failure_count)
    ]
    
    all_details = success_details + failure_details
    
    return TanzuRenewalTriggerResponse(
        success=failure_count == 0,
        triggered_at=datetime.now().isoformat(),
        environments_checked=len(all_details),
        renewals_triggered=success_count,
        dry_run=False,
        details=all_details,
    )


def create_dry_run_response() -> TanzuRenewalTriggerResponse:
    """
    Create a fake dry_run trigger response.
    
    Returns:
        TanzuRenewalTriggerResponse with dry_run=True
    """
    return TanzuRenewalTriggerResponse(
        success=True,
        triggered_at=datetime.now().isoformat(),
        environments_checked=2,
        renewals_triggered=0,
        dry_run=True,
        details=[
            RenewalDetailItem(
                environment_name="mci-dry1-dev",
                success=True,
                status=RenewalStatus.DRY_RUN,
                pr_url=None,
                pr_number=None,
                new_expiry="2026-04-08",
                error_message=None,
                skipped=True,
                skip_reason="Dry run mode",
            )
        ],
    )


def create_fake_duplicate_pr_response() -> TanzuRenewalTriggerResponse:
    """
    Create a fake trigger response with duplicate PRs (same PR URL for different environments).
    
    This simulates a scenario where multiple environments were renewed together
    in a single PR. The service should deduplicate and show only distinct PRs.
    
    Returns:
        TanzuRenewalTriggerResponse with 3 environments but only 2 distinct PRs
    """
    details = [
        # PR #124 covers env1 and env2 (duplicate)
        RenewalDetailItem(
            environment_name="mci-u6btx-dev",
            success=True,
            status=RenewalStatus.PR_CREATED,
            pr_url="https://github.com/mstr-kiai/tanzu-whitelist/pull/124",
            pr_number=124,
            new_expiry="2026-04-08",
            error_message=None,
            skipped=False,
            skip_reason=None,
        ),
        RenewalDetailItem(
            environment_name="mci-u6btx-staging",  # Same PR as above!
            success=True,
            status=RenewalStatus.PR_CREATED,
            pr_url="https://github.com/mstr-kiai/tanzu-whitelist/pull/124",  # Duplicate URL
            pr_number=124,
            new_expiry="2026-04-08",
            error_message=None,
            skipped=False,
            skip_reason=None,
        ),
        # PR #127 is unique
        RenewalDetailItem(
            environment_name="mci-ac4b2-prod",
            success=True,
            status=RenewalStatus.PR_CREATED,
            pr_url="https://github.com/mstr-kiai/tanzu-whitelist/pull/127",
            pr_number=127,
            new_expiry="2026-04-15",
            error_message=None,
            skipped=False,
            skip_reason=None,
        ),
    ]
    
    return TanzuRenewalTriggerResponse(
        success=True,
        triggered_at=datetime.now().isoformat(),
        environments_checked=3,
        renewals_triggered=3,
        dry_run=False,
        details=details,
    )


# =============================================================================
# Test Functions
# =============================================================================

async def test_success_notification():
    """Test sending success notification with 2 PRs."""
    logger.info("=" * 60)
    logger.info("Testing SUCCESS notification")
    logger.info("=" * 60)
    
    service = get_tanzu_helper_notification_service()
    response = create_fake_success_response(pr_count=2)
    
    result = await service.send_renewal_notification(response)
    
    logger.info(f"Result: {result}")
    return result


async def test_failure_notification():
    """Test sending failure notification."""
    logger.info("=" * 60)
    logger.info("Testing FAILURE notification")
    logger.info("=" * 60)
    
    service = get_tanzu_helper_notification_service()
    response = create_fake_failure_response(failure_count=1)
    
    result = await service.send_renewal_notification(response)
    
    logger.info(f"Result: {result}")
    return result


async def test_mixed_notification():
    """Test sending both success and failure notifications."""
    logger.info("=" * 60)
    logger.info("Testing MIXED notification (success + failure)")
    logger.info("=" * 60)
    
    service = get_tanzu_helper_notification_service()
    response = create_fake_mixed_response(success_count=2, failure_count=1)
    
    result = await service.send_renewal_notification(response)
    
    logger.info(f"Result: {result}")
    return result


async def test_dry_run_skip():
    """Test that dry_run skips notification."""
    logger.info("=" * 60)
    logger.info("Testing DRY RUN skip")
    logger.info("=" * 60)
    
    service = get_tanzu_helper_notification_service()
    response = create_dry_run_response()
    
    result = await service.send_renewal_notification(response)
    
    logger.info(f"Result: {result}")
    assert result.skipped_dry_run, "Should be skipped in dry_run mode"
    return result


async def test_force_send_in_dry_run():
    """Test force_send overrides dry_run."""
    logger.info("=" * 60)
    logger.info("Testing FORCE SEND in dry_run mode")
    logger.info("=" * 60)
    
    service = get_tanzu_helper_notification_service()
    response = create_dry_run_response()
    
    result = await service.send_renewal_notification(response, force_send=True)
    
    logger.info(f"Result: {result}")
    return result


async def test_duplicate_pr_deduplication():
    """
    Test that duplicate PRs are deduplicated in the notification.
    
    This simulates a scenario where multiple environments are renewed
    in a single PR. The adaptive card should show only distinct PRs.
    """
    logger.info("=" * 60)
    logger.info("Testing DUPLICATE PR DEDUPLICATION")
    logger.info("=" * 60)
    
    response = create_fake_duplicate_pr_response()
    
    # Test the model method directly
    all_prs = response.get_successful_prs()
    distinct_prs = response.get_distinct_prs()
    
    logger.info(f"Total environments with PR_CREATED: {len(all_prs)}")
    logger.info(f"Distinct PRs (by URL): {len(distinct_prs)}")
    
    for i, pr in enumerate(distinct_prs):
        logger.info(f"  PR {i+1}: #{pr.pr_number} - {pr.environment_name}")
    
    assert len(all_prs) == 3, f"Expected 3 total, got {len(all_prs)}"
    assert len(distinct_prs) == 2, f"Expected 2 distinct, got {len(distinct_prs)}"
    
    # Also test the full notification flow
    service = get_tanzu_helper_notification_service()
    result = await service.send_renewal_notification(response)
    
    logger.info(f"Result: {result}")
    assert result.prs_notified == 2, f"Should notify 2 distinct PRs, got {result.prs_notified}"
    
    return result


async def run_all_tests():
    """Run all playground tests."""
    logger.info("\n" + "=" * 60)
    logger.info(" TANZU NOTIFICATION PLAYGROUND")
    logger.info("=" * 60 + "\n")
    
    results = {}
    
    # Run tests
    results['dry_run_skip'] = await test_dry_run_skip()
    results['success'] = await test_success_notification()
    results['failure'] = await test_failure_notification()
    results['mixed'] = await test_mixed_notification()
    results['duplicate_dedup'] = await test_duplicate_pr_deduplication()
    
    # Summary
    logger.info("\n" + "=" * 60)
    logger.info(" TEST SUMMARY")
    logger.info("=" * 60)
    
    for name, result in results.items():
        status = "✅" if result.success or result.skipped_dry_run else "❌"
        logger.info(f"{status} {name}: {result.message}")
    
    return results


# =============================================================================
# Entry Point
# =============================================================================

if __name__ == "__main__":
    asyncio.run(run_all_tests())
```

---

## Changelog

| Date | Version | Author | Changes |
|------|---------|--------|---------|
| 2026-02-08 | 1.1 | Designer | Added full implementation code (tests remain as stubs); Added `get_distinct_prs()` method for PR deduplication by URL; Updated playground with distinct environment configurations and duplicate PR test |
| 2026-02-08 | 1.0 | TDD Architect | Initial design document |

---

## Appendix: File Structure

```
qm_app/
├── services/
│   └── teams_service/
│       ├── models/
│       │   ├── tanzu_renewal_notification_model.py   # Pydantic + dataclass models
│       │   └── tanzu_notification_config.py          # Config dataclass
│       ├── tanzu_helper_renew_notification_service.py  # Main service
│       ├── debug_playground_tanzu_notify.py          # Playground script
│       ├── docs/
│       │   └── TANZU_HELPER_RENEW_NOTIFICATION_TDD_PLAN.md  # This document
│       └── tests/
│           ├── test_tanzu_renewal_notification_model.py
│           ├── test_tanzu_notification_config.py
│           ├── test_tanzu_helper_notification_service.py
│           └── test_tanzu_notify_view.py
├── urls/
│   └── tanzu_renewal_urls.py  # Add notify endpoint
└── views/
    └── tanzu_renewal_views/
        └── __init__.py  # Add TanzuRenewalNotifyView
```
