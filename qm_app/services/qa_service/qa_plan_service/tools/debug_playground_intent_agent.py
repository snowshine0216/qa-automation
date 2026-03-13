#!/usr/bin/env python
"""
Debug Playground for Intent Classification Agent.

Manual real-world verification script for the Intent Agent.
Run this script with various inputs to test intent classification.

Usage:
    source .venv/bin/activate
    cd qm_app/services/qa_service/qa_plan_service/tools
    python debug_playground_intent_agent.py

    # Or with real LLM (requires OPENAI_API_KEY):
    INTENT_AGENT_REAL_LLM=1 python debug_playground_intent_agent.py
"""

import asyncio
import os
import sys
from pathlib import Path

# Add project root to path for imports
project_root = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(project_root))


async def main():
    """Run intent classification with various test inputs."""
    from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
        IntentConfig,
        URLValidationConfig,
    )
    from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import (
        classify_intent,
        _load_intent_prompt,
    )
    # Use underlying pure functions for direct testing (FunctionTool is for agent use)
    from qm_app.services.qa_service.qa_plan_service.tools.url_validation_service import (
        extract_urls_from_text_safe,
        validate_url,
    )

    # Configuration
    intent_config = IntentConfig(model="gpt-4o-mini")
    url_config = URLValidationConfig(
        whitelist=(
            "*.atlassian.net",
            "github.com",
            "figma.com",
            "*.figma.com",
        )
    )

    print("=" * 70)
    print("Intent Classification Agent - Debug Playground")
    print("=" * 70)
    print()

    # Test 1: Extract URLs Tool
    print("Test 1: extract_urls_from_text_safe (underlying function)")
    print("-" * 40)
    test_text = (
        "Check out the design at https://company.atlassian.net/wiki/spaces/QA/pages/123 "
        "and the Jira ticket https://company.atlassian.net/browse/FEAT-100"
    )
    urls = extract_urls_from_text_safe(test_text)
    print(f"Input: {test_text[:80]}...")
    print(f"Extracted URLs: {urls}")
    print()

    # Test 2: Validate URL Tool
    print("Test 2: validate_url (underlying function)")
    print("-" * 40)

    test_urls = [
        ("https://company.atlassian.net/wiki/spaces/QA/pages/123", ("*.atlassian.net",)),
        ("https://github.com/org/repo/pull/42", ("github.com",)),
        ("https://evil.com/malicious", ("*.atlassian.net",)),
    ]

    for url, whitelist in test_urls:
        result = validate_url(url, whitelist)
        print(f"URL: {url}")
        print(f"Whitelist: {whitelist}")
        print(f"Result: is_valid={result.is_valid}, type={result.material_type}")
        if not result.is_valid:
            print(f"Rejection: {result.rejection_reason}")
        print()

    # Test 3: Load Prompt Template
    print("Test 3: _load_intent_prompt")
    print("-" * 40)
    prompt = _load_intent_prompt("*.atlassian.net, github.com")
    print(f"Prompt length: {len(prompt)} chars")
    print(f"Contains CREATE_QA_PLAN: {'CREATE_QA_PLAN' in prompt}")
    print(f"Contains REJECT: {'REJECT' in prompt}")
    print(f"Contains whitelist: {'atlassian' in prompt}")
    print()

    # Test 4: Full Classification (with real LLM if enabled)
    real_llm_enabled = os.getenv("INTENT_AGENT_REAL_LLM", "1") == "1"

    if real_llm_enabled:
        print("Test 4: classify_intent (REAL LLM)")
        print("-" * 40)

        test_messages = [
            (
                "Create QA plan for search feature. "
                "Design: https://microstrategy.atlassian.net/wiki/spaces/QA/pages/123 "
                "Ticket: https://strategyagile.atlassian.net/browse/BCDA-8065"
                "PR: https://github.com/mstr-kiai/quality-tool-suite/pull/1415"
                "figma: https://www.figma.com/design/N8pc4O9Ds4ZCxQQge7wF72/F41295-Create--manage-and-receive-Threshold-based-Alerts-in-Mobile-Devices?node-id=0-1&p=f&t=nYukWTx8JQ3Wpi38-0"
            ),
            "What's the weather today?",
            "Create QA plan for feature X",  # No URLs
        ]

        for msg in test_messages:
            print(f"\nInput: {msg[:60]}...")
            try:
                result = await classify_intent(
                    user_message=msg,
                    intent_config=intent_config,
                    url_validation_config=url_config,
                )
                print(f"Intent: {result.intent_type}")
                print(f"Materials ({len(result.materials)}): {[m.type for m in result.materials]}")
                print(f"Focus areas: {result.focus_areas}")
                if result.reject_reason:
                    print(f"Reject reason: {result.reject_reason}")
            except Exception as e:
                print(f"Error: {type(e).__name__}: {e}")
            print()
    else:
        print("Test 4: classify_intent (SKIPPED - set INTENT_AGENT_REAL_LLM=1)")
        print("-" * 40)
        print("To run with real LLM:")
        print("  export OPENAI_API_KEY=your_key")
        print("  INTENT_AGENT_REAL_LLM=1 python debug_playground_intent_agent.py")
        print()

    print("=" * 70)
    print("Debug Playground Complete")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(main())
