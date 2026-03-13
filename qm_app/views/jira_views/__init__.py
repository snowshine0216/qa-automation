"""
Jira Views Package.
Contains all Jira-related view classes.
"""

# Import all view classes to make them available when importing from this package
from .jira_job_views import (
    JiraJobSubmissionView,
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

from .jira_views import (
    JiraHomeView,
    JiraProjectsView,
    JiraSprintsView,
    JiraVersionsView
)

from .jira_link_defects_views import *

# Customer Defect API views
from . import customer_defect_views

__all__ = [
    # From jira_job_views
    'JiraJobSubmissionView',
    'JiraJobListView',
    'JiraJobDetailView',
    'JiraJobCancelView',
    'JiraJobPollingView',
    'JiraTestSetCreationStatusView',
    'JiraFilterCriteriaView',
    'JiraJobSummaryView',
    'JiraJobReportView',
    'JiraUserSummaryView',
    'JiraSystemSummaryView',
    'get_celery_task_status',

    # From jira_views
    'JiraHomeView',
    'JiraProjectsView',
    'JiraSprintsView',
    'JiraVersionsView',

    # Customer Defect API module
    'customer_defect_views'
]
