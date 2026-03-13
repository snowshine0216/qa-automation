# Code Review Results: Figma Rate Limit Optimization

> **Date**: 2026-01-24
> **Reviewer**: AI Orchestrator
> **Target**: `qm_app/services/figma_service/docs/FIGMA_RATE_LIMIT_OPTIMIZATION_TDD_PLAN.md`

## 1. Refactor Summary

The proposed design introduces a robust, modular architecture to handle rate limits proactively.

*   **Logic Extraction**: The complex rate-limiting logic is successfully encapsulated in `AdaptiveBatchController`, adhering to Single Responsibility Principle.
*   **Separation of Concerns**: `FigmaImageCache` isolates caching logic from the main service, keeping `FigmaService` focused on business logic.
*   **Design Patterns**: The use of the **AIMD (Additive Increase, Multiplicative Decrease)** algorithm for batch sizing is a sophisticated and appropriate choice for this problem space.
*   **DRY Compliance**: effectively reuses `ImageStorageService` and `cache_utils` to avoid reinventing storage and basic caching mechanisms.

**Verdict**: The architectural foundation is solid and maintainable.

## 2. Risk Report

### CRITICAL: N+1 Performance Issues in Caching
The `FigmaImageCache` implementation contains significant performance bottlenecks due to sequential I/O operations inside loops.

*   **Sequential Redis Lookups**:
    *   *Location*: `FigmaImageCache.check_cache` (lines 689-716).
    *   *Issue*: The code iterates through `node_ids` and calls `safe_cache_get` sequentially. For 100 nodes, this means 100 separate round-trips to Redis.
    *   *Impact*: Significant latency added to the "fast path".
    *   *Fix*: Use Redis `MGET` (multi-get) to fetch all keys in a single round-trip.

*   **Sequential MinIO Existence Checks**:
    *   *Location*: `FigmaImageCache.check_cache` (lines 701-711).
    *   *Issue*: On Redis miss, the code performs a `file_exists` check (HTTP HEAD) for each node sequentially.
    *   *Impact*: If the cache is cold (Redis empty), this will be extremely slow (e.g., 50ms * 20 images = 1s delay just for checking).
    *   *Fix*: Parallelize these checks using `asyncio.gather()` or, ideally, implement a `batch_file_exists` method in `ImageStorageService`.

*   **Sequential Redis Updates**:
    *   *Location*: `FigmaImageCache.store_images` (lines 774-782).
    *   *Issue*: Updates Redis one key at a time after storage.
    *   *Fix*: Use Redis `MSET` or pipeline the updates.

### MODERATE: Async Locking Necessity
*   *Location*: `AdaptiveBatchController` (lines 424, 470).
*   *Observation*: The use of `asyncio.Lock` might be unnecessary if the `record_success`/`record_failure` methods do not contain `await` points within the critical section. In Python's single-threaded `asyncio` loop, atomic operations on the CPU do not race unless control is yielded.
*   *Recommendation*: Double-check if `await` is needed inside the lock. If not, the lock can be removed to reduce overhead, though keeping it for "thread-safety correctness" intent is acceptable.

## 3. Test Verification

The TDD plan correctly identifies the necessary test suites.

*   **Coverage Assessment**:
    *   ✅ **Happy Path**: Confirmed tests for successful batch resizing and cache hits.
    *   ✅ **Negative Path**: Confirmed tests for 429 errors triggering batch reduction.
    *   ⚠️ **Simulation Tests**: `headers` in `test_adaptive_batch_controller.py` should include a "simulation" test case that runs a sequence of success/failures to verify the algorithm converges as expected over time, not just single transformations.
    *   ⚠️ **Cache Fallback Flow**: Verify exact sequence: `Redis Miss` -> `MinIO Hit` -> `Redis Set`. This specific "self-healing" cache flow needs an integration test.

## 4. Debug Guide

*   **Sanbbox File**: `qm_app/services/figma_service/tests/debug_playground_figma_service.py`
    *   Ensure this playground allows manual triggering of the `AdaptiveBatchController` with mock 429 headers to visually inspect the "back-off" behavior.
    *   Add a mode to clear the Redis cache key prefix `figma_img` to force "cold start" testing scenarios.

## 5. Implementation Recommendations (Context7 & Optimization)

1.  **Redis Optimization**:
    ```python
    # Recommended approach for check_cache
    keys = [self.generate_cache_key(...).to_string(...) for node in node_ids]
    # Assuming cache_utils supports mget or we access client directly
    values = await redis_client.mget(keys)
    ```

2.  **Parallel MinIO Checks**:
    ```python
    # Recommended approach for MinIO fallback
    tasks = [self.storage.storage_service.file_exists(k) for k in potential_keys]
    results = await asyncio.gather(*tasks)
    ```

3.  **Dataclass Optimization**:
    *   Consider grouping `file_key`, `version`, `scale`, `format` into an `ExportContext` object to reduce method signature noise in `FigmaImageCache`.
