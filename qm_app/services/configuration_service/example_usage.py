"""
Configuration Service - Usage Examples

This file demonstrates various ways to use the ConfigurationService.
"""

import sys
import os
from pathlib import Path
import django

# Django setup for standalone script
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from qm_app.services.configuration_service import get_config_service


def example_basic_usage():
    """Example 1: Basic configuration loading."""
    print("\n" + "=" * 70)
    print("Example 1: Basic Configuration Loading")
    print("=" * 70)
    
    config_service = get_config_service()
    
    # Load complete configuration
    analyzer_config = config_service.get_config('analyzer_config')
    
    if analyzer_config:
        print("✓ Analyzer configuration loaded successfully")
        print(f"  Model: {analyzer_config['analyzer']['openrouter']['model']}")
        print(f"  Max Tokens: {analyzer_config['analyzer']['openrouter']['max_tokens']}")


def example_dot_notation():
    """Example 2: Using dot notation to access nested values."""
    print("\n" + "=" * 70)
    print("Example 2: Dot Notation for Nested Values")
    print("=" * 70)
    
    config_service = get_config_service()
    
    # Access nested values directly
    model = config_service.get_value('analyzer_config', 'analyzer.openrouter.model')
    timeout = config_service.get_value('analyzer_config', 'analyzer.scraper.timeout')
    timezone = config_service.get_value('customer_defect_config', 'timezone')
    
    print(f"✓ OpenRouter Model: {model}")
    print(f"✓ Scraper Timeout: {timeout}")
    print(f"✓ Timezone: {timezone}")


def example_with_defaults():
    """Example 3: Using default values."""
    print("\n" + "=" * 70)
    print("Example 3: Using Default Values")
    print("=" * 70)
    
    config_service = get_config_service()
    
    # Get value with default fallback
    max_tokens = config_service.get_value(
        'analyzer_config',
        'analyzer.openrouter.max_tokens',
        default=2048
    )
    
    # Non-existent key returns default
    custom_setting = config_service.get_value(
        'analyzer_config',
        'nonexistent.key',
        default='default_value'
    )
    
    print(f"✓ Max Tokens (with default): {max_tokens}")
    print(f"✓ Custom Setting (nonexistent, returns default): {custom_setting}")


def example_list_configs():
    """Example 4: List available configurations."""
    print("\n" + "=" * 70)
    print("Example 4: List Available Configurations")
    print("=" * 70)
    
    config_service = get_config_service()
    
    configs = config_service.list_available_configs()
    
    print(f"✓ Found {len(configs)} configuration files:")
    for config_name in configs:
        info = config_service.get_config_info(config_name)
        print(f"  - {config_name}")
        print(f"    Path: {info['file_path']}")
        print(f"    Size: {info['size_bytes']} bytes")
        print(f"    Keys: {', '.join(info.get('top_level_keys', []))}")


def example_validation():
    """Example 5: Validate configurations."""
    print("\n" + "=" * 70)
    print("Example 5: Configuration Validation")
    print("=" * 70)
    
    config_service = get_config_service()
    
    # Basic validation
    is_valid, errors = config_service.validate_config('analyzer_config')
    
    if is_valid:
        print("✓ analyzer_config is valid")
    else:
        print(f"✗ analyzer_config validation failed: {errors}")
    
    # Validation with required keys
    is_valid, errors = config_service.validate_config(
        'analyzer_config',
        required_keys=['analyzer', 'storage']
    )
    
    if is_valid:
        print("✓ analyzer_config has all required keys")
    else:
        print(f"✗ Missing required keys: {errors}")


def example_reload():
    """Example 6: Reload configurations."""
    print("\n" + "=" * 70)
    print("Example 6: Reload Configuration")
    print("=" * 70)
    
    config_service = get_config_service()
    
    # Load configuration (cached)
    config1 = config_service.get_config('analyzer_config')
    print("✓ Configuration loaded (cached)")
    
    # Reload configuration (bypasses cache)
    config2 = config_service.reload_config('analyzer_config')
    print("✓ Configuration reloaded (fresh)")
    
    # Configurations should be the same (but freshly loaded)
    if config1 == config2:
        print("✓ Configurations match after reload")


def example_service_integration():
    """Example 7: Integration in a service class."""
    print("\n" + "=" * 70)
    print("Example 7: Service Integration")
    print("=" * 70)
    
    class ExampleService:
        """Example service that uses configuration."""
        
        def __init__(self):
            self.config_service = get_config_service()
            self.load_configuration()
        
        def load_configuration(self):
            """Load configuration values."""
            self.model = self.config_service.get_value(
                'analyzer_config',
                'analyzer.openrouter.model'
            )
            self.timeout = self.config_service.get_value(
                'analyzer_config',
                'analyzer.scraper.timeout',
                default=30000
            )
            self.cache_enabled = self.config_service.get_value(
                'analyzer_config',
                'analyzer.cache.enabled',
                default=True
            )
        
        def display_config(self):
            """Display current configuration."""
            print(f"✓ Service Configuration:")
            print(f"  Model: {self.model}")
            print(f"  Timeout: {self.timeout}ms")
            print(f"  Cache Enabled: {self.cache_enabled}")
    
    # Create and use service
    service = ExampleService()
    service.display_config()


def example_error_handling():
    """Example 8: Error handling."""
    print("\n" + "=" * 70)
    print("Example 8: Error Handling")
    print("=" * 70)
    
    config_service = get_config_service()
    
    # Try to load non-existent configuration
    config = config_service.get_config('nonexistent_config')
    
    if config is None:
        print("✓ Gracefully handled missing configuration")
    
    # Try to get non-existent key with default
    value = config_service.get_value(
        'analyzer_config',
        'nonexistent.nested.key',
        default='fallback'
    )
    
    print(f"✓ Non-existent key returned default: {value}")


def main():
    """Run all examples."""
    print("\n" + "=" * 70)
    print("Configuration Service - Usage Examples")
    print("=" * 70)
    
    try:
        example_basic_usage()
        example_dot_notation()
        example_with_defaults()
        example_list_configs()
        example_validation()
        example_reload()
        example_service_integration()
        example_error_handling()
        
        print("\n" + "=" * 70)
        print("All examples completed successfully!")
        print("=" * 70 + "\n")
    
    except Exception as e:
        print(f"\n✗ Error running examples: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()

