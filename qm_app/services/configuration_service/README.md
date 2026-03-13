# Configuration Service

YAML-based configuration service with validation and dynamic reloading.

## Overview

Provides:
- YAML-based configuration management
- Configuration validation
- Hot reloading support
- Multi-environment support

## Quick Start

```python
from qm_app.services.configuration_service import ConfigurationService

config = ConfigurationService()

# Load configuration
settings = await config.load_config('jira_settings')

# Get value
jira_url = config.get('jira.server')

# Set value
config.set('jira.timeout', 60)
```

## Configuration Files

Create YAML files in `config/` directory:

```yaml
# config/jira_settings.yaml
jira:
  server: https://jira.company.com
  timeout: 30
  cache_ttl: 3600
```

## Running Tests

```bash
pytest qm_app/services/configuration_service/tests/ -v
```

## Common Operations

```python
config = ConfigurationService()

# Load specific config
jira_config = await config.load_config('jira_custom_field')

# Get nested value
field_name = config.get('field_mappings.severity.name')

# Get with default
timeout = config.get('timeout', default=30)

# Reload configuration
await config.reload()

# Validate configuration
is_valid = await config.validate_schema('jira_settings')
```

## Support

For issues, check test files or open an issue.
