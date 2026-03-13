"""
URL patterns for Customer Defect API endpoints.
"""

from django.urls import path
from qm_app.views.jira_views import customer_defect_views, team_owner_views

urlpatterns = [
    # Processing Jobs
    path('process/', customer_defect_views.trigger_defect_processing, name='customer_defect_process'),

    # Job History - Must come BEFORE jobs/<job_id>/ to avoid path conflicts
    path('jobs/history/', customer_defect_views.get_job_history, name='customer_defect_job_history'),

    path('jobs/<str:job_id>/status/', customer_defect_views.get_processing_status, name='customer_defect_job_status'),
    path('jobs/<str:job_id>/', customer_defect_views.get_processing_status, name='customer_defect_job_detail'),


    # Defect Details
    path('details/', customer_defect_views.get_defect_details, name='customer_defect_details'),
    path('defect/', customer_defect_views.get_defect_detail, name='customer_defect_detail'),

    # Update Owner
    path('update-owner/', customer_defect_views.update_defect_owner, name='customer_defect_update_owner'),



    # Team Owners (YAML-based)
    path('owners/', team_owner_views.list_team_owners, name='customer_defect_list_owners'),
    path('owners/reload/', team_owner_views.reload_team_owners, name='customer_defect_reload_owners'),
    path('owners/manager/', team_owner_views.get_team_manager, name='customer_defect_get_manager'),
    path('owners/name/<str:owner_name>/', team_owner_views.get_team_owner_by_name, name='customer_defect_get_owner_by_name'),
    path('owners/github/<str:github_user>/', team_owner_views.get_team_owner_by_github_user, name='customer_defect_get_owner_by_github_user'),

    # GitHub Repository Operations (NEW)
    path('owners/repos/', team_owner_views.get_all_repos, name='customer_defect_get_all_repos'),
    path('owners/repo/<path:repo_name>/', team_owner_views.get_owners_by_repo, name='customer_defect_get_owners_by_repo'),

    # Batch Operations
    path('defects/batch-reassign/', team_owner_views.batch_reassign_owners, name='customer_defect_batch_reassign'),

    # Teams Notification
    path('notify-teams/', customer_defect_views.notify_teams, name='customer_defect_notify_teams'),
]
