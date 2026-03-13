"""
Stream Event Handler for QA Plan Orchestration.

Provides composable functions for processing and transforming streaming events
from the OpenAI Agent SDK into enriched OrchestrationEvent objects.

Design Reference: docs/7_STREAMING_EVENT_HANDLER_TDD_DESIGN.md
"""

from typing import Any, AsyncIterator, Optional

try:
    from agents import ItemHelpers
    from agents.stream_events import StreamEvent
except ImportError:
    # Fallback or mock for development environment if agents is not installed
    # This allows the file to be parsed even if dependencies are missing in some envs
    class ItemHelpers:
        @staticmethod
        def text_message_output(item):
            return str(getattr(item, "content", ""))

    class StreamEvent:
        pass

from qm_app.services.qa_service.qa_plan_service.orchestration.stream_types import (
    AgentUpdateData,
    EventData,
    MessageData,
    OrchestrationEvent,
    PhaseTransitionData,
    StreamEventFilter,
    StreamEventType,
    ToolCallData,
    ToolOutputData,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.types import (
    OrchestratorPhase,
)
from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)


# =============================================================================
# Event Classification
# =============================================================================


def classify_event(event: Any) -> Optional[StreamEventType]:
    """
    Classify a raw SDK event into a StreamEventType.

    Args:
        event: Raw streaming event from OpenAI Agent SDK

    Returns:
        StreamEventType if recognized, None if unknown
    """
    # Check event type attribute (flexible access for dynamic objects)
    event_type = getattr(event, "type", None)

    if event_type == "raw_response_event":
        return StreamEventType.RAW_RESPONSE

    if event_type == "agent_updated_stream_event":
        return StreamEventType.AGENT_UPDATED

    if event_type == "run_item_stream_event":
        item = getattr(event, "item", None)
        item_type = getattr(item, "type", None)

        if item_type == "tool_call_item":
            return StreamEventType.TOOL_CALL
        if item_type == "tool_call_output_item":
            return StreamEventType.TOOL_OUTPUT
        if item_type == "message_output_item":
            return StreamEventType.MESSAGE

    return None


# =============================================================================
# Event Transformation Functions
# =============================================================================


def transform_tool_call(event: Any) -> ToolCallData:
    """
    Transform a tool call event into ToolCallData.

    Args:
        event: SDK run_item_stream_event with tool_call_item

    Returns:
        ToolCallData with extracted tool information
    """
    item = getattr(event, "item", None)
    tool_name = getattr(item, "name", "unknown")
    tool_id = getattr(item, "call_id", str(id(item)))

    # Try to extract arguments if available
    arguments: Optional[dict[str, Any]] = None
    item_args = getattr(item, "arguments", None)

    if item_args:
        try:
            import json
            arguments = json.loads(item_args)
        except (json.JSONDecodeError, TypeError):
            # If arguments is already a dict or cannot be parsed
            if isinstance(item_args, dict):
                arguments = item_args
            else:
                arguments = {"raw": str(item_args)}

    return ToolCallData(
        tool_name=tool_name,
        tool_id=tool_id,
        arguments=arguments,
    )


def transform_tool_output(event: Any) -> ToolOutputData:
    """
    Transform a tool output event into ToolOutputData.

    Args:
        event: SDK run_item_stream_event with tool_call_output_item

    Returns:
        ToolOutputData with extracted output
    """
    item = getattr(event, "item", None)
    output = getattr(item, "output", "")
    tool_id = getattr(item, "call_id", str(id(item)))

    # Infer tool name from output if possible (often not directly available in output item)
    # We default to "tool" or try to find it on the item if the SDK provides it
    tool_name = getattr(item, "name", "tool")

    return ToolOutputData(
        tool_name=tool_name,
        tool_id=tool_id,
        output=str(output) if output else "",
        success=True,
    )


def transform_message(event: Any) -> MessageData:
    """
    Transform a message output event into MessageData.

    Uses ItemHelpers from OpenAI Agent SDK to extract text content.

    Args:
        event: SDK run_item_stream_event with message_output_item

    Returns:
        MessageData with extracted message content
    """
    item = getattr(event, "item", None)

    # Safely try to use ItemHelpers if available and applicable
    content = ""
    try:
        content = ItemHelpers.text_message_output(item)
    except Exception:
        # Fallback if ItemHelpers fails or item structure is different
        content = getattr(item, "content", "") or ""
        # Handle cases where content might be a list of blocks
        if isinstance(content, list):
            content = "".join([str(c) for c in content])

    return MessageData(
        content=content,
        role="assistant",
        is_partial=False,
    )


def transform_agent_update(event: Any) -> AgentUpdateData:
    """
    Transform an agent update event into AgentUpdateData.

    Args:
        event: SDK agent_updated_stream_event

    Returns:
        AgentUpdateData with agent information
    """
    new_agent = getattr(event, "new_agent", None)
    old_agent = getattr(event, "old_agent", None)

    agent_name = getattr(new_agent, "name", "unknown")
    previous_agent_name = getattr(old_agent, "name", None) if old_agent else None

    return AgentUpdateData(
        agent_name=agent_name,
        previous_agent=previous_agent_name,
    )


def create_phase_event(
    phase: OrchestratorPhase,
    is_start: bool,
    previous_phase: Optional[OrchestratorPhase] = None,
) -> PhaseTransitionData:
    """
    Create a phase transition event.

    Args:
        phase: Current orchestration phase
        is_start: True for phase start, False for phase complete
        previous_phase: Previous phase (for transitions)

    Returns:
        PhaseTransitionData with phase information
    """
    phase_messages = {
        OrchestratorPhase.GUARDRAIL: "Validating request relevance...",
        OrchestratorPhase.DRAFT: "Drafting QA plan...",
        OrchestratorPhase.EVALUATE: "Evaluating QA plan...",
        OrchestratorPhase.REFINE: "Refining QA plan based on feedback...",
        OrchestratorPhase.COMPLETED: "Workflow completed.",
    }

    status = "started" if is_start else "completed"
    base_msg = phase_messages.get(phase, f"Processing {phase.value} phase...")
    message = f"{base_msg} ({status})"

    return PhaseTransitionData(
        phase=phase,
        previous_phase=previous_phase,
        message=message,
    )


# =============================================================================
# Main Event Processor
# =============================================================================


async def process_stream_events(
    stream: AsyncIterator[Any],
    phase: OrchestratorPhase,
    session_id: str,
    event_filter: StreamEventFilter = StreamEventFilter.default(),
    sequence_start: int = 0,
) -> AsyncIterator[OrchestrationEvent]:
    """
    Process and enrich a stream of SDK events.

    Args:
        stream: Async iterator of raw SDK events (Runner.run_streamed output)
        phase: Current orchestration phase
        session_id: Session identifier
        event_filter: Filter configuration
        sequence_start: Starting sequence number

    Yields:
        Enriched OrchestrationEvent objects
    """
    current_seq = sequence_start

    # 1. Emit Phase Start Event
    if event_filter.include_phase_events:
        phase_data = create_phase_event(phase, is_start=True)
        current_seq += 1
        yield OrchestrationEvent(
            event_type=StreamEventType.PHASE_STARTED,
            phase=phase,
            session_id=session_id,
            sequence=current_seq,
            data=phase_data,
        )

    # 2. Process Stream
    async for event in stream:
        event_type = classify_event(event)

        # Skip unknown or filtered events
        if not event_type or not event_filter.should_include(event_type):
            continue

        # Transform Event
        event_data: Optional[EventData] = None

        try:
            if event_type == StreamEventType.TOOL_CALL:
                event_data = transform_tool_call(event)
            elif event_type == StreamEventType.TOOL_OUTPUT:
                event_data = transform_tool_output(event)
            elif event_type == StreamEventType.MESSAGE:
                event_data = transform_message(event)
            elif event_type == StreamEventType.AGENT_UPDATED:
                event_data = transform_agent_update(event)
            elif event_type == StreamEventType.PHASE_STARTED:
                # We handle phase start manually, but if SDK emits one (unlikely), pass it
                continue

            # Emit Enriched Event
            if event_data:
                current_seq += 1
                yield OrchestrationEvent(
                    event_type=event_type,
                    phase=phase,
                    session_id=session_id,
                    sequence=current_seq,
                    data=event_data,
                )

        except Exception as e:
            logger.warning(
                "Failed to transform stream event",
                session_id=session_id,
                event_type=event_type,
                error=str(e),
            )
            continue

    # 3. Emit Phase Complete Event
    if event_filter.include_phase_events:
        phase_data = create_phase_event(phase, is_start=False)
        current_seq += 1
        yield OrchestrationEvent(
            event_type=StreamEventType.PHASE_COMPLETED,
            phase=phase,
            session_id=session_id,
            sequence=current_seq,
            data=phase_data,
        )
