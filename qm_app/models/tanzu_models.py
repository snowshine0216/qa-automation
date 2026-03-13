"""
Tanzu environment auto-renewal database models.
"""
import uuid
from django.db import models
from django.utils import timezone


class TanzuRegistrationStatus(models.TextChoices):
    """Status choices for Tanzu registrations."""
    ACTIVE = 'active', 'Active'
    INACTIVE = 'inactive', 'Inactive'
    PENDING_RENEWAL = 'pending_renewal', 'Pending Renewal'
    RENEWAL_FAILED = 'renewal_failed', 'Renewal Failed'


class TanzuRenewalStatus(models.TextChoices):
    """Status choices for renewal history."""
    PENDING = 'pending', 'Pending'
    PR_CREATED = 'pr_created', 'PR Created'
    PR_MERGED = 'pr_merged', 'PR Merged'
    PR_CLOSED = 'pr_closed', 'PR Closed'
    FAILED = 'failed', 'Failed'


class TanzuRegistration(models.Model):
    """
    Model to track Tanzu environment registrations for auto-renewal.

    Each registration represents a Tanzu environment that should be
    automatically renewed before its expiration date.
    """
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        help_text="Unique identifier for the registration"
    )
    environment_name = models.CharField(
        max_length=100,
        unique=True,
        db_index=True,
        help_text="Full environment name (e.g., mci-u6btx-dev)"
    )
    environment_id = models.CharField(
        max_length=20,
        help_text="Short environment ID (e.g., u6btx)"
    )
    owner_name = models.CharField(
        max_length=255,
        help_text="Environment owner name from whitelist JSON"
    )
    owner_email = models.EmailField(
        help_text="Environment owner email for notifications"
    )
    owner_team = models.CharField(
        max_length=255,
        blank=True,
        help_text="Team that owns this environment"
    )
    description = models.TextField(
        blank=True,
        help_text="Environment description from whitelist JSON"
    )
    current_expiry = models.DateField(
        help_text="Current expiration date from whitelist JSON"
    )
    status = models.CharField(
        max_length=20,
        choices=TanzuRegistrationStatus.choices,
        default=TanzuRegistrationStatus.ACTIVE,
        db_index=True,
        help_text="Current registration status"
    )
    registered_by_ip = models.GenericIPAddressField(
        null=True,
        blank=True,
        help_text="IP address of user who registered this environment"
    )
    registered_by_email = models.EmailField(
        null=True,
        blank=True,
        help_text="Email of user who registered this environment"
    )
    last_renewed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When the last renewal PR was created"
    )
    last_pr_url = models.URLField(
        max_length=500,
        null=True,
        blank=True,
        help_text="URL of the most recent renewal PR"
    )
    renewal_count = models.PositiveIntegerField(
        default=0,
        help_text="Total number of auto-renewals performed"
    )
    created_at = models.DateTimeField(
        default=timezone.now,
        help_text="When this registration was created"
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        help_text="When this registration was last updated"
    )

    class Meta:
        db_table = 'qm_app_tanzu_registration'
        verbose_name = 'Tanzu Registration'
        verbose_name_plural = 'Tanzu Registrations'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'current_expiry']),
            models.Index(fields=['owner_email']),
            models.Index(fields=['current_expiry']),
        ]

    def __str__(self):
        return f"{self.environment_name} ({self.status})"

    def mark_renewal_pending(self):
        """Mark registration as pending renewal."""
        self.status = TanzuRegistrationStatus.PENDING_RENEWAL
        self.save(update_fields=['status', 'updated_at'])

    def mark_renewed(self, pr_url: str, new_expiry):
        """Mark registration as successfully renewed."""
        self.status = TanzuRegistrationStatus.ACTIVE
        self.last_renewed_at = timezone.now()
        self.last_pr_url = pr_url
        self.current_expiry = new_expiry
        self.renewal_count += 1
        self.save(update_fields=[
            'status', 'last_renewed_at', 'last_pr_url',
            'current_expiry', 'renewal_count', 'updated_at'
        ])

    def mark_renewal_failed(self):
        """Mark registration as failed renewal."""
        self.status = TanzuRegistrationStatus.RENEWAL_FAILED
        self.save(update_fields=['status', 'updated_at'])

    def deactivate(self):
        """Deactivate this registration."""
        self.status = TanzuRegistrationStatus.INACTIVE
        self.save(update_fields=['status', 'updated_at'])


class TanzuRenewalHistory(models.Model):
    """
    Model to track renewal attempt history for audit purposes.
    """
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )
    registration = models.ForeignKey(
        TanzuRegistration,
        on_delete=models.CASCADE,
        related_name='renewal_history',
        help_text="Reference to the registration"
    )
    status = models.CharField(
        max_length=20,
        choices=TanzuRenewalStatus.choices,
        default=TanzuRenewalStatus.PENDING,
        help_text="Status of this renewal attempt"
    )
    previous_expiry = models.DateField(
        help_text="Expiration date before renewal"
    )
    new_expiry = models.DateField(
        null=True,
        blank=True,
        help_text="New expiration date after renewal"
    )
    pr_url = models.URLField(
        max_length=500,
        null=True,
        blank=True,
        help_text="URL of the created PR"
    )
    pr_number = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text="PR number in the target repository"
    )
    branch_name = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        help_text="Branch name created for this renewal"
    )
    error_message = models.TextField(
        null=True,
        blank=True,
        help_text="Error message if renewal failed"
    )
    triggered_by = models.CharField(
        max_length=50,
        default='scheduled',
        help_text="How this renewal was triggered (scheduled/manual/api)"
    )
    created_at = models.DateTimeField(
        default=timezone.now,
        help_text="When this renewal was attempted"
    )
    completed_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When this renewal completed"
    )

    class Meta:
        db_table = 'qm_app_tanzu_renewal_history'
        verbose_name = 'Tanzu Renewal History'
        verbose_name_plural = 'Tanzu Renewal Histories'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['registration', 'status']),
            models.Index(fields=['created_at']),
            models.Index(fields=['status']),
        ]

    def __str__(self):
        return f"Renewal {self.id} - {self.registration.environment_name} ({self.status})"

    def mark_completed(self, pr_url: str, pr_number: int, new_expiry):
        """Mark renewal as completed with PR details."""
        self.status = TanzuRenewalStatus.PR_CREATED
        self.pr_url = pr_url
        self.pr_number = pr_number
        self.new_expiry = new_expiry
        self.completed_at = timezone.now()
        self.save(update_fields=[
            'status', 'pr_url', 'pr_number', 'new_expiry', 'completed_at'
        ])

    def mark_failed(self, error_message: str):
        """Mark renewal as failed."""
        self.status = TanzuRenewalStatus.FAILED
        self.error_message = error_message
        self.completed_at = timezone.now()
        self.save(update_fields=['status', 'error_message', 'completed_at'])

    def mark_merged(self):
        """Mark renewal as merged."""
        self.status = TanzuRenewalStatus.PR_MERGED
        self.completed_at = timezone.now()
        self.save(update_fields=['status', 'completed_at'])

    def mark_closed(self):
        """Mark renewal as closed without merging."""
        self.status = TanzuRenewalStatus.PR_CLOSED
        self.completed_at = timezone.now()
        self.save(update_fields=['status', 'completed_at'])
