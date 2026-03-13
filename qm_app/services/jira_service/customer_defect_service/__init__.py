"""
Customer Defect Service Package

This package provides services for automating customer defect workflows.

Components:
- CustomerDefectConfig: Configuration management from YAML
- CustomerDefectSearchService: Category-specific defect searches with caching
- DefectOwnerAssignmentService: LLM-based owner assignment (future)

Usage:
    from qm_app.services.jira_service.customer_defect_service import (
        CustomerDefectConfig,
        CustomerDefectSearchService
    )
    # Load configuration
    config = CustomerDefectConfig.from_default()  
    # Initialize search service
    search_service = CustomerDefectSearchService(config) 
    # Search for defects
    unscheduled = await search_service.search_unscheduled_defects_async()
"""

from .customer_defect_config import CustomerDefectConfig
from .customer_defect_search_service import CustomerDefectSearchService

__all__ = [
    'CustomerDefectConfig',
    'CustomerDefectSearchService',
]
