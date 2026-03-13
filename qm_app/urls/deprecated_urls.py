from django.urls import path
from django.http import HttpResponse, JsonResponse


# Placeholder functions for deprecated features
def settings_page(request):
    return HttpResponse("Settings page is deprecated. Use ABA features instead.")


def update_view_settings(request):
    return HttpResponse("This feature is deprecated.")


def update_cron_schedule(request):
    return HttpResponse("This feature is deprecated.")


def clear_cache(request):
    return HttpResponse("This feature is deprecated.")


def refresh_jenkins_data(request, server_type=None):
    """Placeholder for the deprecated Jenkins data refresh functionality."""
    return JsonResponse({
        "status": "error",
        "message": "This feature has been deprecated. Please use ABA analysis instead."
    })


# Deprecated URL patterns
deprecated_urlpatterns = [
    # API endpoints - Jenkins (retired)
    path('api/jenkins/refresh/', refresh_jenkins_data, name='refresh_jenkins_data'),
    path('api/jenkins/refresh/<str:server_type>/', refresh_jenkins_data, name='refresh_jenkins_data_with_type'),

    # Settings and management - Restored with placeholder views
    path('settings/', settings_page, name='settings'),
    path('settings/update-view-settings/',
         update_view_settings, name='update_view_settings'),
    path('settings/update-cron-schedule/',
         update_cron_schedule, name='update_cron_schedule'),
    path('settings/clear-cache/', clear_cache, name='clear_cache'),
    path('refresh-jobs/', refresh_jenkins_data, name='refresh_jobs'),  # Jenkins-related (retired)
]
