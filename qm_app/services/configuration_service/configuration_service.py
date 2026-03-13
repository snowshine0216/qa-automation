"""
Configuration Service

Provides centralized configuration management for loading YAML configuration files
from the config directory. Supports caching, validation, and error handling.

Usage:
    from qm_app.services.configuration_service.configuration_service import ConfigurationService   
    # Get configuration instance
    config_service = ConfigurationService()
    # Load a specific configuration file
    analyzer_config = config_service.get_config('analyzer_config')
    # Access nested configuration values
    openrouter_model = config_service.get_value('analyzer_config', 'analyzer.openrouter.model')
    # Reload configuration (bypasses cache)
    config_service.reload_config('analyzer_config')
"""

import os
import yaml
import logging
from pathlib import Path
from typing import Any, Dict, Optional, List
import django

# Try to import Django settings and logger
try:
    from django.conf import settings
    from qm_app.utils.logger import app_logger as logger
except ImportError:
    # Fallback if Django is not available
    settings = None
    logger = logging.getLogger('config_service')

# Initialize Django settings
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")
django.setup()


class ConfigurationService:
    """
    Service for loading and managing YAML configuration files.

    This service provides centralized access to all configuration files in the
    config directory with built-in caching, validation, and error handling.
    """

    _instance = None
    _config_cache: Dict[str, Dict[str, Any]] = {}

    def __new__(cls):
        """Singleton pattern to ensure only one instance exists."""
        if cls._instance is None:
            cls._instance = super(ConfigurationService, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        """Initialize the configuration service."""
        if self._initialized:
            return

        self._initialized = True
        self.config_dir = self._get_config_directory()
        logger.info(f"ConfigurationService initialized with config directory: {self.config_dir}")

    def _get_config_directory(self) -> Path:
        """
        Get the configuration directory path.

        Returns:
            Path object pointing to the config directory
        """
        if settings and hasattr(settings, 'BASE_DIR'):
            config_dir = Path(settings.BASE_DIR) / 'config'
        else:
            # Fallback: calculate from current file location
            current_file = Path(__file__)
            project_root = current_file.parent.parent.parent.parent
            config_dir = project_root / 'config'

        if not config_dir.exists():
            logger.warning(f"Config directory does not exist: {config_dir}")
            config_dir.mkdir(parents=True, exist_ok=True)
            logger.info(f"Created config directory: {config_dir}")

        return config_dir

    def get_config(self, config_name: str, use_cache: bool = True) -> Optional[Dict[str, Any]]:
        """
        Load a configuration file by name.

        Args:
            config_name: Name of the config file (without .yaml extension)
            use_cache: Whether to use cached configuration (default: True)

        Returns:
            Dictionary containing the configuration data, or None if failed

        Example:
            config = service.get_config('analyzer_config')
            openrouter_settings = config['analyzer']['openrouter']
        """
        # Check cache first
        if use_cache and config_name in self._config_cache:
            logger.debug(f"Using cached configuration for: {config_name}")
            return self._config_cache[config_name]

        # Construct file path
        config_file = self.config_dir / f"{config_name}.yaml"

        if not config_file.exists():
            logger.error(f"Configuration file not found: {config_file}")
            return None

        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config_data = yaml.safe_load(f)

            if config_data is None:
                logger.warning(f"Configuration file is empty: {config_file}")
                return {}

            # Cache the configuration
            self._config_cache[config_name] = config_data
            logger.info(f"Successfully loaded configuration: {config_name}")

            return config_data

        except yaml.YAMLError as e:
            logger.error(f"Failed to parse YAML file {config_file}: {e}", exc_info=True)
            return None
        except Exception as e:
            logger.error(f"Error loading configuration {config_name}: {e}", exc_info=True)
            return None

    def get_value(
        self,
        config_name: str,
        key_path: str,
        default: Any = None,
        use_cache: bool = True
    ) -> Any:
        """
        Get a specific value from a configuration file using dot notation.

        Args:
            config_name: Name of the config file (without .yaml extension)
            key_path: Dot-separated path to the value (e.g., 'analyzer.openrouter.model')
            default: Default value to return if key not found
            use_cache: Whether to use cached configuration (default: True)

        Returns:
            The configuration value, or default if not found

        Example:
            model = service.get_value('analyzer_config', 'analyzer.openrouter.model')
            timeout = service.get_value('analyzer_config', 'analyzer.scraper.timeout', 30000)
        """
        config = self.get_config(config_name, use_cache=use_cache)

        if config is None:
            logger.warning(f"Configuration {config_name} not found, returning default")
            return default

        # Navigate through nested keys
        keys = key_path.split('.')
        current = config

        try:
            for key in keys:
                if isinstance(current, dict) and key in current:
                    current = current[key]
                else:
                    logger.debug(
                        f"Key path '{key_path}' not found in {config_name}, "
                        f"returning default"
                    )
                    return default

            return current

        except Exception as e:
            logger.error(
                f"Error retrieving value for key_path '{key_path}' "
                f"from {config_name}: {e}"
            )
            return default

    def reload_config(self, config_name: str) -> Optional[Dict[str, Any]]:
        """
        Reload a configuration file, bypassing the cache.

        Args:
            config_name: Name of the config file (without .yaml extension)

        Returns:
            Updated configuration dictionary, or None if failed

        Example:
            service.reload_config('analyzer_config')
        """
        # Remove from cache
        if config_name in self._config_cache:
            del self._config_cache[config_name]
            logger.info(f"Cleared cache for configuration: {config_name}")

        # Load fresh configuration
        return self.get_config(config_name, use_cache=False)

    def reload_all(self) -> None:
        """
        Reload all cached configurations.

        Example:
            service.reload_all()
        """
        config_names = list(self._config_cache.keys())
        self._config_cache.clear()
        logger.info(f"Cleared all cached configurations ({len(config_names)} entries)")

        # Reload all previously cached configs
        for config_name in config_names:
            self.get_config(config_name, use_cache=False)

    def list_available_configs(self) -> List[str]:
        """
        List all available configuration files in the config directory.

        Returns:
            List of configuration names (without .yaml extension)

        Example:
            configs = service.list_available_configs()
            print(f"Available configurations: {configs}")
        """
        try:
            yaml_files = list(self.config_dir.glob('*.yaml'))
            config_names = [f.stem for f in yaml_files]
            logger.debug(f"Found {len(config_names)} configuration files")
            return sorted(config_names)

        except Exception as e:
            logger.error(f"Error listing configuration files: {e}", exc_info=True)
            return []

    def validate_config(
        self,
        config_name: str,
        required_keys: Optional[List[str]] = None
    ) -> tuple[bool, List[str]]:
        """
        Validate a configuration file.

        Args:
            config_name: Name of the config file (without .yaml extension)
            required_keys: List of required top-level keys (optional)

        Returns:
            Tuple of (is_valid, list_of_errors)

        Example:
            is_valid, errors = service.validate_config(
                'analyzer_config',
                required_keys=['analyzer', 'storage']
            )
            if not is_valid:
                print(f"Configuration errors: {errors}")
        """
        errors = []

        config = self.get_config(config_name)

        if config is None:
            errors.append(f"Configuration '{config_name}' could not be loaded")
            return False, errors

        # Check for empty configuration
        if not config:
            errors.append(f"Configuration '{config_name}' is empty")
            return False, errors

        # Validate required keys if provided
        if required_keys:
            for key in required_keys:
                if key not in config:
                    errors.append(f"Required key '{key}' not found in {config_name}")

        is_valid = len(errors) == 0

        if is_valid:
            logger.info(f"Configuration '{config_name}' is valid")
        else:
            logger.warning(
                f"Configuration '{config_name}' validation failed: {'; '.join(errors)}"
            )

        return is_valid, errors

    def get_config_info(self, config_name: str) -> Dict[str, Any]:
        """
        Get metadata information about a configuration file.

        Args:
            config_name: Name of the config file (without .yaml extension)

        Returns:
            Dictionary containing metadata about the configuration

        Example:
            info = service.get_config_info('analyzer_config')
            print(f"File size: {info['size_bytes']} bytes")
            print(f"Top-level keys: {info['top_level_keys']}")
        """
        config_file = self.config_dir / f"{config_name}.yaml"

        info = {
            'name': config_name,
            'file_path': str(config_file),
            'exists': config_file.exists(),
            'cached': config_name in self._config_cache,
        }

        if config_file.exists():
            try:
                info['size_bytes'] = config_file.stat().st_size
                info['modified_time'] = config_file.stat().st_mtime

                config = self.get_config(config_name)
                if config:
                    info['top_level_keys'] = list(config.keys())
                    info['is_valid'] = True
                else:
                    info['is_valid'] = False

            except Exception as e:
                logger.error(f"Error getting config info for {config_name}: {e}")
                info['error'] = str(e)

        return info

    def clear_cache(self) -> None:
        """
        Clear the configuration cache without reloading.

        Example:
            service.clear_cache()
        """
        cache_size = len(self._config_cache)
        self._config_cache.clear()
        logger.info(f"Cleared configuration cache ({cache_size} entries)")


# Global instance for easy access
_config_service = None


def get_config_service() -> ConfigurationService:
    """
    Get the global ConfigurationService instance.

    Returns:
        ConfigurationService singleton instance

    Example:
        from qm_app.services.configuration_service.configuration_service import get_config_service

        config_service = get_config_service()
        analyzer_config = config_service.get_config('analyzer_config')
    """
    global _config_service
    if _config_service is None:
        _config_service = ConfigurationService()
    return _config_service


# Example usage and testing
if __name__ == "__main__":
    # Django setup for standalone script
    import sys
    import django

    sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')

    try:
        django.setup()
    except Exception as e:
        print(f"Warning: Django setup failed: {e}")
        print("Continuing with basic testing...\n")

    # Test the configuration service
    service = ConfigurationService()

    print("=" * 70)
    print("Configuration Service Test")
    print("=" * 70)

    # List available configurations
    print("\n1. Available Configurations:")
    configs = service.list_available_configs()
    for config in configs:
        print(f"   - {config}")

    # Load and display each configuration
    print("\n2. Loading Configurations:")
    for config_name in configs:
        print(f"\n   Loading: {config_name}")
        config = service.get_config(config_name)
        if config:
            print("   ✓ Successfully loaded")
            info = service.get_config_info(config_name)
            print(f"   - Top-level keys: {', '.join(info.get('top_level_keys', []))}")
            print(f"   - File size: {info.get('size_bytes', 0)} bytes")
        else:
            print("   ✗ Failed to load")

    # Test specific value retrieval
    print("\n3. Testing Value Retrieval:")
    test_cases = [
        ('analyzer_config', 'analyzer.openrouter.model'),
        ('analyzer_config', 'analyzer.scraper.timeout'),
        ('customer_defect_config', 'timezone'),
        ('visual_model', 'base_url'),
    ]

    for config_name, key_path in test_cases:
        value = service.get_value(config_name, key_path)
        print(f"   {config_name}.{key_path} = {value}")

    print("\n" + "=" * 70)
