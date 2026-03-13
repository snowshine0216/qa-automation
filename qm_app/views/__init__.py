# from .home import home, dashboard
# from .project import project_stats, job_detail, rebuild_job
# from .settings import settings_page, clear_cache, update_view_settings, refresh_jobs, update_cron_schedule

# Import ABA analysis views
from .aba_analysis import aba_test_analysis, view_report, get_builds, run_analysis_workflow, call_api_endpoint

# Import ABA consolidation views
from .aba_consolidation_views import aba_consolidation_home, aba_consolidation_api

# API views
from .aba_api import (
    # refresh_jenkins_data,
    # jenkins_stats,
    # jenkins_jobs,
    initial_sync,
    sync_builds,
    sync_tests,
    sync_test_notes,
    store_rag_data,
    store_notes,
    prepare_analysis_data,
    analyze_note,
    analyze_history,
    analyze_build,
    prepare_report_data,
    generate_report,
    full_workflow,
)

# Async views
# from . import async_views_example

# Make all views available at the package level
__all__ = [
    # 'home',
    # 'dashboard',
    # 'project_stats',
    # 'job_detail',
    # 'rebuild_job',
    # 'settings_page',
    # 'clear_cache',
    # 'update_view_settings',
    # 'update_cron_schedule',
    # 'refresh_jobs',
    # 'refresh_jenkins_data',
    # 'jenkins_stats',
    # 'jenkins_jobs',
    # 'async_views_example',

    # ABA related views
    'aba_test_analysis',
    'view_report',
    'get_builds',
    'run_analysis_workflow',
    'call_api_endpoint',

    # ABA consolidation views
    'aba_consolidation_home',
    'aba_consolidation_api',
    'initial_sync',
    'sync_builds',
    'sync_tests',
    'sync_test_notes',
    'store_rag_data',
    'store_notes',
    'prepare_analysis_data',
    'analyze_note',
    'analyze_history',
    'analyze_build',
    'prepare_report_data',
    'generate_report',
    'full_workflow',
]
