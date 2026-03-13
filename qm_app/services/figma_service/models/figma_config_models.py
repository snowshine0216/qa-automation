"""
Figma Service - Configuration Models

Frozen dataclasses for loading configuration from YAML files.
Pattern follows qa_defects_config_models.py.

Usage:
    from qm_app.services.configuration_service import get_config_service
    config_service = get_config_service()
    figma_config = FigmaConfig.from_config(config_service)

Extended Configuration (Rate Limit Optimization):
    adaptive_batch_config = FigmaAdaptiveBatchingConfig.from_config(config_service)
    throttle_config = FigmaThrottlingConfig.from_config(config_service)
    cache_config = FigmaImageCacheConfig.from_config(config_service)
    lazy_config = FigmaLazyFetchingConfig.from_config(config_service)
"""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from qm_app.services.configuration_service import ConfigurationService


def _get_figma_access_token() -> str:
    """
    Get Figma access token from Django settings.

    Uses Django settings FIGMA_ACCESS_TOKEN which is loaded from
    environment variables via Pydantic configuration.

    Returns:
        The Figma access token or empty string if not configured.
    """
    try:
        from django.conf import settings
        return getattr(settings, "FIGMA_ACCESS_TOKEN", None) or ""
    except ImportError:
        # Fallback for non-Django contexts (e.g., standalone testing)
        import os
        return os.getenv("FIGMA_ACCESS_TOKEN", "")


@dataclass(frozen=True)
class FigmaConfig:
    """Main Figma API configuration."""

    access_token: str
    base_url: str
    timeout_seconds: int
    max_depth: int
    image_format: str
    image_scale: float
    image_export_batch_size: int  # Max nodes per image export request (avoids API timeout)
    max_concurrent_downloads: int
    max_total_image_size_mb: float  # Stop processing if total image size exceeds this limit

    @classmethod
    def from_config(cls, config_service: "ConfigurationService") -> "FigmaConfig":
        """
        Load from config/figma_config.yaml.

        Note: access_token is loaded from Django settings (FIGMA_ACCESS_TOKEN)
        instead of the YAML config to ensure consistent credential management.
        """
        config = config_service.get_config("figma_config")
        figma = config.get("figma", {})

        return cls(
            access_token=_get_figma_access_token(),
            base_url=figma.get("base_url", "https://api.figma.com"),
            timeout_seconds=figma.get("timeout_seconds", 30),
            max_depth=figma.get("max_depth", 3),
            image_format=figma.get("image_format", "png"),
            image_scale=figma.get("image_scale", 2.0),
            image_export_batch_size=figma.get("image_export_batch_size", 15),
            max_concurrent_downloads=figma.get("max_concurrent_downloads", 5),
            max_total_image_size_mb=figma.get("max_total_image_size_mb", 50.0),
        )


@dataclass(frozen=True)
class FigmaRateLimitConfig:
    """
    Rate limiting configuration.

    Attributes:
        requests_per_minute: Maximum requests per minute (Figma default: 60).
        burst_size: Token bucket burst capacity.
        quota_threshold: Retry-After threshold (seconds) above which rate limit
            is considered quota exhaustion. Default: 300s (5 minutes).
        max_retry_after: Maximum Retry-After value to respect when retrying.
            Values above this are capped. Default: 300s (5 minutes).
    """

    requests_per_minute: int
    burst_size: int
    quota_threshold: float
    max_retry_after: float

    @classmethod
    def from_config(
        cls, config_service: "ConfigurationService"
    ) -> "FigmaRateLimitConfig":
        config = config_service.get_config("figma_config")
        rate_limit = config.get("figma", {}).get("rate_limit", {})

        return cls(
            requests_per_minute=rate_limit.get("requests_per_minute", 60),
            burst_size=rate_limit.get("burst_size", 10),
            quota_threshold=float(rate_limit.get("quota_threshold", 300.0)),
            max_retry_after=float(rate_limit.get("max_retry_after", 300.0)),
        )


@dataclass(frozen=True)
class FigmaRetryConfig:
    """Retry configuration for Figma API calls."""

    max_attempts: int
    min_wait: float
    max_wait: float
    jitter: float

    @classmethod
    def from_config(cls, config_service: "ConfigurationService") -> "FigmaRetryConfig":
        config = config_service.get_config("figma_config")
        retry = config.get("figma", {}).get("retry", {})

        return cls(
            max_attempts=retry.get("max_attempts", 5),
            min_wait=retry.get("min_wait", 0.5),
            max_wait=retry.get("max_wait", 60.0),
            jitter=retry.get("jitter", 2.0),
        )


@dataclass(frozen=True)
class FigmaCircuitBreakerConfig:
    """Circuit breaker configuration."""

    fail_max: int
    reset_timeout: int

    @classmethod
    def from_config(
        cls, config_service: "ConfigurationService"
    ) -> "FigmaCircuitBreakerConfig":
        config = config_service.get_config("figma_config")
        cb = config.get("figma", {}).get("circuit_breaker", {})

        return cls(
            fail_max=cb.get("fail_max", 5),
            reset_timeout=cb.get("reset_timeout", 30),
        )


# =============================================================================
# Rate Limit Optimization Configuration (NEW)
# =============================================================================


@dataclass(frozen=True)
class FigmaAdaptiveBatchingConfig:
    """
    Configuration for adaptive batch size management.

    Implements TCP Congestion Control-style algorithm (AIMD):
    - Start with initial_batch_size
    - On 429: batch_size = max(min_batch_size, batch_size * decrease_factor)
    - On success_streak_threshold successes: batch_size = min(max_batch_size, batch_size * increase_factor)

    Attributes:
        enabled: Whether adaptive batching is enabled
        initial_batch_size: Starting batch size
        min_batch_size: Never go below this
        max_batch_size: Never exceed this
        decrease_factor: Halve on 429 (multiplicative decrease)
        increase_factor: Slowly increase on success (additive-like increase)
        success_streak_threshold: Increase after N consecutive successes
    """

    enabled: bool
    initial_batch_size: int
    min_batch_size: int
    max_batch_size: int
    decrease_factor: float
    increase_factor: float
    success_streak_threshold: int

    @classmethod
    def from_config(
        cls, config_service: "ConfigurationService"
    ) -> "FigmaAdaptiveBatchingConfig":
        config = config_service.get_config("figma_config")
        adaptive = config.get("figma", {}).get("adaptive_batching", {})

        return cls(
            enabled=adaptive.get("enabled", True),
            initial_batch_size=adaptive.get("initial_batch_size", 15),
            min_batch_size=adaptive.get("min_batch_size", 3),
            max_batch_size=adaptive.get("max_batch_size", 25),
            decrease_factor=adaptive.get("decrease_factor", 0.5),
            increase_factor=adaptive.get("increase_factor", 1.1),
            success_streak_threshold=adaptive.get("success_streak_threshold", 5),
        )


@dataclass(frozen=True)
class FigmaThrottlingConfig:
    """
    Configuration for inter-batch throttling.

    Implements proactive rate limiting:
    - Wait delay_seconds between batch requests
    - On 429: delay = min(max_delay, delay * delay_increase_factor)
    - On success: delay = max(initial_delay, delay * delay_decrease_factor)

    Attributes:
        enabled: Whether throttling is enabled
        initial_delay_seconds: Starting delay between batches
        max_delay_seconds: Maximum delay
        delay_increase_factor: Double delay on 429
        delay_decrease_factor: Slowly reduce on success
        safety_factor: Multiply calculated delay by this
    """

    enabled: bool
    initial_delay_seconds: float
    max_delay_seconds: float
    delay_increase_factor: float
    delay_decrease_factor: float
    safety_factor: float

    @classmethod
    def from_config(
        cls, config_service: "ConfigurationService"
    ) -> "FigmaThrottlingConfig":
        config = config_service.get_config("figma_config")
        throttling = config.get("figma", {}).get("throttling", {})

        return cls(
            enabled=throttling.get("enabled", True),
            initial_delay_seconds=throttling.get("initial_delay_seconds", 1.0),
            max_delay_seconds=throttling.get("max_delay_seconds", 10.0),
            delay_increase_factor=throttling.get("delay_increase_factor", 2.0),
            delay_decrease_factor=throttling.get("delay_decrease_factor", 0.9),
            safety_factor=throttling.get("safety_factor", 1.2),
        )


@dataclass(frozen=True)
class FigmaImageCacheConfig:
    """
    Configuration for image caching in MinIO.

    Cache-first strategy:
    1. Check Redis for cached object_key (batch MGET)
    2. If miss, check MinIO directly (parallel asyncio.gather)
    3. If miss, fetch from Figma API and cache
    4. Back-fill Redis for MinIO hits (batch MSET)

    Attributes:
        enabled: Whether caching is enabled
        cache_key_prefix: Prefix for Redis cache keys
        ttl_seconds: Cache TTL (default: 7 days)
        version_aware: Include file version in cache key
        check_minio_on_miss: Check S3 directly if Redis miss
    """

    enabled: bool
    cache_key_prefix: str
    ttl_seconds: int
    version_aware: bool
    check_minio_on_miss: bool

    @classmethod
    def from_config(
        cls, config_service: "ConfigurationService"
    ) -> "FigmaImageCacheConfig":
        config = config_service.get_config("figma_config")
        cache = config.get("figma", {}).get("image_cache", {})

        return cls(
            enabled=cache.get("enabled", True),
            cache_key_prefix=cache.get("cache_key_prefix", "figma_img"),
            ttl_seconds=cache.get("ttl_seconds", 604800),  # 7 days
            version_aware=cache.get("version_aware", True),
            check_minio_on_miss=cache.get("check_minio_on_miss", True),
        )


@dataclass(frozen=True)
class FigmaLazyFetchingConfig:
    """
    Configuration for lazy (on-demand) image fetching.

    Lazy fetching flow:
    1. fetch_design_complete() returns metadata only
    2. Images are fetched via get_node_image(node_id) on demand
    3. Saves API calls when user only needs specific nodes

    Attributes:
        enabled: Enable lazy fetching by default
        auto_fetch_thumbnail: Always fetch file thumbnail
        max_eager_images: Fetch up to N images eagerly if small file
    """

    enabled: bool
    auto_fetch_thumbnail: bool
    max_eager_images: int

    @classmethod
    def from_config(
        cls, config_service: "ConfigurationService"
    ) -> "FigmaLazyFetchingConfig":
        config = config_service.get_config("figma_config")
        lazy = config.get("figma", {}).get("lazy_fetching", {})

        return cls(
            enabled=lazy.get("enabled", True),
            auto_fetch_thumbnail=lazy.get("auto_fetch_thumbnail", True),
            max_eager_images=lazy.get("max_eager_images", 5),
        )


@dataclass(frozen=True)
class FigmaMetadataCacheConfig:
    """
    Configuration for metadata caching in Redis.

    Metadata caching prevents API calls for file/node data that hasn't changed.
    This is especially important when Figma quota is exhausted.

    Cache Strategy:
    1. Generate cache key from file_key + node_ids + optional version
    2. Check Redis for cached metadata
    3. If hit: Return cached FigmaDesignResult (skip API call entirely)
    4. If miss: Fetch from Figma API, cache result

    Attributes:
        enabled: Whether metadata caching is enabled
        cache_key_prefix: Prefix for Redis cache keys
        ttl_seconds: Cache TTL (default: 1 hour - metadata changes more often than images)
        version_aware: If True, invalidate cache when file version changes
                       If False, use longer caching (useful when quota exhausted)
    """

    enabled: bool
    cache_key_prefix: str
    ttl_seconds: int
    version_aware: bool

    @classmethod
    def from_config(
        cls, config_service: "ConfigurationService"
    ) -> "FigmaMetadataCacheConfig":
        config = config_service.get_config("figma_config")
        cache = config.get("figma", {}).get("metadata_cache", {})

        return cls(
            enabled=cache.get("enabled", True),
            cache_key_prefix=cache.get("cache_key_prefix", "figma_meta"),
            ttl_seconds=cache.get("ttl_seconds", 3600),  # 1 hour
            version_aware=cache.get("version_aware", False),  # Disabled for quota resilience
        )
