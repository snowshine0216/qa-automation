"""
WebSocket routing for Visual Diff and Customer Defect operations

Note: AWS WebSocket routes have been removed and replaced with HTTP polling.
See qm_app/services/aws_service/docs/FRONTEND_CELERY_INTEGRATION.md for details.
"""

from django.urls import re_path
from qm_app.views.visual_diff_views.consumers import VisualDiffTaskConsumer, VisualDiffGeneralConsumer
from qm_app.views.jira_views.consumers import CustomerDefectTaskConsumer, CustomerDefectGeneralConsumer

websocket_urlpatterns = [
    # Visual Diff WebSocket routes
    re_path(r'ws/visual-diff/task/(?P<task_id>[\w-]+)/$', VisualDiffTaskConsumer.as_asgi()),
    re_path(r'ws/visual-diff/general/$', VisualDiffGeneralConsumer.as_asgi()),

    # Customer Defect WebSocket routes
    re_path(r'ws/customer-defects/task/(?P<job_id>[\w-]+)/$', CustomerDefectTaskConsumer.as_asgi()),
    re_path(r'ws/customer-defects/general/$', CustomerDefectGeneralConsumer.as_asgi()),
    re_path(r'ws/customer-defects/$', CustomerDefectGeneralConsumer.as_asgi()),  # Fallback route
]
