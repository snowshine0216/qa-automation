"""
Rate Limiter for Teams Service

Implements a token bucket rate limiter for controlling the rate of
requests to Microsoft Teams webhooks via Power Automate.

The token bucket algorithm allows for burst traffic up to a configurable
limit while maintaining a sustainable average request rate.

Usage:
    from qm_app.services.teams_service.rate_limiter import RateLimiter

    limiter = RateLimiter(requests_per_second=10, burst_size=20)
    
    # Acquire a token before making a request
    await limiter.acquire()
    
    # Make the request
    await post_to_webhook(...)

See Also:
    - docs/TEAMS_BASE_SERVICE_IMPLEMENTATION_PLAN.md
"""

import asyncio
import time
from typing import Optional

from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)


class RateLimiter:
    """
    Token bucket rate limiter for controlling API request rates.

    The token bucket algorithm works as follows:
    - A bucket holds tokens up to a maximum capacity (burst_size)
    - Tokens are added at a constant rate (requests_per_second)
    - Each request consumes one token
    - If no tokens are available, the request waits until a token is replenished

    Attributes:
        rate: Token replenishment rate (tokens per second)
        burst: Maximum bucket capacity
        tokens: Current token count
        last_update: Timestamp of last token update
        enabled: Whether rate limiting is active

    Example:
        limiter = RateLimiter(requests_per_second=10, burst_size=20)

        async def make_request():
            await limiter.acquire()
            # Token acquired, safe to make request
            await call_api()
    """

    def __init__(
        self,
        requests_per_second: float = 10.0,
        burst_size: int = 20,
        enabled: bool = True,
    ):
        """
        Initialize the rate limiter.

        Args:
            requests_per_second: Rate at which tokens are replenished.
                Must be positive. Default is 10 requests/second.
            burst_size: Maximum number of tokens (burst capacity).
                Must be at least 1. Default is 20.
            enabled: Whether rate limiting is active. When False,
                acquire() returns immediately without limiting.
        """
        if requests_per_second <= 0:
            raise ValueError("requests_per_second must be positive")
        if burst_size < 1:
            raise ValueError("burst_size must be at least 1")

        self.rate = requests_per_second
        self.burst = burst_size
        self.tokens = float(burst_size)  # Start with full bucket
        self.last_update = time.monotonic()
        self.enabled = enabled
        self._lock = asyncio.Lock()

        logger.debug(
            "RateLimiter initialized: rate=%.1f/s, burst=%d, enabled=%s",
            self.rate,
            self.burst,
            self.enabled,
        )

    async def acquire(self, tokens: int = 1) -> float:
        """
        Acquire tokens from the bucket, waiting if necessary.

        This method waits until the requested number of tokens are available.
        The wait time is calculated based on the token replenishment rate.

        Args:
            tokens: Number of tokens to acquire. Default is 1.

        Returns:
            The time waited in seconds (0 if no wait was needed).

        Example:
            wait_time = await limiter.acquire()
            if wait_time > 0:
                logger.info(f"Rate limited, waited {wait_time:.2f}s")
        """
        if not self.enabled:
            return 0.0

        async with self._lock:
            wait_time = await self._acquire_internal(tokens)
            return wait_time

    async def _acquire_internal(self, tokens: int) -> float:
        """Internal acquire logic (must be called with lock held)."""
        # Replenish tokens based on elapsed time
        now = time.monotonic()
        elapsed = now - self.last_update
        self.tokens = min(self.burst, self.tokens + elapsed * self.rate)
        self.last_update = now

        # Check if we have enough tokens
        if self.tokens >= tokens:
            self.tokens -= tokens
            return 0.0

        # Calculate wait time for tokens to become available
        tokens_needed = tokens - self.tokens
        wait_time = tokens_needed / self.rate

        logger.debug(
            "Rate limiter waiting: %.2fs for %.1f tokens (current: %.1f)",
            wait_time,
            tokens,
            self.tokens,
        )

        await asyncio.sleep(wait_time)

        # After waiting, consume the token
        # Recalculate tokens after sleep
        elapsed_after_sleep = time.monotonic() - self.last_update
        self.tokens = min(self.burst, self.tokens + elapsed_after_sleep * self.rate)
        self.last_update = time.monotonic()
        self.tokens -= tokens

        return wait_time

    def get_available_tokens(self) -> float:
        """
        Get the current number of available tokens.

        Note: This is a snapshot and may change immediately after reading
        due to time-based replenishment.

        Returns:
            Current token count (may be fractional).
        """
        now = time.monotonic()
        elapsed = now - self.last_update
        return min(self.burst, self.tokens + elapsed * self.rate)

    def reset(self) -> None:
        """
        Reset the rate limiter to full capacity.

        This fills the bucket to maximum capacity and resets
        the last update timestamp.
        """
        self.tokens = float(self.burst)
        self.last_update = time.monotonic()
        logger.debug("RateLimiter reset to full capacity: %d tokens", self.burst)

    def is_rate_limited(self) -> bool:
        """
        Check if the next request would be rate limited.

        Returns:
            True if the bucket has less than 1 token available.
        """
        return self.get_available_tokens() < 1.0

    def get_stats(self) -> dict:
        """
        Get rate limiter statistics.

        Returns:
            Dictionary containing:
                - enabled: Whether rate limiting is active
                - rate: Token replenishment rate
                - burst: Maximum bucket capacity
                - available_tokens: Current available tokens
                - is_rate_limited: Whether next request would wait
        """
        available = self.get_available_tokens()
        return {
            "enabled": self.enabled,
            "rate": self.rate,
            "burst": self.burst,
            "available_tokens": round(available, 2),
            "is_rate_limited": available < 1.0,
        }


# Create a default rate limiter instance for convenience
_default_limiter: Optional[RateLimiter] = None


def get_default_rate_limiter(
    requests_per_second: float = 10.0,
    burst_size: int = 20,
    enabled: bool = True,
) -> RateLimiter:
    """
    Get or create the default rate limiter instance.

    This function implements lazy initialization of a global rate limiter.
    The parameters are only used when creating a new instance.

    Args:
        requests_per_second: Token replenishment rate.
        burst_size: Maximum bucket capacity.
        enabled: Whether rate limiting is active.

    Returns:
        The global RateLimiter instance.
    """
    global _default_limiter
    if _default_limiter is None:
        _default_limiter = RateLimiter(
            requests_per_second=requests_per_second,
            burst_size=burst_size,
            enabled=enabled,
        )
    return _default_limiter


def reset_default_rate_limiter() -> None:
    """Reset the default rate limiter instance to None."""
    global _default_limiter
    _default_limiter = None


__all__ = [
    "RateLimiter",
    "get_default_rate_limiter",
    "reset_default_rate_limiter",
]
