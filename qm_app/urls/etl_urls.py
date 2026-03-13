"""
ETL API URL Configuration

Routes for ETL stored procedure execution and health check endpoints.
Supports both sync (legacy class-based views) and async (Celery) patterns.

Async Endpoints:
    - POST /api/etl/execute/ - Start ETL task (returns task_id)
    - GET /api/etl/execute/{task_id}/ - Poll task status and results

Legacy Endpoints:
    - POST /api/etl/execute - Execute ETL synchronously
    - GET /api/etl/health - Check database connection health

Design Reference: ETL_DECOUPLING_TDD_PLAN.md
"""

from django.urls import path
from qm_app.views.db_service_views.etl_views import (
    ExecuteEtlView,
    EtlHealthView,
    start_etl_execution,
    get_etl_execution_status,
)

# ETL API URL patterns
etl_urlpatterns = [
    # Async ETL execution endpoints (Celery-based)
    path('api/etl/execute/', start_etl_execution, name='etl-start'),
    path('api/etl/execute/<str:task_id>/', get_etl_execution_status, name='etl-status'),

    # Legacy sync execution endpoint (backward compatible)
    path('api/etl/execute', ExecuteEtlView.as_view(), name='etl-execute'),

    # ETL health check endpoint
    path('api/etl/health', EtlHealthView.as_view(), name='etl-health'),
]
