"""
Downloads Management Views
Provides API endpoints for managing downloads folder:
- List files
- Download files
- Upload files
- Delete files (requires authentication)
"""

import os
import mimetypes
from django.conf import settings
from django.http import JsonResponse, FileResponse, Http404
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.shortcuts import render
import logging

logger = logging.getLogger(__name__)

# Get downloads directory path
DOWNLOADS_DIR = getattr(settings, 'DOWNLOADS_DIR', os.path.join(settings.BASE_DIR, 'downloads'))

# Ensure downloads directory exists
os.makedirs(DOWNLOADS_DIR, exist_ok=True)


def downloads_page(request):
    """
    Render the downloads management page.
    Public access - no authentication required.
    """
    return render(request, 'others/downloads.html', {
        'current_section': 'others',
        'page_title': 'Downloads'
    })


@require_http_methods(["GET"])
def list_downloads(request):
    """
    List all files in the downloads folder.
    Returns JSON with file information including name, size, and modification time.
    Public access - no authentication required.
    """
    try:
        files = []

        # Check if downloads directory exists
        if not os.path.exists(DOWNLOADS_DIR):
            os.makedirs(DOWNLOADS_DIR, exist_ok=True)

        # List all files in downloads directory
        for filename in os.listdir(DOWNLOADS_DIR):
            filepath = os.path.join(DOWNLOADS_DIR, filename)

            # Skip directories
            if os.path.isdir(filepath):
                continue

            # Get file information
            file_stat = os.stat(filepath)
            files.append({
                'name': filename,
                'size': file_stat.st_size,
                'modified': file_stat.st_mtime,
                'url': f'/api/downloads/file/{filename}'
            })

        # Sort by modification time (newest first)
        files.sort(key=lambda x: x['modified'], reverse=True)

        return JsonResponse({
            'success': True,
            'files': files,
            'count': len(files)
        })

    except Exception as e:
        logger.error(f"Error listing downloads: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@require_http_methods(["GET"])
def download_file(request, filename):
    """
    Download a specific file from the downloads folder.
    Public access - no authentication required.

    Args:
        filename: Name of the file to download
    """
    try:
        # Sanitize filename to prevent path traversal
        filename = os.path.basename(filename)
        filepath = os.path.join(DOWNLOADS_DIR, filename)

        # Check if file exists
        if not os.path.exists(filepath):
            raise Http404(f"File '{filename}' not found")

        # Check if it's actually a file (not a directory)
        if not os.path.isfile(filepath):
            raise Http404(f"'{filename}' is not a file")

        # Determine content type
        content_type, _ = mimetypes.guess_type(filepath)
        if content_type is None:
            content_type = 'application/octet-stream'

        # Open and return file
        response = FileResponse(
            open(filepath, 'rb'),
            content_type=content_type
        )
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        response['Content-Length'] = os.path.getsize(filepath)

        logger.info(f"File '{filename}' downloaded successfully")
        return response

    except Http404 as e:
        logger.warning(f"File not found: {filename}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=404)

    except Exception as e:
        logger.error(f"Error downloading file '{filename}': {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def upload_file(request):
    """
    Upload a file to the downloads folder.
    Public access - no authentication required.

    Accepts multipart/form-data with 'file' field.

    Note: This view must be called synchronously to properly handle file uploads in ASGI mode.
    """
    try:
        # Log request details for debugging
        content_type = request.META.get('CONTENT_TYPE', '')
        content_length = request.META.get('CONTENT_LENGTH', '0')

        logger.info(f"Upload request - Content-Type: {content_type}")
        logger.info(f"Upload request - Content-Length: {content_length}")
        logger.info(f"Upload request - HTTP_CONTENT_TYPE: {request.META.get('HTTP_CONTENT_TYPE', 'not set')}")

        # Check if this is even a multipart request
        if 'multipart/form-data' not in content_type:
            logger.error(f"Invalid Content-Type: {content_type}")
            return JsonResponse({
                'success': False,
                'error': f'Invalid Content-Type. Expected multipart/form-data, got {content_type}'
            }, status=400)

        # ASGI workaround: Explicitly access POST and FILES to trigger parsing
        try:
            post_data = request.POST
            files_data = request.FILES
            logger.info(f"POST keys: {list(post_data.keys())}")
            logger.info(f"FILES keys: {list(files_data.keys())}")
        except Exception as parse_error:
            logger.error(f"Error parsing request: {parse_error}")
            return JsonResponse({
                'success': False,
                'error': f'Failed to parse request: {str(parse_error)}'
            }, status=400)

        # Check if file is in request
        if 'file' not in request.FILES:
            return JsonResponse({
                'success': False,
                'error': 'No file provided'
            }, status=400)

        uploaded_file = request.FILES['file']

        # Check if file is empty
        if uploaded_file.size == 0:
            return JsonResponse({
                'success': False,
                'error': 'File is empty'
            }, status=400)

        # Sanitize filename
        filename = os.path.basename(uploaded_file.name)

        if not filename:
            return JsonResponse({
                'success': False,
                'error': 'Invalid filename'
            }, status=400)

        # Check if file already exists
        filepath = os.path.join(DOWNLOADS_DIR, filename)
        if os.path.exists(filepath):
            return JsonResponse({
                'success': False,
                'error': f'File "{filename}" already exists'
            }, status=409)

        # Save file
        with open(filepath, 'wb+') as destination:
            for chunk in uploaded_file.chunks():
                destination.write(chunk)

        # Get file info
        file_stat = os.stat(filepath)

        logger.info(f"File '{filename}' uploaded successfully by user: {request.user.username if request.user.is_authenticated else 'anonymous'}")

        return JsonResponse({
            'success': True,
            'message': f'File "{filename}" uploaded successfully',
            'file': {
                'name': filename,
                'size': file_stat.st_size,
                'modified': file_stat.st_mtime,
                'url': f'/api/downloads/file/{filename}'
            }
        })

    except Exception as e:
        logger.error(f"Error uploading file: {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)


@csrf_exempt
@require_http_methods(["DELETE", "POST"])
def delete_file(request, filename):
    """
    Delete a file from the downloads folder.
    Requires authentication - only logged-in users can delete files.

    Args:
        filename: Name of the file to delete
    """
    try:
        # Check if user is authenticated
        if not request.user.is_authenticated:
            return JsonResponse({
                'success': False,
                'error': 'Authentication required. Please log in to delete files.'
            }, status=403)

        # Sanitize filename to prevent path traversal
        filename = os.path.basename(filename)
        filepath = os.path.join(DOWNLOADS_DIR, filename)

        # Check if file exists
        if not os.path.exists(filepath):
            return JsonResponse({
                'success': False,
                'error': f'File "{filename}" not found'
            }, status=404)

        # Check if it's actually a file (not a directory)
        if not os.path.isfile(filepath):
            return JsonResponse({
                'success': False,
                'error': f'"{filename}" is not a file'
            }, status=400)

        # Delete file
        os.remove(filepath)

        logger.info(f"File '{filename}' deleted by user: {request.user.username}")

        return JsonResponse({
            'success': True,
            'message': f'File "{filename}" deleted successfully'
        })

    except Exception as e:
        logger.error(f"Error deleting file '{filename}': {str(e)}")
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)
