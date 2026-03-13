"""
Token Bucket Rate Limiter for Figma API.

Implements async-safe rate limiting with configurable tokens per minute.
"""

import asyncio
import time
from dataclasses import dataclass, field


@dataclass
class TokenBucketRateLimiter:
    """
    Async-safe token bucket rate limiter.

    Args:
        tokens_per_minute: Maximum requests per minute
        burst_size: Maximum burst capacity
    """

    tokens_per_minute: int = 60
    burst_size: int = 10
    _tokens: float = field(init=False)
    _last_refill: float = field(init=False)
    _lock: asyncio.Lock = field(init=False, default_factory=asyncio.Lock)

    def __post_init__(self) -> None:
        self._tokens = float(self.burst_size)
        self._last_refill = time.monotonic()

    @property
    def _refill_rate(self) -> float:
        """Tokens added per second."""
        return self.tokens_per_minute / 60.0

    async def acquire(self, tokens: int = 1) -> float:
        """
        Acquire tokens, waiting if necessary.

        Returns:
            Wait time in seconds (0 if no wait needed)
        """
        async with self._lock:
            self._refill()
            wait_time = 0.0

            if self._tokens < tokens:
                # Calculate wait time
                tokens_needed = tokens - self._tokens
                wait_time = tokens_needed / self._refill_rate
                await asyncio.sleep(wait_time)
                self._refill()

            self._tokens -= tokens
            return wait_time

    def _refill(self) -> None:
        """Refill tokens based on elapsed time."""
        now = time.monotonic()
        elapsed = now - self._last_refill
        tokens_to_add = elapsed * self._refill_rate
        self._tokens = min(self.burst_size, self._tokens + tokens_to_add)
        self._last_refill = now

    @property
    def available_tokens(self) -> float:
        """Current available tokens (approximate)."""
        return self._tokens
