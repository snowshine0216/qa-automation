"""
ABA User Analytics URL Configuration
"""

from django.urls import path
from qm_app.views.aba_user_analytics_views import (
    ABAUserAnalyticsTrackView,
    ABAUserAnalyticsStatsView,
    ABAUserAnalyticsDashboardView,
    ABAUserAnalyticsDashboardAPIView
)

# ABA User Analytics URL patterns
aba_user_analytics_urlpatterns = [
    # Analytics Dashboard (login required)
    path('aba/user-analytics/', ABAUserAnalyticsDashboardView.as_view(), name='aba_user_analytics_dashboard'),

    # Dashboard API endpoints (login required)
    path('aba/user-analytics/api/', ABAUserAnalyticsDashboardAPIView.as_view(), name='aba_user_analytics_api'),

    # Data tracking endpoints (public for telemetry collection)
    path('api/aba/user-analytics/track/', ABAUserAnalyticsTrackView.as_view(), name='aba_user_analytics_track'),
    path('api/aba/user-analytics/stats/', ABAUserAnalyticsStatsView.as_view(), name='aba_user_analytics_stats'),
]
