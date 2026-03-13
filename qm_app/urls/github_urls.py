"""
URL patterns for GitHub API endpoints.
"""

from django.urls import path
from qm_app.views import github_views
from qm_app.views.github_activity_views import github_activity_views

urlpatterns = [
    # GitHub PR Auto-Approve API endpoint
    path(
        'api/github/process-open-prs',
        github_views.process_open_prs,
        name='github_process_open_prs'
    ),
    # GitHub Webhook endpoint for PR events
    path(
        'api/github/webhook/',
        github_views.github_webhook,
        name='github_webhook'
    ),
    # GitHub Activity Summary API endpoints
    path(
        'api/github/activity-summary/',
        github_activity_views.start_github_activity_summary,
        name='github_activity_summary_start'
    ),
    path(
        'api/github/activity-summary/<str:task_id>/',
        github_activity_views.get_github_activity_summary_status,
        name='github_activity_summary_status'
    ),
]
