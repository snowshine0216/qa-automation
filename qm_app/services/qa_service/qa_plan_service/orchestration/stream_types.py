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
