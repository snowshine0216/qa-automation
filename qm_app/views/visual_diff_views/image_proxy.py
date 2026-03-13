"""
Image Proxy View for Visual Diff Analysis
Proxies image requests from Jenkins to bypass CORS restrictions
"""

import logging
from urllib.parse import unquote
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views import View
import requests

logger = logging.getLogger(__name__)


class ImageProxyView(View):
    """
    Proxy view that fetches images from Jenkins/internal servers
    and serves them to the frontend to bypass CORS restrictions
    """

    @csrf_exempt
    def get(self, request):
        """
        Proxy GET request for an image

        Query parameters:
        - url: The original image URL to fetch (required)
        - username: Optional Jenkins username
        - token: Optional Jenkins API token
        """
        try:
            # Get the image URL from query parameters
            image_url = request.GET.get('url')
            if not image_url:
                return JsonResponse({'error': 'Missing url parameter'}, status=400)

            # Decode the URL (it should be URL-encoded)
            image_url = unquote(image_url)

            # Get optional authentication credentials
            username = request.GET.get('username', '')
            api_token = request.GET.get('token', '')

            # Build headers for the request
            headers = {
                'User-Agent': 'QAnalyst-Visual-Diff/1.0'
            }

            # Add basic authentication if credentials are provided
            auth = None
            if username and api_token:
                auth = (username, api_token)
                logger.debug(f"Using authentication for image proxy: {username}")

            # Fetch the image from the original source
            logger.debug(f"Proxying image request: {image_url[:100]}...")

            response = requests.get(
                image_url,
                auth=auth,
                headers=headers,
                timeout=30,
                stream=True,
                allow_redirects=True
            )

            # Check if the request was successful
            if response.status_code != 200:
                logger.error(f"Failed to fetch image: {image_url} - Status {response.status_code}")
                return JsonResponse({
                    'error': f'Failed to fetch image: HTTP {response.status_code}'
                }, status=response.status_code)

            # Get the content type from the response
            content_type = response.headers.get('Content-Type', 'image/png')

            # If it's not an image, log a warning
            if not content_type.startswith('image/'):
                logger.warning(f"Content-Type is not an image: {content_type}")
                # But still try to serve it in case it's actually an image

            # Create the HttpResponse with the image content
            image_response = HttpResponse(
                response.content,
                content_type=content_type
            )

            # Add CORS headers to allow access from any origin
            image_response['Access-Control-Allow-Origin'] = '*'
            image_response['Access-Control-Allow-Methods'] = 'GET, OPTIONS'
            image_response['Access-Control-Allow-Headers'] = 'Content-Type'

            # Add cache headers to improve performance
            image_response['Cache-Control'] = 'public, max-age=3600'  # Cache for 1 hour

            logger.debug(f"Successfully proxied image: {len(response.content)} bytes")
            return image_response

        except requests.exceptions.Timeout:
            logger.error(f"Timeout fetching image: {image_url}")
            return JsonResponse({'error': 'Request timeout'}, status=504)

        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching image: {image_url} - {str(e)}")
            return JsonResponse({'error': f'Failed to fetch image: {str(e)}'}, status=500)

        except Exception as e:
            logger.error(f"Unexpected error in image proxy: {str(e)}", exc_info=True)
            return JsonResponse({'error': f'Internal server error: {str(e)}'}, status=500)

    @csrf_exempt
    def options(self, request):
        """Handle preflight CORS requests"""
        response = HttpResponse()
        response['Access-Control-Allow-Origin'] = '*'
        response['Access-Control-Allow-Methods'] = 'GET, OPTIONS'
        response['Access-Control-Allow-Headers'] = 'Content-Type'
        return response
