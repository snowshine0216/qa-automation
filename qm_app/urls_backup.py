from django.urls import path, include
# from . import views  # Removing unused import
from qm_app.views import aba_api
from qm_app.views import aba_analysis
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


urlpatterns = [
    # API endpoints - Jenkins (retired)
    # path('api/jenkins/jobs/<str:server_type>/',
    #      views.jenkins_jobs, name='jenkins_jobs_api'),
    # path('api/jenkins/stats/<str:server_type>/',
    #      views.jenkins_stats, name='jenkins_stats_api'),
    path('api/jenkins/refresh/', refresh_jenkins_data, name='refresh_jenkins_data'),
    path('api/jenkins/refresh/<str:server_type>/', refresh_jenkins_data, name='refresh_jenkins_data_with_type'),

    # Web views - Use ABA test analysis as default page
    path('', aba_analysis.aba_test_analysis, name='dashboard'),
    #     path('projects/', views.project_stats, name='project_stats'),
    #     path('projects/<str:server_type>/', views.project_stats,
    #          name='project_stats_with_type'),

    # Settings and management - Restored with placeholder views
    path('settings/', settings_page, name='settings'),
    path('settings/update-view-settings/',
         update_view_settings, name='update_view_settings'),
    path('settings/update-cron-schedule/',
         update_cron_schedule, name='update_cron_schedule'),
    path('settings/clear-cache/', clear_cache, name='clear_cache'),
    path('refresh-jobs/', refresh_jenkins_data, name='refresh_jobs'),  # Jenkins-related (retired)

    # Job management - Jenkins (retired)
    # path('job/<int:job_id>/', views.job_detail, name='job_detail'),
    # path('job/<int:job_id>/rebuild/', views.rebuild_job, name='rebuild_job'),

    #     # Async API examples
    #     path('api/async', async_views_example.async_api_view, name='async_api'),
    #     path('api/async/post', async_views_example.async_post_example, name='async_post'),
    #     path('api/async/parallel', async_views_example.async_parallel_requests, name='async_parallel'),

    # ABA Test Analysis APIs
    path('api/aba/initial-sync', aba_api.initial_sync, name='aba_initial_sync'),
    path('api/aba/sync-builds', aba_api.sync_builds, name='aba_sync_builds'),
    path('api/aba/sync-tests', aba_api.sync_tests, name='aba_sync_tests'),
    path('api/aba/sync-notes', aba_api.sync_test_notes, name='aba_sync_notes'),
    path('api/aba/store-rag-data', aba_api.store_rag_data, name='aba_store_rag_data'),
    path('api/aba/store-notes', aba_api.store_notes, name='aba_store_notes'),
    path('api/aba/prepare-analysis-data', aba_api.prepare_analysis_data, name='aba_prepare_analysis_data'),
    path('api/aba/analyze-note', aba_api.analyze_note, name='aba_analyze_note'),
    path('api/aba/analyze-build', aba_api.analyze_build, name='aba_analyze_build'),
    path('api/aba/analyze-history', aba_api.analyze_history, name='aba_analyze_history'),
    path('api/aba/prepare-report-data', aba_api.prepare_report_data, name='aba_prepare_report_data'),
    path('api/aba/generate-report', aba_api.generate_report, name='aba_generate_report'),
    path('api/aba/full-workflow', aba_api.full_workflow, name='aba_full_workflow'),

    # ABA Test Analysis Web Views
    path('aba/test-analysis/', aba_analysis.aba_test_analysis, name='aba_test_analysis'),

    # Fix view-report paths to handle both /aba/ and /qm/aba/ prefixes
    path('aba/view-report/', aba_analysis.view_report, name='aba_view_report'),
    path('qm/aba/view-report/', aba_analysis.view_report, name='qm_aba_view_report'),

    path('aba/get-builds/', aba_analysis.get_builds, name='aba_get_builds'),
    path('aba/run-analysis-workflow/', aba_analysis.run_analysis_workflow, name='aba_run_analysis_workflow'),
    path('aba/call-api/', aba_analysis.call_api_endpoint, name='aba_call_api'),

    # ABA Report URLs
    path('aba/', include('qm_app.urls.aba_report_urls')),
]
