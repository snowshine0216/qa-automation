"""
Debug Playground for Azure Model Factory

Run with:
    source .venv/bin/activate
    python -m qm_app.services.shared.tests.debug_playground_azure_factory
"""

import asyncio
from qm_app.services.shared.simple_model_factory import SimpleModelFactory


async def main():
    print("=" * 60)
    print("Azure Model Factory Debug Playground")
    print("=" * 60)

    try:
        bundle_4o = SimpleModelFactory.create_model_bundle_v2(name="azure/4o")
        print(f"   Model: {bundle_4o.model.model}")
        print(f"   Temperature: {bundle_4o.temperature}")
        print(f"   Include Usage: {bundle_4o.include_usage}")
    except Exception as e:
        print(f"   ERROR: {e}")

    # Test 2: Create Azure 4.1 bundle
    print("\n2. Creating Azure 4.1 Bundle:")
    try:
        bundle_41 = SimpleModelFactory.create_model_bundle_v2(name="azure/4.1")
        print(f"   Model: {bundle_41.model.model}")
        print(f"   Temperature: {bundle_41.temperature}")
        print(f"   Include Usage: {bundle_41.include_usage}")
    except Exception as e:
        print(f"   ERROR: {e}")

    # Test 3: Create Azure 5.1 bundle
    print("\n3. Creating Azure 5.1 Bundle:")
    try:
        bundle_51 = SimpleModelFactory.create_model_bundle_v2(name="azure/5.1")
        print(f"   Model: {bundle_51.model.model}")
        print(f"   Temperature: {bundle_51.temperature}")
    except Exception as e:
        print(f"   ERROR: {e}")

    # Test 4: Default (first entry)
    print("\n4. Default Azure Bundle (no name):")
    try:
        bundle_default = SimpleModelFactory.create_model_bundle_v2()
        print(f"   Model: {bundle_default.model.model}")
    except Exception as e:
        print(f"   ERROR: {e}")

    # Test 5: Test with invalid name
    print("\n5. Test Invalid Name (should fail):")
    try:
        SimpleModelFactory.create_model_bundle_v2(name="invalid")
        print("   UNEXPECTED: Should have raised ValueError")
    except ValueError as e:
        print(f"   Expected Error: {e}")
    except Exception as e:
        print(f"   UNEXPECTED ERROR: {e}")

    # Test 6: Real API call test (optional - only if you want to test connectivity)
    print("\n6. Real API Call Test (if enabled):")
    print("   Skipping real API call test (set ENABLE_REAL_API_TEST=true to enable)")

    print("\n" + "=" * 60)
    print("Debug Playground Complete!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
