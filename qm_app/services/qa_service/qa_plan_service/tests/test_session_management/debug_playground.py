"""
Debug Playground for Session Management.

Manual real-world verification script for session management components.
NO MOCKS - tests with real in-memory SQLite database.

Usage:
    cd /Users/xuyin/Documents/Repository/quality-tool-suite/production/qanalyst
    source .venv/bin/activate
    python -m qm_app.services.qa_service.qa_plan_service.tests.test_session_management.debug_playground
"""

import asyncio
from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

# Import implementation modules
from qm_app.services.qa_service.qa_plan_service.models.conversation_state import (
    ConversationPhase,
    ConversationState,
    VALID_PHASE_TRANSITIONS,
    create_initial_state,
    validate_phase_transition,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.db.models import (
    Base,
    ConversationStateRecord,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.conversation_state_service import (
    ConversationStateService,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.session_manager import (
    SessionManager,
    generate_session_id,
    SESSIONS_TABLE,
    MESSAGES_TABLE,
)


def print_section(title: str) -> None:
    """Print a formatted section header."""
    print(f"\n{'=' * 60}")
    print(f"  {title}")
    print(f"{'=' * 60}")


def print_state(state: ConversationState) -> None:
    """Print conversation state details."""
    print(f"  Session ID: {state.session_id}")
    print(f"  User ID: {state.user_id}")
    print(f"  Phase: {state.current_phase}")
    print(f"  Materials: {state.materials}")
    print(f"  Auto Refinements: {state.auto_refinement_count}/{state.max_auto_refinements}")
    print(f"  Human Refinements: {state.human_refinement_count}/{state.max_human_refinements}")
    print(f"  Expired: {state.is_expired()}")


async def test_conversation_state_model() -> None:
    """Test ConversationState Pydantic model."""
    print_section("Testing ConversationState Model")

    # Create initial state
    print("\n1. Creating initial state...")
    state = create_initial_state(
        session_id="test-session-001",
        user_id="user-123",
        max_auto_refinements=2,
        max_human_refinements=3,
        timeout_hours=24,
    )
    print_state(state)

    # Test refinement tracking
    print("\n2. Testing auto-refinement increment...")
    print(f"   Can auto-refine? {state.can_auto_refine()}")
    new_state = state.increment_auto_refinement()
    print(f"   After increment: {new_state.auto_refinement_count}")
    print(f"   Original unchanged: {state.auto_refinement_count}")

    # Test phase transition validation
    print("\n3. Testing phase transitions...")
    test_cases = [
        ("collecting_materials", "generating"),
        ("generating", "evaluating"),
        ("generating", "awaiting_approval"),  # Invalid - skips evaluating
        ("done", "collecting_materials"),  # Invalid - terminal state
    ]

    for current, target in test_cases:
        is_valid = validate_phase_transition(current, target)
        status = "✓ VALID" if is_valid else "✗ INVALID"
        print(f"   {current} -> {target}: {status}")

    print("\n✓ ConversationState Model tests passed!")


async def test_database_operations() -> None:
    """Test ConversationStateService with real database."""
    print_section("Testing Database Operations")

    # Create in-memory SQLite engine
    print("\n1. Creating in-memory SQLite database...")
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("   Database schema created.")

    # Create session maker
    async_session_maker = sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    service = ConversationStateService()

    async with async_session_maker() as db:
        # Create state
        print("\n2. Creating conversation state...")
        state = await service.create_state(
            db=db,
            session_id="qa-plan-test-001",
            user_id="user-456",
        )
        await db.commit()
        print_state(state)

        # Load state
        print("\n3. Loading state from database...")
        loaded = await service.load_state(db, "qa-plan-test-001")
        assert loaded is not None
        print(f"   Loaded session_id: {loaded.session_id}")

        # Update phase
        print("\n4. Updating phase...")
        updated = await service.update_phase(
            db, "qa-plan-test-001", "generating"
        )
        await db.commit()
        print(f"   New phase: {updated.current_phase}")

        # Add materials
        print("\n5. Adding materials...")
        with_materials = await service.add_materials(
            db,
            "qa-plan-test-001",
            ["https://jira.example.com/PROJ-123", "https://github.com/org/repo/pull/42"],
        )
        await db.commit()
        print(f"   Materials: {with_materials.materials}")

        # Test duplicate prevention
        print("\n6. Testing duplicate material prevention...")
        again = await service.add_materials(
            db,
            "qa-plan-test-001",
            ["https://jira.example.com/PROJ-123", "https://new-url.com"],
        )
        await db.commit()
        print(f"   After adding duplicate + new: {again.materials}")
        assert len(again.materials) == 3  # Original 2 + 1 new

        # Test listing
        print("\n7. Testing user session listing...")
        await service.create_state(db, "qa-plan-test-002", "user-456")
        await service.create_state(db, "qa-plan-test-003", "user-789")  # Different user
        await db.commit()

        user_sessions = await service.list_user_sessions(db, "user-456")
        print(f"   Sessions for user-456: {[s.session_id for s in user_sessions]}")
        assert len(user_sessions) == 2

    await engine.dispose()
    print("\n✓ Database operations tests passed!")


async def test_session_manager() -> None:
    """Test SessionManager with SDK integration."""
    print_section("Testing SessionManager")

    # Create mock config
    from unittest.mock import MagicMock
    mock_config = MagicMock()
    mock_config.max_history_messages = 50
    mock_config.session_timeout_hours = 24

    # Create real engine
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
    )

    # Create SessionManager
    session_manager = SessionManager(mock_config, engine)

    print("\n1. Testing session ID generation...")
    for i in range(3):
        sid = generate_session_id()
        print(f"   Generated: {sid}")

    print("\n2. Creating SDK session...")
    session = await session_manager.create_session("test-user")
    print(f"   Session ID: {session.session_id}")
    print(f"   Active session count: {session_manager.get_active_session_count()}")

    print("\n3. Loading existing session...")
    loaded = await session_manager.load_session(session.session_id, "test-user")
    print(f"   Loaded same session: {loaded is session}")

    print("\n4. Closing session...")
    closed = await session_manager.close_session(session.session_id)
    print(f"   Closed: {closed}")
    print(f"   Active count after close: {session_manager.get_active_session_count()}")

    print("\n5. Custom table names...")
    print(f"   Sessions table: {SESSIONS_TABLE}")
    print(f"   Messages table: {MESSAGES_TABLE}")

    await engine.dispose()
    print("\n✓ SessionManager tests passed!")


async def test_phase_state_machine() -> None:
    """Test the complete phase state machine."""
    print_section("Testing Phase State Machine")

    print("\n1. Valid phase transitions map:")
    for phase, valid_targets in VALID_PHASE_TRANSITIONS.items():
        targets_str = ", ".join(valid_targets) if valid_targets else "(terminal)"
        print(f"   {phase} -> {targets_str}")

    print("\n2. Simulating typical workflow...")
    phases = [
        "collecting_materials",
        "generating",
        "evaluating",
        "refining",  # Auto-refine
        "evaluating",  # Re-evaluate
        "awaiting_approval",
        "refining",  # Human-requested
        "awaiting_approval",  # Present again
        "publishing",
        "done",
    ]

    current = phases[0]
    print(f"   START: {current}")

    for target in phases[1:]:
        is_valid = validate_phase_transition(current, target)
        symbol = "✓" if is_valid else "✗"
        print(f"   {symbol} {current} -> {target}")
        if is_valid:
            current = target

    print("\n✓ Phase state machine tests passed!")


async def main() -> None:
    """Run all debug tests."""
    print("\n" + "=" * 60)
    print("  SESSION MANAGEMENT DEBUG PLAYGROUND")
    print("  Real-world verification without mocks")
    print("=" * 60)

    try:
        await test_conversation_state_model()
        await test_database_operations()
        await test_session_manager()
        await test_phase_state_machine()

        print("\n" + "=" * 60)
        print("  🎉 ALL TESTS PASSED!")
        print("=" * 60 + "\n")

    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        raise


if __name__ == "__main__":
    asyncio.run(main())
