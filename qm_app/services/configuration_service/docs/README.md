# Configuration Service

A centralized service for loading and managing YAML configuration files from the `config/` directory.

## Features

- **Singleton Pattern**: Single global instance for consistent configuration access
- **Caching**: Automatic caching of loaded configurations for performance
- **Dot Notation**: Easy access to nested configuration values using dot notation
- **Validation**: Built-in validation for configuration files
- **Error Handling**: Graceful error handling with logging
- **Django Integration**: Seamless integration with Django settings and logger
- **Standalone Support**: Can run outside Django environment with fallback logging

## Installation

The service is already integrated into the project. No additional installation is required.

## Available Configuration Files

The service loads YAML files from the `config/` directory:

- **analyzer_config.yaml**: Visual diff analyzer configuration
- **customer_defect_config.yaml**: Customer defect automation configuration
- **visual_model.yaml**: Vision model configuration

## Usage

### Basic Usage

```python
from qm_app.services.configuration_service import get_config_service

# Get the singleton instance (recommended)
config_service = get_config_service()

# Load a complete configuration file
analyzer_config = config_service.get_config('analyzer_config')
print(analyzer_config['analyzer']['openrouter']['model'])
```

### Get Specific Values (Dot Notation)

```python
from qm_app.services.configuration_service import get_config_service

config_service = get_config_service()

# Get a specific value using dot notation
model = config_service.get_value('analyzer_config', 'analyzer.openrouter.model')
timeout = config_service.get_value('analyzer_config', 'analyzer.scraper.timeout')
timezone = config_service.get_value('customer_defect_config', 'timezone')

# With default value
max_tokens = config_service.get_value(
    'analyzer_config', 
    'analyzer.azure_openai.max_tokens', 
    default=3000
)
```

### Reload Configuration

```python
# Reload a specific configuration (bypasses cache)
config_service.reload_config('analyzer_config')

# Reload all cached configurations
config_service.reload_all()

# Clear cache without reloading
config_service.clear_cache()
```

### List Available Configurations

```python
# Get list of all available configuration files
configs = config_service.list_available_configs()
print(f"Available configurations: {configs}")
# Output: ['analyzer_config', 'customer_defect_config', 'visual_model']
```

### Validate Configuration

```python
# Basic validation
is_valid, errors = config_service.validate_config('analyzer_config')
if not is_valid:
    print(f"Configuration errors: {errors}")

# Validate with required keys
is_valid, errors = config_service.validate_config(
    'analyzer_config',
    required_keys=['analyzer', 'storage', 'cache']
)
```

### Get Configuration Metadata

```python
# Get detailed information about a configuration file
info = config_service.get_config_info('analyzer_config')
print(f"File path: {info['file_path']}")
print(f"File size: {info['size_bytes']} bytes")
print(f"Top-level keys: {info['top_level_keys']}")
print(f"Cached: {info['cached']}")
```

## Integration Examples

### In Django Views

```python
from django.http import JsonResponse
from qm_app.services.configuration_service import get_config_service

def get_analyzer_settings(request):
    """View to return analyzer configuration settings."""
    config_service = get_config_service()
    
    openrouter_model = config_service.get_value(
        'analyzer_config', 
        'analyzer.openrouter.model'
    )
    
    return JsonResponse({
        'model': openrouter_model,
        'status': 'success'
    })
```

### In Services

```python
from qm_app.services.configuration_service import get_config_service

class AnalyzerService:
    """Service that uses configuration."""
    
    def __init__(self):
        self.config_service = get_config_service()
        self.load_configuration()
    
    def load_configuration(self):
        """Load analyzer configuration."""
        self.model = self.config_service.get_value(
            'analyzer_config',
            'analyzer.openrouter.model'
        )
        self.max_tokens = self.config_service.get_value(
            'analyzer_config',
            'analyzer.openrouter.max_tokens',
            default=2048
        )
        self.timeout = self.config_service.get_value(
            'analyzer_config',
            'analyzer.scraper.timeout',
            default=30000
        )
```

### In Management Commands

```python
from django.core.management.base import BaseCommand
from qm_app.services.configuration_service import get_config_service

class Command(BaseCommand):
    help = 'Process customer defects using configuration'
    
    def handle(self, *args, **options):
        config_service = get_config_service()
        
        # Load configuration
        project_keys = config_service.get_value(
            'customer_defect_config',
            'project_keys',
            default=[]
        )
        
        self.stdout.write(f"Processing projects: {project_keys}")
```

## API Reference

### ConfigurationService

#### Methods

##### `get_config(config_name: str, use_cache: bool = True) -> Optional[Dict[str, Any]]`

Load a configuration file by name.

**Parameters:**
- `config_name`: Name of the config file (without .yaml extension)
- `use_cache`: Whether to use cached configuration (default: True)

**Returns:** Dictionary containing the configuration data, or None if failed

---

##### `get_value(config_name: str, key_path: str, default: Any = None, use_cache: bool = True) -> Any`

Get a specific value from a configuration file using dot notation.

**Parameters:**
- `config_name`: Name of the config file (without .yaml extension)
- `key_path`: Dot-separated path to the value (e.g., 'analyzer.openrouter.model')
- `default`: Default value to return if key not found
- `use_cache`: Whether to use cached configuration (default: True)

**Returns:** The configuration value, or default if not found

---

##### `reload_config(config_name: str) -> Optional[Dict[str, Any]]`

Reload a configuration file, bypassing the cache.

**Parameters:**
- `config_name`: Name of the config file (without .yaml extension)

**Returns:** Updated configuration dictionary, or None if failed

---

##### `reload_all() -> None`

Reload all cached configurations.

---

##### `clear_cache() -> None`

Clear the configuration cache without reloading.

---

##### `list_available_configs() -> List[str]`

List all available configuration files in the config directory.

**Returns:** List of configuration names (without .yaml extension)

---

##### `validate_config(config_name: str, required_keys: Optional[List[str]] = None) -> tuple[bool, List[str]]`

Validate a configuration file.

**Parameters:**
- `config_name`: Name of the config file (without .yaml extension)
- `required_keys`: List of required top-level keys (optional)

**Returns:** Tuple of (is_valid, list_of_errors)

---

##### `get_config_info(config_name: str) -> Dict[str, Any]`

Get metadata information about a configuration file.

**Parameters:**
- `config_name`: Name of the config file (without .yaml extension)

**Returns:** Dictionary containing metadata about the configuration

---

### Helper Function

##### `get_config_service() -> ConfigurationService`

Get the global ConfigurationService singleton instance.

**Returns:** ConfigurationService singleton instance

## Configuration File Format

Configuration files should be placed in the `config/` directory with `.yaml` extension:

```yaml
# config/example_config.yaml

# Top-level configuration section
section_name:
  # Nested configuration
  subsection:
    setting1: "value1"
    setting2: 123
    setting3: true
  
  # List configuration
  items:
    - item1
    - item2
    - item3

# Another section
another_section:
  timeout: 30
  retry_count: 3
```

## Best Practices

1. **Use Singleton Instance**: Always use `get_config_service()` for consistent access
2. **Cache Configuration**: Load configurations once and reuse them
3. **Use Dot Notation**: Access nested values with dot notation for cleaner code
4. **Provide Defaults**: Always provide default values when calling `get_value()`
5. **Validate Early**: Validate configurations at application startup
6. **Document Configs**: Add comments to YAML files explaining each setting
7. **Environment Variables**: Keep sensitive data in environment variables, not YAML files

## Error Handling

The service provides graceful error handling:

```python
# Returns None if file not found
config = config_service.get_config('nonexistent_config')
if config is None:
    print("Configuration not found")

# Returns default if key not found
value = config_service.get_value(
    'analyzer_config',
    'nonexistent.key',
    default='fallback_value'
)
```

## Logging

The service logs all operations using the Django logger:

- **INFO**: Successful operations, cache operations
- **WARNING**: Missing configurations, empty files
- **ERROR**: Parse errors, file read errors
- **DEBUG**: Cache hits, key lookups

## Testing

Run the built-in test:

```bash
cd /path/to/qanalyst
python qm_app/services/configuration_service/configuration_service.py
```

This will:
1. List all available configurations
2. Load and validate each configuration
3. Test value retrieval with dot notation
4. Display metadata for each configuration

## Troubleshooting

### Configuration Not Loading

**Problem**: `get_config()` returns None

**Solutions:**
1. Check if the YAML file exists in `config/` directory
2. Verify YAML syntax is valid
3. Check file permissions
4. Review logs for error messages

### Wrong Values Returned

**Problem**: `get_value()` returns unexpected values

**Solutions:**
1. Verify the key path is correct (case-sensitive)
2. Check for typos in the configuration file
3. Reload the configuration: `reload_config('config_name')`
4. Clear cache and try again: `clear_cache()`

### Import Errors

**Problem**: Cannot import ConfigurationService

**Solutions:**
1. Ensure Django is properly set up
2. Check Python path includes the project root
3. Verify `__init__.py` exists in the service directory

## Related Documentation

- [Django Conventions](.cursor/rules/django-conventions.mdc)
- [Development Workflow](.cursor/rules/development-workflow.mdc)
- [Service Layer Patterns](../README.md)

## Support

For issues or questions:
1. Check the logs in `logs/config_service.log`
2. Review the configuration file format
3. Consult the development team

