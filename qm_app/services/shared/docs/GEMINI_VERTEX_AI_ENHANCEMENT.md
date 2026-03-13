# LiteLLM Multi-Provider Enhancement

This document describes the unified multi-provider architecture for `SimpleModelFactory` using LiteLLM, with support for Gemini (Vertex AI), Azure OpenAI, and OpenRouter models.

## Configuration Philosophy

**Version 2.0 uses a simplified, name-based configuration:**

- **`name` field** - Unique identifier for the model configuration (e.g., `azure/4o`, `openrouter/claude-sonnet-4.5`)
- **`provider` field** - Specifies the provider type (`azure`, `openrouter`, `vertex_ai`, etc.)
- **`base_url` field** - API endpoint URL or Django setting name
- **`api_key_setting` field** - Django setting name containing the API key
- **`model` field** - The actual model identifier used by the provider
- **Direct lookup by name** - No role or default_model fields

### Configuration Example

```yaml
- name: openrouter/claude-sonnet-4.5
  provider: openrouter
  base_url: OPENROUTER_BASE_URL
  api_key_setting: OPENROUTER_API_KEY
  model: anthropic/claude-sonnet-4.5
  include_usage: true
  temperature: 0.0

- name: azure/4o
  provider: azure
  base_url: AZURE_4O_BASE_URL
  api_key_setting: AZURE_4O_OPENAI_KEY
  api_version: AZURE_4O_API_VERSION
  model: gpt-4o
  include_usage: true
  temperature: 0.0
```

### API Usage

```python
# Load by name - clean and explicit
bundle = SimpleModelFactory.create_model_bundle(name="openrouter/claude-sonnet-4.5")
bundle = SimpleModelFactory.create_model_bundle(name="azure/4o")
bundle = SimpleModelFactory.create_model_bundle(name="vertex_ai/gemini-2.5-pro")
```

### Benefits of This Design

1. **Explicit Naming**: `name` is a unique identifier, not the model itself
2. **Provider Flexibility**: `provider` field clearly indicates which service to use
3. **Clear Separation**: `name` (config ID) vs `model` (provider's model ID)
4. **Easy Discovery**: List all available configurations by name
5. **No Ambiguity**: Direct name-based lookup eliminates confusion

## Overview

The LiteLLM enhancement provides:
1. **Unified Configuration**: Single configuration file for all LLM providers
2. **Name-Based Lookup**: Access any model by its unique configuration name
3. **Provider Support**: OpenRouter, Azure OpenAI, Vertex AI, and direct OpenAI
4. **Flexible Authentication**: Django settings integration for secure credential management
5. **Consistent API**: Same factory pattern regardless of provider

## Quick Start

### Configuration Structure

```yaml
# config/openai_agent_config_v2.yaml
- name: openrouter/claude-sonnet-4.5
  provider: openrouter
  base_url: OPENROUTER_BASE_URL
  api_key_setting: OPENROUTER_API_KEY
  model: anthropic/claude-sonnet-4.5
  include_usage: true
  temperature: 0.0

- name: azure/4o
  provider: azure
  base_url: AZURE_4O_BASE_URL
  api_key_setting: AZURE_4O_OPENAI_KEY
  api_version: AZURE_4O_API_VERSION
  model: gpt-4o
  include_usage: true
  temperature: 0.0

- name: vertex_ai/gemini-2.5-pro
  provider: vertex_ai
  project_id: VERTEX_AI_PROJECT_ID
  service_account_json_path: VERTEX_AI_SERVICE_ACCOUNT_JSON_PATH
  model: gemini-2.5-pro
  include_usage: true
  temperature: 0.0
```

### Python Usage

```python
from qm_app.services.shared.simple_model_factory import SimpleModelFactory

# Load any model by name
bundle = SimpleModelFactory.create_model_bundle(name="openrouter/claude-sonnet-4.5")
bundle = SimpleModelFactory.create_model_bundle(name="azure/4o")
bundle = SimpleModelFactory.create_model_bundle(name="vertex_ai/gemini-2.5-pro")

# Use in an agent
from agents import Agent, ModelSettings

agent = Agent(
    name="MyAgent",
    instructions="You are a helpful AI assistant.",
    model=bundle.model,
    model_settings=ModelSettings(temperature=bundle.temperature),
)

result = agent.run("What is the capital of France?")
print(result.output)
```

## Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                   openai_agent_config_v2.yaml                    │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │ List of Model Configurations (name-based lookup)         │   │
│  │                                                            │   │
│  │ - name: openrouter/claude-sonnet-4.5                     │   │
│  │   provider: openrouter                                    │   │
│  │   base_url: OPENROUTER_BASE_URL                          │   │
│  │   api_key_setting: OPENROUTER_API_KEY                    │   │
│  │   model: anthropic/claude-sonnet-4.5                     │   │
│  │                                                            │   │
│  │ - name: azure/4o                                          │   │
│  │   provider: azure                                         │   │
│  │   base_url: AZURE_4O_BASE_URL                           │   │
│  │   api_key_setting: AZURE_4O_OPENAI_KEY                   │   │
│  │   api_version: AZURE_4O_API_VERSION                      │   │
│  │   model: gpt-4o                                           │   │
│  │                                                            │   │
│  │ - name: vertex_ai/gemini-2.5-pro                          │   │
│  │   provider: vertex_ai                                     │   │
│  │   project_id: VERTEX_AI_PROJECT_ID                       │   │
│  │   service_account_json_path: VERTEX_AI_SERVICE_...       │   │
│  │   model: gemini-2.5-pro                                  │   │
│  └──────────────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────────────┘
                                   │
                                   ▼
┌──────────────────────────────────────────────────────────────────┐
│                       SimpleModelFactory                         │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │ Configuration Loading:                                    │  │
│  │   1. Load YAML configuration file                         │  │
│  │   2. Find entry by name                                   │  │
│  │   3. Resolve Django settings for credentials              │  │
│  │   4. Route to provider-specific handler:                 │  │
│  │      - openrouter → OpenRouter API                       │  │
│  │      - azure → Azure OpenAI API                          │  │
│  │      - vertex_ai → Google Vertex AI API                  │  │
│  │      - openai → Direct OpenAI API                        │  │
│  │                                                            │  │
│  │ create_model_bundle(name="azure/4o")                     │  │
│  │   → Find config entry by name                             │  │
│  │   → Resolve Django settings                               │  │
│  │   → Set provider-specific environment variables           │  │
│  │   → Returns AgentModelBundle(LitellmModel, settings)     │  │
│  └───────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────┘
                                   │
                                   ▼
┌──────────────────────────────────────────────────────────────────┐
│                    LiteLLM → Multiple Providers                  │
│  ┌────────────────┬──────────────┬────────────────────────────┐ │
│  │ OpenRouter     │ Azure OpenAI │ Vertex AI (Gemini)         │ │
│  │ Direct OpenAI  │              │                            │ │
│  └────────────────┴──────────────┴────────────────────────────┘ │
└──────────────────────────────────────────────────────────────────┘
```

### Configuration Fields

**Common Fields (All Providers):**
- `name`: Unique configuration identifier (e.g., `azure/4o`, `openrouter/claude-sonnet-4.5`)
- `model`: Provider's model identifier
- `temperature`: Model temperature (0.0-1.0)
- `include_usage`: Track usage metrics (boolean)

**Provider-Specific Fields:**

1. **OpenRouter (`provider: openrouter`):**
   - `base_url`: Django setting name for OpenRouter API endpoint
   - `api_key_setting`: Django setting name for API key

2. **Azure OpenAI (`provider: azure`):**
   - `base_url`: Django setting name for Azure endpoint
   - `api_key_setting`: Django setting name for Azure key
   - `api_version`: Django setting name for API version

3. **Vertex AI (`provider: vertex_ai`):**
   - `project_id`: Django setting name for GCP project
   - `service_account_json_path`: Django setting name for service account JSON file path

4. **Direct OpenAI (provider omitted):**
   - `base_url`: OpenAI API endpoint or Django setting
   - `api_key_setting`: Django setting name for API key

## Usage Examples

### Basic Usage

```python
from qm_app.services.shared.simple_model_factory import SimpleModelFactory
from agents import Agent, ModelSettings

# Load model by name
bundle = SimpleModelFactory.create_model_bundle(name="openrouter/claude-sonnet-4.5")

# Use in an Agent
agent = Agent(
    name="MyAgent",
    instructions="You are a helpful AI assistant.",
    model=bundle.model,
    model_settings=ModelSettings(
        temperature=bundle.temperature,
    ),
)

# Run the agent
result = agent.run("What is the capital of France?")
print(result.output)
```

### Using Different Providers

```python
# OpenRouter model
openrouter_bundle = SimpleModelFactory.create_model_bundle(
    name="openrouter/claude-sonnet-4.5"
)

# Azure OpenAI model
azure_bundle = SimpleModelFactory.create_model_bundle(name="azure/4o")

# Gemini via Vertex AI
gemini_bundle = SimpleModelFactory.create_model_bundle(name="vertex_ai/gemini-2.5-pro")

# Direct OpenAI
openai_bundle = SimpleModelFactory.create_model_bundle(name="openai/gpt-4o-mini")
```

### Listing Available Models

```python
# List all configured model names
models = SimpleModelFactory.list_model_names()
print(models)  
# Output: ['openrouter/claude-sonnet-4.5', 'azure/4o', 'vertex_ai/gemini-2.5-pro', ...]

# List models by provider
openrouter_models = [m for m in models if m.startswith('openrouter/')]
azure_models = [m for m in models if m.startswith('azure/')]
```

## Configuration

### 1. YAML Configuration Structure

The configuration file (`config/openai_agent_config_v2.yaml`) is a list of model configurations:

```yaml
# OpenRouter Models
- name: openrouter/claude-sonnet-4.5
  provider: openrouter
  base_url: OPENROUTER_BASE_URL
  api_key_setting: OPENROUTER_API_KEY
  model: anthropic/claude-sonnet-4.5
  include_usage: true
  temperature: 0.0

- name: openrouter/llama-3.3-70b-instruct
  provider: openrouter
  base_url: OPENROUTER_BASE_URL
  api_key_setting: OPENROUTER_API_KEY
  model: meta-llama/llama-3.3-70b-instruct
  include_usage: true
  temperature: 0.0

# Azure OpenAI Models
- name: azure/4o
  provider: azure
  base_url: AZURE_4O_BASE_URL
  api_key_setting: AZURE_4O_OPENAI_KEY
  api_version: AZURE_4O_API_VERSION
  model: gpt-4o
  include_usage: true
  temperature: 0.0

- name: azure/small-embedding
  provider: azure
  base_url: AZURE_4O_BASE_URL
  api_key_setting: AZURE_4O_OPENAI_KEY
  api_version: AZURE_4O_API_VERSION
  model: text-embedding-3-small
  include_usage: true
  temperature: 0.0

# Gemini / Vertex AI Models
- name: vertex_ai/gemini-2.5-pro
  provider: vertex_ai
  project_id: VERTEX_AI_PROJECT_ID
  service_account_json_path: VERTEX_AI_SERVICE_ACCOUNT_JSON_PATH
  model: gemini-2.5-pro
  include_usage: true
  temperature: 0.0

- name: vertex_ai/gemini-2.0-flash-exp
  provider: vertex_ai
  project_id: VERTEX_AI_PROJECT_ID
  service_account_json_path: VERTEX_AI_SERVICE_ACCOUNT_JSON_PATH
  model: gemini-2.0-flash-exp
  include_usage: true
  temperature: 0.3

# Direct OpenAI (provider omitted)
- name: openai/gpt-4o-mini
  base_url: OPENAI_BASE_URL
  api_key_setting: OPENAI_API_KEY
  model: gpt-4o-mini
  temperature: 0.0
```

**Field Descriptions:**

| Field | Required | Description | Example |
|:------|:---------|:------------|:--------|
| `name` | Yes | Unique configuration identifier | `azure/4o`, `openrouter/claude-sonnet-4.5` |
| `provider` | Provider-dependent | Provider type | `azure`, `openrouter`, `vertex_ai` |
| `base_url` | Provider-dependent | Django setting name for API endpoint | `OPENROUTER_BASE_URL`, `AZURE_4O_BASE_URL` |
| `api_key_setting` | Provider-dependent | Django setting name for API key | `OPENROUTER_API_KEY`, `AZURE_4O_OPENAI_KEY` |
| `api_version` | Azure only | Django setting name for API version | `AZURE_4O_API_VERSION` |
| `project_id` | Vertex AI only | Django setting name for GCP project | `VERTEX_AI_PROJECT_ID` |
| `service_account_json_path` | Vertex AI only | Django setting name for service account JSON file path | `VERTEX_AI_SERVICE_ACCOUNT_JSON_PATH` |
| `model` | Yes | Provider's model identifier | `gpt-4o`, `anthropic/claude-sonnet-4.5` |
| `temperature` | No | Model temperature (0.0-1.0) | `0.0`, `0.7` |
| `include_usage` | No | Track usage metrics | `true`, `false` |

### 2. Django Settings Configuration

**Reuse Existing LLMSettings** - Only add Gemini/Vertex AI configuration to the existing `LLMSettings` class in `quality_management/config.py`:

```python
class LLMSettings(BaseSettings):
    """LLM/AI service settings (Azure OpenAI, LangChain, OpenRouter)."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / '.env',
        extra='ignore',
    )

    # ... existing fields (AZURE_4O_*, AZURE_41_*, OPENROUTER_*, etc.) ...

    # ========================================================================
    # Vertex AI / Gemini Configuration (NEW)
    # ========================================================================
    
    VERTEX_AI_PROJECT_ID: str = ''
    """GCP Project ID for Vertex AI (e.g., 'my-gcp-project-123')"""
    
    VERTEX_AI_SERVICE_ACCOUNT_JSON_PATH: str = '/app/config/gcp-service-account.json'
    """Path to mounted GCP service account JSON file (mounted via docker-compose)"""
    
    VERTEX_AI_LOCATION: str = 'us-central1'
    """Vertex AI region/location (default: us-central1)"""
```

**Note**: The existing settings in `quality_management/settings.py` already expose LLMSettings fields. Add only the Vertex AI fields:

```python
# ... existing LLM settings ...

# Vertex AI / Gemini Settings (NEW)
VERTEX_AI_PROJECT_ID = config.llm.VERTEX_AI_PROJECT_ID
VERTEX_AI_SERVICE_ACCOUNT_JSON_PATH = config.llm.VERTEX_AI_SERVICE_ACCOUNT_JSON_PATH
VERTEX_AI_LOCATION = config.llm.VERTEX_AI_LOCATION
```

### 3. Environment Variables (.env)

**Reuse Existing Settings** - The existing `.env` file already contains `OPENROUTER_API_KEY`, `AZURE_4O_*`, `AZURE_41_*` settings from `LLMSettings`. Only add Vertex AI configuration:

```bash
# ============================================================================
# Vertex AI / Gemini Configuration (NEW)
# ============================================================================
VERTEX_AI_PROJECT_ID=your-gcp-project-id-here
VERTEX_AI_SERVICE_ACCOUNT_JSON_PATH=/app/config/gcp-service-account.json
VERTEX_AI_LOCATION=us-central1
```

### 4. Docker Compose Volume Mount

Add a volume mount in `docker-compose.yml` and `docker-compose.dev.yml` to mount the GCP service account JSON file:

```yaml
services:
  web:
    # ... existing configuration ...
    volumes:
      - ./config/gcp-service-account.json:/app/config/gcp-service-account.json:ro
      # ... other existing volumes ...
    environment:
      - VERTEX_AI_SERVICE_ACCOUNT_JSON_PATH=/app/config/gcp-service-account.json
      # ... other existing environment variables ...
```

**Security Notes:**
1. **Never commit the service account JSON file** - Add `config/gcp-service-account.json` to `.gitignore`
2. **Read-only mount** - Use `:ro` flag to prevent container from modifying the file
3. **File permissions** - Ensure the file is readable by the container user (typically `chmod 644`)

**Credential Setup Steps:**
1. Create the GCP service account in Google Cloud Console
2. Download the service account JSON key file
3. Place it in the project's `config/` directory as `gcp-service-account.json`
4. Verify it's excluded from git (`git check-ignore config/gcp-service-account.json`)
5. Set correct file permissions: `chmod 644 config/gcp-service-account.json`
6. Restart Docker containers to mount the file

### 5. YAML Configuration File Update

Update `config/openai_agent_config_v2.yaml` to include Gemini/Vertex AI models (existing Azure/OpenRouter models remain unchanged):

```yaml
# Gemini / Vertex AI Models
- name: vertex_ai/gemini-2.5-pro
  provider: vertex_ai
  project_id: VERTEX_AI_PROJECT_ID
  service_account_json_path: VERTEX_AI_SERVICE_ACCOUNT_JSON_PATH
  model: gemini-2.5-pro
  include_usage: true
  temperature: 0.0

- name: vertex_ai/gemini-2.0-flash-exp
  provider: vertex_ai
  project_id: VERTEX_AI_PROJECT_ID
  service_account_json_path: VERTEX_AI_SERVICE_ACCOUNT_JSON_PATH
  model: gemini-2.0-flash-exp
  include_usage: true
  temperature: 0.3
```

### 6. Service Account Setup (GCP Console) [DONE]

1. **Create Service Account:**
   - Go to [GCP Console → IAM & Admin → Service Accounts](https://console.cloud.google.com/iam-admin/serviceaccounts)
   - Click "Create Service Account"
   - Name: `vertex-ai-apim-sa`
   - ID: Will auto-generate

2. **Grant Permissions:**
   - Role: `Vertex AI User`
   - Optional: `Vertex AI Service Agent` for advanced features

3. **Create Key:**
   - Click on the service account
   - Go to "Keys" tab
   - Click "Add Key" → "Create new key"
   - Choose JSON format
   - Download and save securely

4. **Enable Vertex AI API:**
   - Go to [API Library](https://console.cloud.google.com/apis/library)
   - Search for "Vertex AI API"
   - Click "Enable"

## Available Models

### Configuration Examples by Provider

**OpenRouter Models:**
```yaml
- name: openrouter/claude-sonnet-4.5
  provider: openrouter
  model: anthropic/claude-sonnet-4.5
  # Complex reasoning, analysis

- name: openrouter/llama-3.3-70b-instruct
  provider: openrouter
  model: meta-llama/llama-3.3-70b-instruct
  # Open source alternative

- name: openrouter/gpt-4o
  provider: openrouter
  model: openai/gpt-4o
  # General purpose tasks
```

**Azure OpenAI Models:**
```yaml
- name: azure/4o
  provider: azure
  model: gpt-4o
  # GPT-4o on Azure

- name: azure/small-embedding
  provider: azure
  model: text-embedding-3-small
  # Text embeddings

- name: azure/large-embedding
  provider: azure
  model: text-embedding-3-large
  # High-quality embeddings
```

**Gemini / Vertex AI Models:**
```yaml
- name: vertex_ai/gemini-2.5-pro
  provider: vertex_ai
  model: gemini-2.5-pro
  # Most capable, complex reasoning

- name: vertex_ai/gemini-2.0-flash-exp
  provider: vertex_ai
  model: gemini-2.0-flash-exp
  # Fast, experimental

- name: vertex_ai/gemini-1.5-pro
  provider: vertex_ai
  model: gemini-1.5-pro
  # Previous generation, stable
```

**Model Selection Guidelines:**
- **Pro models** (GPT-4, Claude Sonnet, Gemini Pro): Use for complex tasks requiring deep reasoning
- **Flash/Fast models** (Gemini Flash, GPT-4o-mini): Use for speed-critical applications
- **Embedding models**: Use for text embeddings and similarity search
- **Open source models** (Llama): Use for privacy or cost-sensitive applications

## Implementation Details

### Code Changes Required

#### 1. Add ModelProfile Data Model

File: `qm_app/services/shared/models/agent_model_config.py`

```python
@dataclass(frozen=True)
class ModelProfile:
    """Immutable configuration for a model endpoint.
    
    Attributes:
        name: Unique configuration identifier (e.g., 'azure/4o', 'openrouter/claude-sonnet-4.5', 'vertex_ai/gemini-2.5-pro')
        provider: Provider type ('azure', 'openrouter', 'vertex_ai', etc.)
        model: Provider's model identifier
        base_url: API endpoint URL (resolved from Django settings if needed)
        api_key: API key (resolved from Django settings)
        api_version: API version (Azure only, resolved from Django settings)
        project_id: GCP project ID (Vertex AI only, resolved from Django settings)
        service_account_json_path: Path to service account JSON file (Vertex AI only, mounted via Docker)
        include_usage: Whether to include usage metrics
        temperature: LLM temperature setting
    """
    name: str
    provider: Optional[str]
    model: str
    base_url: Optional[str] = None
    api_key: Optional[str] = None
    api_version: Optional[str] = None
    project_id: Optional[str] = None
    service_account_json_path: Optional[str] = None
    include_usage: bool = True
    temperature: float = 0.0
```

#### 2. Add Configuration Loading Functions

File: `qm_app/services/shared/models/agent_model_config.py`

```python
def _find_config_entry_by_name(
    config_list: list[dict[str, Any]],
    name: str,
) -> dict[str, Any]:
    """Find configuration entry by name.
    
    Args:
        config_list: List of configuration entries
        name: Configuration name to find
        
    Returns:
        Configuration entry dict
        
    Raises:
        ValueError: If name not found
    """
    name_trimmed = name.strip() if name else ""
    for entry in config_list:
        if entry.get("name") == name_trimmed:
            return entry
    
    available = [e.get("name") for e in config_list if e.get("name")]
    raise ValueError(
        f"Configuration '{name_trimmed}' not found. "
        f"Available: {available}"
    )


def _resolve_config_entry(entry: dict[str, Any]) -> ModelProfile:
    """Resolve Django settings in configuration entry and return profile.
    
    Args:
        entry: Configuration entry from YAML
        
    Returns:
        Resolved ModelProfile
        
    Raises:
        ValueError: If required fields are missing
    """
    name = entry.get("name")
    if not name:
        raise ValueError("Configuration entry missing 'name' field")
    
    provider = entry.get("provider")
    model = entry.get("model")
    
    if not model:
        raise ValueError(f"Configuration '{name}': missing 'model' field")
    
    # Resolve provider-specific fields
    base_url = None
    api_key = None
    api_version = None
    project_id = None
    service_account_json_path = None
    
    if provider == "azure":
        base_url = _resolve_setting_value(entry.get("base_url"))
        api_key = _resolve_setting_value(entry.get("api_key_setting"))
        api_version = _resolve_setting_value(entry.get("api_version"))
        
        if not base_url:
            raise ValueError(f"Configuration '{name}': base_url not resolved")
        if not api_key:
            raise ValueError(f"Configuration '{name}': api_key_setting not resolved")
        if not api_version:
            raise ValueError(f"Configuration '{name}': api_version not resolved")
    
    elif provider == "vertex_ai":
        project_id = _resolve_setting_value(entry.get("project_id"))
        service_account_json_path = _resolve_setting_value(entry.get("service_account_json_path"))
        
        if not project_id:
            raise ValueError(f"Configuration '{name}': project_id not resolved")
        if not service_account_json_path:
            raise ValueError(f"Configuration '{name}': service_account_json_path not resolved")
    
    elif provider == "openrouter" or not provider:
        # OpenRouter or direct API
        base_url = entry.get("base_url")  # Django setting name
        if base_url:
            # Resolve Django setting
            base_url = _resolve_setting_value(base_url)
        
        api_key = _resolve_setting_value(entry.get("api_key_setting"))
        
        if not api_key:
            raise ValueError(f"Configuration '{name}': api_key_setting not resolved")
    
    return ModelProfile(
        name=name,
        provider=provider,
        model=model,
        base_url=base_url,
        api_key=api_key,
        api_version=api_version,
        project_id=project_id,
        service_account_json_path=service_account_json_path,
        include_usage=entry.get("include_usage", True),
        temperature=entry.get("temperature", 0.0),
    )


def load_model_profile(
    name: str,
    config_path: Optional[Path] = None,
) -> ModelProfile:
    """Load model profile by name from config.
    
    Args:
        name: Configuration name (e.g., 'azure/4o', 'openrouter/claude-sonnet-4.5', 'vertex_ai/gemini-2.5-pro')
        config_path: Optional custom config path
        
    Returns:
        Resolved ModelProfile
        
    Raises:
        ValueError: If profile not found or invalid
        FileNotFoundError: If config file doesn't exist
    
    Example:
        >>> profile = load_model_profile(name="azure/4o")
        >>> print(profile.model)
        'gpt-4o'
    """
    from qm_app.utils.logger import LoggerManager
    logger = LoggerManager.get_logger("agent_model_config")
    
    if config_path is None:
        config_path = Path(settings.BASE_DIR) / "config" / "openai_agent_config_v2.yaml"
    
    config = _read_yaml_config(config_path)
    
    # Config is a list of entries
    if not isinstance(config, list):
        raise ValueError(
            "Configuration must be a list of model entries"
        )
    
    if len(config) == 0:
        raise ValueError("Configuration list is empty")
    
    logger.debug(f"Loading model profile by name: {name}")
    entry = _find_config_entry_by_name(config, name)
    
    profile = _resolve_config_entry(entry)
    logger.info(f"Loaded model profile: {profile.name} (provider: {profile.provider})")
    return profile


def list_model_profile_names(
    config_path: Optional[Path] = None,
) -> list[str]:
    """List all available model configuration names.
    
    Args:
        config_path: Optional custom config path
        
    Returns:
        List of names (e.g., ['azure/4o', 'openrouter/claude-sonnet-4.5', 'vertex_ai/gemini-2.5-pro'])
        
    Raises:
        ValueError: If configuration is invalid
    """
    if config_path is None:
        config_path = Path(settings.BASE_DIR) / "config" / "openai_agent_config_v2.yaml"
    
    config = _read_yaml_config(config_path)
    
    if not isinstance(config, list):
        return []
    
    return [entry.get("name", "") for entry in config if entry.get("name")]
```

#### 3. Update SimpleModelFactory

File: `qm_app/services/shared/simple_model_factory.py`

```python
@classmethod
def create_model_bundle(
    cls,
    name: str,
    config_path: Optional[Path] = None,
) -> AgentModelBundle:
    """Create a model bundle for the specified configuration name.
    
    This method:
    1. Loads model profile by name from configuration
    2. Routes to provider-specific handler based on provider field
    3. Returns bundle with configured LitellmModel
    
    Args:
        name: Configuration name (e.g., 'azure/4o', 'openrouter/claude-sonnet-4.5', 'vertex_ai/gemini-2.5-pro')
        config_path: Optional custom config path for testing
        
    Returns:
        AgentModelBundle with configured LitellmModel
        
    Examples:
        # Azure OpenAI
        bundle = SimpleModelFactory.create_model_bundle(name="azure/4o")
        
        # OpenRouter
        bundle = SimpleModelFactory.create_model_bundle(name="openrouter/claude-sonnet-4.5")
        
        # Gemini / Vertex AI
        bundle = SimpleModelFactory.create_model_bundle(name="vertex_ai/gemini-2.5-pro")
        
        # Direct OpenAI
        bundle = SimpleModelFactory.create_model_bundle(name="openai/gpt-4o-mini")
    """
    from qm_app.services.shared.models.agent_model_config import load_model_profile
    
    # Load profile by name
    profile = load_model_profile(name=name, config_path=config_path)
    
    # Route to provider-specific handler
    if profile.provider == "azure":
        return cls._create_azure_model_bundle_from_profile(profile)
    elif profile.provider == "vertex_ai":
        return cls._create_vertex_ai_model_bundle_from_profile(profile)
    elif profile.provider == "openrouter":
        return cls._create_openrouter_model_bundle_from_profile(profile)
    else:
        # Default: direct API (OpenAI, etc.)
        return cls._create_direct_model_bundle_from_profile(profile)


@classmethod
def _create_azure_model_bundle_from_profile(
    cls,
    profile: ModelProfile,
) -> AgentModelBundle:
    """Create model bundle for Azure OpenAI.
    
    Args:
        profile: Resolved ModelProfile with Azure configuration
        
    Returns:
        AgentModelBundle with Azure OpenAI LitellmModel
    """
    # Create LiteLLM model with azure/ prefix
    model_id = f"azure/{profile.model}"
    
    # Create LiteLLM model
    model = LitellmModel(
        model=model_id,
        api_base=profile.base_url,
        api_key=profile.api_key,
        api_version=profile.api_version,
    )
    
    return AgentModelBundle(
        model=model,
        temperature=profile.temperature,
        include_usage=profile.include_usage,
    )


@classmethod
def _create_vertex_ai_model_bundle_from_profile(
    cls,
    profile: ModelProfile,
) -> AgentModelBundle:
    """Create model bundle for Vertex AI / Gemini.
    
    This method:
    1. Sets Vertex AI environment variables
    2. Creates LitellmModel with vertex_ai/ prefix
    3. Returns bundle with configuration
    
    Args:
        profile: Resolved ModelProfile with Vertex AI configuration
        
    Returns:
        AgentModelBundle with Gemini LitellmModel
        
    Environment Variables Set:
        - VERTEX_PROJECT: GCP project ID
        - VERTEX_LOCATION: Vertex AI region
        - GOOGLE_APPLICATION_CREDENTIALS or VERTEX_AI_SERVICE_ACCOUNT
    """
    import os
    
    # Create model with vertex_ai/ prefix for LiteLLM
    model_id = f"vertex_ai/{profile.model}"
    
    # Set environment variables for LiteLLM
    os.environ["VERTEX_PROJECT"] = profile.project_id
    os.environ["VERTEX_LOCATION"] = "us-central1"  # Default region
    
    # Set service account credentials file path (mounted via Docker)
    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = profile.service_account_json_path
    
    # Create LiteLLM model
    model = LitellmModel(model=model_id)
    
    return AgentModelBundle(
        model=model,
        temperature=profile.temperature,
        include_usage=profile.include_usage,
    )


@classmethod
def _create_openrouter_model_bundle_from_profile(
    cls,
    profile: ModelProfile,
) -> AgentModelBundle:
    """Create model bundle for OpenRouter.
    
    Args:
        profile: Resolved ModelProfile with OpenRouter configuration
        
    Returns:
        AgentModelBundle with OpenRouter LitellmModel
    """
    # Create LiteLLM model with openrouter/ prefix
    model_id = f"openrouter/{profile.model}"
    
    model = LitellmModel(
        model=model_id,
        api_base=profile.base_url,
        api_key=profile.api_key,
    )
    
    return AgentModelBundle(
        model=model,
        temperature=profile.temperature,
        include_usage=profile.include_usage,
    )


@classmethod
def _create_direct_model_bundle_from_profile(
    cls,
    profile: ModelProfile,
) -> AgentModelBundle:
    """Create model bundle for direct API (OpenAI, etc.).
    
    Args:
        profile: Resolved ModelProfile with direct API configuration
        
    Returns:
        AgentModelBundle with direct API LitellmModel
    """
    model = LitellmModel(
        model=profile.model,
        api_base=profile.base_url,
        api_key=profile.api_key,
    )
    
    return AgentModelBundle(
        model=model,
        temperature=profile.temperature,
        include_usage=profile.include_usage,
    )


@classmethod
def list_model_names(
    cls,
    config_path: Optional[Path] = None,
) -> list[str]:
    """List available model configuration names.
    
    Args:
        config_path: Optional custom config path
        
    Returns:
        List of names (e.g., ['azure/4o', 'openrouter/claude-sonnet-4.5', 'vertex_ai/gemini-2.5-pro'])
        
    Example:
        >>> names = SimpleModelFactory.list_model_names()
        >>> print(names)
        ['openrouter/claude-sonnet-4.5', 'azure/4o', 'vertex_ai/gemini-2.5-pro']
    """
    from qm_app.services.shared.models.agent_model_config import list_model_profile_names
    return list_model_profile_names(config_path)
```

## API Reference

### `SimpleModelFactory`

```python
class SimpleModelFactory:
    @classmethod
    def create_model_bundle(
        cls,
        name: str,
        config_path: Optional[Path] = None,
    ) -> AgentModelBundle:
        """Create a model bundle for the specified configuration name.
        
        Args:
            name: Configuration name (e.g., 'azure/4o', 'openrouter/claude-sonnet-4.5', 'vertex_ai/gemini-2.5-pro')
            config_path: Optional custom config path
            
        Returns:
            AgentModelBundle with configured LitellmModel
        
        Examples:
            # Azure OpenAI
            bundle = SimpleModelFactory.create_model_bundle(name="azure/4o")
            
            # OpenRouter
            bundle = SimpleModelFactory.create_model_bundle(name="openrouter/claude-sonnet-4.5")
            
            # Gemini
            bundle = SimpleModelFactory.create_model_bundle(name="vertex_ai/gemini-2.5-pro")
        """
    
    @classmethod
    def list_model_names(
        cls,
        config_path: Optional[Path] = None,
    ) -> list[str]:
        """List available model configuration names.
        
        Returns:
            List of names (e.g., ['azure/4o', 'openrouter/claude-sonnet-4.5', 'vertex_ai/gemini-2.5-pro'])
        """
```

### `ModelProfile`

```python
@dataclass(frozen=True)
class ModelProfile:
    name: str                              # Unique configuration identifier
    provider: Optional[str]                # Provider type ('azure', 'openrouter', 'vertex_ai')
    model: str                             # Provider's model identifier
    base_url: Optional[str] = None         # API endpoint URL
    api_key: Optional[str] = None          # API key
    api_version: Optional[str] = None      # API version (Azure only)
    project_id: Optional[str] = None       # GCP project ID (Vertex AI only)
    service_account_json_path: Optional[str] = None  # Service account JSON file path (Vertex AI only, mounted)
    include_usage: bool = True             # Track usage metrics
    temperature: float = 0.0               # LLM temperature
```

## Error Handling

The factory provides comprehensive error handling:

```python
# Invalid configuration name
try:
    bundle = SimpleModelFactory.create_model_bundle(name="invalid-config")
except ValueError as e:
    print(e)  # "Configuration 'invalid-config' not found. Available: ['azure/4o', 'openrouter/claude-sonnet-4.5', 'vertex_ai/gemini-2.5-pro', ...]"

# Missing credentials
try:
    bundle = SimpleModelFactory.create_model_bundle(name="azure/4o")
except ValueError as e:
    print(e)  # "Configuration 'azure/4o': api_key_setting not resolved"

# Empty configuration
try:
    bundle = SimpleModelFactory.create_model_bundle(name="test")
except ValueError as e:
    print(e)  # "Configuration list is empty"

# Invalid Vertex AI service account JSON
try:
    bundle = SimpleModelFactory.create_model_bundle(name="vertex_ai/gemini-2.5-pro")
except Exception as e:
    print(e)  # LiteLLM authentication error
```

## Testing

### Unit Tests

Create file: `qm_app/services/shared/tests/test_model_factory_v2.py`

```python
import pytest
from pathlib import Path
from qm_app.services.shared.simple_model_factory import SimpleModelFactory
from qm_app.services.shared.models.agent_model_config import (
    load_model_profile,
    list_model_profile_names,
)

class TestModelFactoryV2:
    @pytest.fixture(autouse=True)
    def reset_factory(self):
        """Reset factory cache before each test."""
        SimpleModelFactory.reset_cache()
        yield
    
    def test_load_profile_by_name(self):
        """Test loading model profile by name."""
        profile = load_model_profile(name="azure/4o")
        assert profile.name == "azure/4o"
        assert profile.provider == "azure"
        assert profile.model == "gpt-4o"
    
    def test_create_azure_bundle(self):
        """Test creating Azure model bundle."""
        bundle = SimpleModelFactory.create_model_bundle(name="azure/4o")
        assert bundle.model is not None
        assert bundle.temperature == 0.0
        assert bundle.include_usage is True
    
    def test_create_openrouter_bundle(self):
        """Test creating OpenRouter model bundle."""
        bundle = SimpleModelFactory.create_model_bundle(name="openrouter/claude-sonnet-4.5")
        assert bundle.model is not None
    
    def test_create_gemini_bundle(self):
        """Test creating Gemini model bundle."""
        bundle = SimpleModelFactory.create_model_bundle(name="vertex_ai/gemini-2.5-pro")
        assert bundle.model is not None
    
    def test_list_model_names(self):
        """Test listing model configuration names."""
        names = SimpleModelFactory.list_model_names()
        assert "azure/4o" in names
        assert "openrouter/claude-sonnet-4.5" in names
        assert "vertex_ai/gemini-2.5-pro" in names
    
    def test_invalid_name_raises_error(self):
        """Test that invalid name raises ValueError."""
        with pytest.raises(ValueError, match="not found"):
            SimpleModelFactory.create_model_bundle(name="invalid-config-name")
```

Run tests:
```bash
source .venv/bin/activate
pytest qm_app/services/shared/tests/test_model_factory_v2.py -v
```

### Debug Playground (Real API Calls)

Create file: `qm_app/services/shared/tests/debug_playground_model_factory_v2.py`

```python
"""
Debug playground for model factory v2.
Makes real API calls to test different providers.

Usage:
    source .venv/bin/activate
    python -m qm_app.services.shared.tests.debug_playground_model_factory_v2
"""

from qm_app.services.shared.simple_model_factory import SimpleModelFactory
from agents import Agent, ModelSettings


def test_azure_model():
    """Test Azure OpenAI model."""
    print("\n" + "=" * 60)
    print("Testing Azure OpenAI Model")
    print("=" * 60)
    
    # Create bundle
    bundle = SimpleModelFactory.create_model_bundle(name="azure/4o")
    print(f"Created model bundle: {bundle.model.model}")
    print(f"Temperature: {bundle.temperature}")
    
    # Create agent
    agent = Agent(
        name="AzureAgent",
        instructions="You are a helpful AI assistant.",
        model=bundle.model,
        model_settings=ModelSettings(temperature=bundle.temperature),
    )
    
    # Run agent
    result = agent.run("What is the capital of France?")
    print(f"\nResponse: {result.output}")


def test_openrouter_model():
    """Test OpenRouter model."""
    print("\n" + "=" * 60)
    print("Testing OpenRouter Model")
    print("=" * 60)
    
    bundle = SimpleModelFactory.create_model_bundle(name="openrouter/claude-sonnet-4.5")
    print(f"Created model bundle: {bundle.model.model}")
    
    agent = Agent(
        name="OpenRouterAgent",
        instructions="You are a helpful AI assistant.",
        model=bundle.model,
        model_settings=ModelSettings(temperature=bundle.temperature),
    )
    
    result = agent.run("Count from 1 to 5.")
    print(f"\nResponse: {result.output}")


def test_gemini_model():
    """Test Gemini model."""
    print("\n" + "=" * 60)
    print("Testing Gemini Model")
    print("=" * 60)
    
    bundle = SimpleModelFactory.create_model_bundle(name="vertex_ai/gemini-2.5-pro")
    print(f"Created model bundle: {bundle.model.model}")
    
    agent = Agent(
        name="GeminiAgent",
        instructions="You are a helpful AI assistant.",
        model=bundle.model,
        model_settings=ModelSettings(temperature=bundle.temperature),
    )
    
    result = agent.run("Explain quantum computing in one sentence.")
    print(f"\nResponse: {result.output}")


def test_list_models():
    """Test listing available models."""
    print("\n" + "=" * 60)
    print("Available Model Configurations")
    print("=" * 60)
    
    names = SimpleModelFactory.list_model_names()
    for name in names:
        print(f"  - {name}")


if __name__ == "__main__":
    test_list_models()
    test_azure_model()
    test_openrouter_model()
    test_gemini_model()
```

Run playground:
```bash
source .venv/bin/activate
python -m qm_app.services.shared.tests.debug_playground_model_factory_v2
```

## Migration Examples

### Switching Between Providers

**Use Different Models:**
```python
# Azure OpenAI
azure_bundle = SimpleModelFactory.create_model_bundle(name="azure/4o")

# OpenRouter
openrouter_bundle = SimpleModelFactory.create_model_bundle(name="openrouter/claude-sonnet-4.5")

# Gemini
gemini_bundle = SimpleModelFactory.create_model_bundle(name="vertex_ai/gemini-2.5-pro")

# All use the same API!
```

### Adding New Configurations

**Add to YAML:**
```yaml
# Add a new Azure deployment
- name: azure/gpt-4-turbo
  provider: azure
  base_url: AZURE_TURBO_BASE_URL
  api_key_setting: AZURE_TURBO_OPENAI_KEY
  api_version: AZURE_TURBO_API_VERSION
  model: gpt-4-turbo
  include_usage: true
  temperature: 0.0
```

**Add to Django Settings:**
```python
# .env
AZURE_TURBO_BASE_URL=https://your-resource.openai.azure.com/
AZURE_TURBO_OPENAI_KEY=your_api_key
AZURE_TURBO_API_VERSION=2024-02-15-preview
```

**Use in Code:**
```python
bundle = SimpleModelFactory.create_model_bundle(name="azure/gpt-4-turbo")
```

## LiteLLM Model ID Format

### Provider-Specific Formats

**Azure OpenAI:**
```python
model_id = f"azure/{model_name}"
# Examples: "azure/gpt-4o", "azure/gpt-4-turbo"
```

**OpenRouter:**
```python
model_id = f"openrouter/{model_path}"
# Examples: "openrouter/anthropic/claude-sonnet-4.5", "openrouter/openai/gpt-4o"
```

**Vertex AI / Gemini:**
```python
model_id = f"vertex_ai/{model_name}"
# Examples: "vertex_ai/gemini-2.5-pro", "vertex_ai/gemini-2.0-flash-exp"
```

**Direct OpenAI:**
```python
model_id = model_name  # No prefix
# Examples: "gpt-4o-mini", "gpt-4-turbo"
```

## Environment Variables Set by Factory

### Azure OpenAI
When creating an Azure model bundle, LiteLLM expects:
```python
# Set by LiteLLM internally using api_base and api_key parameters
# No environment variables needed
```

### OpenRouter
When creating an OpenRouter bundle:
```python
# Set by LiteLLM internally using api_base and api_key parameters
# No environment variables needed
```

### Vertex AI / Gemini
When creating a Gemini model bundle, the factory sets:
```python
os.environ["VERTEX_PROJECT"] = profile.project_id
os.environ["VERTEX_LOCATION"] = "us-central1"  # Default region

# One of:
os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = "/path/to/key.json"  # File path
# OR
os.environ["VERTEX_AI_SERVICE_ACCOUNT"] = '{"type":"service_account",...}'  # JSON string
```

## Troubleshooting

### Common Issues

**Issue 1: Authentication Error**
```
Error: Could not automatically determine credentials
```
**Solution:** Ensure `VERTEX_AI_SERVICE_ACCOUNT_JSON_PATH` is set correctly in `.env` and the JSON file is mounted via docker-compose

**Issue 2: Project Not Found**
```
Error: Project prj-xxx-xxx not found
```
**Solution:** Verify `VERTEX_AI_PROJECT_ID` matches your GCP project ID

**Issue 3: API Not Enabled**
```
Error: Vertex AI API has not been used in project
```
**Solution:** Enable Vertex AI API in GCP Console

**Issue 4: Permission Denied**
```
Error: Permission 'aiplatform.endpoints.predict' denied
```
**Solution:** Grant service account `Vertex AI User` role

### Debug Mode

Enable detailed logging:

```python
import os
os.environ["LITELLM_LOG"] = "DEBUG"

bundle = SimpleModelFactory.create_model_bundle(name="vertex_ai/gemini-2.5-pro")
```

## Files to Modify

| File | Action | Description |
|:-----|:-------|:------------|
| `quality_management/config.py` | Add | OpenRouterSettings, AzureOpenAISettings, VertexAISettings, OpenAISettings |
| `quality_management/settings.py` | Add | All provider settings |
| `qm_app/services/shared/models/agent_model_config.py` | Add | ModelProfile + configuration loading functions |
| `qm_app/services/shared/simple_model_factory.py` | Modify | Update to use name-based lookup with provider routing |
| `config/openai_agent_config_v2.yaml` | Create/Update | New configuration structure (list-based) |
| `.env` | Add | All provider environment variables |
| `qm_app/services/shared/tests/test_model_factory_v2.py` | Create | Unit tests for new factory |
| `qm_app/services/shared/tests/debug_playground_model_factory_v2.py` | Create | Debug playground for testing |

## Security Best Practices

1. **Never commit service account JSON files to version control**
2. **Use file path format for production** (not JSON string in `.env`)
3. **Store service account JSON in secure location** (e.g., `/etc/secrets/`)
4. **Rotate service account keys regularly** (every 90 days)
5. **Use least privilege principle** (only grant necessary roles)
6. **Monitor service account usage** (GCP Cloud Logging)
7. **Use separate service accounts** for dev/staging/production

## Performance Considerations

- **Gemini Pro**: Higher latency, better quality (use for complex tasks)
- **Gemini Flash**: Lower latency, good quality (use for real-time apps)
- **Region Selection**: Choose `us-central1` for lowest latency (default)
- **Connection Pooling**: LiteLLM handles connection pooling automatically
- **Rate Limits**: Gemini has quota limits, monitor usage in GCP Console

## References

- [LiteLLM Vertex Documentation](https://docs.litellm.ai/docs/providers/vertex)
- [Vertex AI Documentation](https://cloud.google.com/vertex-ai/docs)
- [Service Account Best Practices](https://cloud.google.com/iam/docs/best-practices-service-accounts)
- [Gemini Model Documentation](https://ai.google.dev/gemini-api/docs/models)

## Review Findings & Action Items

Based on code review (see `REVIEW_RESULTS_GEMINI_VERTEX_AI_ENHANCEMENT.md`), the following critical issues must be addressed:

### 🔴 CRITICAL: Performance Issue - Uncached File I/O

**Problem**: Azure/Vertex AI configuration loading performs file I/O on **every** `create_model_bundle(name="...")` call.

**Evidence**:
- `_create_azure_model_bundle` → `load_azure_profile` → `_read_yaml_config` → `open()` (disk read)
- Standard config uses `_cached_config`, but Azure/Vertex loading does **not**

**Impact**: 
- High-throughput scenarios will experience significant latency
- Disk I/O contention in production

**Solution**: Implement caching for Azure/Vertex profiles similar to `_cached_config`

```python
# Add to SimpleModelFactory
_cached_profiles: dict[str, ModelProfile] = {}

@classmethod
def create_model_bundle(cls, name: str, config_path: Optional[Path] = None):
    # Check cache first
    cache_key = f"{config_path or 'default'}:{name}"
    if cache_key in cls._cached_profiles:
        profile = cls._cached_profiles[cache_key]
    else:
        profile = load_model_profile(name=name, config_path=config_path)
        cls._cached_profiles[cache_key] = profile
    
    # Continue with provider routing...
```

### 🔴 CRITICAL: Missing Vertex AI Test Coverage

**Problem**: No unit tests exist for Vertex AI configuration loading.

**Evidence**:
- `test_simple_model_factory.py` contains `TestSimpleModelFactory` (Standard) and `TestAzureModelFactory` (Azure)
- **No** `TestVertexAIModelFactory` or equivalent

**Risk**: Vertex AI integration is unverified and may fail at runtime

**Solution**: Add Vertex AI test class

```python
# Add to qm_app/services/shared/tests/test_simple_model_factory.py

class TestVertexAIModelFactory:
    """Test Vertex AI model bundle creation."""
    
    def test_create_vertex_bundle_by_name(self):
        """Test creating Vertex AI bundle by name."""
        bundle = SimpleModelFactory.create_model_bundle(name="vertex_ai/gemini-2.5-pro")
        assert bundle.model is not None
        assert "vertex_ai/" in bundle.model.model
    
    def test_vertex_profile_resolution(self):
        """Test Vertex AI profile field resolution."""
        profile = load_model_profile(name="vertex_ai/gemini-2.5-pro")
        assert profile.provider == "vertex_ai"
        assert profile.project_id is not None
        assert profile.service_account_json_path is not None
    
    def test_missing_vertex_credentials_raises_error(self):
        """Test that missing Vertex credentials raise ValueError."""
        # Test with mock config missing project_id
        with pytest.raises(ValueError, match="project_id not resolved"):
            # ... test implementation
```

### 🟡 RECOMMENDED: Debug Playground for Vertex AI

**Action**: Create `qm_app/services/shared/tests/debug_playground_vertex_factory.py`

```python
"""
Debug playground for Vertex AI / Gemini integration.
Makes real API calls to test Vertex AI connectivity.

Usage:
    source .venv/bin/activate
    python -m qm_app.services.shared.tests.debug_playground_vertex_factory
"""

from qm_app.services.shared.simple_model_factory import SimpleModelFactory
from agents import Agent, ModelSettings

def test_gemini_pro():
    """Test Gemini Pro model."""
    print("\n" + "=" * 60)
    print("Testing Vertex AI: Gemini 2.5 Pro")
    print("=" * 60)
    
    bundle = SimpleModelFactory.create_model_bundle(name="vertex_ai/gemini-2.5-pro")
    print(f"Model ID: {bundle.model.model}")
    print(f"Temperature: {bundle.temperature}")
    
    agent = Agent(
        name="GeminiAgent",
        instructions="You are a helpful AI assistant.",
        model=bundle.model,
        model_settings=ModelSettings(temperature=bundle.temperature),
    )
    
    result = agent.run("Explain quantum entanglement in one sentence.")
    print(f"\nResponse: {result.output}")

def test_gemini_flash():
    """Test Gemini Flash model."""
    print("\n" + "=" * 60)
    print("Testing Vertex AI: Gemini 2.0 Flash Experimental")
    print("=" * 60)
    
    bundle = SimpleModelFactory.create_model_bundle(name="vertex_ai/gemini-2.0-flash-exp")
    print(f"Model ID: {bundle.model.model}")
    
    agent = Agent(
        name="GeminiFlashAgent",
        instructions="You are a helpful AI assistant.",
        model=bundle.model,
        model_settings=ModelSettings(temperature=bundle.temperature),
    )
    
    result = agent.run("Count from 1 to 5.")
    print(f"\nResponse: {result.output}")

if __name__ == "__main__":
    test_gemini_pro()
    test_gemini_flash()
```

## Implementation Checklist

Use this checklist to track implementation progress. All items must be completed before merging to production.

### Phase 1: Configuration & Settings

- [ ] **1.1** Update `quality_management/config.py`
  - [ ] Add `VERTEX_AI_PROJECT_ID` to `LLMSettings`
  - [ ] Add `VERTEX_AI_SERVICE_ACCOUNT_JSON_PATH` to `LLMSettings`
  - [ ] Add `VERTEX_AI_LOCATION` to `LLMSettings` (default: `us-central1`)

- [ ] **1.2** Update `quality_management/settings.py`
  - [ ] Expose `VERTEX_AI_PROJECT_ID` from `config.llm`
  - [ ] Expose `VERTEX_AI_SERVICE_ACCOUNT_JSON_PATH` from `config.llm`
  - [ ] Expose `VERTEX_AI_LOCATION` from `config.llm`

- [ ] **1.3** Update `.env` file
  - [ ] Add `VERTEX_AI_PROJECT_ID=your-gcp-project-id`
  - [ ] Add `VERTEX_AI_SERVICE_ACCOUNT_JSON_PATH=/app/config/gcp-service-account.json`
  - [ ] Add `VERTEX_AI_LOCATION=us-central1`

- [ ] **1.4** Update `.env.example` (template for other developers)
  - [ ] Add Vertex AI settings with placeholder values

- [ ] **1.5** Update `docker-compose.yml` and `docker-compose.dev.yml`
  - [ ] Add volume mount: `./config/gcp-service-account.json:/app/config/gcp-service-account.json:ro`
  - [ ] Add environment variable: `VERTEX_AI_SERVICE_ACCOUNT_JSON_PATH=/app/config/gcp-service-account.json`

- [ ] **1.6** Update `.gitignore`
  - [ ] Add `config/gcp-service-account.json` to prevent credential leaks

### Phase 2: Data Models & Configuration Loading

- [ ] **2.1** Create/Update `qm_app/services/shared/models/agent_model_config.py`
  - [ ] Add `ModelProfile` dataclass with Vertex AI fields (`project_id`, `service_account_json_path`)
  - [ ] Add `_find_config_entry_by_name(config_list, name)` function
  - [ ] Add `_resolve_config_entry(entry)` function with Vertex AI provider support
  - [ ] Add `load_model_profile(name, config_path)` function
  - [ ] Add `list_model_profile_names(config_path)` function

### Phase 3: Factory Implementation

- [ ] **3.1** Update `qm_app/services/shared/simple_model_factory.py`
  - [ ] Add `create_model_bundle(name, config_path)` method with name-based lookup
  - [ ] Add `_create_vertex_model_bundle_from_profile(profile)` method
  - [ ] Add `_create_azure_model_bundle_from_profile(profile)` method
  - [ ] Add `_create_openrouter_model_bundle_from_profile(profile)` method
  - [ ] Add `_create_direct_model_bundle_from_profile(profile)` method
  - [ ] Add `list_model_names(config_path)` method
  - [ ] **🔴 CRITICAL**: Implement caching for `ModelProfile` to fix performance issue
  - [ ] Add provider routing logic in `create_model_bundle`

### Phase 4: YAML Configuration

- [ ] **4.1** Create/Update `config/openai_agent_config_v2.yaml`
  - [ ] Add OpenRouter model configurations
  - [ ] Add Azure OpenAI model configurations
  - [ ] Add Vertex AI / Gemini model configurations
  - [ ] Add direct OpenAI model configurations (if needed)
  - [ ] Verify all required fields are present for each provider

### Phase 5: Testing (CRITICAL - Must Be Completed)

- [ ] **5.1** Unit Tests - Standard & Azure
  - [ ] Create/Update `qm_app/services/shared/tests/test_model_factory_v2.py`
  - [ ] Add `TestModelFactoryV2.test_load_profile_by_name`
  - [ ] Add `TestModelFactoryV2.test_create_azure_bundle`
  - [ ] Add `TestModelFactoryV2.test_create_openrouter_bundle`
  - [ ] Add `TestModelFactoryV2.test_list_model_names`
  - [ ] Add `TestModelFactoryV2.test_invalid_name_raises_error`

- [ ] **5.2** Unit Tests - Vertex AI (🔴 CRITICAL - Currently Missing)
  - [ ] Add `TestVertexAIModelFactory` class
  - [ ] Add `test_create_vertex_bundle_by_name`
  - [ ] Add `test_vertex_profile_resolution`
  - [ ] Add `test_missing_vertex_credentials_raises_error`
  - [ ] Add `test_vertex_environment_variables_set`
  - [ ] Verify test coverage ≥ 80% for Vertex AI code paths

- [ ] **5.3** Integration Tests
  - [ ] Add `test_create_bundle_with_cache` to verify caching behavior
  - [ ] Add `test_cache_invalidation` to verify cache reset
  - [ ] Add `test_concurrent_bundle_creation` for thread safety

- [ ] **5.4** Debug Playgrounds (🟡 Recommended)
  - [ ] Create `debug_playground_model_factory_v2.py` (all providers)
  - [ ] Create `debug_playground_vertex_factory.py` (Vertex AI specific)
  - [ ] Test with real API calls to verify connectivity
  - [ ] Document expected outputs and API quotas

### Phase 6: Documentation

- [ ] **6.1** Update this design document
  - [ ] Add implementation status notes
  - [ ] Add lessons learned section
  - [ ] Update architecture diagrams if changed

- [ ] **6.2** Update README or developer documentation
  - [ ] Add quick start guide for Vertex AI setup
  - [ ] Add GCP service account setup instructions
  - [ ] Add troubleshooting guide

- [ ] **6.3** Add inline code documentation
  - [ ] Verify all public methods have docstrings
  - [ ] Add usage examples in docstrings
  - [ ] Add type hints for all functions

### Phase 7: Security & Credentials

- [ ] **7.1** GCP Service Account Setup
  - [ ] Create service account in GCP Console
  - [ ] Grant `Vertex AI User` role
  - [ ] Download service account JSON key
  - [ ] Store securely (not in git)
  - [ ] Set file permissions: `chmod 644 config/gcp-service-account.json`

- [ ] **7.2** Enable Vertex AI API
  - [ ] Enable Vertex AI API in GCP Console
  - [ ] Verify API quota and limits

- [ ] **7.3** Security Review
  - [ ] Verify service account JSON is in `.gitignore`
  - [ ] Verify no credentials in code or config files
  - [ ] Verify read-only mount in docker-compose (`:ro` flag)
  - [ ] Document credential rotation policy

### Phase 8: Validation & Deployment

- [ ] **8.1** Pre-Deployment Validation
  - [ ] Run all unit tests: `pytest qm_app/services/shared/tests/test_model_factory_v2.py -v`
  - [ ] Run all integration tests
  - [ ] Run debug playgrounds to verify real API connectivity
  - [ ] Check code coverage report (target: ≥ 80%)

- [ ] **8.2** Code Review
  - [ ] Request peer review for `agent_model_config.py`
  - [ ] Request peer review for `simple_model_factory.py`
  - [ ] Request peer review for test files
  - [ ] Address all review comments

- [ ] **8.3** Performance Testing
  - [ ] Benchmark bundle creation time (target: < 50ms with cache)
  - [ ] Verify caching reduces file I/O to zero after first load
  - [ ] Test concurrent bundle creation (thread safety)

- [ ] **8.4** Final Cleanup (🔴 CRITICAL - MUST BE LAST)
  - [ ] **Remove ALL outdated tests related to old factory implementation**
  - [ ] **Remove ALL dead code paths that are no longer used**
  - [ ] **Remove deprecated configuration files if replaced**
  - [ ] **Remove unused imports and helper functions**
  - [ ] **Verify no commented-out code blocks remain**
  - [ ] **Run linter and fix all warnings**
  - [ ] **Update CHANGELOG or release notes**

### Phase 9: Monitoring & Rollout

- [ ] **9.1** Deployment
  - [ ] Deploy to staging environment
  - [ ] Smoke test all providers (Azure, OpenRouter, Vertex AI)
  - [ ] Monitor logs for errors or warnings
  - [ ] Deploy to production with feature flag (if available)

- [ ] **9.2** Post-Deployment Monitoring
  - [ ] Monitor API usage and quotas in GCP Console
  - [ ] Monitor application logs for authentication errors
  - [ ] Track latency metrics for model bundle creation
  - [ ] Set up alerts for quota limits or API failures

---

**Implementation Status**: ⬜ Not Started | 🟡 In Progress | ✅ Complete | 🔴 Critical Issue

**Overall Status**: 🟡 **REQUIRES ATTENTION**
- Performance issue (caching) must be fixed
- Vertex AI tests must be added
- All outdated code must be removed before production

## Summary

The LiteLLM multi-provider enhancement provides a unified, name-based configuration system:

1. **Simplified Configuration**
   - Single list of model configurations in YAML
   - Each entry identified by unique `name` field
   - No hierarchical structure or default provider
   - Direct lookup by name

2. **Multi-Provider Support**
   - **OpenRouter**: Access multiple LLM providers through one API
   - **Azure OpenAI**: Azure-hosted OpenAI models with versioning
   - **Vertex AI / Gemini**: Google Cloud Vertex AI with service account authentication
   - **Direct OpenAI**: Direct OpenAI API access

3. **Consistent API**
   - Same factory pattern for all providers
   - Name-based selection: `create_model_bundle(name="azure/4o")`
   - Provider routing handled internally based on `provider` field
   - No need to know provider implementation details

4. **Flexible Authentication**
   - Django settings resolution for all credentials
   - Environment variable support
   - Secure credential management
   - Provider-specific authentication handling

5. **Production-Ready**
   - Comprehensive error handling with clear messages
   - Automatic credential resolution
   - Usage tracking and temperature control
   - Easy discovery of available configurations

This design provides maximum flexibility with minimal configuration complexity, allowing easy switching between providers while maintaining a consistent API.
