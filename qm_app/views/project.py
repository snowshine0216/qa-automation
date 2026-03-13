from django.shortcuts import redirect
from django.contrib import messages

# Only keep imports that are actually used
from .common import (
    async_is_redis_available,
    async_render
)


def format_duration_ms(ms):
    """
    Format milliseconds into a human-readable string (e.g., "2h 15m 30s").

    Args:
        ms (int): Duration in milliseconds

    Returns:
        str: Formatted duration string
    """
    if ms is None:
        return "N/A"

    # Convert milliseconds to seconds
    total_seconds = ms // 1000

    # Calculate hours, minutes, and seconds
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    seconds = total_seconds % 60

    # Build the formatted string
    parts = []
    if hours > 0:
        parts.append(f"{hours}h")
    if minutes > 0 or hours > 0:
        parts.append(f"{minutes}m")
    parts.append(f"{seconds}s")

    return " ".join(parts)


async def project_stats(request, server_type=None):
    """
    Display project statistics for a specific server type.
    Jenkins functionality has been retired.
    """
    if not server_type:
        server_type = request.GET.get('server_type', 'web')

    context = {
        'server_type': server_type,
        'server_types': [],
        'stats': {},
        'jobs_by_view': {},
        'view_durations': {},
        'cache_available': await async_is_redis_available(),
        'last_sync': None,
        'active_job_count': 0,
        'filtered_job_count': 0,
        'inactive_reasons': {"is_active": 0, "buildable": 0},
        'jenkins_retired': True
    }

    return await async_render(request, 'qm_app/project_stats.html', context)


async def job_detail(request, job_id):
    """
    Display detailed information about a specific job.
    Jenkins functionality has been retired.
    """
    context = {
        'job': None,
        'build_results': [],
        'server_type': None,
        'jenkins_retired': True
    }

    return await async_render(request, 'qm_app/job_detail.html', context)


def rebuild_job(request, job_id):
    """
    This functionality has been retired.
    """
    messages.warning(request, "Jenkins functionality has been retired.")
    return redirect('dashboard')
