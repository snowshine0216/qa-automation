
import asyncio
from dataclasses import dataclass
from typing import AsyncIterator, Any

# Mocking the agents SDK classes for test


@dataclass
class MockItem:
    type: str
    name: str = "test_tool"
    call_id: str = "call_123"
    arguments: str = '{"arg": "val"}'
    output: str = "tool output"
    content: str = "message content"


@dataclass
class MockEvent:
    type: str
    item: Any = None
    new_agent: Any = None
    old_agent: Any = None


@dataclass
class MockAgent:
    name: str


# Import our code
from qm_app.services.qa_service.qa_plan_service.orchestration.stream_handler import (
    process_stream_events,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.stream_types import (
    StreamEventFilter,
    StreamEventType,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.types import (
    OrchestratorPhase,
)


async def mock_event_stream() -> AsyncIterator[Any]:
    """Yields a sequence of mock events similar to SDK output."""
    yield MockEvent(type="raw_response_event")  # Should be filtered by default

    yield MockEvent(
        type="agent_updated_stream_event",
        new_agent=MockAgent(name="DraftAgent"),
        old_agent=MockAgent(name="Router"),
    )

    yield MockEvent(
        type="run_item_stream_event",
        item=MockItem(type="tool_call_item", name="search_web", arguments='{"query": "test"}')
    )

    yield MockEvent(
        type="run_item_stream_event",
        item=MockItem(type="tool_call_output_item", name="search_web", output="Found results")
    )

    yield MockEvent(
        type="run_item_stream_event",
        item=MockItem(type="message_output_item", content="Here is the plan.")
    )


async def main():
    print("--- Testing Streaming Handler ---")

    session_id = "test-session-1"
    sequence = 0
    phase = OrchestratorPhase.DRAFT

    print(f"\nProcessing stream for phase: {phase.name}")

    async for event in process_stream_events(
        stream=mock_event_stream(),
        phase=phase,
        session_id=session_id,
        event_filter=StreamEventFilter.default(),  # Default includes everything except raw
        sequence_start=sequence
    ):
        sequence = event.sequence
        print(f"\n[Seq {event.sequence}] Type: {event.event_type}")
        print(f"Phase: {event.phase}")
        print(f"Data: {event.data}")

        if event.event_type == StreamEventType.TOOL_CALL:
            assert event.data.tool_name == "search_web"
            assert event.data.arguments == {"query": "test"}

    print("\n--- Test Completed ---")

if __name__ == "__main__":
    asyncio.run(main())
