"""
ABA ETL Metadata Models

Django ORM models for managing incremental ETL processing metadata.
These models track processing state, statistics, and logs for the ABA analysis pipeline.

"""

from django.db import models
from django.utils import timezone
from qm_app.utils.timezone_utils import make_aware_if_naive


class ABAETLMetadata(models.Model):
    """
    ABA ETL Incremental Processing Metadata Management
    Used to track processing progress, status, and history
    """

    # Basic Identifiers
    id = models.AutoField(primary_key=True)
    table_name = models.CharField(
        db_column='table_name',
        max_length=100,
        help_text='Target table name'
    )
    process_type = models.CharField(
        db_column='process_type',
        max_length=50,
        choices=[
            ('full_rebuild', 'Full Rebuild'),
            ('incremental', 'Incremental Update'),
            ('delta_merge', 'Delta Merge'),
            ('partition_update', 'Partition Update')
        ],
        help_text='Processing type'
    )

    # Timestamp Tracking
    last_processed_timestamp = models.DateTimeField(
        db_column='last_processed_timestamp',
        null=True,
        blank=True,
        help_text='Timestamp of the last processing'
    )
    last_processed_build_number = models.CharField(
        db_column='last_processed_build_number',
        max_length=50,
        null=True,
        blank=True,
        help_text='Build version number of the last processing'
    )

    # Processing Status
    processing_status = models.CharField(
        db_column='processing_status',
        max_length=20,
        choices=[
            ('idle', 'Idle'),
            ('running', 'Running'),
            ('completed', 'Completed'),
            ('failed', 'Failed'),
            ('cancelled', 'Cancelled')
        ],
        default='idle',
        help_text='Processing status'
    )

    # Statistics
    records_processed = models.BigIntegerField(
        db_column='records_processed',
        default=0,
        help_text='Number of records processed'
    )
    records_inserted = models.BigIntegerField(
        db_column='records_inserted',
        default=0,
        help_text='Number of records inserted'
    )
    records_updated = models.BigIntegerField(
        db_column='records_updated',
        default=0,
        help_text='Number of records updated'
    )
    records_deleted = models.BigIntegerField(
        db_column='records_deleted',
        default=0,
        help_text='Number of records deleted'
    )

    # Performance Statistics
    processing_duration_seconds = models.IntegerField(
        db_column='processing_duration_seconds',
        null=True,
        blank=True,
        help_text='Processing duration (seconds)'
    )

    # Error Information
    error_message = models.TextField(
        db_column='error_message',
        null=True,
        blank=True,
        help_text='Error details'
    )
    error_count = models.IntegerField(
        db_column='error_count',
        default=0,
        help_text='Number of errors'
    )

    # Configuration Information
    config_snapshot = models.JSONField(
        db_column='config_snapshot',
        null=True,
        blank=True,
        help_text='Configuration snapshot during processing'
    )

    # Version Control
    data_version = models.CharField(
        db_column='data_version',
        max_length=50,
        null=True,
        blank=True,
        help_text='Data version identifier'
    )

    # Timestamps
    created_at = models.DateTimeField(
        db_column='created_at',
        auto_now_add=True,
        help_text='Creation time'
    )
    updated_at = models.DateTimeField(
        db_column='updated_at',
        auto_now=True,
        help_text='Update time'
    )

    def save(self, *args, **kwargs):
        """
        Override the save method to ensure timezone handling for time fields
        """
        if self.last_processed_timestamp:
            self.last_processed_timestamp = make_aware_if_naive(
                self.last_processed_timestamp)
        if self.created_at:
            self.created_at = make_aware_if_naive(self.created_at)
        if self.updated_at:
            self.updated_at = make_aware_if_naive(self.updated_at)

        super().save(*args, **kwargs)

    @property
    def is_running(self):
        """Check if it is running"""
        return self.processing_status == 'running'

    @property
    def is_completed(self):
        """Check if it is completed"""
        return self.processing_status == 'completed'

    @property
    def is_failed(self):
        """Check if it has failed"""
        return self.processing_status == 'failed'

    @property
    def processing_duration_formatted(self):
        """Formatted processing duration"""
        if not self.processing_duration_seconds:
            return 'N/A'

        hours, remainder = divmod(self.processing_duration_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)

        if hours > 0:
            return f"{hours}h {minutes}m {seconds}s"
        elif minutes > 0:
            return f"{minutes}m {seconds}s"
        else:
            return f"{seconds}s"

    @classmethod
    def get_latest_by_table(cls, table_name: str):
        """Get the latest metadata record for the specified table"""
        try:
            return cls.objects.filter(table_name=table_name).latest('created_at')
        except cls.DoesNotExist:
            return None

    @classmethod
    def get_active_processing(cls):
        """Get all active processing tasks"""
        return cls.objects.filter(processing_status='running')

    def mark_as_started(self):
        """Mark as started"""
        self.processing_status = 'running'
        self.error_message = None
        self.save(update_fields=['processing_status',
                  'error_message', 'updated_at'])

    def mark_as_completed(self, **kwargs):
        """Mark as completed"""
        self.processing_status = 'completed'
        self.last_processed_timestamp = timezone.now()

        for field, value in kwargs.items():
            if hasattr(self, field):
                setattr(self, field, value)

        if self.created_at:
            duration = (timezone.now() - self.created_at).total_seconds()
            self.processing_duration_seconds = int(duration)

        self.save()

    def mark_as_failed(self, error_message: str):
        """Mark as failed"""
        self.processing_status = 'failed'
        self.error_message = error_message
        self.error_count = (self.error_count or 0) + 1
        self.save(update_fields=['processing_status',
                  'error_message', 'error_count', 'updated_at'])

    class Meta:
        db_table = 'qm_app_aba_etl_metadata'
        indexes = [
            models.Index(fields=['table_name'], name='idx_etl_meta_table'),
            models.Index(fields=['processing_status'],
                         name='idx_etl_meta_status'),
            models.Index(fields=['last_processed_timestamp'],
                         name='idx_etl_meta_timestamp'),
            models.Index(fields=['last_processed_build_number'],
                         name='idx_etl_meta_build'),
            models.Index(
                fields=['table_name', 'processing_status'], name='idx_etl_meta_compound'),
            models.Index(fields=['created_at'], name='idx_etl_meta_created'),
        ]
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.table_name} - {self.processing_status} ({self.updated_at})"


class ABAETLProcessingLog(models.Model):
    """
    Detailed ABA ETL Processing Logs
    Used for auditing and troubleshooting
    """

    id = models.AutoField(primary_key=True)
    metadata = models.ForeignKey(
        ABAETLMetadata,
        on_delete=models.CASCADE,
        db_column='metadata_id',
        related_name='processing_logs',
        help_text='Associated metadata record'
    )

    log_level = models.CharField(
        db_column='log_level',
        max_length=10,
        choices=[
            ('DEBUG', 'Debug'),
            ('INFO', 'Info'),
            ('WARNING', 'Warning'),
            ('ERROR', 'Error'),
            ('CRITICAL', 'Critical')
        ],
        help_text='Log level'
    )

    log_message = models.TextField(
        db_column='log_message',
        help_text='Log message'
    )

    step_name = models.CharField(
        db_column='step_name',
        max_length=100,
        null=True,
        blank=True,
        help_text='Processing step name'
    )

    build_number = models.CharField(
        db_column='build_number',
        max_length=50,
        null=True,
        blank=True,
        help_text='Related build version number'
    )

    records_affected = models.BigIntegerField(
        db_column='records_affected',
        null=True,
        blank=True,
        help_text='Number of records affected'
    )

    execution_time_ms = models.BigIntegerField(
        db_column='execution_time_ms',
        null=True,
        blank=True,
        help_text='Execution time (milliseconds)'
    )

    additional_data = models.JSONField(
        db_column='additional_data',
        null=True,
        blank=True,
        help_text='Additional structured data'
    )

    created_at = models.DateTimeField(
        db_column='created_at',
        auto_now_add=True,
        help_text='Creation time'
    )

    def save(self, *args, **kwargs):
        if self.created_at:
            self.created_at = make_aware_if_naive(self.created_at)
        super().save(*args, **kwargs)

    @classmethod
    def log_info(cls, metadata, message, step_name=None, **kwargs):
        """Log INFO level message"""
        return cls.objects.create(
            metadata=metadata,
            log_level='INFO',
            log_message=message,
            step_name=step_name,
            **kwargs
        )

    @classmethod
    def log_error(cls, metadata, message, step_name=None, **kwargs):
        """Log ERROR level message"""
        return cls.objects.create(
            metadata=metadata,
            log_level='ERROR',
            log_message=message,
            step_name=step_name,
            **kwargs
        )

    @classmethod
    def log_warning(cls, metadata, message, step_name=None, **kwargs):
        """Log WARNING level message"""
        return cls.objects.create(
            metadata=metadata,
            log_level='WARNING',
            log_message=message,
            step_name=step_name,
            **kwargs
        )

    @property
    def execution_time_formatted(self):
        """Formatted execution time"""
        if not self.execution_time_ms:
            return 'N/A'

        if self.execution_time_ms < 1000:
            return f"{self.execution_time_ms}ms"
        else:
            seconds = self.execution_time_ms / 1000
            if seconds < 60:
                return f"{seconds:.2f}s"
            else:
                minutes = seconds / 60
                return f"{minutes:.2f}m"

    class Meta:
        db_table = 'qm_app_aba_etl_processing_log'
        indexes = [
            models.Index(fields=['metadata'], name='idx_etl_log_metadata'),
            models.Index(fields=['log_level'], name='idx_etl_log_level'),
            models.Index(fields=['created_at'], name='idx_etl_log_time'),
            models.Index(fields=['step_name'], name='idx_etl_log_step'),
            models.Index(fields=['build_number'], name='idx_etl_log_build'),
            models.Index(fields=['metadata', 'log_level'],
                         name='idx_etl_log_compound'),
        ]
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.log_level} - {self.step_name} ({self.created_at})"


class ABAETLCacheStats(models.Model):
    """
    ABA ETL Cache Statistics
    Used to monitor cache performance and hit rate
    """

    id = models.AutoField(primary_key=True)
    cache_key_prefix = models.CharField(
        db_column='cache_key_prefix',
        max_length=100,
        help_text='Cache key prefix'
    )

    # Statistics
    cache_hits = models.BigIntegerField(
        db_column='cache_hits',
        default=0,
        help_text='Number of cache hits'
    )
    cache_misses = models.BigIntegerField(
        db_column='cache_misses',
        default=0,
        help_text='Number of cache misses'
    )
    cache_sets = models.BigIntegerField(
        db_column='cache_sets',
        default=0,
        help_text='Number of cache sets'
    )
    cache_deletes = models.BigIntegerField(
        db_column='cache_deletes',
        default=0,
        help_text='Number of cache deletes'
    )

    # Performance Statistics
    avg_query_time_ms = models.FloatField(
        db_column='avg_query_time_ms',
        null=True,
        blank=True,
        help_text='Average query time (milliseconds)'
    )
    total_memory_usage_mb = models.FloatField(
        db_column='total_memory_usage_mb',
        null=True,
        blank=True,
        help_text='Total memory usage (MB)'
    )

    # Timestamps
    stats_date = models.DateField(
        db_column='stats_date',
        help_text='Statistics date'
    )
    created_at = models.DateTimeField(
        db_column='created_at',
        auto_now_add=True,
        help_text='Creation time'
    )
    updated_at = models.DateTimeField(
        db_column='updated_at',
        auto_now=True,
        help_text='Update time'
    )

    @property
    def cache_hit_rate(self):
        """Cache hit rate"""
        total_requests = self.cache_hits + self.cache_misses
        if total_requests == 0:
            return 0.0
        return self.cache_hits / total_requests

    @property
    def cache_hit_rate_percentage(self):
        """Cache hit rate percentage"""
        return f"{self.cache_hit_rate * 100:.2f}%"

    def save(self, *args, **kwargs):
        if self.created_at:
            self.created_at = make_aware_if_naive(self.created_at)
        if self.updated_at:
            self.updated_at = make_aware_if_naive(self.updated_at)
        super().save(*args, **kwargs)

    class Meta:
        db_table = 'qm_app_aba_etl_cache_stats'
        indexes = [
            models.Index(fields=['cache_key_prefix'],
                         name='idx_cache_stats_prefix'),
            models.Index(fields=['stats_date'], name='idx_cache_stats_date'),
            models.Index(fields=['cache_key_prefix', 'stats_date'],
                         name='idx_cache_stats_compound'),
        ]
        unique_together = [['cache_key_prefix', 'stats_date']]
        ordering = ['-stats_date']

    def __str__(self):
        return f"{self.cache_key_prefix} - {self.stats_date} (Hit Rate: {self.cache_hit_rate_percentage})"
