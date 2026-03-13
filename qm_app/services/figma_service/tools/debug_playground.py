"""
Debug playground for manual testing of Figma tools.

NO MOCKS - This file uses real services and APIs for manual verification.

Usage:
    1. Activate virtual environment: source .venv/bin/activate
    2. Set FIGMA_ACCESS_TOKEN environment variable
    3. Run: python -m qm_app.services.figma_service.tools.debug_playground

    Or debug in IDE by setting breakpoints and running this file.
"""

import asyncio
import os
import sys
from pathlib import Path

# Add project root to path for imports
project_root = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(project_root))


async def test_metadata_tool() -> dict:
    """
    Test metadata tool with real Figma URL.

    Returns the result for use in subsequent tests.
    """
    from qm_app.services.figma_service.tools import fetch_figma_design_metadata_tool

    # Replace with actual Figma URL for testing
    # You can also use a file key directly
    url = os.environ.get(
        "FIGMA_TEST_URL",
        "https://www.figma.com/design/YourFileKeyHere/YourFileName",
    )

    print(f"\n{'='*60}")
    print("TEST: fetch_figma_design_metadata_tool")
    print(f"{'='*60}")
    print(f"URL: {url}")

    result = await fetch_figma_design_metadata_tool(url_or_key=url)

    print(f"\nResult:")
    print(f"  Success: {result.success}")

    if result.success:
        print(f"  File Key: {result.file_key}")
        print(f"  File Name: {result.file_name}")
        print(f"  Version: {result.version}")
        print(f"  Total Nodes: {result.total_nodes}")
        print(f"  Renderable Nodes: {result.renderable_nodes}")
        print(f"  Images Pre-fetched: {result.images_fetched_count}")
        print(f"  From Cache: {result.from_cache}")
        print(f"  Fetch Duration: {result.fetch_duration_seconds:.2f}s")
        print(f"\n  First 5 Renderable Node IDs: {result.renderable_node_ids[:5]}")

        if result.nodes:
            print(f"\n  Sample Nodes (first 5):")
            for node in result.nodes[:5]:
                renderable_marker = "[R]" if node.is_renderable else ""
                print(f"    - {node.id}: {node.name} ({node.type}) {renderable_marker}")
    else:
        print(f"  Error: {result.error_message}")

    return {
        "success": result.success,
        "file_key": result.file_key if result.success else None,
        "version": result.version if result.success else None,
        "renderable_node_ids": result.renderable_node_ids if result.success else [],
    }


async def test_single_image_tool(metadata: dict) -> None:
    """
    Test single image tool with node from metadata.

    Args:
        metadata: Result from test_metadata_tool()
    """
    from qm_app.services.figma_service.tools import fetch_figma_node_image_tool

    if not metadata["success"] or not metadata["renderable_node_ids"]:
        print("\n[SKIP] test_single_image_tool - No renderable nodes available")
        return

    file_key = metadata["file_key"]
    version = metadata["version"]
    node_id = metadata["renderable_node_ids"][0]

    print(f"\n{'='*60}")
    print("TEST: fetch_figma_node_image_tool (single)")
    print(f"{'='*60}")
    print(f"File Key: {file_key}")
    print(f"Node ID: {node_id}")
    print(f"Version: {version}")

    result = await fetch_figma_node_image_tool(
        file_key=file_key,
        node_id=node_id,
        version=version,
    )

    print(f"\nResult:")
    print(f"  Success: {result.success}")
    print(f"  Node ID: {result.node_id}")
    print(f"  Node Name: {result.node_name}")
    print(f"  Format: {result.format}")
    print(f"  Scale: {result.scale}")
    print(f"  Size: {result.size_bytes} bytes ({result.size_bytes / 1024:.1f} KB)")
    print(f"  Has Base64: {result.base64_data_uri is not None}")

    if result.base64_data_uri:
        # Show truncated base64 for verification
        uri_preview = result.base64_data_uri[:80] + "..."
        print(f"  Base64 Preview: {uri_preview}")

    if not result.success:
        print(f"  Error: {result.error_message}")


async def test_batch_image_tool(metadata: dict) -> None:
    """
    Test batch image tool - recommended for multiple images.

    Args:
        metadata: Result from test_metadata_tool()
    """
    from qm_app.services.figma_service.tools import fetch_figma_node_images_tool

    if not metadata["success"]:
        print("\n[SKIP] test_batch_image_tool - Metadata fetch failed")
        return

    if len(metadata["renderable_node_ids"]) < 3:
        print("\n[SKIP] test_batch_image_tool - Need at least 3 renderable nodes")
        return

    file_key = metadata["file_key"]
    version = metadata["version"]
    # Fetch first 5 images (or fewer if not available)
    node_ids = metadata["renderable_node_ids"][:5]

    print(f"\n{'='*60}")
    print("TEST: fetch_figma_node_images_tool (batch)")
    print(f"{'='*60}")
    print(f"File Key: {file_key}")
    print(f"Node IDs: {node_ids}")
    print(f"Version: {version}")

    result = await fetch_figma_node_images_tool(
        file_key=file_key,
        node_ids=node_ids,
        version=version,
    )

    print(f"\nResult:")
    print(f"  Success: {result.success}")
    print(f"  Total Requested: {result.total_requested}")
    print(f"  Total Successful: {result.total_successful}")
    print(f"  Total Failed: {result.total_failed}")
    print(f"  Partial Failure: {result.partial_failure}")
    print(f"  Total Size: {result.total_size_bytes} bytes ({result.total_size_bytes / 1024:.1f} KB)")

    if result.error_message:
        print(f"  Error Message: {result.error_message}")

    print(f"\n  Individual Results:")
    for img in result.results:
        status = "✓" if img.success else "✗"
        size_str = f"{img.size_bytes / 1024:.1f} KB" if img.size_bytes else "N/A"
        print(f"    {status} {img.node_id}: {img.node_name} - {size_str}")
        if not img.success:
            print(f"       Error: {img.error_message}")


async def test_skip_cache(metadata: dict) -> None:
    """
    Test cache bypass with skip_cache=True.

    Args:
        metadata: Result from test_metadata_tool()
    """
    from qm_app.services.figma_service.tools import fetch_figma_design_metadata_tool

    if not metadata["success"]:
        print("\n[SKIP] test_skip_cache - Initial metadata fetch failed")
        return

    file_key = metadata["file_key"]

    print(f"\n{'='*60}")
    print("TEST: fetch_figma_design_metadata_tool (skip_cache=True)")
    print(f"{'='*60}")
    print(f"File Key: {file_key}")

    result = await fetch_figma_design_metadata_tool(
        url_or_key=file_key,
        skip_cache=True,
    )

    print(f"\nResult:")
    print(f"  Success: {result.success}")
    print(f"  From Cache: {result.from_cache}")
    print(f"  Fetch Duration: {result.fetch_duration_seconds:.2f}s")

    if not result.success:
        print(f"  Error: {result.error_message}")


async def test_error_handling() -> None:
    """
    Test error handling with invalid input.

    Verifies that tools return error results instead of raising exceptions.
    """
    from qm_app.services.figma_service.tools import (
        fetch_figma_design_metadata_tool,
        fetch_figma_node_image_tool,
    )

    print(f"\n{'='*60}")
    print("TEST: Error Handling (invalid inputs)")
    print(f"{'='*60}")

    # Test 1: Invalid URL
    print("\n1. Invalid URL:")
    result1 = await fetch_figma_design_metadata_tool(url_or_key="not-a-valid-url")
    print(f"   Success: {result1.success}")
    print(f"   Error: {result1.error_message}")

    # Test 2: Invalid node ID
    print("\n2. Invalid Node ID:")
    result2 = await fetch_figma_node_image_tool(
        file_key="nonexistent-key",
        node_id="invalid-node",
        version="1",
    )
    print(f"   Success: {result2.success}")
    print(f"   Error: {result2.error_message}")

    print("\n[OK] Error handling tests completed - no exceptions raised")


async def main() -> None:
    """
    Run all manual tests.

    Set FIGMA_TEST_URL environment variable to test with a real Figma file.
    Set FIGMA_ACCESS_TOKEN to authenticate with Figma API.
    """
    print("\n" + "=" * 60)
    print("FIGMA TOOLS - DEBUG PLAYGROUND")
    print("=" * 60)

    # Check for required environment variables
    if not os.environ.get("FIGMA_ACCESS_TOKEN"):
        print("\n[WARNING] FIGMA_ACCESS_TOKEN not set.")
        print("Set this environment variable to test with real Figma API.")
        print("Example: export FIGMA_ACCESS_TOKEN='your-token-here'")

    if not os.environ.get("FIGMA_TEST_URL"):
        print("\n[INFO] FIGMA_TEST_URL not set.")
        print("Set this environment variable to test with a specific Figma file.")
        print("Example: export FIGMA_TEST_URL='https://figma.com/file/abc123/Design'")

    # Run tests
    try:
        # Test metadata fetch
        metadata = await test_metadata_tool()

        if metadata["success"]:
            # Test single image fetch
            await test_single_image_tool(metadata)

            # Test batch image fetch
            await test_batch_image_tool(metadata)

            # Test cache bypass
            await test_skip_cache(metadata)

        # Test error handling (always runs)
        await test_error_handling()

    except Exception as e:
        print(f"\n[ERROR] Unexpected exception: {e}")
        import traceback

        traceback.print_exc()

    print("\n" + "=" * 60)
    print("DEBUG PLAYGROUND COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
