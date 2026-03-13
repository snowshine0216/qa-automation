"""
Debug Playground for ImageStorageService

Run this file to manually test image storage functionality:
    source .venv/bin/activate
    python -m qm_app.services.storage.tests.debug_playground_image_storage

Or use debugger in IDE to step through the code.

Tests included:
    1. Direct ImageStorageService usage with public images
    2. Base64 data URI format verification
    3. Object key building (deterministic hash)
    4. Download from storage (renamed from download_image)
    5. Cache integration testing
    6. Pydantic model validation (with skip_reason)
    7. Size limit enforcement
    8. Download from source with size check
    9. Deterministic hash generation
    10. Storage-first pattern with fallback

Design Reference:
    qm_app/services/storage/docs/IMAGE_STORAGE_REFACTOR_TDD_PLAN.md
"""

from __future__ import annotations

import asyncio
import os
import sys

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))))

# Set Django settings module before any Django imports
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')

import django
django.setup()


async def test_public_image_storage():
    """Test 1: Direct ImageStorageService usage with public image."""
    print("\n" + "=" * 60)
    print("Test 1: Direct ImageStorageService usage (Public Image)")
    print("=" * 60)

    # ExtractedImage is now in storage service
    from qm_app.services.storage.models import ExtractedImage
    from qm_app.services.storage import get_confluence_image_storage

    # Create test images with public URLs
    test_images = [
        ExtractedImage(
            source_url="https://via.placeholder.com/150",
            filename="placeholder_150.png",
            alt_text="150x150 placeholder",
        ),
        ExtractedImage(
            source_url="https://via.placeholder.com/100",
            filename="placeholder_100.png",
            alt_text="100x100 placeholder",
        ),
    ]

    print(f"\nInput images: {len(test_images)}")
    for img in test_images:
        print(f"  - {img.source_url} ({img.filename})")

    # Get storage service
    storage = get_confluence_image_storage()
    print(f"\nStorage config:")
    print(f"  - Bucket: {storage.config.bucket_name}")
    print(f"  - Prefix: {storage.config.object_key_prefix}")
    print(f"  - Enabled: {storage.config.enabled}")
    print(f"  - Cache enabled: {storage.config.cache_enabled}")
    print(f"  - Cache TTL: {storage.config.cache_ttl_seconds}s")

    # Store images
    print("\nStoring images...")
    stored_images = await storage.store_images_batch(
        images=test_images,
        context_id="test-page-123"
    )

    # Display results
    print(f"\nResults: {len(stored_images)} images")
    for img in stored_images:
        print(f"\n  Source: {img.source_url}")
        print(f"  Is stored: {img.is_stored}")
        print(f"  Is skipped: {img.is_skipped}")
        print(f"  Skip reason: {img.skip_reason}")
        print(f"  Content type: {img.content_type}")
        if img.is_stored:
            print(f"  Object key: {img.object_key}")
            print(f"  MinIO URL: {img.minio_url[:80]}..." if img.minio_url else "  MinIO URL: N/A")
            print(f"  Base64 (first 60 chars): {img.base64_data_uri[:60]}..." if img.base64_data_uri else "  Base64: N/A")
            print(f"  Stored at: {img.stored_at}")
            print(f"  Expires at: {img.expires_at}")
            print(f"  Size bytes: {img.size_bytes}")
        elif img.is_skipped:
            print(f"  ⚠️ Skipped: {img.skip_reason}")
        else:
            print("  ⚠️ Storage failed - original image returned")

    return stored_images


async def test_download_from_storage(stored_images: list):
    """Test 4: Download stored images from storage (renamed from download_image)."""
    print("\n" + "=" * 60)
    print("Test 4: Download Images from Storage (download_from_storage)")
    print("=" * 60)

    from qm_app.services.storage.models import ExtractedImage
    from qm_app.services.storage import get_confluence_image_storage

    if not stored_images:
        print("\n⚠️ No stored images to download. Run test 1 first.")
        return

    # Create images that "need download" (have object_key but no base64)
    images_to_download = [
        ExtractedImage(
            source_url=img.source_url,
            filename=img.filename,
            object_key=img.object_key,
            # Simulate: we have object_key but cleared base64 (like from cache)
        )
        for img in stored_images if img.is_stored
    ]

    print(f"\nImages to download: {len(images_to_download)}")
    for img in images_to_download:
        print(f"  - {img.filename}: needs_download={img.needs_download}")

    storage = get_confluence_image_storage()

    # Download images using NEW method name
    print("\nDownloading images from storage...")
    downloaded = await storage.download_from_storage_batch(images_to_download)

    print(f"\nDownload results:")
    for img in downloaded:
        print(f"\n  Filename: {img.filename}")
        print(f"  Has base64: {img.has_base64_data}")
        if img.has_base64_data:
            print(f"  Base64 (first 60 chars): {img.base64_data_uri[:60]}...")


async def test_base64_data_uri_format():
    """Test 2: Verify base64 data URI format."""
    print("\n" + "=" * 60)
    print("Test 2: Verify base64 Data URI Format")
    print("=" * 60)

    from qm_app.services.storage.utils import generate_base64_data_uri
    import base64

    # Test PNG
    png_bytes = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR'
    png_uri = generate_base64_data_uri(png_bytes, 'image/png')
    print(f"\nPNG data URI:")
    print(f"  Prefix: {png_uri[:30]}...")
    print(f"  Valid format: {png_uri.startswith('data:image/png;base64,')}")

    # Test JPEG
    jpeg_bytes = b'\xFF\xD8\xFF\xE0\x00\x10JFIF'
    jpeg_uri = generate_base64_data_uri(jpeg_bytes, 'image/jpeg')
    print(f"\nJPEG data URI:")
    print(f"  Prefix: {jpeg_uri[:32]}...")
    print(f"  Valid format: {jpeg_uri.startswith('data:image/jpeg;base64,')}")

    # Verify round-trip
    base64_part = png_uri.split(',')[1]
    decoded = base64.b64decode(base64_part)
    print(f"\nRound-trip verification:")
    print(f"  Original bytes == Decoded bytes: {decoded == png_bytes}")


async def test_deterministic_hash():
    """Test 9: Verify deterministic hash generation."""
    print("\n" + "=" * 60)
    print("Test 9: Deterministic Hash Generation")
    print("=" * 60)

    from qm_app.services.storage import get_confluence_image_storage

    storage = get_confluence_image_storage()

    test_cases = [
        ("page-123", "image.png"),
        ("page-456", "image.png"),
        ("page-123", "other.png"),
        ("PROJ-789", "attachment.jpg"),
    ]

    print("\nHash generation tests:")
    for context_id, filename in test_cases:
        hash1 = storage._generate_deterministic_hash(context_id, filename)
        hash2 = storage._generate_deterministic_hash(context_id, filename)
        object_key = storage._generate_object_key(context_id, filename)

        print(f"\n  Input: context_id='{context_id}', filename='{filename}'")
        print(f"  Hash: {hash1}")
        print(f"  Hash is 12 chars: {len(hash1) == 12}")
        print(f"  Hash is deterministic: {hash1 == hash2}")
        print(f"  Object key: {object_key}")
        print(f"  Hash in object key: {hash1 in object_key}")

    # Verify different inputs produce different hashes
    print("\n\nUniqueness test:")
    hashes = [storage._generate_deterministic_hash(*tc) for tc in test_cases]
    unique_hashes = set(hashes)
    print(f"  Total hashes: {len(hashes)}")
    print(f"  Unique hashes: {len(unique_hashes)}")
    print(f"  All unique: {len(hashes) == len(unique_hashes)}")


async def test_object_key_building():
    """Test 3: Verify object key building with deterministic hash."""
    print("\n" + "=" * 60)
    print("Test 3: Object Key Building (with Deterministic Hash)")
    print("=" * 60)

    from qm_app.services.storage import get_confluence_image_storage

    storage = get_confluence_image_storage()

    test_cases = [
        ('page-123456', 'screenshot.png'),
        ('PROJ-789', 'attachment (1).jpg'),
        ('path/with/slashes', 'file with spaces.png'),
    ]

    print("\nObject key generation:")
    for context_id, filename in test_cases:
        key = storage._generate_object_key(context_id, filename)
        key_hash = storage._generate_deterministic_hash(context_id, filename)
        print(f"\n  Context: {context_id}")
        print(f"  Filename: {filename}")
        print(f"  Hash: {key_hash}")
        print(f"  Object key: {key}")


async def test_pydantic_model_validation():
    """Test 6: Pydantic model validation with skip_reason."""
    print("\n" + "=" * 60)
    print("Test 6: Pydantic Model Validation (with skip_reason)")
    print("=" * 60)

    from pydantic import ValidationError
    from qm_app.services.storage.models import ExtractedImage

    # Valid HTTP URL
    print("\n1. Valid HTTP URL:")
    img = ExtractedImage(source_url="https://example.com/image.png")
    print(f"   Created: {img.source_url}")

    # Valid data URI
    print("\n2. Valid data URI as source:")
    img2 = ExtractedImage(source_url="data:image/png;base64,iVBOR=")
    print(f"   Created: {img2.source_url[:50]}...")

    # Invalid URL
    print("\n3. Invalid URL (should fail):")
    try:
        ExtractedImage(source_url="not-a-valid-url")
        print("   ❌ Should have raised ValidationError")
    except ValidationError as e:
        print(f"   ✅ ValidationError raised: {str(e)[:100]}...")

    # Invalid base64 data URI
    print("\n4. Invalid base64 data URI (should fail):")
    try:
        ExtractedImage(
            source_url="https://example.com/image.png",
            base64_data_uri="not-valid"
        )
        print("   ❌ Should have raised ValidationError")
    except ValidationError as e:
        print(f"   ✅ ValidationError raised: {str(e)[:100]}...")

    # Computed properties
    print("\n5. Computed properties:")
    img3 = ExtractedImage(
        source_url="https://example.com/image.png",
        object_key="images/test.png",
    )
    print(f"   is_stored: {img3.is_stored}")
    print(f"   has_base64_data: {img3.has_base64_data}")
    print(f"   needs_download: {img3.needs_download}")
    print(f"   is_skipped: {img3.is_skipped}")

    # with_storage_info helper
    print("\n6. with_storage_info helper:")
    updated = img3.with_storage_info(
        base64_data_uri="data:image/png;base64,test=",
        stored_at="2026-01-24T10:00:00Z",
    )
    print(f"   Original has_base64_data: {img3.has_base64_data}")
    print(f"   Updated has_base64_data: {updated.has_base64_data}")
    print(f"   Original is not Updated: {img3 is not updated}")

    # skip_reason
    print("\n7. skip_reason functionality:")
    skipped = ExtractedImage(
        source_url="https://example.com/large.png",
        filename="large.png",
        skip_reason="size_exceeds_limit",
    )
    print(f"   skip_reason: {skipped.skip_reason}")
    print(f"   is_skipped: {skipped.is_skipped}")

    # with_skip_reason helper
    print("\n8. with_skip_reason helper:")
    original = ExtractedImage(source_url="https://example.com/test.png")
    skipped2 = original.with_skip_reason("network_timeout")
    print(f"   Original is_skipped: {original.is_skipped}")
    print(f"   Skipped is_skipped: {skipped2.is_skipped}")
    print(f"   Skipped skip_reason: {skipped2.skip_reason}")

    # All skip reason values
    print("\n9. All skip reason values:")
    reasons = [
        "size_exceeds_limit",
        "network_timeout",
        "source_not_found",
        "storage_download_failed",
        "unsupported_content_type",
        "download_failed",
        "store_failed",
    ]
    for reason in reasons:
        img = ExtractedImage(source_url="https://example.com/x.png", skip_reason=reason)
        print(f"   {reason}: is_skipped={img.is_skipped}")

    # Serialization round-trip
    print("\n10. Serialization round-trip:")
    data = img3.model_dump()
    restored = ExtractedImage.model_validate(data)
    print(f"   Original == Restored: {img3 == restored}")


async def test_size_limits():
    """Test 7: Size limit enforcement."""
    print("\n" + "=" * 60)
    print("Test 7: Size Limit Enforcement")
    print("=" * 60)

    from qm_app.services.storage.models import ImageStorageConfig

    config = ImageStorageConfig(
        max_image_size_bytes=5 * 1024 * 1024,  # 5MB
        max_concurrent_downloads=5,
        presigned_url_expiry_hours=0.5,
    )

    print(f"\nConfiguration:")
    print(f"  max_image_size_bytes: {config.max_image_size_bytes:,} bytes ({config.max_image_size_bytes / (1024 * 1024):.1f} MB)")
    print(f"  max_image_size_with_base64_overhead: {config.max_image_size_with_base64_overhead:,} bytes")
    print(f"  enforce_size_on_download: {config.enforce_size_on_download}")

    print(f"\nMemory calculations:")
    for batch_size in [1, 5, 10]:
        mem = config.calculate_batch_memory_usage(batch_size)
        print(f"  Batch size {batch_size}: {mem:,} bytes ({mem / (1024 * 1024):.1f} MB)")

    print(f"\nCache TTL:")
    print(f"  presigned_url_expiry_hours: {config.presigned_url_expiry_hours}")
    print(f"  cache_ttl_seconds: {config.cache_ttl_seconds}s ({config.cache_ttl_seconds / 60:.0f} min)")


async def test_download_from_source():
    """Test 8: Download from source with size check."""
    print("\n" + "=" * 60)
    print("Test 8: Download from Source (with size check)")
    print("=" * 60)

    from qm_app.services.storage import get_confluence_image_storage

    storage = get_confluence_image_storage()

    test_urls = [
        "https://via.placeholder.com/50",  # Small image
        "https://via.placeholder.com/100",  # Medium image
        "",  # Empty URL
    ]

    print("\nDownload from source tests:")
    for url in test_urls:
        print(f"\n  URL: {url or '(empty)'}")

        try:
            image_bytes, skip_reason = await storage.download_from_source(url)

            if image_bytes:
                print(f"  ✅ Downloaded: {len(image_bytes)} bytes")
            else:
                print(f"  ⚠️ Skipped: {skip_reason}")

        except Exception as e:
            print(f"  ❌ Error: {e}")


async def test_storage_first_pattern():
    """Test 10: Storage-first pattern with fallback."""
    print("\n" + "=" * 60)
    print("Test 10: Storage-First Pattern (with Fallback)")
    print("=" * 60)

    from qm_app.services.storage.models import ExtractedImage
    from qm_app.services.storage import get_confluence_image_storage

    storage = get_confluence_image_storage()

    # Create a test image
    image = ExtractedImage(
        source_url="https://via.placeholder.com/75",
        filename="storage_first_test.png",
    )

    print("\nTest scenario: Store image twice to test storage-first pattern")

    # First store - should download from source
    print("\n1. First store (should download from source):")
    result1 = await storage.store_single_image(image, "test-context-storage-first")

    if result1.is_stored:
        print(f"   ✅ Stored successfully")
        print(f"   Object key: {result1.object_key}")
        print(f"   Has base64: {result1.has_base64_data}")
    elif result1.is_skipped:
        print(f"   ⚠️ Skipped: {result1.skip_reason}")
    else:
        print(f"   ❌ Failed to store")

    # Second store - should use cache/storage first
    print("\n2. Second store (should use cache/storage):")
    result2 = await storage.store_single_image(image, "test-context-storage-first")

    if result2.is_stored:
        print(f"   ✅ Retrieved successfully")
        print(f"   Object key: {result2.object_key}")
        print(f"   Has base64: {result2.has_base64_data}")
        print(f"   (If cache HIT, this came from storage, not source)")
    elif result2.is_skipped:
        print(f"   ⚠️ Skipped: {result2.skip_reason}")
    else:
        print(f"   ❌ Failed")


async def test_confluence_integration():
    """Test 5: Full Confluence integration test."""
    print("\n" + "=" * 60)
    print("Test 5: Full Confluence Integration (if credentials available)")
    print("=" * 60)

    # Check if Confluence is configured
    from qm_app.services.configuration_service import ConfigurationService
    config_service = ConfigurationService()

    try:
        confluence_config = config_service.get_config('confluence_config')
        print(f"\nConfluence config found:")
        print(f"  Image storage enabled: {confluence_config.get('image_storage', {}).get('enabled', False) if confluence_config else 'N/A'}")
    except Exception as e:
        print(f"\n⚠️ Confluence config not available: {e}")
        print("Skipping integration test.")
        return

    print("\nNote: To test Confluence integration, set TEST_PAGE_ID in the code and uncomment the section below.")


async def main():
    """Main debug function."""
    print("=" * 60)
    print("ImageStorageService Debug Playground")
    print("(Refactored version with storage-first pattern)")
    print("=" * 60)

    # Run tests
    stored_images = await test_public_image_storage()
    await test_base64_data_uri_format()
    await test_deterministic_hash()
    await test_object_key_building()
    await test_download_from_storage(stored_images)
    await test_download_from_source()
    await test_pydantic_model_validation()
    await test_size_limits()
    await test_storage_first_pattern()
    await test_confluence_integration()

    print("\n" + "=" * 60)
    print("All tests completed!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
