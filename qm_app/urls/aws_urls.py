"""
URL patterns for AWS Helper Service
Supports dashboard, WebSocket-based views, and Celery-based API endpoints
"""

from django.urls import path
from qm_app.views.aws_views.views import (
    aws_dashboard,
    AWSHostsView,
    AWSVersionBranchView,
    AWSVersionLinkView,
    # Celery-based API endpoints
    aws_update_hosts,
    aws_upgrade_library,
    aws_upgrade_collaboration,
    aws_task_status
)

app_name = 'aws'

urlpatterns = [
    # Dashboard (accessible at /aws/)
    path('', aws_dashboard, name='dashboard'),

    # WebSocket-based views (legacy, accessible at /aws/hosts/, etc.)
    path('hosts/', AWSHostsView.as_view(), name='hosts'),
    path('version/branch/', AWSVersionBranchView.as_view(), name='version_branch'),
    path('version/url/', AWSVersionLinkView.as_view(), name='version_url'),

    # Celery-based API endpoints (accessible at /api/aws/)
    # Task initiation endpoints
    path('update-hosts/', aws_update_hosts, name='update_hosts'),
    path('upgrade-library/', aws_upgrade_library, name='upgrade_library'),
    path('upgrade-collaboration/', aws_upgrade_collaboration, name='upgrade_collaboration'),

    # Task status endpoint
    path('task-status/<str:task_id>/', aws_task_status, name='task_status'),
]
