# LiteLLM Model Enhancement (Stage 3)

This module provides centralized configuration for agent models using `LitellmModel` from the OpenAI Agents SDK.

## Overview

The Stage 3 enhancement introduces:
1. **Centralized Configuration**: All agent model settings are now in `config/openai_agent_config.yaml`
2. **SimpleModelFactory**: A factory pattern for creating `LitellmModel` instances
3. **Provider-Aware Prefixing**: Automatic model ID prefixing based on provider configuration
4. **Django Settings Resolution**: Dynamic resolution of API keys and base URLs from Django settings
5. **Azure List-Based Profiles**: Support for multiple Azure endpoints with name-based selection

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    openai_agent_config.yaml                 │
│  ┌─────────────────────────────────────────────────────┐   │
│  │ default: litellm                                     │   │
│  │ litellm:                                             │   │
│  │   provider: openrouter                               │   │
│  │   base_url: https://openrouter.ai/api/v1            │   │
│  │   api_key_setting: OPENROUTER_API_KEY               │   │
│  │   models:                                            │   │
│  │     - guardrail: anthropic/claude-sonnet-4.5        │   │
│  │     - draft: meta-llama/llama-3.3-70b-instruct      │   │
│  └─────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                    SimpleModelFactory                        │
│  ┌──────────────────────────────────────────────────────┐  │
│  │ create_model_bundle_v2(name="azure/4o")"guardrail")                │  │
│  │   → Loads YAML config                                │  │
│  │   → Resolves Django settings for API keys            │  │
│  │   → Adds provider prefix to model ID                 │  │
│  │   → Returns AgentModelBundle(LitellmModel, settings) │  │
│  └──────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                        Agent                                 │
│  Agent(model=bundle.model, model_settings=ModelSettings(...))│
└─────────────────────────────────────────────────────────────┘
```

## Usage

### Basic Usage (Standard Profiles)

```python
from qm_app.services.shared.simple_model_factory import SimpleModelFactory
from agents import Agent, ModelSettings

# Create a model bundle for the "guardrail" role
bundle = SimpleModelFactory.create_model_bundle_v2(name="azure/4o")

# Create a model bundle with default model
bundle = SimpleModelFactory.create_model_bundle()

# Use in an Agent
agent = Agent(
    name="MyAgent",
    instructions="...",
    model=bundle.model,
    model_settings=ModelSettings(
        temperature=bundle.temperature,
    ),
)
```

### Azure Usage (List-Based Profiles)

```python
from qm_app.services.shared.simple_model_factory import SimpleModelFactory

# Create Azure 4.1 model bundle
bundle = SimpleModelFactory.create_model_bundle(name="4.1")

# Create Azure 5.1 model bundle
bundle = SimpleModelFactory.create_model_bundle(name="5.1")

# Use default Azure endpoint (first in list)
bundle = SimpleModelFactory.create_model_bundle()

# List all available Azure endpoints
endpoints = SimpleModelFactory.list_azure_endpoint_names()
print(endpoints)  # ['4o', '5.1', '4.1', 'small-embedding', 'large-embedding']
```

### Available Roles

The following roles are defined in `config/openai_agent_config.yaml`:
- `draft` - Initial QA plan generation
- `guardrail` - Input relevance checking
- `eval` - Draft quality evaluation
- `refactor` - Plan refinement
- `publish` - Final publishing preparation

### Configuration File Format

#### Standard Profile (OpenRouter, OpenAI)

```yaml
default: litellm  # Which profile to use

litellm:
  provider: openrouter  # Provider prefix for model IDs
  base_url: https://openrouter.ai/api/v1  # Or a Django setting name
  api_key_setting: OPENROUTER_API_KEY  # Django settings attribute name
  default_model: meta-llama/llama-3.3-70b-instruct
  include_usage: true
  temperature: 0.0
  models:
    - draft: meta-llama/llama-3.3-70b-instruct
    - guardrail: anthropic/claude-sonnet-4.5
    - eval: openai/gpt-5.2
    - refactor: openai/gpt-5.2
    - publish: openai/gpt-4o

openai:
  base_url: OPENAI_BASE_URL  # Resolved from Django settings
  api_key_setting: OPENAI_API_KEY
  default_model: gpt-4o-mini
  temperature: 0.0
  override_default_setup: true  # Calls ensure_openai_client_initialized()
```

#### Azure List-Based Profile

```yaml
default: litellm-azure  # Use Azure profile

litellm-azure:
  - name: 4o
    provider: azure
    base_url: AZURE_4O_BASE_URL
    api_key_setting: AZURE_4O_OPENAI_KEY
    api_version: AZURE_4O_API_VERSION
    default_model: gpt-4o
    include_usage: true
    temperature: 0.0
  - name: "5.1"
    provider: azure
    base_url: AZURE_51_BASE_URL
    api_key_setting: AZURE_51_OPENAI_KEY
    api_version: AZURE_51_API_VERSION
    default_model: gpt-5.1
    include_usage: true
    temperature: 0.0
  - name: "4.1"
    provider: azure
    base_url: AZURE_41_BASE_URL
    api_key_setting: AZURE_41_OPENAI_KEY
    api_version: AZURE_41_API_VERSION
    default_model: gpt-4.1
    include_usage: true
    temperature: 0.0
```

## API Reference

### `SimpleModelFactory`

```python
class SimpleModelFactory:
    @classmethod
    def create_model_bundle(
        cls,
        role: Optional[str] = None,
        name: Optional[str] = None,
        config_path: Optional[Path] = None,
    ) -> AgentModelBundle:
        """Create a model bundle for the specified role or Azure endpoint.
        
        Args:
            role: Agent role name (e.g., 'draft', 'guardrail', 'eval')
                  - Used for standard profiles (litellm, openai)
                  - Ignored for Azure profiles
            name: Azure endpoint name (e.g., '4.1', '5.1', '4o')
                  - Only used for litellm-azure profile
                  - If None, uses first Azure entry
            config_path: Optional custom config path for testing
        
        Returns:
            AgentModelBundle with configured LitellmModel
        
        Examples:
            # Standard profile by role
            bundle = SimpleModelFactory.create_model_bundle_v2(name="azure/4o")
            
            # Azure endpoint by name
            bundle = SimpleModelFactory.create_model_bundle(name="4.1")
            
            # Default Azure endpoint (first in list)
            bundle = SimpleModelFactory.create_model_bundle()
        """
    
    @classmethod
    def get_model_id_for_role(
        cls,
        role: str,
        config_path: Optional[Path] = None,
    ) -> str:
        """Get the resolved model ID for a role without creating the model.
        
        Note: Only works for standard profiles (litellm, openai), not Azure.
        """
    
    @classmethod
    def list_azure_endpoint_names(
        cls,
        config_path: Optional[Path] = None,
    ) -> list[str]:
        """List available Azure endpoint names.
        
        Returns:
            List of names (e.g., ['4o', '4.1', '5.1'])
        
        Example:
            >>> names = SimpleModelFactory.list_azure_endpoint_names()
            >>> print(names)
            ['4o', '5.1', '4.1', 'small-embedding', 'large-embedding']
        """
    
    @classmethod
    def reset_cache(cls) -> None:
        """Reset cached config. For testing purposes only."""
```

### `AgentConfigProfile`

```python
@dataclass(frozen=True)
class AgentConfigProfile:
    provider: Optional[str]       # e.g., "openrouter"
    base_url: Optional[str]       # Resolved from Django settings
    api_key: Optional[str]        # Resolved from Django settings
    default_model: str            # Fallback model ID
    include_usage: bool           # Track usage metrics
    temperature: float            # LLM temperature
    override_default_setup: bool  # Call ensure_openai_client_initialized
    models: dict[str, str]        # Role -> model_id mapping
```

### `AgentModelBundle`

```python
@dataclass(frozen=True)
class AgentModelBundle:
    model: LitellmModel  # Configured LitellmModel instance
    temperature: float   # From config
    include_usage: bool  # From config
```

### `AzureModelProfile`

```python
@dataclass(frozen=True)
class AzureModelProfile:
    name: str                 # Unique identifier (e.g., '4o', '4.1', '5.1')
    provider: str             # Always 'azure' for Azure models
    base_url: str             # Resolved Azure endpoint URL
    api_key: str              # Resolved API key from Django settings
    api_version: str          # Azure API version (e.g., '2025-01-01-preview')
    default_model: str        # Model deployment name (e.g., 'gpt-4.1')
    include_usage: bool       # Whether to include usage metrics
    temperature: float        # LLM temperature setting
```

## Testing

### Run Unit Tests

```bash
# Activate virtual environment
source .venv/bin/activate

# Run all related tests
python -m pytest qm_app/services/shared/tests/test_agent_model_config.py \
                 qm_app/services/shared/tests/test_simple_model_factory.py \
                 qm_app/services/qa_service/qa_plan_service/tests/test_guardrail_agent.py \
                 -v
```

### Run Debug Playground (Real API Calls)

```bash
# Standard profile playground
source .venv/bin/activate
python -m qm_app.services.shared.tests.debug_playground_simple_model_factory

# Azure profile playground
python -m qm_app.services.shared.tests.debug_playground_azure_factory
```

## Migration Guide

### Before (Stage 2)

```python
from qm_app.services.qa_service.qa_plan_service.config.mcp_config import AgentModelsConfig
from qm_app.services.shared.openai_client_setup import ensure_openai_client_initialized

config = AgentModelsConfig.from_dict({"guardrail": "gpt-4o-mini", ...})
ensure_openai_client_initialized()

agent = Agent(
    model=config.guardrail,
    ...
)
```

### After (Stage 3)

```python
from qm_app.services.shared.simple_model_factory import SimpleModelFactory
from agents import ModelSettings

bundle = SimpleModelFactory.create_model_bundle_v2(name="azure/4o")

agent = Agent(
    model=bundle.model,
    model_settings=ModelSettings(temperature=bundle.temperature),
    ...
)
```

## Azure Enhancement Details

### Key Features

1. **Name-Based Selection**: Select Azure endpoints by name instead of role
2. **List-Based Configuration**: Support multiple Azure endpoints in a single profile
3. **Automatic Profile Detection**: Factory automatically detects Azure vs standard profiles
4. **Default Behavior**: When `name=None`, uses the first Azure entry in the list
5. **Endpoint Discovery**: List all available Azure endpoints programmatically
6. **Backward Compatibility**: Existing standard profiles continue to work unchanged

### Configuration Strategy

**Django Settings** (`quality_management/settings.py`):
```python
# Azure 4o settings
AZURE_4O_BASE_URL = config.llm.AZURE_4O_BASE_URL
AZURE_4O_OPENAI_KEY = config.llm.AZURE_4O_OPENAI_KEY.get_secret_value()
AZURE_4O_API_VERSION = config.llm.AZURE_4O_API_VERSION

# Azure 5.1 settings
AZURE_51_BASE_URL = config.llm.AZURE_51_BASE_URL
AZURE_51_OPENAI_KEY = config.llm.AZURE_51_OPENAI_KEY.get_secret_value()
AZURE_51_API_VERSION = config.llm.AZURE_51_API_VERSION

# Azure 4.1 settings
AZURE_41_BASE_URL = config.llm.AZURE_41_BASE_URL
AZURE_41_OPENAI_KEY = config.llm.AZURE_41_OPENAI_KEY.get_secret_value()
AZURE_41_API_VERSION = config.llm.AZURE_41_API_VERSION
```

**Environment Variables** (`.env`):
```bash
AZURE_51_BASE_URL=https://your-resource-51.openai.azure.com/
AZURE_51_OPENAI_KEY=your-api-key-51
AZURE_51_API_VERSION=2025-01-01-preview

AZURE_41_BASE_URL=https://your-resource-41.openai.azure.com/
AZURE_41_OPENAI_KEY=your-api-key-41
AZURE_41_API_VERSION=2025-01-01-preview
```

### Error Handling

The factory provides comprehensive error handling:

```python
# Invalid endpoint name
try:
    bundle = SimpleModelFactory.create_model_bundle(name="invalid")
except ValueError as e:
    print(e)  # "Azure endpoint 'invalid' not found. Available: ['4o', '5.1', '4.1']"

# Missing credentials
try:
    bundle = SimpleModelFactory.create_model_bundle(name="4.1")
except ValueError as e:
    print(e)  # "Azure endpoint '4.1': api_key not resolved"

# Empty profile list
try:
    bundle = SimpleModelFactory.create_model_bundle()
except ValueError as e:
    print(e)  # "No Azure profiles configured. Expected 'litellm-azure' to be a non-empty list"
```

## Files Changed

| File | Action | Description |
|:-----|:-------|:------------|
| `quality_management/config.py` | Modified | Added Azure 5.1 and 4.1 LLM settings |
| `quality_management/settings.py` | Modified | Exposed new Azure settings to Django |
| `qm_app/services/shared/models/agent_model_config.py` | Modified | Added AzureModelProfile and helper functions |
| `qm_app/services/shared/simple_model_factory.py` | Modified | Enhanced with Azure list-based profile support |
| `qm_app/services/shared/tests/test_simple_model_factory.py` | Modified | Added 10 new Azure tests (total: 24 tests) |
| `qm_app/services/shared/tests/debug_playground_azure_factory.py` | Created | Azure-specific debug playground |
| `config/openai_agent_config.yaml` | Modified | Added litellm-azure list-based configuration |
| `.env` | Modified | Added Azure 5.1 and 4.1 environment variables |
