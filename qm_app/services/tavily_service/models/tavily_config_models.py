"""
Tavily Service - Configuration Models

Frozen dataclasses for loading configuration from YAML files.
Pattern follows qa_defects_config_models.py and figma_config_models.py.

Usage:
    from qm_app.services.configuration_service import get_config_service
    config_service = get_config_service()
    tavily_config = TavilyConfig.from_config(config_service)
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from qm_app.services.configuration_service import ConfigurationService


@dataclass(frozen=True)
class TavilyConfig:
    """Main Tavily API configuration."""

    api_key: str
    base_url: str
    timeout_seconds: int
    default_max_results: int

    @classmethod
    def from_config(cls, config_service: "ConfigurationService") -> "TavilyConfig":
        """Load from config/tavily_config.yaml."""
        from django.conf import settings

        config = config_service.get_config("tavily_config")
        tavily = config.get("tavily", {}) if config else {}

        # Get API key from Django settings (loaded from environment)
        api_key = ""
        if hasattr(settings, "TAVILY_API_KEY"):
            tavily_key = settings.TAVILY_API_KEY
            if tavily_key is not None:
                # Handle SecretStr from pydantic-settings
                api_key = (
                    tavily_key.get_secret_value()
                    if hasattr(tavily_key, "get_secret_value")
                    else str(tavily_key)
                )

        return cls(
            api_key=api_key,
            base_url=tavily.get("base_url", "https://api.tavily.com"),
            timeout_seconds=tavily.get("timeout_seconds", 60),
            default_max_results=tavily.get("default_max_results", 10),
        )


@dataclass(frozen=True)
class TavilySearchConfig:
    """Search-specific configuration defaults."""

    default_search_depth: str
    default_include_answer: bool
    default_include_images: bool
    default_include_raw_content: bool

    @classmethod
    def from_config(cls, config_service: "ConfigurationService") -> "TavilySearchConfig":
        config = config_service.get_config("tavily_config")
        search = config.get("tavily", {}).get("search", {}) if config else {}

        return cls(
            default_search_depth=search.get("default_search_depth", "basic"),
            default_include_answer=search.get("default_include_answer", False),
            default_include_images=search.get("default_include_images", False),
            default_include_raw_content=search.get("default_include_raw_content", False),
        )


@dataclass(frozen=True)
class TavilyExtractConfig:
    """Extract-specific configuration defaults."""

    default_extract_depth: str
    default_format: str
    default_chunks_per_source: int

    @classmethod
    def from_config(cls, config_service: "ConfigurationService") -> "TavilyExtractConfig":
        config = config_service.get_config("tavily_config")
        extract = config.get("tavily", {}).get("extract", {}) if config else {}

        return cls(
            default_extract_depth=extract.get("default_extract_depth", "basic"),
            default_format=extract.get("default_format", "markdown"),
            default_chunks_per_source=extract.get("default_chunks_per_source", 3),
        )


@dataclass(frozen=True)
class TavilyCrawlConfig:
    """Crawl-specific configuration defaults."""

    default_max_depth: int
    default_max_breadth: int
    default_limit: int
    default_extract_depth: str

    @classmethod
    def from_config(cls, config_service: "ConfigurationService") -> "TavilyCrawlConfig":
        config = config_service.get_config("tavily_config")
        crawl = config.get("tavily", {}).get("crawl", {}) if config else {}

        return cls(
            default_max_depth=crawl.get("default_max_depth", 2),
            default_max_breadth=crawl.get("default_max_breadth", 20),
            default_limit=crawl.get("default_limit", 50),
            default_extract_depth=crawl.get("default_extract_depth", "basic"),
        )


@dataclass(frozen=True)
class TavilyMapConfig:
    """Map-specific configuration defaults."""

    default_max_depth: int
    default_max_breadth: int
    default_limit: int

    @classmethod
    def from_config(cls, config_service: "ConfigurationService") -> "TavilyMapConfig":
        config = config_service.get_config("tavily_config")
        map_config = config.get("tavily", {}).get("map", {}) if config else {}

        return cls(
            default_max_depth=map_config.get("default_max_depth", 1),
            default_max_breadth=map_config.get("default_max_breadth", 20),
            default_limit=map_config.get("default_limit", 50),
        )


@dataclass(frozen=True)
class TavilyResearchConfig:
    """Research-specific configuration defaults."""

    default_model: str  # mini, pro, auto

    @classmethod
    def from_config(cls, config_service: "ConfigurationService") -> "TavilyResearchConfig":
        config = config_service.get_config("tavily_config")
        research = config.get("tavily", {}).get("research", {}) if config else {}

        return cls(
            default_model=research.get("default_model", "auto"),
        )


@dataclass(frozen=True)
class TavilyCircuitBreakerConfig:
    """Circuit breaker configuration."""

    fail_max: int
    reset_timeout: int

    @classmethod
    def from_config(
        cls, config_service: "ConfigurationService"
    ) -> "TavilyCircuitBreakerConfig":
        config = config_service.get_config("tavily_config")
        cb = config.get("tavily", {}).get("circuit_breaker", {}) if config else {}

        return cls(
            fail_max=cb.get("fail_max", 5),
            reset_timeout=cb.get("reset_timeout", 30),
        )
