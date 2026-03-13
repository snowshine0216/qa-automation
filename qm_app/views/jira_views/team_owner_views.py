from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.exceptions import ValidationError
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.db import transaction

from qm_app.models.customer_defect_service_model import TeamOwner
from qm_app.services.team_owner import get_team_owner_service
from qm_app.utils.logger import app_logger as logger


# Initialize team owner service
team_owner_service = get_team_owner_service()


# ============================================================================
# Helper Functions
# ============================================================================

def validate_json_body(request):
    """Validate and parse JSON request body."""
    import json
    try:
        if not request.body:
            raise ValidationError("Request body is empty")
        data = json.loads(request.body)
        return data
    except json.JSONDecodeError as e:
        raise ValidationError(f"Invalid JSON: {str(e)}")


def create_error_response(message: str, status_code: int = 400) -> JsonResponse:
    """Create standardized error response."""
    return JsonResponse({'success': False, 'error': message}, status=status_code)


def create_success_response(data: dict, status_code: int = 200) -> JsonResponse:
    """Create standardized success response."""
    return JsonResponse({'success': True, **data}, status=status_code)


# ============================================================================
# Team Owner Management Endpoints (YAML-based)
# ============================================================================

@api_view(['GET'])
@permission_classes([AllowAny])
def list_team_owners(request):
    """
    List all team owners from YAML configuration.

    GET /api/jira/customer-defects/owners

    Query Parameters:
    - active_only: Filter available owners only, excludes OOO (default: true)
    - search: Search by name or email (optional)

    Response:
    {
        "success": true,
        "total": 7,
        "owners": [
            {
                "name": "Shuai, Xiong",
                "email": "sxiong@strategy.com",
                "features": ["Dashboard panels", "Embedding", "Grid", "REST API"],
                "status": "active",
                "is_manager": false
            }
        ],
        "ooo_count": 2
    }
    """
    try:
        # Extract query parameters
        active_only = request.GET.get('active_only', 'true').lower() == 'true'
        search = request.GET.get('search', '').strip()

        # Get owners from YAML via TeamOwnerService
        if active_only:
            owners_list = team_owner_service.get_available_owners()
        else:
            owners_list = team_owner_service.get_all_owners()

        # Apply search filter if provided
        if search:
            owners_list = team_owner_service.search_owners(search)

        # Serialize results using TeamOwnerDTO.to_dict()
        owners = [owner.to_dict() for owner in owners_list]

        # Get OOO count for informational purposes
        ooo_owners = team_owner_service.get_out_of_office_owners()

        return create_success_response({
            'total': len(owners),
            'owners': owners,
            'ooo_count': len(ooo_owners),
            'source': 'yaml'  # Indicate data source
        })

    except Exception as e:
        logger.error(f"Error listing team owners: {e}", exc_info=True)
        return create_error_response(f"Internal server error: {str(e)}", status_code=500)


@api_view(['POST'])
@permission_classes([AllowAny])
@csrf_exempt
def create_team_owner(request):
    """
    Create a new team owner.

    POST /api/jira/customer-defects/owners

    Request Body:
    {
        "name": "John",
        "email": "john@strategy.com",
        "team_po": "Team A",
        "features": ["Feature 1", "Feature 2"],
        "is_active": true
    }

    Response:
    {
        "success": true,
        "owner": {
            "id": 8,
            "name": "John",
            "email": "john@strategy.com",
            "team_po": "Team A",
            "features": ["Feature 1", "Feature 2"],
            "is_active": true,
            "created_at": "2025-11-07T10:00:00Z",
            "updated_at": "2025-11-07T10:00:00Z"
        }
    }
    """
    try:
        data = validate_json_body(request)

        # Validate required fields
        required_fields = ['name', 'email', 'team_po', 'features']
        missing_fields = [f for f in required_fields if f not in data]
        if missing_fields:
            return create_error_response(f"Missing required fields: {missing_fields}")

        # Validate features is a list
        if not isinstance(data['features'], list):
            return create_error_response("Features must be a list")

        # Create team owner
        with transaction.atomic():
            owner = TeamOwner.objects.create(
                name=data['name'],
                email=data['email'],
                team_po=data['team_po'],
                features=data['features'],
                is_active=data.get('is_active', True)
            )

        logger.info(f"Created team owner: {owner.name} ({owner.id})")

        return create_success_response({
            'owner': {
                'id': owner.id,
                'name': owner.name,
                'email': owner.email,
                'team_po': owner.team_po,
                'features': owner.features,
                'is_active': owner.is_active,
                'created_at': owner.created_at.isoformat(),
                'updated_at': owner.updated_at.isoformat()
            }
        }, status_code=201)

    except ValidationError as e:
        return create_error_response(str(e))
    except Exception as e:
        logger.error(f"Error creating team owner: {e}", exc_info=True)
        if 'unique constraint' in str(e).lower():
            return create_error_response("Owner with this name already exists", status_code=409)
        return create_error_response(f"Internal server error: {str(e)}", status_code=500)


@api_view(['GET', 'PUT', 'DELETE'])
@permission_classes([AllowAny])
@csrf_exempt
def manage_team_owner(request, owner_id):
    """
    Get, update, or delete a specific team owner.

    GET /api/jira/customer-defects/owners/{owner_id}
    Response: Owner details

    PUT /api/jira/customer-defects/owners/{owner_id}
    Request Body: Fields to update
    Response: Updated owner details

    DELETE /api/jira/customer-defects/owners/{owner_id}
    Response: Success confirmation
    """
    try:
        # Get owner
        try:
            owner = TeamOwner.objects.get(id=owner_id)
        except TeamOwner.DoesNotExist:
            return create_error_response(f"Owner with ID {owner_id} not found", status_code=404)

        if request.method == 'GET':
            # Return owner details
            return create_success_response({
                'owner': {
                    'id': owner.id,
                    'name': owner.name,
                    'email': owner.email,
                    'team_po': owner.team_po,
                    'features': owner.features,
                    'is_active': owner.is_active,
                    'created_at': owner.created_at.isoformat(),
                    'updated_at': owner.updated_at.isoformat()
                }
            })

        elif request.method == 'PUT':
            # Update owner
            data = validate_json_body(request)

            with transaction.atomic():
                if 'name' in data:
                    owner.name = data['name']
                if 'email' in data:
                    owner.email = data['email']
                if 'team_po' in data:
                    owner.team_po = data['team_po']
                if 'features' in data:
                    if not isinstance(data['features'], list):
                        return create_error_response("Features must be a list")
                    owner.features = data['features']
                if 'is_active' in data:
                    owner.is_active = data['is_active']

                owner.save()

            logger.info(f"Updated team owner: {owner.name} ({owner.id})")

            # TODO: Invalidate owner context cache
            # service = DefectOwnerAssignmentService()
            # await service.invalidate_owner_context_cache()

            return create_success_response({
                'owner': {
                    'id': owner.id,
                    'name': owner.name,
                    'email': owner.email,
                    'team_po': owner.team_po,
                    'features': owner.features,
                    'is_active': owner.is_active,
                    'created_at': owner.created_at.isoformat(),
                    'updated_at': owner.updated_at.isoformat()
                }
            })

        elif request.method == 'DELETE':
            # Delete owner
            owner_name = owner.name
            owner.delete()

            logger.info(f"Deleted team owner: {owner_name} ({owner_id})")

            return create_success_response({
                'message': f'Team owner {owner_name} deleted successfully'
            })

    except ValidationError as e:
        return create_error_response(str(e))
    except Exception as e:
        logger.error(f"Error managing team owner: {e}", exc_info=True)
        return create_error_response(f"Internal server error: {str(e)}", status_code=500)


# ============================================================================
# YAML-based Team Owner Endpoints (New)
# ============================================================================

@api_view(['GET'])
@permission_classes([AllowAny])
def get_team_owner_by_name(request, owner_name):
    """
    Get a specific team owner by name from YAML configuration.

    GET /api/jira/customer-defects/owners/name/{owner_name}

    Response:
    {
        "success": true,
        "owner": {
            "name": "Shuai, Xiong",
            "email": "sxiong@strategy.com",
            "features": ["Dashboard panels", "Embedding"],
            "status": "active",
            "is_manager": false
        }
    }
    """
    try:
        owner = team_owner_service.get_owner_by_name(owner_name)

        if not owner:
            return create_error_response(f"Owner '{owner_name}' not found", status_code=404)

        return create_success_response({
            'owner': owner.to_dict()
        })

    except Exception as e:
        logger.error(f"Error getting team owner by name: {e}", exc_info=True)
        return create_error_response(f"Internal server error: {str(e)}", status_code=500)


@api_view(['POST'])
@permission_classes([AllowAny])
@csrf_exempt
def reload_team_owners(request):
    """
    Reload team owners from YAML configuration.

    POST /api/jira/customer-defects/owners/reload

    This endpoint reloads the team_owner.yaml configuration and
    invalidates related caches.

    Response:
    {
        "success": true,
        "message": "Team owners reloaded successfully",
        "total": 7,
        "available": 5,
        "ooo": 2
    }
    """
    try:
        # Reload configuration
        team_owner_service.reload_config()

        # Get updated counts
        all_owners = team_owner_service.get_all_owners()
        available_owners = team_owner_service.get_available_owners()
        ooo_owners = team_owner_service.get_out_of_office_owners()

        logger.info(f"Reloaded team owners: {len(all_owners)} total, {len(available_owners)} available, {len(ooo_owners)} OOO")

        return create_success_response({
            'message': 'Team owners reloaded successfully',
            'total': len(all_owners),
            'available': len(available_owners),
            'ooo': len(ooo_owners)
        })

    except Exception as e:
        logger.error(f"Error reloading team owners: {e}", exc_info=True)
        return create_error_response(f"Internal server error: {str(e)}", status_code=500)


@api_view(['GET'])
@permission_classes([AllowAny])
def get_team_owner_by_github_user(request, github_user):
    """
    Get a specific team owner by GitHub username from YAML configuration.

    GET /api/jira/customer-defects/owners/github/{github_user}

    Response:
    {
        "success": true,
        "owner": {
            "name": "Yaoli, Li",
            "email": "yaolli@microstrategy.com",
            "github_user": "yaolli_mstr",
            "features": ["Transaction", "Backend features", "Custom Crash"],
            "status": "active",
            "is_manager": false
        }
    }

    Error Response (404):
    {
        "success": false,
        "error": "Owner not found",
        "github_user": "unknown_user"
    }
    """
    try:
        owner = team_owner_service.get_owner_by_github_user(github_user)

        if not owner:
            return JsonResponse({
                'success': False,
                'error': 'Owner not found',
                'github_user': github_user
            }, status=404)

        return create_success_response({
            'owner': owner.to_dict()
        })

    except Exception as e:
        logger.error(f"Error getting team owner by GitHub user: {e}", exc_info=True)
        return create_error_response(f"Internal server error: {str(e)}", status_code=500)


@api_view(['GET'])
@permission_classes([AllowAny])
def get_team_manager(request):
    """
    Get the designated team manager from YAML configuration.

    GET /api/jira/customer-defects/owners/manager

    Response:
    {
        "success": true,
        "manager": {
            "name": "Lingping, Zhu",
            "email": "lizhu@strategy.com",
            "features": ["iOS App", "Other features"],
            "status": "active",
            "is_manager": true
        }
    }
    """
    try:
        manager = team_owner_service.get_manager()

        if not manager:
            return create_error_response("No manager configured in team_owner.yaml", status_code=404)

        return create_success_response({
            'manager': manager.to_dict()
        })

    except Exception as e:
        logger.error(f"Error getting team manager: {e}", exc_info=True)
        return create_error_response(f"Internal server error: {str(e)}", status_code=500)


@api_view(['GET'])
@permission_classes([AllowAny])
def get_owners_by_repo(request, repo_name):
    """
    Get all team owners responsible for a specific repository.

    GET /api/jira/customer-defects/owners/repo/{repo_name}

    Path Parameter:
    - repo_name: Repository name in URL-encoded 'org/repo' format
                 (e.g., 'mstr-kiai%2Fweb-dossier')

    Response (200):
    {
        "success": true,
        "repository": "mstr-kiai/web-dossier",
        "owners": [
            {
                "name": "Yaoli, Li",
                "email": "yaolli@microstrategy.com",
                "github_user": "yaolli_mstr",
                "github_repos": ["mstr-tech/Yati", "mstr-kiai/web-dossier", ...],
                "features": ["Transaction", "Backend features"],
                "status": "active",
                "is_manager": false
            }
        ],
        "total": 1
    }

    Response (404):
    {
        "success": false,
        "error": "No owners found for repository",
        "repository": "unknown/repo"
    }
    """
    try:
        # URL decode is handled by Django automatically via <path:repo_name>
        owners = team_owner_service.get_owners_by_repo(repo_name)

        if not owners:
            return JsonResponse({
                'success': False,
                'error': 'No owners found for repository',
                'repository': repo_name
            }, status=404)

        return create_success_response({
            'repository': repo_name,
            'owners': [owner.to_dict() for owner in owners],
            'total': len(owners)
        })

    except Exception as e:
        logger.error(f"Error getting owners by repo: {e}", exc_info=True)
        return create_error_response(f"Internal server error: {str(e)}", status_code=500)


@api_view(['GET'])
@permission_classes([AllowAny])
def get_all_repos(request):
    """
    Get all unique repositories across all team owners.

    GET /api/jira/customer-defects/owners/repos

    Query Parameters:
    - deduplicate: Whether to deduplicate repos (default: true)

    Response (200):
    {
        "success": true,
        "repositories": [
            "mstr-kiai/android-dossier",
            "mstr-kiai/biweb",
            "mstr-kiai/dossier-mobile",
            "mstr-kiai/quality-tool-suite",
            "mstr-kiai/web-dossier",
            "mstr-kiai/workstation-automation",
            "mstr-tech/android-test",
            "mstr-tech/application_jenkins_configfile",
            "mstr-tech/mobile-test-automation",
            "mstr-tech/VizTestAutomation",
            "mstr-tech/Yati"
        ],
        "total": 11
    }
    """
    try:
        # Extract query parameter
        deduplicate = request.GET.get('deduplicate', 'true').lower() == 'true'

        repos = team_owner_service.get_all_repos(deduplicate=deduplicate)

        return create_success_response({
            'repositories': repos,
            'total': len(repos)
        })

    except Exception as e:
        logger.error(f"Error getting all repos: {e}", exc_info=True)
        return create_error_response(f"Internal server error: {str(e)}", status_code=500)


# ============================================================================
# Batch Operations Endpoints
# ============================================================================

@api_view(['POST'])
@permission_classes([AllowAny])
@csrf_exempt
def batch_reassign_owners(request):
    """
    Batch reassign owners for multiple defects.

    POST /api/jira/customer-defects/defects/batch-reassign

    Request Body:
    {
        "issue_keys": ["PROJ-1", "PROJ-2", "PROJ-3"],
        "use_llm": true,  // Use LLM for assignment (default: true)
        "owner_id": 1  // Manually assign to specific owner (overrides use_llm)
    }

    Response:
    {
        "success": true,
        "total": 3,
        "succeeded": 2,
        "failed": 1,
        "details": [
            {
                "issue_key": "PROJ-1",
                "status": "success",
                "owner": {"id": 1, "name": "Shuai"},
                "confidence": 0.95
            },
            {
                "issue_key": "PROJ-2",
                "status": "success",
                "owner": {"id": 2, "name": "Yaoli"},
                "confidence": 0.88
            },
            {
                "issue_key": "PROJ-3",
                "status": "failed",
                "error": "Issue not found"
            }
        ]
    }
    """
    try:
        data = validate_json_body(request)

        # Validate required fields
        if 'issue_keys' not in data:
            return create_error_response("Missing required field: issue_keys")

        issue_keys = data['issue_keys']
        if not isinstance(issue_keys, list) or not issue_keys:
            return create_error_response("issue_keys must be a non-empty list")

        use_llm = data.get('use_llm', True)
        owner_id = data.get('owner_id', None)

        # Validate owner_id if provided
        if owner_id:
            try:
                TeamOwner.objects.get(id=owner_id)
            except TeamOwner.DoesNotExist:
                return create_error_response(f"Owner with ID {owner_id} not found", status_code=404)

        # TODO: Integrate with DefectOwnerAssignmentService
        logger.info(f"Batch reassigning {len(issue_keys)} defects, use_llm={use_llm}, owner_id={owner_id}")

        # Mock response
        details = []
        succeeded = 0
        failed = 0

        for key in issue_keys:
            # In production, this would call the assignment service
            if key.startswith('INVALID'):
                details.append({
                    'issue_key': key,
                    'status': 'failed',
                    'error': 'Issue not found'
                })
                failed += 1
            else:
                details.append({
                    'issue_key': key,
                    'status': 'success',
                    'owner': {'id': 1, 'name': 'Shuai'},
                    'confidence': 0.95 if use_llm else None
                })
                succeeded += 1

        return create_success_response({
            'total': len(issue_keys),
            'succeeded': succeeded,
            'failed': failed,
            'details': details
        })

    except ValidationError as e:
        return create_error_response(str(e))
    except Exception as e:
        logger.error(f"Error in batch reassignment: {e}", exc_info=True)
        return create_error_response(f"Internal server error: {str(e)}", status_code=500)
