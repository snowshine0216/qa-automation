"""
Jira Job Management API Views.
Provides REST API endpoints for managing Jira test set copy jobs.
"""

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.utils.decorators import method_decorator
from django.views import View
from django.core.paginator import Paginator
from django.db.models import Q
from asgiref.sync import sync_to_async
import json

from qm_app.models.jira_models import JiraJobStatus, JiraTestSetCreationStatus, JiraFilterCriteria
from qm_app.services.jira_service.jira_background_service import background_service
from qm_app.services.jira_service.jira_summary_service import summary_service
from qm_app.utils.logger import app_logger as logger


@method_decorator(csrf_exempt, name='dispatch')
class JiraJobSubmissionView(View):
    """
    API endpoint for submitting Jira test set copy jobs.
    Now uses two-step workflow: submit for preview first, then confirm to execute.
    """

    async def post(self, request):
        """Submit a new Jira test set copy job and get preview."""
        try:
            data = json.loads(request.body)

            # Validate required fields
            required_fields = ['filter_criteria', 'sprint_mapping', 'target_release']
            for field in required_fields:
                if field not in data:
                    return JsonResponse({
                        'error': f'Missing required field: {field}'
                    }, status=400)

            # Get client IP address
            ip_address = self.get_client_ip(request)

            # Create job status record with pending_confirmation status
            job = await sync_to_async(JiraJobStatus.objects.create)(
                ip_address=ip_address,
                status='pending_confirmation',
                filter_criteria=data['filter_criteria'],
                sprint_mapping=data['sprint_mapping'],
                target_release=data['target_release']
            )

            # Prepare the copy job (search and return preview) - call async method directly
            preview_data = await background_service._async_prepare_copy_job(
                job_id=str(job.job_id),
                filter_criteria=data['filter_criteria'],
                sprint_mapping=data['sprint_mapping'],
                target_release=data['target_release']
            )

            if preview_data and 'error' not in preview_data:
                logger.info(f"Created job {job.job_id} with preview for IP {ip_address}")
                return JsonResponse({
                    'job_id': str(job.job_id),
                    'status': 'pending_confirmation',
                    'message': 'Job created successfully. Review the preview and confirm to proceed.',
                    'preview': preview_data
                }, status=201)
            else:
                # Clean up the job if preparation failed
                await sync_to_async(job.delete)()
                error_msg = preview_data.get('error', 'Failed to prepare job') if isinstance(preview_data, dict) else 'Failed to prepare job'
                return JsonResponse({
                    'error': error_msg
                }, status=500)

        except json.JSONDecodeError:
            return JsonResponse({
                'error': 'Invalid JSON in request body'
            }, status=400)
        except Exception as e:
            logger.error(f"Error creating job: {str(e)}")
            return JsonResponse({
                'error': f'Failed to create job: {str(e)}'
            }, status=500)

    def get_client_ip(self, request):
        """Get client IP address from request."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


@method_decorator(csrf_exempt, name='dispatch')
class JiraJobConfirmView(View):
    """
    API endpoint for confirming and executing a Jira test set copy job.

    Refactored to use Celery task dispatch instead of threading.
    """

    def post(self, request, job_id):
        """
        Confirm and execute a pending job via Celery.

        POST /api/jira/jobs/{job_id}/confirm/
        """
        from qm_app.serializers.jira_serializers import JiraCopyTestSetRequestSerializer
        from qm_app.tasks.jira_copy_tasks import copy_test_sets_task

        try:
            # Verify job exists and is in pending_confirmation status
            try:
                job = JiraJobStatus.objects.get(job_id=job_id)
            except JiraJobStatus.DoesNotExist:
                return JsonResponse({
                    'success': False,
                    'error': 'Job not found'
                }, status=404)

            if job.status != 'pending_confirmation':
                return JsonResponse({
                    'success': False,
                    'error': f'Job cannot be confirmed in current status: {job.status}'
                }, status=400)

            # Construct payload from stored job data
            # Re-validate to ensure strict contract compliance for the Celery task
            payload = {
                'filter_criteria': job.filter_criteria,
                'sprint_mapping': job.sprint_mapping,
                'target_release': job.target_release
            }

            # Validate with serializer
            serializer = JiraCopyTestSetRequestSerializer(data=payload)
            if not serializer.is_valid():
                logger.error(f"Invalid job data for job {job_id}: {serializer.errors}")
                return JsonResponse({
                    'success': False,
                    'error': 'Invalid saved job data',
                    'details': serializer.errors
                }, status=400)

            # Update job status to queued
            job.status = 'queued'
            job.save()

            # Prepare request dict for Celery task (using validated data)
            task_payload = {
                'job_id': str(job.job_id),
                'target_version': payload['target_release'],
                'sprint_mapping': payload['sprint_mapping'],
                'criteria': payload['filter_criteria']
            }

            # Dispatch Celery task
            task = copy_test_sets_task.delay(task_payload)

            # Store task_id in job for later reference
            job.task_id = task.id
            job.save()

            logger.info(
                f"Confirmed job {job.job_id}, dispatched Celery task {task.id}"
            )

            return JsonResponse({
                'success': True,
                'job_id': str(job.job_id),
                'task_id': task.id,
                'status': 'STARTED',
                'message': 'Job confirmed and dispatched to Celery worker'
            })

        except Exception as e:
            logger.error(f"Error confirming job {job_id}: {str(e)}")
            return JsonResponse({
                'success': False,
                'error': f'Failed to confirm job: {str(e)}'
            }, status=500)

    def get_client_ip(self, request):
        """Get client IP address from request."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


@csrf_exempt
@require_http_methods(["GET"])
def get_celery_task_status(request, task_id):
    """
    Poll for Celery task status.

    GET /api/jira/copy-test-sets/task/{task_id}/

    Uses shared api_utils for consistent response building:
        - map_celery_state() with JIRA_COPY_STATE_MAPPING for state mapping
        - build_progress_response() for progress structure
        - build_task_response() for complete response building

    Response (200 OK):
        # In Progress:
        {
            "success": true,
            "task_id": "uuid",
            "status": "COPYING",
            "progress": {
                "percent": 50,
                "stage": "copying",
                "copied_count": 5,
                "total_count": 10,
                "message": "Copying test sets..."
            }
        }

        # Completed:
        {
            "success": true,
            "task_id": "uuid",
            "status": "COMPLETED",
            "result": {
                "total_processed": 10,
                "successful_copies": 8,
                "failed_copies": 2,
                ...
            }
        }
    """
    from celery.result import AsyncResult
    from qm_app.utils.api_utils import build_task_response
    from qm_app.tasks.jira_copy_tasks import JIRA_COPY_STATE_MAPPING

    try:
        result = AsyncResult(task_id)

        # Use shared build_task_response for consistent response structure
        # Pass copy-specific state mappings to handle SEARCHING/COPYING states
        response = build_task_response(
            task_id=task_id,
            state=result.state,
            info=result.info,
            result=result.result if result.state == 'SUCCESS' else None,
            success=result.state not in ['FAILURE', 'TIMEOUT'],
            custom_state_mappings=JIRA_COPY_STATE_MAPPING
        )

        # Enhance progress with copy-specific fields if available
        if result.state in ['STARTED', 'SEARCHING', 'COPYING', 'PROGRESS'] and result.info:
            if isinstance(result.info, dict):
                # Add copy-specific fields to progress
                if 'progress' in response:
                    response['progress']['stage'] = result.info.get('stage')
                    response['progress']['copied_count'] = result.info.get('copied_count')
                    response['progress']['total_count'] = result.info.get('total_count')

        return JsonResponse(response)

    except Exception as e:
        logger.error(f"Error polling task {task_id}: {e}", exc_info=True)
        return JsonResponse({
            'success': False,
            'error': f'Failed to get task status: {str(e)}'
        }, status=500)


class JiraJobListView(View):
    """
    API endpoint for listing Jira jobs.
    """

    def get(self, request):
        """Get list of all Jira jobs with optional filtering."""
        try:
            # Get query parameters
            status = request.GET.get('status')
            limit = int(request.GET.get('limit', 20))
            offset = int(request.GET.get('offset', 0))
            operation = request.GET.get('operation')  # New parameter for operation filtering

            # Note: Previously filtered by IP address, now returning all jobs from database

            # Build query - return all jobs from all users
            queryset = JiraJobStatus.objects.all()

            # Filter by operation type if specified
            if operation == 'copy_test_sets':
                # For copy-test-sets, exclude jobs with 'operation' key in filter_criteria
                queryset = queryset.filter(
                    Q(filter_criteria__isnull=True)
                    | ~Q(filter_criteria__has_key='operation')
                )
            elif operation == 'link_defects':
                # For link-defects, include only jobs with operation = 'link_defects'
                queryset = queryset.filter(filter_criteria__operation='link_defects')

            if status:
                queryset = queryset.filter(status=status)

            # Order by creation date (newest first)
            queryset = queryset.order_by('-created_at')

            # Apply pagination
            paginator = Paginator(queryset, limit)
            page = paginator.get_page((offset // limit) + 1)

            # Serialize jobs
            jobs = []
            for job in page.object_list:
                jobs.append({
                    'job_id': str(job.job_id),
                    'status': job.status,
                    'progress_percentage': job.progress_percentage,
                    'total_items_num': job.total_items_num,
                    'processed_items_num': job.processed_items_num,
                    'successful_items_num': job.successful_items_num,
                    'failed_items_num': job.failed_items_num,
                    'total_items': job.total_items,
                    'processed_items': job.processed_items,
                    'successful_items': job.successful_items,
                    'failed_items': job.failed_items,
                    'created_at': job.created_at.isoformat(),
                    'updated_at': job.updated_at.isoformat(),
                    'filter_criteria': job.filter_criteria,
                    'sprint_mapping': job.sprint_mapping,
                    'target_release': job.target_release,
                    'ip_address': job.ip_address
                })

            return JsonResponse({
                'jobs': jobs,
                'total_count': paginator.count,
                'has_more': page.has_next()
            })

        except Exception as e:
            logger.error(f"Error listing jobs: {str(e)}")
            return JsonResponse({
                'error': f'Failed to list jobs: {str(e)}'
            }, status=500)

    def get_client_ip(self, request):
        """Get client IP address from request."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


class JiraJobDetailView(View):
    """
    API endpoint for getting specific job details.
    """

    def get(self, request, job_id):
        """Get detailed information about a specific job."""
        try:
            # Verify job exists (removed IP restriction to allow viewing all job details)
            job = JiraJobStatus.objects.get(job_id=job_id)

            # Get real-time job status from background service
            job_data = background_service.get_job_status(job_id)

            if job_data:
                return JsonResponse(job_data)
            else:
                return JsonResponse({
                    'error': 'Job not found or access denied'
                }, status=404)

        except JiraJobStatus.DoesNotExist:
            return JsonResponse({
                'error': 'Job not found'
            }, status=404)
        except Exception as e:
            logger.error(f"Error getting job details: {str(e)}")
            return JsonResponse({
                'error': f'Failed to get job details: {str(e)}'
            }, status=500)

    def get_client_ip(self, request):
        """Get client IP address from request."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


class JiraJobCancelView(View):
    """
    API endpoint for cancelling running or pending jobs.
    """

    def post(self, request, job_id):
        """Cancel a running or pending confirmation job."""
        try:
            # Verify job exists (removed IP restriction to allow cancelling any job)
            job = JiraJobStatus.objects.get(job_id=job_id)

            # Check if job is in cancellable state
            if job.status in ['pending_confirmation', 'queued', 'running']:
                # For pending_confirmation, just update status directly
                if job.status == 'pending_confirmation':
                    job.status = 'cancelled'
                    job.save()
                    logger.info(f"Cancelled pending confirmation job {job_id}")
                    return JsonResponse({
                        'job_id': str(job_id),
                        'status': 'cancelled',
                        'message': 'Job cancelled successfully'
                    })
                else:
                    # For running jobs, use background service
                    success = background_service.cancel_job(str(job_id))
                    if success:
                        return JsonResponse({
                            'job_id': str(job_id),
                            'status': 'cancelled',
                            'message': 'Job cancelled successfully'
                        })
                    else:
                        return JsonResponse({
                            'error': 'Job could not be cancelled'
                        }, status=400)
            else:
                return JsonResponse({
                    'error': f'Job cannot be cancelled in current status: {job.status}'
                }, status=400)

        except JiraJobStatus.DoesNotExist:
            return JsonResponse({
                'error': 'Job not found'
            }, status=404)
        except Exception as e:
            logger.error(f"Error cancelling job {job_id}: {str(e)}")
            return JsonResponse({
                'error': f'Failed to cancel job: {str(e)}'
            }, status=500)

    def get_client_ip(self, request):
        """Get client IP address from request."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


class JiraJobPollingView(View):
    """
    API endpoint for polling job status (optimized for frequent polling).
    """

    def get(self, request, job_id):
        """Get lightweight job status for polling."""
        try:
            # Verify job exists (removed IP restriction to allow polling any job)
            job = JiraJobStatus.objects.get(job_id=job_id)

            # Get lightweight status
            is_running = job_id in background_service.get_running_jobs()

            return JsonResponse({
                'job_id': str(job.job_id),
                'status': job.status,
                'progress_percentage': job.progress_percentage,
                'total_items_num': job.total_items_num,
                'processed_items_num': job.processed_items_num,
                'successful_items_num': job.successful_items_num,
                'failed_items_num': job.failed_items_num,
                'updated_at': job.updated_at.isoformat(),
                'is_running': is_running,
                'is_complete': job.status in ['completed', 'failed', 'partial_pass']
            })

        except JiraJobStatus.DoesNotExist:
            return JsonResponse({
                'error': 'Job not found'
            }, status=404)
        except Exception as e:
            logger.error(f"Error polling job {job_id}: {str(e)}")
            return JsonResponse({
                'error': f'Failed to get job status: {str(e)}'
            }, status=500)

    def get_client_ip(self, request):
        """Get client IP address from request."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


class JiraTestSetCreationStatusView(View):
    """
    API endpoint for getting test set creation status details.
    """

    def get(self, request, job_id):
        """Get test set creation status for a job."""
        try:
            # Verify job exists (removed IP restriction to allow viewing any job's test set status)
            job = JiraJobStatus.objects.get(job_id=job_id)

            # Get query parameters
            test_set_key = request.GET.get('test_set_key')
            status = request.GET.get('status')
            stage = request.GET.get('stage')

            # Build query
            queryset = JiraTestSetCreationStatus.objects.filter(job=job)

            if test_set_key:
                queryset = queryset.filter(test_set_key=test_set_key)
            if status:
                queryset = queryset.filter(overall_status=status)
            if stage:
                # Filter by stage status
                stage_field = f"{stage}_status"
                if hasattr(JiraTestSetCreationStatus, stage_field):
                    queryset = queryset.filter(**{stage_field: request.GET.get('stage_status', 'success')})

            # Serialize test sets
            test_sets = []
            for test_set in queryset:
                test_sets.append({
                    'id': test_set.id,
                    'test_set_key': test_set.test_set_key,
                    'new_test_set_key': test_set.new_test_set_key,
                    'overall_status': test_set.overall_status,
                    'progress_percentage': test_set.progress_percentage,
                    'create_test_set_status': test_set.create_test_set_status,
                    'create_test_set_error': test_set.create_test_set_error,
                    'update_story_points_status': test_set.update_story_points_status,
                    'update_story_points_error': test_set.update_story_points_error,
                    'create_sub_tasks_status': test_set.create_sub_tasks_status,
                    'create_sub_tasks_error': test_set.create_sub_tasks_error,
                    'create_links_status': test_set.create_links_status,
                    'create_links_error': test_set.create_links_error,
                    'created_at': test_set.created_at.isoformat(),
                    'updated_at': test_set.updated_at.isoformat(),
                    'error_messages': test_set.error_messages,
                    'warning_messages': test_set.warning_messages
                })

            return JsonResponse({
                'job_id': str(job_id),
                'test_sets': test_sets,
                'total_count': len(test_sets)
            })

        except JiraJobStatus.DoesNotExist:
            return JsonResponse({
                'error': 'Job not found'
            }, status=404)
        except Exception as e:
            logger.error(f"Error getting test set creation status: {str(e)}")
            return JsonResponse({
                'error': f'Failed to get test set creation status: {str(e)}'
            }, status=500)

    def get_client_ip(self, request):
        """Get client IP address from request."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


class JiraFilterCriteriaView(View):
    """
    API endpoint for managing saved filter criteria.
    """

    def post(self, request):
        """Save new filter criteria."""
        try:
            data = json.loads(request.body)

            # Validate required fields
            if 'saved_name' not in data or 'filter_criteria' not in data:
                return JsonResponse({
                    'error': 'Missing required fields: saved_name, filter_criteria'
                }, status=400)

            ip_address = self.get_client_ip(request)

            # Create or update filter criteria
            filter_criteria, created = JiraFilterCriteria.objects.get_or_create(
                ip_address=ip_address,
                saved_name=data['saved_name'],
                defaults={
                    'filter_criteria': data['filter_criteria'],
                    'is_favorite': data.get('is_favorite', False)
                }
            )

            if not created:
                # Update existing filter
                filter_criteria.filter_criteria = data['filter_criteria']
                filter_criteria.is_favorite = data.get('is_favorite', filter_criteria.is_favorite)
                filter_criteria.save()

            return JsonResponse({
                'id': filter_criteria.id,
                'saved_name': filter_criteria.saved_name,
                'created': created,
                'message': 'Filter criteria saved successfully'
            }, status=201 if created else 200)

        except json.JSONDecodeError:
            return JsonResponse({
                'error': 'Invalid JSON in request body'
            }, status=400)
        except Exception as e:
            logger.error(f"Error saving filter criteria: {str(e)}")
            return JsonResponse({
                'error': f'Failed to save filter criteria: {str(e)}'
            }, status=500)

    def get(self, request, filter_id=None):
        """Get saved filter criteria for all users or specific filter criteria."""
        try:
            # Note: Previously filtered by IP address, now returning all filter criteria from database

            if filter_id is not None:
                # Get specific filter criteria (remove IP restriction to allow viewing all data)
                try:
                    filter_criteria = JiraFilterCriteria.objects.get(id=filter_id)
                    return JsonResponse({
                        'id': filter_criteria.id,
                        'saved_name': filter_criteria.saved_name,
                        'filter_criteria': filter_criteria.filter_criteria,
                        'usage_count': filter_criteria.usage_count,
                        'is_favorite': filter_criteria.is_favorite,
                        'created_at': filter_criteria.created_at.isoformat(),
                        'updated_at': filter_criteria.updated_at.isoformat(),
                        'ip_address': filter_criteria.ip_address
                    })
                except JiraFilterCriteria.DoesNotExist:
                    return JsonResponse({
                        'error': 'Filter criteria not found'
                    }, status=404)
            else:
                # Get all saved filters from all users (remove IP restriction)
                filters = JiraFilterCriteria.objects.all().order_by('-usage_count', '-updated_at')

                # Serialize filters
                saved_filters = []
                for filter_criteria in filters:
                    saved_filters.append({
                        'id': filter_criteria.id,
                        'saved_name': filter_criteria.saved_name,
                        'filter_criteria': filter_criteria.filter_criteria,
                        'usage_count': filter_criteria.usage_count,
                        'is_favorite': filter_criteria.is_favorite,
                        'created_at': filter_criteria.created_at.isoformat(),
                        'updated_at': filter_criteria.updated_at.isoformat(),
                        'ip_address': filter_criteria.ip_address
                    })

                return JsonResponse({
                    'saved_filters': saved_filters
                })

        except Exception as e:
            logger.error(f"Error getting filter criteria: {str(e)}")
            return JsonResponse({
                'error': f'Failed to get filter criteria: {str(e)}'
            }, status=500)

    def put(self, request, filter_id):
        """Update existing filter criteria."""
        try:
            data = json.loads(request.body)
            ip_address = self.get_client_ip(request)

            # Get the filter criteria
            try:
                filter_criteria = JiraFilterCriteria.objects.get(id=filter_id, ip_address=ip_address)
            except JiraFilterCriteria.DoesNotExist:
                return JsonResponse({
                    'error': 'Filter criteria not found'
                }, status=404)

            # Update fields if provided
            if 'saved_name' in data:
                filter_criteria.saved_name = data['saved_name']
            if 'filter_criteria' in data:
                filter_criteria.filter_criteria = data['filter_criteria']
            if 'is_favorite' in data:
                filter_criteria.is_favorite = data['is_favorite']

            filter_criteria.save()

            return JsonResponse({
                'id': filter_criteria.id,
                'saved_name': filter_criteria.saved_name,
                'message': 'Filter criteria updated successfully'
            })

        except json.JSONDecodeError:
            return JsonResponse({
                'error': 'Invalid JSON in request body'
            }, status=400)
        except Exception as e:
            logger.error(f"Error updating filter criteria: {str(e)}")
            return JsonResponse({
                'error': f'Failed to update filter criteria: {str(e)}'
            }, status=500)

    def delete(self, request, filter_id):
        """Delete filter criteria."""
        try:
            ip_address = self.get_client_ip(request)

            # Get the filter criteria
            try:
                filter_criteria = JiraFilterCriteria.objects.get(id=filter_id, ip_address=ip_address)
            except JiraFilterCriteria.DoesNotExist:
                return JsonResponse({
                    'error': 'Filter criteria not found'
                }, status=404)

            # Delete the filter criteria
            filter_criteria.delete()

            return JsonResponse({
                'message': 'Filter criteria deleted successfully'
            })

        except Exception as e:
            logger.error(f"Error deleting filter criteria: {str(e)}")
            return JsonResponse({
                'error': f'Failed to delete filter criteria: {str(e)}'
            }, status=500)

    def get_client_ip(self, request):
        """Get client IP address from request."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


class JiraJobSummaryView(View):
    """
    API endpoint for getting job summaries and reports.
    """

    def get(self, request, job_id):
        """Get summary of a specific job."""
        try:
            # Verify job exists (removed IP restriction to allow viewing any job summary)
            job = JiraJobStatus.objects.get(job_id=job_id)

            # Get summary
            summary = summary_service.get_job_summary(job_id)

            if summary:
                return JsonResponse(summary)
            else:
                return JsonResponse({
                    'error': 'Failed to generate job summary'
                }, status=500)

        except JiraJobStatus.DoesNotExist:
            return JsonResponse({
                'error': 'Job not found'
            }, status=404)
        except Exception as e:
            logger.error(f"Error getting job summary for {job_id}: {str(e)}")
            return JsonResponse({
                'error': f'Failed to get job summary: {str(e)}'
            }, status=500)

    def get_client_ip(self, request):
        """Get client IP address from request."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


class JiraJobReportView(View):
    """
    API endpoint for getting detailed job reports.
    """

    def get(self, request, job_id):
        """Get detailed report of a specific job."""
        try:
            # Verify job exists (removed IP restriction to allow viewing all job reports)
            job = JiraJobStatus.objects.get(job_id=job_id)

            # Get detailed report
            report = summary_service.get_detailed_report(job_id)

            if report:
                return JsonResponse(report)
            else:
                return JsonResponse({
                    'error': 'Failed to generate job report'
                }, status=500)

        except JiraJobStatus.DoesNotExist:
            return JsonResponse({
                'error': 'Job not found'
            }, status=404)
        except Exception as e:
            logger.error(f"Error getting job report for {job_id}: {str(e)}")
            return JsonResponse({
                'error': f'Failed to get job report: {str(e)}'
            }, status=500)

    def get_client_ip(self, request):
        """Get client IP address from request."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


class JiraUserSummaryView(View):
    """
    API endpoint for getting user summary statistics.
    """

    def get(self, request):
        """Get summary statistics for the current user."""
        try:
            # Get client IP
            ip_address = self.get_client_ip(request)

            # Get days parameter
            days = int(request.GET.get('days', 30))

            # Get user summary
            summary = summary_service.get_user_summary(ip_address, days)

            return JsonResponse(summary)

        except Exception as e:
            logger.error(f"Error getting user summary: {str(e)}")
            return JsonResponse({
                'error': f'Failed to get user summary: {str(e)}'
            }, status=500)

    def get_client_ip(self, request):
        """Get client IP address from request."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


class JiraSystemSummaryView(View):
    """
    API endpoint for getting system-wide summary statistics.
    """

    def get(self, request):
        """Get system-wide summary statistics."""
        try:
            # Get days parameter
            days = int(request.GET.get('days', 7))

            # Get system summary
            summary = summary_service.get_system_summary(days)

            return JsonResponse(summary)

        except Exception as e:
            logger.error(f"Error getting system summary: {str(e)}")
            return JsonResponse({
                'error': f'Failed to get system summary: {str(e)}'
            }, status=500)
