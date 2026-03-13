"""
Utility decorators for Django views.
Provides rate limiting and other common view decorators.
"""

from functools import wraps
from django.core.cache import cache
from django.http import HttpResponse


def rate_limit(max_requests=10, window=60):
    """
    Decorator for rate limiting Django views.

    Args:
        max_requests: Maximum number of requests allowed within the window
        window: Time window in seconds

    Usage:
        @rate_limit(max_requests=5, window=300)  # 5 requests per 5 minutes
        def my_view(request):
            return JsonResponse({'status': 'ok'})

    Returns:
        HTTP 429 (Too Many Requests) if rate limit is exceeded
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            # Use IP address as key
            key = f"rate_limit:{request.META.get('REMOTE_ADDR')}"

            # Get current count
            count = cache.get(key, 0)

            if count >= max_requests:
                return HttpResponse('Rate limit exceeded', status=429)

            # Increment counter with window expiry
            cache.set(key, count + 1, window)

            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator
