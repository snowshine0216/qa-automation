"""
Debug playground for testing TavilyService interactively.

This uses the official tavily-python SDK via our service wrapper.

Usage:
    cd /Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst
    source .venv/bin/activate
    python -m qm_app.services.tavily_service.tests.debug_playground_tavily_service

Quick SDK Test (without our service layer):
    from tavily import TavilyClient
    client = TavilyClient(api_key="tvly-YOUR_API_KEY")
    response = client.search("Who is Leo Messi?")
    print(response)

Environment:
    Set TAVILY_API_KEY environment variable before running.
"""

import asyncio
import os
import sys

# Add project root to path for standalone execution
sys.path.insert(0, "/Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst")

# Set Django settings module
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")


async def main():
    """Run interactive tests for TavilyService."""
    print("=" * 70)
    print("Tavily Service Debug Playground")
    print("=" * 70)

    # Check for API key
    api_key = os.getenv("TAVILY_API_KEY")
    if not api_key:
        print("\n⚠ TAVILY_API_KEY environment variable not set.")
        print("  Set it with: export TAVILY_API_KEY=tvly-YOUR_API_KEY")
        print("\n  Running in mock mode (no real API calls)...")
        await run_mock_tests()
        return

    print(f"\n✓ API key found (starts with: {api_key[:10]}...)")

    # Quick SDK sanity check
    print("\n=== SDK Sanity Check ===")
    try:
        from tavily import AsyncTavilyClient

        client = AsyncTavilyClient(api_key=api_key)
        response = await client.search("Who is Leo Messi?", max_results=1)
        print(f"✓ SDK works: got {len(response.get('results', []))} results")
    except Exception as e:
        print(f"✗ SDK test failed: {e}")
        return

    # Now test our service wrapper
    print("\n=== Testing TavilyService Wrapper ===")

    # Initialize Django
    import django
    django.setup()

    from qm_app.services.tavily_service.tavily_service import TavilyService
    from qm_app.services.tavily_service.models.tavily_input_models import (
        CrawlInput,
        SearchInput,
    )

    # Reset singleton to use fresh instance
    TavilyService.reset_instance()
    service = TavilyService()

    # Test 1: Basic Search
    print("\n--- Test 1: Basic Search ---")
    try:
        result = await service.search(
            "What are the latest developments in AI?",
            max_results=5,
            include_answer=True,
        )
        print(f"✓ Search completed: {result.result_count} results")
        if result.answer:
            print(f"  Answer: {result.answer[:100]}...")
        else:
            print("  No answer generated")
        for r in result.results[:3]:
            print(f"  - {r.title[:50]}...")
    except Exception as e:
        print(f"✗ Search failed: {e}")

    # Test 2: Advanced Search with Options
    print("\n--- Test 2: Advanced Search ---")
    try:
        input_model = SearchInput(
            query="Python web frameworks comparison",
            search_depth="advanced",
            max_results=5,
            include_answer=True,
            include_images=False,
            time_range="month",
        )
        result = await service.search_with_options(input_model)
        print(f"✓ Advanced search: {result.result_count} results")
        if result.answer:
            print(f"  Answer: {result.answer[:150]}...")
    except Exception as e:
        print(f"✗ Advanced search failed: {e}")

    # Test 3: Extract
    print("\n--- Test 3: Extract ---")
    try:
        result = await service.extract(
            "https://en.wikipedia.org/wiki/Artificial_intelligence"
        )
        print(
            f"✓ Extract completed: {result.success_count} success, "
            f"{result.failure_count} failed"
        )
        if result.results:
            content_preview = result.results[0].raw_content[:200]
            print(f"  Content preview: {content_preview}...")
    except Exception as e:
        print(f"✗ Extract failed: {e}")

    # Test 4: Map (lightweight)
    print("\n--- Test 4: Map ---")
    try:
        result = await service.map(
            "https://docs.python.org/3/",
            instructions="Find tutorial pages",
        )
        print(f"✓ Map completed: {result.url_count} URLs discovered")
        for url in result.results[:5]:
            print(f"  - {url}")
    except Exception as e:
        print(f"✗ Map failed: {e}")

    # Test 5: Crawl (limited to save API credits)
    print("\n--- Test 5: Crawl (limited) ---")
    try:
        input_model = CrawlInput(
            url="https://docs.python.org/3/tutorial/",
            max_depth=1,
            max_breadth=5,
            limit=5,  # Very limited to save credits
        )
        result = await service.crawl_with_options(input_model, use_cache=True)
        print(f"✓ Crawl completed: {result.page_count} pages")
        for page in result.results[:3]:
            print(f"  - {page.title or page.url[:50]}")
    except Exception as e:
        print(f"✗ Crawl failed: {e}")

    # Test 6: Research (uses most credits, run carefully)
    print("\n--- Test 6: Research (mini model) ---")
    run_research = (
        input("Run research test? This uses API credits. (y/N): ").strip().lower()
        == "y"
    )
    if run_research:
        try:
            result = await service.research(
                "What are the key features of Python 3.12?",
                model="mini",  # Use mini to save credits
            )
            print(
                f"✓ Research completed: {result.source_count} sources, "
                f"status={result.status}"
            )
            print(f"  Content preview: {result.content[:300]}...")
        except Exception as e:
            print(f"✗ Research failed: {e}")
    else:
        print("  Skipped research test")

    await service.close()
    print("\n=== All tests completed ===")


async def run_mock_tests():
    """Run mock tests without API calls."""
    print("\n=== Running Mock Tests ===")

    # Test input models
    from qm_app.services.tavily_service.models.tavily_input_models import (
        ExtractInput,
        SearchInput,
    )

    print("\n--- Testing Input Models ---")
    search_input = SearchInput(
        query="Test query",
        search_depth="advanced",
        max_results=10,
        include_domains=["example.com"],
    )
    print(f"✓ SearchInput created: {search_input.query}")
    print(f"  Request dict keys: {list(search_input.to_request_dict().keys())}")

    extract_input = ExtractInput(
        urls=["https://example.com/1", "https://example.com/2"],
        extract_depth="basic",
    )
    print(f"✓ ExtractInput created: {len(extract_input.urls)} URLs")

    # Test response models
    from qm_app.services.tavily_service.models.tavily_response_models import (
        SearchResponse,
        SearchResult,
    )

    print("\n--- Testing Response Models ---")
    search_response = SearchResponse(
        query="Test",
        answer="Test answer",
        results=[
            SearchResult(title="Result 1", url="https://example.com/1", content="Content 1"),
            SearchResult(title="Result 2", url="https://example.com/2", content="Content 2"),
        ],
    )
    print(f"✓ SearchResponse created: {search_response.result_count} results")
    print(f"  Top URLs: {search_response.get_top_urls(2)}")

    # Test exceptions
    from qm_app.services.tavily_service.exceptions import (
        TavilyCircuitBreakerError,
        TavilyValidationError,
    )

    print("\n--- Testing Exceptions ---")
    try:
        raise TavilyValidationError("Test validation error")
    except TavilyValidationError as e:
        print(f"✓ TavilyValidationError: {e.message}")

    try:
        raise TavilyCircuitBreakerError("Test circuit breaker", request_id="req-123")
    except TavilyCircuitBreakerError as e:
        print(f"✓ TavilyCircuitBreakerError: {e.message}, request_id={e.request_id}")

    print("\n=== Mock tests completed ===")
    print("\nTo run real API tests, set TAVILY_API_KEY and run again.")


if __name__ == "__main__":
    asyncio.run(main())
