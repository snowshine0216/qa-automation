"""
Jira-related database models for job tracking and filter management.
"""
import uuid
from django.db import models
from django.utils import timezone


class JiraJobStatus(models.Model):
    """
    Model to track Jira test set copy job status and progress.
    """
    STATUS_CHOICES = [
        ('pending_confirmation', 'Pending Confirmation'),
        ('queued', 'Queued'),
        ('running', 'Running'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('partial_pass', 'Partial Pass'),
        ('cancelled', 'Cancelled'),
    ]

    job_id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
        help_text="Unique identifier for the job"
    )
    ip_address = models.GenericIPAddressField(
        help_text="IP address of the user who submitted the job"
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='queued',
        help_text="Current status of the job"
    )
    progress_percentage = models.IntegerField(
        default=0,
        help_text="Progress percentage (0-100)"
    )
    total_items_num = models.IntegerField(
        default=0,
        help_text="Total number of items to process, equals to the number of test sets that were found"
    )
    processed_items_num = models.IntegerField(
        default=0,
        help_text="Number of items completed, equals to the number of test sets that were created"
    )
    successful_items_num = models.IntegerField(
        default=0,
        help_text="Number of items that completed all stages successfully"
    )
    failed_items_num = models.IntegerField(
        default=0,
        help_text="Number of items that failed at any stage"
    )
    created_at = models.DateTimeField(
        default=timezone.now,
        help_text="When the job was created"
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        help_text="When the job was last updated"
    )
    total_items = models.JSONField(
        default=list,
        blank=True,
        help_text="Jira Keys that equals to the total items to process"
    )
    processed_items = models.JSONField(
        default=list,
        blank=True,
        help_text="Jira Keys that equals to the test sets that were created"
    )
    successful_items = models.JSONField(
        default=list,
        blank=True,
        help_text="Jira Keys that equals to the test sets that were created successfully (finished all stages)"
    )
    failed_items = models.JSONField(
        default=list,
        blank=True,
        help_text="Jira Keys that equals to the test sets that were created failed (failed at any stage)"
    )
    filter_criteria = models.JSONField(
        null=True,
        blank=True,
        help_text="Filter criteria used for the job"
    )
    sprint_mapping = models.JSONField(
        null=True,
        blank=True,
        help_text="Sprint mapping information with source sprint name and target sprint id"
    )
    target_release = models.JSONField(
        null=True,
        blank=True,
        help_text="Target release object with id and name"
    )
    original_items = models.JSONField(
        null=True,
        blank=True,
        help_text="Keys that were searched/found"
    )
    formatted_results = models.JSONField(
        null=True,
        blank=True,
        help_text="Final formatted results"
    )
    error_messages = models.JSONField(
        default=list,
        blank=True,
        help_text="List of overall error messages"
    )
    warning_messages = models.JSONField(
        default=list,
        blank=True,
        help_text="List of overall warning messages"
    )

    # Celery task tracking
    task_id = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        help_text="Celery task ID for progress tracking and cancellation"
    )

    class Meta:
        db_table = 'qm_app_jira_job_status'
        verbose_name = 'Jira Job Status'
        verbose_name_plural = 'Jira Job Statuses'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['ip_address', 'status']),
            models.Index(fields=['created_at']),
            models.Index(fields=['status']),
        ]

    def __str__(self):
        return f"Jira Job {self.job_id} - {self.status} ({self.progress_percentage}%)"

    def update_progress(self, processed_items_num):
        """Update progress and calculate percentage."""
        self.processed_items_num = processed_items_num
        if self.total_items_num > 0:
            self.progress_percentage = min(100, int((processed_items_num / self.total_items_num) * 100))
        else:
            self.progress_percentage = 0
        self.save(update_fields=['processed_items_num', 'progress_percentage', 'updated_at'])

    def update_item_counts(self, successful_items_num, failed_items_num):
        """Update successful and failed item counts."""
        self.successful_items_num = successful_items_num
        self.failed_items_num = failed_items_num
        self.save(update_fields=['successful_items_num', 'failed_items_num', 'updated_at'])

    def add_error_message(self, error_type, message, test_set_key=None, timestamp=None):
        """Add an error message to the job."""
        if timestamp is None:
            timestamp = timezone.now().isoformat()

        error_data = {
            'type': error_type,
            'message': message,
            'timestamp': timestamp,
            'test_set_key': test_set_key
        }

        if self.error_messages is None:
            self.error_messages = []

        self.error_messages.append(error_data)
        self.save(update_fields=['error_messages', 'updated_at'])

    def add_warning_message(self, warning_type, message, test_set_key=None, timestamp=None):
        """Add a warning message to the job."""
        if timestamp is None:
            timestamp = timezone.now().isoformat()

        warning_data = {
            'type': warning_type,
            'message': message,
            'timestamp': timestamp,
            'test_set_key': test_set_key
        }

        if self.warning_messages is None:
            self.warning_messages = []

        self.warning_messages.append(warning_data)
        self.save(update_fields=['warning_messages', 'updated_at'])


class JiraTestSetCreationStatus(models.Model):
    """
    Model to track individual test set creation status and stage-by-stage progress.
    """
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('success', 'Success'),
        ('failed', 'Failed'),
        ('skipped', 'Skipped'),
    ]

    OVERALL_STATUS_CHOICES = [
        ('success', 'Success'),
        ('failed', 'Failed'),
        ('partial_pass', 'Partial Pass'),
    ]

    id = models.AutoField(primary_key=True)
    job = models.ForeignKey(
        JiraJobStatus,
        on_delete=models.CASCADE,
        related_name='test_set_creations',
        help_text="Reference to the parent job"
    )
    test_set_key = models.CharField(
        max_length=50,
        help_text="Original test set key (e.g., BL-3154)"
    )
    new_test_set_key = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        help_text="Newly created test set key"
    )
    overall_status = models.CharField(
        max_length=20,
        choices=OVERALL_STATUS_CHOICES,
        help_text="Overall status of the test set creation"
    )
    progress_percentage = models.IntegerField(
        default=0,
        help_text="Progress percentage (0-100)"
    )

    # Stage tracking
    create_test_set_status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
        help_text="Status of test set creation stage"
    )
    create_test_set_error = models.TextField(
        null=True,
        blank=True,
        help_text="Error message if create_test_set failed"
    )

    update_story_points_status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
        help_text="Status of story points update stage"
    )
    update_story_points_error = models.TextField(
        null=True,
        blank=True,
        help_text="Error message if update_story_points failed"
    )

    create_sub_tasks_status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
        help_text="Status of sub tasks creation stage"
    )
    create_sub_tasks_error = models.TextField(
        null=True,
        blank=True,
        help_text="Error message if create_sub_tasks failed"
    )

    create_links_status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending',
        help_text="Status of links creation stage"
    )
    create_links_error = models.TextField(
        null=True,
        blank=True,
        help_text="Error message if create_links failed"
    )

    created_at = models.DateTimeField(
        default=timezone.now,
        help_text="When the test set creation was started"
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        help_text="When the test set creation was last updated"
    )
    error_messages = models.JSONField(
        default=list,
        blank=True,
        help_text="List of error messages for this test set"
    )
    warning_messages = models.JSONField(
        default=list,
        blank=True,
        help_text="List of warning messages for this test set"
    )

    class Meta:
        db_table = 'qm_app_jira_test_set_creation_status'
        verbose_name = 'Jira Test Set Creation Status'
        verbose_name_plural = 'Jira Test Set Creation Statuses'
        ordering = ['-created_at']
        unique_together = ['job', 'test_set_key']
        indexes = [
            models.Index(fields=['job', 'overall_status']),
            models.Index(fields=['test_set_key']),
            models.Index(fields=['overall_status']),
            models.Index(fields=['created_at']),
        ]

    def __str__(self):
        return f"Test Set {self.test_set_key} - {self.overall_status} ({self.progress_percentage}%)"

    def update_stage_status(self, stage, status, error_message=None):
        """Update a specific stage status and error message."""
        stage_field = f"{stage}_status"
        error_field = f"{stage}_error"

        if hasattr(self, stage_field):
            setattr(self, stage_field, status)
            if error_message and hasattr(self, error_field):
                setattr(self, error_field, error_message)

            self.save(update_fields=[stage_field, error_field, 'updated_at'])

    def calculate_overall_status(self):
        """Calculate overall status based on individual stage statuses."""
        stages = [
            self.create_test_set_status,
            self.update_story_points_status,
            self.create_sub_tasks_status,
            self.create_links_status
        ]

        # Filter out skipped stages for status calculation
        relevant_stages = [status for status in stages if status != 'skipped']

        if not relevant_stages:
            return 'success'  # All stages were skipped
        elif all(status == 'success' for status in relevant_stages):
            return 'success'
        elif any(status == 'failed' for status in relevant_stages):
            return 'failed'
        elif any(status == 'success' for status in relevant_stages):
            return 'partial_pass'
        else:
            return 'pending'

    def calculate_progress_percentage(self):
        """Calculate progress percentage based on completed stages."""
        stages = [
            self.create_test_set_status,
            self.update_story_points_status,
            self.create_sub_tasks_status,
            self.create_links_status
        ]

        completed_stages = sum(1 for status in stages if status in ['success', 'failed', 'skipped'])
        return int((completed_stages / len(stages)) * 100)

    def update_overall_status(self):
        """Update overall status and progress percentage."""
        self.overall_status = self.calculate_overall_status()
        self.progress_percentage = self.calculate_progress_percentage()
        self.save(update_fields=['overall_status', 'progress_percentage', 'updated_at'])

    def add_error_message(self, error_type, message, stage=None, timestamp=None):
        """Add an error message to the test set creation."""
        if timestamp is None:
            timestamp = timezone.now().isoformat()

        error_data = {
            'type': error_type,
            'message': message,
            'timestamp': timestamp,
            'stage': stage
        }

        if self.error_messages is None:
            self.error_messages = []

        self.error_messages.append(error_data)
        self.save(update_fields=['error_messages', 'updated_at'])

    def add_warning_message(self, warning_type, message, stage=None, timestamp=None):
        """Add a warning message to the test set creation."""
        if timestamp is None:
            timestamp = timezone.now().isoformat()

        warning_data = {
            'type': warning_type,
            'message': message,
            'timestamp': timestamp,
            'stage': stage
        }

        if self.warning_messages is None:
            self.warning_messages = []

        self.warning_messages.append(warning_data)
        self.save(update_fields=['warning_messages', 'updated_at'])


class JiraFilterCriteria(models.Model):
    """
    Model to store saved filter criteria for reuse.
    """
    ip_address = models.GenericIPAddressField(
        help_text="IP address of the user who saved the filter"
    )
    saved_name = models.CharField(
        max_length=255,
        help_text="User-defined name for the filter"
    )
    filter_criteria = models.JSONField(
        help_text="Saved filter criteria"
    )
    created_at = models.DateTimeField(
        default=timezone.now,
        help_text="When the filter was created"
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        help_text="When the filter was last updated"
    )
    usage_count = models.IntegerField(
        default=1,
        help_text="Number of times this filter has been used"
    )
    is_favorite = models.BooleanField(
        default=False,
        help_text="Whether this filter is marked as favorite"
    )

    class Meta:
        db_table = 'qm_app_jira_filter_criteria'
        verbose_name = 'Jira Filter Criteria'
        verbose_name_plural = 'Jira Filter Criteria'
        ordering = ['-usage_count', '-updated_at']
        unique_together = ['ip_address', 'saved_name']
        indexes = [
            models.Index(fields=['ip_address']),
            models.Index(fields=['is_favorite']),
            models.Index(fields=['usage_count']),
        ]

    def __str__(self):
        return f"{self.saved_name} ({self.ip_address})"

    def increment_usage(self):
        """Increment the usage count and update timestamp."""
        self.usage_count += 1
        self.save(update_fields=['usage_count', 'updated_at'])

    def toggle_favorite(self):
        """Toggle the favorite status."""
        self.is_favorite = not self.is_favorite
        self.save(update_fields=['is_favorite', 'updated_at'])
