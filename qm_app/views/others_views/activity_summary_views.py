"""
Activity Summary Views

Provides:
- Activity Summary page view
- Team Members API endpoint

Design Reference: ACTIVITY_SUMMARY_UI_TDD_PLAN.md Section 1.3, Section 9
"""

import yaml
from pathlib import Path
from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_http_methods
import logging

logger = logging.getLogger(__name__)

# Path to team_owner.yaml configuration
TEAM_OWNER_FILE = Path(settings.BASE_DIR) / 'config' / 'team_owner.yaml'


def activity_summary_page(request):
    """
    Render the Activity Summary page.
    Public access - no authentication required.
    """
    return render(request, 'others/activity_summary.html', {
        'current_section': 'others',
        'page_title': 'Activity Summary'
    })


@require_http_methods(["GET"])
def get_team_members(request):
    """
    API endpoint to get team members with email and github_user mapping.

    Returns team member list from team_owner.yaml:
    {
        "members": [
            {
                "name": "Xue, Yin",
                "email": "xuyin@microstrategy.com",
                "github_user": "xuyin_mstr"
            }
        ]
    }

    Public access - no authentication required.
    """
    try:
        members = _load_team_members()

        return JsonResponse({
            'success': True,
            'members': members,
            'count': len(members)
        })

    except FileNotFoundError:
        logger.error(f"Team owner file not found: {TEAM_OWNER_FILE}")
        return JsonResponse({
            'success': False,
            'error': 'Team configuration file not found',
            'members': []
        }, status=500)

    except yaml.YAMLError as e:
        logger.error(f"Error parsing team owner YAML: {e}")
        return JsonResponse({
            'success': False,
            'error': 'Error parsing team configuration',
            'members': []
        }, status=500)

    except Exception as e:
        logger.error(f"Error loading team members: {e}")
        return JsonResponse({
            'success': False,
            'error': str(e),
            'members': []
        }, status=500)


def _load_team_members():
    """
    Load team members from team_owner.yaml file.

    Returns:
        List[Dict]: List of team members with name, email, github_user
    """
    if not TEAM_OWNER_FILE.exists():
        raise FileNotFoundError(f"Team owner file not found: {TEAM_OWNER_FILE}")

    with open(TEAM_OWNER_FILE, 'r', encoding='utf-8') as f:
        team_data = yaml.safe_load(f)

    if not team_data:
        return []

    # Filter and format team members
    members = []
    for member in team_data:
        # Skip members with "Out of Office" status
        status = member.get('status', '')
        if status == 'Out of Office':
            continue

        # Extract required fields
        member_info = {
            'name': member.get('name', ''),
            'email': member.get('email', ''),
            'github_user': member.get('github_user', '')
        }

        # Only include if both email and name are present
        if member_info['name'] and member_info['email']:
            members.append(member_info)

    # Sort by name
    members.sort(key=lambda x: x['name'])

    return members
