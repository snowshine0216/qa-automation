from django.shortcuts import render, get_object_or_404
from django.contrib import messages
from asgiref.sync import sync_to_async

from ..services.cache_service.cache_utils import safe_cache_get, safe_cache_set, safe_cache_delete, is_redis_available


# Create async versions of common synchronous operations
async_get_object_or_404 = sync_to_async(get_object_or_404)
async_is_redis_available = sync_to_async(is_redis_available)

# Create async versions of Django messages functions
async_messages_warning = sync_to_async(messages.warning)
async_messages_error = sync_to_async(messages.error)
async_messages_success = sync_to_async(messages.success)
async_messages_info = sync_to_async(messages.info)

# Create async versions of cache operations
async_safe_cache_get = sync_to_async(safe_cache_get)
async_safe_cache_set = sync_to_async(safe_cache_set)
async_safe_cache_delete = sync_to_async(safe_cache_delete)

# Create a proper async version of render that handles datetime conversions


async def async_render(request, template_name, context=None, content_type=None, status=None, using=None):
    """
    Async wrapper for render that handles date conversion issues.
    Ensures that datetime objects in context are properly converted.
    """
    # Process context to handle any datetime objects that might cause issues
    if context:
        # Create a safe copy of the context to avoid modifying the original
        safe_context = context.copy()

        # Loop through jobs_by_view if it exists and fix any datetime issues
        if 'jobs_by_view' in safe_context:
            for view_name, view_jobs in safe_context['jobs_by_view'].items():
                for i, job in enumerate(view_jobs):
                    if isinstance(job, dict) and 'last_build_time' in job and job['last_build_time']:
                        # Ensure last_build_time is already a string to prevent further processing
                        if not isinstance(job['last_build_time'], str):
                            job['last_build_time'] = job['last_build_time'].isoformat()

        # Handle individual jobs list if present
        if 'jobs' in safe_context and isinstance(safe_context['jobs'], list):
            for i, job in enumerate(safe_context['jobs']):
                if isinstance(job, dict) and 'last_build_time' in job and job['last_build_time']:
                    # Ensure last_build_time is already a string to prevent further processing
                    if not isinstance(job['last_build_time'], str):
                        job['last_build_time'] = job['last_build_time'].isoformat()

        # Handle build_results if present
        if 'build_results' in safe_context and isinstance(safe_context['build_results'], list):
            for build in safe_context['build_results']:
                # Convert build.build_date to string if it's a datetime object
                if hasattr(build, 'build_date') and build.build_date and not isinstance(build.build_date, str):
                    build.build_date_str = build.build_date.isoformat()
                    # Keep build_date for compatibility but ensure it won't be used directly in template
                    delattr(build, 'build_date')

                # Also handle timestamp field
                if hasattr(build, 'timestamp') and build.timestamp and not isinstance(build.timestamp, str):
                    build.timestamp_str = build.timestamp.isoformat()
                    # Keep timestamp for compatibility but ensure it won't be used directly in template
                    build._orig_timestamp = build.timestamp
                    build.timestamp = build.timestamp_str

        # Use the processed context
        return await sync_to_async(render)(request, template_name, safe_context, content_type, status, using)
    else:
        return await sync_to_async(render)(request, template_name, context, content_type, status, using)
