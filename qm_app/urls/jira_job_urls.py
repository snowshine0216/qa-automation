"""
URL patterns for Jira Job Management API endpoints.
"""

from django.urls import path
from qm_app.views.jira_views.jira_job_views import (
    JiraJobSubmissionView,
    JiraJobConfirmView,
    JiraJobListView,
    JiraJobDetailView,
    JiraJobCancelView,
    JiraJobPollingView,
    JiraTestSetCreationStatusView,
    JiraFilterCriteriaView,
    JiraJobSummaryView,
    JiraJobReportView,
    JiraUserSummaryView,
    JiraSystemSummaryView,
    get_celery_task_status
)

urlpatterns = [
    # Job management endpoints
    path('submit/', JiraJobSubmissionView.as_view(), name='jira_job_submit'),
    path('<uuid:job_id>/confirm/', JiraJobConfirmView.as_view(), name='jira_job_confirm'),
    path('', JiraJobListView.as_view(), name='jira_job_list'),
    path('<uuid:job_id>/', JiraJobDetailView.as_view(), name='jira_job_detail'),
    path('<uuid:job_id>/cancel/', JiraJobCancelView.as_view(), name='jira_job_cancel'),
    path('<uuid:job_id>/poll/', JiraJobPollingView.as_view(), name='jira_job_poll'),

    # Celery task polling endpoint
    path('task/<str:task_id>/', get_celery_task_status, name='jira_celery_task_status'),

    # Test set creation status endpoints
    path('<uuid:job_id>/test-sets/', JiraTestSetCreationStatusView.as_view(), name='jira_test_set_creation_status'),

    # Summary and reporting endpoints
    path('<uuid:job_id>/summary/', JiraJobSummaryView.as_view(), name='jira_job_summary'),
    path('<uuid:job_id>/report/', JiraJobReportView.as_view(), name='jira_job_report'),
    path('user-summary/', JiraUserSummaryView.as_view(), name='jira_user_summary'),
    path('system-summary/', JiraSystemSummaryView.as_view(), name='jira_system_summary'),

    # Filter criteria management endpoints
    path('filter-criteria/', JiraFilterCriteriaView.as_view(), name='jira_filter_criteria'),
    path('filter-criteria/<int:filter_id>/', JiraFilterCriteriaView.as_view(), name='jira_filter_criteria_detail'),
]
