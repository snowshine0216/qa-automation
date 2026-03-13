"""
URL patterns for Jira web interface.
"""

from django.urls import path
from django.views.generic import TemplateView
from qm_app.views.jira_views.jira_views import (
    JiraHomeView,
    JiraProjectsView,
    JiraSprintsView,
    JiraVersionsView,
    CustomerDefectView,
    ReadyForTestView,
)
from qm_app.views.jira_views.jira_link_defects_views import (
    jira_link_defects_dashboard,
    JiraLinkDefectsView,
    JiraLinkDefectsJobStatusView
)
from qm_app.views.jira_views.jira_comment_views import (
    JiraBatchCommentView
)

urlpatterns = [
    # Main Jira page
    path('', JiraHomeView.as_view(), name='jira_home'),

    # Copy Test Sets (existing functionality)
    path('copy-test-sets/', JiraHomeView.as_view(), name='jira_copy_test_sets'),

    # Ready for Test
    path('ready-for-test/', ReadyForTestView.as_view(), name='jira_ready_for_test'),

    # Customer Defect Analysis
    path('customer-defects/', CustomerDefectView.as_view(), name='jira_customer_defects'),
    path('test-customer-defects/', TemplateView.as_view(template_name='test_customer_defects.html'), name='test_customer_defects'),

    # API endpoints for Jira data
    path('projects/', JiraProjectsView.as_view(), name='jira_projects'),
    path('sprints/', JiraSprintsView.as_view(), name='jira_sprints'),
    path('versions/', JiraVersionsView.as_view(), name='jira_versions'),

    # Link Defects functionality
    path('link-defects/', jira_link_defects_dashboard, name='jira_link_defects_dashboard'),
    path('api/link-defects/', JiraLinkDefectsView.as_view(), name='jira_link_defects_api'),
    path('api/link-defects-job/<str:job_id>/', JiraLinkDefectsJobStatusView.as_view(), name='jira_link_defects_job_status'),

    # Batch Comments API
    path('comments/batch/', JiraBatchCommentView.as_view(), name='jira_batch_comments_api'),
]
