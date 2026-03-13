"""
Figma Base Service - HTTP client with auth, retry, and circuit breaker.

Reuses patterns from qm_app/utils/retry.py and circuit_breaker.py.
"""

from typing import Optional, Dict, Any

import httpx

from qm_app.utils.retry import (
    create_retry_decorator_with_retry_after,
    RETRIABLE_EXCEPTIONS,
)
from qm_app.utils.circuit_breaker import (
    create_circuit_breaker,
    async_circuit_breaker,
    register_circuit_breaker,
)
from qm_app.utils.logger import app_logger as logger

from qm_app.services.figma_service.models.figma_config_models import (
    FigmaConfig,
    FigmaRetryConfig,
    FigmaRateLimitConfig,
)
from qm_app.services.figma_service.exceptions import (
    FigmaAuthError,
    FigmaNotFoundError,
    FigmaRateLimitError,
    FigmaQuotaExhaustedError,
)
from qm_app.services.figma_service.rate_limiter import TokenBucketRateLimiter


# Include FigmaRateLimitError in retriable exceptions so tenacity retries on 429
# Note: FigmaQuotaExhaustedError is NOT included - quota exhaustion should not be retried
FIGMA_RETRIABLE_EXCEPTIONS = RETRIABLE_EXCEPTIONS + (FigmaRateLimitError,)


# Create Figma-specific circuit breaker
figma_breaker = create_circuit_breaker(
    name="figma_api",
    fail_max=5,
    reset_timeout=30,
)
register_circuit_breaker(figma_breaker)


class FigmaBaseService:
    """
    Base HTTP client for Figma API with resilience patterns.

    Features:
    - Token-based authentication
    - Rate limiting (token bucket)
    - Retry with exponential backoff
    - Circuit breaker for fail-fast
    """

    _instance: Optional["FigmaBaseService"] = None

    def __new__(cls, *args, **kwargs):
        """Singleton pattern."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(
        self,
        config: Optional[FigmaConfig] = None,
        retry_config: Optional[FigmaRetryConfig] = None,
        rate_limit_config: Optional[FigmaRateLimitConfig] = None,
        rate_limiter: Optional[TokenBucketRateLimiter] = None,
    ) -> None:
        if hasattr(self, "_initialized") and self._initialized:
            return

        self.config = config or self._load_config()
        self.retry_config = retry_config or self._load_retry_config()
        self._rate_limit_config = rate_limit_config or self._load_rate_limit_config()

        self._client = httpx.AsyncClient(
            base_url=self.config.base_url,
            headers={"X-FIGMA-TOKEN": self.config.access_token},
            timeout=self.config.timeout_seconds,
        )

        self._rate_limiter = rate_limiter or TokenBucketRateLimiter(
            tokens_per_minute=self._rate_limit_config.requests_per_minute,
            burst_size=self._rate_limit_config.burst_size,
        )

        self._initialized = True
        logger.info(
            "FigmaBaseService initialized: base_url=%s, quota_threshold=%.0fs, max_retry_after=%.0fs",
            self.config.base_url,
            self._rate_limit_config.quota_threshold,
            self._rate_limit_config.max_retry_after,
        )

    def _load_config(self) -> FigmaConfig:
        from qm_app.services.configuration_service import get_config_service

        return FigmaConfig.from_config(get_config_service())

    def _load_retry_config(self) -> FigmaRetryConfig:
        from qm_app.services.configuration_service import get_config_service

        return FigmaRetryConfig.from_config(get_config_service())

    def _load_rate_limit_config(self) -> FigmaRateLimitConfig:
        from qm_app.services.configuration_service import get_config_service

        return FigmaRateLimitConfig.from_config(get_config_service())

    @async_circuit_breaker(figma_breaker)
    async def _get(
        self, endpoint: str, params: Optional[Dict[str, Any]] = None
    ) -> Dict:
        """
        Perform GET request with rate limiting, retry, and circuit breaker.

        Rate limit handling (429) with tiered classification:
        - Temporary rate limit (retry_after <= quota_threshold): Retry with
          Retry-After awareness using WaitRetryAfter strategy
        - Quota exhaustion (retry_after > quota_threshold): Fail fast with
          FigmaQuotaExhaustedError, no retries

        Args:
            endpoint: API endpoint (e.g., "/v1/files/{key}")
            params: Query parameters

        Returns:
            JSON response as dict

        Raises:
            FigmaAuthError: On 401/403
            FigmaNotFoundError: On 404
            FigmaRateLimitError: On 429 (temporary rate limit) after retries exhausted
            FigmaQuotaExhaustedError: On 429 with large Retry-After (quota exhaustion)
            FigmaServiceError: On other errors
        """
        # Pre-request rate limiting (token bucket)
        await self._rate_limiter.acquire()

        # Custom retry condition: don't retry quota exhaustion
        def should_retry_rate_limit(exception: Exception) -> bool:
            """Skip retry for quota exhaustion, allow retry for temporary rate limits."""
            if isinstance(exception, FigmaRateLimitError):
                if exception.is_quota_exhausted:
                    logger.warning(
                        "Quota exhaustion detected (retry_after=%.0fs > threshold=%.0fs). "
                        "Skipping retry.",
                        exception.retry_after,
                        exception.quota_threshold,
                    )
                    return False
                return True  # Temporary rate limit - retry
            return True  # Other exceptions - use default behavior

        # Retry decorator with Retry-After awareness
        figma_retry = create_retry_decorator_with_retry_after(
            max_attempts=self.retry_config.max_attempts,
            fallback_initial=self.retry_config.min_wait,
            fallback_max=self.retry_config.max_wait,
            max_retry_after=self._rate_limit_config.max_retry_after,
            jitter=self.retry_config.jitter,
            exception_types=FIGMA_RETRIABLE_EXCEPTIONS,
            retry_condition=should_retry_rate_limit,
        )

        @figma_retry
        async def _do_request() -> Dict:
            response = await self._client.get(endpoint, params=params)
            return self._handle_response(response)

        return await _do_request()

    def _handle_response(self, response: httpx.Response) -> Dict:
        """
        Handle HTTP response and raise appropriate exceptions.

        For 429 responses, classifies as either:
        - FigmaRateLimitError (temporary, worth retrying)
        - FigmaQuotaExhaustedError (quota exhausted, fail fast)
        """
        if response.status_code == 200:
            return response.json()
        if response.status_code in (401, 403):
            raise FigmaAuthError(f"Authentication failed: {response.status_code}")
        if response.status_code == 404:
            raise FigmaNotFoundError(f"Resource not found: {response.url}")
        if response.status_code == 429:
            retry_after = self._parse_retry_after(response)
            quota_threshold = self._rate_limit_config.quota_threshold

            # Tiered classification: quota exhaustion vs temporary rate limit
            if retry_after is not None and retry_after > quota_threshold:
                logger.warning(
                    "Figma quota exhausted: retry_after=%.0fs (~%.1fh) > threshold=%.0fs. "
                    "This is likely a daily/monthly quota limit.",
                    retry_after,
                    retry_after / 3600,
                    quota_threshold,
                )
                raise FigmaQuotaExhaustedError(
                    f"Figma API quota exhausted. Retry after {retry_after}s (~{retry_after/3600:.1f}h)",
                    retry_after=retry_after,
                )

            # Temporary rate limit - will be retried with Retry-After awareness
            logger.info(
                "Temporary rate limit: retry_after=%s, threshold=%.0fs",
                retry_after,
                quota_threshold,
            )
            raise FigmaRateLimitError(
                "Rate limit exceeded",
                retry_after=retry_after,
                quota_threshold=quota_threshold,
            )
        response.raise_for_status()
        return {}

    def _parse_retry_after(self, response: httpx.Response) -> float | None:
        """
        Parse Retry-After header from response.

        Supports both delta-seconds (e.g., "60") and HTTP-date formats.

        Returns:
            Seconds to wait, or None if header not present/parseable.
        """
        retry_after = response.headers.get("Retry-After")
        if not retry_after:
            return None

        try:
            # Try parsing as integer seconds
            return float(retry_after)
        except ValueError:
            # Could be HTTP-date format, but Figma typically uses seconds
            logger.warning(f"Could not parse Retry-After header: {retry_after}")
            return None

    async def close(self) -> None:
        """Close HTTP client."""
        if self._client:
            await self._client.aclose()
            logger.debug("FigmaBaseService HTTP client closed")

    @classmethod
    def reset_singleton(cls) -> None:
        """Reset singleton instance for testing purposes."""
        cls._instance = None
