"""
Client Automation URLs

This module defines URL patterns for client automation ETL operations.
"""

from django.urls import path
from qm_app.views.client_automation_views import (
    ClientAutoETLView,
    ClientAutoTableStatusView
)

# URL patterns for client automation
urlpatterns = [
    # ETL endpoint to rebuild temp_full_test_info table
    path('api/client-automation/etl/rebuild-temp-table/', ClientAutoETLView.as_view(), name='client_auto_etl_rebuild'),

    # Status endpoint to check table status
    path('api/client-automation/table-status/', ClientAutoTableStatusView.as_view(), name='client_auto_table_status'),
]
