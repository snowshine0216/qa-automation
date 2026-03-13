from django.db import models

# Create your models here.


class JenkinsServer(models.Model):
    """Model for storing Jenkins server information"""
    SERVER_TYPES = (
        ('web', 'Web'),
        ('web_local', 'Web Local'),
        ('web_hq', 'Web HQ'),
        ('web_from_hq', 'Web From HQ'),
        ('ios', 'iOS'),
        ('android', 'Android')
    )
    server_type = models.CharField(
        max_length=15, choices=SERVER_TYPES, unique=True)
    url = models.URLField()
    username = models.CharField(max_length=100)
    password = models.CharField(max_length=100)
    cron_schedule = models.CharField(
        max_length=50,
        default="0 1 * * 3",  # Every Wednesday at 1 AM by default
        help_text="Cron expression defining when to fetch data from Jenkins (default: every Wednesday at 1 AM)"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.get_server_type_display()} - {self.url}"


class JenkinsJob(models.Model):
    """Model for storing Jenkins job information"""
    server = models.ForeignKey(
        JenkinsServer, on_delete=models.CASCADE, related_name='jobs')
    job_name = models.CharField(max_length=255)
    job_url = models.URLField()
    job_owner = models.CharField(max_length=100, blank=True, null=True)
    view = models.CharField(max_length=100, blank=True,
                            null=True, help_text="Jenkins view this job belongs to")
    testenv_info = models.TextField(
        blank=True, null=True, help_text="Test environment information extracted from job configuration")
    is_active = models.BooleanField(default=True)
    total_builds = models.IntegerField(default=0)
    total_passed = models.IntegerField(default=0)
    total_failed = models.IntegerField(default=0)
    pass_ratio = models.FloatField(default=0.0)
    last_build_time = models.DateTimeField(null=True, blank=True)
    last_build_result = models.CharField(max_length=20, default='UNKNOWN')
    last_build_duration = models.IntegerField(
        default=0, help_text="Duration of the last build in milliseconds")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('server', 'job_name')

    def calculate_pass_ratio(self):
        if self.total_builds > 0:
            self.pass_ratio = (self.total_passed / self.total_builds) * 100
        else:
            self.pass_ratio = 0.0
        return self.pass_ratio  # Return the calculated ratio but don't save automatically

    def calculate_and_save_pass_ratio(self):
        """Calculate pass ratio and save the model instance"""
        self.calculate_pass_ratio()
        self.save(update_fields=['pass_ratio'])
        return self.pass_ratio

    def __str__(self):
        return f"{self.job_name} ({self.server.get_server_type_display()})"


class BuildResult(models.Model):
    """Model for storing individual build results"""
    job = models.ForeignKey(
        JenkinsJob, on_delete=models.CASCADE, related_name='builds')
    build_number = models.IntegerField()
    build_url = models.URLField()
    result = models.CharField(max_length=20)
    timestamp = models.DateTimeField()
    duration = models.IntegerField(default=0)  # duration in milliseconds
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('job', 'build_number')

    def __str__(self):
        return f"{self.job.job_name} #{self.build_number} - {self.result}"


class JenkinsViewsSettings(models.Model):
    """Model for storing Jenkins view settings"""
    SERVER_TYPES = (
        ('web', 'Web'),
        ('web_local', 'Web Local'),
        ('web_hq', 'Web HQ'),
        ('web_from_hq', 'Web From HQ'),
        ('ios', 'iOS'),
        ('android', 'Android')
    )
    server_type = models.CharField(
        max_length=15, choices=SERVER_TYPES, unique=True)
    included_views = models.TextField(
        blank=True, null=True, help_text="Comma-separated list of view names to include")
    excluded_views = models.TextField(
        blank=True, null=True, help_text="Comma-separated list of view names to exclude")
    excluded_jobs = models.TextField(
        blank=True, null=True, help_text="Comma-separated list of job names to exclude")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"View settings for {self.get_server_type_display()}"

    def get_included_views_list(self):
        """Get a list of included views"""
        if not self.included_views:
            return []
        return [view.strip() for view in self.included_views.split(',')]

    def get_excluded_views_list(self):
        """
        Get the list of excluded view names.

        Returns:
            list: List of view names to exclude
        """
        if not self.excluded_views:
            return []
        return [view.strip() for view in self.excluded_views.split(',')]

    def get_excluded_jobs_list(self):
        """
        Get the list of excluded job names.

        Returns:
            list: List of job names to exclude
        """
        if not self.excluded_jobs:
            return []
        return [job.strip() for job in self.excluded_jobs.split(',')]

    @classmethod
    def get_default_settings(cls, server_type):
        """Get default settings for the given server type"""
        if server_type == 'web':
            excluded_views = "AIBotWebTest, APICodeCoverage, AWS, All, Auto Answer Web Test, BotCodeCoverage, CollabAPI, CollabWebTest, LocalMCP, Tanzu Environments, UpStreamJobs, bot1.0_dataset, bot1.0_toBeDeleted, pchen, qiuxu, xyi, yihu"
            return dict(server_type=server_type, excluded_views=excluded_views, included_views="")
        elif server_type == 'ios':
            included_views = "Application_By_Feature(GM_Collab), Application_By_Feature(Library), Application_By_Feature(Platform), BIWeb"
            return dict(server_type=server_type, excluded_views="", included_views=included_views)
        elif server_type == 'android':
            included_views = "AndroidLibrary, Android MSTR Mobile"
            return dict(server_type=server_type, excluded_views="", included_views=included_views)
        return dict(server_type=server_type, excluded_views="", included_views="")


class SyncStatus(models.Model):
    """Model for tracking the last sync timestamp for each server type"""
    SERVER_TYPES = (
        ('web', 'Web'),
        ('web_local', 'Web Local'),
        ('web_hq', 'Web HQ'),
        ('web_from_hq', 'Web From HQ'),
        ('ios', 'iOS'),
        ('android', 'Android')
    )
    server_type = models.CharField(
        max_length=15, choices=SERVER_TYPES, unique=True)
    last_sync = models.DateTimeField(auto_now=False, null=True, blank=True,
                                     help_text="Timestamp of the last successful sync with Jenkins")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Sync status for {self.get_server_type_display()} server"

    @classmethod
    def update_sync_time(cls, server_type):
        """Update the last sync timestamp for the given server type"""
        from django.utils import timezone
        sync_status, created = cls.objects.update_or_create(
            server_type=server_type,
            defaults={'last_sync': timezone.now()}
        )
        return sync_status

    @classmethod
    def get_last_sync(cls, server_type):
        """Get the last sync timestamp for the given server type"""
        try:
            sync_status = cls.objects.get(server_type=server_type)
            return sync_status.last_sync
        except cls.DoesNotExist:
            return None
