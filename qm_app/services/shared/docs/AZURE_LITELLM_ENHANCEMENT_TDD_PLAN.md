# Azure LiteLLM Enhancement TDD Design Plan

> **Status**: Draft  
> **Created**: 2026-02-03  
> **Author**: TDD Architect  
> **Ticket**: N/A  

## 📋 Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Requirements Analysis](#2-requirements-analysis)
3. [Architecture Overview](#3-architecture-overview)
4. [Data Models](#4-data-models)
5. [Configuration Strategy](#5-configuration-strategy)
6. [Implementation Plan](#6-implementation-plan)
7. [Test Strategy](#7-test-strategy)
8. [Skeleton Implementation](#8-skeleton-implementation)
9. [Logging Strategy](#9-logging-strategy)
10. [Verification Guide](#10-verification-guide)

---

## 1. Executive Summary

### 1.1 Problem Statement

The current `SimpleModelFactory` only supports single-profile configurations (`litellm`, `openai`). The new `litellm-azure` profile in `openai_agent_config.yaml` uses a **list-based structure** with multiple named Azure endpoints (4o, 4.1, 5.1, embeddings), which the factory cannot parse.

Additionally, the new Azure settings (`AZURE_51_*`, `AZURE_41_*`) are not yet exposed in Django `settings.py` and `config.py`.

### 1.2 Solution

1. **Add new Azure settings** to `config.py` (Pydantic) and expose in `settings.py`
2. **Enhance `SimpleModelFactory`** with a `name` parameter to select specific Azure endpoints from the list
3. **Create new data models** for Azure profile configuration
4. **Maintain backward compatibility** with existing `litellm` and `openai` profiles

### 1.3 Scope

| In Scope | Out of Scope |
|:---------|:-------------|
| Add `AZURE_51_*` and `AZURE_41_*` to `config.py` | Embedding client creation |
| Expose new settings in `settings.py` | Deprecating old 4o settings |
| Parse `litellm-azure` list-based profile | Migration tooling |
| Add `name` parameter to factory | Production deployment |

---

## 2. Requirements Analysis

### 2.1 Functional Requirements

| ID | Requirement | Priority |
|:---|:------------|:---------|
| FR-1 | Add `AZURE_51_BASE_URL`, `AZURE_51_OPENAI_KEY`, `AZURE_51_API_VERSION` to config | P0 |
| FR-2 | Add `AZURE_41_BASE_URL`, `AZURE_41_OPENAI_KEY`, `AZURE_41_API_VERSION` to config | P0 |
| FR-3 | `SimpleModelFactory.create_model_bundle(role, name)` returns model by Azure endpoint name | P0 |
| FR-4 | When `name` is provided, lookup from `litellm-azure` list | P0 |
| FR-5 | Support `api_version` parameter for Azure models | P1 |
| FR-6 | Fallback to first entry when `name` not found (with warning log) | P2 |

### 2.2 Non-Functional Requirements

| ID | Requirement | Priority |
|:---|:------------|:---------|
| NFR-1 | No breaking changes to existing API | P0 |
| NFR-2 | Functional style, avoid mutation | P1 |
| NFR-3 | Each function ≤ 20 lines | P1 |
| NFR-4 | Full test coverage (happy, negative, edge) | P0 |

### 2.3 Current State Analysis

**`.env` (New Settings)**:

**`openai_agent_config.yaml` (Target Structure)**:
```yaml
default: litellm-azure

litellm-azure:
  - name: 4o
    provider: azure
    base_url: AZURE_4O_BASE_URL
    api_key_setting: AZURE_4O_OPENAI_KEY
    api_version: AZURE_4O_API_VERSION
    default_model: gpt-4o
    include_usage: true
    temperature: 0.0
  - name: 5.1
    provider: azure
    base_url: AZURE_51_BASE_URL
    api_key_setting: AZURE_51_OPENAI_KEY
    api_version: AZURE_51_API_VERSION
    default_model: gpt-5.1
    ...
```

---

## 3. Architecture Overview

### 3.1 Component Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                             .env File                                        │
│  AZURE_51_BASE_URL, AZURE_51_OPENAI_KEY, AZURE_51_API_VERSION               │
│  AZURE_41_BASE_URL, AZURE_41_OPENAI_KEY, AZURE_41_API_VERSION               │
└───────────────────────────────────┬─────────────────────────────────────────┘
                                    │ (loaded by)
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                      quality_management/config.py                            │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  class LLMSettings(BaseSettings):                                    │   │
│  │    AZURE_51_BASE_URL: str                                           │   │
│  │    AZURE_51_OPENAI_KEY: SecretStr                                   │   │
│  │    AZURE_51_API_VERSION: str                                        │   │
│  │    AZURE_41_BASE_URL: str                                           │   │
│  │    AZURE_41_OPENAI_KEY: SecretStr                                   │   │
│  │    AZURE_41_API_VERSION: str                                        │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
└───────────────────────────────────┬─────────────────────────────────────────┘
                                    │ (exposed as)
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                    quality_management/settings.py                            │
│  AZURE_51_BASE_URL = config.llm.AZURE_51_BASE_URL                           │
│  AZURE_51_OPENAI_KEY = config.llm.AZURE_51_OPENAI_KEY.get_secret_value()    │
│  ...                                                                         │
└───────────────────────────────────┬─────────────────────────────────────────┘
                                    │ (resolved by)
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                   agent_model_config.py (Enhanced)                           │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  @dataclass                                                          │   │
│  │  class AzureModelProfile:                                            │   │
│  │    name: str              # "4.1", "5.1", "4o"                       │   │
│  │    provider: str          # "azure"                                  │   │
│  │    base_url: str          # Resolved from Django settings            │   │
│  │    api_key: str           # Resolved from Django settings            │   │
│  │    api_version: str       # Resolved from Django settings            │   │
│  │    default_model: str     # "gpt-4.1", "gpt-5.1"                     │   │
│  │    include_usage: bool                                               │   │
│  │    temperature: float                                                │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
│  load_azure_profile(name: str) -> AzureModelProfile                         │
└───────────────────────────────────┬─────────────────────────────────────────┘
                                    │ (used by)
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                   simple_model_factory.py (Enhanced)                         │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  create_model_bundle(                                                │   │
│  │      role: Optional[str] = None,                                     │   │
│  │      name: Optional[str] = None,    # NEW: Azure endpoint name       │   │
│  │      config_path: Optional[Path] = None,                             │   │
│  │  ) -> AgentModelBundle                                               │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 3.2 Data Flow

```
1. User calls: SimpleModelFactory.create_model_bundle_v2(name="azure/4o")

2. Factory checks: is default profile "litellm-azure"?
   ├── YES → load_azure_profile(name="4.1") → AzureModelProfile
   └── NO  → load_agent_config() → AgentConfigProfile (existing flow)

3. Factory creates LitellmModel with:
   - model: "azure/{default_model}" (e.g., "azure/gpt-4.1")
   - base_url: resolved from Django settings
   - api_key: resolved from Django settings (with SecretStr handling)
   - api_version: resolved from Django settings (Azure-specific)

4. Returns AgentModelBundle(model, temperature, include_usage)
```

---

## 4. Data Models

### 4.1 New Dataclass: `AzureModelProfile`

```python
# File: qm_app/services/shared/models/agent_model_config.py

@dataclass(frozen=True)
class AzureModelProfile:
    """Immutable configuration for a single Azure endpoint.

    Attributes:
        name: Unique identifier (e.g., '4o', '4.1', '5.1')
        provider: Always 'azure' for Azure models
        base_url: Resolved Azure endpoint URL
        api_key: Resolved API key from Django settings
        api_version: Azure API version (e.g., '2025-01-01-preview')
        default_model: Model deployment name (e.g., 'gpt-4.1')
        include_usage: Whether to include usage metrics
        temperature: LLM temperature setting
    """
    name: str
    provider: str
    base_url: str
    api_key: str
    api_version: str
    default_model: str
    include_usage: bool
    temperature: float
```

### 4.2 Updated: `AgentModelBundle`

No changes needed - the existing `AgentModelBundle` is sufficient.

---

## 5. Configuration Strategy

### 5.1 config.py Updates

**File**: `quality_management/config.py`

```python
class LLMSettings(BaseSettings):
    """LLM/AI service settings (Azure OpenAI, LangChain, OpenRouter)."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / '.env',
        extra='ignore',
    )

    # Existing Azure 4o settings
    AZURE_4O_OPENAI_KEY: SecretStr
    AZURE_4O_BASE_URL: str = 'https://test-ai.azure-api.net'
    AZURE_4O_MODEL: str = 'gpt-4o-2024-05-13'
    AZURE_EMBEDDING_MODEL: str = 'text-embedding-3-small'
    AZURE_4O_API_VERSION: str = '2024-02-01'

    # NEW: Azure 5.1 settings
    AZURE_51_BASE_URL: str = ''
    AZURE_51_OPENAI_KEY: SecretStr
    AZURE_51_API_VERSION: str = '2025-01-01-preview'

    # NEW: Azure 4.1 settings
    AZURE_41_BASE_URL: str = ''
    AZURE_41_OPENAI_KEY: SecretStr
    AZURE_41_API_VERSION: str = '2025-01-01-preview'

    # Existing settings...
    LANGCHAIN_API_KEY: SecretStr
    OPENROUTER_API_KEY: SecretStr
    OPENROUTER_BASE_URL: str = 'https://openrouter.ai/api/v1'
    LANGCHAIN_TRACING_V2: bool = True
```

### 5.2 settings.py Updates

**File**: `quality_management/settings.py`

```python
# =============================================================================
# LLM / AI Settings (from Pydantic)
# =============================================================================

# Existing Azure 4o settings
AZURE_4O_OPENAI_KEY = config.llm.AZURE_4O_OPENAI_KEY.get_secret_value()
AZURE_4O_BASE_URL = config.llm.AZURE_4O_BASE_URL
AZURE_4O_MODEL = config.llm.AZURE_4O_MODEL
AZURE_EMBEDDING_MODEL = config.llm.AZURE_EMBEDDING_MODEL
AZURE_4O_API_VERSION = config.llm.AZURE_4O_API_VERSION

# NEW: Azure 5.1 settings
AZURE_51_BASE_URL = config.llm.AZURE_51_BASE_URL
AZURE_51_OPENAI_KEY = config.llm.AZURE_51_OPENAI_KEY.get_secret_value()
AZURE_51_API_VERSION = config.llm.AZURE_51_API_VERSION

# NEW: Azure 4.1 settings
AZURE_41_BASE_URL = config.llm.AZURE_41_BASE_URL
AZURE_41_OPENAI_KEY = config.llm.AZURE_41_OPENAI_KEY.get_secret_value()
AZURE_41_API_VERSION = config.llm.AZURE_41_API_VERSION

# Existing settings...
LANGCHAIN_TRACING_V2 = config.llm.LANGCHAIN_TRACING_V2
LANGCHAIN_API_KEY = config.llm.LANGCHAIN_API_KEY.get_secret_value()
OPENROUTER_API_KEY = config.llm.OPENROUTER_API_KEY.get_secret_value()
OPENROUTER_BASE_URL = config.llm.OPENROUTER_BASE_URL
```

---

## 6. Implementation Plan

### 6.1 Phase 1: Configuration Updates

| Step | File | Action |
|:-----|:-----|:-------|
| 1.1 | `quality_management/config.py` | Add `AZURE_51_*` and `AZURE_41_*` to `LLMSettings` |
| 1.2 | `quality_management/settings.py` | Expose new settings |
| 1.3 | Write unit tests | Verify settings load correctly |

### 6.2 Phase 2: Data Model Enhancement

| Step | File | Action |
|:-----|:-----|:-------|
| 2.1 | `agent_model_config.py` | Add `AzureModelProfile` dataclass |
| 2.2 | `agent_model_config.py` | Add `_parse_azure_profile_section()` |
| 2.3 | `agent_model_config.py` | Add `load_azure_profile(name)` |
| 2.4 | `agent_model_config.py` | Add `list_azure_profile_names()` |
| 2.5 | Write unit tests | Test new parsing functions |

### 6.3 Phase 3: Factory Enhancement

| Step | File | Action |
|:-----|:-----|:-------|
| 3.1 | `simple_model_factory.py` | Add `name` parameter to `create_model_bundle()` |
| 3.2 | `simple_model_factory.py` | Add `_is_azure_profile()` helper |
| 3.3 | `simple_model_factory.py` | Add `_create_azure_model_bundle()` |
| 3.4 | `simple_model_factory.py` | Update factory to branch on profile type |
| 3.5 | Write unit tests | Test new `name` parameter |

### 6.4 Phase 4: Documentation

| Step | File | Action |
|:-----|:-----|:-------|
| 4.1 | `README_LITELLM_MODEL_FACTORY.md` | Update with Azure support |
| 4.2 | Inline docstrings | Complete all public functions |

---

## 7. Test Strategy

### 7.1 Test Matrix

| Test Type | Count | Description |
|:----------|:------|:------------|
| Happy Path | 8 | Standard expected usage |
| Negative Path | 5 | Error handling, invalid inputs |
| Edge Cases | 4 | Boundary conditions |
| Integration | 2 | Real config file tests |

### 7.2 Happy Path Tests

```python
# File: qm_app/services/shared/tests/test_simple_model_factory.py

class TestAzureModelFactory:
    """Tests for Azure model factory functionality."""

    def test_create_azure_bundle_by_name_4_1(self):
        """Create model bundle for Azure 4.1 endpoint."""
        bundle = SimpleModelFactory.create_model_bundle(name="4.1")
        assert bundle.model.model == "azure/gpt-4.1"
        assert bundle.temperature == 0.0

    def test_create_azure_bundle_by_name_5_1(self):
        """Create model bundle for Azure 5.1 endpoint."""
        bundle = SimpleModelFactory.create_model_bundle(name="5.1")
        assert bundle.model.model == "azure/gpt-5.1"

    def test_create_azure_bundle_by_name_4o(self):
        """Create model bundle for Azure 4o endpoint."""
        bundle = SimpleModelFactory.create_model_bundle(name="4o")
        assert bundle.model.model == "azure/gpt-4o"

    def test_create_azure_bundle_first_entry_as_default(self):
        """When name=None with litellm-azure, use first entry."""
        bundle = SimpleModelFactory.create_model_bundle()
        # First entry in yaml is "4o"
        assert bundle.model.model == "azure/gpt-4o"

    def test_backward_compatibility_litellm_profile(self):
        """Existing litellm profile still works."""
        # Switch default to litellm
        bundle = SimpleModelFactory.create_model_bundle_v2(name="azure/4o")
        assert "openrouter" in bundle.model.model

    def test_api_version_included(self):
        """Azure model includes api_version."""
        bundle = SimpleModelFactory.create_model_bundle(name="4.1")
        # api_version should be passed to LitellmModel
        # Verify via model configuration

    def test_list_azure_profile_names(self):
        """List all available Azure endpoint names."""
        names = SimpleModelFactory.list_azure_endpoint_names()
        assert "4o" in names
        assert "4.1" in names
        assert "5.1" in names

    def test_settings_resolution_secret_str(self):
        """SecretStr values are resolved correctly."""
        bundle = SimpleModelFactory.create_model_bundle(name="4.1")
        # API key should not contain SecretStr wrapper
        assert not isinstance(bundle.model._api_key, type(SecretStr))
```

### 7.3 Negative Path Tests

```python
class TestAzureModelFactoryErrors:
    """Error handling tests for Azure model factory."""

    def test_invalid_name_raises_value_error(self):
        """Invalid endpoint name raises ValueError."""
        with pytest.raises(ValueError, match="Azure endpoint 'invalid' not found"):
            SimpleModelFactory.create_model_bundle(name="invalid")

    def test_missing_api_key_raises_error(self):
        """Missing API key in settings raises error on load."""
        with patch.object(settings, 'AZURE_41_OPENAI_KEY', None):
            with pytest.raises(ValueError):
                SimpleModelFactory.create_model_bundle(name="4.1")

    def test_empty_azure_profile_list(self):
        """Empty litellm-azure list raises ValueError."""
        yaml_content = """
default: litellm-azure
litellm-azure: []
"""
        with pytest.raises(ValueError, match="No Azure profiles configured"):
            # Test with temp file

    def test_malformed_azure_entry(self):
        """Malformed Azure entry raises ValueError."""
        # Missing required fields like 'name' or 'base_url'

    def test_name_with_non_azure_profile(self):
        """Using name parameter with non-azure profile logs warning."""
        # When default is 'litellm', name parameter is ignored with warning
```

### 7.4 Edge Case Tests

```python
class TestAzureModelFactoryEdgeCases:
    """Edge case tests for Azure model factory."""

    def test_name_case_sensitivity(self):
        """Name matching is case-sensitive."""
        # "4.1" works, "4.1" does not

    def test_name_with_spaces_trimmed(self):
        """Names with leading/trailing spaces are trimmed."""
        bundle = SimpleModelFactory.create_model_bundle(name="  4.1  ")
        assert bundle.model.model == "azure/gpt-4.1"

    def test_concurrent_cache_access(self):
        """Cache is thread-safe under concurrent access."""
        # Use threading to test concurrent calls

    def test_config_reload_after_reset(self):
        """Config is reloaded after reset_cache()."""
        SimpleModelFactory.create_model_bundle(name="4.1")
        SimpleModelFactory.reset_cache()
        # Modify config, verify new config is loaded
```

### 7.5 Integration Tests

```python
class TestAzureModelFactoryIntegration:
    """Integration tests using real config."""

    def test_real_config_azure_endpoint(self):
        """Load Azure endpoint from real config file."""
        bundle = SimpleModelFactory.create_model_bundle(name="4.1")
        assert bundle is not None
        assert bundle.model is not None

    def test_real_config_all_azure_endpoints(self):
        """Verify all Azure endpoints can be loaded."""
        names = ["4o", "4.1", "5.1"]
        for name in names:
            bundle = SimpleModelFactory.create_model_bundle(name=name)
            assert bundle is not None
```

---

## 8. Skeleton Implementation

### 8.1 `agent_model_config.py` - New Functions

```python
# =============================================================================
# Azure Profile Models and Functions
# =============================================================================


@dataclass(frozen=True)
class AzureModelProfile:
    """Immutable configuration for a single Azure endpoint."""
    name: str
    provider: str
    base_url: str
    api_key: str
    api_version: str
    default_model: str
    include_usage: bool
    temperature: float


def _find_azure_entry_by_name(
    azure_list: list[dict[str, Any]],
    name: str,
) -> dict[str, Any]:
    """Find Azure configuration entry by name.

    Args:
        azure_list: List of Azure profile dictionaries
        name: Name to search for (e.g., '4.1', '5.1')

    Returns:
        Matching entry dictionary

    Raises:
        ValueError: If name not found
    """
    # TODO: Implement
    pass


def _resolve_azure_entry(entry: dict[str, Any]) -> AzureModelProfile:
    """Resolve Django settings in Azure entry and return profile.

    Args:
        entry: Raw Azure profile dictionary from YAML

    Returns:
        AzureModelProfile with resolved values
    """
    # TODO: Implement - resolve base_url, api_key, api_version from settings
    pass


def load_azure_profile(
    name: Optional[str] = None,
    config_path: Optional[Path] = None,
) -> AzureModelProfile:
    """Load Azure profile by name from config.

    Args:
        name: Azure endpoint name (e.g., '4.1'). None uses first entry.
        config_path: Optional custom config path

    Returns:
        Resolved AzureModelProfile

    Raises:
        ValueError: If profile not found or invalid
    """
    # TODO: Implement
    pass


def list_azure_profile_names(
    config_path: Optional[Path] = None,
) -> list[str]:
    """List all available Azure endpoint names.

    Args:
        config_path: Optional custom config path

    Returns:
        List of endpoint names (e.g., ['4o', '4.1', '5.1'])
    """
    # TODO: Implement
    pass
```

### 8.2 `simple_model_factory.py` - Updated Factory

```python
class SimpleModelFactory:
    """Factory for creating agent model bundles from centralized config.

    Supports both single-profile (litellm, openai) and list-based
    (litellm-azure) configurations.

    Usage:
        # OpenRouter model by role
        bundle = SimpleModelFactory.create_model_bundle_v2(name="azure/4o")

        # Azure model by endpoint name
        bundle = SimpleModelFactory.create_model_bundle(name="4.1")

        # Azure model with default endpoint (first in list)
        bundle = SimpleModelFactory.create_model_bundle()
    """

    _cached_config: Optional[AgentConfigProfile] = None
    _cached_azure_profiles: Optional[dict[str, AzureModelProfile]] = None

    @classmethod
    def _get_default_profile_key(
        cls,
        config_path: Optional[Path] = None,
    ) -> str:
        """Get the default profile key from config.

        Returns:
            Profile key (e.g., 'litellm-azure', 'litellm', 'openai')
        """
        # TODO: Implement
        pass

    @classmethod
    def _is_azure_profile(cls, profile_key: str) -> bool:
        """Check if profile key is Azure list-based profile.

        Returns:
            True if profile_key == 'litellm-azure'
        """
        return profile_key == "litellm-azure"

    @classmethod
    def create_model_bundle(
        cls,
        role: Optional[str] = None,
        name: Optional[str] = None,
        config_path: Optional[Path] = None,
    ) -> AgentModelBundle:
        """Create a model bundle for the specified role or Azure endpoint.

        Args:
            role: Agent role name (for litellm/openai profiles)
            name: Azure endpoint name (for litellm-azure profile)
            config_path: Optional custom config path

        Returns:
            AgentModelBundle with configured LitellmModel

        Raises:
            ValueError: If configuration is invalid

        Examples:
            # Azure endpoint by name
            bundle = SimpleModelFactory.create_model_bundle(name="4.1")

            # OpenRouter model by role
            bundle = SimpleModelFactory.create_model_bundle_v2(name="azure/4o")
        """
        profile_key = cls._get_default_profile_key(config_path)

        if cls._is_azure_profile(profile_key):
            return cls._create_azure_model_bundle(name, config_path)
        else:
            return cls._create_standard_model_bundle(role, config_path)

    @classmethod
    def _create_azure_model_bundle(
        cls,
        name: Optional[str],
        config_path: Optional[Path],
    ) -> AgentModelBundle:
        """Create model bundle for Azure endpoint.

        Args:
            name: Azure endpoint name (None uses first entry)
            config_path: Optional custom config path

        Returns:
            AgentModelBundle with Azure LitellmModel
        """
        # TODO: Implement
        # 1. Load Azure profile by name
        # 2. Create LitellmModel with azure/ prefix and api_version
        # 3. Return AgentModelBundle
        pass

    @classmethod
    def _create_standard_model_bundle(
        cls,
        role: Optional[str],
        config_path: Optional[Path],
    ) -> AgentModelBundle:
        """Create model bundle for standard profiles (litellm, openai).

        This is the existing implementation, extracted to a separate method.
        """
        # TODO: Move existing create_model_bundle logic here
        pass

    @classmethod
    def list_azure_endpoint_names(
        cls,
        config_path: Optional[Path] = None,
    ) -> list[str]:
        """List available Azure endpoint names.

        Returns:
            List of names (e.g., ['4o', '4.1', '5.1'])
        """
        return list_azure_profile_names(config_path)

    @classmethod
    def reset_cache(cls) -> None:
        """Reset all cached configurations."""
        cls._cached_config = None
        cls._cached_azure_profiles = None
```

---

## 9. Logging Strategy

### 9.1 Log Points

| Event | Level | Message Template |
|:------|:------|:-----------------|
| Azure profile loaded | INFO | `"Loaded Azure profile: {name}, model: {model}"` |
| Name not found fallback | WARNING | `"Azure endpoint '{name}' not found, using first entry"` |
| Settings resolution | DEBUG | `"Resolved {setting_name} from Django settings"` |
| Cache hit | DEBUG | `"Using cached Azure profile: {name}"` |
| Cache miss | DEBUG | `"Loading Azure profile from config: {name}"` |

### 9.2 Implementation

```python
from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger("simple_model_factory")


def load_azure_profile(name: Optional[str] = None, ...) -> AzureModelProfile:
    """..."""
    logger.debug(f"Loading Azure profile, requested name: {name}")

    profile = _resolve_azure_entry(entry)

    logger.info(f"Loaded Azure profile: {profile.name}, model: {profile.default_model}")
    return profile
```

---

## 10. Verification Guide

### 10.1 Automated Verification

```bash
# Activate virtual environment
source .venv/bin/activate

# Run all related unit tests
python -m pytest \
    qm_app/services/shared/tests/test_simple_model_factory.py \
    qm_app/services/shared/models/tests/test_agent_model_config.py \
    -v --tb=short

# Run with coverage
python -m pytest \
    qm_app/services/shared/tests/test_simple_model_factory.py \
    --cov=qm_app/services/shared \
    --cov-report=term-missing
```

### 10.2 Manual Verification (Debug Playground)

```python
# File: qm_app/services/shared/tests/debug_playground_azure_factory.py

"""
Debug Playground for Azure Model Factory

Run with:
    source .venv/bin/activate
    python -m qm_app.services.shared.tests.debug_playground_azure_factory
"""

import asyncio
from qm_app.services.shared.simple_model_factory import SimpleModelFactory


async def main():
    print("=" * 60)
    print("Azure Model Factory Debug Playground")
    print("=" * 60)

    # Test 1: List available Azure endpoints
    print("\n1. Available Azure Endpoints:")
    names = SimpleModelFactory.list_azure_endpoint_names()
    for name in names:
        print(f"   - {name}")

    # Test 2: Create Azure 4.1 bundle
    print("\n2. Creating Azure 4.1 Bundle:")
    bundle_41 = SimpleModelFactory.create_model_bundle(name="4.1")
    print(f"   Model: {bundle_41.model.model}")
    print(f"   Temperature: {bundle_41.temperature}")

    # Test 3: Create Azure 5.1 bundle
    print("\n3. Creating Azure 5.1 Bundle:")
    bundle_51 = SimpleModelFactory.create_model_bundle(name="5.1")
    print(f"   Model: {bundle_51.model.model}")

    # Test 4: Default (first entry)
    print("\n4. Default Azure Bundle (no name):")
    bundle_default = SimpleModelFactory.create_model_bundle()
    print(f"   Model: {bundle_default.model.model}")

    print("\n" + "=" * 60)
    print("All tests passed!")


if __name__ == "__main__":
    asyncio.run(main())
```

### 10.3 Verification Checklist

| # | Verification Item | Status |
|:--|:------------------|:-------|
| 1 | `config.py` loads without errors | ☐ |
| 2 | `settings.py` exposes `AZURE_51_*` and `AZURE_41_*` | ☐ |
| 3 | `create_model_bundle(name="4.1")` returns correct model | ☐ |
| 4 | `create_model_bundle(name="5.1")` returns correct model | ☐ |
| 5 | `create_model_bundle()` uses first Azure entry | ☐ |
| 6 | `create_model_bundle_v2(name="azure/4o")` still works (backward compat) | ☐ |
| 7 | All unit tests pass | ☐ |
| 8 | Coverage ≥ 90% | ☐ |
| 9 | No lint errors | ☐ |

---

## Appendix A: File Changes Summary

| File | Action | Lines Changed |
|:-----|:-------|:--------------|
| `quality_management/config.py` | Modify | +6 lines |
| `quality_management/settings.py` | Modify | +9 lines |
| `qm_app/services/shared/models/agent_model_config.py` | Modify | +80 lines |
| `qm_app/services/shared/simple_model_factory.py` | Modify | +60 lines |
| `qm_app/services/shared/tests/test_simple_model_factory.py` | Modify | +100 lines |
| `qm_app/services/shared/docs/README_LITELLM_MODEL_FACTORY.md` | Modify | +50 lines |

---

## Appendix B: Dependencies

- No new external dependencies required
- Uses existing:
  - `pydantic-settings` for configuration
  - `agents.extensions.models.litellm_model` for model creation
  - `loguru` for logging (via `LoggerManager`)
