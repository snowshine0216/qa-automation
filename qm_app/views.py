# This file is maintained for backward compatibility
# Import views from the views package for clarity and organization
# from .views import (
#     home,
#     dashboard,
#     project_stats,
#     job_detail,
#     rebuild_job,
#     settings_page,
#     clear_cache,
#     update_view_settings,
#     refresh_jobs,
#     refresh_jenkins_data,
#     jenkins_stats,
#     jenkins_jobs
# )


# Import ABA analysis views
from .views.aba_analysis import (
    aba_test_analysis,
    view_report,
    get_builds,
    run_analysis_workflow,
    call_api_endpoint
)

# Import ABA API endpoints
from .views.aba_api import (
    initial_sync,
    incremental_sync,
    sync_test_notes,
    process_test_results,
    prepare_analysis_data,
    analyze_build,
    generate_report,
    full_workflow
)

# Placeholders for backward compatibility


def home(request):
    from django.http import HttpResponse
    return HttpResponse("This feature has been deprecated")


def dashboard(request):
    from django.http import HttpResponse
    return HttpResponse("This feature has been deprecated")


def project_stats(request, project_id=None):
    from django.http import HttpResponse
    return HttpResponse("This feature has been deprecated")


def job_detail(request, job_id=None):
    from django.http import HttpResponse
    return HttpResponse("This feature has been deprecated")


def rebuild_job(request, job_id=None):
    from django.http import HttpResponse
    return HttpResponse("This feature has been deprecated")


def settings_page(request):
    from django.http import HttpResponse
    return HttpResponse("This feature has been deprecated")


def clear_cache(request):
    from django.http import HttpResponse
    return HttpResponse("This feature has been deprecated")


def update_view_settings(request):
    from django.http import HttpResponse
    return HttpResponse("This feature has been deprecated")


def refresh_jobs(request):
    from django.http import HttpResponse
    return HttpResponse("This feature has been deprecated")


def refresh_jenkins_data(request):
    from django.http import HttpResponse
    return HttpResponse("This feature has been deprecated")


def jenkins_stats(request):
    from django.http import HttpResponse
    return HttpResponse("This feature has been deprecated")


def jenkins_jobs(request):
    from django.http import HttpResponse
    return HttpResponse("This feature has been deprecated")


# Keep these names available at this module level
__all__ = [
    # Jenkins-related views (kept for backward compatibility)
    'home',
    'dashboard',
    'project_stats',
    'job_detail',
    'rebuild_job',
    'settings_page',
    'clear_cache',
    'update_view_settings',
    'refresh_jobs',
    'refresh_jenkins_data',
    'jenkins_stats',
    'jenkins_jobs',

    # ABA analysis views
    'aba_test_analysis',
    'view_report',
    'get_builds',
    'run_analysis_workflow',
    'call_api_endpoint',

    # ABA API endpoints
    'initial_sync',
    'sync_builds',
    'sync_tests',
    'sync_test_notes',
    'store_rag_data',
    'prepare_analysis_data',
    'analyze_note',
    'analyze_build',
    'analyze_history',
    'prepare_report_data',
    'generate_report',
    'full_workflow',
]
