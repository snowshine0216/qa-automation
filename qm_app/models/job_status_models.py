# models.py
from django.db import models
from django.utils import timezone


class AsyncJob(models.Model):
    JOB_STATUS = (
        ('PENDING', 'Pending'),
        ('STARTED', 'Started'),
        ('SUCCESS', 'Success'),
        ('FAILURE', 'Failure'),
    )
    id = models.AutoField(primary_key=True)
    job_id = models.CharField(max_length=255, unique=True)
    status = models.CharField(max_length=20, choices=JOB_STATUS, default='PENDING')
    total_cnt = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_cnt = models.IntegerField(default=0)
    updated_cnt = models.IntegerField(default=0)
    failed_cnt = models.IntegerField(default=0)
    failed_items = models.JSONField(default=list)
    error = models.JSONField(default=list)

    class Meta:
        db_table = 'qm_app_async_job'
        verbose_name = 'Async Job'
        verbose_name_plural = 'Async Jobs'

    def __str__(self):
        return f"{self.job_id} - {self.status}"

    def save(self, *args, **kwargs):
        self.updated_at = timezone.now()
        super().save(*args, **kwargs)

    def update_status(self, new_status, error_message=None, auto_increment=True):
        """Update job status and optionally increment appropriate counters

        Args:
            new_status: New status to set
            error_message: Error message for failed status
            auto_increment: Whether to auto-increment updated_cnt on status change
        """
        if auto_increment and not error_message and self.status != new_status:
            self.updated_cnt += 1

        if new_status == 'FAILURE':
            if auto_increment:
                self.failed_cnt += 1
            # Only add error message if none exists and a new one is provided
            if error_message and len(self.error or []) == 0:
                if isinstance(error_message, str):
                    self.error = [error_message]
                elif isinstance(error_message, list):
                    self.error = error_message
                else:
                    self.error = [str(error_message)]

        self.status = new_status
        self.save()

    def mark_started(self, auto_increment=True):
        """Mark job as started"""
        self.update_status('STARTED', auto_increment=auto_increment)

    def mark_success(self, auto_increment=True):
        """Mark job as completed successfully"""
        self.update_status('SUCCESS', auto_increment=auto_increment)

    def mark_failure(self, error_message=None, auto_increment=True):
        """Mark job as failed with optional error message"""
        self.update_status('FAILURE', error_message, auto_increment=auto_increment)

    @classmethod
    def get_jobs_by_status(cls, status):
        """Get all jobs with a specific status"""
        return cls.objects.filter(status=status)

    @classmethod
    def get_pending_jobs(cls):
        """Get all pending jobs"""
        return cls.get_jobs_by_status('PENDING')

    @classmethod
    def get_running_jobs(cls):
        """Get all started/running jobs"""
        return cls.get_jobs_by_status('STARTED')

    def is_completed(self):
        """Check if job is completed (success or failure)"""
        return self.status in ['SUCCESS', 'FAILURE']

    def is_running(self):
        """Check if job is currently running"""
        return self.status == 'STARTED'

    def is_pending(self):
        """Check if job is still pending"""
        return self.status == 'PENDING'

    def update_progress(self, created=0, updated=0, errors=0):
        """Update multiple statistics at once"""
        self.created_cnt += created
        self.updated_cnt += updated
        self.failed_cnt += errors
        self.save()

    def add_error(self, error_message):
        """Add an error message and increment error count"""
        from datetime import datetime
        error_with_timestamp = f"{datetime.now().isoformat()}: {error_message}"

        # Ensure error field is a list
        current_errors = self.error or []
        if not isinstance(current_errors, list):
            current_errors = []

        # Add new error and keep only the last 5 error messages to avoid field size issues
        current_errors.append(error_with_timestamp)
        self.error = current_errors[-5:]

        self.failed_cnt += 1
        self.save()
