"""
Debug Playground for Intent Agent

Run this script to verify the Intent Agent against real OpenAI API.
Usage:
    python qm_app/services/qa_service/qa_plan_service/agents/debug_playground_intent_agent.py
"""

import asyncio
import sys

from pathlib import Path

# Add project root to sys.path
project_root = Path(__file__).resolve().parents[5]
if str(project_root) not in sys.path:
    # print(f"Adding {project_root} to sys.path")
    sys.path.append(str(project_root))

from qm_app.services.configuration_service import get_config_service
from qm_app.services.qa_service.qa_plan_service.config import QAPlanServiceConfig
from qm_app.services.qa_service.qa_plan_service.agents.intent_agent import classify_intent


async def main():
    print("=" * 80)
    print("Intent Agent Debug Playground")
    print("=" * 80)

    # 1. Load Configuration
    print("\n1. Loading Configuration...")
    try:
        config_service = get_config_service()
        full_config = QAPlanServiceConfig.from_config(config_service)
        intent_config = full_config.intent
        url_config = full_config.url_validation
        print("✅ Configuration loaded.")
        print(f"   Model: {intent_config.model}")
        print(f"   Whitelist: {url_config.whitelist}")
    except Exception as e:
        print(f"❌ Failed to load configuration: {e}")
        import traceback
        traceback.print_exc()
        return

    # 2. Define Test Cases
    test_cases = [
        {
            "name": "General Question (No URLs)",
            "message": "Hi, I want you to create a QA plan for the new payment gateway. We need to focus on security and performance.",
        },
        {
            "name": "Specific URLs",
            "message": "Please Create a QA plan based on this design: https://www.figma.com/file/LKQ4FJ4bTnCSjedbRpk931/Sample-Design and this Jira ticket https://strategyagile.atlassian.net/browse/QA-123",
        },
        {
            "name": "Off-topic/Rejection",
            "message": "Write me a poem about butterflies.",
        },
        {
            "name": "Invalid Domain",
            "message": "Check this spec: https://evil.com/malware",
        }
    ]

    # 3. Running Tests
    print("\n2. Running Intent Classification Tests...")

    for case in test_cases:
        print(f"\n--- Test Case: {case['name']} ---")
        print(f"Message: {case['message']}")

        try:
            result = await classify_intent(
                user_message=case['message'],
                intent_config=intent_config,
                url_validation_config=url_config
            )

            print("✅ Result:")
            print(f"   Intent Type: {result.intent_type}")
            print(f"   Special Instructions: {result.special_instructions}")
            print(f"   Focus Areas: {result.focus_areas}")
            print(f"   Reject Reason: {result.reject_reason}")
            print(f"   Materials Found: {len(result.materials)}")
            for m in result.materials:
                print(f"     - Type: {m.type}, URL: {m.url}")
                if m.metadata:
                    print(f"       Metadata: {m.metadata}")

        except Exception as e:
            print(f"❌ Failed: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
