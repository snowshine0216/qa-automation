"""
URL patterns for Jira Activity Summary API endpoints.

Design Reference:
    - qm_app/services/jira_service/docs/jira_activity_summary/05_API_IMPLEMENTATION_TDD_PLAN.md Section 6.3
"""

from django.urls import path
from qm_app.views.jira_views import jira_activity_summary_views

urlpatterns = [
    path(
        'activity-summary/',
        jira_activity_summary_views.start_jira_activity_summary,
        name='jira_activity_summary_start'
    ),
    path(
        'activity-summary/<str:task_id>/',
        jira_activity_summary_views.get_jira_activity_summary_status,
        name='jira_activity_summary_status'
    ),
]
