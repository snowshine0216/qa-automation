# File: qm_app/services/teams_service/models/tanzu_renewal_notification_model.py
"""
Pydantic models for Tanzu Renewal Notification API.

Uses Pydantic for API-facing models as per project convention:
"Always use Pydantic for anything that touches an LLM or an API"
"""

from pydantic import BaseModel, Field
from typing import List, Optional
from enum import Enum
from dataclasses import dataclass, field


# =============================================================================
# Enums
# =============================================================================


class RenewalStatus(str, Enum):
    """Status of a renewal attempt."""
    PR_CREATED = "pr_created"
    FAILED = "failed"
    DRY_RUN = "dry_run"
    SKIPPED = "skipped"


# =============================================================================
# Pydantic Models (API-facing)
# =============================================================================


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


# =============================================================================
# Result Dataclass (Internal)
# =============================================================================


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
