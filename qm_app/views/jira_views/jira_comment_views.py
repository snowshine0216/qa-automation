"""
Jira Comment API Views.
Provides REST API endpoints for adding comments to Jira issues.
"""

import json
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.views import View
from rest_framework import serializers

from qm_app.services.jira_service.jira_update_service import JiraUpdateService
from qm_app.utils.logger import app_logger as logger


class CommentItemSerializer(serializers.Serializer):
    """Serializer for individual comment item."""
    issue_key = serializers.CharField(
        required=True,
        allow_blank=False,
        max_length=50,
        help_text="Jira issue key (e.g., 'BCVE-5106')"
    )
    comment_body = serializers.CharField(
        required=True,
        allow_blank=False,
        help_text="Comment text to add to the issue"
    )

    def validate_issue_key(self, value):
        """Validate issue key format."""
        if not value or not value.strip():
            raise serializers.ValidationError("Issue key cannot be empty")
        # Basic validation for Jira key format (PROJECT-NUMBER)
        if '-' not in value:
            raise serializers.ValidationError(
                "Issue key must be in format 'PROJECT-NUMBER' (e.g., 'BCVE-5106')"
            )
        return value.strip()

    def validate_comment_body(self, value):
        """Validate comment body."""
        if not value or not value.strip():
            raise serializers.ValidationError("Comment body cannot be empty")
        return value.strip()


class CommentRequestSerializer(serializers.Serializer):
    """Serializer for batch comment request."""
    comments = serializers.ListField(
        child=CommentItemSerializer(),
        required=True,
        allow_empty=False,
        max_length=50,
        help_text="List of comments to add (max 50 per request)"
    )

    def validate_comments(self, value):
        """Validate comments list."""
        if not value:
            raise serializers.ValidationError("Comments list cannot be empty")
        if len(value) > 50:
            raise serializers.ValidationError(
                "Maximum 50 comments allowed per request"
            )
        return value


@method_decorator(csrf_exempt, name='dispatch')
class JiraBatchCommentView(View):
    """
    API endpoint for adding comments to multiple Jira issues in batch.

    POST /api/jira/comments/batch/

    Request body:
    {
        "comments": [
            {"issue_key": "BCVE-5106", "comment_body": "Analysis complete"},
            {"issue_key": "BCVE-5107", "comment_body": "Issue resolved"}
        ]
    }

    Response:
    {
        "success": true,
        "total": 2,
        "successful": 2,
        "failed": 0,
        "results": {
            "BCVE-5106": true,
            "BCVE-5107": true
        }
    }
    """

    async def post(self, request):
        """Add comments to multiple Jira issues."""
        try:
            # Parse request body
            try:
                data = json.loads(request.body)
            except json.JSONDecodeError:
                return JsonResponse({
                    'error': 'Invalid JSON in request body'
                }, status=400)

            # Validate request data
            serializer = CommentRequestSerializer(data=data)
            if not serializer.is_valid():
                return JsonResponse({
                    'error': 'Validation failed',
                    'details': serializer.errors
                }, status=400)

            validated_data = serializer.validated_data
            comments_data = validated_data['comments']

            # Convert to list of tuples for service method
            comments = [
                (item['issue_key'], item['comment_body'])
                for item in comments_data
            ]

            logger.info(
                f"Batch comment request received for {len(comments)} issues"
            )

            # Call service method
            jira_update_service = JiraUpdateService()
            results = await jira_update_service.add_comment_batch_async(comments)

            # Calculate statistics
            total = len(results)
            successful = sum(1 for success in results.values() if success)
            failed = total - successful

            # Prepare response
            response_data = {
                'success': failed == 0,
                'total': total,
                'successful': successful,
                'failed': failed,
                'results': results
            }

            # Add failure details if any
            if failed > 0:
                failed_issues = [
                    issue_key for issue_key, success in results.items()
                    if not success
                ]
                response_data['failed_issues'] = failed_issues

            logger.info(
                f"Batch comment completed: {successful}/{total} successful"
            )

            return JsonResponse(response_data)

        except Exception as e:
            logger.error(
                f"Error processing batch comment request: {str(e)}",
                exc_info=True
            )
            return JsonResponse({
                'error': f'Failed to process batch comment request: {str(e)}'
            }, status=500)

    def get_client_ip(self, request):
        """Get client IP address from request."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip
