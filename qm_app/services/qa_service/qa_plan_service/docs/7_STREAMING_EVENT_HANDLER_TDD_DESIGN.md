# Stage 7: Streaming Event Handler - TDD Design

> **Status**: 📋 **DESIGN ONLY**  
> **Last Updated**: 2026-01-26  
> **Parent**: [1_REFACTORED_IMPLEMENTATION_PLAN.md](./1_REFACTORED_IMPLEMENTATION_PLAN.md)  
> **Related**: [6_ORCHESTRATOR_REFACTORING_TDD_DESIGN.md](./6_ORCHESTRATOR_REFACTORING_TDD_DESIGN.md)

---

## 1. Objective

Enhance the streaming event handling in `process_request_stream` by extracting the inline event processing logic into a dedicated, composable function. This enables detailed event output, type-safe event handling, and better separation of concerns.

**Key Goals:**

1. **Extract Event Handler**: Create a dedicated function to process and format streaming events
2. **Type-Safe Events**: Define typed event models for different streaming event types
3. **Detailed Output**: Enable granular output of tool calls, tool outputs, and message content
4. **Composable Design**: Allow consumers to customize event filtering and formatting
5. **Phase-Aware Events**: Add orchestration phase context to emitted events

---

## 2. Problem Analysis

### 2.1 Current Issues

| Issue | Description | Impact |
|:------|:------------|:-------|
| **Inline Event Processing** | Event handling logic is embedded in `process_request_stream` | Hard to test, modify, or reuse |
| **Raw Event Passthrough** | Events are yielded without transformation or enrichment | Consumers must handle raw SDK events |
| **No Phase Context** | Streamed events don't include which orchestration phase generated them | UI cannot display phase-specific progress |
| **Missing Tool Details** | Tool call events don't include structured tool name/arguments | Limited debugging and display capabilities |
| **No Filtering Options** | Cannot selectively filter event types per consumer needs | Over-transmission of unwanted events |

### 2.2 Current Code Structure (Lines 544-577)

```python
# Current: Inline event processing without enrichment
async for event in draft_stream.stream_events():
    yield event  # ← Raw passthrough, no transformation

async for event in eval_stream.stream_events():
    yield event  # ← No phase context

async for event in refactor_stream.stream_events():
    yield event  # ← Consumer must handle raw types
```

### 2.3 Desired State

```python
# Target: Dedicated event handler with enrichment
async for event in process_stream_events(
    stream=draft_stream,
    phase=OrchestratorPhase.DRAFT,
    session_id=ctx.session_id,
    event_filter=StreamEventFilter.default(),
):
    yield event  # ← Enriched, typed, phase-aware event
```

---

## 3. Architecture

### 3.1 Component Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                     Streaming Event Handler System                          │
│  ┌────────────────────────────────────────────────────────────────────────┐ │
│  │                    process_request_stream()                            │ │
│  │  ┌──────────────────────────────────────────────────────────────────┐  │ │
│  │  │  Phase Loop: Draft → Eval → Refactor                            │  │ │
│  │  │                                                                  │  │ │
│  │  │  ┌────────────────────────────────────────────────────────────┐ │  │ │
│  │  │  │         process_stream_events()                            │ │  │ │
│  │  │  │         (Composable Event Processor)                       │ │  │ │
│  │  │  │  ┌────────────────────────────────────────────────────────┐│ │  │ │
│  │  │  │  │ StreamEventFilter     │  StreamEventTransformer       ││ │  │ │
│  │  │  │  │ - include_raw: bool   │  - transform_tool_call()      ││ │  │ │
│  │  │  │  │ - include_agent: bool │  - transform_tool_output()    ││ │  │ │
│  │  │  │  │ - include_items: bool │  - transform_message()        ││ │  │ │
│  │  │  │  └────────────────────────────────────────────────────────┘│ │  │ │
│  │  │  │                          │                                 │ │  │ │
│  │  │  │                          ▼                                 │ │  │ │
│  │  │  │  ┌────────────────────────────────────────────────────────┐│ │  │ │
│  │  │  │  │                 OrchestrationEvent                     ││ │  │ │
│  │  │  │  │ (Enriched, Typed, Phase-Aware Output)                  ││ │  │ │
│  │  │  │  └────────────────────────────────────────────────────────┘│ │  │ │
│  │  │  └────────────────────────────────────────────────────────────┘ │  │ │
│  │  └──────────────────────────────────────────────────────────────────┘  │ │
│  └────────────────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 3.2 Event Flow Diagram

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          SDK Stream Events                                   │
│  raw_response_event │ agent_updated_stream_event │ run_item_stream_event    │
└───────────────────────────────────┬─────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                       StreamEventFilter                                      │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐              │
│  │ include_raw     │  │ include_agent   │  │ include_items   │              │
│  │ (default: False)│  │ (default: True) │  │ (default: True) │              │
│  └─────────────────┘  └─────────────────┘  └─────────────────┘              │
│            │                   │                    │                        │
│            ▼                   ▼                    ▼                        │
│  ┌─────────────────────────────────────────────────────────────────────────┐│
│  │                      Should Include? (Filter Logic)                     ││
│  └─────────────────────────────────────────────────────────────────────────┘│
└───────────────────────────────────────┬─────────────────────────────────────┘
                                        │ (Filtered events)
                                        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                     StreamEventTransformer                                   │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │ Input: SDK StreamEvent + Phase + SessionID                             │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
│                                    │                                         │
│            ┌───────────────────────┼───────────────────────┐                │
│            ▼                       ▼                       ▼                │
│  ┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐         │
│  │ tool_call_item  │    │tool_call_output │    │message_output   │         │
│  │ → ToolCallEvent │    │ → ToolOutput    │    │ → MessageEvent  │         │
│  └─────────────────┘    └─────────────────┘    └─────────────────┘         │
│            │                       │                       │                │
│            └───────────────────────┼───────────────────────┘                │
│                                    ▼                                         │
│  ┌───────────────────────────────────────────────────────────────────────┐  │
│  │                      OrchestrationEvent                                │  │
│  │  - event_type: str (tool_call | tool_output | message | agent_update) │  │
│  │  - phase: OrchestratorPhase                                            │  │
│  │  - session_id: str                                                     │  │
│  │  - timestamp: datetime                                                 │  │
│  │  - data: EventData (typed payload)                                     │  │
│  └───────────────────────────────────────────────────────────────────────┘  │
└───────────────────────────────────────┬─────────────────────────────────────┘
                                        │
                                        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                          Consumer (UI / Logger)                              │
│  async for event in process_request_stream(user_input):                     │
│      if event.event_type == "tool_call":                                    │
│          print(f"[{event.phase.name}] Tool: {event.data.tool_name}")        │
│      elif event.event_type == "message":                                    │
│          print(f"[{event.phase.name}] {event.data.content}")                │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 4. Data Models

### 4.1 StreamEventType (Enum)

```python
# Location: qm_app/services/qa_service/qa_plan_service/orchestration/stream_types.py

from enum import Enum

class StreamEventType(str, Enum):
    """Types of orchestration stream events."""
    
    # Raw SDK events (usually filtered out)
    RAW_RESPONSE = "raw_response"
    
    # Agent lifecycle events
    AGENT_UPDATED = "agent_updated"
    
    # Run item events (most commonly used)
    TOOL_CALL = "tool_call"
    TOOL_OUTPUT = "tool_output"
    MESSAGE = "message"
    
    # Orchestration-specific events
    PHASE_STARTED = "phase_started"
    PHASE_COMPLETED = "phase_completed"
```

### 4.2 StreamEventFilter (Dataclass)

```python
# Location: qm_app/services/qa_service/qa_plan_service/orchestration/stream_types.py

from dataclasses import dataclass

@dataclass(frozen=True)
class StreamEventFilter:
    """
    Configuration for filtering stream events.
    
    Controls which event types are passed through to consumers.
    Immutable to ensure filter consistency during streaming.
    
    Attributes:
        include_raw: Include raw response events (token-by-token deltas)
        include_agent_updates: Include agent lifecycle updates
        include_tool_calls: Include tool invocation events
        include_tool_outputs: Include tool result events
        include_messages: Include LLM message outputs
        include_phase_events: Include orchestration phase transitions
    """
    include_raw: bool = False
    include_agent_updates: bool = True
    include_tool_calls: bool = True
    include_tool_outputs: bool = True
    include_messages: bool = True
    include_phase_events: bool = True
    
    @classmethod
    def default(cls) -> "StreamEventFilter":
        """Create default filter (excludes raw, includes everything else)."""
        return cls()
    
    @classmethod
    def minimal(cls) -> "StreamEventFilter":
        """Create minimal filter (messages only, for simple UI)."""
        return cls(
            include_raw=False,
            include_agent_updates=False,
            include_tool_calls=False,
            include_tool_outputs=False,
            include_messages=True,
            include_phase_events=True,
        )
    
    @classmethod
    def verbose(cls) -> "StreamEventFilter":
        """Create verbose filter (includes everything for debugging)."""
        return cls(
            include_raw=True,
            include_agent_updates=True,
            include_tool_calls=True,
            include_tool_outputs=True,
            include_messages=True,
            include_phase_events=True,
        )
    
    def should_include(self, event_type: StreamEventType) -> bool:
        """Check if an event type should be included."""
        mapping = {
            StreamEventType.RAW_RESPONSE: self.include_raw,
            StreamEventType.AGENT_UPDATED: self.include_agent_updates,
            StreamEventType.TOOL_CALL: self.include_tool_calls,
            StreamEventType.TOOL_OUTPUT: self.include_tool_outputs,
            StreamEventType.MESSAGE: self.include_messages,
            StreamEventType.PHASE_STARTED: self.include_phase_events,
            StreamEventType.PHASE_COMPLETED: self.include_phase_events,
        }
        return mapping.get(event_type, False)
```

### 4.3 Event Data Models (Pydantic - LLM/API Facing)

```python
# Location: qm_app/services/qa_service/qa_plan_service/orchestration/stream_types.py

from datetime import datetime
from typing import Any, Optional, Union
from pydantic import BaseModel, Field

from qm_app.services.qa_service.qa_plan_service.orchestration.types import OrchestratorPhase


class ToolCallData(BaseModel):
    """Data for a tool call event."""
    tool_name: str = Field(..., description="Name of the tool being called")
    tool_id: str = Field(..., description="Unique identifier for this tool call")
    arguments: Optional[dict[str, Any]] = Field(
        default=None, description="Arguments passed to the tool (if available)"
    )


class ToolOutputData(BaseModel):
    """Data for a tool output event."""
    tool_name: str = Field(..., description="Name of the tool that produced output")
    tool_id: str = Field(..., description="Identifier of the tool call")
    output: str = Field(..., description="Tool output content")
    success: bool = Field(default=True, description="Whether tool execution succeeded")


class MessageData(BaseModel):
    """Data for a message output event."""
    content: str = Field(..., description="Message text content")
    role: str = Field(default="assistant", description="Message role (assistant)")
    is_partial: bool = Field(
        default=False, description="True if this is a partial/streaming message"
    )


class AgentUpdateData(BaseModel):
    """Data for an agent update event."""
    agent_name: str = Field(..., description="Name of the current agent")
    previous_agent: Optional[str] = Field(
        default=None, description="Name of previous agent (if handoff occurred)"
    )


class PhaseTransitionData(BaseModel):
    """Data for phase transition events."""
    phase: OrchestratorPhase = Field(..., description="Current orchestration phase")
    previous_phase: Optional[OrchestratorPhase] = Field(
        default=None, description="Previous phase (if transition)"
    )
    message: str = Field(default="", description="Human-readable phase message")


# Union type for all event data
EventData = Union[
    ToolCallData,
    ToolOutputData,
    MessageData,
    AgentUpdateData,
    PhaseTransitionData,
]
```

### 4.4 OrchestrationEvent (Main Event Model)

```python
# Location: qm_app/services/qa_service/qa_plan_service/orchestration/stream_types.py

class OrchestrationEvent(BaseModel):
    """
    Enriched streaming event from the orchestration pipeline.
    
    Wraps raw SDK events with orchestration context (phase, session, timestamp).
    This is the primary type yielded by process_request_stream.
    
    Attributes:
        event_type: Type of event (tool_call, message, etc.)
        phase: Current orchestration phase when event was generated
        session_id: Session identifier for correlation
        timestamp: Event generation timestamp
        sequence: Monotonically increasing sequence number within session
        data: Typed event payload
    """
    event_type: StreamEventType = Field(..., description="Type of streaming event")
    phase: OrchestratorPhase = Field(..., description="Orchestration phase")
    session_id: str = Field(..., description="Session identifier")
    timestamp: datetime = Field(
        default_factory=datetime.utcnow, description="Event timestamp"
    )
    sequence: int = Field(default=0, description="Event sequence number")
    data: EventData = Field(..., description="Event-specific data payload")
    
    class Config:
        use_enum_values = True
        
    def to_sse_format(self) -> str:
        """Format event for Server-Sent Events (SSE) streaming."""
        return f"event: {self.event_type.value}\ndata: {self.model_dump_json()}\n\n"
```

---

## 5. Implementation Plan

### 5.1 File Changes

| File | Action | Description |
|:-----|:-------|:------------|
| `orchestration/stream_types.py` | **CREATE** | New file for stream event types and models |
| `orchestration/stream_handler.py` | **CREATE** | New file for stream processing functions |
| `orchestration/qa_plan_orchestrator.py` | **MODIFY** | Integrate stream handler in `process_request_stream` |
| `orchestration/types.py` | **MODIFY** | Export new stream types |

### 5.2 Function Decomposition

```
NEW FILES:
├── stream_types.py                 # Event type definitions
│   ├── StreamEventType (Enum)
│   ├── StreamEventFilter (dataclass)
│   ├── ToolCallData (Pydantic)
│   ├── ToolOutputData (Pydantic)
│   ├── MessageData (Pydantic)
│   ├── AgentUpdateData (Pydantic)
│   ├── PhaseTransitionData (Pydantic)
│   └── OrchestrationEvent (Pydantic)
│
└── stream_handler.py               # Event processing logic
    ├── classify_event()            # ~15 lines, determine event type
    ├── transform_tool_call()       # ~20 lines, extract tool call data
    ├── transform_tool_output()     # ~15 lines, extract tool output data
    ├── transform_message()         # ~15 lines, extract message data
    ├── transform_agent_update()    # ~12 lines, extract agent data
    ├── create_phase_event()        # ~10 lines, create phase transition
    └── process_stream_events()     # ~35 lines, main async generator

MODIFIED:
└── qa_plan_orchestrator.py
    └── process_request_stream()    # Refactored to use stream_handler
```

---

## 6. Skeleton Implementation

### 6.1 Stream Types (`orchestration/stream_types.py`)

```python
"""
Stream Event Types for QA Plan Orchestration.

Defines typed event models for streaming output from the orchestration pipeline.
These types enable detailed, type-safe consumption of streaming events.

Design Reference: docs/7_STREAMING_EVENT_HANDLER_TDD_DESIGN.md
"""

from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any, Optional, Union

from pydantic import BaseModel, Field

from qm_app.services.qa_service.qa_plan_service.orchestration.types import (
    OrchestratorPhase,
)


# =============================================================================
# Event Type Enum
# =============================================================================


class StreamEventType(str, Enum):
    """Types of orchestration stream events."""
    
    RAW_RESPONSE = "raw_response"
    AGENT_UPDATED = "agent_updated"
    TOOL_CALL = "tool_call"
    TOOL_OUTPUT = "tool_output"
    MESSAGE = "message"
    PHASE_STARTED = "phase_started"
    PHASE_COMPLETED = "phase_completed"


# =============================================================================
# Filter Configuration
# =============================================================================


@dataclass(frozen=True)
class StreamEventFilter:
    """
    Configuration for filtering stream events.
    
    Controls which event types are passed through to consumers.
    """
    include_raw: bool = False
    include_agent_updates: bool = True
    include_tool_calls: bool = True
    include_tool_outputs: bool = True
    include_messages: bool = True
    include_phase_events: bool = True
    
    @classmethod
    def default(cls) -> "StreamEventFilter":
        """Default filter: excludes raw, includes everything else."""
        return cls()
    
    @classmethod
    def minimal(cls) -> "StreamEventFilter":
        """Minimal filter: messages and phases only."""
        return cls(
            include_raw=False,
            include_agent_updates=False,
            include_tool_calls=False,
            include_tool_outputs=False,
            include_messages=True,
            include_phase_events=True,
        )
    
    @classmethod
    def verbose(cls) -> "StreamEventFilter":
        """Verbose filter: includes everything for debugging."""
        return cls(
            include_raw=True,
            include_agent_updates=True,
            include_tool_calls=True,
            include_tool_outputs=True,
            include_messages=True,
            include_phase_events=True,
        )
    
    def should_include(self, event_type: StreamEventType) -> bool:
        """Check if an event type should be included."""
        mapping = {
            StreamEventType.RAW_RESPONSE: self.include_raw,
            StreamEventType.AGENT_UPDATED: self.include_agent_updates,
            StreamEventType.TOOL_CALL: self.include_tool_calls,
            StreamEventType.TOOL_OUTPUT: self.include_tool_outputs,
            StreamEventType.MESSAGE: self.include_messages,
            StreamEventType.PHASE_STARTED: self.include_phase_events,
            StreamEventType.PHASE_COMPLETED: self.include_phase_events,
        }
        return mapping.get(event_type, False)


# =============================================================================
# Event Data Models (Pydantic for API/Serialization)
# =============================================================================


class ToolCallData(BaseModel):
    """Data for a tool call event."""
    tool_name: str = Field(..., description="Name of the tool being called")
    tool_id: str = Field(..., description="Unique identifier for this tool call")
    arguments: Optional[dict[str, Any]] = Field(
        default=None, description="Arguments passed to the tool"
    )


class ToolOutputData(BaseModel):
    """Data for a tool output event."""
    tool_name: str = Field(..., description="Name of the tool that produced output")
    tool_id: str = Field(..., description="Identifier of the tool call")
    output: str = Field(..., description="Tool output content")
    success: bool = Field(default=True, description="Whether execution succeeded")


class MessageData(BaseModel):
    """Data for a message output event."""
    content: str = Field(..., description="Message text content")
    role: str = Field(default="assistant", description="Message role")
    is_partial: bool = Field(
        default=False, description="True if streaming/partial message"
    )


class AgentUpdateData(BaseModel):
    """Data for an agent update event."""
    agent_name: str = Field(..., description="Name of the current agent")
    previous_agent: Optional[str] = Field(
        default=None, description="Name of previous agent"
    )


class PhaseTransitionData(BaseModel):
    """Data for phase transition events."""
    phase: OrchestratorPhase = Field(..., description="Current orchestration phase")
    previous_phase: Optional[OrchestratorPhase] = Field(
        default=None, description="Previous phase"
    )
    message: str = Field(default="", description="Human-readable phase message")


# Union of all event data types
EventData = Union[
    ToolCallData,
    ToolOutputData,
    MessageData,
    AgentUpdateData,
    PhaseTransitionData,
]


# =============================================================================
# Main Event Model
# =============================================================================


class OrchestrationEvent(BaseModel):
    """
    Enriched streaming event from the orchestration pipeline.
    
    This is the primary type yielded by process_request_stream.
    """
    event_type: StreamEventType = Field(..., description="Type of streaming event")
    phase: OrchestratorPhase = Field(..., description="Orchestration phase")
    session_id: str = Field(..., description="Session identifier")
    timestamp: datetime = Field(
        default_factory=datetime.utcnow, description="Event timestamp"
    )
    sequence: int = Field(default=0, description="Event sequence number")
    data: EventData = Field(..., description="Event-specific data payload")
    
    class Config:
        use_enum_values = True
    
    def to_sse_format(self) -> str:
        """Format event for Server-Sent Events (SSE) streaming."""
        return f"event: {self.event_type}\ndata: {self.model_dump_json()}\n\n"


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "StreamEventType",
    "StreamEventFilter",
    "ToolCallData",
    "ToolOutputData",
    "MessageData",
    "AgentUpdateData",
    "PhaseTransitionData",
    "EventData",
    "OrchestrationEvent",
]
```

### 6.2 Stream Handler (`orchestration/stream_handler.py`)

```python
"""
Stream Event Handler for QA Plan Orchestration.

Provides composable functions for processing and transforming streaming events
from the OpenAI Agent SDK into enriched OrchestrationEvent objects.

Design Reference: docs/7_STREAMING_EVENT_HANDLER_TDD_DESIGN.md
"""

from datetime import datetime
from typing import Any, AsyncIterator, Optional

from agents import ItemHelpers
from agents.stream_events import StreamEvent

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


def classify_event(event: StreamEvent) -> Optional[StreamEventType]:
    """
    Classify a raw SDK event into a StreamEventType.
    
    Args:
        event: Raw streaming event from OpenAI Agent SDK
        
    Returns:
        StreamEventType if recognized, None if unknown
    """
    if event.type == "raw_response_event":
        return StreamEventType.RAW_RESPONSE
    
    if event.type == "agent_updated_stream_event":
        return StreamEventType.AGENT_UPDATED
    
    if event.type == "run_item_stream_event":
        item_type = getattr(event.item, "type", None)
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
    item = event.item
    tool_name = getattr(item, "name", "unknown")
    tool_id = getattr(item, "call_id", str(id(item)))
    
    # Try to extract arguments if available
    arguments: Optional[dict[str, Any]] = None
    if hasattr(item, "arguments"):
        try:
            import json
            arguments = json.loads(item.arguments) if item.arguments else None
        except (json.JSONDecodeError, TypeError):
            arguments = None
    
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
    item = event.item
    output = getattr(item, "output", "")
    tool_id = getattr(item, "call_id", str(id(item)))
    
    # Infer tool name from output if possible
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
    item = event.item
    content = ItemHelpers.text_message_output(item)
    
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
    agent_name = getattr(event.new_agent, "name", "unknown")
    previous_agent = getattr(event, "old_agent", None)
    
    return AgentUpdateData(
        agent_name=agent_name,
        previous_agent=getattr(previous_agent, "name", None) if previous_agent else None,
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
        OrchestratorPhase.DRAFT: (
            "Starting QA plan draft generation",
            "Draft generation completed",
        ),
        OrchestratorPhase.EVALUATE: (
            "Starting evaluation of QA plan",
            "Evaluation completed",
        ),
        OrchestratorPhase.REFINE: (
            "Starting refinement of QA plan",
            "Refinement completed",
        ),
        OrchestratorPhase.COMPLETED: (
            "Workflow completed",
            "Workflow completed",
        ),
    }
    
    messages = phase_messages.get(phase, ("Phase started", "Phase completed"))
    message = messages[0] if is_start else messages[1]
    
    return PhaseTransitionData(
        phase=phase,
        previous_phase=previous_phase,
        message=message,
    )


# =============================================================================
# Main Stream Processing
# =============================================================================


async def process_stream_events(
    stream: Any,
    phase: OrchestratorPhase,
    session_id: str,
    event_filter: Optional[StreamEventFilter] = None,
    start_sequence: int = 0,
) -> AsyncIterator[OrchestrationEvent]:
    """
    Process streaming events from a Runner.run_streamed result.
    
    This is the main entry point for stream event processing.
    Transforms raw SDK events into enriched OrchestrationEvent objects.
    
    Args:
        stream: Result from Runner.run_streamed()
        phase: Current orchestration phase
        session_id: Session identifier for correlation
        event_filter: Filter configuration (defaults to StreamEventFilter.default())
        start_sequence: Starting sequence number for events
        
    Yields:
        OrchestrationEvent objects for each processed event
        
    Example:
        ```python
        draft_stream = Runner.run_streamed(agent, user_input)
        async for event in process_stream_events(
            stream=draft_stream,
            phase=OrchestratorPhase.DRAFT,
            session_id=session_id,
        ):
            yield event  # Enriched, typed event
        ```
    """
    _filter = event_filter or StreamEventFilter.default()
    sequence = start_sequence
    
    # Emit phase start event
    if _filter.should_include(StreamEventType.PHASE_STARTED):
        yield OrchestrationEvent(
            event_type=StreamEventType.PHASE_STARTED,
            phase=phase,
            session_id=session_id,
            timestamp=datetime.utcnow(),
            sequence=sequence,
            data=create_phase_event(phase, is_start=True),
        )
        sequence += 1
    
    # Process stream events
    async for raw_event in stream.stream_events():
        event_type = classify_event(raw_event)
        
        if event_type is None:
            logger.debug("Unknown event type", event=str(raw_event)[:100])
            continue
        
        if not _filter.should_include(event_type):
            continue
        
        # Transform event data based on type
        data: Optional[EventData] = None
        
        if event_type == StreamEventType.TOOL_CALL:
            data = transform_tool_call(raw_event)
        elif event_type == StreamEventType.TOOL_OUTPUT:
            data = transform_tool_output(raw_event)
        elif event_type == StreamEventType.MESSAGE:
            data = transform_message(raw_event)
        elif event_type == StreamEventType.AGENT_UPDATED:
            data = transform_agent_update(raw_event)
        elif event_type == StreamEventType.RAW_RESPONSE:
            # Skip raw response data transformation (too verbose)
            continue
        
        if data is None:
            continue
        
        yield OrchestrationEvent(
            event_type=event_type,
            phase=phase,
            session_id=session_id,
            timestamp=datetime.utcnow(),
            sequence=sequence,
            data=data,
        )
        sequence += 1
    
    # Emit phase complete event
    if _filter.should_include(StreamEventType.PHASE_COMPLETED):
        yield OrchestrationEvent(
            event_type=StreamEventType.PHASE_COMPLETED,
            phase=phase,
            session_id=session_id,
            timestamp=datetime.utcnow(),
            sequence=sequence,
            data=create_phase_event(phase, is_start=False),
        )


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "classify_event",
    "transform_tool_call",
    "transform_tool_output",
    "transform_message",
    "transform_agent_update",
    "create_phase_event",
    "process_stream_events",
]
```

### 6.3 Updated Orchestrator Usage (`orchestration/qa_plan_orchestrator.py`)

```python
# Refactored process_request_stream method (excerpt)

from qm_app.services.qa_service.qa_plan_service.orchestration.stream_handler import (
    process_stream_events,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.stream_types import (
    OrchestrationEvent,
    StreamEventFilter,
)


async def process_request_stream(
    self,
    user_input: str,
    event_filter: Optional[StreamEventFilter] = None,
) -> AsyncIterator[OrchestrationEvent]:
    """
    Process a QA plan generation request with streaming output.

    Yields enriched OrchestrationEvent objects as they are generated.
    Events include phase context, timestamps, and typed payloads.

    Args:
        user_input: User's request text
        event_filter: Optional filter for event types (defaults to default filter)

    Yields:
        OrchestrationEvent objects with phase-aware, typed event data

    Raises:
        InputGuardrailTripwireTriggered: If guardrail rejects the request
        Exception: Re-raises other exceptions after logging

    Example:
        ```python
        async for event in orchestrator.process_request_stream(user_input):
            if event.event_type == StreamEventType.MESSAGE:
                print(event.data.content)
            elif event.event_type == StreamEventType.TOOL_CALL:
                print(f"Tool: {event.data.tool_name}")
        ```
    """
    logger.info(
        "Processing QA plan request (streaming)",
        session_id=self._session_id,
        input_length=len(user_input),
    )

    _filter = event_filter or StreamEventFilter.default()
    sequence = 0

    try:
        session = create_agent_session(self._session_id)

        async with self._create_mcp_context() as mcp_servers:
            ctx = WorkflowContext(
                session_id=self._session_id,
                mcp_servers=mcp_servers,
                db_session=session,
                storage_service=self._storage_service,
                guardrail=self._guardrail,
            )

            # Phase 1: Draft (streaming)
            self._state = self._state.with_phase(OrchestratorPhase.DRAFT)
            draft_agent = create_draft_agent(
                mcp_servers=ctx.mcp_servers,
                storage_service=ctx.storage_service,
                session_id=ctx.session_id,
                input_guardrails=[ctx.guardrail],
            )

            draft_stream = Runner.run_streamed(
                draft_agent, user_input, session=ctx.db_session
            )
            async for event in process_stream_events(
                stream=draft_stream,
                phase=OrchestratorPhase.DRAFT,
                session_id=self._session_id,
                event_filter=_filter,
                start_sequence=sequence,
            ):
                sequence = event.sequence + 1
                yield event

            # Phase 2: Evaluation (streaming)
            self._state = self._state.with_phase(OrchestratorPhase.EVALUATE)
            eval_agent = create_evaluation_agent(
                mcp_servers=ctx.mcp_servers,
                storage_service=ctx.storage_service,
                session_id=ctx.session_id,
            )

            eval_prompt = (
                "Evaluate the QA plan. Load using load_artifact(document_type='qa_plan')."
            )
            eval_stream = Runner.run_streamed(
                eval_agent, eval_prompt, session=ctx.db_session
            )
            async for event in process_stream_events(
                stream=eval_stream,
                phase=OrchestratorPhase.EVALUATE,
                session_id=self._session_id,
                event_filter=_filter,
                start_sequence=sequence,
            ):
                sequence = event.sequence + 1
                yield event

            # Phase 3: Refactor (streaming)
            self._state = self._state.with_phase(OrchestratorPhase.REFINE)
            refactor_agent = create_refactor_agent(
                mcp_servers=ctx.mcp_servers,
                storage_service=ctx.storage_service,
                session_id=ctx.session_id,
            )

            refactor_prompt = "Refactor the QA plan based on evaluation feedback."
            refactor_stream = Runner.run_streamed(
                refactor_agent, refactor_prompt, session=ctx.db_session
            )
            async for event in process_stream_events(
                stream=refactor_stream,
                phase=OrchestratorPhase.REFINE,
                session_id=self._session_id,
                event_filter=_filter,
                start_sequence=sequence,
            ):
                yield event

            self._state = self._state.with_phase(OrchestratorPhase.COMPLETED)
            logger.info("Streaming completed", session_id=self._session_id)

    except InputGuardrailTripwireTriggered:
        logger.info("Guardrail rejected (streaming)", session_id=self._session_id)
        self._state = self._state.with_phase(OrchestratorPhase.REJECTED)
        raise

    except Exception as e:
        logger.error("Streaming failed", session_id=self._session_id, error=str(e))
        self._state = self._state.with_error(str(e))
        raise

    finally:
        await self._dispose_engine()
```

---

## 7. Test Strategy

### 7.1 Unit Tests

```python
# Location: tests/unit/orchestration/test_stream_handler.py

import pytest
from unittest.mock import AsyncMock, MagicMock

from qm_app.services.qa_service.qa_plan_service.orchestration.stream_handler import (
    classify_event,
    transform_tool_call,
    transform_tool_output,
    transform_message,
    transform_agent_update,
    create_phase_event,
    process_stream_events,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.stream_types import (
    StreamEventFilter,
    StreamEventType,
    OrchestrationEvent,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.types import (
    OrchestratorPhase,
)


class TestClassifyEvent:
    """Tests for classify_event function."""
    
    def test_classifies_raw_response_event(self):
        """Should classify raw_response_event correctly."""
        event = MagicMock()
        event.type = "raw_response_event"
        
        result = classify_event(event)
        
        assert result == StreamEventType.RAW_RESPONSE
    
    def test_classifies_agent_updated_event(self):
        """Should classify agent_updated_stream_event correctly."""
        event = MagicMock()
        event.type = "agent_updated_stream_event"
        
        result = classify_event(event)
        
        assert result == StreamEventType.AGENT_UPDATED
    
    def test_classifies_tool_call_item(self):
        """Should classify run_item_stream_event with tool_call_item."""
        event = MagicMock()
        event.type = "run_item_stream_event"
        event.item.type = "tool_call_item"
        
        result = classify_event(event)
        
        assert result == StreamEventType.TOOL_CALL
    
    def test_classifies_tool_output_item(self):
        """Should classify run_item_stream_event with tool_call_output_item."""
        event = MagicMock()
        event.type = "run_item_stream_event"
        event.item.type = "tool_call_output_item"
        
        result = classify_event(event)
        
        assert result == StreamEventType.TOOL_OUTPUT
    
    def test_classifies_message_output_item(self):
        """Should classify run_item_stream_event with message_output_item."""
        event = MagicMock()
        event.type = "run_item_stream_event"
        event.item.type = "message_output_item"
        
        result = classify_event(event)
        
        assert result == StreamEventType.MESSAGE
    
    def test_returns_none_for_unknown_event(self):
        """Should return None for unknown event types."""
        event = MagicMock()
        event.type = "unknown_event_type"
        
        result = classify_event(event)
        
        assert result is None


class TestTransformToolCall:
    """Tests for transform_tool_call function."""
    
    def test_extracts_tool_name_and_id(self):
        """Should extract tool name and call ID."""
        event = MagicMock()
        event.item.name = "fetch_jira_issue"
        event.item.call_id = "call_123"
        event.item.arguments = '{"issue_key": "MSTR-123"}'
        
        result = transform_tool_call(event)
        
        assert result.tool_name == "fetch_jira_issue"
        assert result.tool_id == "call_123"
        assert result.arguments == {"issue_key": "MSTR-123"}
    
    def test_handles_missing_arguments(self):
        """Should handle missing or invalid arguments gracefully."""
        event = MagicMock()
        event.item.name = "some_tool"
        event.item.call_id = "call_456"
        event.item.arguments = None
        
        result = transform_tool_call(event)
        
        assert result.tool_name == "some_tool"
        assert result.arguments is None


class TestStreamEventFilter:
    """Tests for StreamEventFilter configuration."""
    
    def test_default_excludes_raw(self):
        """Default filter should exclude raw response events."""
        filter = StreamEventFilter.default()
        
        assert not filter.should_include(StreamEventType.RAW_RESPONSE)
        assert filter.should_include(StreamEventType.TOOL_CALL)
        assert filter.should_include(StreamEventType.MESSAGE)
    
    def test_minimal_includes_messages_only(self):
        """Minimal filter should include only messages and phases."""
        filter = StreamEventFilter.minimal()
        
        assert not filter.should_include(StreamEventType.TOOL_CALL)
        assert not filter.should_include(StreamEventType.TOOL_OUTPUT)
        assert filter.should_include(StreamEventType.MESSAGE)
        assert filter.should_include(StreamEventType.PHASE_STARTED)
    
    def test_verbose_includes_everything(self):
        """Verbose filter should include all event types."""
        filter = StreamEventFilter.verbose()
        
        assert filter.should_include(StreamEventType.RAW_RESPONSE)
        assert filter.should_include(StreamEventType.TOOL_CALL)
        assert filter.should_include(StreamEventType.MESSAGE)


class TestProcessStreamEvents:
    """Tests for process_stream_events async generator."""
    
    @pytest.mark.asyncio
    async def test_yields_phase_start_event(self):
        """Should yield phase start event at beginning."""
        stream = MagicMock()
        stream.stream_events = AsyncMock(return_value=AsyncIteratorMock([]))
        
        events = []
        async for event in process_stream_events(
            stream=stream,
            phase=OrchestratorPhase.DRAFT,
            session_id="test-123",
        ):
            events.append(event)
        
        assert len(events) >= 1
        assert events[0].event_type == StreamEventType.PHASE_STARTED
        assert events[0].phase == OrchestratorPhase.DRAFT
    
    @pytest.mark.asyncio
    async def test_enriches_events_with_context(self):
        """Should add phase and session context to events."""
        mock_event = MagicMock()
        mock_event.type = "run_item_stream_event"
        mock_event.item.type = "message_output_item"
        
        stream = MagicMock()
        stream.stream_events = AsyncMock(
            return_value=AsyncIteratorMock([mock_event])
        )
        
        events = []
        async for event in process_stream_events(
            stream=stream,
            phase=OrchestratorPhase.EVALUATE,
            session_id="session-456",
        ):
            events.append(event)
        
        message_events = [e for e in events if e.event_type == StreamEventType.MESSAGE]
        assert len(message_events) == 1
        assert message_events[0].session_id == "session-456"
        assert message_events[0].phase == OrchestratorPhase.EVALUATE
    
    @pytest.mark.asyncio
    async def test_filters_events_by_filter(self):
        """Should respect StreamEventFilter configuration."""
        mock_tool_event = MagicMock()
        mock_tool_event.type = "run_item_stream_event"
        mock_tool_event.item.type = "tool_call_item"
        mock_tool_event.item.name = "test_tool"
        mock_tool_event.item.call_id = "id"
        
        stream = MagicMock()
        stream.stream_events = AsyncMock(
            return_value=AsyncIteratorMock([mock_tool_event])
        )
        
        # Use minimal filter (excludes tool calls)
        events = []
        async for event in process_stream_events(
            stream=stream,
            phase=OrchestratorPhase.DRAFT,
            session_id="test",
            event_filter=StreamEventFilter.minimal(),
        ):
            events.append(event)
        
        tool_events = [e for e in events if e.event_type == StreamEventType.TOOL_CALL]
        assert len(tool_events) == 0


# Helper for async iteration in tests
class AsyncIteratorMock:
    def __init__(self, items):
        self.items = iter(items)
    
    def __aiter__(self):
        return self
    
    async def __anext__(self):
        try:
            return next(self.items)
        except StopIteration:
            raise StopAsyncIteration
```

### 7.2 Integration Tests

```python
# Location: tests/integration/orchestration/test_stream_integration.py

import pytest
from unittest.mock import AsyncMock, patch

from qm_app.services.qa_service.qa_plan_service.orchestration.qa_plan_orchestrator import (
    QAPlanOrchestrator,
    create_orchestrator,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.stream_types import (
    StreamEventType,
    StreamEventFilter,
    OrchestrationEvent,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.types import (
    OrchestratorPhase,
)


class TestStreamIntegration:
    """Integration tests for streaming with real-ish orchestrator flow."""
    
    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_full_stream_emits_all_phases(self):
        """Should emit events for Draft, Evaluate, and Refine phases."""
        # ... integration test setup
        pass
    
    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_stream_events_have_monotonic_sequence(self):
        """All events should have monotonically increasing sequence numbers."""
        # ... test implementation
        pass
    
    @pytest.mark.asyncio
    @pytest.mark.integration
    async def test_stream_events_serializable_to_sse(self):
        """All events should be serializable to SSE format."""
        # ... test implementation
        pass
```

---

## 8. API Reference

### 8.1 Consumer Usage Examples

```python
# Example 1: Basic streaming with default filter
async def stream_qa_plan(user_input: str):
    orchestrator = create_orchestrator(get_config_service())
    
    async for event in orchestrator.process_request_stream(user_input):
        if event.event_type == StreamEventType.PHASE_STARTED:
            print(f"\n=== {event.data.message} ===")
        elif event.event_type == StreamEventType.TOOL_CALL:
            print(f"  🔧 Calling: {event.data.tool_name}")
        elif event.event_type == StreamEventType.TOOL_OUTPUT:
            print(f"  ✅ Output: {event.data.output[:100]}...")
        elif event.event_type == StreamEventType.MESSAGE:
            print(f"  💬 {event.data.content[:200]}...")


# Example 2: SSE endpoint
from fastapi import FastAPI
from fastapi.responses import StreamingResponse

app = FastAPI()

@app.post("/api/qa-plan/stream")
async def stream_qa_plan_sse(request: QAPlanRequest):
    orchestrator = create_orchestrator(get_config_service())
    
    async def event_generator():
        async for event in orchestrator.process_request_stream(
            request.user_input,
            event_filter=StreamEventFilter.default(),
        ):
            yield event.to_sse_format()
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
    )


# Example 3: Minimal filter for simple UI
async def stream_messages_only(user_input: str):
    orchestrator = create_orchestrator(get_config_service())
    
    async for event in orchestrator.process_request_stream(
        user_input,
        event_filter=StreamEventFilter.minimal(),
    ):
        # Only receive MESSAGE and PHASE events
        if event.event_type == StreamEventType.MESSAGE:
            yield event.data.content
```

---

## 9. Dependencies

### 9.1 Internal Dependencies

| Module | Usage |
|:-------|:------|
| `orchestration/types.py` | `OrchestratorPhase`, `WorkflowContext` |
| `agents/draft_agent.py` | Creates draft agent for streaming |
| `agents/evaluation_agent.py` | Creates eval agent for streaming |
| `agents/refactor_agent.py` | Creates refactor agent for streaming |
| `utils/logger.py` | Structured logging |

### 9.2 External Dependencies

| Package | Usage | Version |
|:--------|:------|:--------|
| `openai-agents-python` | `Runner.run_streamed`, `ItemHelpers`, stream events | >=0.1.0 |
| `pydantic` | Event data models | >=2.0 |

---

## 10. Success Criteria

| Criteria | Metric | Target |
|:---------|:-------|:-------|
| **Event Enrichment** | All yielded events include phase + session | 100% |
| **Type Safety** | All event data matches Pydantic models | 100% |
| **Filter Accuracy** | Events respect filter configuration | 100% |
| **Sequence Monotonicity** | Event sequences are strictly increasing | 100% |
| **SSE Compatibility** | Events serialize to valid SSE format | 100% |
| **Test Coverage** | Unit + integration tests | ≥90% |

---

## 11. Appendix

### 11.1 OpenAI Agent SDK Event Types Reference

Based on [openai-agents-python streaming documentation](https://openai.github.io/openai-agents-python/streaming/):

| SDK Event Type | Item Type | Our Mapping |
|:---------------|:----------|:------------|
| `raw_response_event` | - | `RAW_RESPONSE` |
| `agent_updated_stream_event` | - | `AGENT_UPDATED` |
| `run_item_stream_event` | `tool_call_item` | `TOOL_CALL` |
| `run_item_stream_event` | `tool_call_output_item` | `TOOL_OUTPUT` |
| `run_item_stream_event` | `message_output_item` | `MESSAGE` |

### 11.2 Phase Message Templates

| Phase | Start Message | Complete Message |
|:------|:--------------|:-----------------|
| `DRAFT` | "Starting QA plan draft generation" | "Draft generation completed" |
| `EVALUATE` | "Starting evaluation of QA plan" | "Evaluation completed" |
| `REFINE` | "Starting refinement of QA plan" | "Refinement completed" |
| `COMPLETED` | "Workflow completed" | "Workflow completed" |
