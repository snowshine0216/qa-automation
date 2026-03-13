"""
Ready for Test Defect Monitor API Views.

Provides REST API endpoints for searching, analyzing, and managing
ready-for-test defects.
"""

import json
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from qm_app.services.jira_service.ready_for_test_service import ReadyForTestService
from qm_app.services.jira_service.jira_base_service import JiraBaseService
from qm_app.utils.logger import app_logger as logger




def serialize_date(date_value):
    """
    Serialize date value - handle both datetime and string types.

    Args:
        date_value: datetime object or ISO format string

    Returns:
        ISO format string representation of the date
    """
    if isinstance(date_value, str):
        return date_value
    elif hasattr(date_value, 'isoformat'):
        return date_value.isoformat()
    else:
        return str(date_value)


@csrf_exempt
@require_http_methods(["GET"])
async def search_user_view(request):
    """
    Search for a Jira user by email address or username.

    Query Parameters:
        - query: Email address or username to search for (required)

    Returns:
        JSON response with JiraUser object serialized as:
        {
            "accountId": "...",      # Cloud only (null for Server/DC)
            "username": "...",       # Server/DC only (null for Cloud)
            "displayName": "...",
            "emailAddress": "...",
            "identifierForJql": "..." # accountId (Cloud) or username (Server/DC)
        }
        Returns null if no user is found.

    Example:
        GET /api/jira/users/search?query=john.doe@microstrategy.com
        GET /api/jira/users/search?query=jdoe
    """
    try:
        query = request.GET.get('query', '').strip()

        if not query:
            return JsonResponse({'error': 'query parameter is required'}, status=400)

        base_service = JiraBaseService()
        user = base_service.search_user(query)

        if not user:
            return JsonResponse(None, safe=False)

        # Serialize user
        user_data = {
            "accountId": user.account_id,
            "username": user.username,
            "displayName": user.display_name,
            "emailAddress": user.email_address,
            "identifierForJql": user.identifier_for_jql
        }

        return JsonResponse(user_data, safe=False)

    except Exception as e:
        logger.error(f"Error searching user: {str(e)}", exc_info=True)
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["GET"])
async def search_ready_defects_view(request):
    """
    Search for ready-for-test defects.

    Query Parameters:
        - assignee: Assignee identifier (accountId for Cloud, username for Server/DC)
                    Use 'currentUser()' for current user (default: currentUser())
        - ready_state: Ready State value ('Yes' or 'No', default: 'Yes')
        - use_cache: Whether to use cached results (default: true)

    Returns:
        JSON response with DefectSearchResult
    """
    try:
        assignee = request.GET.get('assignee', 'currentUser()')
        ready_state = request.GET.get('ready_state', 'Yes')
        use_cache = request.GET.get('use_cache', 'true').lower() == 'true'

        service = ReadyForTestService()
        result = await service.search_ready_defects_async(
            assignee=assignee if assignee != 'null' else None,
            ready_state=ready_state,
            use_cache=use_cache
        )

        # Serialize result
        # Handle both datetime objects and string dates (from cache)
        defects_data = [
            {
                "issue_key": d.issue_key,
                "summary": d.summary,
                "description": d.description,
                "status": d.status,
                "assignee": d.assignee,
                "reporter": d.reporter,
                "ready_state": d.ready_state,
                "updated_date": serialize_date(d.updated_date),
                "jira_url": d.jira_url,
                "pr_urls": d.pr_urls,
                "success": d.success,
                "error_message": d.error_message
            }
            for d in result.defects
        ]

        return JsonResponse({
            "total_count": result.total_count,
            "defects": defects_data,
            "jql_query": result.jql_query,
            "search_timestamp": serialize_date(result.search_timestamp),
            "cache_hit": result.cache_hit
        })

    except Exception as e:
        logger.error(f"Error searching ready defects: {str(e)}", exc_info=True)
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
async def analyze_defect_view(request):
    """
    Analyze a single defect.

    Request Body:
        {
            "issue_key": "BCVE-5106",
            "use_cache": true
        }

    Returns:
        JSON response with DefectAnalysis
    """
    try:
        data = json.loads(request.body)
        issue_key = data.get('issue_key')
        use_cache = data.get('use_cache', True)

        if not issue_key:
            return JsonResponse({'error': 'issue_key is required'}, status=400)

        service = ReadyForTestService()
        analysis = await service.analyze_defect_async(
            issue_key=issue_key,
            use_cache=use_cache
        )

        # Serialize analysis
        analysis_data = {
            "issue_key": analysis.issue_key,
            "summary": analysis.summary,
            "fix_summary": analysis.fix_summary,
            "fix_details": analysis.fix_details,
            "influence_summary": analysis.influence_summary,
            "influenced_areas": analysis.influenced_areas,
            "test_suggestions": analysis.test_suggestions,
            "test_focus_areas": analysis.test_focus_areas,
            "pr_count": analysis.pr_count,
            "comment_count": analysis.comment_count,
            "success": analysis.success,
            "error_message": analysis.error_message,
            "timestamp": serialize_date(analysis.timestamp)
        }

        return JsonResponse(analysis_data)

    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    except Exception as e:
        logger.error(f"Error analyzing defect: {str(e)}", exc_info=True)
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
async def analyze_defects_batch_view(request):
    """
    Analyze multiple defects in parallel.

    Request Body:
        {
            "issue_keys": ["BCVE-5106", "BCVE-5107"],
            "use_cache": true
        }

    Returns:
        JSON response with list of DefectAnalysis
    """
    try:
        data = json.loads(request.body)
        issue_keys = data.get('issue_keys', [])
        use_cache = data.get('use_cache', True)

        if not issue_keys:
            return JsonResponse({'error': 'issue_keys is required'}, status=400)

        service = ReadyForTestService()
        analyses = await service.analyze_defects_batch_async(
            issue_keys=issue_keys,
            use_cache=use_cache
        )

        # Serialize analyses
        analyses_data = [
            {
                "issue_key": a.issue_key,
                "summary": a.summary,
                "fix_summary": a.fix_summary,
                "fix_details": a.fix_details,
                "influence_summary": a.influence_summary,
                "influenced_areas": a.influenced_areas,
                "test_suggestions": a.test_suggestions,
                "test_focus_areas": a.test_focus_areas,
                "pr_count": a.pr_count,
                "comment_count": a.comment_count,
                "success": a.success,
                "error_message": a.error_message,
                "timestamp": serialize_date(a.timestamp)
            }
            for a in analyses
        ]

        return JsonResponse({"analyses": analyses_data})

    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    except Exception as e:
        logger.error(f"Error analyzing defects batch: {str(e)}", exc_info=True)
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
async def mark_defect_done_view(request):
    """
    Mark a defect as Done.

    Request Body:
        {
            "issue_key": "BCVE-5106",
            "test_summary": "Verified fix in staging",
            "test_results": "All test cases passed"
        }

    Returns:
        JSON response with DefectUpdateResult
    """
    try:
        from qm_app.services.jira_service.jira_update_service import JiraUpdateService

        data = json.loads(request.body)
        issue_key = data.get('issue_key')
        test_summary = data.get('test_summary', '')
        test_results = data.get('test_results', '')

        if not issue_key:
            return JsonResponse({'error': 'issue_key is required'}, status=400)

        update_service = JiraUpdateService()
        result = await update_service.mark_defect_done_async(
            issue_key=issue_key,
            test_summary=test_summary,
            test_results=test_results
        )

        # Serialize result
        result_data = {
            "issue_key": result.issue_key,
            "operation": result.operation,
            "success": result.success,
            "status_updated": result.status_updated,
            "comment_added": result.comment_added,
            "error_message": result.error_message,
            "timestamp": serialize_date(result.timestamp)
        }

        return JsonResponse(result_data)

    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    except Exception as e:
        logger.error(f"Error marking defect as done: {str(e)}", exc_info=True)
        return JsonResponse({'error': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
async def reopen_defect_view(request):
    """
    Reopen a defect.

    Request Body:
        {
            "issue_key": "BCVE-5106",
            "reason": "Issue still reproduces",
            "next_steps": "Investigate further",
            "reassign_to_previous": true  # Use assignee history to find previous assignee
        }

    Returns:
        JSON response with DefectUpdateResult
    """
    try:
        from qm_app.services.jira_service.jira_update_service import JiraUpdateService

        data = json.loads(request.body)
        issue_key = data.get('issue_key')
        reason = data.get('reason', '')
        next_steps = data.get('next_steps', '')
        reassign_to_previous = data.get('reassign_to_previous', True)

        if not issue_key:
            return JsonResponse({'error': 'issue_key is required'}, status=400)

        update_service = JiraUpdateService()
        result = await update_service.reopen_defect_async(
            issue_key=issue_key,
            reason=reason,
            next_steps=next_steps,
            reassign_to_previous=reassign_to_previous
        )

        # Serialize result
        result_data = {
            "issue_key": result.issue_key,
            "operation": result.operation,
            "success": result.success,
            "status_updated": result.status_updated,
            "comment_added": result.comment_added,
            "assignee_updated": result.assignee_updated,
            "ready_state_updated": result.ready_state_updated,
            "error_message": result.error_message,
            "timestamp": serialize_date(result.timestamp)
        }

        return JsonResponse(result_data)

    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    except Exception as e:
        logger.error(f"Error reopening defect: {str(e)}", exc_info=True)
        return JsonResponse({'error': str(e)}, status=500)
