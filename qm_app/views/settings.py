from django.shortcuts import render, redirect
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.urls import reverse
from django.http import JsonResponse

from ..models import JenkinsServer, JenkinsViewsSettings, SyncStatus
from ..services.cache_service.cache_utils import safe_cache_delete, is_redis_available
from ..services.jenkins.data_service import fetch_jenkins_data
from ..services.jenkins.db_utils import clear_all_data, cache_stats
from ..services.jenkins.cache_utils import get_jobs_cache_key
from ..utils.logger import LoggerManager
jenkins_logger = LoggerManager.get_logger("jenkins_service")


def settings_page(request):
    """
    Display and manage application settings.
    """
    server_type = request.GET.get('server_type', 'web')

    # Get all server types for navigation
    servers = JenkinsServer.objects.all()
    server_types = [server.server_type for server in servers]

    # Get the current server
    try:
        server = JenkinsServer.objects.get(server_type=server_type)
    except JenkinsServer.DoesNotExist:
        server = None

    # Get or create view settings for this server type
    try:
        view_settings = JenkinsViewsSettings.objects.get(
            server_type=server_type)
    except JenkinsViewsSettings.DoesNotExist:
        # Create with default settings
        default_settings = JenkinsViewsSettings.get_default_settings(
            server_type)
        view_settings = JenkinsViewsSettings.objects.create(
            server_type=server_type,
            included_views=default_settings.get('included_views', ''),
            excluded_views=default_settings.get('excluded_views', ''),
            excluded_jobs=default_settings.get('excluded_jobs', '')
        )

    context = {
        'current_section': 'settings',
        'server_type': server_type,
        'server_types': server_types,
        'view_settings': view_settings,
        'server': server,
    }

    return render(request, 'qm_app/settings.html', context)


@require_POST
def clear_cache(request):
    """
    Clear job data cache for a specific server type or all servers.
    """
    server_type = request.POST.get('server_type')

    # Call the clear_all_data function
    result = clear_all_data(server_type)

    # Also clear the SyncStatus entry for this server type
    if server_type:
        # Delete or reset the SyncStatus entry
        SyncStatus.objects.filter(
            server_type=server_type).update(last_sync=None)
        jenkins_logger.info(f"Cleared sync timestamp for {server_type} server")
    else:
        # Clear all sync timestamps if no specific server type
        SyncStatus.objects.all().update(last_sync=None)
        jenkins_logger.info("Cleared all sync timestamps")

    if result.get('success'):
        deleted = result.get('deleted', {})
        message = f"Successfully cleared {deleted.get('jobs', 0)} jobs, {deleted.get('builds', 0)} builds, and sync timestamp."
        messages.success(request, message)
    else:
        messages.error(
            request, f"Error clearing cache: {result.get('error', 'Unknown error')}")

    # Redirect back to settings page
    return redirect(reverse('settings') + f"?server_type={server_type}" if server_type else reverse('settings'))


@require_POST
def update_view_settings(request):
    """
    Update Jenkins view settings for a specific server type.
    """
    server_type = request.POST.get('server_type', 'web')
    included_views = request.POST.get('included_views', '')
    excluded_views = request.POST.get('excluded_views', '')
    excluded_jobs = request.POST.get('excluded_jobs', '')

    try:
        # Get or create view settings for this server type
        view_settings, created = JenkinsViewsSettings.objects.get_or_create(
            server_type=server_type,
            defaults={
                'included_views': included_views,
                'excluded_views': excluded_views,
                'excluded_jobs': excluded_jobs
            }
        )

        if not created:
            # Update existing settings
            view_settings.included_views = included_views
            view_settings.excluded_views = excluded_views
            view_settings.excluded_jobs = excluded_jobs
            view_settings.save()

        messages.success(
            request, f"View settings updated for {server_type} server")
    except Exception as e:
        messages.error(request, f"Error updating view settings: {str(e)}")

    # Redirect back to settings page
    return redirect(f"{reverse('settings')}?server_type={server_type}")


def refresh_jobs(request):
    """
    Refresh jobs data for a specific server type by fetching from Jenkins API.
    IMPORTANT: This is the ONLY function that should fetch data directly from Jenkins API.
    All other views should only retrieve data from cache/database.
    """
    server_type = request.GET.get('server_type', 'web')
    is_ajax = request.GET.get('ajax', 'false').lower() == 'true'
    success = False
    message = ""

    try:
        # Log the refresh action
        jenkins_logger.info(
            f"Manual refresh triggered for {server_type} server by user {request.user.username}")

        # Clear cache for this server type
        safe_cache_delete(get_jobs_cache_key(server_type))

        # Explicitly fetch data from Jenkins
        jenkins_logger.info(
            f"Fetching Jenkins data for {server_type} server - triggered by manual refresh")
        jobs, stats = fetch_jenkins_data(server_type)

        if jobs and stats:
            # Update the last sync timestamp
            SyncStatus.update_sync_time(server_type)
            jenkins_logger.info(
                f"Updated last sync timestamp for {server_type} server")

            message = f"Successfully refreshed data for {server_type} server."
            success = True
            # Check if cache is working
            if is_redis_available():
                # Cache the stats
                cache_stats(server_type)
                jenkins_logger.info(
                    f"Successfully cached stats for {server_type} server")
        else:
            message = f"Failed to refresh data for {server_type} server. Check the logs for details."
            jenkins_logger.error(
                f"Failed to refresh data for {server_type} server - no data returned")

    except Exception as e:
        message = f"Failed to refresh data for {server_type} server. Check the logs for details."
        jenkins_logger.error(
            f"Error refreshing data for {server_type} server: {str(e)}")

    # Handle AJAX requests
    if is_ajax:
        if success:
            return JsonResponse({'success': True, 'message': message})
        else:
            return JsonResponse({'success': False, 'message': message})

    # Add message for non-AJAX requests
    if success:
        messages.success(request, message)
    else:
        messages.error(request, message)

    # Redirect to the appropriate page for non-AJAX requests
    if request.GET.get('next'):
        return redirect(request.GET.get('next'))

    if 'HTTP_REFERER' in request.META:
        return redirect(request.META['HTTP_REFERER'])

    return redirect('project_stats')


@require_POST
def update_cron_schedule(request):
    """
    Update the cron schedule for a Jenkins server.
    """
    server_type = request.POST.get('server_type')
    cron_schedule = request.POST.get('cron_schedule')

    if not server_type:
        messages.error(request, "Server type is required")
        return redirect('settings')

    try:
        server = JenkinsServer.objects.get(server_type=server_type)
        server.cron_schedule = cron_schedule
        server.save()

        jenkins_logger.info(
            f"Updated cron schedule for {server_type} server to {cron_schedule}")
        messages.success(
            request, f"Schedule for {server.get_server_type_display()} server updated successfully")
    except JenkinsServer.DoesNotExist:
        jenkins_logger.error(f"Jenkins server {server_type} does not exist")
        messages.error(request, f"Server {server_type} not found")
    except Exception as e:
        jenkins_logger.error(f"Error updating cron schedule: {str(e)}")
        messages.error(request, f"Error updating schedule: {str(e)}")

    return redirect(reverse('settings') + f"?server_type={server_type}")
