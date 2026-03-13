"""
Jira Link Defects Views.
Provides views for linking defects from features to stories.
Follows the same pattern as jira_job_views.py for consistency.
"""

import json
import threading
from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.views import View
from qm_app.services.jira_service.jira_base_service import JiraBaseService
from qm_app.services.jira_service.jira_link_defects import JiraLinkDefects
from qm_app.utils.logger import app_logger as logger


def jira_link_defects_dashboard(request):
    """Jira Link Defects dashboard page"""
    context = {
        'current_section': 'jira',
        'page_title': 'Jira Link Defects'
    }
    return render(request, 'jira/link_defects.html', context)


@method_decorator(csrf_exempt, name='dispatch')
class JiraLinkDefectsView(View):
    """Handle Jira link defects requests following jira_job_views.py pattern"""

    def get(self, request):
        """Get issue summaries for confirmation dialog"""
        try:
            story_key = request.GET.get('story_key', '').strip()
            feature_key = request.GET.get('feature_key', '').strip()

            if not story_key or not feature_key:
                return JsonResponse({'error': 'Both story_key and feature_key are required'}, status=400)

            # Use JiraBaseService to fetch issue details
            base_service = None
            try:
                base_service = JiraBaseService()

                # Fetch story details
                story_issue = base_service.get_issue_data_by_key(story_key)
                if story_issue and hasattr(story_issue, 'fields'):
                    story_summary = {
                        'key': story_key,
                        'summary': getattr(story_issue.fields, 'summary', 'Summary not available'),
                        'issue_type': getattr(story_issue.fields.issuetype, 'name', 'Unknown') if hasattr(story_issue.fields, 'issuetype') else 'Unknown',
                        'status': getattr(story_issue.fields.status, 'name', 'Unknown') if hasattr(story_issue.fields, 'status') else 'Unknown'
                    }
                else:
                    story_summary = {
                        'key': story_key,
                        'summary': 'Issue not found or access denied',
                        'issue_type': 'Unknown',
                        'status': 'Unknown'
                    }

                # Fetch feature details
                feature_issue = base_service.get_issue_data_by_key(feature_key)
                if feature_issue and hasattr(feature_issue, 'fields'):
                    feature_summary = {
                        'key': feature_key,
                        'summary': getattr(feature_issue.fields, 'summary', 'Summary not available'),
                        'issue_type': getattr(feature_issue.fields.issuetype, 'name', 'Unknown') if hasattr(feature_issue.fields, 'issuetype') else 'Unknown',
                        'status': getattr(feature_issue.fields.status, 'name', 'Unknown') if hasattr(feature_issue.fields, 'status') else 'Unknown'
                    }
                else:
                    feature_summary = {
                        'key': feature_key,
                        'summary': 'Issue not found or access denied',
                        'issue_type': 'Unknown',
                        'status': 'Unknown'
                    }

                return JsonResponse({
                    'story': story_summary,
                    'feature': feature_summary
                })

            except Exception as e:
                logger.error(f"Error fetching issue details: {str(e)}")
                return JsonResponse({
                    'story': {
                        'key': story_key,
                        'summary': 'Error fetching issue details',
                        'issue_type': 'Unknown',
                        'status': 'Unknown'
                    },
                    'feature': {
                        'key': feature_key,
                        'summary': 'Error fetching issue details',
                        'issue_type': 'Unknown',
                        'status': 'Unknown'
                    }
                })
            finally:
                # Ensure service connection is closed
                if base_service:
                    try:
                        base_service.close()
                    except Exception as e:
                        logger.warning(f"Error closing Jira service: {str(e)}")

        except Exception as e:
            logger.error(f"Error in JiraLinkDefectsView GET: {str(e)}")
            return JsonResponse({'error': str(e)}, status=500)

    def post(self, request):
        """Submit a new link defects job following jira_job_views.py pattern"""
        try:
            data = json.loads(request.body)

            # Validate required fields
            story_key = data.get('story_key', '').strip()
            feature_key = data.get('feature_key', '').strip()

            if not story_key:
                return JsonResponse({'error': 'story_key is required'}, status=400)
            if not feature_key:
                return JsonResponse({'error': 'feature_key is required'}, status=400)

            # Get client IP address
            ip_address = self.get_client_ip(request)

            # Create job record for tracking (similar to jira_job_views.py)
            link_service = JiraLinkDefects(batch_size=10, max_concurrent=5)
            job_record = link_service.create_job_record(ip_address, story_key, feature_key)

            if not job_record:
                return JsonResponse({
                    'error': 'Failed to create job record'
                }, status=500)

            job_id = str(job_record.job_id)
            logger.info(f"Created link defects job {job_id} for IP {ip_address}")

            # Start the link defects operation in background (following jira_job_views pattern)
            def run_link_operation():
                import asyncio
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)

                try:
                    # Run with job tracking
                    formatted_results, operation_result = loop.run_until_complete(
                        link_service.link_defects_with_job_tracking(
                            job_id=job_id,
                            story_key=story_key,
                            feature_key=feature_key
                        )
                    )
                    logger.info(f"Link defects operation completed for job {job_id}")

                    loop.run_until_complete(link_service.close())

                except Exception as e:
                    logger.error(f"Link defects operation failed: {str(e)}")
                    # Update job status to failed on error
                    try:
                        link_service.update_job_status(job_id, 'failed')
                        link_service.add_job_error(job_id, "OperationError", str(e))
                    except Exception as update_err:
                        logger.error(f"Failed to update job status: {str(update_err)}")
                finally:
                    loop.close()

            # Start the operation in background thread
            thread = threading.Thread(target=run_link_operation)
            thread.daemon = True
            thread.start()

            # Return job created response with job_id (similar to jira_job_views.py)
            return JsonResponse({
                'status': 'started',
                'job_id': job_id,
                'story_key': story_key,
                'feature_key': feature_key,
                'message': f'Link defects operation started for story {story_key} and feature {feature_key}'
            }, status=201)

        except json.JSONDecodeError:
            return JsonResponse({
                'error': 'Invalid JSON in request body'
            }, status=400)
        except Exception as e:
            logger.error(f"Error creating link defects job: {str(e)}")
            return JsonResponse({
                'error': f'Failed to create link defects job: {str(e)}'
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
class JiraLinkDefectsJobStatusView(View):
    """Get status of link defects jobs following jira_job_views.py pattern"""

    def get(self, request, job_id):
        """Get detailed information about a specific link defects job."""
        try:
            # Import the background service used in jira_job_views.py
            from qm_app.services.jira_service.jira_background_service import background_service

            # Get job status from background service (similar to JiraJobDetailView)
            job_data = background_service.get_job_status(job_id)

            if job_data:
                return JsonResponse(job_data)
            else:
                return JsonResponse({
                    'error': 'Job not found'
                }, status=404)

        except Exception as e:
            logger.error(f"Error getting link defects job status: {str(e)}")
            return JsonResponse({
                'error': f'Failed to get job status: {str(e)}'
            }, status=500)
