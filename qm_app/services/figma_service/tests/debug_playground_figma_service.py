"""
Debug playground for testing FigmaService interactively.

This file provides a real-world testing environment without mocks.
Use it to verify the service works with actual Figma API calls.

Usage:
    cd /Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst
    source .venv/bin/activate
    python -m qm_app.services.figma_service.tests.debug_playground_figma_service

Configuration:
    The Figma access token is automatically loaded from Django settings
    (FIGMA_ACCESS_TOKEN), which is configured via environment variables.

    FIGMA_TEST_FILE_KEY: (Optional) A Figma file key for testing
"""

import asyncio
import os
from pathlib import Path
import sys

# add project root to path
project_root = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(project_root))

# Setup Django settings before importing Django-dependent modules
import django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")
django.setup()


async def test_url_parsing():
    """Test URL parsing functionality."""
    from qm_app.services.figma_service.url_parser import parse_figma_url

    print("=== URL Parsing Test ===")
    test_urls = [
        "https://www.figma.com/file/abc123XYZ789012345678/MyDesign",
        "https://figma.com/design/xyz789ABC123456789012/NewDesign?node-id=1-234",
        "https://www.figma.com/proto/abc123XYZ789012345678/Prototype",
        "abc123XYZ789012345678",  # Raw file key
    ]

    for url in test_urls:
        try:
            result = parse_figma_url(url)
            print(
                f"✓ {url[:50]}... -> file_key={result.file_key}, "
                f"nodes={result.node_ids}, proto={result.is_prototype}"
            )
        except ValueError as e:
            print(f"✗ {url[:50]}... -> Error: {e}")


async def test_rate_limiter():
    """Test rate limiter functionality."""
    from qm_app.services.figma_service.rate_limiter import TokenBucketRateLimiter

    print("\n=== Rate Limiter Test ===")
    limiter = TokenBucketRateLimiter(tokens_per_minute=60, burst_size=5)

    print(f"Initial tokens: {limiter.available_tokens}")

    # Consume some tokens
    for i in range(5):
        wait_time = await limiter.acquire(1)
        print(f"Acquire {i + 1}: wait_time={wait_time:.3f}s, remaining={limiter.available_tokens:.1f}")

    print("✓ Rate limiter working correctly")


async def test_figma_api():
    """Test actual Figma API.

    Token is automatically loaded from Django settings (FIGMA_ACCESS_TOKEN).
    No need to manually pass the token.
    """
    from django.conf import settings
    from qm_app.services.figma_service.figma_service import FigmaService

    print("\n=== Figma API Test ===")

    # Check if token is configured in Django settings
    token = getattr(settings, "FIGMA_ACCESS_TOKEN", None)
    if not token:
        print("⚠ FIGMA_ACCESS_TOKEN not configured in Django settings")
        return

    print(f"✓ Token loaded from Django settings: {'***' + token[-4:] if len(token) > 4 else '***'}")

    # Reset singleton to ensure fresh initialization
    FigmaService._instance = None

    service = FigmaService()

    # # Use provided file key or default placeholder
    # file_key = os.getenv("FIGMA_TEST_FILE_KEY", "6NDZn3SQVcwgeh9X3mDxyO")

    # if file_key == "YOUR_FILE_KEY_HERE":
    #     print("⚠ Set FIGMA_TEST_FILE_KEY to test with a real Figma file")
    #     await service.close()
    #     return
    file_url = "https://www.figma.com/design/6NDZn3SQVcwgeh9X3mDxyO/F44481--Support-display-dashboard-TOC-content-panel-horizontally-and-pinned-in-Library-Web-Consumpti?node-id=538-591&p=f&t=t6Fsu9bhl3x8NYgB-0"

    try:
        result = await service.fetch_design_complete(
            file_url,
            lazy_mode=True,  # ELazy mode: defer image export / fetching
        )
        print(f"✓ File: {result.file_name}")
        print(f"  File Key: {result.file_key}")
        print(f"  Version: {result.version}")
        print(f"  Last Modified: {result.last_modified}")
        print(f"  Nodes: {result.total_nodes}")
        print(f"  Renderable Nodes: {result.renderable_nodes}")
        print(f"  Images: {len(result.images)}")
        print(f"  Duration: {result.fetch_duration_seconds:.2f}s")

        # Show size limit information
        print(f"  Total image size: {result.total_image_size_bytes / 1024 / 1024:.2f}MB")
        if result.max_total_image_size_reached:
            print(
                f"  ⚠️  SIZE LIMIT REACHED - "
                f"{result.images_skipped_due_to_size_limit} images skipped"
            )

        # Check if base64 data URIs were generated
        if result.images:
            print("\n  Image Details:")
            for img in result.images[:3]:  # Show first 3
                has_base64 = img.base64_data_uri is not None
                size_kb = img.size_bytes / 1024 if img.size_bytes else 0
                uri_preview = (
                    img.base64_data_uri[:50] + "..." if has_base64 else "None"
                )
                print(
                    f"    - {img.node_name}: base64={has_base64}, "
                    f"size={size_kb:.1f}KB"
                )
                if has_base64:
                    print(f"      URI Preview: {uri_preview}")

    except Exception as e:
        print(f"✗ API Error: {type(e).__name__}: {e}")

    await service.close()


async def test_config_loading():
    """Test configuration loading."""
    print("\n=== Config Loading Test ===")

    try:
        from qm_app.services.configuration_service import get_config_service
        from qm_app.services.figma_service.models.figma_config_models import (
            FigmaConfig,
            FigmaRateLimitConfig,
            FigmaRetryConfig,
            FigmaCircuitBreakerConfig,
        )

        config_service = get_config_service()

        figma_config = FigmaConfig.from_config(config_service)
        print(f"✓ FigmaConfig loaded:")
        print(f"    base_url: {figma_config.base_url}")
        print(f"    timeout: {figma_config.timeout_seconds}s")
        print(f"    max_depth: {figma_config.max_depth}")
        print(f"    image_format: {figma_config.image_format}")
        print(f"    image_scale: {figma_config.image_scale}x")
        print(f"    max_concurrent_downloads: {figma_config.max_concurrent_downloads}")
        print(f"    max_total_image_size_mb: {figma_config.max_total_image_size_mb}MB")
        print(f"    access_token: {'***' if figma_config.access_token else 'NOT SET'}")

        rate_limit = FigmaRateLimitConfig.from_config(config_service)
        print(f"✓ RateLimitConfig: {rate_limit.requests_per_minute}/min, burst={rate_limit.burst_size}")

        retry = FigmaRetryConfig.from_config(config_service)
        print(f"✓ RetryConfig: max={retry.max_attempts}, wait={retry.min_wait}-{retry.max_wait}s")

        cb = FigmaCircuitBreakerConfig.from_config(config_service)
        print(f"✓ CircuitBreakerConfig: fail_max={cb.fail_max}, reset={cb.reset_timeout}s")

    except Exception as e:
        print(f"✗ Config Error: {type(e).__name__}: {e}")


async def main():
    """Run all debug tests."""
    print("=" * 60)
    print("Figma Service Debug Playground")
    print("=" * 60)

    await test_url_parsing()
    await test_rate_limiter()
    await test_config_loading()
    await test_figma_api()

    print("\n" + "=" * 60)
    print("Debug tests completed")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
