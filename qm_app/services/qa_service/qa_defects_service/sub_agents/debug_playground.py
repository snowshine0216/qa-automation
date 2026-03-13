"""
Debug Playground for Intent Classifier Agent

This file provides a simple entry point for manual real-world verification
of the IntentClassifierAgent and related utilities. NO MOCKS.

Usage:
    source .venv/bin/activate
    python -m qm_app.services.qa_service.qa_defects_service.sub_agents.debug_playground

Design Reference: docs/3_SUBAGENT_INTENT_DESIGN.md
"""

import asyncio
import sys
from pathlib import Path
import json

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent.parent.parent.parent))


async def test_classify_feature_analysis():
    """Test feature analysis classification with real LLM."""
    from qm_app.services.qa_service.qa_defects_service.sub_agents import (
        classify_user_intent,
    )

    print("=" * 60)
    print("TEST: Feature Analysis Intent")
    print("=" * 60)

    user_input = "Check all the defects under https://strategyagile.atlassian.net/browse/BCDA-7522"
    print(f"Input: {user_input}")
    print()

    try:
        intent = await classify_user_intent(user_input)
        print(f"Intent Type: {intent.intent_type}")
        print(f"Scenario: {intent.scenario}")
        print(f"Issue Keys: {intent.issue_keys}")
        print(f"Defect Scope: {intent.defect_scope}")
        print(f"Generated JQL: {intent.generate_jql()}")
        print(f"Focus Tags: {intent.focus_tags}")
        print(f"Focus Context: {intent.focus_context}")
        print()
        print(f"Full Intent: {intent.model_dump_json(indent=2)}")
    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()


async def test_classify_issue_analysis():
    """Test issue analysis classification with real LLM."""
    from qm_app.services.qa_service.qa_defects_service.sub_agents import (
        classify_user_intent,
    )

    print()
    print("=" * 60)
    print("TEST: Issue Analysis Intent")
    print("=" * 60)

    user_input = "Analyze the risk for BCDA-7997, BCDA-7998"
    print(f"Input: {user_input}")
    print()

    try:
        intent = await classify_user_intent(user_input)
        print(f"Intent Type: {intent.intent_type}")
        print(f"Issue Keys: {intent.issue_keys}")
        print(f"Has Single Issue: {intent.has_single_issue()}")
        print(f"Primary Issue Key: {intent.get_primary_issue_key()}")
        print()
        print(f"Full Intent: {intent.model_dump_json(indent=2)}")
    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()


async def test_classify_jql_analysis():
    """Test JQL analysis classification with real LLM."""
    from qm_app.services.qa_service.qa_defects_service.sub_agents import (
        classify_user_intent,
    )

    print()
    print("=" * 60)
    print("TEST: JQL Analysis Intent")
    print("=" * 60)

    user_input = "Analyze the issues under jql: project = BCDA AND status = Open"
    print(f"Input: {user_input}")
    print()

    try:
        intent = await classify_user_intent(user_input)
        print(f"Intent Type: {intent.intent_type}")
        print(f"Raw User JQL: {intent.raw_user_jql}")
        print(f"Generated JQL: {intent.generate_jql()}")
        print()
        print(f"Full Intent: {intent.model_dump_json(indent=2)}")
    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()


async def test_validate_jql():
    """Test JQL validation with real Jira service."""
    from qm_app.services.qa_service.qa_defects_service.utils import (
        validate_jql,
    )

    print()
    print("=" * 60)
    print("TEST: JQL Validation")
    print("=" * 60)

    test_queries = [
        "project = BCDA AND status = Open",
        "invalid jql syntax xyz",
        "project = BCDA",  # May exceed threshold
    ]

    for jql in test_queries:
        print(f"\nValidating: {jql}")
        try:
            result = await validate_jql(jql)
            print(f"  Valid: {result.valid}")
            print(f"  Success: {result.success}")
            print(f"  Result Count: {result.result_count}")
            print(f"  Exceeded Threshold: {result.exceeded_threshold}")
            if result.error_message:
                print(f"  Error: {result.error_message}")
        except Exception as e:
            print(f"  ERROR: {e}")


async def test_extract_issue_key_tool():
    """Test issue key extraction tool."""
    from qm_app.services.qa_service.qa_defects_service.tools.standard_tools import (
        extract_issue_key_from_jira_url_tool,
    )

    print()
    print("=" * 60)
    print("TEST: Extract Issue Key from URL Tool")
    print("=" * 60)

    test_urls = [
        "https://strategyagile.atlassian.net/browse/BCDA-7522",
        "https://strategyagile.atlassian.net/issues/BCDA-7997",
        "https://strategyagile.atlassian.net/browse?selectedIssue=BCDA-8000",
        "https://google.com",
    ]

    for url in test_urls:
        print(f"\nURL: {url}")
        result = await extract_issue_key_from_jira_url_tool.on_invoke_tool(
            ctx=None, input=json.dumps({"url": url})
        )
        print(f"  Issue Key: {result.issue_key}")
        print(f"  Success: {result.success}")
        if result.error_message:
            print(f"  Error: {result.error_message}")


async def test_user_intent_generate_jql():
    """Test UserIntent.generate_jql() method directly."""
    from qm_app.services.qa_service.qa_defects_service.models.qa_defects_llm_models import (
        UserIntent,
    )

    print()
    print("=" * 60)
    print("TEST: UserIntent.generate_jql()")
    print("=" * 60)

    test_cases = [
        {
            "name": "FEATURE_ANALYSIS with ALL scope",
            "intent": UserIntent(
                intent_type="FEATURE_ANALYSIS",
                issue_keys=["BCDA-7522"],
                defect_scope="ALL",
            ),
        },
        {
            "name": "FEATURE_ANALYSIS with OPEN scope",
            "intent": UserIntent(
                intent_type="FEATURE_ANALYSIS",
                issue_keys=["BCDA-7522"],
                defect_scope="OPEN",
            ),
        },
        {
            "name": "FEATURE_ANALYSIS with CLOSED scope",
            "intent": UserIntent(
                intent_type="FEATURE_ANALYSIS",
                issue_keys=["BCDA-7522"],
                defect_scope="CLOSED",
            ),
        },
        {
            "name": "JQL_ANALYSIS with raw JQL",
            "intent": UserIntent(
                intent_type="JQL_ANALYSIS",
                raw_user_jql="project = BCDA AND type = Defect",
            ),
        },
        {
            "name": "ISSUE_ANALYSIS (no JQL needed)",
            "intent": UserIntent(
                intent_type="ISSUE_ANALYSIS",
                issue_keys=["BCDA-7997"],
            ),
        },
    ]

    for test in test_cases:
        print(f"\n{test['name']}:")
        print(f"  Generated JQL: {test['intent'].generate_jql()}")


async def main():
    """Main entry point for debug playground."""
    print("=" * 60)
    print("Intent Classifier Agent - Debug Playground")
    print("=" * 60)
    print()

    # Run tests
    # await test_extract_issue_key_tool()
    # await test_user_intent_generate_jql()

    # Uncomment to run full tests with real LLM (requires API keys)
    # await test_classify_feature_analysis()
    await test_classify_issue_analysis()
    await test_classify_jql_analysis()

    # Uncomment to run JQL validation (requires Jira connection)
    await test_validate_jql()

    print()
    print("=" * 60)
    print("Debug Playground Complete")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
