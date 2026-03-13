"""
Defect Details API View.

Provides endpoint for batch retrieving defect details using JiraService.
"""

from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from qm_app.services.jira_service.jira_service import JiraService
from qm_app.utils.logger import app_logger as logger


@csrf_exempt
@require_http_methods(["GET"])
async def get_defect_details_view(request):
    """
    Get detailed information for multiple defects.

    Query Parameters:
        - issue_keys: Comma-separated list of issue keys (required)
        - use_cache: Parameter accepted but not used (caching handled internally)

    Returns:
        JSON response with array of defect details:
        {
            "success": true,
            "total": 2,
            "defects": [
                {
                    "issue_key": "BCDA-6788",
                    "summary": "Issue summary",
                    "priority": "High",
                    "status": "Ready for Test",
                    "assignee": "Shuang Wang",
                    "project": "BCDA",
                    "description": "...",
                    "url": "https://jira.example.com/browse/BCDA-6788"
                }
            ]
        }

    Implementation:
        Uses batch_get_data_async() from JiraService to efficiently retrieve
        multiple issue details in parallel. Caching is handled internally by JiraService.

    Example Request:
        GET /api/jira/defect-details?issue_keys=BCDA-6788,BCED-1018
    """
    try:
        issue_keys_str = request.GET.get('issue_keys', '').strip()

        if not issue_keys_str:
            return JsonResponse({'error': 'issue_keys parameter is required'}, status=400)

        # Parse comma-separated issue keys
        issue_keys = [key.strip() for key in issue_keys_str.split(',') if key.strip()]

        if not issue_keys:
            return JsonResponse({'error': 'At least one issue key is required'}, status=400)

        # Use JiraService to batch get defect details
        # Note: batch_get_data_async doesn't support use_cache parameter
        # Caching is handled internally by JiraService
        jira_service = JiraService()
        issues = await jira_service.batch_get_data_async(
            issue_keys=issue_keys
        )

        # Serialize defect details
        # Note: batch_get_data_async returns JiraIssue objects, not dictionaries
        defects_data = []
        for issue in issues:
            # Skip None values (failed requests)
            if issue is None:
                continue

            # Access attributes directly from JiraIssue object
            defect = {
                "issue_key": issue.key or '',
                "summary": issue.summary or '',
                "priority": issue.priority or 'N/A',
                "status": issue.status or '',
                "assignee": issue.assignee or 'Unassigned',
                "project": issue.project or '',
                "description": issue.description or '',
                "url": issue.url or f"{jira_service.jira_url}/browse/{issue.key}"
            }
            defects_data.append(defect)

        return JsonResponse({
            "success": True,
            "total": len(defects_data),
            "defects": defects_data
        })

    except Exception as e:
        logger.error(f"Error getting defect details: {str(e)}", exc_info=True)
        return JsonResponse({'error': str(e)}, status=500)
