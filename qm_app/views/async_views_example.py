"""
Example of using async views with Django and httpx.

This module demonstrates how to create asynchronous views in Django
that can make async HTTP requests using httpx.
"""

import json
from typing import Dict, Any, List, Optional

import httpx
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt

from qm_app.utils.logger import redis_logger as logger
from qm_app.services.cache_service.async_redis import RedisWrapper


# Create a Redis wrapper for caching
redis_wrapper = RedisWrapper()


def get_api_cache_key(url: str) -> str:
    """Generate a cache key for an API URL.

    Args:
        url: The API URL

    Returns:
        A cache key string
    """
    return f"api_cache:{url}"


@redis_wrapper.redis_wrapper(key_func=get_api_cache_key)
async def fetch_data_from_api(url: str) -> Optional[Dict[str, Any]]:
    """Fetch data from an API asynchronously with httpx.

    Args:
        url: The API URL to fetch data from

    Returns:
        The JSON response data or None if the request failed
    """
    logger.info(f"Fetching data from API: {url}")
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(url)
            response.raise_for_status()
            return response.json()
    except (httpx.RequestError, httpx.HTTPStatusError, json.JSONDecodeError) as e:
        logger.error(f"Error fetching data from {url}: {str(e)}")
        return None


@require_http_methods(["GET"])
async def async_api_view(request):
    """Async view that fetches data from an API.

    Args:
        request: The Django request object

    Returns:
        JsonResponse with the API data or an error message
    """
    url = request.GET.get('url')
    if not url:
        return JsonResponse({"error": "URL parameter is required"}, status=400)

    data = await fetch_data_from_api(url)

    if data is None:
        return JsonResponse({"error": "Failed to fetch data from API"}, status=500)

    return JsonResponse({"data": data})


@csrf_exempt
@require_http_methods(["POST"])
async def async_post_example(request):
    """Async view that handles POST requests.

    Args:
        request: The Django request object

    Returns:
        JsonResponse with the processed data
    """
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "Invalid JSON data"}, status=400)

    # Process the data asynchronously
    if 'urls' in data and isinstance(data['urls'], list):
        results = []
        for url in data['urls']:
            result = await fetch_data_from_api(url)
            if result:
                results.append(result)

        return JsonResponse({"results": results})

    return JsonResponse({"error": "No URLs provided"}, status=400)


async def async_parallel_requests(request):
    """Make multiple async requests in parallel.

    Args:
        request: The Django request object

    Returns:
        JsonResponse with all the results
    """
    urls = request.GET.getlist('urls', [])
    if not urls:
        return JsonResponse({"error": "No URLs provided"}, status=400)

    # Make all API requests concurrently
    import asyncio
    tasks = [fetch_data_from_api(url) for url in urls]
    results = await asyncio.gather(*tasks)

    # Filter out None values (failed requests)
    valid_results = [result for result in results if result is not None]

    return JsonResponse({
        "result_count": len(valid_results),
        "results": valid_results
    })
