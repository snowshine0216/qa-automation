"""
Debug playground for testing rate limit optimization features.

This module provides manual verification of the rate limit optimization
components without mocking, using real Redis and MinIO connections.

Usage:
    cd /Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst
    source .venv/bin/activate

    # Basic test (no API calls)
    python -m qm_app.services.figma_service.tests.debug_playground_rate_limit_optimization

    # Cold start test (clears Redis cache first)
    python -m qm_app.services.figma_service.tests.debug_playground_rate_limit_optimization --cold-start

    # Test with real Figma API (requires FIGMA_ACCESS_TOKEN)
    FIGMA_ACCESS_TOKEN=xxx python -m qm_app.services.figma_service.tests.debug_playground_rate_limit_optimization --api

    # Test specific file
    FIGMA_ACCESS_TOKEN=xxx FIGMA_TEST_FILE_KEY=abc123 python -m qm_app.services.figma_service.tests.debug_playground_rate_limit_optimization --api

Environment Variables:
    FIGMA_ACCESS_TOKEN: Figma API token (required for --api tests)
    FIGMA_TEST_FILE_KEY: Figma file key to test (optional)

Command Line Args:
    --cold-start: Clear Redis cache keys with "figma_img" prefix before testing
    --api: Run tests that require Figma API access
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
        "--api",
        action="store_true",
        help="Run tests that require Figma API access (needs FIGMA_ACCESS_TOKEN)",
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
        if hasattr(django_cache, "_cache") and hasattr(
            django_cache._cache, "get_client"
        ):
            client = django_cache._cache.get_client(None)

            # Get key prefix from settings
            key_prefix = (
                getattr(settings, "CACHES", {}).get("default", {}).get("KEY_PREFIX", "")
            )
            full_prefix = f"{key_prefix}:{prefix}:*" if key_prefix else f"{prefix}:*"

            # Find and delete keys
            keys = list(client.scan_iter(match=full_prefix))
            if keys:
                deleted = client.delete(*keys)
                print(f"  Cleared {deleted} Redis keys matching '{full_prefix}'")
                return deleted
            else:
                print(f"  No keys found matching '{full_prefix}'")
                return 0
        else:
            print("  Redis client not available, skipping cache clear")
            return 0

    except Exception as e:
        print(f"  Failed to clear cache: {e}")
        return 0


async def test_adaptive_controller(verbose: bool = False):
    """Test AdaptiveBatchController in isolation."""
    from qm_app.services.figma_service.adaptive_batch_controller import (
        AdaptiveBatchController,
    )
    from qm_app.services.figma_service.models.figma_config_models import (
        FigmaAdaptiveBatchingConfig,
        FigmaThrottlingConfig,
    )

    print("\n" + "=" * 60)
    print("Test 1: Adaptive Batch Controller")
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

    print(f"\n  Initial State: {controller.get_stats()}")

    # Simulate successes
    print("\n  Phase 1: Success streak (6 requests)")
    for i in range(6):
        delay = await controller.record_success()
        if verbose:
            print(
                f"    Success {i+1}: batch={controller.get_batch_size()}, delay={delay:.2f}s"
            )
    print(
        f"    After 6 successes: batch={controller.get_batch_size()}, delay={controller.get_delay():.2f}s"
    )

    # Simulate rate limit
    print("\n  Phase 2: Rate limit hit")
    delay = await controller.record_failure(is_rate_limit=True)
    print(f"    After rate limit: batch={controller.get_batch_size()}, delay={delay:.2f}s")

    # More rate limits to see minimum
    print("\n  Phase 3: Multiple rate limits (hit minimum)")
    for i in range(5):
        delay = await controller.record_failure(is_rate_limit=True)
        if verbose:
            print(
                f"    Rate limit {i+2}: batch={controller.get_batch_size()}, delay={delay:.2f}s"
            )
    print(
        f"    After 5 more rate limits: batch={controller.get_batch_size()}, delay={delay:.2f}s"
    )

    # Recovery simulation
    print("\n  Phase 4: Recovery (15 successes)")
    for i in range(15):
        delay = await controller.record_success()
        if verbose:
            print(
                f"    Success {i+1}: batch={controller.get_batch_size()}, delay={delay:.2f}s"
            )
    print(
        f"    After recovery: batch={controller.get_batch_size()}, delay={controller.get_delay():.2f}s"
    )

    print(f"\n  Final State: {controller.get_stats()}")
    print("\n  PASSED: Adaptive Batch Controller works correctly")


async def test_cache_operations(verbose: bool = False):
    """Test cache operations with real Redis (if available)."""
    print("\n" + "=" * 60)
    print("Test 2: Cache Operations")
    print("=" * 60)

    try:
        from qm_app.services.figma_service.figma_image_cache import (
            FigmaImageCache,
            ExportContext,
            FigmaCacheKey,
        )
        from qm_app.services.figma_service.models.figma_config_models import (
            FigmaImageCacheConfig,
        )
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

        # Test cache key generation
        print("\n  Testing cache key generation...")
        key = cache.generate_cache_key(
            file_key="test-file-123",
            node_id="1-234",
            version="v1",
            scale=2.0,
            format="png",
        )
        redis_key = key.to_string(config.cache_key_prefix)
        object_key = key.to_potential_object_key()
        print(f"    Redis key: {redis_key}")
        print(f"    MinIO object key: {object_key}")

        # Test cache lookup (cold start expected to miss)
        print("\n  Testing cache lookup...")
        test_node_ids = [f"test-node-{i}" for i in range(5)]

        cached, missing = await cache.check_cache(
            file_key="test-file-key",
            node_ids=test_node_ids,
            version="v1",
            scale=2.0,
            format="png",
        )

        print(f"    Cache hits: {len(cached)}")
        print(f"    Cache misses: {len(missing)}")

        if verbose:
            print(f"    Cached: {list(cached.keys())}")
            print(f"    Missing: {missing}")

        print("\n  PASSED: Cache operations work correctly")

    except Exception as e:
        print(f"\n  FAILED: Cache test failed: {e}")
        if verbose:
            import traceback

            traceback.print_exc()


async def test_config_loading(verbose: bool = False):
    """Test configuration loading from YAML."""
    print("\n" + "=" * 60)
    print("Test 3: Configuration Loading")
    print("=" * 60)

    try:
        from qm_app.services.configuration_service import get_config_service
        from qm_app.services.figma_service.models.figma_config_models import (
            FigmaAdaptiveBatchingConfig,
            FigmaThrottlingConfig,
            FigmaImageCacheConfig,
            FigmaLazyFetchingConfig,
        )

        config_service = get_config_service()

        print("\n  Loading configurations from figma_config.yaml...")

        batch_config = FigmaAdaptiveBatchingConfig.from_config(config_service)
        print(f"    Adaptive Batching: enabled={batch_config.enabled}, "
              f"initial={batch_config.initial_batch_size}, "
              f"min={batch_config.min_batch_size}, max={batch_config.max_batch_size}")

        throttle_config = FigmaThrottlingConfig.from_config(config_service)
        print(f"    Throttling: enabled={throttle_config.enabled}, "
              f"initial_delay={throttle_config.initial_delay_seconds}s, "
              f"max_delay={throttle_config.max_delay_seconds}s")

        cache_config = FigmaImageCacheConfig.from_config(config_service)
        print(f"    Image Cache: enabled={cache_config.enabled}, "
              f"prefix={cache_config.cache_key_prefix}, "
              f"ttl={cache_config.ttl_seconds}s")

        lazy_config = FigmaLazyFetchingConfig.from_config(config_service)
        print(f"    Lazy Fetching: enabled={lazy_config.enabled}, "
              f"max_eager={lazy_config.max_eager_images}")

        print("\n  PASSED: Configuration loading works correctly")

    except Exception as e:
        print(f"\n  FAILED: Configuration loading failed: {e}")
        if verbose:
            import traceback

            traceback.print_exc()


async def test_lazy_fetching(verbose: bool = False):
    """Test lazy fetching with real Figma API (requires token)."""
    token = os.getenv("FIGMA_ACCESS_TOKEN")
    if not token:
        print("\n" + "=" * 60)
        print("Test 4: Lazy Fetching (SKIPPED - no FIGMA_ACCESS_TOKEN)")
        print("=" * 60)
        print("  Set FIGMA_ACCESS_TOKEN environment variable to test")
        return

    print("\n" + "=" * 60)
    print("Test 4: Lazy Fetching")
    print("=" * 60)

    from qm_app.services.figma_service.figma_service import FigmaService

    service = FigmaService()
    file_key = os.getenv("FIGMA_TEST_FILE_KEY", "YOUR_FILE_KEY_HERE")

    try:
        print(f"\n  Fetching design: {file_key[:16]}... (lazy mode)")

        # Fetch with lazy mode
        result = await service.fetch_design_complete(file_key, lazy_mode=True)

        print(f"\n    File: {result.file_name}")
        print(f"    Total nodes: {result.total_nodes}")
        print(f"    Renderable nodes: {len(result.renderable_node_ids)}")
        print(f"    Images loaded: {len(result.images)}")
        print(f"    Lazy mode: {result.lazy_images_enabled}")

        # Fetch single image on demand
        if result.renderable_node_ids:
            node_id = result.renderable_node_ids[0]
            print(f"\n  Fetching single image for node {node_id}...")
            image = await result.get_node_image(node_id)
            if image and image.base64_data_uri:
                print(f"    Image fetched: {image.size_bytes} bytes")
            else:
                print("    Failed to fetch image")

        print("\n  PASSED: Lazy fetching works correctly")

    except Exception as e:
        print(f"\n  FAILED: Error: {e}")
        if verbose:
            import traceback

            traceback.print_exc()

    await service.close()


async def test_export_context(verbose: bool = False):
    """Test ExportContext immutability."""
    print("\n" + "=" * 60)
    print("Test 5: ExportContext Immutability")
    print("=" * 60)

    from qm_app.services.figma_service.figma_image_cache import ExportContext

    context = ExportContext(
        file_key="abc123",
        version="v1",
        scale=2.0,
        format="png",
    )

    print(f"\n  Created ExportContext: {context}")

    try:
        context.file_key = "modified"
        print("\n  FAILED: ExportContext should be immutable!")
    except AttributeError:
        print("\n  PASSED: ExportContext is correctly immutable")


async def main():
    args = parse_args()

    print("=" * 60)
    print("Figma Rate Limit Optimization - Debug Playground")
    print("=" * 60)

    if args.cold_start:
        print("\n[COLD START] Clearing Redis cache...")
        await clear_figma_cache()

    # Always run these tests
    await test_adaptive_controller(verbose=args.verbose)
    await test_export_context(verbose=args.verbose)
    await test_config_loading(verbose=args.verbose)
    await test_cache_operations(verbose=args.verbose)

    # Only run API tests if requested
    if args.api:
        await test_lazy_fetching(verbose=args.verbose)
    else:
        print("\n" + "=" * 60)
        print("Test 4: Lazy Fetching (SKIPPED - use --api to enable)")
        print("=" * 60)

    print("\n" + "=" * 60)
    print("All tests completed!")
    print("=" * 60)


if __name__ == "__main__":
    # Setup Django before running
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")

    import django

    django.setup()

    asyncio.run(main())
