from django.db import models


class TeamOwner(models.Model):
    """
    Team owner configuration for auto-assignment.
    Maps QA team members to their responsibilities.
    """
    # Personal info
    name = models.CharField(max_length=100, unique=True, db_index=True)
    email = models.EmailField()

    # Team info
    team_po = models.CharField(max_length=100, help_text="Team or PO name")

    # Responsibilities (stored as JSON array)
    features = models.JSONField(
        default=list,
        help_text="List of features/components this owner is responsible for"
    )

    # Status
    is_active = models.BooleanField(default=True)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'qm_app_team_owners'
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.email})"


class CustomerDefectJobStatus(models.Model):
    """
    Tracks customer defect processing job status.
    """
    job_id = models.CharField(max_length=100, unique=True, db_index=True)
    status = models.CharField(
        max_length=50,
        choices=[
            ('pending', 'Pending'),
            ('running', 'Running'),
            ('completed', 'Completed'),
            ('failed', 'Failed'),
        ],
        default='pending'
    )
    category = models.CharField(max_length=100, blank=True, null=True, help_text="Category being processed")
    total_defects = models.IntegerField(default=0)
    processed_defects = models.IntegerField(default=0)
    error_message = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'qm_app_customer_defect_job_status'
        ordering = ['-created_at']

    def __str__(self):
        return f"Job {self.job_id} - {self.status}"


class CustomerDefectDetails(models.Model):
    """
    Stores detailed information about customer defects.
    """
    job_id = models.CharField(max_length=100, db_index=True)
    category = models.CharField(max_length=100, db_index=True)

    # Jira issue fields
    key = models.CharField(max_length=50, db_index=True, help_text="Jira issue key")
    defect_id = models.CharField(max_length=50, help_text="Defect ID")
    summary = models.TextField()
    description = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=100)
    priority = models.CharField(max_length=50, blank=True, null=True)
    assignee = models.CharField(max_length=255, blank=True, null=True)
    reporter = models.CharField(max_length=255, blank=True, null=True)
    defect_created = models.DateTimeField(blank=True, null=True)
    defect_updated = models.DateTimeField(blank=True, null=True)
    issuetype = models.CharField(max_length=50)
    project = models.CharField(max_length=100)

    # JSON fields
    labels = models.JSONField(default=list)
    components = models.JSONField(default=list)
    fix_versions = models.JSONField(default=list)
    comments = models.JSONField(default=list)

    # Additional fields
    resolution = models.CharField(max_length=100, blank=True, null=True)
    url = models.URLField(max_length=500)

    # Owner assignment fields
    proposed_owner = models.CharField(max_length=255, blank=True, null=True)
    new_proposed_owner = models.CharField(max_length=255, blank=True, null=True)
    reason = models.TextField(blank=True, null=True, help_text="LLM-generated assignment reason")
    confidence = models.FloatField(blank=True, null=True, help_text="Assignment confidence score")

    # Custom fields storage (extensible for future fields)
    custom_fields = models.JSONField(
        default=dict,
        blank=True,
        help_text="Custom field data including affected_customers, etc."
    )

    # Tracking fields
    cached_at = models.DateTimeField(blank=True, null=True)
    fetch_timestamp = models.DateTimeField(auto_now_add=True)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'qm_app_customer_defect_details'
        ordering = ['-defect_updated']
        indexes = [
            models.Index(fields=['job_id', 'category']),
            models.Index(fields=['key']),
            models.Index(fields=['defect_updated']),
        ]

    def __str__(self):
        return f"{self.key} - {self.summary[:50]}"

    @property
    def affected_customers_text(self) -> str:
        """
        Get the plain text content of the affected_customers field.

        Returns:
            Plain text string or empty string if not available
        """
        if not self.custom_fields:
            return ""

        affected_customers = self.custom_fields.get('affected_customers', {})
        if isinstance(affected_customers, dict):
            return affected_customers.get('text', '')
        return ""
