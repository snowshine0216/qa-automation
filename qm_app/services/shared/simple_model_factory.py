"""
Simple Model Factory for Agent Models

Factory for creating LitellmModel instances from centralized configuration.
Supports provider prefixing, Django settings resolution, and optional
OpenAI client initialization.

Design Reference: docs/3_LITELLM_MODEL_ENHANCEMENT_TDD_DESIGN.md
Stage: 3 - LiteLLM Model Enhancement
"""

from typing import Optional
from pathlib import Path

from agents.extensions.models.litellm_model import LitellmModel

from qm_app.services.shared.openai_client_setup import ensure_openai_client_initialized
from qm_app.services.shared.models.agent_model_config import (
    AgentConfigProfile,
    AgentModelBundle,
    ModelProfile,
    load_agent_config,
    load_azure_profile,
    load_model_profile,
    list_model_profile_names,
)


# =============================================================================
# Pure Helper Functions
# =============================================================================


def _resolve_model_id(config: AgentConfigProfile, role: str) -> str:
    """Resolve and prefix model ID for a given role.

    Args:
        config: Agent configuration profile
        role: Agent role name (e.g., 'draft', 'guardrail')

    Returns:
        Full model ID with provider prefix if applicable

    Example:
        >>> # With provider='openrouter' and models={'draft': 'gpt-4o'}
        >>> _resolve_model_id(config, 'draft')
        'openrouter/gpt-4o'
    """
    raw_id = config.models.get(role, config.default_model)

    if config.provider:
        return f"{config.provider}/{raw_id}"
    return raw_id


def _create_litellm_model(
    model_id: str,
    base_url: Optional[str],
    api_key: Optional[str],
) -> LitellmModel:
    """Create LitellmModel instance with configuration.

    Args:
        model_id: Full model identifier (potentially with provider prefix)
        base_url: Optional API base URL
        api_key: Optional API key

    Returns:
        Configured LitellmModel instance
    """
    return LitellmModel(
        model=model_id,
        base_url=base_url,
        api_key=api_key,
    )


# =============================================================================
# Factory Class
# =============================================================================


class SimpleModelFactory:
    """Factory for creating agent model bundles from centralized config.

    This factory loads configuration from config/openai_agent_config.yaml
    and resolves environment values from Django settings.

    Supports both single-profile (litellm, openai) and list-based
    (litellm-azure) configurations.

    Usage:
        # OpenRouter model by role
        bundle = SimpleModelFactory.create_model_bundle_v2(name="openrouter/4o")

        # Azure model by endpoint name
        bundle = SimpleModelFactory.create_model_bundle_v2(name="azure/4.1")


    The factory uses caching to avoid re-reading the config file on every call.
    Use reset_cache() in tests to clear the cached configuration.
    """

    _cached_config: Optional[AgentConfigProfile] = None
    _config_path_cache: Optional[Path] = None

    # CRITICAL: Profile caching to avoid file I/O on every create_model_bundle call
    _cached_profiles: dict[str, "ModelProfile"] = {}

    @classmethod
    def _get_config(cls, config_path: Optional[Path] = None) -> AgentConfigProfile:
        """Get config with optional caching.

        Args:
            config_path: Optional custom config path. If provided, bypasses cache.

        Returns:
            AgentConfigProfile instance
        """
        if cls._cached_config is None or (config_path is not None and config_path != cls._config_path_cache):
            cls._cached_config = load_agent_config(config_path)
            cls._config_path_cache = config_path
        return cls._cached_config

    @classmethod
    def reset_cache(cls) -> None:
        """Reset cached config. For testing purposes only.

        Call this in test fixtures to ensure fresh config loading between tests.

        Example:
            >>> @pytest.fixture(autouse=True)
            ... def reset_factory():
            ...     SimpleModelFactory.reset_cache()
            ...     yield
        """
        cls._cached_config = None
        cls._config_path_cache = None
        cls._cached_profiles.clear()  # Clear profile cache too

    @classmethod
    def create_model_bundle_v2(
        cls,
        name: str,
        config_path: Optional[Path] = None,
    ) -> AgentModelBundle:
        """Create a model bundle for the specified configuration name.

        This method:
        1. Loads model profile by name from configuration with caching
        2. Routes to provider-specific handler based on provider field
        3. Returns bundle with configured LitellmModel

        Args:
            name: Configuration name (e.g., 'azure/4o', 'openrouter/claude-sonnet-4.5', 'vertex_ai/gemini-2.5-pro')
            config_path: Optional custom config path for testing

        Returns:
            AgentModelBundle with configured LitellmModel

        Examples:
            # Azure OpenAI
            bundle = SimpleModelFactory.create_model_bundle_v2(name="azure/4o")

            # OpenRouter
            bundle = SimpleModelFactory.create_model_bundle_v2(name="openrouter/claude-sonnet-4.5")

            # Gemini / Vertex AI
            bundle = SimpleModelFactory.create_model_bundle_v2(name="vertex_ai/gemini-2.5-pro")

            # Direct OpenAI
            bundle = SimpleModelFactory.create_model_bundle_v2(name="openai/gpt-4o-mini")
        """
        # CRITICAL: Check cache first to avoid file I/O
        cache_key = f"{config_path or 'default'}:{name}"
        if cache_key in cls._cached_profiles:
            profile = cls._cached_profiles[cache_key]
        else:
            profile = load_model_profile(name=name, config_path=config_path)
            cls._cached_profiles[cache_key] = profile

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
            base_url=profile.base_url,
            api_key=profile.api_key,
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
            - GOOGLE_APPLICATION_CREDENTIALS: Path to service account JSON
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
            base_url=profile.base_url,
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
            base_url=profile.base_url,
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
        return list_model_profile_names(config_path)


# =============================================================================
# Module Exports
# =============================================================================


__all__ = [
    "SimpleModelFactory",
    "AgentModelBundle",
]
