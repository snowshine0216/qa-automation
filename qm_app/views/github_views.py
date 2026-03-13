"""
GitHub API endpoints for auto-approving pull requests.

This module provides API endpoints for GitHub PR auto-approval functionality,
allowing Jenkins or other external services to trigger PR processing.
"""

import json
from django.http import JsonResponse, HttpResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt

from qm_app.services.github_service.github_auto_approve_service import (
    GitHubAutoApproveService
)
from qm_app.utils.logger import app_logger as logger


@csrf_exempt
@require_http_methods(["POST"])
async def process_open_prs(request):
    """
    Async API endpoint to process open PRs for auto-approval.
    
    This async view uses the async service method for optimal performance,
    processing multiple repositories and PRs concurrently.
    
    This endpoint can be called from Jenkins or other external services
    to trigger automatic PR approval processing for all configured repositories.
    
    Args:
        request: The Django request object
        
    Returns:
        JsonResponse with processing results:
        {
            "success": true,
            "message": "Processed 10 PRs",
            "results": [
                {
                    "repo": "owner/repo",
                    "pr_number": 123,
                    "pr_title": "PR Title",
                    "pr_author": "username",
                    "success": true,
                    "message": "PR auto-approved successfully",
                    ...
                }
            ],
            "summary": {
                "total_processed": 10,
                "approved": 5,
                "skipped": 3,
                "already_approved": 1,
                "failed": 1
            }
        }
    """
    logger.info("API request received: Process open PRs")
    
    try:
        github_service = GitHubAutoApproveService()
        results = await github_service.process_open_prs_async()
        
        # Convert ApprovalResult dataclasses to dictionaries for JSON response
        results_dict = [result.to_dict() for result in results]
        
        # Calculate summary statistics
        approved = sum(1 for r in results if r.is_approved())
        skipped = sum(1 for r in results if r.skipped)
        failed = sum(1 for r in results if not r.success and not r.skipped)
        already_approved = sum(1 for r in results if r.already_approved)
        
        response_data = {
            "success": True,
            "message": f"Processed {len(results)} PRs",
            "results": results_dict,
            "summary": {
                "total_processed": len(results),
                "approved": approved,
                "skipped": skipped,
                "already_approved": already_approved,
                "failed": failed
            }
        }
        
        logger.info(
            f"API response: {approved} approved, {skipped} skipped, "
            f"{already_approved} already approved, {failed} failed"
        )
        
        return JsonResponse(response_data)
        
    except Exception as e:
        logger.error(f"Error processing open PRs: {str(e)}", exc_info=True)
        return JsonResponse({
            "success": False,
            "error": f"Failed to process PRs: {str(e)}"
        }, status=500)


@csrf_exempt
@require_http_methods(["POST"])
async def github_webhook(request):
    """
    GitHub webhook handler for auto-approving PRs.
    
    Configure in GitHub: Settings > Webhooks
    Events: Pull requests (opened, reopened, synchronize)
    
    Args:
        request: The Django request object with GitHub webhook payload
        
    Returns:
        JsonResponse with processing result or status
    """
    if request.method != 'POST':
        return HttpResponse(status=405)
    
    try:
        payload = json.loads(request.body)
        action = payload.get('action')
        
        # Only process opened and reopened PRs
        if action not in ['opened', 'reopened']:
            return JsonResponse({'status': 'ignored', 'action': action})
        
        pr = payload.get('pull_request', {})
        repo = payload.get('repository', {})
        
        repo_full_name = repo.get('full_name')
        pr_number = pr.get('number')
        pr_author = pr.get('user', {}).get('login')
        
        logger.info(
            f"Webhook received: PR #{pr_number} in {repo_full_name} "
            f"by {pr_author}"
        )
        
        # Process PR for auto-approval
        github_service = GitHubAutoApproveService()
        result = await github_service.process_pull_request(
            repo_full_name=repo_full_name,
            pr_number=pr_number
        )
        
        # Convert ApprovalResult to dict for JSON response
        return JsonResponse(result.to_dict())
        
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in webhook payload: {e}", exc_info=True)
        return JsonResponse(
            {'error': 'Invalid JSON payload'},
            status=400
        )
    except Exception as e:
        logger.error(f"Error processing webhook: {e}", exc_info=True)
        return JsonResponse(
            {'error': str(e)},
            status=500
        )
