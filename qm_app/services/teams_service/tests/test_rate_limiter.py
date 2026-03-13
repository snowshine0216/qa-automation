"""
Unit Tests for RateLimiter

Tests the token bucket rate limiter implementation.

Run with: pytest qm_app/services/teams_service/tests/test_rate_limiter.py -v
"""

import pytest
import asyncio
import sys
import os
import time
from pathlib import Path

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))

# Set environment variable for Django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")

# Configure Django before importing models
import django

django.setup()

from qm_app.services.teams_service.rate_limiter import RateLimiter


# =============================================================================
# RateLimiter Tests
# =============================================================================


class TestRateLimiter:
    """Test token bucket rate limiter."""

    def test_initialize_rate_limiter(self):
        """Test initializing a rate limiter."""
        limiter = RateLimiter(requests_per_second=10, burst_size=20)

        assert limiter.rate == 10
        assert limiter.burst == 20
        assert limiter.tokens == 20
        assert limiter.enabled is True

    def test_initialize_disabled_limiter(self):
        """Test initializing a disabled rate limiter."""
        limiter = RateLimiter(requests_per_second=10, burst_size=20, enabled=False)

        assert limiter.enabled is False

    @pytest.mark.asyncio
    async def test_acquire_single_token(self):
        """Test acquiring a single token."""
        limiter = RateLimiter(requests_per_second=10, burst_size=20)

        initial_tokens = limiter.tokens
        await limiter.acquire()

        # Should have consumed one token (or close to it due to replenishment)
        assert limiter.tokens < initial_tokens

    @pytest.mark.asyncio
    async def test_burst_capacity(self):
        """Test that burst capacity allows immediate requests."""
        limiter = RateLimiter(requests_per_second=10, burst_size=20)

        start_time = time.monotonic()

        # Make 20 requests (equal to burst size)
        for _ in range(20):
            await limiter.acquire()

        elapsed = time.monotonic() - start_time

        # Should complete quickly (< 0.5 seconds) due to burst
        assert elapsed < 0.5

    @pytest.mark.asyncio
    async def test_rate_limiting_after_burst(self):
        """Test that rate limiting kicks in after burst exhausted."""
        limiter = RateLimiter(requests_per_second=10, burst_size=5)

        # Exhaust burst capacity
        for _ in range(5):
            await limiter.acquire()

        # Next request should wait
        start_time = time.monotonic()
        await limiter.acquire()
        elapsed = time.monotonic() - start_time

        # Should wait at least 1/rate seconds (0.1s for 10 req/s)
        assert elapsed >= 0.05  # Allow some tolerance

    @pytest.mark.asyncio
    async def test_token_replenishment(self):
        """Test that tokens are replenished over time."""
        limiter = RateLimiter(requests_per_second=10, burst_size=10)

        # Exhaust tokens
        for _ in range(10):
            await limiter.acquire()

        # Wait for replenishment (0.2s = 2 tokens at 10/s)
        await asyncio.sleep(0.2)

        # Should be able to acquire without long wait
        start_time = time.monotonic()
        await limiter.acquire()
        await limiter.acquire()
        elapsed = time.monotonic() - start_time

        # Should complete quickly
        assert elapsed < 0.1

    @pytest.mark.asyncio
    async def test_disabled_limiter_no_throttling(self):
        """Test that disabled limiter doesn't throttle."""
        limiter = RateLimiter(requests_per_second=1, burst_size=1, enabled=False)

        start_time = time.monotonic()

        # Make many requests that would normally be throttled
        for _ in range(10):
            await limiter.acquire()

        elapsed = time.monotonic() - start_time

        # Should complete immediately
        assert elapsed < 0.1

    @pytest.mark.asyncio
    async def test_concurrent_requests(self):
        """Test concurrent requests to rate limiter."""
        limiter = RateLimiter(requests_per_second=20, burst_size=10)

        async def make_request():
            await limiter.acquire()
            return True

        # Make 10 concurrent requests
        tasks = [make_request() for _ in range(10)]
        results = await asyncio.gather(*tasks)

        assert len(results) == 10
        assert all(results)

    @pytest.mark.asyncio
    async def test_get_stats(self):
        """Test getting rate limiter statistics."""
        limiter = RateLimiter(requests_per_second=10, burst_size=20)

        # Make some requests
        for _ in range(5):
            await limiter.acquire()

        stats = limiter.get_stats()

        assert "enabled" in stats
        assert "rate" in stats
        assert "burst" in stats
        assert "available_tokens" in stats
        assert stats["enabled"] is True
        assert stats["rate"] == 10
        assert stats["burst"] == 20

    def test_disable_via_init(self):
        """Test creating a disabled rate limiter."""
        limiter = RateLimiter(requests_per_second=10, burst_size=20, enabled=False)
        assert limiter.enabled is False

    def test_enabled_by_default(self):
        """Test rate limiter enabled by default."""
        limiter = RateLimiter(requests_per_second=10, burst_size=20)
        assert limiter.enabled is True

    @pytest.mark.asyncio
    async def test_max_tokens_not_exceeded(self):
        """Test that tokens don't exceed burst size."""
        limiter = RateLimiter(requests_per_second=100, burst_size=10)

        # Wait for potential over-replenishment
        await asyncio.sleep(0.5)

        # Check that tokens are capped at burst size
        assert limiter.tokens <= 10


# =============================================================================
# Edge Cases
# =============================================================================


class TestRateLimiterEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_zero_rate_raises_error(self):
        """Test initialization with zero rate raises ValueError."""
        with pytest.raises(ValueError) as exc:
            RateLimiter(requests_per_second=0, burst_size=10)
        assert "positive" in str(exc.value)

    def test_very_high_rate(self):
        """Test initialization with very high rate."""
        limiter = RateLimiter(requests_per_second=1000, burst_size=100)
        assert limiter.rate == 1000

    @pytest.mark.asyncio
    async def test_acquire_with_no_tokens(self):
        """Test acquire waits when no tokens available."""
        limiter = RateLimiter(requests_per_second=10, burst_size=1)

        # Exhaust token
        await limiter.acquire()

        # Should wait for next token
        start_time = time.monotonic()
        await limiter.acquire()
        elapsed = time.monotonic() - start_time

        assert elapsed >= 0.05  # At least some wait time


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
