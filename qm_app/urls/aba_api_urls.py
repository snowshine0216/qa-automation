from django.urls import path
from qm_app.views import aba_api
from qm_app.views import api as core_api
from qm_app.views.aba_user_analytics_views import ABAUserAnalyticsTrackView, ABAUserAnalyticsStatsView
from qm_app.views.aba import async_views


# ABA Test Analysis API URL patterns
aba_api_urlpatterns = [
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
    # ETL: Temporary analysis table generator and stats (no auth)
    path('api/aba/etl/generate-analysis-table', core_api.aba_generate_analysis_table, name='aba_generate_analysis_table'),
    path('api/aba/etl/table-statistics', core_api.aba_get_table_statistics, name='aba_get_table_statistics'),
    # User Analytics API endpoints
    path('aba/analytics/track/', ABAUserAnalyticsTrackView.as_view(), name='aba_analytics_track'),
    path('aba/analytics/stats/', ABAUserAnalyticsStatsView.as_view(), name='aba_analytics_stats'),
    # Async workflow endpoints
    path('aba/api/start-workflow/', async_views.start_full_workflow, name='aba_start_workflow'),
    path('aba/api/start-store-rag/', async_views.start_store_rag_data, name='aba_start_store_rag'),
    path('aba/api/start-analyze-results/', async_views.start_analyze_results, name='aba_start_analyze_results'),
    path('aba/api/task/<str:task_id>/status/', async_views.get_task_status, name='aba_task_status'),
    # Removed: path('api/aba/generate-report', aba_api.generate_report, name='aba_generate_report'),  # Replaced by /aba/api/generate/
    # Removed: path('api/aba/full-workflow', aba_api.full_workflow, name='aba_full_workflow'),  # Replaced by analysis workflow in aba_analysis.py
]
