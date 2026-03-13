# File: qm_app/services/team_owner/__init__.py
"""
Team Owner Service Package

Provides centralized team owner operations for YAML-based team owner configuration.

Usage:
    from qm_app.services.team_owner import TeamOwnerService, TeamOwnerDTO, OwnerStatus
    
    # Using the service
    service = TeamOwnerService()
    
    # Get available owners (excludes Out of Office)
    available_owners = service.get_available_owners()
    
    # Get formatted context for LLM prompts
    owner_context = service.format_owners_for_prompt()
    
    # Get manager for OOO fallback
    manager = service.get_manager()
"""

from qm_app.services.team_owner.team_owner_service import TeamOwnerService, get_team_owner_service
from qm_app.services.team_owner.models import TeamOwnerDTO, OwnerStatus

__all__ = [
    'TeamOwnerService',
    'get_team_owner_service',
    'TeamOwnerDTO',
    'OwnerStatus'
]
