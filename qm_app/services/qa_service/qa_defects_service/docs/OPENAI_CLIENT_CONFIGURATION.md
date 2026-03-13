# OpenAI Client Configuration Guide

**Document Version**: 1.0  
**Last Updated**: 2026-01-19  
**Status**: ✅ Active

---

## Overview

This document explains how to configure the OpenAI client once centrally so that all agents created in the QA Defects Service (and beyond) can benefit from custom API configurations without duplicating setup code.

## Problem Statement

When creating agents using the OpenAI Agents SDK, you may need to use a custom OpenAI-compatible API endpoint (e.g., Azure OpenAI, local LLM server, proxy). Without centralized configuration, you would need to call `set_default_openai_client()` before creating each agent, leading to:

- **Code duplication** across multiple agent factory functions
- **Maintenance overhead** when API configuration changes
- **Risk of inconsistency** if some agents forget to set the client

## Solution: Centralized Client Initialization

### Recommended Approach

Set up the OpenAI client **once** in a central initialization module that runs before any agents are created. The OpenAI Agents SDK's `set_default_openai_client()` function sets a global default that all subsequently created agents will use.

### Implementation Pattern

#### 1. Create a Client Initialization Module

Create a dedicated module for OpenAI client setup:

**File**: `qm_app/services/shared/openai_client_setup.py`

```python
"""
OpenAI Client Setup Utility

Centralizes OpenAI client configuration for all agents in QA Defects Service.
Call initialize_openai_client() once at service startup.
"""

from django.conf import settings
from openai import AsyncOpenAI
from agents import set_default_openai_client
from qm_app.services.configuration_service import ConfigurationService


def initialize_openai_client() -> AsyncOpenAI:
    """
    Initialize and set the default OpenAI client for all agents.

    This function should be called ONCE at application/service startup,
    before any agents are created.

    Returns:
        AsyncOpenAI: The configured client instance

    Configuration:
        - API key: Read from Django settings.OPENROUTER_API_KEY
        - Base URL: Read from analyzer_config.yaml -> analyzer.openrouter.base_url
                   with fallback to 'https://openrouter.ai/api/v1'

    Example:
        >>> # In your service initialization code
        >>> from qm_app.services.qa_service.qa_defects_service.utils.openai_client_setup import initialize_openai_client
        >>> initialize_openai_client()
        >>> # Now all agents will use this configuration
    """
    # Read API key from Django settings (required)
    openai_api_key = getattr(settings, 'OPENROUTER_API_KEY', None)
    if not openai_api_key:
        raise ValueError("OPENROUTER_API_KEY is not configured in Django settings")

    # Load configuration from YAML file
    config_service = ConfigurationService()
    config = config_service.get_config('analyzer_config')

    if not config:
        raise ValueError("Failed to load analyzer_config.yaml configuration file")

    # Read OpenRouter configuration from YAML
    openrouter_config = config.get('analyzer', {}).get('openrouter', {})

    # Get base URL with fallback
    openai_api_base = openrouter_config.get('base_url', 'https://openrouter.ai/api/v1')

    client = AsyncOpenAI(
        api_key=openai_api_key,
        base_url=openai_api_base
    )

    # Set as default for all agents
    set_default_openai_client(client)

    return client
```

#### 2. Call Initialization at Service Startup

**Option A: Lazy Initialization with Singleton Pattern (✅ Recommended)**

This approach initializes the OpenAI client on first use, not at module import time.
This provides better control and avoids side effects during import.

```python
# In utils/openai_client_setup.py
_client_initialized = False

def ensure_openai_client_initialized():
    """Ensure client is initialized exactly once."""
    global _client_initialized
    if not _client_initialized:
        initialize_openai_client()
        _client_initialized = True
```

Then call `ensure_openai_client_initialized()` in each agent factory function:

```python
# In sub_agents/intent_classifier_agent.py
from qm_app.services.qa_service.qa_defects_service.utils.openai_client_setup import (
    ensure_openai_client_initialized,
)

def create_intent_classifier_agent() -> Agent:
    """Factory function to create an IntentClassifierAgent."""
    # Ensure OpenAI client is initialized (lazy loading with singleton pattern)
    ensure_openai_client_initialized()

    # Rest of agent creation code...
    return Agent(...)
```

**Option B: Application-Level Initialization**

If you have a main application entry point (e.g., FastAPI startup, Flask app factory):

```python
# In your main app initialization (e.g., main.py, app.py)
from qm_app.services.qa_service.qa_defects_service.utils.openai_client_setup import initialize_openai_client

# Initialize once at startup
initialize_openai_client()

# Now create your FastAPI/Flask app, routes, etc.
app = create_app()
```

**Option C: Service-Level Initialization**

If you have a service initialization point:

```python
# In qm_app/services/qa_service/qa_defects_service/__init__.py
from qm_app.services.qa_service.qa_defects_service.utils.openai_client_setup import initialize_openai_client

# Initialize client when module is imported
initialize_openai_client()
```

#### 3. Simplified Agent Creation

After centralized initialization, agent factory functions become simpler:

```python
# In intent_classifier_agent.py
from agents import Agent
from qm_app.services.qa_service.qa_defects_service.utils.openai_client_setup import (
    ensure_openai_client_initialized,
)

def create_intent_classifier_agent() -> Agent:
    """
    Factory function to create an IntentClassifierAgent.

    NOTE: Uses lazy initialization - client is configured on first call.
    """
    # Ensure OpenAI client is initialized (lazy loading with singleton pattern)
    ensure_openai_client_initialized()

    config_service = get_config_service()
    llm_config = QADefectsLLMConfig.from_config(config_service)

    system_instructions = Jinja2PromptTemplateService.load_jinja2_template(
        prompt_file=PROMPT_FILE,
        template_name=TEMPLATE_NAME,
        context={},
    )

    # Client is already configured globally
    return Agent(
        name="IntentClassifierAgent",
        instructions=system_instructions,
        model=llm_config.intent_model,
        tools=[extract_issue_key_from_jira_url_tool],
        output_type=UserIntent,
    )
```

## Benefits

1. **Single Source of Truth**: API configuration lives in one place
2. **No Duplication**: Agent factory functions stay clean and focused
3. **Easy Testing**: Mock the client initialization in tests
4. **Consistency**: All agents guaranteed to use the same client configuration
5. **Maintainability**: Configuration changes only require updating one module

## Testing Considerations

### Unit Tests

In unit tests, you may want to override the default client or mock it:

```python
# In test files
import pytest
from unittest.mock import AsyncMock, patch
from agents import set_default_openai_client

@pytest.fixture(autouse=True)
def mock_openai_client():
    """Automatically mock OpenAI client for all tests."""
    mock_client = AsyncMock()
    set_default_openai_client(mock_client)
    yield mock_client
```

### Integration Tests

For integration tests, you may want to use a real or test OpenRouter endpoint:

```python
import pytest
from django.test import override_settings
from qm_app.services.qa_service.qa_defects_service.utils.openai_client_setup import initialize_openai_client

@pytest.fixture(scope="session", autouse=True)
@override_settings(OPENROUTER_API_KEY='test-key-for-integration')
def setup_test_openai_client():
    """Initialize OpenAI client once per test session."""
    # Optionally override the config as well if needed
    initialize_openai_client()
```

## Configuration Reference

### Django Settings

| Setting              | Required | Description                           | Example                |
| -------------------- | -------- | ------------------------------------- | ---------------------- |
| `OPENROUTER_API_KEY` | Yes      | API key for OpenRouter authentication | `sk-...` or custom key |

Access in code:

```python
api_key = getattr(settings, 'OPENROUTER_API_KEY', None)
```

### YAML Configuration

Configuration is read from `config/analyzer_config.yaml`:

```yaml
analyzer:
  openrouter:
    base_url: "https://openrouter.ai/api/v1" # Base URL for API
    model: "qwen/qwen3-vl-8b-instruct" # Default model
    timeout: 60 # Request timeout in seconds
    retry_times: 3 # Max retry attempts
    http_referer: "https://qanalyst.microstrategy.com"
    site_title: "Visual Analysis"
  cache:
    enabled: true
    ttl: 604800 # 7 days in seconds
```

| Config Path                       | Required | Default                        | Description                    |
| --------------------------------- | -------- | ------------------------------ | ------------------------------ |
| `analyzer.openrouter.base_url`    | No       | `https://openrouter.ai/api/v1` | OpenAI-compatible API endpoint |
| `analyzer.openrouter.model`       | No       | `qwen/qwen3-vl-8b-instruct`    | Default LLM model              |
| `analyzer.openrouter.timeout`     | No       | `60`                           | Request timeout in seconds     |
| `analyzer.openrouter.retry_times` | No       | `3`                            | Maximum retry attempts         |

Access in code:

```python
from qm_app.services.configuration_service import ConfigurationService

config_service = ConfigurationService()
config = config_service.get_config('analyzer_config')
openrouter_config = config.get('analyzer', {}).get('openrouter', {})
base_url = openrouter_config.get('base_url', 'https://openrouter.ai/api/v1')
```

## Migration Guide

If you have existing code that calls `set_default_openai_client()` in multiple places:

1. **Create** the `openai_client_setup.py` module with the lazy initialization pattern (see Option A above)
2. **Ensure** Django settings has `OPENROUTER_API_KEY` configured
3. **Ensure** `config/analyzer_config.yaml` has the `analyzer.openrouter.base_url` configuration
4. **Add** `ensure_openai_client_initialized()` call at the beginning of each agent factory function
5. **Test** that all agents still work correctly

### Example: After Migration

**After (lazy initialization with singleton pattern):**

```python
# In utils/openai_client_setup.py
from django.conf import settings
from qm_app.services.configuration_service import ConfigurationService
from openai import AsyncOpenAI
from agents import set_default_openai_client

_client_initialized = False
_client_instance = None

def ensure_openai_client_initialized():
    """Ensure client is initialized exactly once."""
    global _client_initialized, _client_instance
    if not _client_initialized:
        _client_instance = _initialize_openai_client()
        set_default_openai_client(_client_instance)
        _client_initialized = True
    return _client_instance

def _initialize_openai_client():
    api_key = getattr(settings, 'OPENROUTER_API_KEY', None)
    config_service = ConfigurationService()
    config = config_service.get_config('analyzer_config')
    openrouter_config = config.get('analyzer', {}).get('openrouter', {})
    base_url = openrouter_config.get('base_url', 'https://openrouter.ai/api/v1')

    return AsyncOpenAI(api_key=api_key, base_url=base_url)
```

```python
# In your agent files - Add lazy initialization call
from agents import Agent
from qm_app.services.qa_service.qa_defects_service.utils.openai_client_setup import (
    ensure_openai_client_initialized,
)

def create_my_agent() -> Agent:
    # Ensure client is initialized (lazy loading)
    ensure_openai_client_initialized()

    # Client is now configured globally
    return Agent(name="MyAgent", model="gpt-4", ...)
```

## Related Documentation

- OpenAI Agents SDK: [Official Documentation](https://github.com/openai/openai-agents-sdk)
- `0_OVERALL_DESIGN.md`: Overall service architecture
- `4_DESIGN_AGENTS.md`: Agent design patterns

---

## Troubleshooting

### Common Issues

#### 401 Error: "Incorrect API key" with OpenRouter

**Symptom:**

```
[non-fatal] Tracing client error 401: {
  "error": {
    "message": "Incorrect API key provided: sk-or-v1***...9f76.
    You can find your API key at https://platform.openai.com/account/api-keys.",
    "type": "invalid_request_error",
    "param": null,
    "code": "invalid_api_key"
  }
}
```

**Root Cause:**  
The OpenAI Agents SDK tries to use the same client for **both** LLM requests **and** tracing/telemetry uploads to OpenAI's servers. When using OpenRouter (or any non-OpenAI endpoint), the API key is valid for OpenRouter but **not valid for OpenAI's tracing service**.

**Solution:**  
Disable tracing by setting `use_for_tracing=False` when calling `set_default_openai_client()`:

```python
# In utils/openai_client_setup.py
def ensure_openai_client_initialized():
    global _client_initialized, _client_instance
    if not _client_initialized:
        _client_instance = _initialize_openai_client()
        # ✅ Set use_for_tracing=False to disable OpenAI tracing
        set_default_openai_client(_client_instance, use_for_tracing=False)
        _client_initialized = True
    return _client_instance
```

**Why this works:**

- `use_for_tracing=False` tells the Agents SDK not to attempt uploading traces to OpenAI's servers
- The LLM requests still go to OpenRouter correctly (via `base_url`)
- The "[non-fatal] Tracing client error 401" messages will disappear

**Alternative (if you need tracing):**  
Set the `OPENAI_API_KEY` environment variable with a separate, valid OpenAI API key specifically for tracing, then call:

```python
from agents import set_tracing_export_api_key
set_tracing_export_api_key("sk-your-openai-api-key-for-tracing")
```

This allows LLM requests to go to OpenRouter while tracing data goes to OpenAI.

---

#### Client Not Being Used by Agents

**Symptom:**  
Agents make requests to the default OpenAI endpoint (https://api.openai.com/v1) instead of your custom `base_url`.

**Root Cause:**  
The `set_default_openai_client()` must be called **before** the `Agent` class is imported or instantiated.

**Solution:**  
Initialize the client at module level, **before** importing from `agents`:

```python
# ✅ CORRECT: Initialize BEFORE importing Agent
from qm_app.services.qa_service.qa_defects_service.utils.openai_client_setup import (
    ensure_openai_client_initialized,
)

# Initialize client at module level
ensure_openai_client_initialized()

# NOW import Agent - it will use the configured client
from agents import Agent, Runner

def create_my_agent() -> Agent:
    # Client is already initialized
    return Agent(...)
```

```python
# ❌ WRONG: Import Agent before initialization
from agents import Agent  # Too early!

def create_my_agent() -> Agent:
    ensure_openai_client_initialized()  # Too late!
    return Agent(...)
```

---

## Changelog

| Version | Date       | Changes                                                                                                                                                                                                      |
| ------- | ---------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 1.2     | 2026-01-19 | Added troubleshooting section for OpenRouter tracing errors; added `use_for_tracing=False` to fix 401 errors; documented module-level initialization requirement to ensure client is set before Agent import |
| 1.1     | 2026-01-19 | Refactored to use lazy initialization with singleton pattern as recommended approach; implemented in production code                                                                                         |
| 1.0     | 2026-01-19 | Initial documentation for centralized OpenAI client configuration                                                                                                                                            |
