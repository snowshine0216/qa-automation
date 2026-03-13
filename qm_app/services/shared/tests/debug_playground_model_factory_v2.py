"""
Debug playground for model factory v2.
Makes real API calls to test different providers.

Usage:
    source .venv/bin/activate
    python -m qm_app.services.shared.tests.debug_playground_model_factory_v2

Note: This playground makes real API calls that may incur costs.
Ensure you have valid credentials configured for testing.
"""

import asyncio
from qm_app.services.shared.simple_model_factory import SimpleModelFactory
from agents import Agent, ModelSettings, Runner


async def test_azure_model():
    """Test Azure OpenAI model."""
    print("\n" + "=" * 60)
    print("Testing Azure OpenAI Model")
    print("=" * 60)

    try:
        # Create bundle
        bundle = SimpleModelFactory.create_model_bundle_v2(name="azure/4o")
        print(f"✓ Created model bundle: {bundle.model.model}")
        print(f"  Temperature: {bundle.temperature}")
        print(f"  Include usage: {bundle.include_usage}")

        # Create agent
        agent = Agent(
            name="AzureAgent",
            instructions="You are a helpful AI assistant.",
            model=bundle.model,
            model_settings=ModelSettings(temperature=bundle.temperature),
        )

        # Run agent
        print("\n  Sending request: 'What is the capital of France?'")
        result = await Runner.run(agent, "What is the capital of France?")
        print(f"  Response: {result.final_output[:100]}...")
        print("✓ Azure test passed\n")
    except Exception as e:
        print(f"✗ Azure test failed: {e}\n")


async def test_openrouter_model():
    """Test OpenRouter model."""
    print("\n" + "=" * 60)
    print("Testing OpenRouter Model")
    print("=" * 60)

    try:
        bundle = SimpleModelFactory.create_model_bundle_v2(name="openrouter/claude-sonnet-4.5")
        print(f"✓ Created model bundle: {bundle.model.model}")

        agent = Agent(
            name="OpenRouterAgent",
            instructions="You are a helpful AI assistant.",
            model=bundle.model,
            model_settings=ModelSettings(temperature=bundle.temperature),
        )

        print("\n  Sending request: 'Count from 1 to 5.'")
        result = await Runner.run(agent, "Count from 1 to 5.")
        print(f"  Response: {result.final_output}")
        print("✓ OpenRouter test passed\n")
    except Exception as e:
        print(f"✗ OpenRouter test failed: {e}\n")


async def test_gemini_model():
    """Test Gemini model."""
    print("\n" + "=" * 60)
    print("Testing Gemini Model (Vertex AI)")
    print("=" * 60)

    try:
        bundle = SimpleModelFactory.create_model_bundle_v2(name="vertex_ai/gemini-2.5-pro")
        print(f"✓ Created model bundle: {bundle.model.model}")

        agent = Agent(
            name="GeminiAgent",
            instructions="You are a helpful AI assistant.",
            model=bundle.model,
            model_settings=ModelSettings(temperature=bundle.temperature),
        )

        print("\n  Sending request: 'Explain quantum computing in one sentence.'")
        result = await Runner.run(agent, "Explain quantum computing in one sentence.")
        print(f"  Response: {result.final_output}")
        print("✓  Gemini test passed\n")
    except ValueError as e:
        if "not resolved" in str(e):
            print(f"⚠ Gemini test skipped: Vertex AI credentials not configured\n")
            print(f"  To enable: Set VERTEX_AI_PROJECT_ID and VERTEX_AI_SERVICE_ACCOUNT_JSON_PATH in .env\n")
        else:
            print(f"✗ Gemini test failed: {e}\n")
    except Exception as e:
        print(f"✗ Gemini test failed: {e}\n")


# def test_gemini_flash_model():
#     """Test Gemini Flash model (fast experimental)."""
#     print("\n" + "=" * 60)
#     print("Testing Gemini 2.0 Flash Experimental")
#     print("=" * 60)

#     try:
#         bundle = SimpleModelFactory.create_model_bundle_v2(name="vertex_ai/gemini-2.0-flash-exp")
#         print(f"✓ Created model bundle: {bundle.model.model}")

#         agent = Agent(
#             name="GeminiFlashAgent",
#             instructions="You are a helpful AI assistant.",
#             model=bundle.model,
#             model_settings=ModelSettings(temperature=bundle.temperature),
#         )

#         print("\n  Sending request: 'List 3 programming languages.'")
#         result = agent.run("List 3 programming languages.")
#         print(f"  Response: {result.output}")
#         print("✓ Gemini Flash test passed\n")
#     except ValueError as e:
#         if "not resolved" in str(e):
#             print(f"⚠ Gemini Flash test skipped: Vertex AI credentials not configured\n")
#         else:
#             print(f"✗ Gemini Flash test failed: {e}\n")
#     except Exception as e:
#         print(f"✗ Gemini Flash test failed: {e}\n")


def test_list_models():
    """Test listing available models."""
    print("\n" + "=" * 60)
    print("Available Model Configurations")
    print("=" * 60)

    try:
        names = SimpleModelFactory.list_model_names()
        print(f"✓ Found {len(names)} model configurations:\n")

        # Group by provider
        providers = {}
        for name in names:
            provider = name.split("/")[0] if "/" in name else "unknown"
            if provider not in providers:
                providers[provider] = []
            providers[provider].append(name)

        for provider, models in sorted(providers.items()):
            print(f"  [{provider.upper()}]")
            for model in sorted(models):
                print(f"    - {model}")
            print()

        print("✓ List models test passed\n")
    except Exception as e:
        print(f"✗ List models test failed: {e}\n")


def test_caching_performance():
    """Test that caching improves performance."""
    print("\n" + "=" * 60)
    print("Testing Profile Caching Performance")
    print("=" * 60)

    import time

    try:
        # Reset cache
        SimpleModelFactory.reset_cache()

        # First call (cold cache)
        start = time.time()
        bundle1 = SimpleModelFactory.create_model_bundle_v2(name="azure/4o")
        time1 = time.time() - start

        # Second call (warm cache)
        start = time.time()
        bundle2 = SimpleModelFactory.create_model_bundle_v2(name="azure/4o")
        time2 = time.time() - start

        print(f"  First call (cold cache):  {time1 * 1000:.2f}ms")
        print(f"  Second call (warm cache): {time2 * 1000:.2f}ms")
        print(f"  Speedup: {time1 / time2:.1f}x faster\n")

        # Cache should make second call significantly faster
        if time2 < time1:
            print("✓ Caching performance test passed\n")
        else:
            print("⚠ Caching may not be working optimally\n")
    except Exception as e:
        print(f"✗ Caching test failed: {e}\n")


async def main():
    """Main async function to run all tests."""
    print("\n" + "=" * 60)
    print(" LiteLLM Multi-Provider Integration Test")
    print("=" * 60)
    print("\nThis playground makes real API calls to test model integrations.")
    print("Ensure you have valid credentials configured in .env\n")

    # test_list_models()
    # test_caching_performance()
    await test_azure_model()
    # await test_openrouter_model()
    await test_gemini_model()
    # test_gemini_flash_model()

    print("\n" + "=" * 60)
    print(" Test Summary")
    print("=" * 60)
    print("Review the results above to verify each provider works correctly.")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    asyncio.run(main())
