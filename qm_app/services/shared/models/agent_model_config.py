"""
Agent Model Configuration Module

Provides centralized configuration for agent models loaded from YAML.
Resolves Django settings for base_url and api_key dynamically.

Design Reference: docs/3_LITELLM_MODEL_ENHANCEMENT_TDD_DESIGN.md
Stage: 3 - LiteLLM Model Enhancement
"""

from dataclasses import dataclass
from typing import Any, Optional

import yaml
from pathlib import Path

from django.conf import settings


# =============================================================================
# Data Models
# =============================================================================


@dataclass(frozen=True)
class AgentConfigProfile:
    """Immutable configuration profile for agent models.

    Attributes:
        provider: Optional provider prefix (e.g., 'openrouter')
        base_url: Resolved base URL from Django settings
        api_key: Resolved API key from Django settings
        default_model: Default model ID to use when role not found
        include_usage: Whether to include usage metrics
        temperature: LLM temperature setting
        override_default_setup: If True, calls ensure_openai_client_initialized
        models: Role -> model_id mapping (raw, without provider prefix)
    """
    provider: Optional[str]
    base_url: Optional[str]
    api_key: Optional[str]
    default_model: str
    include_usage: bool
    temperature: float
    override_default_setup: bool
    models: dict[str, str]


@dataclass(frozen=True)
class AgentModelBundle:
    """Bundle containing model instance and associated settings.

    Attributes:
        model: LitellmModel instance (forward reference to avoid import)
        temperature: LLM temperature setting
        include_usage: Whether to include usage metrics
    """
    model: Any  # LitellmModel - using Any to avoid circular import
    temperature: float
    include_usage: bool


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


@dataclass(frozen=True)
class ModelProfile:
    """Immutable configuration for a model endpoint.

    This unified profile supports all providers through a provider-specific field approach.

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


# =============================================================================
# Pure Helper Functions
# =============================================================================


def _read_yaml_config(config_path: Path) -> dict[str, Any]:
    """Read and parse YAML configuration file.

    Args:
        config_path: Path to the YAML configuration file

    Returns:
        Parsed YAML content as dictionary

    Raises:
        FileNotFoundError: If config file doesn't exist
        yaml.YAMLError: If YAML parsing fails
    """
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _resolve_setting_value(setting_name: Optional[str]) -> Optional[str]:
    """Resolve a Django setting name to its value.

    Args:
        setting_name: Django settings attribute name (e.g., 'OPENROUTER_API_KEY')

    Returns:
        Resolved value from Django settings, or None if not found/empty
    """
    if not setting_name:
        return None
    return getattr(settings, setting_name, None)


def _parse_models_list(models_list: list[dict[str, str]]) -> dict[str, str]:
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
    config: dict[str, Any],
    profile_key: str
) -> dict[str, Any]:
    """Extract and validate profile section from config.

    Args:
        config: Full configuration dictionary
        profile_key: Key of the profile section to extract

    Returns:
        Profile section dictionary

    Raises:
        ValueError: If profile section not found
    """
    section = config.get(profile_key)
    if not section:
        raise ValueError(f"Profile '{profile_key}' not found in config")
    return section


def _resolve_base_url(section: dict[str, Any]) -> Optional[str]:
    """Resolve base_url from config section.

    The base_url field can be:
    1. A Django settings attribute name (starts with uppercase, resolved via getattr)
    2. A literal URL string (starts with 'http' or 'https')

    Args:
        section: Profile section dictionary

    Returns:
        Resolved base URL or None
    """
    base_url_value = section.get("base_url")
    if not base_url_value:
        return None

    # If it's a URL (starts with http), return as-is
    if base_url_value.startswith("http"):
        return base_url_value

    # Otherwise, treat as Django settings attribute name
    return _resolve_setting_value(base_url_value)


# =============================================================================
# Public API
# =============================================================================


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

    Example:
        >>> config = load_agent_config()
        >>> print(config.default_model)
        'meta-llama/llama-3.3-70b-instruct'
        >>> print(config.provider)
        'openrouter'
    """
    if config_path is None:
        config_path = Path(settings.BASE_DIR) / "config" / "openai_agent_config.yaml"

    config = _read_yaml_config(config_path)

    # Get active profile key (default to 'litellm')
    profile_key = config.get("default", "litellm")
    section = _extract_profile_section(config, profile_key)

    # Resolve settings from Django
    base_url = _resolve_base_url(section)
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


def _find_azure_entry_by_name(
    azure_list: list[dict[str, Any]],
    name: str,
) -> dict[str, Any]:
    """Find Azure configuration entry by name.

    Args:
        azure_list: List of Azure profile dictionaries
        name: Name to search for (e.g., '4.1', '5.1'), trimmed of whitespace

    Returns:
        Matching entry dictionary

    Raises:
        ValueError: If name not found
    """
    name_trimmed = name.strip() if name else ""
    for entry in azure_list:
        if entry.get("name") == name_trimmed:
            return entry
    raise ValueError(
        f"Azure endpoint '{name_trimmed}' not found in configuration. "
        f"Available: {[e.get('name') for e in azure_list]}"
    )


def _resolve_azure_entry(entry: dict[str, Any]) -> AzureModelProfile:
    """Resolve Django settings in Azure entry and return profile.

    Args:
        entry: Raw Azure profile dictionary from YAML

    Returns:
        AzureModelProfile with resolved values

    Raises:
        ValueError: If required fields are missing
    """
    name = entry.get("name")
    if not name:
        raise ValueError("Azure entry missing 'name' field")

    # Resolve base_url, api_key, and api_version from Django settings
    base_url = _resolve_setting_value(entry.get("base_url"))
    api_key = _resolve_setting_value(entry.get("api_key_setting"))
    api_version = _resolve_setting_value(entry.get("api_version"))

    if not base_url:
        raise ValueError(f"Azure endpoint '{name}': base_url not resolved")
    if not api_key:
        raise ValueError(f"Azure endpoint '{name}': api_key not resolved")
    if not api_version:
        raise ValueError(f"Azure endpoint '{name}': api_version not resolved")

    # Validate default_model is not empty
    default_model = entry.get("default_model", "")
    if not default_model or not default_model.strip():
        raise ValueError(
            f"Azure endpoint '{name}': 'default_model' is required and cannot be empty. "
            f"Please specify a valid model deployment name (e.g., 'gpt-4o', 'gpt-4.1')."
        )

    return AzureModelProfile(
        name=name,
        provider=entry.get("provider", "azure"),
        base_url=base_url,
        api_key=api_key,
        api_version=api_version,
        default_model=default_model,
        include_usage=entry.get("include_usage", True),
        temperature=entry.get("temperature", 0.0),
    )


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
        FileNotFoundError: If config file doesn't exist

    Example:
        >>> profile = load_azure_profile(name="4.1")
        >>> print(profile.default_model)
        'gpt-4.1'
    """
    from qm_app.utils.logger import LoggerManager
    logger = LoggerManager.get_logger("agent_model_config")

    if config_path is None:
        config_path = Path(settings.BASE_DIR) / "config" / "openai_agent_config.yaml"

    config = _read_yaml_config(config_path)
    azure_list = config.get("litellm-azure")

    if not azure_list or not isinstance(azure_list, list):
        raise ValueError(
            "No Azure profiles configured. Expected 'litellm-azure' "
            "to be a non-empty list in config."
        )
    # Select entry: by name or first entry
    if name:
        logger.debug(f"Loading Azure profile by name: {name}")
        entry = _find_azure_entry_by_name(azure_list, name)
    else:
        logger.debug("Loading first Azure profile (no name provided)")
        entry = azure_list[0]

    profile = _resolve_azure_entry(entry)
    logger.info(
        f"Loaded Azure profile: {profile.name}, "
        f"model: {profile.default_model}"
    )
    return profile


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

    # Validate model is not empty/whitespace for Azure provider
    if provider == "azure" and not model.strip():
        raise ValueError(
            f"Configuration '{name}': 'model' cannot be empty or whitespace for Azure provider. "
            f"Please specify a valid model deployment name (e.g., 'gpt-4o', 'gpt-4.1')."
        )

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
        base_url_value = entry.get("base_url")
        if base_url_value:
            if isinstance(base_url_value, str) and base_url_value.startswith(("http://", "https://")):
                # Treat as literal URL (do not resolve via Django settings)
                base_url = base_url_value
            else:
                # Resolve Django setting
                base_url = _resolve_setting_value(base_url_value)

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


# =============================================================================
# Module Exports
# =============================================================================


__all__ = [
    "AgentConfigProfile",
    "AgentModelBundle",
    "AzureModelProfile",
    "ModelProfile",
    "load_agent_config",
    "load_azure_profile",
    "list_azure_profile_names",
    "load_model_profile",
    "list_model_profile_names",
]
