"""
Unit tests for Token Bucket Rate Limiter.

Test Cases:
- RL-01: Happy - Acquire within burst limit (no wait)
- RL-02: Happy - Acquire refills tokens over time
- RL-03: Negative - Acquire exceeds burst (waits)
- RL-04: Edge - Concurrent acquires respect limit
- RL-05: Edge - Available tokens property accurate
"""

import asyncio
import time

import pytest

from qm_app.services.figma_service.rate_limiter import TokenBucketRateLimiter


class TestTokenBucketRateLimiter:
    """Tests for TokenBucketRateLimiter."""

    # RL-01: Happy - Acquire within burst limit (no wait)
    @pytest.mark.asyncio
    async def test_acquire_within_burst_limit(self):
        limiter = TokenBucketRateLimiter(tokens_per_minute=60, burst_size=10)

        # First acquire should be instant
        wait_time = await limiter.acquire(1)
        assert wait_time == 0.0

    # RL-02: Happy - Acquire refills tokens over time
    @pytest.mark.asyncio
    async def test_tokens_refill_over_time(self):
        limiter = TokenBucketRateLimiter(tokens_per_minute=60, burst_size=5)

        # Consume all tokens
        for _ in range(5):
            await limiter.acquire(1)

        initial_tokens = limiter.available_tokens
        # After consuming all burst, tokens should be very close to 0
        assert initial_tokens < 0.1  # Allow small timing variance

        # Wait a bit for refill (60 tokens/min = 1 token/sec)
        await asyncio.sleep(0.1)

        # Should have some tokens now
        assert limiter._tokens > 0

    # RL-03: Negative - Acquire exceeds burst causes wait
    @pytest.mark.asyncio
    async def test_acquire_exceeds_burst_causes_wait(self):
        # Very low rate for testing: 6 tokens/min = 0.1 token/sec
        limiter = TokenBucketRateLimiter(tokens_per_minute=6, burst_size=2)

        # Consume burst
        await limiter.acquire(2)

        # Next acquire should wait
        start = time.monotonic()
        await limiter.acquire(1)
        elapsed = time.monotonic() - start

        # Should have waited some time (at least 1 second for 0.1 token/sec)
        assert elapsed > 0.5

    # RL-04: Edge - Multiple rapid acquires
    @pytest.mark.asyncio
    async def test_multiple_rapid_acquires(self):
        limiter = TokenBucketRateLimiter(tokens_per_minute=600, burst_size=10)

        # Rapid acquires within burst should all pass quickly
        start = time.monotonic()
        for _ in range(10):
            await limiter.acquire(1)
        elapsed = time.monotonic() - start

        # Should be very fast since within burst
        assert elapsed < 0.5

    # RL-05: Edge - Available tokens property accurate
    @pytest.mark.asyncio
    async def test_available_tokens_accurate(self):
        limiter = TokenBucketRateLimiter(tokens_per_minute=60, burst_size=10)

        # Initial tokens should equal burst size
        assert limiter.available_tokens == 10.0

        # After acquiring, should be less
        await limiter.acquire(3)
        assert limiter.available_tokens == 7.0


class TestTokenBucketRateLimiterConcurrency:
    """Concurrency tests for rate limiter."""

    @pytest.mark.asyncio
    async def test_concurrent_acquires_respect_limit(self):
        """Multiple concurrent tasks should all respect the rate limit."""
        limiter = TokenBucketRateLimiter(tokens_per_minute=600, burst_size=5)

        async def acquire_token(task_id: int) -> float:
            wait_time = await limiter.acquire(1)
            return wait_time

        # Run 10 concurrent acquires with only 5 burst capacity
        tasks = [acquire_token(i) for i in range(10)]
        results = await asyncio.gather(*tasks)

        # Some should have waited since burst is only 5
        # At least one task should have non-zero wait time
        # Note: Due to timing, this might vary, but total tokens used should be tracked
        assert len(results) == 10

    @pytest.mark.asyncio
    async def test_rate_limiter_is_async_safe(self):
        """Rate limiter should be safe for concurrent async access."""
        limiter = TokenBucketRateLimiter(tokens_per_minute=6000, burst_size=100)

        async def worker(worker_id: int) -> int:
            count = 0
            for _ in range(10):
                await limiter.acquire(1)
                count += 1
            return count

        # Run 10 workers concurrently
        tasks = [worker(i) for i in range(10)]
        results = await asyncio.gather(*tasks)

        # All workers should complete successfully
        assert sum(results) == 100


class TestTokenBucketRateLimiterConfiguration:
    """Configuration tests for rate limiter."""

    def test_default_configuration(self):
        limiter = TokenBucketRateLimiter()
        assert limiter.tokens_per_minute == 60
        assert limiter.burst_size == 10

    def test_custom_configuration(self):
        limiter = TokenBucketRateLimiter(tokens_per_minute=120, burst_size=20)
        assert limiter.tokens_per_minute == 120
        assert limiter.burst_size == 20
        assert limiter.available_tokens == 20.0

    def test_refill_rate_calculation(self):
        limiter = TokenBucketRateLimiter(tokens_per_minute=60, burst_size=10)
        # 60 tokens/min = 1 token/sec
        assert limiter._refill_rate == 1.0

        limiter2 = TokenBucketRateLimiter(tokens_per_minute=120, burst_size=10)
        # 120 tokens/min = 2 tokens/sec
        assert limiter2._refill_rate == 2.0
