"""
URL patterns for Ready for Test Defect Monitor API endpoints.
"""

from django.urls import path
from qm_app.views.jira_views.ready_for_test_views import (
    search_user_view,
    search_ready_defects_view,
    analyze_defect_view,
    analyze_defects_batch_view,
    mark_defect_done_view,
    reopen_defect_view
)
from qm_app.views.jira_views.defect_details_view import get_defect_details_view

urlpatterns = [
    # User management
    path('users/search', search_user_view, name='ready_for_test_search_user'),

    # Defect details
    path('defect-details', get_defect_details_view, name='get_defect_details'),

    # Defect search and analysis
    path('ready-for-test/search', search_ready_defects_view, name='ready_for_test_search'),
    path('ready-for-test/analyze', analyze_defect_view, name='ready_for_test_analyze'),
    path('ready-for-test/analyze-batch', analyze_defects_batch_view, name='ready_for_test_analyze_batch'),

    # Defect lifecycle management
    path('ready-for-test/mark-done', mark_defect_done_view, name='ready_for_test_mark_done'),
    path('ready-for-test/reopen', reopen_defect_view, name='ready_for_test_reopen'),
]
