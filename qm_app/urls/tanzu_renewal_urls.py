"""
URL patterns for Tanzu Auto-Renewal API endpoints.
"""
from django.urls import path
from qm_app.views.tanzu_renewal_views import (
    TanzuRegistrationListCreateView,
    TanzuRegistrationDetailView,
    TanzuRenewalTriggerView,
    TanzuRenewalNotifyView,
    TanzuWhitelistEnvironmentsView,
    TanzuRenewalHistoryView,
    TanzuRenewalDashboardView,
)

app_name = 'tanzu_renewal'

urlpatterns = [
    # Dashboard UI
    path(
        'tanzu-renewal/',
        TanzuRenewalDashboardView.as_view(),
        name='dashboard'
    ),
    # Registration management
    path(
        'api/tanzu-renewal/registrations',
        TanzuRegistrationListCreateView.as_view(),
        name='registration_list_create'
    ),
    path(
        'api/tanzu-renewal/registrations/<uuid:pk>',
        TanzuRegistrationDetailView.as_view(),
        name='registration_detail'
    ),
    # Jenkins trigger endpoint
    path(
        'api/tanzu-renewal/trigger',
        TanzuRenewalTriggerView.as_view(),
        name='trigger_renewal'
    ),
    # Notification endpoint (sends Teams notifications for renewal results)
    path(
        'api/tanzu-renewal/notify',
        TanzuRenewalNotifyView.as_view(),
        name='notify_renewal'
    ),
    # Whitelist query
    path(
        'api/tanzu-renewal/whitelist',
        TanzuWhitelistEnvironmentsView.as_view(),
        name='whitelist_environments'
    ),
    # Renewal history
    path(
        'api/tanzu-renewal/history',
        TanzuRenewalHistoryView.as_view(),
        name='renewal_history'
    ),
]
