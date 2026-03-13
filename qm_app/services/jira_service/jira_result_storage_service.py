"""
Jira Activity Result Storage Service

Thin wrapper around SharedResultStorageService with Jira-specific configuration.
Follows DRY principles by reusing shared storage infrastructure.

Usage:
    from qm_app.services.jira_service.jira_result_storage_service import (
        get_jira_result_storage_service
    )
    
    storage = get_jira_result_storage_service()
    
    # Store result and get reference (or inline result)
    stored_ref = storage.store_result_if_large(
        task_id='550e8400-...',
        result_dict={...}
    )

Design Reference: 05_API_IMPLEMENTATION_TDD_PLAN.md Section 6.2
"""

from typing import Optional

from qm_app.services.storage.result_storage_service import (
    SharedResultStorageService,
    ResultStorageConfig,
    StoredResultReference  # Re-export for convenience
)
from qm_app.utils.logger import app_logger as logger


# Re-export for backward compatibility
__all__ = ['get_jira_result_storage_service', 'StoredResultReference']


def _get_jira_storage_config() -> ResultStorageConfig:
    """
    Load Jira-specific result storage configuration from YAML.

    Returns:
        ResultStorageConfig with Jira-specific settings
    """
    from qm_app.services.configuration_service import ConfigurationService

    config_service = ConfigurationService()
    config = config_service.get_config('jira_service')
    api_config = config.get('activity_summary_api', {})
    storage_config = api_config.get('result_storage', {})

    return ResultStorageConfig.from_yaml_section(
        storage_config,
        prefix='jira-activity-results'
    )


# Singleton instance
_storage_service_instance: Optional[SharedResultStorageService] = None


def get_jira_result_storage_service() -> SharedResultStorageService:
    """
    Get singleton instance of Jira result storage service.

    Uses shared storage service with Jira-specific configuration.

    Returns:
        SharedResultStorageService configured for Jira activity results
    """
    global _storage_service_instance
    if _storage_service_instance is None:
        config = _get_jira_storage_config()
        _storage_service_instance = SharedResultStorageService(config)
        logger.info(
            f"Initialized Jira result storage: bucket={config.bucket}, "
            f"max_inline={config.max_inline_size_kb}KB"
        )
    return _storage_service_instance
