"""
URL patterns for Visual Diff Analysis views
"""

from django.urls import path
from qm_app.views.visual_diff_views.views import (
    visual_diff_dashboard,
    visual_diff_reports,
    VisualDiffAnalysisView,
    VisualDiffTaskStatusView,
    VisualDiffCeleryTaskStatusView
)
from qm_app.views.visual_diff_views.image_proxy import ImageProxyView
from qm_app.views.visual_diff_views.api_views import (
    VisualDiffAnalysisAPIView,
    VisualDiffTaskStatusAPIView,
    VisualDiffReportListAPIView,
    VisualDiffReportDetailAPIView,
    DebugAnalysisAPIView,
    upload_reference_images,
    delete_reference_images,
)

app_name = 'visual_diff'

urlpatterns = [
    # Dashboard
    path('', visual_diff_dashboard, name='dashboard'),

    # Report History
    path('reports/', visual_diff_reports, name='reports'),

    # Legacy Analysis endpoint (for backward compatibility)
    path('analyze/', VisualDiffAnalysisView.as_view(), name='analyze'),

    # Task status polling endpoint (legacy threading-based)
    path('task/<str:task_id>/status/', VisualDiffTaskStatusView.as_view(), name='task_status'),

    # Celery task status endpoint (legacy)
    path('celery-task/<str:task_id>/status/', VisualDiffCeleryTaskStatusView.as_view(), name='celery_task_status'),

    # Image proxy endpoint to bypass CORS restrictions
    path('image-proxy/', ImageProxyView.as_view(), name='image_proxy'),

    # ===== REST API Endpoints (following REFACTORING_API.md design) =====

    # Analysis endpoint - Start analysis task
    path('api/analyze/', VisualDiffAnalysisAPIView.as_view(), name='api_analyze'),

    # Debug analysis endpoint - Start debug mode analysis (Phase 1 - URL only)
    path('api/debug-analyze/', DebugAnalysisAPIView.as_view(), name='api_debug_analyze'),

    # Task status endpoint - Get task status from Celery
    path('api/task-status/<str:task_id>/', VisualDiffTaskStatusAPIView.as_view(), name='api_task_status'),

    # Alternative task-status route (matches frontend request pattern)
    path('task-status/<str:task_id>/', VisualDiffTaskStatusAPIView.as_view(), name='task_status_alt'),

    # Report history endpoints
    path('api/reports/', VisualDiffReportListAPIView.as_view(), name='api_report_list'),
    path('api/reports/<int:report_id>/', VisualDiffReportDetailAPIView.as_view(), name='api_report_detail'),

    # Reference image endpoints
    path('api/reference-images/', upload_reference_images, name='upload_reference_images'),
    path('api/reference-images/<str:session_id>/', delete_reference_images, name='delete_reference_images'),
]
