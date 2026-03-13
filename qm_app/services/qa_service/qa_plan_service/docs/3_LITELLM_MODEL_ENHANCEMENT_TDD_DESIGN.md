# Stage 3: LiteLLM Model Enhancement - TDD Design

> **Status**: ✅ **IMPLEMENTED**  
> **Last Updated**: 2026-01-26  
> **Completed**: 2026-01-26  
> **Parent**: [1_REFACTORED_IMPLEMENTATION_PLAN.md](./1_REFACTORED_IMPLEMENTATION_PLAN.md)  
> **Documentation**: [README_LITELLM_MODEL_FACTORY.md](../../../shared/docs/README_LITELLM_MODEL_FACTORY.md)

---

## 1. Objective

Simplify and enhance the agent model configuration by centralizing settings into a new global configuration file `config/openai_agent_config.yaml`. This moves model definitions out of `qa_plan_service` specifics and enables a flexible, provider-aware factory pattern using `LitellmModel`.

**Key Changes:**
1.  **Centralized Config**: Use `config/openai_agent_config.yaml` for all agent model settings.
2.  **Simplified Factory**: Logic to resolve model IDs with provider prefixes and environment variables.
3.  **Environment Integration**: Dynamic resolution of `base_url` and `api_key` from environment variables.
4.  **Initialization Control**: Explicit control over `ensure_openai_client_initialized` via `override_default_setup`.

---

## 2. Configuration Design

### 2.1 New Configuration Source
The system will now rely on `config/openai_agent_config.yaml`.

**Reference Configuration Structure:**
```yaml
default: litellm

litellm:
  provider: openrouter
  base_url: OPENROUTER_BASE_URL
  api_key_setting: OPENROUTER_API_KEY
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
  base_url: OPENROUTER_BASE_URL
  api_key_setting: OPENROUTER_API_KEY
  default_model: gpt-4o-mini
  temperature: 0.0
  override_default_setup: true
```

### 2.2 Config Rules
1.  **Default Profile**: Read the `default` key (e.g., `litellm`) to determine which section to use.
2.  **Django Settings Resolution**:
    *   Fields `base_url` and `api_key_setting` contain Django settings attribute names (e.g., `OPENROUTER_BASE_URL`, `OPENROUTER_API_KEY`).
    *   Values are resolved using `getattr(settings, setting_name, None)` from `django.conf.settings`.
    *   This follows the existing pattern in `openai_client_setup.py` and `openrouter_service.py`.
3.  **Provider Prefixing**:
    *   If a `provider` key exists in the active section (e.g., `provider: openrouter`), it is prepended to the model ID.
    *   Format: `{provider}/{model}` (e.g., `openrouter/meta-llama/llama-3.3-70b-instruct`).
4.  **Initialization**:
    *   If `override_default_setup: true` is present in the active section, `ensure_openai_client_initialized()` MUST be called during factory setup.

---

## 3. Implementation Design

### 3.1 Data Models

We will define simple structures to hold the loaded configuration.

```python
# qm_app/services/shared/models/agent_model_config.py

from dataclasses import dataclass
from typing import Dict, Optional


@dataclass(frozen=True)
class AgentConfigProfile:
    """Immutable configuration profile for agent models."""
    provider: Optional[str]
    base_url: Optional[str]  # Resolved from Django settings
    api_key: Optional[str]   # Resolved from Django settings
    default_model: str
    include_usage: bool
    temperature: float
    override_default_setup: bool
    models: Dict[str, str]   # role -> model_id (raw)


@dataclass(frozen=True)
class AgentModelBundle:
    """Bundle containing model instance and associated settings."""
    model: "LitellmModel"  # Forward reference
    temperature: float
    include_usage: bool
```

### 3.2 Factory Logic (`SimpleModelFactory`)

The factory will be responsible for loading the config and creating the `LitellmModel` instances.

**Core Logic Flow:**
1.  **Load Config**: Parse `config/openai_agent_config.yaml`.
2.  **Select Profile**: Identify the active profile (default or override).
3.  **Resolve Django Settings**:
    *   `base_url = getattr(settings, config.base_url, None)`
    *   `api_key = getattr(settings, config.api_key_setting, None)`
4.  **Handle Initialization**:
    *   `if profile.override_default_setup: ensure_openai_client_initialized()`
5.  **Create Model**:
    *   Retrieve raw model ID for the specific agent role (e.g., "draft") from `models` map.
    *   If `profile.provider`:
        *   `full_model_id = f"{profile.provider}/{raw_model_id}"`
    *   Else:
        *   `full_model_id = raw_model_id`
    *   Instantiate `LitellmModel` with resolved values.

### 3.3 Config Loading Implementation

```python
# qm_app/services/shared/models/agent_model_config.py

import yaml
from pathlib import Path
from typing import Dict, Optional, Any

from django.conf import settings


def _read_yaml_config(config_path: Path) -> Dict[str, Any]:
    """Read and parse YAML configuration file."""
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _resolve_setting_value(setting_name: Optional[str]) -> Optional[str]:
    """Resolve a Django setting name to its value."""
    if not setting_name:
        return None
    return getattr(settings, setting_name, None)


def _parse_models_list(models_list: list[Dict[str, str]]) -> Dict[str, str]:
    """Convert models list format to dictionary.
    
    Args:
        models_list: List like [{'draft': 'model-a'}, {'eval': 'model-b'}]
    
    Returns:
        Dict like {'draft': 'model-a', 'eval': 'model-b'}
    """
    return {
        role: model_id
        for item in models_list
        for role, model_id in item.items()
    }


def _extract_profile_section(
    config: Dict[str, Any],
    profile_key: str
) -> Dict[str, Any]:
    """Extract and validate profile section from config."""
    section = config.get(profile_key)
    if not section:
        raise ValueError(f"Profile '{profile_key}' not found in config")
    return section


def load_agent_config(
    config_path: Optional[Path] = None
) -> AgentConfigProfile:
    """Load and resolve agent configuration from YAML.
    
    Args:
        config_path: Optional path to config file. 
                     Defaults to config/openai_agent_config.yaml
    
    Returns:
        AgentConfigProfile with resolved Django settings values
    
    Raises:
        ValueError: If required configuration is missing
        FileNotFoundError: If config file doesn't exist
    """
    if config_path is None:
        config_path = Path(settings.BASE_DIR) / "config" / "openai_agent_config.yaml"
    
    config = _read_yaml_config(config_path)
    
    # Get active profile key
    profile_key = config.get("default", "litellm")
    section = _extract_profile_section(config, profile_key)
    
    # Resolve settings from Django
    base_url = _resolve_setting_value(section.get("base_url"))
    api_key = _resolve_setting_value(section.get("api_key_setting"))
    
    # Parse models list to dict
    models_raw = section.get("models", [])
    models_dict = _parse_models_list(models_raw) if models_raw else {}
    
    return AgentConfigProfile(
        provider=section.get("provider"),
        base_url=base_url,
        api_key=api_key,
        default_model=section.get("default_model", ""),
        include_usage=section.get("include_usage", True),
        temperature=section.get("temperature", 0.0),
        override_default_setup=section.get("override_default_setup", False),
        models=models_dict,
    )
```

---

## 4. Work Relevance Guardrail Update

The `WorkRelevanceGuardrail` (and other agents) will no longer depend on `qa_plan_service.yaml` model definitions.

**Before:**
```python
agent = Agent(..., model=agent_models_config.guardrail)
```

**After:**
```python
# Uses the factory which internally loads the global config
model_bundle = SimpleModelFactory.create_model_bundle_v2(name="azure/4o")

agent = Agent(
    ..., 
    model=model_bundle.model,
    model_settings=model_bundle.settings
)
```

---

## 5. Implementation Plan

### 5.1 File Changes

| File | Action | Description |
| :--- | :--- | :--- |
| `qm_app/services/shared/agent_model_config.py` | **Create** | Config dataclasses and YAML loader with Django settings resolution. |
| `qm_app/services/shared/simple_model_factory.py` | **Create** | Factory implementing the simplified logic (Init check, Prefixing). |
| `qm_app/services/qa_service/qa_plan_service/agents/work_relevance_guardrail.py` | **Modify** | Update to use `SimpleModelFactory` from shared. |
| `qm_app/services/qa_service/qa_plan_service/agents/intent_agent.py` | **Modify** | Update to use `SimpleModelFactory` from shared. |
| `qm_app/services/qa_service/qa_plan_service/config/mcp_config.py` | **Cleanup** | Remove old `AgentModelsConfig` related code if unused. |
| `qm_app/config/qa_plan_service.yaml` | **Cleanup** | Remove old `AgentModelsConfig` related settings if unused. |

### 5.2 Verification Strategy

1.  **Unit Tests**:
    *   Test loading `openai_agent_config.yaml`.
    *   Test `OPENAI_BASE_URL` env var mocking matches `base_url` resolution.
    *   Test provider prefix injection (e.g. `openrouter/meta-llama...`).
    *   Test `override_default_setup` triggers `ensure_config`.

---

## 6. Factory Implementation

```python
# qm_app/services/shared/simple_model_factory.py

from typing import Optional
from pathlib import Path

from agents.extensions.models.litellm_model import LitellmModel

from qm_app.services.shared.openai_client_setup import ensure_openai_client_initialized
from qm_app.services.shared.models.agent_model_config import (
    AgentConfigProfile,
    AgentModelBundle,
    load_agent_config,
)


def _resolve_model_id(config: AgentConfigProfile, role: str) -> str:
    """Resolve and prefix model ID for a given role."""
    raw_id = config.models.get(role, config.default_model)
    
    if config.provider:
        return f"{config.provider}/{raw_id}"
    return raw_id


def _create_litellm_model(
    model_id: str,
    base_url: Optional[str],
    api_key: Optional[str],
) -> LitellmModel:
    """Create LitellmModel instance with configuration."""
    return LitellmModel(
        model=model_id,
        base_url=base_url,
        api_key=api_key,
    )


class SimpleModelFactory:
    """Factory for creating agent model bundles from centralized config.
    
    This factory loads configuration from config/openai_agent_config.yaml
    and resolves environment values from Django settings.
    
    Example:
        >>> bundle = SimpleModelFactory.create_model_bundle_v2(name="azure/4o")
        >>> agent = Agent(model=bundle.model, ...)
    """
    
    _cached_config: Optional[AgentConfigProfile] = None
    
    @classmethod
    def _get_config(cls, config_path: Optional[Path] = None) -> AgentConfigProfile:
        """Get config with optional caching."""
        if cls._cached_config is None or config_path is not None:
            cls._cached_config = load_agent_config(config_path)
        return cls._cached_config
    
    @classmethod
    def reset_cache(cls) -> None:
        """Reset cached config. For testing purposes only."""
        cls._cached_config = None
    
    @classmethod
    def create_model_bundle(
        cls,
        role: str,
        config_path: Optional[Path] = None,
    ) -> AgentModelBundle:
        """Create a model bundle for the specified agent role.
        
        Args:
            role: Agent role name (e.g., 'draft', 'guardrail', 'eval')
            config_path: Optional custom config path for testing
        
        Returns:
            AgentModelBundle with configured LitellmModel
        
        Raises:
            ValueError: If required configuration is missing
        """
        config = cls._get_config(config_path)
        
        # Handle initialization if required
        if config.override_default_setup:
            ensure_openai_client_initialized()
        
        # Resolve model ID with provider prefix
        model_id = _resolve_model_id(config, role)
        
        # Create model instance
        model = _create_litellm_model(
            model_id=model_id,
            base_url=config.base_url,
            api_key=config.api_key,
        )
        
        return AgentModelBundle(
            model=model,
            temperature=config.temperature,
            include_usage=config.include_usage,
        )
```
