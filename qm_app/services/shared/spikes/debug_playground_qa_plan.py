"""
Debug Playground - QA Plan Generator

Run this script to test the QA Plan Generator workflow end-to-end.
Edit the configuration section below to customize input and model.

Usage:
    # From project root with venv activated:
    python -m qm_app.services.shared.spikes.debug_playground_qa_plan

    # Or directly:
    cd /path/to/qanalyst
    python qm_app/services/shared/spikes/debug_playground_qa_plan.py
"""

import asyncio
import os
import sys


def setup_django():
    """Initialize Django settings."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "quality_management.settings")
    import django
    django.setup()


def setup_tracing():
    """Initialize Langfuse tracing (optional)."""
    try:
        from openinference.instrumentation.openai_agents import OpenAIAgentsInstrumentor
        from langfuse import get_client

        OpenAIAgentsInstrumentor().instrument()
        langfuse = get_client()
        print("✅ Langfuse tracing enabled")
        return langfuse
    except (ImportError, AttributeError) as e:
        print(f"⚠️  Langfuse tracing not available: {e}")
        return None


# =============================================================================
# Configuration - Edit these values
# =============================================================================

# Example 1: Full input with all reference types
EXAMPLE_INPUT_FULL = (
    "Create a QA plan based on the design doc "
    "https://confluence.example.com/wiki/spaces/PROJ/pages/12345/Feature+Design "
    "and GitHub PR: microstrategy/web-dossier#4567 "
    "for JIRA issues BCIN-7044 and BCIN-6518"
)

# Example 2: Just Confluence link
EXAMPLE_INPUT_CONFLUENCE = (
    "Create a QA plan based on "
    "https://confluence.example.com/display/PROJ/Content+Group+Editor+Redesign"
)

# Example 3: Just JIRA + PR
EXAMPLE_INPUT_JIRA_PR = (
    "Create a QA plan for BCIN-7044, "
    "PR: microstrategy/web-dossier#4567"
)

# Select which example to use
USER_INPUT = EXAMPLE_INPUT_FULL
MODEL_NAME = "azure/5.1"
OUTPUT_DIR = None  # Uses default: spikes/docs/


# =============================================================================
# Main Entry Point
# =============================================================================


async def main():
    """Run the QA Plan Generator workflow."""
    setup_django()
    setup_tracing()

    # Import after Django setup
    from qm_app.services.shared.spikes.qa_plan_spike.qa_agent_qa_plan import (
        run_qa_plan_workflow,
    )

    print("\n" + "=" * 80)
    print("DEBUG PLAYGROUND - QA Plan Generator")
    print("=" * 80)
    print(f"\nInput: {USER_INPUT}")
    print(f"Model: {MODEL_NAME}")
    print(f"Output: {OUTPUT_DIR or '(default: spikes/docs/)'}")
    print()

    try:
        result = await run_qa_plan_workflow(
            user_input=USER_INPUT,
            model_name=MODEL_NAME,
            output_dir=OUTPUT_DIR,
        )

        print("\n" + "=" * 80)
        print("RESULT")
        print("=" * 80)
        print(f"📄 Initial plan:  {result.plan_filepath}")
        if result.enhanced_filepath:
            print(f"📄 Enhanced plan: {result.enhanced_filepath}")
        print(f"📝 Summary: {result.summary}")
        if result.changelog:
            print(f"\n📋 Changelog ({len(result.changelog)} entries):")
            for entry in result.changelog:
                print(f"  - {entry}")
        print("=" * 80)

    except KeyboardInterrupt:
        print("\n\n⚠️  Interrupted by user.")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Error: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    print("Starting QA Plan Generator debug playground...")
    asyncio.run(main())
