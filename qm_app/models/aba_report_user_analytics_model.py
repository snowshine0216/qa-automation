"""
ABA Report User Analytics Models

Django ORM models for tracking user behavior and interactions with ABA test reports.
These models collect anonymous usage data to understand how users interact with reports.
"""

from django.db import models


class ABAReportUserAnalytics(models.Model):
    """ABA Report User Behavior Analytics Data"""

    # Basic information
    id = models.AutoField(primary_key=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True, help_text="User IP address")
    user_agent = models.TextField(blank=True, null=True, help_text="User browser information")

    # Report information
    report_path = models.CharField(max_length=500, help_text="Report file path")
    build_number = models.CharField(max_length=50, help_text="Build number")
    level_name = models.CharField(max_length=50, help_text="Test level name")

    # Action type
    action_type = models.CharField(
        max_length=50,
        choices=[
            ('page_view', 'Page View'),
            ('page_exit', 'Page Exit'),
            ('link_click', 'Link Click'),
            ('filter_apply', 'Apply Filter'),
            ('filter_clear', 'Clear Filter'),
            ('section_toggle', 'Toggle Section'),
            ('modal_open', 'Open Modal'),
            ('modal_close', 'Close Modal'),
            ('scroll', 'Scroll'),
        ],
        help_text="Type of user action"
    )

    # Action details
    action_details = models.JSONField(
        default=dict,
        help_text="Detailed information about the action, such as clicked links, filter conditions, etc."
    )

    # Time information
    timestamp = models.DateTimeField(auto_now_add=True, help_text="When the action occurred")
    duration = models.FloatField(
        null=True,
        blank=True,
        help_text="Duration of action in seconds (for page_exit actions)"
    )

    # Page state
    page_state = models.JSONField(
        default=dict,
        help_text="Current page state information, such as active filters, expanded sections, etc."
    )

    class Meta:
        db_table = 'qm_aba_report_user_analytics'
        verbose_name = 'ABA Report User Analytics'
        verbose_name_plural = 'ABA Report User Analytics'
        indexes = [
            models.Index(fields=['timestamp'], name='idx_analytics_timestamp'),
            models.Index(fields=['build_number', 'level_name'], name='idx_analytics_build_level'),
            models.Index(fields=['action_type', 'timestamp'], name='idx_analytics_action_time'),
            models.Index(fields=['ip_address'], name='idx_analytics_ip'),
        ]
        ordering = ['-timestamp']

    def __str__(self):
        return f"{self.ip_address or 'Anonymous'} - {self.action_type} - {self.timestamp.strftime('%Y-%m-%d %H:%M:%S')}"

    @property
    def is_page_view(self):
        """Check if this is a page view action"""
        return self.action_type == 'page_view'

    @property
    def is_page_exit(self):
        """Check if this is a page exit action"""
        return self.action_type == 'page_exit'

    @property
    def is_interaction(self):
        """Check if this is an interaction action (clicks, filters, etc.)"""
        return self.action_type in ['link_click', 'filter_apply', 'filter_clear', 'section_toggle', 'modal_open']

    def get_action_display_name(self):
        """Get human-readable action name"""
        return dict(self._meta.get_field('action_type').choices).get(self.action_type, self.action_type)

    def get_report_identifier(self):
        """Get a unique identifier for the report"""
        return f"{self.build_number}_{self.level_name}"

    def get_duration_display(self):
        """Get formatted duration display"""
        if self.duration is None:
            return "N/A"

        if self.duration < 60:
            return f"{self.duration:.1f}s"
        elif self.duration < 3600:
            minutes = int(self.duration // 60)
            seconds = int(self.duration % 60)
            return f"{minutes}m {seconds}s"
        else:
            hours = int(self.duration // 3600)
            minutes = int((self.duration % 3600) // 60)
            return f"{hours}h {minutes}m"
