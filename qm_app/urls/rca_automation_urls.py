"""
URL Configuration for RCA Automation API
"""

from django.urls import path
from qm_app.views.rca_views import rca_automation_views

urlpatterns = [
    # Generate RCA
    path(
        'generate/',
        rca_automation_views.generate_rca_single,
        name='rca_generate_single'
    ),
    path(
        'generate-batch/',
        rca_automation_views.generate_rca_batch,
        name='rca_generate_batch'
    ),

    # Batch status
    path(
        'batch-status/<str:task_id>/',
        rca_automation_views.get_batch_status,
        name='rca_batch_status'
    ),

    # Update Jira
    path(
        'update/',
        rca_automation_views.update_jira_issues,
        name='rca_update_jira'
    ),
]
