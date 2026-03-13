"""
OpenAI Client Setup Utility

Centralizes OpenAI client configuration for all agents in QA Defects Service.
Uses lazy initialization with singleton pattern to ensure client is set exactly once.

Design Pattern: Lazy Singleton
- Client is initialized on first use, not at module import time
- Subsequent calls reuse the same client instance
- Thread-safe via global flag (sufficient for asyncio single-threaded event loop)

Design Reference: docs/OPENAI_CLIENT_CONFIGURATION.md
"""

from typing import Optional

from django.conf import settings
from openai import AsyncOpenAI
from agents import set_default_openai_client

from qm_app.services.configuration_service import ConfigurationService


# =============================================================================
# Module-Level State (Singleton Pattern)
# =============================================================================

_client_initialized: bool = False
_client_instance: Optional[AsyncOpenAI] = None


# =============================================================================
# Lazy Initialization Functions
# =============================================================================


def ensure_openai_client_initialized() -> AsyncOpenAI:
    """
    Ensure OpenAI client is initialized exactly once (lazy initialization).

    This function uses a singleton pattern to initialize the OpenAI client
    on first call. Subsequent calls return immediately without re-initialization.

    Returns:
        AsyncOpenAI: The configured client instance

    Raises:
        ValueError: If required configuration is missing

    Thread Safety:
        Safe for asyncio single-threaded event loop.
        NOT safe for multi-threaded environments (use threading.Lock if needed).

    Example:
        >>> # In agent factory function
        >>> from qm_app.services.shared.openai_client_setup import ensure_openai_client_initialized
        >>> ensure_openai_client_initialized()
        >>> # Now Agent() will use the configured client
    """
    global _client_initialized, _client_instance

    if not _client_initialized:
        _client_instance = _initialize_openai_client()
        # use_for_tracing=False because OpenRouter API keys cannot be used for OpenAI's tracing service
        set_default_openai_client(_client_instance, use_for_tracing=False)
        _client_initialized = True

    return _client_instance


def _initialize_openai_client() -> AsyncOpenAI:
    """
    Internal function to initialize and configure the OpenAI client.

    This function should NOT be called directly. Use ensure_openai_client_initialized() instead.

    Returns:
        AsyncOpenAI: The configured client instance

    Raises:
        ValueError: If OPENROUTER_API_KEY is not configured
        ValueError: If analyzer_config.yaml cannot be loaded

    Configuration Source:
        - API Key: Django settings.OPENROUTER_API_KEY (required)
        - Base URL: analyzer_config.yaml -> analyzer.openrouter.base_url
                   (default: 'https://openrouter.ai/api/v1')
    """
    # Read API key from Django settings (required)
    openai_api_key = getattr(settings, "OPENROUTER_API_KEY", None)
    if not openai_api_key:
        raise ValueError("OPENROUTER_API_KEY is not configured in Django settings")

    # Load configuration from YAML file
    config_service = ConfigurationService()
    config = config_service.get_config("analyzer_config")

    if not config:
        raise ValueError("Failed to load analyzer_config.yaml configuration file")

    # Read OpenRouter configuration from YAML
    openrouter_config = config.get("analyzer", {}).get("openrouter", {})

    # Get base URL with fallback
    openai_api_base = openrouter_config.get(
        "base_url", "https://openrouter.ai/api/v1"
    )

    # Create AsyncOpenAI client
    client = AsyncOpenAI(api_key=openai_api_key, base_url=openai_api_base)

    return client


# =============================================================================
# Testing and Reset Utilities
# =============================================================================


def reset_client_for_testing() -> None:
    """
    Reset the client initialization state for testing purposes.

    This function should ONLY be used in unit tests to reset the singleton state
    between test runs. DO NOT call this in production code.

    Example:
        >>> # In test fixtures
        >>> @pytest.fixture(autouse=True)
        >>> def reset_openai_client():
        >>>     reset_client_for_testing()
        >>>     yield
    """
    global _client_initialized, _client_instance
    _client_initialized = False
    _client_instance = None


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "ensure_openai_client_initialized",
    "reset_client_for_testing",
]
