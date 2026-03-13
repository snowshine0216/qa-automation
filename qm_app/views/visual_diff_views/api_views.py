"""
Visual Diff Analysis API Views - DRF Implementation

This module implements the REST API endpoints for Visual Diff Analysis
following the API design specification in REFACTORING_API.md.

Endpoints:
- POST /visual-diff/analyze/ - Start analysis task
- GET /visual-diff/task-status/<task_id>/ - Get task status
- GET /visual-diff/reports/ - List historical reports
- GET /visual-diff/reports/<report_id>/ - Get detailed report
- POST /visual-diff/reference-images/ - Upload reference images
- DELETE /visual-diff/reference-images/<session_id>/ - Delete reference images
"""

import logging
import uuid
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.decorators import api_view, permission_classes
from celery.result import AsyncResult
from django.core.paginator import Paginator

from qm_app.serializers.visual_diff_serializers import (
    VisualDiffAnalysisRequestSerializer,
    VisualDiffAnalysisResponseSerializer,
    VisualDiffTaskStatusSerializer,
    VisualDiffReportListSerializer,
    VisualDiffReportDetailSerializer,
    VisualDiffDebugAnalysisRequestSerializer,
)
from qm_app.services.visual_diff.tasks import visual_diff_analysis_task
from qm_app.services.visual_diff.db_utils import get_report_with_details, get_reports_list
from qm_app.services.visual_diff.reference_image_service import ReferenceImageService
from qm_app.services.cache_service.cache_utils import safe_cache_get

logger = logging.getLogger(__name__)


class VisualDiffAnalysisAPIView(APIView):
    """
    POST /visual-diff/api/analyze/

    Start visual diff analysis task.

    Request Body:
    {
        "jenkins_url": "http://ci-master.labs.microstrategy.com/view/TEST/",
        "username": "user",
        "api_token": "token123",
        "max_jobs": 10,
        "cache_enabled": true,
        "vision_model": "qwen/qwen3-vl-8b-instruct"
    }

    Response:
    {
        "status": "started",
        "task_id": "abc123-def456-ghi789",
        "message": "Visual diff analysis started"
    }
    """
    permission_classes = [AllowAny]

    def post(self, request):
        """Start visual diff analysis task"""
        # Validate request data
        serializer = VisualDiffAnalysisRequestSerializer(data=request.data)

        if not serializer.is_valid():
            return Response(
                {
                    'error': 'Validation failed',
                    'details': serializer.errors
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        data = serializer.validated_data

        try:
            # Start Celery task
            task = visual_diff_analysis_task.delay(
                jenkins_url=data['jenkins_url'],
                username=data.get('username'),
                api_token=data.get('api_token'),
                max_jobs=data.get('max_jobs', 1000),
                cache_enabled=data['cache_enabled'],
                vision_model=data['vision_model'],
                analysis_mode=data.get('analysis_mode', 'standard'),
                feature_context=data.get('feature_context')
            )

            logger.info(f"Started visual diff analysis task: {task.id} for URL: {data['jenkins_url']}")

            # Prepare response
            response_data = {
                'status': 'started',
                'task_id': task.id,
                'message': 'Visual diff analysis started'
            }

            # Validate response (optional but good practice)
            response_serializer = VisualDiffAnalysisResponseSerializer(data=response_data)
            response_serializer.is_valid(raise_exception=True)

            return Response(
                response_serializer.validated_data,
                status=status.HTTP_202_ACCEPTED
            )

        except Exception as e:
            logger.error(f"Failed to start visual diff analysis: {e}", exc_info=True)
            return Response(
                {
                    'error': 'Failed to start analysis',
                    'details': str(e)
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class VisualDiffTaskStatusAPIView(APIView):
    """
    GET /visual-diff/api/task-status/<task_id>/

    Get task status from Celery.

    Response (Pending):
    {
        "status": "pending",
        "progress": 0,
        "message": "Task is waiting to start..."
    }

    Response (Running):
    {
        "status": "running",
        "progress": 55,
        "message": "Analyzing with AI..."
    }

    Response (Completed):
    {
        "status": "completed",
        "progress": 100,
        "message": "Analysis completed",
        "report": {...}
    }
    """
    permission_classes = [AllowAny]

    def get(self, request, task_id):
        """Get task status from Celery"""
        try:
            task = AsyncResult(task_id)

            # Safely get task state - wrap in try-except to handle corrupted task metadata
            try:
                task_state = task.state
            except (ValueError, KeyError) as e:
                # Handle corrupted task metadata (e.g., malformed exception data)
                logger.warning(f"Corrupted task metadata for {task_id}: {e}. Attempting recovery...")

                # Try to clean up corrupted task metadata from backend
                try:
                    task.forget()  # Remove task metadata from backend
                    logger.info(f"Cleaned up corrupted task metadata for {task_id}")
                except Exception as cleanup_err:
                    logger.error(f"Failed to cleanup task {task_id}: {cleanup_err}")

                # Try to get from cache as fallback
                cached_result = safe_cache_get(f'visual_diff_result:{task_id}')
                if cached_result:
                    response_data = {
                        'status': 'completed',
                        'progress': 100,
                        'message': 'Analysis completed (recovered from cache)',
                        'error': None,
                        'report': cached_result
                    }
                    logger.info(f"Recovered task {task_id} result from cache")
                else:
                    # Assume failed if we can't determine state and no cache
                    response_data = {
                        'status': 'failed',
                        'progress': 0,
                        'message': 'Task metadata corrupted and no cached result available',
                        'error': 'Unable to retrieve task status. Please retry the analysis.',
                        'report': None
                    }

                # Validate and return response
                response_serializer = VisualDiffTaskStatusSerializer(data=response_data)
                response_serializer.is_valid(raise_exception=True)
                return Response(response_serializer.validated_data, status=status.HTTP_200_OK)

            # Build response based on task state
            if task_state == 'PENDING':
                response_data = {
                    'status': 'pending',
                    'progress': 0,
                    'message': 'Task is waiting to start...',
                    'error': None,
                    'report': None
                }

            elif task_state == 'PROGRESS':
                # Extract progress info from task metadata
                info = task.info or {}
                response_data = {
                    'status': 'running',
                    'progress': info.get('progress', 0),
                    'message': info.get('message', 'Analysis in progress...'),
                    'error': None,
                    'report': None
                }

            elif task_state == 'SUCCESS':
                # Try to get result from cache first
                cached_result = safe_cache_get(f'visual_diff_result:{task_id}')
                result = cached_result if cached_result else task.result

                response_data = {
                    'status': 'completed',
                    'progress': 100,
                    'message': 'Analysis completed',
                    'error': None,
                    'report': result
                }

            elif task_state == 'FAILURE':
                # Extract error information
                error_info = str(task.info) if task.info else 'Unknown error'
                response_data = {
                    'status': 'failed',
                    'progress': 0,
                    'message': 'Analysis failed',
                    'error': error_info,
                    'report': None
                }

            else:
                # Handle other states (RETRY, REVOKED, etc.)
                response_data = {
                    'status': task_state.lower(),
                    'progress': 0,
                    'message': f'Task state: {task.state}',
                    'error': None,
                    'report': None
                }

            # Validate response
            response_serializer = VisualDiffTaskStatusSerializer(data=response_data)
            response_serializer.is_valid(raise_exception=True)

            return Response(
                response_serializer.validated_data,
                status=status.HTTP_200_OK
            )

        except Exception as e:
            logger.error(f"Failed to get task status for {task_id}: {e}", exc_info=True)
            return Response(
                {
                    'error': 'Failed to retrieve task status',
                    'details': str(e)
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class VisualDiffReportListAPIView(APIView):
    """
    GET /visual-diff/api/reports/

    List historical analysis reports with pagination.

    Query Parameters:
    - page: Page number (default: 1)
    - page_size: Results per page (default: 20, max: 100)
    - jenkins_url: Filter by Jenkins URL (partial match)

    Response:
    {
        "reports": [
            {
                "id": 123,
                "jenkins_url": "http://...",
                "vision_model": "qwen/qwen3-vl-8b-instruct",
                "total_tests": 50,
                "failed_tests": 5,
                "passed_tests": 40,
                "needs_review_tests": 5,
                "total_differences": 15,
                "total_groups": 10,
                "analyzed_at": "2025-12-07T10:30:00Z",
                "analysis_mode": "standard",
                "analysis_mode_display": "Standard Analysis",
                "has_feature_context": false
            }
        ],
        "total": 45,
        "page": 1,
        "total_pages": 3
    }
    """
    permission_classes = [AllowAny]

    def get(self, request):
        """List historical analysis reports with pagination"""
        try:
            # Extract query parameters
            page = int(request.GET.get('page', 1))
            page_size = min(int(request.GET.get('page_size', 20)), 100)  # Cap at 100
            jenkins_url_filter = request.GET.get('jenkins_url')

            # Validate page and page_size
            if page < 1:
                return Response(
                    {'error': 'Invalid page number. Must be >= 1'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            if page_size < 1:
                return Response(
                    {'error': 'Invalid page_size. Must be >= 1'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Use db_utils function to get filtered reports
            # (last 7 days, latest per jenkins_url+model, optional URL filter)
            queryset = get_reports_list(jenkins_url_filter=jenkins_url_filter, days_limit=7)

            # Paginate
            paginator = Paginator(queryset, page_size)

            # Get page (handle invalid page gracefully)
            try:
                page_obj = paginator.page(page)
            except Exception:
                # If page is out of range, return empty results
                return Response(
                    {
                        'reports': [],
                        'total': paginator.count,
                        'page': page,
                        'total_pages': paginator.num_pages
                    },
                    status=status.HTTP_200_OK
                )

            # Serialize reports
            reports_data = []
            for report in page_obj:
                reports_data.append({
                    'id': report.id,
                    'jenkins_url': report.jenkins_url,
                    'vision_model': report.vision_model,
                    'total_tests': report.total_tests,
                    'failed_tests': report.failed_tests,
                    'passed_tests': report.passed_tests,
                    'needs_review_tests': report.needs_review_tests,
                    'total_differences': report.total_differences,
                    'total_groups': report.total_groups,
                    'analyzed_at': report.analyzed_at,
                    'analysis_mode': report.analysis_mode,
                    'analysis_mode_display': report.get_analysis_mode_display_name(),
                    'has_feature_context': bool(report.feature_context),
                    'cost_metrics': getattr(report, 'cost_metrics', None)
                })

            # Validate serialization
            serializer = VisualDiffReportListSerializer(data=reports_data, many=True)
            serializer.is_valid(raise_exception=True)

            return Response(
                {
                    'reports': serializer.validated_data,
                    'total': paginator.count,
                    'page': page,
                    'total_pages': paginator.num_pages
                },
                status=status.HTTP_200_OK
            )

        except Exception as e:
            logger.error(f"Failed to list reports: {e}", exc_info=True)
            return Response(
                {
                    'error': 'Failed to retrieve reports',
                    'details': str(e)
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class VisualDiffReportDetailAPIView(APIView):
    """
    GET /visual-diff/api/reports/<report_id>/

    Get detailed report with test analyses and image URLs.

    Query Parameters:
    - expiry: Presigned URL expiry time in seconds (default: 3600 = 1 hour)

    Response:
    {
        "id": 123,
        "jenkins_url": "http://...",
        "vision_model": "qwen/qwen3-vl-8b-instruct",
        "total_tests": 50,
        "failed_tests": 5,
        "passed_tests": 40,
        "needs_review_tests": 5,
        "total_differences": 15,
        "total_groups": 10,
        "category_counts": {...},
        "severity_distribution": {...},
        "group_stats": {...},
        "analyzed_at": "2025-12-07T10:30:00Z",
        "analysis_mode": "standard",
        "analysis_mode_display": "Standard Analysis",
        "feature_context": {
            "change_description": "...",
            "minio_object_keys": [...],
            "reference_image_urls": [...]
        },
        "test_analyses": [...]
    }
    """
    permission_classes = [AllowAny]

    def get(self, request, report_id):
        """Get detailed report with test analyses and image URLs"""
        try:
            # Get presigned URL expiry from query params (default: 1 hour)
            expiry = int(request.GET.get('expiry', 3600))

            # Validate expiry (1 minute to 7 days)
            if expiry < 60 or expiry > 604800:
                return Response(
                    {'error': 'Invalid expiry. Must be between 60 and 604800 seconds'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Use db_utils function to retrieve report with all details
            report_data = get_report_with_details(
                report_id=report_id,
                generate_presigned_urls=True,
                presigned_url_expiry=expiry
            )

            if not report_data:
                return Response(
                    {'error': 'Report not found'},
                    status=status.HTTP_404_NOT_FOUND
                )

            # Validate response data
            serializer = VisualDiffReportDetailSerializer(data=report_data)
            serializer.is_valid(raise_exception=True)

            return Response(
                serializer.validated_data,
                status=status.HTTP_200_OK
            )

        except ValueError as e:
            return Response(
                {'error': 'Invalid parameter', 'details': str(e)},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            logger.error(f"Failed to get report details for {report_id}: {e}", exc_info=True)
            return Response(
                {
                    'error': 'Failed to retrieve report',
                    'details': str(e)
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


@api_view(['POST'])
@permission_classes([AllowAny])
def upload_reference_images(request):
    """
    Upload reference images for feature change analysis.

    Accepts multipart form data with files or JSON with data URIs.

    Request (multipart):
        files: Multiple image files
        session_id: Optional session ID (auto-generated if not provided)

    Request (JSON):
        {
            "images": [
                {"data_uri": "data:image/png;base64,...", "filename": "mockup.png"}
            ],
            "session_id": "optional-id"
        }

    Response:
        {
            "success": true,
            "session_id": "abc123",
            "images": [
                {
                    "filename": "mockup.png",
                    "presigned_url": "https://...",
                    "data_uri": "data:image/png;base64,..."
                }
            ]
        }
    """
    try:
        service = ReferenceImageService()
        session_id = request.POST.get('session_id') or str(uuid.uuid4())[:12]
        results = []

        content_type = request.content_type or ''

        if 'multipart' in content_type:
            # Handle file uploads
            files = request.FILES.getlist('files')

            for uploaded_file in files:
                file_data = uploaded_file.read()
                result = service.upload_from_bytes(
                    file_data=file_data,
                    filename=uploaded_file.name,
                    content_type=uploaded_file.content_type or 'image/png',
                    session_id=session_id
                )

                if result.success:
                    results.append({
                        'filename': uploaded_file.name,
                        'object_key': result.object_key,
                        'presigned_url': result.presigned_url,
                        'data_uri': result.data_uri
                    })
                else:
                    results.append({
                        'filename': uploaded_file.name,
                        'error': result.error
                    })
        else:
            # Handle JSON with data URIs
            # Use request.data since DRF's @api_view already parses the body
            data = request.data
            images = data.get('images', [])
            session_id = data.get('session_id', session_id)

            for img in images:
                data_uri = img.get('data_uri')
                filename = img.get('filename', 'image.png')

                if not data_uri:
                    results.append({'filename': filename, 'error': 'No data_uri provided'})
                    continue

                result = service.upload_from_data_uri(
                    data_uri=data_uri,
                    filename=filename,
                    session_id=session_id
                )

                if result.success:
                    results.append({
                        'filename': filename,
                        'object_key': result.object_key,
                        'presigned_url': result.presigned_url,
                        'data_uri': result.data_uri
                    })
                else:
                    results.append({'filename': filename, 'error': result.error})

        return Response({
            'success': True,
            'session_id': session_id,
            'images': results
        })

    except Exception as e:
        logger.error(f"Failed to upload reference images: {e}", exc_info=True)
        return Response({
            'success': False,
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['DELETE'])
@permission_classes([AllowAny])
def delete_reference_images(request, session_id):
    """
    Delete all reference images for a session.

    DELETE /visual-diff/reference-images/{session_id}/

    Response:
        {"success": true, "deleted_count": 3}
    """
    try:
        service = ReferenceImageService()
        deleted = service.delete_session_images(session_id)

        return Response({
            'success': True,
            'deleted_count': deleted
        })

    except Exception as e:
        logger.error(f"Failed to delete reference images for session {session_id}: {e}", exc_info=True)
        return Response({
            'success': False,
            'error': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class DebugAnalysisAPIView(APIView):
    """
    POST /visual-diff/api/debug-analyze/

    Start debug mode analysis with image URLs (Phase 1).

    Request:
        Uses DebugAnalysisRequest which contains:
        - baseline_image_url, actual_image_url, mismatch_image_url
        - feature_context: Optional FeatureChangeContext for reference images
        - test_name: Name for the test case
        - vision_model: Vision model to use

    Response:
        {
            "status": "started",
            "task_id": "abc123-def456",
            "message": "Debug analysis started"
        }
    """
    permission_classes = [AllowAny]

    def post(self, request):
        """Start debug mode analysis."""
        try:
            data = request.data

            # Use serializer for validation
            serializer = VisualDiffDebugAnalysisRequestSerializer(data=data)
            if not serializer.is_valid():
                return Response({
                    'error': 'Validation failed',
                    'details': serializer.errors
                }, status=status.HTTP_400_BAD_REQUEST)

            validated_data = serializer.validated_data

            # Build DebugAnalysisRequest from validated data
            from qm_app.services.visual_diff.data_model import DebugAnalysisRequest

            debug_request = DebugAnalysisRequest.from_dict(validated_data)

            # Additional validation
            if not debug_request.is_valid():
                return Response({
                    'error': 'Validation failed',
                    'details': debug_request.get_validation_error()
                }, status=status.HTTP_400_BAD_REQUEST)

            # Start Celery task for debug analysis
            from qm_app.services.visual_diff.tasks import debug_analysis_task
            task = debug_analysis_task.delay(
                baseline_image_url=validated_data.get('baseline_image_url'),
                actual_image_url=validated_data.get('actual_image_url'),
                mismatch_image_url=validated_data.get('mismatch_image_url'),
                feature_context=validated_data.get('feature_context', {}) if 'feature_context' in validated_data else None,
                test_name=validated_data.get('test_name', 'Debug Analysis'),
                vision_model=validated_data.get('vision_model', 'openai/gpt-5.1-codex-mini'),
            )

            logger.info(f"Started debug analysis task: {task.id}")

            return Response({
                'status': 'started',
                'task_id': task.id,
                'message': 'Debug analysis started'
            }, status=status.HTTP_202_ACCEPTED)

        except Exception as e:
            logger.error(f"Failed to start debug analysis: {e}", exc_info=True)
            return Response({
                'error': 'Failed to start debug analysis',
                'details': str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
