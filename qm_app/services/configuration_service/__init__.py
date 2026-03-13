"""
Configuration Service Package

Provides centralized configuration management for loading YAML configuration files.

Usage:
    from qm_app.services.configuration_service import ConfigurationService, get_config_service
    
    # Using the singleton instance (recommended)
    config_service = get_config_service()
    
    # Or create a new instance
    config_service = ConfigurationService()
    
    # Load configuration
    analyzer_config = config_service.get_config('analyzer_config')
    
    # Get specific values
    model = config_service.get_value('analyzer_config', 'analyzer.openrouter.model')
"""

from .configuration_service import ConfigurationService, get_config_service

__all__ = ['ConfigurationService', 'get_config_service']

