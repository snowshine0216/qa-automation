"""
Adaptive Batch Controller for Figma API.

Implements TCP Congestion Control-style algorithm to dynamically adjust
batch sizes and inter-batch delays based on API response patterns.

Design Pattern: AIMD (Additive Increase, Multiplicative Decrease)
- On success: Slowly increase batch size (additive-like via factor)
- On 429: Rapidly decrease batch size (multiplicative / halve)

Thread Safety Note:
    The asyncio.Lock is used for correctness intent rather than necessity.
    In Python's single-threaded asyncio loop, atomic operations don't race
    unless control is yielded via await. The lock documents intent and
    future-proofs against adding awaits inside record_success/record_failure.

Usage:
    from qm_app.services.figma_service.adaptive_batch_controller import AdaptiveBatchController
    from qm_app.services.figma_service.models import (
        FigmaAdaptiveBatchingConfig,
        FigmaThrottlingConfig,
    )

    controller = AdaptiveBatchController(batch_config, throttle_config)

    # Get current batch size
    batch_size = controller.get_batch_size()

    # Record outcome and get delay
    delay = await controller.record_success()  # or record_failure()
    await asyncio.sleep(delay)
"""

import asyncio
from dataclasses import dataclass, field
from typing import Dict, Any

from qm_app.utils.logger import app_logger as logger
from qm_app.services.figma_service.models.figma_config_models import (
    FigmaAdaptiveBatchingConfig,
    FigmaThrottlingConfig,
)


@dataclass
class AdaptiveBatchController:
    """
    Manages adaptive batch size and inter-batch delays.

    Thread-safe via asyncio.Lock for concurrent access.

    Note on Locking:
        The lock is retained for correctness intent. The critical sections
        currently contain no await points, so in single-threaded asyncio
        they're effectively atomic. The lock serves as documentation and
        future-proofing (minimal overhead: ~100ns uncontended).

    Attributes:
        batch_config: Configuration for batch size management
        throttle_config: Configuration for inter-batch delays
        current_batch_size: Current batch size (starts at initial)
        current_delay: Current inter-batch delay in seconds
        consecutive_successes: Counter for success streak tracking

    Example:
        controller = AdaptiveBatchController(batch_config, throttle_config)

        # Get current batch size
        batch_size = controller.get_batch_size()

        # Record outcome and get delay
        delay = await controller.record_success()  # or record_failure()
        await asyncio.sleep(delay)
    """

    batch_config: FigmaAdaptiveBatchingConfig
    throttle_config: FigmaThrottlingConfig
    current_batch_size: int = field(init=False)
    current_delay: float = field(init=False)
    consecutive_successes: int = field(init=False, default=0)
    _lock: asyncio.Lock = field(init=False, default_factory=asyncio.Lock)

    def __post_init__(self) -> None:
        """Initialize mutable state after dataclass construction."""
        self.current_batch_size = self.batch_config.initial_batch_size
        self.current_delay = self.throttle_config.initial_delay_seconds

    def get_batch_size(self) -> int:
        """
        Get current batch size for the next request.

        Returns:
            Current batch size (3-25 by default config)
        """
        return self.current_batch_size

    def get_delay(self) -> float:
        """
        Get current inter-batch delay.

        Returns:
            Delay in seconds (with safety factor applied)
        """
        return self.current_delay * self.throttle_config.safety_factor

    async def record_success(self) -> float:
        """
        Record a successful batch request and adjust parameters.

        Algorithm:
        1. Increment consecutive_successes counter
        2. If streak >= threshold: increase batch_size by increase_factor
        3. Decrease delay by delay_decrease_factor

        Returns:
            Recommended delay before next batch (seconds)
        """
        async with self._lock:
            self.consecutive_successes += 1

            # Increase batch size after success streak
            if self.consecutive_successes >= self.batch_config.success_streak_threshold:
                old_size = self.current_batch_size
                self.current_batch_size = min(
                    self.batch_config.max_batch_size,
                    int(self.current_batch_size * self.batch_config.increase_factor),
                )
                if self.current_batch_size > old_size:
                    logger.info(
                        f"AdaptiveBatch: Increased batch size {old_size} -> {self.current_batch_size} "
                        f"(after {self.consecutive_successes} successes)"
                    )
                self.consecutive_successes = 0  # Reset streak

            # Decrease delay on success
            old_delay = self.current_delay
            self.current_delay = max(
                self.throttle_config.initial_delay_seconds,
                self.current_delay * self.throttle_config.delay_decrease_factor,
            )

            if self.current_delay < old_delay:
                logger.debug(
                    f"AdaptiveBatch: Decreased delay {old_delay:.2f}s -> {self.current_delay:.2f}s"
                )

            return self.get_delay()

    async def record_failure(self, is_rate_limit: bool = True) -> float:
        """
        Record a failed batch request (especially 429) and adjust parameters.

        Algorithm (for rate limit errors):
        1. Reset consecutive_successes to 0
        2. Halve batch_size (multiplicative decrease)
        3. Double delay (multiplicative increase)

        Args:
            is_rate_limit: True if failure was 429, False for other errors

        Returns:
            Recommended delay before retry (seconds)
        """
        async with self._lock:
            self.consecutive_successes = 0

            if is_rate_limit:
                # AIMD: Multiplicative Decrease on rate limit
                old_size = self.current_batch_size
                self.current_batch_size = max(
                    self.batch_config.min_batch_size,
                    int(self.current_batch_size * self.batch_config.decrease_factor),
                )

                old_delay = self.current_delay
                self.current_delay = min(
                    self.throttle_config.max_delay_seconds,
                    self.current_delay * self.throttle_config.delay_increase_factor,
                )

                logger.warning(
                    f"AdaptiveBatch: Rate limit hit! "
                    f"batch_size: {old_size} -> {self.current_batch_size}, "
                    f"delay: {old_delay:.2f}s -> {self.current_delay:.2f}s"
                )

            return self.get_delay()

    def get_stats(self) -> Dict[str, Any]:
        """
        Get current controller statistics for monitoring.

        Returns:
            Dict with current_batch_size, current_delay, consecutive_successes
        """
        return {
            "current_batch_size": self.current_batch_size,
            "current_delay_seconds": self.current_delay,
            "effective_delay_seconds": self.get_delay(),
            "consecutive_successes": self.consecutive_successes,
            "min_batch_size": self.batch_config.min_batch_size,
            "max_batch_size": self.batch_config.max_batch_size,
        }

    def reset(self) -> None:
        """Reset controller to initial state (for testing or recovery)."""
        self.current_batch_size = self.batch_config.initial_batch_size
        self.current_delay = self.throttle_config.initial_delay_seconds
        self.consecutive_successes = 0
        logger.info("AdaptiveBatch: Controller reset to initial state")
