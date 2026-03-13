"""
URL configuration for Others section including Activity Summary.

Design Reference: ACTIVITY_SUMMARY_UI_TDD_PLAN.md Section 9
"""

from django.urls import path
from qm_app.views.others_views import activity_summary_views

urlpatterns = [
    # Activity Summary page
    path(
        'activity-summary/',
        activity_summary_views.activity_summary_page,
        name='activity_summary'
    ),

    # Team Members API endpoint
    path(
        'api/others/team-members/',
        activity_summary_views.get_team_members,
        name='api_team_members'
    ),
]
