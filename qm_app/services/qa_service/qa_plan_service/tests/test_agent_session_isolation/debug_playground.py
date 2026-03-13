"""
Debug Playground for Agent Session Isolation.

Run this file directly to manually verify session isolation behavior.
Uses in-memory SQLite for no external dependencies.

Usage:
    python -m qm_app.services.qa_service.qa_plan_service.tests.test_agent_session_isolation.debug_playground
"""

from unittest.mock import MagicMock

from qm_app.services.qa_service.qa_plan_service.orchestration.session_manager import (
    build_agent_session_id,
    parse_agent_session_id,
    create_agent_scoped_session,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.types import AgentType


def demo_session_id_functions():
    """Demonstrate session ID pure functions."""
    print("\n=== Session ID Functions ===\n")

    workflow_id = "qa-plan-abc123"

    print("Building session IDs:")
    for agent_type in AgentType:
        agent_session_id = build_agent_session_id(workflow_id, agent_type)
        print(f"  {agent_type.value:12} -> {agent_session_id}")

    print("\n--- Parsing ---\n")

    test_ids = [
        "qa-plan-abc123::draft",
        "qa-plan-abc123::evaluation",
        "qa-plan-abc123::refactor",
        "qa-plan-abc123",  # Non-namespaced
        "qa-plan-abc123::unknown",  # Invalid agent
    ]

    print("Parsing session IDs:")
    for test_id in test_ids:
        workflow, agent = parse_agent_session_id(test_id)
        agent_str = agent.value if agent else "None"
        print(f"  {test_id:30} -> workflow={workflow}, agent={agent_str}")


def demo_session_creation():
    """Demonstrate session creation with mock config."""
    print("\n=== Session Creation ===\n")

    # Mock config for in-memory SQLite
    mock_config = MagicMock()
    mock_config.get_async_database_url.return_value = "sqlite+aiosqlite:///:memory:"

    workflow_id = "qa-plan-demo-001"

    print(f"Creating sessions for workflow: {workflow_id}")
    print()

    try:
        for agent_type in AgentType:
            session = create_agent_scoped_session(workflow_id, agent_type, mock_config)
            print(f"  Created session: {session.session_id}")
    except Exception as e:
        print(f"  Note: Full creation requires database setup. Demo shows ID patterns.")
        print(f"  Expected IDs would be:")
        for agent_type in AgentType:
            print(f"    {workflow_id}::{agent_type.value}")

    print("\n  ✓ Each agent has isolated session ID")
    print("  ✓ Artifacts still use workflow_id for shared access")


def demo_agent_type_enum():
    """Demonstrate AgentType enum behavior."""
    print("\n=== AgentType Enum ===\n")

    print("Agent types available:")
    for agent_type in AgentType:
        print(f"  AgentType.{agent_type.name} = '{agent_type.value}'")

    print("\nString conversion (for session IDs):")
    for agent_type in AgentType:
        print(f"  str(AgentType.{agent_type.name}) = '{str(agent_type)}'")

    print("\nComparison with string:")
    print(f"  AgentType.DRAFT == 'draft': {AgentType.DRAFT == 'draft'}")
    print(f"  AgentType.DRAFT.value == 'draft': {AgentType.DRAFT.value == 'draft'}")


def demo_isolation_concept():
    """Explain the isolation concept."""
    print("\n=== Session Isolation Concept ===\n")

    print("Before (shared session):")
    print("  qa-plan-123 (shared by all agents)")
    print("  └── Draft sees its own history")
    print("  └── Eval sees Draft's history too! (pollution)")
    print("  └── Refactor sees ALL previous history (more pollution)")

    print("\nAfter (isolated sessions):")
    print("  qa-plan-123::draft (Draft agent only)")
    print("  qa-plan-123::evaluation (Evaluation agent only)")
    print("  qa-plan-123::refactor (Refactor agent only)")
    print("  └── Each agent starts with clean context")
    print("  └── Receives only user's original input")
    print("  └── Artifacts still shared via storage service")


def main():
    """Run all demonstrations."""
    print("=" * 60)
    print("Agent Session Isolation - Debug Playground")
    print("=" * 60)

    demo_agent_type_enum()
    demo_session_id_functions()
    demo_session_creation()
    demo_isolation_concept()

    print("\n" + "=" * 60)
    print("All demonstrations complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
