# Figma Service Rate Limit Optimization - TDD Design Document

> **Implementation Status**: 🔄 **PLANNING** (2026-01-24)
>
> Refactoring FigmaService to implement proactive rate limit handling strategies.

## Review Status

> **Last Review**: 2026-01-24 | See [REVIEW_RESULTS.md](./REVIEW_RESULTS.md)
>
> **Key Changes from Review**:
> - ✅ Fixed N+1 Redis lookups → Using `MGET` for batch cache checks
> - ✅ Fixed N+1 MinIO checks → Using `asyncio.gather()` for parallel HEAD requests
> - ✅ Fixed N+1 Redis updates → Using `MSET` for batch cache writes
> - ✅ Added `ExportContext` dataclass to reduce method signature noise
> - ✅ Clarified async lock necessity (kept for correctness intent)
> - ✅ Added AIMD convergence simulation tests
> - ✅ Added cache fallback flow integration test (Redis Miss → MinIO Hit → Redis Set)
> - ✅ Added cold start testing mode to debug playground

---

## 1. Overview

### 1.1 Objective

Refactor the existing `FigmaService` to implement proactive rate limit optimization strategies that prevent 429 errors before they occur, rather than just reacting to them. This includes:

1. **Client-Side Throttling** - Token bucket rate limiting before requests
2. **Adaptive Batching** - Dynamic batch size adjustment based on API response
3. **Aggressive Caching** - Cache-first strategy using `ImageStorageService.batch_store_images`
4. **Lazy On-Demand Fetching** - Fetch images only when explicitly requested

### 1.2 Problem Statement

The current implementation has several limitations:

| Problem | Current Behavior | Desired Behavior |
|---------|------------------|------------------|
| **Reactive Rate Limiting** | Waits for 429, then retries with Retry-After | Proactively throttle to stay below limits |
| **Static Batching** | Fixed batch_size=15 regardless of API state | Adapt batch size based on success/failure |
| **No Image Caching** | Downloads same images every time | Cache images in MinIO, skip re-download |
| **Eager Image Fetching** | Exports ALL renderable nodes upfront | Fetch images only when LLM needs them |

### 1.3 Design Principles

- **Proactive over Reactive**: Prevent rate limits rather than handle them
- **Cache-First Architecture**: Never fetch the same image twice
- **Lazy Evaluation**: Defer expensive operations until actually needed
- **TCP Congestion Control Style**: Adaptive batching mimics proven network algorithms
- **Backward Compatible**: Maintain existing API surface for consumers

### 1.4 Key Dependencies

| Component | Purpose | Location |
|-----------|---------|----------|
| `ImageStorageService` | Image caching and batch storage | `qm_app/services/storage/image_storage_service.py` |
| `TokenBucketRateLimiter` | Client-side rate limiting | `qm_app/services/figma_service/rate_limiter.py` |
| `FigmaRateLimitConfig` | Rate limit configuration | `qm_app/services/figma_service/models/figma_config_models.py` |
| `safe_cache_get/set` | Redis caching | `qm_app/services/cache_service/cache_utils.py` |
| `create_retry_decorator_with_retry_after` | Retry-After aware retry | `qm_app/utils/retry.py` |

---

## 2. Architecture

### 2.1 High-Level Data Flow

```
User Request (URL or file_key)
          │
          ▼
    parse_figma_url()                    ← Pure function (unchanged)
          │
          ▼
    FigmaService.fetch_design_complete()
          │
    ┌─────┴───────────────────────────────────────┐
    │                                             │
    ▼                                             ▼
get_file_metadata()                      [LAZY MODE: Skip]
    │                                             │
    ▼                                             ▼
parse_nodes()                            export_images_lazy()  ← NEW: On-demand
    │                                             │
    └──────────────┬──────────────────────────────┘
                   │
                   ▼
           FigmaDesignResult
           (images populated lazily via get_node_image())
```

### 2.2 New Component Interactions

```
┌─────────────────────────────────────────────────────────────────────┐
│                         FigmaService                                │
│  ┌───────────────────────────────────────────────────────────────┐  │
│  │                    fetch_design_complete()                    │  │
│  │  - Fetches metadata only (cheap)                              │  │
│  │  - Returns FigmaDesignResult with lazy_images=True            │  │
│  └───────────────────────────────────────────────────────────────┘  │
│                              │                                      │
│  ┌───────────────────────────┴───────────────────────────────────┐  │
│  │                    AdaptiveBatchController                     │  │
│  │  - Manages batch_size dynamically (15 → 8 → 4 on 429)         │  │
│  │  - Manages inter_batch_delay dynamically (1s → 2s → 4s)       │  │
│  │  - TCP congestion control algorithm (halve on failure)         │  │
│  └───────────────────────────────────────────────────────────────┘  │
│                              │                                      │
│  ┌───────────────────────────┴───────────────────────────────────┐  │
│  │                    ThrottledImageExporter                      │  │
│  │  - Pre-request rate limiting via TokenBucketRateLimiter       │  │
│  │  - Inter-batch delays based on AdaptiveBatchController        │  │
│  │  - Circuit breaker integration for fail-fast                   │  │
│  └───────────────────────────────────────────────────────────────┘  │
│                              │                                      │
│  ┌───────────────────────────┴───────────────────────────────────┐  │
│  │                    FigmaImageCache                             │  │
│  │  - Cache-first: Check MinIO before Figma API                  │  │
│  │  - Uses ImageStorageService.batch_store_images()              │  │
│  │  - Cache key: file_key + node_id + version + scale + format   │  │
│  └───────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    ImageStorageService                              │
│  - batch_store_images() for bulk caching                           │
│  - download_from_storage() for cache retrieval                     │
│  - Redis cache for object_key lookups                              │
└─────────────────────────────────────────────────────────────────────┘
```

### 2.3 Module Structure

```
qm_app/services/figma_service/
├── __init__.py
├── figma_service.py               # Refactored with lazy fetching support
├── figma_base_service.py          # HTTP client (minor changes)
├── exceptions.py                  # (unchanged)
├── url_parser.py                  # (unchanged)
├── rate_limiter.py                # Enhanced TokenBucketRateLimiter
├── adaptive_batch_controller.py   # NEW: Adaptive batch size management
├── figma_image_cache.py           # NEW: Cache-first image handling + ExportContext
├── models/
│   ├── __init__.py
│   ├── figma_config_models.py     # Extended with new config fields
│   └── figma_response_models.py   # Extended with lazy loading support
├── docs/
│   ├── FIGMA_SERVICE_TDD_DESIGN.md
│   ├── RATE_LIMIT_HANDLING.md
│   ├── REVIEW_RESULTS.md          # Code review findings
│   └── FIGMA_RATE_LIMIT_OPTIMIZATION_TDD_PLAN.md  # This document
└── tests/
    ├── test_figma_service.py
    ├── test_url_parser.py
    ├── test_rate_limiter.py
    ├── test_adaptive_batch_controller.py   # NEW: Unit + AIMD simulation tests
    ├── test_figma_image_cache.py           # NEW: Unit + integration tests
    └── debug_playground_rate_limit_optimization.py  # NEW: With cold start mode
```

---

## 3. Configuration Updates

### 3.1 Extended YAML Configuration

```yaml
# config/figma_config.yaml

figma:
  # ... existing fields ...
  
  # NEW: Adaptive Batching Configuration
  adaptive_batching:
    enabled: true
    initial_batch_size: 15           # Starting batch size
    min_batch_size: 3                # Never go below this
    max_batch_size: 25               # Never exceed this
    decrease_factor: 0.5             # Halve on 429
    increase_factor: 1.1             # Slowly increase on success
    success_streak_threshold: 5      # Increase after N consecutive successes
  
  # NEW: Inter-Batch Throttling Configuration
  throttling:
    enabled: true
    initial_delay_seconds: 1.0       # Starting delay between batches
    max_delay_seconds: 10.0          # Maximum delay
    delay_increase_factor: 2.0       # Double delay on 429
    delay_decrease_factor: 0.9       # Slowly reduce on success
    safety_factor: 1.2               # Multiply calculated delay by this
  
  # NEW: Image Caching Configuration
  image_cache:
    enabled: true
    cache_key_prefix: "figma_img"
    ttl_seconds: 604800              # 7 days
    version_aware: true              # Include file version in cache key
    check_minio_on_miss: true        # Check S3 directly if Redis miss
  
  # NEW: Lazy Fetching Configuration
  lazy_fetching:
    enabled: true                    # Return metadata only by default
    auto_fetch_thumbnail: true       # Always fetch file thumbnail
    max_eager_images: 5              # Fetch up to N images eagerly if small file
```

### 3.2 New Configuration Dataclasses

```python
# File: qm_app/services/figma_service/models/figma_config_models.py

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from qm_app.services.configuration_service import ConfigurationService


@dataclass(frozen=True)
class FigmaAdaptiveBatchingConfig:
    """
    Configuration for adaptive batch size management.
    
    Implements TCP Congestion Control-style algorithm:
    - Start with initial_batch_size
    - On 429: batch_size = max(min_batch_size, batch_size * decrease_factor)
    - On success_streak_threshold successes: batch_size = min(max_batch_size, batch_size * increase_factor)
    """
    enabled: bool
    initial_batch_size: int
    min_batch_size: int
    max_batch_size: int
    decrease_factor: float
    increase_factor: float
    success_streak_threshold: int
    
    @classmethod
    def from_config(cls, config_service: "ConfigurationService") -> "FigmaAdaptiveBatchingConfig":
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
    """
    enabled: bool
    initial_delay_seconds: float
    max_delay_seconds: float
    delay_increase_factor: float
    delay_decrease_factor: float
    safety_factor: float
    
    @classmethod
    def from_config(cls, config_service: "ConfigurationService") -> "FigmaThrottlingConfig":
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
    1. Check Redis for cached object_key
    2. If miss, check MinIO directly
    3. If miss, fetch from Figma API and cache
    """
    enabled: bool
    cache_key_prefix: str
    ttl_seconds: int
    version_aware: bool
    check_minio_on_miss: bool
    
    @classmethod
    def from_config(cls, config_service: "ConfigurationService") -> "FigmaImageCacheConfig":
        config = config_service.get_config("figma_config")
        cache = config.get("figma", {}).get("image_cache", {})
        
        return cls(
            enabled=cache.get("enabled", True),
            cache_key_prefix=cache.get("cache_key_prefix", "figma_img"),
            ttl_seconds=cache.get("ttl_seconds", 604800),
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
    """
    enabled: bool
    auto_fetch_thumbnail: bool
    max_eager_images: int
    
    @classmethod
    def from_config(cls, config_service: "ConfigurationService") -> "FigmaLazyFetchingConfig":
        config = config_service.get_config("figma_config")
        lazy = config.get("figma", {}).get("lazy_fetching", {})
        
        return cls(
            enabled=lazy.get("enabled", True),
            auto_fetch_thumbnail=lazy.get("auto_fetch_thumbnail", True),
            max_eager_images=lazy.get("max_eager_images", 5),
        )
```

---

## 4. Component Implementation

### 4.1 AdaptiveBatchController

> **Review Note (2026-01-24)**: The `asyncio.Lock` is retained for "correctness intent" even though
> the critical sections do not contain `await` points. In Python's single-threaded asyncio loop,
> atomic CPU operations don't race unless control is yielded. However, keeping the lock:
> 1. Documents thread-safety intent explicitly
> 2. Future-proofs against adding `await` inside the lock
> 3. Has minimal overhead (uncontended lock acquisition is ~100ns)

```python
# File: qm_app/services/figma_service/adaptive_batch_controller.py

"""
Adaptive Batch Controller for Figma API.

Implements TCP Congestion Control-style algorithm to dynamically adjust
batch sizes and inter-batch delays based on API response patterns.

Design Pattern: AIMD (Additive Increase, Multiplicative Decrease)
- On success: Slowly increase batch size (additive)
- On 429: Rapidly decrease batch size (multiplicative / halve)

Thread Safety Note:
    The asyncio.Lock is used for correctness intent rather than necessity.
    In Python's single-threaded asyncio loop, atomic operations don't race
    unless control is yielded via await. The lock documents intent and
    future-proofs against adding awaits inside record_success/record_failure.
"""

from dataclasses import dataclass, field
import asyncio
from typing import Optional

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
    
    def get_stats(self) -> dict:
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
```

### 4.2 FigmaImageCache

> **Review Note (2026-01-24)**: This implementation addresses the N+1 performance issues
> identified in the code review by using:
> - Redis `MGET` for batch cache lookups (instead of sequential GET)
> - `asyncio.gather()` for parallel MinIO HEAD requests
> - Redis `MSET` for batch cache updates (instead of sequential SET)

```python
# File: qm_app/services/figma_service/figma_image_cache.py

"""
Figma Image Cache - Cache-first image handling.

Implements aggressive caching strategy:
1. Check Redis for cached MinIO object_key (batch MGET)
2. If Redis miss, check MinIO directly in parallel (asyncio.gather)
3. If MinIO miss, fetch from Figma API
4. Store in MinIO and cache object_keys in Redis (batch MSET)

Cache Key Format:
    {prefix}:{hash}
    Hash: sha256("{file_key}:{node_id}:{version}:{scale}:{format}")[:16]
    Example: figma_img:a1b2c3d4e5f6g7h8

Uses ImageStorageService.batch_store_images() for efficient bulk caching.

Performance Optimizations (from code review):
- Redis MGET: Single round-trip for all cache checks
- asyncio.gather: Parallel MinIO HEAD requests for fallback
- Redis MSET/pipeline: Batch cache updates after storage
"""

import asyncio
import hashlib
from dataclasses import dataclass
from typing import List, Dict, Optional, Tuple, TYPE_CHECKING

from django.core.cache import cache as django_cache

from qm_app.utils.logger import app_logger as logger
from qm_app.services.cache_service.cache_utils import safe_cache_get, safe_cache_set
from qm_app.services.figma_service.models.figma_config_models import FigmaImageCacheConfig

if TYPE_CHECKING:
    from qm_app.services.storage.image_storage_service import ImageStorageService
    from qm_app.services.storage.models import ExtractedImage
    from qm_app.services.figma_service.models.figma_response_models import FigmaImage


@dataclass(frozen=True)
class ExportContext:
    """
    Groups export parameters to reduce method signature noise.
    
    Review Note: Added per review recommendation to consolidate
    file_key, version, scale, format parameters.
    
    Attributes:
        file_key: Figma file key
        version: File version (for version-aware caching)
        scale: Image scale (1x, 2x, etc.)
        format: Image format (png, jpg, svg)
    """
    file_key: str
    version: str
    scale: float
    format: str


@dataclass
class FigmaCacheKey:
    """
    Represents a cache key for a Figma image.
    
    Attributes:
        file_key: Figma file key
        node_id: Node ID within the file
        version: File version (for version-aware caching)
        scale: Image scale (1x, 2x, etc.)
        format: Image format (png, jpg, svg)
    """
    file_key: str
    node_id: str
    version: str
    scale: float
    format: str
    
    def to_string(self, prefix: str) -> str:
        """Generate cache key string."""
        # Create deterministic hash for long values
        key_parts = f"{self.file_key}:{self.node_id}:{self.version}:{self.scale}:{self.format}"
        key_hash = hashlib.sha256(key_parts.encode()).hexdigest()[:16]
        return f"{prefix}:{key_hash}"
    
    def to_object_key_prefix(self) -> str:
        """Generate MinIO object key prefix."""
        safe_file_key = self.file_key.replace("/", "_")
        safe_node_id = self.node_id.replace(":", "-")
        return f"figma/{safe_file_key}/{safe_node_id}"
    
    def to_potential_object_key(self) -> str:
        """Generate potential MinIO object key for existence check."""
        prefix = self.to_object_key_prefix()
        return f"{prefix}/{self.scale}x.{self.format}"
    
    @classmethod
    def from_context(
        cls,
        context: ExportContext,
        node_id: str,
        version_aware: bool = True,
    ) -> "FigmaCacheKey":
        """Create cache key from ExportContext."""
        effective_version = context.version if version_aware else ""
        return cls(
            file_key=context.file_key,
            node_id=node_id,
            version=effective_version,
            scale=context.scale,
            format=context.format,
        )


class FigmaImageCache:
    """
    Cache-first image handling for Figma exports.
    
    Uses ImageStorageService for MinIO operations and Redis for fast lookups.
    
    Performance Characteristics:
        - Redis batch lookup: O(1) round-trip for N keys via MGET
        - MinIO fallback: O(1) time for N checks via asyncio.gather (parallel)
        - Redis batch update: O(1) round-trip for N keys via MSET
    
    Flow:
        1. generate_cache_keys() - Create cache keys for nodes
        2. check_cache() - Batch check Redis + parallel MinIO fallback
        3. store_images() - Store fetched images in MinIO + batch Redis update
        4. get_cached_images() - Retrieve cached images with base64 data
    
    Example:
        cache = FigmaImageCache(config, storage_service)
        context = ExportContext(file_key="abc", version="v1", scale=2.0, format="png")
        
        # Check what's already cached (single Redis round-trip)
        cached, missing = await cache.check_cache(context, node_ids)
        
        # Fetch only missing images from Figma API
        fetched_images = await figma_api.export_images(context.file_key, missing)
        
        # Store newly fetched images (batch Redis update)
        await cache.store_images(fetched_images, context)
    """
    
    def __init__(
        self,
        config: FigmaImageCacheConfig,
        storage_service: "ImageStorageService",
    ):
        """
        Initialize the image cache.
        
        Args:
            config: Cache configuration
            storage_service: ImageStorageService instance for MinIO operations
        """
        self.config = config
        self.storage = storage_service
    
    def generate_cache_key(
        self,
        file_key: str,
        node_id: str,
        version: str,
        scale: float,
        format: str,
    ) -> FigmaCacheKey:
        """
        Generate a cache key for a specific image.
        
        Args:
            file_key: Figma file key
            node_id: Node ID
            version: File version (use empty string if version-unaware)
            scale: Image scale
            format: Image format
        
        Returns:
            FigmaCacheKey instance
        """
        effective_version = version if self.config.version_aware else ""
        return FigmaCacheKey(
            file_key=file_key,
            node_id=node_id,
            version=effective_version,
            scale=scale,
            format=format,
        )
    
    def _generate_cache_keys_batch(
        self,
        context: ExportContext,
        node_ids: List[str],
    ) -> Dict[str, FigmaCacheKey]:
        """
        Generate cache keys for multiple nodes.
        
        Args:
            context: Export context with file_key, version, scale, format
            node_ids: List of node IDs
        
        Returns:
            Dict mapping node_id to FigmaCacheKey
        """
        return {
            node_id: FigmaCacheKey.from_context(
                context, node_id, self.config.version_aware
            )
            for node_id in node_ids
        }
    
    async def _batch_redis_get(
        self,
        redis_keys: List[str],
    ) -> Dict[str, Optional[str]]:
        """
        Batch fetch from Redis using MGET.
        
        Performance: Single round-trip for all keys.
        
        Args:
            redis_keys: List of Redis keys to fetch
        
        Returns:
            Dict mapping redis_key to value (None if not found)
        """
        if not redis_keys:
            return {}
        
        try:
            # Use Django cache's get_many for batch lookup
            # This uses MGET under the hood for Redis backend
            values = django_cache.get_many(redis_keys)
            return {key: values.get(key) for key in redis_keys}
        except Exception as e:
            logger.warning(f"Redis MGET failed, falling back to sequential: {e}")
            # Fallback to sequential (graceful degradation)
            return {key: safe_cache_get(key) for key in redis_keys}
    
    async def _batch_redis_set(
        self,
        key_value_pairs: Dict[str, str],
        timeout: int,
    ) -> None:
        """
        Batch set to Redis using MSET/set_many.
        
        Performance: Single round-trip for all keys.
        
        Args:
            key_value_pairs: Dict mapping redis_key to value
            timeout: TTL in seconds
        """
        if not key_value_pairs:
            return
        
        try:
            # Use Django cache's set_many for batch update
            # This uses MSET or pipelining under the hood for Redis backend
            django_cache.set_many(key_value_pairs, timeout=timeout)
            logger.debug(f"Batch Redis SET: {len(key_value_pairs)} keys")
        except Exception as e:
            logger.warning(f"Redis MSET failed, falling back to sequential: {e}")
            # Fallback to sequential (graceful degradation)
            for key, value in key_value_pairs.items():
                safe_cache_set(key, value, timeout=timeout)
    
    async def _parallel_minio_check(
        self,
        cache_keys: List[FigmaCacheKey],
    ) -> Dict[str, str]:
        """
        Check MinIO for object existence in parallel.
        
        Performance: O(1) time for N checks via asyncio.gather.
        
        Args:
            cache_keys: List of FigmaCacheKey to check
        
        Returns:
            Dict mapping node_id to object_key for found objects
        """
        if not cache_keys:
            return {}
        
        async def check_single(cache_key: FigmaCacheKey) -> Tuple[str, Optional[str]]:
            """Check if single object exists in MinIO."""
            potential_key = cache_key.to_potential_object_key()
            try:
                # file_exists is a HEAD request - lightweight
                exists = await asyncio.to_thread(
                    self.storage.storage_service.file_exists,
                    potential_key,
                )
                if exists:
                    return cache_key.node_id, potential_key
            except Exception as e:
                logger.debug(f"MinIO check failed for {cache_key.node_id}: {e}")
            return cache_key.node_id, None
        
        # Run all checks in parallel
        results = await asyncio.gather(
            *[check_single(ck) for ck in cache_keys],
            return_exceptions=True,
        )
        
        found: Dict[str, str] = {}
        for result in results:
            if isinstance(result, Exception):
                logger.debug(f"MinIO parallel check exception: {result}")
                continue
            node_id, object_key = result
            if object_key:
                found[node_id] = object_key
        
        return found
    
    async def check_cache(
        self,
        file_key: str,
        node_ids: List[str],
        version: str,
        scale: float,
        format: str,
    ) -> Tuple[Dict[str, str], List[str]]:
        """
        Check cache for existing images using batch operations.
        
        Strategy (optimized for N+1 prevention):
        1. Generate all cache keys upfront
        2. Batch Redis MGET for all keys (single round-trip)
        3. For Redis misses: Parallel MinIO HEAD checks (asyncio.gather)
        4. Back-fill Redis for MinIO hits (batch MSET)
        
        Args:
            file_key: Figma file key
            node_ids: List of node IDs to check
            version: File version
            scale: Image scale
            format: Image format
        
        Returns:
            Tuple of (cached_object_keys, missing_node_ids):
            - cached_object_keys: Dict mapping node_id to MinIO object_key
            - missing_node_ids: List of node_ids not found in cache
        """
        if not self.config.enabled:
            return {}, node_ids
        
        if not node_ids:
            return {}, []
        
        # Create ExportContext for cleaner code
        context = ExportContext(
            file_key=file_key,
            version=version,
            scale=scale,
            format=format,
        )
        
        # Step 1: Generate all cache keys
        cache_keys = self._generate_cache_keys_batch(context, node_ids)
        redis_key_to_node = {
            ck.to_string(self.config.cache_key_prefix): node_id
            for node_id, ck in cache_keys.items()
        }
        
        # Step 2: Batch Redis lookup (single round-trip)
        redis_results = await self._batch_redis_get(list(redis_key_to_node.keys()))
        
        # Separate hits and misses
        cached: Dict[str, str] = {}
        redis_misses: List[str] = []  # node_ids that missed Redis
        
        for redis_key, node_id in redis_key_to_node.items():
            object_key = redis_results.get(redis_key)
            if object_key:
                logger.debug(f"Cache HIT (Redis): {node_id} -> {object_key}")
                cached[node_id] = object_key
            else:
                redis_misses.append(node_id)
        
        # Step 3: For Redis misses, check MinIO in parallel (if configured)
        if redis_misses and self.config.check_minio_on_miss:
            miss_cache_keys = [cache_keys[nid] for nid in redis_misses]
            minio_hits = await self._parallel_minio_check(miss_cache_keys)
            
            if minio_hits:
                # Back-fill Redis cache (batch MSET)
                backfill_pairs: Dict[str, str] = {}
                for node_id, object_key in minio_hits.items():
                    logger.debug(f"Cache HIT (MinIO): {node_id} -> {object_key}")
                    cached[node_id] = object_key
                    redis_key = cache_keys[node_id].to_string(self.config.cache_key_prefix)
                    backfill_pairs[redis_key] = object_key
                
                # Batch back-fill Redis
                await self._batch_redis_set(backfill_pairs, self.config.ttl_seconds)
                logger.debug(f"Back-filled {len(backfill_pairs)} keys to Redis")
        
        # Determine final missing list
        missing = [nid for nid in node_ids if nid not in cached]
        
        logger.info(
            f"Cache check: {len(cached)} hits, {len(missing)} misses "
            f"(file_key={file_key[:8]}...)"
        )
        return cached, missing
    
    async def store_images(
        self,
        images: List["FigmaImage"],
        file_key: str,
        version: str,
    ) -> List["FigmaImage"]:
        """
        Store fetched images in MinIO and batch cache object_keys in Redis.
        
        Uses:
        - ImageStorageService.batch_store_images() for efficient bulk storage
        - Redis MSET for batch cache updates (single round-trip)
        
        Args:
            images: List of FigmaImage with figma_export_url populated
            file_key: Figma file key
            version: File version
        
        Returns:
            List of FigmaImage with object_key and base64_data_uri populated
        """
        if not self.config.enabled or not images:
            return images
        
        from qm_app.services.storage.models import ExtractedImage
        
        # Convert FigmaImage to ExtractedImage for storage service
        extracted_images: List[ExtractedImage] = []
        for img in images:
            cache_key = self.generate_cache_key(
                file_key, img.node_id, version, img.scale, img.format
            )
            object_key_prefix = cache_key.to_object_key_prefix()
            filename = f"{img.scale}x.{img.format}"
            
            extracted = ExtractedImage(
                source_url=img.figma_export_url,
                filename=filename,
                alt_text=img.node_name,
            )
            extracted_images.append(extracted)
        
        # Use context_id that maps to the object_key_prefix structure
        context_id = f"figma/{file_key}"
        
        # Batch store images (downloads, stores in MinIO, generates base64)
        stored_images = await self.storage.store_images_batch(
            images=extracted_images,
            context_id=context_id,
        )
        
        # Collect Redis updates for batch MSET
        redis_updates: Dict[str, str] = {}
        result_images: List["FigmaImage"] = []
        
        for figma_img, stored in zip(images, stored_images):
            if stored.object_key:
                # Prepare Redis cache update
                cache_key = self.generate_cache_key(
                    file_key, figma_img.node_id, version, figma_img.scale, figma_img.format
                )
                redis_key = cache_key.to_string(self.config.cache_key_prefix)
                redis_updates[redis_key] = stored.object_key
                
                # Update FigmaImage with storage info
                updated = figma_img.model_copy(update={
                    "base64_data_uri": stored.base64_data_uri,
                    "content_type": stored.content_type or figma_img.content_type,
                    "size_bytes": stored.size_bytes or figma_img.size_bytes,
                })
                result_images.append(updated)
            else:
                result_images.append(figma_img)
        
        # Batch Redis update (single round-trip)
        if redis_updates:
            await self._batch_redis_set(redis_updates, self.config.ttl_seconds)
        
        stored_count = sum(1 for img in result_images if img.base64_data_uri)
        logger.info(
            f"Stored {stored_count}/{len(images)} images in MinIO cache "
            f"(file_key={file_key[:8]}...)"
        )
        
        return result_images
    
    async def get_cached_images(
        self,
        cached_object_keys: Dict[str, str],
        original_images: List["FigmaImage"],
    ) -> List["FigmaImage"]:
        """
        Retrieve cached images from MinIO and populate base64_data_uri.
        
        Args:
            cached_object_keys: Dict mapping node_id to MinIO object_key
            original_images: Original FigmaImage list (for metadata)
        
        Returns:
            List of FigmaImage with base64_data_uri populated from cache
        """
        from qm_app.services.storage.models import ExtractedImage
        
        if not cached_object_keys:
            return []
        
        # Create ExtractedImage objects with object_key for download
        images_to_download: List[ExtractedImage] = []
        node_id_map: Dict[str, int] = {}  # Map node_id to index in images_to_download
        
        for node_id, object_key in cached_object_keys.items():
            extracted = ExtractedImage(
                source_url="",  # Not needed for storage download
                filename=node_id,
                object_key=object_key,
            )
            node_id_map[node_id] = len(images_to_download)
            images_to_download.append(extracted)
        
        # Batch download from MinIO
        downloaded = await self.storage.download_from_storage_batch(images_to_download)
        
        # Map back to FigmaImage objects
        result_images: List["FigmaImage"] = []
        for figma_img in original_images:
            if figma_img.node_id in cached_object_keys:
                idx = node_id_map[figma_img.node_id]
                stored = downloaded[idx]
                if stored.has_base64_data:
                    updated = figma_img.model_copy(update={
                        "base64_data_uri": stored.base64_data_uri,
                        "content_type": stored.content_type or figma_img.content_type,
                        "size_bytes": stored.size_bytes or figma_img.size_bytes,
                    })
                    result_images.append(updated)
                else:
                    result_images.append(figma_img)
            else:
                result_images.append(figma_img)
        
        return result_images
```

### 4.3 Extended FigmaDesignResult (Lazy Loading Support)

```python
# File: qm_app/services/figma_service/models/figma_response_models.py
# (Additions to existing file)

from pydantic import BaseModel, Field, PrivateAttr
from typing import Optional, List, Callable, Awaitable, TYPE_CHECKING
from datetime import datetime

if TYPE_CHECKING:
    from qm_app.services.figma_service.figma_service import FigmaService


class FigmaDesignResult(BaseModel):
    """
    Complete result from fetching a Figma design.
    
    Supports lazy image loading via get_node_image() method.
    """
    file_key: str
    file_name: str
    last_modified: datetime
    version: str
    thumbnail_url: Optional[str] = None
    nodes: list["FigmaNode"] = Field(default_factory=list)
    images: list["FigmaImage"] = Field(default_factory=list)
    
    # Metadata
    total_nodes: int = 0
    renderable_nodes: int = 0
    fetch_duration_seconds: float = 0.0
    
    # Image size tracking
    total_image_size_bytes: int = 0
    max_total_image_size_reached: bool = False
    images_skipped_due_to_size_limit: int = 0
    
    # NEW: Lazy loading support
    lazy_images_enabled: bool = False
    renderable_node_ids: list[str] = Field(default_factory=list)
    images_fetched_count: int = 0
    
    # Private attribute for service reference (not serialized)
    _service: Optional["FigmaService"] = PrivateAttr(default=None)
    
    def set_service(self, service: "FigmaService") -> None:
        """Set service reference for lazy image fetching."""
        self._service = service
    
    async def get_node_image(
        self,
        node_id: str,
        force_refresh: bool = False,
    ) -> Optional["FigmaImage"]:
        """
        Get image for a specific node (lazy fetch if needed).
        
        This method implements on-demand fetching:
        1. Check if image already in self.images
        2. If not found and service available, fetch from Figma API
        3. Cache the result for subsequent calls
        
        Args:
            node_id: The node ID to fetch image for
            force_refresh: If True, bypass cache and re-fetch
        
        Returns:
            FigmaImage with base64_data_uri, or None if fetch failed
        
        Example:
            result = await service.fetch_design_complete(url)
            
            # Later, when LLM needs a specific image:
            image = await result.get_node_image("1-234")
            if image and image.base64_data_uri:
                llm_input = {"image": image.base64_data_uri}
        """
        # Check if already fetched
        if not force_refresh:
            for img in self.images:
                if img.node_id == node_id:
                    return img
        
        # Check if service is available for lazy fetch
        if self._service is None:
            logger.warning(f"Cannot lazy-fetch image {node_id}: no service reference")
            return None
        
        # Check if node is renderable
        if node_id not in self.renderable_node_ids:
            logger.warning(f"Node {node_id} is not renderable (not in renderable_node_ids)")
            return None
        
        # Lazy fetch the image
        logger.info(f"Lazy-fetching image for node {node_id}")
        image = await self._service.fetch_single_node_image(
            file_key=self.file_key,
            node_id=node_id,
            version=self.version,
        )
        
        if image:
            self.images.append(image)
            self.images_fetched_count += 1
            if image.size_bytes:
                self.total_image_size_bytes += image.size_bytes
        
        return image
    
    async def get_all_images(
        self,
        max_images: Optional[int] = None,
    ) -> List["FigmaImage"]:
        """
        Get all renderable images (fetching any not yet loaded).
        
        Args:
            max_images: Maximum number of images to fetch (None = all)
        
        Returns:
            List of all FigmaImage objects with base64_data_uri
        """
        if not self.lazy_images_enabled:
            return self.images
        
        # Determine which nodes need fetching
        fetched_ids = {img.node_id for img in self.images}
        to_fetch = [nid for nid in self.renderable_node_ids if nid not in fetched_ids]
        
        if max_images:
            to_fetch = to_fetch[:max_images - len(self.images)]
        
        # Fetch missing images
        for node_id in to_fetch:
            await self.get_node_image(node_id)
        
        return self.images
```

### 4.4 Refactored FigmaService

```python
# File: qm_app/services/figma_service/figma_service.py
# (Key changes to existing file)

"""
Figma Service - High-level API for fetching Figma designs.

REFACTORED with:
- Adaptive batch size control
- Proactive inter-batch throttling
- Cache-first image handling
- Lazy (on-demand) image fetching
"""

import asyncio
import time
from datetime import datetime
from typing import Optional, List, Dict, Any

from qm_app.utils.logger import app_logger as logger

from qm_app.services.figma_service.figma_base_service import FigmaBaseService
from qm_app.services.figma_service.url_parser import parse_figma_url
from qm_app.services.figma_service.adaptive_batch_controller import AdaptiveBatchController
from qm_app.services.figma_service.figma_image_cache import FigmaImageCache
from qm_app.services.figma_service.models.figma_config_models import (
    FigmaConfig,
    FigmaAdaptiveBatchingConfig,
    FigmaThrottlingConfig,
    FigmaImageCacheConfig,
    FigmaLazyFetchingConfig,
)
from qm_app.services.figma_service.models.figma_response_models import (
    FigmaDesignResult,
    FigmaNode,
    FigmaImage,
)
from qm_app.services.figma_service.exceptions import FigmaRateLimitError


RENDERABLE_TYPES = {"FRAME", "COMPONENT", "COMPONENT_SET", "GROUP", "INSTANCE", "VECTOR"}


class FigmaService(FigmaBaseService):
    """
    High-level Figma API service with rate limit optimization.
    
    New Features:
    - Adaptive batching: Adjusts batch size based on API response
    - Proactive throttling: Delays between batches to prevent 429s
    - Cache-first: Uses MinIO cache before Figma API
    - Lazy fetching: Defers image export until explicitly requested
    
    Usage:
        service = FigmaService()
        
        # Lazy mode (default): Returns metadata only
        result = await service.fetch_design_complete(url)
        
        # Get specific image on demand
        image = await result.get_node_image("1-234")
        
        # Or get all images at once
        all_images = await result.get_all_images()
    """
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # Load new configuration
        self._adaptive_batch_config = self._load_adaptive_batch_config()
        self._throttle_config = self._load_throttle_config()
        self._cache_config = self._load_cache_config()
        self._lazy_config = self._load_lazy_config()
        
        # Initialize components
        self._batch_controller = AdaptiveBatchController(
            batch_config=self._adaptive_batch_config,
            throttle_config=self._throttle_config,
        )
        
        self._image_cache: Optional[FigmaImageCache] = None  # Lazy init
    
    def _load_adaptive_batch_config(self) -> FigmaAdaptiveBatchingConfig:
        from qm_app.services.configuration_service import get_config_service
        return FigmaAdaptiveBatchingConfig.from_config(get_config_service())
    
    def _load_throttle_config(self) -> FigmaThrottlingConfig:
        from qm_app.services.configuration_service import get_config_service
        return FigmaThrottlingConfig.from_config(get_config_service())
    
    def _load_cache_config(self) -> FigmaImageCacheConfig:
        from qm_app.services.configuration_service import get_config_service
        return FigmaImageCacheConfig.from_config(get_config_service())
    
    def _load_lazy_config(self) -> FigmaLazyFetchingConfig:
        from qm_app.services.configuration_service import get_config_service
        return FigmaLazyFetchingConfig.from_config(get_config_service())
    
    @property
    def image_cache(self) -> FigmaImageCache:
        """Lazy initialize image cache."""
        if self._image_cache is None:
            from qm_app.services.storage.image_storage_service import get_figma_image_storage
            storage = get_figma_image_storage()
            self._image_cache = FigmaImageCache(self._cache_config, storage)
        return self._image_cache
    
    async def fetch_design_complete(
        self,
        url_or_key: str,
        node_ids: Optional[List[str]] = None,
        export_images: bool = True,
        lazy_mode: Optional[bool] = None,
    ) -> FigmaDesignResult:
        """
        Fetch complete Figma design with optimized rate limit handling.
        
        New Parameters:
            lazy_mode: If True, defer image fetching until get_node_image() is called.
                       If None, uses config.lazy_fetching.enabled (default: True).
        
        Flow:
            1. Parse URL and fetch file metadata (cheap)
            2. Extract renderable node IDs
            3. If lazy_mode=True: Return result immediately (images populated on-demand)
            4. If lazy_mode=False: Fetch all images with adaptive batching + caching
        
        Returns:
            FigmaDesignResult with lazy loading support via get_node_image()
        """
        start_time = time.monotonic()
        
        # Determine lazy mode
        use_lazy = lazy_mode if lazy_mode is not None else self._lazy_config.enabled
        
        # Parse URL
        parsed = parse_figma_url(url_or_key)
        file_key = parsed.file_key
        effective_node_ids = node_ids or parsed.node_ids
        
        logger.info(
            f"Fetching Figma design: file_key={file_key}, nodes={effective_node_ids}, "
            f"lazy_mode={use_lazy}"
        )
        
        # Fetch file/nodes metadata
        if effective_node_ids:
            result = await self._get_file_nodes(file_key, effective_node_ids)
        else:
            result = await self._get_file(file_key)
        
        # Extract renderable node IDs (always needed for lazy fetching)
        renderable_ids = self._extract_renderable_node_ids(result.nodes)
        
        # Update result with lazy loading metadata
        result = result.model_copy(update={
            "renderable_node_ids": renderable_ids,
            "renderable_nodes": len(renderable_ids),
            "lazy_images_enabled": use_lazy,
        })
        result.set_service(self)
        
        # Export images based on mode
        if export_images and renderable_ids:
            if use_lazy:
                # Lazy mode: Small files get eager fetching
                if len(renderable_ids) <= self._lazy_config.max_eager_images:
                    logger.info(
                        f"Small file ({len(renderable_ids)} nodes), fetching all images eagerly"
                    )
                    images, size_info = await self._export_images_with_cache(
                        file_key, renderable_ids, result.version
                    )
                    result = result.model_copy(update={
                        "images": images,
                        "total_image_size_bytes": size_info["total_size_bytes"],
                        "max_total_image_size_reached": size_info["limit_reached"],
                        "images_skipped_due_to_size_limit": size_info["images_skipped"],
                        "images_fetched_count": len(images),
                    })
                else:
                    # Large file: Defer image fetching
                    logger.info(
                        f"Large file ({len(renderable_ids)} nodes), deferring image fetching"
                    )
            else:
                # Eager mode: Fetch all images with adaptive batching
                images, size_info = await self._export_images_with_cache(
                    file_key, renderable_ids, result.version
                )
                result = result.model_copy(update={
                    "images": images,
                    "total_image_size_bytes": size_info["total_size_bytes"],
                    "max_total_image_size_reached": size_info["limit_reached"],
                    "images_skipped_due_to_size_limit": size_info["images_skipped"],
                    "images_fetched_count": len(images),
                })
        
        result = result.model_copy(
            update={"fetch_duration_seconds": time.monotonic() - start_time}
        )
        
        logger.info(
            f"Figma design fetched: {result.total_nodes} nodes, "
            f"{len(result.images)} images loaded, {len(renderable_ids)} renderable"
        )
        
        return result
    
    async def fetch_single_node_image(
        self,
        file_key: str,
        node_id: str,
        version: str,
    ) -> Optional[FigmaImage]:
        """
        Fetch image for a single node (used by lazy loading).
        
        Implements cache-first strategy:
        1. Check cache for existing image
        2. If miss, export from Figma API
        3. Store in cache for future requests
        
        Args:
            file_key: Figma file key
            node_id: Node ID to export
            version: File version for cache key
        
        Returns:
            FigmaImage with base64_data_uri, or None on failure
        """
        # Check cache first
        cached, missing = await self.image_cache.check_cache(
            file_key=file_key,
            node_ids=[node_id],
            version=version,
            scale=self.config.image_scale,
            format=self.config.image_format,
        )
        
        if node_id in cached:
            # Cache hit - retrieve from MinIO
            placeholder_image = FigmaImage(
                node_id=node_id,
                node_name=node_id,
                figma_export_url="",
                format=self.config.image_format,
                scale=self.config.image_scale,
            )
            cached_images = await self.image_cache.get_cached_images(
                cached_object_keys=cached,
                original_images=[placeholder_image],
            )
            return cached_images[0] if cached_images else None
        
        # Cache miss - fetch from Figma API
        logger.info(f"Cache miss for {node_id}, fetching from Figma API")
        
        try:
            images = await self._export_images(file_key, [node_id])
            if not images:
                return None
            
            # Store in cache and convert to base64
            stored_images = await self.image_cache.store_images(
                images=images,
                file_key=file_key,
                version=version,
            )
            
            return stored_images[0] if stored_images else None
            
        except Exception as e:
            logger.error(f"Failed to fetch image for node {node_id}: {e}")
            return None
    
    async def _export_images_with_cache(
        self,
        file_key: str,
        node_ids: List[str],
        version: str,
    ) -> tuple[List[FigmaImage], Dict[str, Any]]:
        """
        Export images with cache-first strategy and adaptive batching.
        
        Flow:
        1. Check cache for all node_ids
        2. Retrieve cached images from MinIO
        3. Export missing images from Figma API (with adaptive batching)
        4. Store newly fetched images in cache
        5. Combine cached + fetched results
        
        Returns:
            Tuple of (images, size_info)
        """
        size_info = {
            "total_size_bytes": 0,
            "limit_reached": False,
            "images_skipped": 0,
            "cache_hits": 0,
            "cache_misses": 0,
        }
        
        if not node_ids:
            return [], size_info
        
        # Step 1: Check cache
        cached_keys, missing_ids = await self.image_cache.check_cache(
            file_key=file_key,
            node_ids=node_ids,
            version=version,
            scale=self.config.image_scale,
            format=self.config.image_format,
        )
        
        size_info["cache_hits"] = len(cached_keys)
        size_info["cache_misses"] = len(missing_ids)
        
        all_images: List[FigmaImage] = []
        
        # Step 2: Retrieve cached images
        if cached_keys:
            placeholder_images = [
                FigmaImage(
                    node_id=nid,
                    node_name=nid,
                    figma_export_url="",
                    format=self.config.image_format,
                    scale=self.config.image_scale,
                )
                for nid in cached_keys.keys()
            ]
            cached_images = await self.image_cache.get_cached_images(
                cached_object_keys=cached_keys,
                original_images=placeholder_images,
            )
            all_images.extend(cached_images)
            
            # Update size info
            for img in cached_images:
                if img.size_bytes:
                    size_info["total_size_bytes"] += img.size_bytes
        
        # Step 3: Export missing images with adaptive batching
        if missing_ids:
            fetched_images, fetch_size_info = await self._export_images_adaptive(
                file_key=file_key,
                node_ids=missing_ids,
            )
            
            # Step 4: Store in cache
            if fetched_images:
                cached_new = await self.image_cache.store_images(
                    images=fetched_images,
                    file_key=file_key,
                    version=version,
                )
                all_images.extend(cached_new)
            
            # Merge size info
            size_info["total_size_bytes"] += fetch_size_info.get("total_size_bytes", 0)
            size_info["limit_reached"] = fetch_size_info.get("limit_reached", False)
            size_info["images_skipped"] = fetch_size_info.get("images_skipped", 0)
        
        logger.info(
            f"Export complete: {len(all_images)} images "
            f"(cache: {size_info['cache_hits']}, API: {size_info['cache_misses']})"
        )
        
        return all_images, size_info
    
    async def _export_images_adaptive(
        self,
        file_key: str,
        node_ids: List[str],
    ) -> tuple[List[FigmaImage], Dict[str, Any]]:
        """
        Export images using adaptive batch size and inter-batch throttling.
        
        Algorithm:
        1. Get current batch_size from AdaptiveBatchController
        2. Process batch
        3. On success: record_success() - may increase batch_size
        4. On 429: record_failure() - halves batch_size, increases delay
        5. Wait recommended delay before next batch
        
        This implements TCP-style congestion control for API calls.
        """
        size_info = {
            "total_size_bytes": 0,
            "limit_reached": False,
            "images_skipped": 0,
        }
        
        if not node_ids:
            return [], size_info
        
        all_images: List[FigmaImage] = []
        remaining_ids = list(node_ids)
        max_size_bytes = self.config.max_total_image_size_mb * 1024 * 1024
        
        logger.info(
            f"Starting adaptive export: {len(node_ids)} nodes, "
            f"initial_batch={self._batch_controller.get_batch_size()}"
        )
        
        while remaining_ids and not size_info["limit_reached"]:
            # Get current adaptive batch size
            batch_size = self._batch_controller.get_batch_size()
            batch_ids = remaining_ids[:batch_size]
            remaining_ids = remaining_ids[batch_size:]
            
            batch_num = (len(node_ids) - len(remaining_ids)) // batch_size
            logger.debug(
                f"Processing batch {batch_num}: {len(batch_ids)} nodes "
                f"(batch_size={batch_size})"
            )
            
            try:
                # Export batch
                batch_images = await self._export_images_batch(file_key, batch_ids)
                
                # Convert to base64 with size limit
                converted, batch_size_info = await self._convert_images_to_base64_with_limit(
                    batch_images,
                    max_size_bytes - size_info["total_size_bytes"],
                )
                
                all_images.extend(converted)
                size_info["total_size_bytes"] += batch_size_info["total_size_bytes"]
                
                if batch_size_info["limit_reached"]:
                    size_info["limit_reached"] = True
                    size_info["images_skipped"] = len(remaining_ids)
                    logger.warning(
                        f"Size limit reached at batch {batch_num}, "
                        f"{len(remaining_ids)} nodes skipped"
                    )
                    break
                
                # Record success and get delay
                delay = await self._batch_controller.record_success()
                
                if remaining_ids:
                    logger.debug(f"Waiting {delay:.2f}s before next batch")
                    await asyncio.sleep(delay)
                
            except FigmaRateLimitError as e:
                # Record failure and get increased delay
                delay = await self._batch_controller.record_failure(is_rate_limit=True)
                
                # Put failed batch back for retry with smaller batch size
                remaining_ids = batch_ids + remaining_ids
                
                logger.warning(
                    f"Rate limit at batch {batch_num}, "
                    f"new_batch_size={self._batch_controller.get_batch_size()}, "
                    f"waiting {delay:.2f}s"
                )
                await asyncio.sleep(delay)
                
            except Exception as e:
                # Non-rate-limit error - record failure but don't retry this batch
                await self._batch_controller.record_failure(is_rate_limit=False)
                logger.error(f"Batch {batch_num} failed: {e}")
                # Continue with remaining batches
        
        logger.info(
            f"Adaptive export complete: {len(all_images)}/{len(node_ids)} images, "
            f"final_batch_size={self._batch_controller.get_batch_size()}, "
            f"total_size={size_info['total_size_bytes'] / 1024 / 1024:.2f}MB"
        )
        
        return all_images, size_info
    
    async def _export_images_batch(
        self,
        file_key: str,
        node_ids: List[str],
    ) -> List[FigmaImage]:
        """
        Export a single batch of images via Figma API.
        
        Uses pre-request rate limiting via TokenBucketRateLimiter.
        """
        if not node_ids:
            return []
        
        ids_str = ",".join(node_ids)
        params = {
            "ids": ids_str,
            "format": self.config.image_format,
            "scale": self.config.image_scale,
        }
        
        # Rate limit (token bucket) before request
        await self._rate_limiter.acquire()
        
        data = await self._get(f"/v1/images/{file_key}", params)
        image_urls = data.get("images", {})
        
        return [
            FigmaImage(
                node_id=nid,
                node_name=nid,
                figma_export_url=url,
                format=self.config.image_format,
                scale=self.config.image_scale,
            )
            for nid, url in image_urls.items()
            if url
        ]
    
    async def _convert_images_to_base64_with_limit(
        self,
        images: List[FigmaImage],
        remaining_size_budget: float,
    ) -> tuple[List[FigmaImage], Dict[str, Any]]:
        """
        Convert images to base64 with size limit enforcement.
        
        Stops processing when remaining_size_budget is exceeded.
        """
        from qm_app.services.storage.image_storage_service import get_figma_image_storage
        from qm_app.services.storage.utils import generate_base64_data_uri
        
        size_info = {
            "total_size_bytes": 0,
            "limit_reached": False,
            "images_skipped": 0,
        }
        
        if not images:
            return [], size_info
        
        storage_service = get_figma_image_storage()
        processed: List[FigmaImage] = []
        
        for image in images:
            try:
                image_bytes = await storage_service.download_service.download_image(
                    image.figma_export_url
                )
                if not image_bytes:
                    processed.append(image)
                    continue
                
                image_size = len(image_bytes)
                
                # Check size limit
                if size_info["total_size_bytes"] + image_size > remaining_size_budget:
                    size_info["limit_reached"] = True
                    size_info["images_skipped"] = len(images) - len(processed)
                    break
                
                size_info["total_size_bytes"] += image_size
                
                content_type = storage_service.download_service.detect_mime_type(
                    image.figma_export_url, image_bytes
                )
                base64_data_uri = generate_base64_data_uri(image_bytes, content_type)
                
                processed.append(image.model_copy(update={
                    "base64_data_uri": base64_data_uri,
                    "content_type": content_type,
                    "size_bytes": image_size,
                }))
                
            except Exception as e:
                logger.error(f"Failed to convert image {image.node_id}: {e}")
                processed.append(image)
        
        return processed, size_info
    
    # ... (keep existing methods unchanged)
```

---

## 5. Test Strategy

### 5.1 Test File Structure

```
qm_app/services/figma_service/tests/
├── test_adaptive_batch_controller.py   # NEW
├── test_figma_image_cache.py           # NEW
├── test_figma_service_optimized.py     # NEW: Tests for refactored service
└── ... (existing test files)
```

### 5.2 Test Cases - AdaptiveBatchController

| Test ID | Case Type | Description |
|---------|-----------|-------------|
| ABC-01 | Happy | Initial batch size matches config |
| ABC-02 | Happy | Initial delay matches config |
| ABC-03 | Happy | record_success() decreases delay |
| ABC-04 | Happy | record_success() streak increases batch size |
| ABC-05 | Negative | record_failure(rate_limit=True) halves batch size |
| ABC-06 | Negative | record_failure(rate_limit=True) doubles delay |
| ABC-07 | Edge | batch_size never goes below min_batch_size |
| ABC-08 | Edge | batch_size never exceeds max_batch_size |
| ABC-09 | Edge | delay never exceeds max_delay_seconds |
| ABC-10 | Edge | Concurrent access is thread-safe |
| ABC-11 | **Simulation** | **AIMD convergence over sequence of success/failures** |
| ABC-12 | **Simulation** | **Recovery pattern: rapid decrease then gradual increase** |

### 5.3 Test Cases - FigmaImageCache

| Test ID | Case Type | Description |
|---------|-----------|-------------|
| FIC-01 | Happy | check_cache() returns cached keys from Redis (batch MGET) |
| FIC-02 | Happy | check_cache() returns missing for uncached nodes |
| FIC-03 | Happy | store_images() saves to MinIO and Redis (batch MSET) |
| FIC-04 | Happy | get_cached_images() retrieves base64 from MinIO |
| FIC-05 | Negative | check_cache() with disabled config returns all missing |
| FIC-06 | Negative | Redis connection error falls back gracefully |
| FIC-07 | Edge | Version-aware caching creates different keys |
| FIC-08 | Edge | check_minio_on_miss=True checks MinIO on Redis miss (parallel) |
| FIC-09 | **Integration** | **Cache fallback flow: Redis Miss → MinIO Hit → Redis Set** |
| FIC-10 | **Performance** | **Batch MGET is single round-trip for N keys** |
| FIC-11 | **Performance** | **Parallel MinIO checks run concurrently (asyncio.gather)** |

### 5.4 Test Cases - FigmaService Optimized

| Test ID | Case Type | Description |
|---------|-----------|-------------|
| FSO-01 | Happy | fetch_design_complete() with lazy_mode=True returns metadata only |
| FSO-02 | Happy | get_node_image() fetches single image on demand |
| FSO-03 | Happy | get_all_images() fetches all renderable images |
| FSO-04 | Happy | Cache hit skips Figma API call |
| FSO-05 | Happy | Cache miss fetches from API and caches |
| FSO-06 | Negative | 429 triggers batch size decrease |
| FSO-07 | Negative | 429 triggers delay increase |
| FSO-08 | Negative | Quota exhaustion fails fast without retry |
| FSO-09 | Edge | Small file (< max_eager_images) fetches eagerly |
| FSO-10 | Edge | Large file defers to lazy fetching |
| FSO-11 | Edge | Size limit stops processing mid-batch |
| FSO-12 | Integration | Full flow: cache miss -> API -> cache -> cache hit |

### 5.5 Test Implementation Example

```python
# File: qm_app/services/figma_service/tests/test_adaptive_batch_controller.py

import pytest
import asyncio
from qm_app.services.figma_service.adaptive_batch_controller import AdaptiveBatchController
from qm_app.services.figma_service.models.figma_config_models import (
    FigmaAdaptiveBatchingConfig,
    FigmaThrottlingConfig,
)


@pytest.fixture
def batch_config():
    return FigmaAdaptiveBatchingConfig(
        enabled=True,
        initial_batch_size=15,
        min_batch_size=3,
        max_batch_size=25,
        decrease_factor=0.5,
        increase_factor=1.1,
        success_streak_threshold=5,
    )


@pytest.fixture
def throttle_config():
    return FigmaThrottlingConfig(
        enabled=True,
        initial_delay_seconds=1.0,
        max_delay_seconds=10.0,
        delay_increase_factor=2.0,
        delay_decrease_factor=0.9,
        safety_factor=1.2,
    )


@pytest.fixture
def controller(batch_config, throttle_config):
    return AdaptiveBatchController(batch_config, throttle_config)


class TestAdaptiveBatchController:
    """Tests for AdaptiveBatchController."""
    
    # ABC-01: Happy - Initial batch size matches config
    def test_initial_batch_size(self, controller):
        assert controller.get_batch_size() == 15
    
    # ABC-02: Happy - Initial delay matches config
    def test_initial_delay(self, controller):
        # Effective delay = initial * safety_factor = 1.0 * 1.2 = 1.2
        assert controller.get_delay() == pytest.approx(1.2)
    
    # ABC-05: Negative - record_failure halves batch size
    @pytest.mark.asyncio
    async def test_failure_halves_batch_size(self, controller):
        await controller.record_failure(is_rate_limit=True)
        # 15 * 0.5 = 7.5 -> 7 (int)
        assert controller.get_batch_size() == 7
    
    # ABC-06: Negative - record_failure doubles delay
    @pytest.mark.asyncio
    async def test_failure_doubles_delay(self, controller):
        initial_delay = controller.current_delay
        await controller.record_failure(is_rate_limit=True)
        # 1.0 * 2.0 = 2.0
        assert controller.current_delay == pytest.approx(2.0)
    
    # ABC-07: Edge - batch_size never below min
    @pytest.mark.asyncio
    async def test_batch_size_never_below_min(self, controller):
        # Halve 5 times: 15 -> 7 -> 3 -> 3 -> 3
        for _ in range(5):
            await controller.record_failure(is_rate_limit=True)
        assert controller.get_batch_size() == 3
    
    # ABC-08: Edge - batch_size never above max
    @pytest.mark.asyncio
    async def test_batch_size_never_above_max(self, controller):
        # Set to near max and trigger increase
        controller.current_batch_size = 24
        for _ in range(controller.batch_config.success_streak_threshold):
            await controller.record_success()
        # 24 * 1.1 = 26.4 -> capped at 25
        assert controller.get_batch_size() == 25
    
    # ABC-10: Edge - Thread-safe concurrent access
    @pytest.mark.asyncio
    async def test_concurrent_access_safe(self, controller):
        async def run_operations():
            for _ in range(10):
                await controller.record_success()
                await controller.record_failure(is_rate_limit=True)
        
        # Run multiple concurrent tasks
        await asyncio.gather(*[run_operations() for _ in range(5)])
        
        # Should not raise and state should be consistent
        assert controller.get_batch_size() >= 3
        assert controller.get_batch_size() <= 25
    
    # ABC-11: Simulation - AIMD convergence over sequence
    @pytest.mark.asyncio
    async def test_aimd_convergence_simulation(self, controller):
        """
        Simulate real-world pattern: successes until rate limit, then recovery.
        
        Expected behavior:
        - Batch size increases slowly during success streak
        - On rate limit: batch size halves, delay doubles
        - After recovery: gradual return to higher batch size
        """
        history = []
        
        # Phase 1: Success streak (should increase batch size)
        for _ in range(10):
            await controller.record_success()
            history.append(("success", controller.get_batch_size(), controller.current_delay))
        
        batch_after_success = controller.get_batch_size()
        assert batch_after_success >= 15, "Batch size should increase after success streak"
        
        # Phase 2: Rate limit hit (should halve batch, double delay)
        await controller.record_failure(is_rate_limit=True)
        history.append(("failure", controller.get_batch_size(), controller.current_delay))
        
        batch_after_failure = controller.get_batch_size()
        assert batch_after_failure < batch_after_success, "Batch size should decrease after rate limit"
        
        # Phase 3: Recovery (another success streak)
        for _ in range(10):
            await controller.record_success()
            history.append(("success", controller.get_batch_size(), controller.current_delay))
        
        batch_after_recovery = controller.get_batch_size()
        assert batch_after_recovery > batch_after_failure, "Batch size should recover after success streak"
        
        # Verify convergence: should be between min and max
        assert controller.batch_config.min_batch_size <= controller.get_batch_size() <= controller.batch_config.max_batch_size
    
    # ABC-12: Simulation - Recovery pattern visualization
    @pytest.mark.asyncio
    async def test_recovery_pattern_rapid_decrease_gradual_increase(self, controller):
        """
        Verify AIMD property: rapid decrease, gradual increase.
        
        - Multiple rate limits should rapidly decrease batch size
        - Recovery should be gradual (requires multiple success streaks)
        """
        # Rapid decrease: 3 consecutive rate limits
        initial = controller.get_batch_size()  # 15
        for _ in range(3):
            await controller.record_failure(is_rate_limit=True)
        
        after_rapid_decrease = controller.get_batch_size()
        # 15 -> 7 -> 3 -> 3 (capped at min)
        assert after_rapid_decrease == controller.batch_config.min_batch_size
        
        # Gradual increase: many successes needed to recover
        successes_to_recover = 0
        while controller.get_batch_size() < initial and successes_to_recover < 100:
            await controller.record_success()
            successes_to_recover += 1
        
        # Should take multiple success streaks (at least 2-3x the threshold)
        assert successes_to_recover >= controller.batch_config.success_streak_threshold * 2
```

### 5.6 Test Implementation - FigmaImageCache (New Tests from Review)

```python
# File: qm_app/services/figma_service/tests/test_figma_image_cache.py

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from qm_app.services.figma_service.figma_image_cache import (
    FigmaImageCache,
    FigmaCacheKey,
    ExportContext,
)
from qm_app.services.figma_service.models.figma_config_models import FigmaImageCacheConfig


@pytest.fixture
def cache_config():
    return FigmaImageCacheConfig(
        enabled=True,
        cache_key_prefix="figma_img",
        ttl_seconds=604800,
        version_aware=True,
        check_minio_on_miss=True,
    )


@pytest.fixture
def mock_storage():
    storage = MagicMock()
    storage.storage_service = MagicMock()
    return storage


@pytest.fixture
def image_cache(cache_config, mock_storage):
    return FigmaImageCache(cache_config, mock_storage)


class TestFigmaImageCache:
    """Tests for FigmaImageCache with N+1 optimizations."""
    
    # FIC-09: Integration - Cache fallback flow
    @pytest.mark.asyncio
    async def test_cache_fallback_flow_redis_miss_minio_hit_redis_set(
        self,
        image_cache,
        mock_storage,
    ):
        """
        Test the self-healing cache flow:
        1. Redis Miss (cache empty)
        2. MinIO Hit (file exists in storage)
        3. Redis Set (back-fill cache)
        
        This ensures the cache "heals" itself when Redis is cleared
        but MinIO still has the data.
        """
        node_ids = ["node-1", "node-2"]
        context = ExportContext(
            file_key="test-file",
            version="v123",
            scale=2.0,
            format="png",
        )
        
        # Mock Redis MGET returning empty (all misses)
        with patch.object(image_cache, '_batch_redis_get', new_callable=AsyncMock) as mock_redis_get:
            mock_redis_get.return_value = {
                "figma_img:hash1": None,
                "figma_img:hash2": None,
            }
            
            # Mock MinIO file_exists returning True for all
            mock_storage.storage_service.file_exists.return_value = True
            
            # Mock batch Redis set
            with patch.object(image_cache, '_batch_redis_set', new_callable=AsyncMock) as mock_redis_set:
                # Execute
                cached, missing = await image_cache.check_cache(
                    file_key=context.file_key,
                    node_ids=node_ids,
                    version=context.version,
                    scale=context.scale,
                    format=context.format,
                )
                
                # Verify: All should be cache hits (from MinIO)
                assert len(cached) == 2
                assert len(missing) == 0
                
                # Verify: Redis was back-filled
                mock_redis_set.assert_called_once()
                backfill_args = mock_redis_set.call_args[0][0]
                assert len(backfill_args) == 2, "Should back-fill 2 keys to Redis"
    
    # FIC-10: Performance - Batch MGET is single round-trip
    @pytest.mark.asyncio
    async def test_batch_mget_single_round_trip(self, image_cache):
        """
        Verify that batch Redis lookup uses a single MGET call,
        not N sequential GET calls.
        """
        node_ids = ["node-1", "node-2", "node-3", "node-4", "node-5"]
        
        with patch('qm_app.services.figma_service.figma_image_cache.django_cache') as mock_cache:
            # Mock get_many (MGET equivalent)
            mock_cache.get_many.return_value = {}
            
            # Disable MinIO fallback to isolate Redis test
            image_cache.config = FigmaImageCacheConfig(
                enabled=True,
                cache_key_prefix="figma_img",
                ttl_seconds=604800,
                version_aware=True,
                check_minio_on_miss=False,  # Disable MinIO fallback
            )
            
            await image_cache.check_cache(
                file_key="test-file",
                node_ids=node_ids,
                version="v1",
                scale=2.0,
                format="png",
            )
            
            # Verify: get_many called exactly once (not N times)
            assert mock_cache.get_many.call_count == 1
            
            # Verify: All 5 keys were requested in single call
            requested_keys = mock_cache.get_many.call_args[0][0]
            assert len(requested_keys) == 5
    
    # FIC-11: Performance - Parallel MinIO checks with asyncio.gather
    @pytest.mark.asyncio
    async def test_parallel_minio_checks_asyncio_gather(
        self,
        image_cache,
        mock_storage,
    ):
        """
        Verify that MinIO existence checks run in parallel using asyncio.gather,
        not sequentially.
        """
        node_ids = ["node-1", "node-2", "node-3"]
        
        # Track call timing
        call_times = []
        
        async def mock_file_exists(key):
            call_times.append(asyncio.get_event_loop().time())
            await asyncio.sleep(0.1)  # Simulate 100ms HEAD request
            return True
        
        # Mock Redis returning all misses
        with patch.object(image_cache, '_batch_redis_get', new_callable=AsyncMock) as mock_redis:
            mock_redis.return_value = {f"key-{i}": None for i in range(3)}
            
            # Mock file_exists with timing
            with patch('asyncio.to_thread', side_effect=lambda fn, key: mock_file_exists(key)):
                with patch.object(image_cache, '_batch_redis_set', new_callable=AsyncMock):
                    start = asyncio.get_event_loop().time()
                    
                    await image_cache.check_cache(
                        file_key="test-file",
                        node_ids=node_ids,
                        version="v1",
                        scale=2.0,
                        format="png",
                    )
                    
                    elapsed = asyncio.get_event_loop().time() - start
        
        # If parallel: 3 checks at 100ms each should take ~100ms total
        # If sequential: would take ~300ms
        # Allow some margin for test overhead
        assert elapsed < 0.25, f"Checks should run in parallel, took {elapsed:.3f}s (expected ~0.1s)"


class TestExportContext:
    """Tests for ExportContext dataclass."""
    
    def test_export_context_immutable(self):
        """ExportContext should be frozen (immutable)."""
        context = ExportContext(
            file_key="test",
            version="v1",
            scale=2.0,
            format="png",
        )
        
        with pytest.raises(AttributeError):
            context.file_key = "modified"
    
    def test_cache_key_from_context(self):
        """FigmaCacheKey.from_context creates correct key."""
        context = ExportContext(
            file_key="abc123",
            version="v456",
            scale=2.0,
            format="png",
        )
        
        cache_key = FigmaCacheKey.from_context(context, "node-1", version_aware=True)
        
        assert cache_key.file_key == "abc123"
        assert cache_key.node_id == "node-1"
        assert cache_key.version == "v456"
        assert cache_key.scale == 2.0
        assert cache_key.format == "png"
    
    def test_cache_key_from_context_version_unaware(self):
        """Version-unaware caching should clear version."""
        context = ExportContext(
            file_key="abc123",
            version="v456",
            scale=2.0,
            format="png",
        )
        
        cache_key = FigmaCacheKey.from_context(context, "node-1", version_aware=False)
        
        assert cache_key.version == ""
```

---

## 6. Logging Strategy

### 6.1 Log Levels

| Component | Level | Event |
|-----------|-------|-------|
| AdaptiveBatchController | INFO | Batch size or delay changed |
| AdaptiveBatchController | WARNING | Rate limit detected |
| AdaptiveBatchController | DEBUG | Success/failure recorded |
| FigmaImageCache | INFO | Cache hit/miss summary |
| FigmaImageCache | DEBUG | Individual cache lookups |
| FigmaService | INFO | Design fetch started/completed |
| FigmaService | WARNING | Size limit reached |
| FigmaService | ERROR | API errors |

### 6.2 Structured Log Fields

```python
# Example log entry
logger.info(
    "AdaptiveBatch: Rate limit hit! batch_size: 15 -> 7, delay: 1.00s -> 2.00s",
    extra={
        "event_type": "adaptive_batch_adjustment",
        "old_batch_size": 15,
        "new_batch_size": 7,
        "old_delay": 1.0,
        "new_delay": 2.0,
        "trigger": "rate_limit",
    }
)
```

---

## 7. Cache Strategy

### 7.1 Cache Key Design

```
Redis Key Format:
    figma_img:{hash}
    
Hash Input:
    sha256("{file_key}:{node_id}:{version}:{scale}:{format}")[:16]
    
Example:
    file_key=abc123, node_id=1-2, version=v789, scale=2.0, format=png
    -> figma_img:a1b2c3d4e5f6g7h8
    
TTL: 7 days (configurable)
```

### 7.2 Cache Flow

```
check_cache(file_key, node_ids, version)
          │
          ▼
    ┌─────────────┐
    │ Redis GET   │
    └──────┬──────┘
           │
     ┌─────┴─────┐
     │           │
    HIT         MISS
     │           │
     ▼           ▼
  Return    ┌─────────────────────┐
  object_key│ check_minio_on_miss │
            │ enabled?            │
            └──────┬──────────────┘
                   │
             ┌─────┴─────┐
             │           │
            YES         NO
             │           │
             ▼           ▼
    ┌─────────────┐  Return
    │ S3 HEAD     │  MISS
    │ request     │
    └──────┬──────┘
           │
     ┌─────┴─────┐
     │           │
   EXISTS    NOT EXISTS
     │           │
     ▼           ▼
  Back-fill   Return
  Redis       MISS
  + Return
  HIT
```

---

## 8. Resilience Strategy

### 8.1 Rate Limit Handling Layers

| Layer | Mechanism | Purpose |
|-------|-----------|---------|
| 1. Token Bucket | Pre-request throttling | Stay below 60 RPM |
| 2. Inter-batch Delay | Proactive pacing | Spread requests over time |
| 3. Adaptive Batching | Reduce batch on 429 | Reduce server load |
| 4. Retry-After | Respect server guidance | Honor rate limit headers |
| 5. Circuit Breaker | Fail fast on repeated errors | Prevent cascade |

### 8.2 Error Handling Matrix

| Error | Retry? | Batch Adjustment | User Action |
|-------|--------|------------------|-------------|
| 429 (temporary) | Yes | Halve batch, double delay | Wait |
| 429 (quota exhausted) | No | None | Fail with message |
| 401/403 | No | None | Check credentials |
| 404 | No | None | Check file_key/node_id |
| 500 | Yes | None | Retry with backoff |
| Timeout | Yes | None | Retry with backoff |
| Network error | Yes | None | Retry with backoff |

---

## 9. Verification Checklist

### 9.1 Manual Verification

- [ ] fetch_design_complete() with lazy_mode=True returns quickly
- [ ] get_node_image() fetches single image on demand
- [ ] Cache hit avoids Figma API call (check logs)
- [ ] Rate limit triggers batch size reduction (simulate with low limits)
- [ ] Large file (>max_eager_images) defers image fetching
- [ ] Size limit stops processing (use low max_total_image_size_mb)

### 9.2 Automated Verification

```bash
# Run all tests
cd /Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst
source .venv/bin/activate
pytest qm_app/services/figma_service/tests/ -v

# Run specific test files
pytest qm_app/services/figma_service/tests/test_adaptive_batch_controller.py -v
pytest qm_app/services/figma_service/tests/test_figma_image_cache.py -v
pytest qm_app/services/figma_service/tests/test_figma_service_optimized.py -v

# Run with coverage
pytest qm_app/services/figma_service/tests/ --cov=qm_app/services/figma_service --cov-report=html
```

---

## 10. Implementation Order

| Phase | Component | Priority | Dependencies |
|-------|-----------|----------|--------------|
| 1 | `FigmaAdaptiveBatchingConfig` | P0 | None |
| 2 | `FigmaThrottlingConfig` | P0 | None |
| 3 | `FigmaImageCacheConfig` | P0 | None |
| 4 | `FigmaLazyFetchingConfig` | P0 | None |
| 5 | `ExportContext` dataclass | P0 | None |
| 6 | `AdaptiveBatchController` + tests | P0 | Phase 1-2 |
| 7 | `FigmaImageCache` + tests (with N+1 fixes) | P0 | Phase 3, 5, ImageStorageService |
| 8 | Extended `FigmaDesignResult` | P0 | None |
| 9 | Refactored `FigmaService` | P0 | Phase 6-8 |
| 10 | Integration tests (incl. cache fallback) | P1 | Phase 9 |
| 11 | Update `figma_config.yaml` | P0 | Phase 1-4 |
| 12 | Debug playground (with cold start) | P1 | Phase 9 |
| 13 | Update `qm_app/services/figma_service/README.md` | P0 | Phase 1-4 |

---

## 11. Backward Compatibility

### 11.1 API Surface Changes

| Method | Change | Backward Compatible |
|--------|--------|---------------------|
| `fetch_design_complete()` | Added `lazy_mode` param | Yes (defaults to config) |
| `FigmaDesignResult` | Added lazy loading fields | Yes (optional fields) |
| `FigmaDesignResult.get_node_image()` | New method | Yes (additive) |
| `FigmaDesignResult.get_all_images()` | New method | Yes (additive) |

### 11.2 Migration Path

Existing callers of `FigmaService.fetch_design_complete()` will:
1. Continue to work without changes
2. Benefit from caching automatically
3. Get adaptive batching automatically
4. Can opt-in to lazy mode with `lazy_mode=True`

---

## 12. Debug Playground

> **Review Note (2026-01-24)**: Added `--cold-start` mode to clear Redis cache prefix
> for testing cache miss scenarios, as recommended in the code review.

```python
# File: qm_app/services/figma_service/tests/debug_playground_rate_limit_optimization.py

"""
Debug playground for testing rate limit optimization features.

Usage:
    cd /Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst
    source .venv/bin/activate
    
    # Basic test
    python -m qm_app.services.figma_service.tests.debug_playground_rate_limit_optimization
    
    # Cold start test (clears Redis cache first)
    python -m qm_app.services.figma_service.tests.debug_playground_rate_limit_optimization --cold-start
    
    # Test specific file
    FIGMA_TEST_FILE_KEY=abc123 python -m qm_app.services.figma_service.tests.debug_playground_rate_limit_optimization

Environment Variables:
    FIGMA_ACCESS_TOKEN: Figma API token (required for API tests)
    FIGMA_TEST_FILE_KEY: Figma file key to test (optional)
    
Command Line Args:
    --cold-start: Clear Redis cache keys with "figma_img" prefix before testing
    --verbose: Show detailed debug output
"""

import argparse
import asyncio
import os
import sys


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Debug playground for Figma rate limit optimization"
    )
    parser.add_argument(
        "--cold-start",
        action="store_true",
        help="Clear Redis cache keys with 'figma_img' prefix before testing",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Show detailed debug output",
    )
    return parser.parse_args()


async def clear_figma_cache(prefix: str = "figma_img") -> int:
    """
    Clear all Redis keys with the given prefix.
    
    Used for cold start testing to simulate empty cache.
    
    Args:
        prefix: Cache key prefix to clear (default: "figma_img")
    
    Returns:
        Number of keys deleted
    """
    try:
        from django.core.cache import cache as django_cache
        from django.conf import settings
        
        # Get Redis client if available
        if hasattr(django_cache, '_cache') and hasattr(django_cache._cache, 'get_client'):
            client = django_cache._cache.get_client(None)
            
            # Get key prefix from settings
            key_prefix = getattr(settings, 'CACHES', {}).get('default', {}).get('KEY_PREFIX', '')
            full_prefix = f"{key_prefix}:{prefix}:*" if key_prefix else f"{prefix}:*"
            
            # Find and delete keys
            keys = list(client.scan_iter(match=full_prefix))
            if keys:
                deleted = client.delete(*keys)
                print(f"🧹 Cleared {deleted} Redis keys matching '{full_prefix}'")
                return deleted
            else:
                print(f"🔍 No keys found matching '{full_prefix}'")
                return 0
        else:
            print("⚠️ Redis client not available, skipping cache clear")
            return 0
            
    except Exception as e:
        print(f"⚠️ Failed to clear cache: {e}")
        return 0


async def test_adaptive_controller(verbose: bool = False):
    """Test AdaptiveBatchController in isolation."""
    from qm_app.services.figma_service.adaptive_batch_controller import AdaptiveBatchController
    from qm_app.services.figma_service.models.figma_config_models import (
        FigmaAdaptiveBatchingConfig,
        FigmaThrottlingConfig,
    )
    
    print("\n" + "=" * 60)
    print("=== Adaptive Batch Controller Test ===")
    print("=" * 60)
    
    batch_config = FigmaAdaptiveBatchingConfig(
        enabled=True,
        initial_batch_size=15,
        min_batch_size=3,
        max_batch_size=25,
        decrease_factor=0.5,
        increase_factor=1.1,
        success_streak_threshold=5,
    )
    
    throttle_config = FigmaThrottlingConfig(
        enabled=True,
        initial_delay_seconds=1.0,
        max_delay_seconds=10.0,
        delay_increase_factor=2.0,
        delay_decrease_factor=0.9,
        safety_factor=1.2,
    )
    
    controller = AdaptiveBatchController(batch_config, throttle_config)
    
    print(f"\n📊 Initial State: {controller.get_stats()}")
    
    # Simulate successes
    print("\n🟢 Phase 1: Success streak (6 requests)")
    for i in range(6):
        delay = await controller.record_success()
        if verbose:
            print(f"   Success {i+1}: batch={controller.get_batch_size()}, delay={delay:.2f}s")
    print(f"   After 6 successes: batch={controller.get_batch_size()}, delay={controller.get_delay():.2f}s")
    
    # Simulate rate limit
    print("\n🔴 Phase 2: Rate limit hit")
    delay = await controller.record_failure(is_rate_limit=True)
    print(f"   After rate limit: batch={controller.get_batch_size()}, delay={delay:.2f}s")
    
    # More rate limits to see minimum
    print("\n🔴 Phase 3: Multiple rate limits (hit minimum)")
    for i in range(5):
        delay = await controller.record_failure(is_rate_limit=True)
        if verbose:
            print(f"   Rate limit {i+2}: batch={controller.get_batch_size()}, delay={delay:.2f}s")
    print(f"   After 5 more rate limits: batch={controller.get_batch_size()}, delay={delay:.2f}s")
    
    # Recovery simulation
    print("\n🟢 Phase 4: Recovery (15 successes)")
    for i in range(15):
        delay = await controller.record_success()
        if verbose:
            print(f"   Success {i+1}: batch={controller.get_batch_size()}, delay={delay:.2f}s")
    print(f"   After recovery: batch={controller.get_batch_size()}, delay={controller.get_delay():.2f}s")
    
    print(f"\n📊 Final State: {controller.get_stats()}")


async def test_cache_cold_start(verbose: bool = False):
    """Test cache behavior with cold start (empty Redis)."""
    print("\n" + "=" * 60)
    print("=== Cache Cold Start Test ===")
    print("=" * 60)
    
    try:
        from qm_app.services.figma_service.figma_image_cache import FigmaImageCache, ExportContext
        from qm_app.services.figma_service.models.figma_config_models import FigmaImageCacheConfig
        from qm_app.services.storage.image_storage_service import get_figma_image_storage
        
        config = FigmaImageCacheConfig(
            enabled=True,
            cache_key_prefix="figma_img",
            ttl_seconds=604800,
            version_aware=True,
            check_minio_on_miss=True,
        )
        
        storage = get_figma_image_storage()
        cache = FigmaImageCache(config, storage)
        
        # Test nodes
        test_node_ids = [f"test-node-{i}" for i in range(5)]
        
        print(f"\n🔍 Checking cache for {len(test_node_ids)} nodes...")
        cached, missing = await cache.check_cache(
            file_key="test-file-key",
            node_ids=test_node_ids,
            version="v1",
            scale=2.0,
            format="png",
        )
        
        print(f"   Cache hits: {len(cached)}")
        print(f"   Cache misses: {len(missing)}")
        
        if verbose:
            print(f"   Cached: {list(cached.keys())}")
            print(f"   Missing: {missing}")
        
        print("\n✅ Cache cold start test completed")
        
    except Exception as e:
        print(f"\n❌ Cache test failed: {e}")
        if verbose:
            import traceback
            traceback.print_exc()


async def test_lazy_fetching(verbose: bool = False):
    """Test lazy fetching with real Figma API (requires token)."""
    token = os.getenv("FIGMA_ACCESS_TOKEN")
    if not token:
        print("\n⚠️ Set FIGMA_ACCESS_TOKEN to test lazy fetching")
        return
    
    print("\n" + "=" * 60)
    print("=== Lazy Fetching Test ===")
    print("=" * 60)
    
    from qm_app.services.figma_service.figma_service import FigmaService
    
    service = FigmaService()
    file_key = os.getenv("FIGMA_TEST_FILE_KEY", "YOUR_FILE_KEY_HERE")
    
    try:
        print(f"\n📥 Fetching design: {file_key[:8]}... (lazy mode)")
        
        # Fetch with lazy mode
        result = await service.fetch_design_complete(file_key, lazy_mode=True)
        
        print(f"\n✓ File: {result.file_name}")
        print(f"   Total nodes: {result.total_nodes}")
        print(f"   Renderable nodes: {len(result.renderable_node_ids)}")
        print(f"   Images loaded: {len(result.images)}")
        print(f"   Lazy mode: {result.lazy_images_enabled}")
        
        # Fetch single image on demand
        if result.renderable_node_ids:
            node_id = result.renderable_node_ids[0]
            print(f"\n📷 Fetching single image for node {node_id}...")
            image = await result.get_node_image(node_id)
            if image and image.base64_data_uri:
                print(f"   ✓ Image fetched: {image.size_bytes} bytes")
            else:
                print("   ✗ Failed to fetch image")
        
        print("\n✅ Lazy fetching test completed")
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        if verbose:
            import traceback
            traceback.print_exc()
    
    await service.close()


async def main():
    args = parse_args()
    
    print("=" * 60)
    print("🔧 Figma Rate Limit Optimization - Debug Playground")
    print("=" * 60)
    
    if args.cold_start:
        print("\n🧹 Cold start mode: Clearing Redis cache...")
        await clear_figma_cache()
    
    await test_adaptive_controller(verbose=args.verbose)
    await test_cache_cold_start(verbose=args.verbose)
    await test_lazy_fetching(verbose=args.verbose)
    
    print("\n" + "=" * 60)
    print("✅ All tests completed")
    print("=" * 60)


if __name__ == "__main__":
    # Setup Django before running
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")
    
    import django
    django.setup()
    
    asyncio.run(main())
```

---

## 13. Summary

This TDD plan refactors `FigmaService` to implement:

1. **Client-Side Throttling**: Pre-request rate limiting with `TokenBucketRateLimiter`
2. **Adaptive Batching**: TCP congestion control-style batch size adjustment (AIMD algorithm)
3. **Aggressive Caching**: Cache-first with `ImageStorageService.batch_store_images()`
4. **Lazy On-Demand Fetching**: Defer image export until explicitly requested

### Key Benefits

- **Proactive**: Prevents 429 errors instead of reacting to them
- **Efficient**: Caches images to avoid redundant API calls
- **Scalable**: Adapts to API response patterns dynamically
- **User-Friendly**: Lazy fetching saves API calls for large designs

### Review-Driven Optimizations (2026-01-24)

| Issue | Before | After |
|-------|--------|-------|
| **N+1 Redis Lookups** | Sequential `GET` per node | Batch `MGET` (single round-trip) |
| **N+1 MinIO Checks** | Sequential `HEAD` per node | Parallel `asyncio.gather()` |
| **N+1 Redis Updates** | Sequential `SET` per node | Batch `MSET` (single round-trip) |
| **Method Signature Noise** | 4+ params (`file_key`, `version`, `scale`, `format`) | `ExportContext` dataclass |
| **Test Coverage Gap** | Single-step assertions | AIMD convergence simulation tests |
| **Missing Integration Test** | - | Cache fallback flow test |
| **Debug Capability** | Basic | Cold start mode (`--cold-start`) |

### Performance Characteristics

| Operation | Complexity | Notes |
|-----------|------------|-------|
| Redis batch lookup | O(1) round-trip | Single MGET for N keys |
| MinIO fallback | O(1) time | Parallel HEAD requests via asyncio.gather |
| Redis batch update | O(1) round-trip | Single MSET for N keys |
| Adaptive batching | O(1) per record | Lock overhead ~100ns uncontended |
