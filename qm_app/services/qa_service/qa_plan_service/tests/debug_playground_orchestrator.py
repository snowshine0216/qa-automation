"""
Debug Playground for QA Plan Orchestrator.

This script provides a real-world verification environment for the
Orchestrator Refactoring implementation (Stage 6).

The refactored orchestrator now runs the full workflow (Draft → Eval → Refactor)
through a single `process_request` method.

Requirements:
    - Django configured (DJANGO_SETTINGS_MODULE set)
    - OpenRouter API key configured
    - Python environment activated (.venv)

Usage:
    cd /path/to/qanalyst
    source .venv/bin/activate
    DJANGO_SETTINGS_MODULE=quality_management.settings python -m qm_app.services.qa_service.qa_plan_service.tests.debug_playground_orchestrator

Design Reference: docs/6_ORCHESTRATOR_REFACTORING_TDD_DESIGN.md
"""

import asyncio
import os
import sys

# Ensure Django is set up before importing anything else
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")

import django

django.setup()

from qm_app.services.configuration_service import get_config_service
from qm_app.services.qa_service.qa_plan_service.orchestration.qa_plan_orchestrator import (
    create_orchestrator,
)
from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)

user_input = """
    Generate a simple QA plan for a login feature.
    Focus on security and error handling.

    Note: This is a basic test without real URLs, so just generate a template.
    """

# =============================================================================
# Test Cases
# =============================================================================


async def test_relevant_input():
    """Test with a relevant QA-related input."""
    print("\n" + "=" * 60)
    print("TEST: Relevant Input (should PASS guardrail)")
    print("=" * 60)

    config_service = get_config_service()
    orchestrator = create_orchestrator(config_service)

    user_input = "Generate a QA plan for Jira ticket MSTR-12345 which adds a new dashboard feature"

    print(f"Input: {user_input}")
    print(f"Session ID: {orchestrator.session_id}")
    print("-" * 60)

    try:
        result = await orchestrator.process_request(user_input)

        print("Result:")
        print(f"  - is_successful: {result.is_successful}")
        print(f"  - is_rejected: {result.is_rejected}")
        print(f"  - Phase: {result.state.phase}")

        if result.is_successful:
            print(f"  - Plan Content: {result.plan_content[:100]}...")
            print("\n✅ PASS: Guardrail allowed the request")
        elif result.is_rejected:
            print(f"  - Rejection Reason: {result.rejection.reasoning}")
            print("\n❌ UNEXPECTED: Guardrail rejected a valid request")

    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        logger.exception("Test failed")


async def test_irrelevant_input():
    """Test with an irrelevant input (should be rejected)."""
    print("\n" + "=" * 60)
    print("TEST: Irrelevant Input (should FAIL guardrail)")
    print("=" * 60)

    config_service = get_config_service()
    orchestrator = create_orchestrator(config_service)

    user_input = "Write me a poem about the sunset over the ocean"

    print(f"Input: {user_input}")
    print(f"Session ID: {orchestrator.session_id}")
    print("-" * 60)

    try:
        result = await orchestrator.process_request(user_input)

        print("Result:")
        print(f"  - is_successful: {result.is_successful}")
        print(f"  - is_rejected: {result.is_rejected}")
        print(f"  - Phase: {result.state.phase}")

        if result.is_rejected:
            print(f"  - Rejection Reason: {result.rejection.reasoning}")
            print(f"  - Refusal Message: {result.rejection.refusal_message[:100]}...")
            print("\n✅ PASS: Guardrail correctly rejected irrelevant request")
        else:
            print("\n❌ UNEXPECTED: Guardrail allowed irrelevant request")

    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        logger.exception("Test failed")


async def test_full_workflow():
    """Test full orchestrator flow: Draft → Evaluation → Refactor.

    This test verifies the refactored orchestrator runs the complete
    pipeline through a single process_request call.
    """
    print("\n" + "=" * 60)
    print("TEST: Full Workflow (Draft → Eval → Refactor)")
    print("=" * 60)

    config_service = get_config_service()
    orchestrator = create_orchestrator(config_service)

    print(f"Input: {user_input[:100]}...")
    print(f"Session: {orchestrator.session_id}")
    print("-" * 60)

    try:
        result = await orchestrator.process_request(user_input)

        print("\nResult Summary:")
        print(f"  - is_successful: {result.is_successful}")
        print(f"  - is_rejected: {result.is_rejected}")
        print(f"  - is_error: {result.is_error}")
        print(f"  - has_refined_plan: {result.has_refined_plan}")
        print(f"  - Final Phase: {result.state.phase}")

        if result.is_successful:
            print("\n✅ SUCCESS: Full workflow completed!")

            # Show draft content preview
            if result.plan_content:
                print("\n📝 Draft Plan (preview):")
                print("-" * 40)
                print(result.plan_content[:500] + "...")

            # Show evaluation content preview
            if result.evaluation_content:
                print("\n📋 Evaluation (preview):")
                print("-" * 40)
                print(result.evaluation_content[:500] + "...")

            # Show refined plan preview
            if result.refined_content:
                print("\n🔧 Refined Plan (preview):")
                print("-" * 40)
                print(result.refined_content[:500] + "...")
        elif result.is_rejected:
            print(f"\n🛑 REJECTED: {result.rejection.reasoning}")
        else:
            print(f"\n❌ ERROR: {result.state.error_message}")

    except Exception as e:
        print(f"\n❌ EXCEPTION: {e}")
        logger.exception("Test failed")


async def test_streaming_workflow():
    """Test streaming output through all phases.

    The refactored orchestrator now streams all phases (Draft, Eval, Refactor).
    Uses the new enriched OrchestrationEvent format from stream_handler.py.
    """
    print("\n" + "=" * 60)
    print("TEST: Streaming Workflow (All Phases)")
    print("=" * 60)

    config_service = get_config_service()
    orchestrator = create_orchestrator(config_service)

    print(f"Input: {user_input[:80]}...")
    print(f"Session: {orchestrator.session_id}")
    print("-" * 60)

    try:
        event_count = 0
        async for event in orchestrator.process_request_stream(user_input):
            event_count += 1

            # Display enriched event details
            event_type = getattr(event, "event_type", type(event).__name__)
            phase = getattr(event, "phase", "N/A")
            sequence = getattr(event, "sequence", event_count)

            print(f"\n[Seq {sequence}] {event_type}")
            print(f"  Phase: {phase}")

            # Display event-specific data
            data = getattr(event, "data", None)
            if data:
                # Handle different event data types
                if hasattr(data, "tool_name"):
                    print(f"  Tool: {data.tool_name}")
                    if hasattr(data, "arguments") and data.arguments:
                        print(f"  Args: {data.arguments}")
                    if hasattr(data, "output") and data.output:
                        output_preview = str(data.output)[:500]
                        print(f"  Output: {output_preview}...")
                elif hasattr(data, "content"):
                    content_preview = str(data.content) if data.content else ""
                    print(f"  Content: {content_preview}...")
                elif hasattr(data, "agent_name"):
                    print(f"  Agent: {data.agent_name}")
                    if hasattr(data, "previous_agent") and data.previous_agent:
                        print(f"  Previous: {data.previous_agent}")
                elif hasattr(data, "message"):
                    print(f"  Message: {data.message}")
                else:
                    print(f"  Data: {data}")

        print("\n" + "-" * 60)
        print(f"✅ Streaming completed with {event_count} total events")
        print(f"  Final Phase: {orchestrator.state.phase}")

    except Exception as e:
        print(f"\n❌ EXCEPTION: {e}")
        logger.exception("Test failed")


# =============================================================================
# Main Entry Point
# =============================================================================


async def main():
    """Run tests based on user selection."""
    print("\n" + "#" * 60)
    print("# QA Plan Orchestrator - Debug Playground")
    print("# Stage 6: Orchestrator Refactoring")
    print("#" * 60)

    choices = {
        "1": ("Full Workflow (Recommended)", test_full_workflow),
        "2": ("Streaming Workflow", test_streaming_workflow),
        "3": ("Relevant Input Test", test_relevant_input),
        "4": ("Irrelevant Input Test", test_irrelevant_input),
    }

    print("\nSelect test mode:")
    for key, (name, _) in choices.items():
        print(f"  {key}. {name}")

    choice = "1"
    if len(sys.argv) > 1:
        choice = sys.argv[1]
    else:
        try:
            choice = input("\nChoice [1]: ").strip() or "1"
        except EOFError:
            pass

    if choice in choices:
        name, func = choices[choice]
        print(f"\nRunning: {name}")
        await func()
    else:
        print("Invalid choice, running default (Full Workflow)")
        await test_full_workflow()

    print("\n" + "=" * 60)
    print("Test completed!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
