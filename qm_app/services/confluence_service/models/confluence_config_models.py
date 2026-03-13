"""
Confluence Service - Configuration Models

Frozen dataclasses for loading configuration from YAML files.
These models are internal configuration and not exposed to LLM or external APIs.

Design Reference: CONTENT_EXTRACTION_REFACTOR_TDD_DESIGN.md - Section 3.1

Usage:
    from qm_app.services.configuration_service import get_config_service

    config_service = get_config_service()
    extraction_config = ConfluenceExtractionConfig.from_config(config_service)
"""

from dataclasses import dataclass

from qm_app.services.configuration_service import ConfigurationService


# =============================================================================
# Performance Configuration
# =============================================================================


@dataclass(frozen=True)
class ConfluencePerformanceConfig:
    """
    Performance configuration for Confluence Service.

    Loaded from config/confluence_config.yaml via ConfigurationService.

    Attributes:
        request_timeout: Request timeout in seconds
        max_concurrent: Maximum concurrent requests
        max_concurrent_pages: Maximum concurrent page processing
        max_concurrent_images: Maximum concurrent image processing
        batch_size: Batch size for bulk operations
        retry_attempts: Number of retry attempts
    """

    request_timeout: int
    max_concurrent: int
    max_concurrent_pages: int
    max_concurrent_images: int
    batch_size: int
    retry_attempts: int

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> "ConfluencePerformanceConfig":
        """Load from config/confluence_config.yaml."""
        config = config_service.get_config("confluence_config")
        performance = config.get("performance", {})

        return cls(
            request_timeout=performance.get("request_timeout", 30),
            max_concurrent=performance.get("max_concurrent", 10),
            max_concurrent_pages=performance.get("max_concurrent_pages", 10),
            max_concurrent_images=performance.get("max_concurrent_images", 5),
            batch_size=performance.get("batch_size", 50),
            retry_attempts=performance.get("retry_attempts", 3),
        )


# =============================================================================
# Cache Configuration
# =============================================================================


@dataclass(frozen=True)
class ConfluenceCacheConfig:
    """
    Cache configuration for Confluence Service.

    Attributes:
        enabled: Enable/disable caching
        ttl: Cache TTL in seconds
        enriched_content_ttl: Enriched content cache TTL (seconds)
        image_analysis_ttl: Image analysis cache TTL (seconds)
        content_analysis_ttl: Content analysis cache TTL (seconds)
    """

    enabled: bool
    ttl: int
    enriched_content_ttl: int
    image_analysis_ttl: int
    content_analysis_ttl: int

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> "ConfluenceCacheConfig":
        """Load from config/confluence_config.yaml."""
        config = config_service.get_config("confluence_config")
        cache = config.get("cache", {})

        return cls(
            enabled=cache.get("enabled", True),
            ttl=cache.get("ttl", 3600),
            enriched_content_ttl=cache.get("enriched_content_ttl", 3600),
            image_analysis_ttl=cache.get("image_analysis_ttl", 86400),
            content_analysis_ttl=cache.get("content_analysis_ttl", 3600),
        )


# =============================================================================
# Content Extraction Configuration
# =============================================================================


@dataclass(frozen=True)
class ConfluenceExtractionConfig:
    """
    Content extraction configuration for Confluence Service.

    Loaded from config/confluence_config.yaml via ConfigurationService.

    Attributes:
        extract_plain_text: Whether to extract plain text from HTML
        extract_images: Whether to extract image URLs
        extract_urls: Whether to extract mentioned URLs
        extract_tables: Whether to extract tables
        url_case_insensitive_dedup: Case-insensitive URL deduplication
        table_format: Output format for tables (compact_json | pretty_json)
    """

    extract_plain_text: bool
    extract_images: bool
    extract_urls: bool
    extract_tables: bool
    url_case_insensitive_dedup: bool
    table_format: str

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> "ConfluenceExtractionConfig":
        """Load from config/confluence_config.yaml."""
        config = config_service.get_config("confluence_config")
        extraction = config.get("extraction", {})

        return cls(
            extract_plain_text=extraction.get("extract_plain_text", True),
            extract_images=extraction.get("extract_images", True),
            extract_urls=extraction.get("extract_urls", True),
            extract_tables=extraction.get("extract_tables", True),
            url_case_insensitive_dedup=extraction.get("url_case_insensitive_dedup", True),
            table_format=extraction.get("table_format", "compact_json"),
        )


# =============================================================================
# Retry Configuration
# =============================================================================


@dataclass(frozen=True)
class ConfluenceRetryConfig:
    """
    Retry configuration for Confluence Service operations.

    Attributes:
        max_attempts: Maximum retry attempts
        min_wait: Minimum wait time in seconds
        max_wait: Maximum wait time in seconds
    """

    max_attempts: int
    min_wait: float
    max_wait: float

    @classmethod
    def from_config(cls, config_service: ConfigurationService) -> "ConfluenceRetryConfig":
        """Load from config/confluence_config.yaml."""
        config = config_service.get_config("confluence_config")
        retry = config.get("retry", {})

        return cls(
            max_attempts=retry.get("max_attempts", 3),
            min_wait=retry.get("min_wait", 1.0),
            max_wait=retry.get("max_wait", 10.0),
        )
