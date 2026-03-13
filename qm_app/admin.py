from django.contrib import admin
from qm_app.models.jenkins_models import JenkinsServer, JenkinsJob, BuildResult, JenkinsViewsSettings


@admin.register(JenkinsServer)
class JenkinsServerAdmin(admin.ModelAdmin):
    list_display = ('server_type', 'url', 'username', 'updated_at')
    search_fields = ('server_type', 'url')


@admin.register(JenkinsJob)
class JenkinsJobAdmin(admin.ModelAdmin):
    list_display = ('job_name', 'server', 'view', 'is_active', 'total_builds',
                    'pass_ratio', 'last_build_result', 'last_build_time')
    list_filter = ('server__server_type', 'view',
                   'is_active', 'last_build_result')
    search_fields = ('job_name', 'job_owner', 'view')
    readonly_fields = ('pass_ratio', 'total_builds',
                       'total_passed', 'total_failed')


@admin.register(BuildResult)
class BuildResultAdmin(admin.ModelAdmin):
    list_display = ('job', 'build_number', 'result', 'timestamp', 'duration')
    list_filter = ('result', 'job__server__server_type')
    search_fields = ('job__job_name',)
    date_hierarchy = 'timestamp'


@admin.register(JenkinsViewsSettings)
class JenkinsViewsSettingsAdmin(admin.ModelAdmin):
    list_display = ('server_type', 'created_at', 'updated_at')
    fieldsets = (
        (None, {
            'fields': ('server_type',)
        }),
        ('View Settings', {
            'fields': ('included_views', 'excluded_views')
        }),
    )
    readonly_fields = ('created_at', 'updated_at')
