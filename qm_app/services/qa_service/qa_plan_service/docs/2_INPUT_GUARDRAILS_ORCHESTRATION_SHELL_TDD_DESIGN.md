# Stage 2: Input Guardrails & Orchestration Shell - TDD Design

> **Status**: 🔧 **IN PROGRESS**  
> **Last Updated**: 2026-01-25  
> **Parent**: [1_REFACTORED_IMPLEMENTATION_PLAN.md](./1_REFACTORED_IMPLEMENTATION_PLAN.md)

---

## 1. Objective

Create the entry point that filters requests using lightweight guardrails and manages the high-level workflow orchestration for the QA Plan generation pipeline.

**Key Goals:**

1. **Input Guardrails**: Lightweight validation to filter irrelevant/malicious requests before expensive processing
2. **Orchestration Shell**: Define the main workflow (Guardrail → Draft → Eval → Publish)
3. **Streaming Infrastructure**: Support real-time event streaming to UI

---

## 2. Scope

### 2.1 In Scope

| Item                           | Description                                          |
| :----------------------------- | :--------------------------------------------------- |
| Work Relevance Guardrail       | Fast LLM check for MicroStrategy/QA relevance        |
| Guardrail Agent Config         | Add `guardrail` model to `agent_models` in config    |
| Guardrail Output Models        | Pydantic output models for guardrail results         |
| Guardrail Agent Implementation | `@input_guardrail` decorator using OpenAI Agents SDK |
| Orchestrator Shell             | `QAPlanOrchestrator` class with state management     |
| Streaming Infrastructure       | Event streaming support via `Runner.run_streamed()`  |
| Configuration Updates          | Add guardrail model to existing AgentModelsConfig    |
| Test Updates                   | Update existing tests to include guardrail model     |

### 2.2 Out of Scope

- Draft Agent implementation (Stage 3)
- Evaluation Agent implementation (Stage 4)
- Publish Agent implementation (Stage 5)
- Session persistence integration (existing - reuse)

---

## 3. Architecture

### 3.1 Component Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                          User Request                                │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     QAPlanOrchestrator                               │
│  ┌────────────────────────────────────────────────────────────────┐ │
│  │                    Input Guardrails Layer                       │ │
│  │  ┌──────────────────────────────────────────────────────────┐  │ │
│  │  │  work_relevance_guardrail (via @input_guardrail)         │  │ │
│  │  │  - Model: gpt-4o-mini (fast, cheap)                      │  │ │
│  │  │  - Output: WorkRelevanceOutput (is_relevant, reasoning)  │  │ │
│  │  └──────────────────────────────────────────────────────────┘  │ │
│  └────────────────────────────────────────────────────────────────┘ │
│                                │                                     │
│              Pass ─────────────┼───────────── Fail                   │
│                ▼               │               ▼                     │
│  ┌─────────────────────┐       │     ┌─────────────────────┐        │
│  │   process_request() │       │     │ Return Rejection    │        │
│  │   - Draft Phase     │       │     │ (Polite message)    │        │
│  │   - Eval Phase      │       │     └─────────────────────┘        │
│  │   - Refine Phase    │       │                                     │
│  │   - Publish Phase   │       │                                     │
│  └─────────────────────┘       │                                     │
└─────────────────────────────────────────────────────────────────────┘
```

### 3.2 Data Flow

```
UserInput (str)
    │
    ▼
┌─────────────────────────────────┐
│ work_relevance_guardrail        │
│ (OpenAI Agents SDK guardrail)   │
└─────────────────────────────────┘
    │
    ▼
WorkRelevanceOutput
    │
    ├── is_relevant: True ─────────────► Continue to DraftAgent
    │
    └── is_relevant: False ────────────► GuardrailRejection
                                           (reasoning, refusal_message)
```

---

## 4. Data Models

### 4.1 WorkRelevanceOutput (Pydantic - LLM Output)

```python
# qa_plan_service/models/guardrail.py

from pydantic import BaseModel, Field


class WorkRelevanceOutput(BaseModel):
    """
    Output from work relevance guardrail check.

    Uses Pydantic because it's an LLM output type (OpenAI Agents SDK structured output).
    """
    is_relevant: bool = Field(
        ...,
        description="True if input is related to MicroStrategy QA/Dev work"
    )
    reasoning: str = Field(
        ...,
        description="Brief explanation of the relevance decision"
    )
    confidence: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Confidence score (0.0 to 1.0)"
    )


class GuardrailRejection(BaseModel):
    """
    Response when guardrail rejects the request.

    Provides a polite refusal with context for the user.
    """
    rejected: bool = Field(default=True)
    reasoning: str = Field(..., description="Why the request was rejected")
    refusal_message: str = Field(
        ...,
        description="User-friendly message explaining the service scope"
    )
```

### 4.2 OrchestratorPhase (Enum)

```python
# qa_plan_service/orchestration/types.py

from enum import Enum, auto


class OrchestratorPhase(Enum):
    """Current phase in the QA Plan orchestration pipeline."""
    GUARDRAIL = auto()  # Validating input
    DRAFT = auto()       # Generating initial plan
    EVALUATE = auto()    # Critiquing the plan
    REFINE = auto()      # Applying feedback
    PUBLISH = auto()     # Publishing to Confluence
    COMPLETED = auto()   # Pipeline finished
    REJECTED = auto()    # Guardrail rejected
```

### 4.3 OrchestratorState (Dataclass - Internal)

```python
# qa_plan_service/orchestration/types.py

from dataclasses import dataclass, field
from typing import Optional
from datetime import datetime


@dataclass(frozen=True)
class OrchestratorState:
    """
    Immutable state snapshot for the orchestrator.

    Uses dataclass (not Pydantic) because it's internal configuration,
    not exposed to LLM or external APIs.
    """
    session_id: str
    phase: OrchestratorPhase
    started_at: datetime = field(default_factory=datetime.utcnow)
    draft_artifact_path: Optional[str] = None
    eval_artifact_path: Optional[str] = None
    error_message: Optional[str] = None
```

### 4.4 Updated AgentModelsConfig (Add Guardrail)

```python
# qa_plan_service/config/mcp_config.py (existing file - MODIFY)

@dataclass(frozen=True)
class AgentModelsConfig:
    """
    LLM model IDs for each agent role.

    UPDATED: Added 'guardrail' field for Stage 2.
    """
    guardrail: str  # NEW: e.g., "gpt-4o-mini" (fast, cheap)
    draft: str      # e.g., "claude-sonnet-4.5"
    eval: str       # e.g., "gpt-5.2"
    refactor: str   # e.g., "gpt-5.2"
    publish: str    # e.g., "gpt-4o"

    @classmethod
    def from_dict(cls, data: dict) -> "AgentModelsConfig":
        return cls(
            guardrail=data.get("guardrail", "gpt-4o-mini"),  # NEW
            draft=data.get("draft", "gpt-4o"),
            eval=data.get("eval", "gpt-4o-mini"),
            refactor=data.get("refactor", "gpt-4o"),
            publish=data.get("publish", "gpt-4o-mini"),
        )
```

---

## 5. YAML Configuration Updates

### 5.1 Update to `config/qa_plan_service.yaml`

```yaml
qa_plan:
  # Agent Model Configuration (Stage 1.1 + Stage 2.1)
  agent_models:
    guardrail: "gpt-4o-mini" # NEW: Fast, lightweight for guardrail checks
    draft: "claude-sonnet-4.5"
    eval: "gpt-5.2"
    refactor: "gpt-5.2"
    publish: "gpt-4o"
```

---

## 6. Implementation Plan

### 6.1 File Changes

| File                                    | Action | Description                                  |
| :-------------------------------------- | :----- | :------------------------------------------- |
| `config/qa_plan_service.yaml`           | Modify | Add `guardrail` to `agent_models`            |
| `config/mcp_config.py`                  | Modify | Add `guardrail` field to `AgentModelsConfig` |
| `models/guardrail.py`                   | Create | Pydantic models for guardrail output         |
| `orchestration/types.py`                | Create | Enums and dataclasses for orchestrator       |
| `agents/work_relevance_guardrail.py`    | Create | Guardrail implementation                     |
| `orchestration/qa_plan_orchestrator.py` | Create | Main orchestrator shell                      |
| `tests/test_mcp_config.py`              | Modify | Add tests for guardrail model config         |
| `tests/test_guardrail.py`               | Create | Unit tests for guardrail                     |
| `tests/test_orchestrator.py`            | Create | Unit tests for orchestrator                  |

### 6.2 Directory Structure

```
qa_plan_service/
├── agents/
│   ├── __init__.py
│   ├── intent_agent.py              # Existing
│   └── work_relevance_guardrail.py  # NEW
├── config/
│   ├── __init__.py
│   ├── mcp_config.py                # MODIFY (add guardrail field)
│   └── qa_plan_config.py            # Existing
├── models/
│   ├── __init__.py
│   ├── intent.py                    # Existing
│   └── guardrail.py                 # NEW
├── orchestration/
│   ├── __init__.py
│   ├── types.py                     # NEW
│   └── qa_plan_orchestrator.py      # NEW
└── tests/
    ├── test_mcp_config.py           # MODIFY
    ├── test_guardrail.py            # NEW
    └── test_orchestrator.py         # NEW
```

---

## 7. Skeleton Implementation

### 7.1 Guardrail Models (`models/guardrail.py`)

```python
"""
Guardrail Output Models for QA Plan Service.

Pydantic models for LLM-facing guardrail outputs.
Following code style: Pydantic for LLM/API, dataclass for internal config.

Design Reference: docs/2_INPUT_GUARDRAILS_ORCHESTRATION_SHELL_TDD_DESIGN.md
"""

from pydantic import BaseModel, Field


class WorkRelevanceOutput(BaseModel):
    """
    Output from work relevance guardrail check.

    Used as structured output type for OpenAI Agents SDK guardrail agent.
    """
    is_relevant: bool = Field(
        ...,
        description="True if input is related to MicroStrategy QA/Dev work"
    )
    reasoning: str = Field(
        ...,
        description="Brief explanation of the relevance decision"
    )
    confidence: float = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Confidence score (0.0 to 1.0)"
    )


class GuardrailRejection(BaseModel):
    """
    Response when guardrail rejects the request.
    """
    rejected: bool = Field(default=True)
    reasoning: str = Field(..., description="Why the request was rejected")
    refusal_message: str = Field(
        ...,
        description="User-friendly message explaining the service scope"
    )

    @classmethod
    def from_work_relevance(cls, output: WorkRelevanceOutput) -> "GuardrailRejection":
        """Create rejection from WorkRelevanceOutput."""
        return cls(
            rejected=True,
            reasoning=output.reasoning,
            refusal_message=(
                "I'm sorry, but I can only help with MicroStrategy software development "
                "and Quality Assurance tasks. Your request appears to be outside this scope. "
                "Please provide a Jira ticket, GitHub PR, or Confluence page related to "
                "MicroStrategy work."
            )
        )
```

### 7.2 Work Relevance Guardrail (`agents/work_relevance_guardrail.py`)

```python
"""
Work Relevance Guardrail for QA Plan Service.

Implements @input_guardrail pattern from OpenAI Agents SDK to filter
irrelevant requests before expensive processing.

Design Reference: docs/2_INPUT_GUARDRAILS_ORCHESTRATION_SHELL_TDD_DESIGN.md
Spike Reference: docs/spike/input_gardrails.py
"""

from typing import List, Union

from agents import (
    Agent,
    GuardrailFunctionOutput,
    RunContextWrapper,
    Runner,
    TResponseInputItem,
    input_guardrail,
)
from pydantic import BaseModel

from qm_app.services.qa_service.qa_plan_service.config.mcp_config import (
    AgentModelsConfig,
)
from qm_app.services.qa_service.qa_plan_service.models.guardrail import (
    WorkRelevanceOutput,
)
from qm_app.services.shared.openai_client_setup import ensure_openai_client_initialized
from qm_app.utils.logger import app_logger as logger



# =============================================================================
# Guardrail Agent Configuration
# =============================================================================

GUARDRAIL_PROMPT = """You are a work relevance filter for a QA Plan generation system.

Your ONLY job is to determine if the user's input is related to:
1. MicroStrategy software development
2. Quality Assurance (QA) tasks
3. Test planning for software features
4. Jira tickets, GitHub PRs, or Confluence pages about software work

Relevant examples:
- "Generate QA plan for ticket MSTR-12345"
- "Help me create test cases for the new dashboard feature"
- "Review the PR at github.com/microstrategy/repo/pull/100"
- "Create a QA plan based on the design doc in Confluence"

NOT relevant examples:
- "Write a poem about clouds"
- "Help me solve this math equation: 2x + 3 = 11"
- "What's the weather today?"
- "Tell me a joke"

Be STRICT: If the request is not clearly about software QA/Dev, mark is_relevant=False.
"""


def create_guardrail_agent(model: str) -> Agent[WorkRelevanceOutput]:
    """
    Create the guardrail check agent.

    Pure factory function - no side effects.

    Args:
        model: LLM model ID (e.g., "gpt-4o-mini")

    Returns:
        Configured Agent with WorkRelevanceOutput type
    """
    ensure_openai_client_initialized()

    return Agent(
        name="WorkRelevanceGuardrail",
        instructions=GUARDRAIL_PROMPT,
        model=model,
        output_type=WorkRelevanceOutput,
    )


# =============================================================================
# Input Guardrail Decorator Function
# =============================================================================


def create_work_relevance_guardrail(
    agent_models_config: AgentModelsConfig,
):
    """
    Factory that creates an input guardrail function.

    Uses closure to capture configuration without global state.

    Args:
        agent_models_config: Configuration containing guardrail model ID

    Returns:
        Decorated guardrail function compatible with OpenAI Agents SDK
    """
    guardrail_agent = create_guardrail_agent(agent_models_config.guardrail)

    @input_guardrail
    async def work_relevance_guardrail(
        ctx: RunContextWrapper[None],
        agent: Agent,
        input: Union[str, List[TResponseInputItem]],
    ) -> GuardrailFunctionOutput:
        """
        Check if user input is relevant to MicroStrategy QA/Dev work.

        Args:
            ctx: Runner context wrapper
            agent: The main agent (not the guardrail agent)
            input: User input (string or message list)

        Returns:
            GuardrailFunctionOutput with tripwire_triggered=True if irrelevant
        """
        logger.debug("Running work relevance guardrail check")

        result = await Runner.run(guardrail_agent, input, context=ctx.context)
        output: WorkRelevanceOutput = result.final_output

        logger.info(
            "Work relevance check completed",
            is_relevant=output.is_relevant,
            confidence=output.confidence,
            reasoning=output.reasoning[:100],  # Truncate for logging
        )

        return GuardrailFunctionOutput(
            output_info=output,
            tripwire_triggered=not output.is_relevant,  # Trip if NOT relevant
        )

    return work_relevance_guardrail


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "WorkRelevanceOutput",
    "create_guardrail_agent",
    "create_work_relevance_guardrail",
    "GUARDRAIL_PROMPT",
]
```

### 7.3 Orchestrator Types (`orchestration/types.py`)

```python
"""
Orchestrator Types and State Models.

Dataclasses for internal orchestration state (not LLM-facing).

Design Reference: docs/2_INPUT_GUARDRAILS_ORCHESTRATION_SHELL_TDD_DESIGN.md
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto
from typing import Optional


class OrchestratorPhase(Enum):
    """Current phase in the QA Plan orchestration pipeline."""
    GUARDRAIL = auto()
    DRAFT = auto()
    EVALUATE = auto()
    REFINE = auto()
    PUBLISH = auto()
    COMPLETED = auto()
    REJECTED = auto()


@dataclass(frozen=True)
class OrchestratorState:
    """
    Immutable state snapshot for the orchestrator.

    Uses dataclass for internal configuration (not Pydantic).
    Frozen for immutability - state transitions create new instances.
    """
    session_id: str
    phase: OrchestratorPhase
    started_at: datetime = field(default_factory=datetime.utcnow)
    draft_artifact_path: Optional[str] = None
    eval_artifact_path: Optional[str] = None
    error_message: Optional[str] = None

    def with_phase(self, new_phase: OrchestratorPhase) -> "OrchestratorState":
        """Create new state with updated phase (functional update)."""
        return OrchestratorState(
            session_id=self.session_id,
            phase=new_phase,
            started_at=self.started_at,
            draft_artifact_path=self.draft_artifact_path,
            eval_artifact_path=self.eval_artifact_path,
            error_message=self.error_message,
        )

    def with_draft(self, artifact_path: str) -> "OrchestratorState":
        """Create new state with draft artifact path set."""
        return OrchestratorState(
            session_id=self.session_id,
            phase=self.phase,
            started_at=self.started_at,
            draft_artifact_path=artifact_path,
            eval_artifact_path=self.eval_artifact_path,
            error_message=self.error_message,
        )

    def with_error(self, message: str) -> "OrchestratorState":
        """Create new state with error message."""
        return OrchestratorState(
            session_id=self.session_id,
            phase=OrchestratorPhase.REJECTED,
            started_at=self.started_at,
            draft_artifact_path=self.draft_artifact_path,
            eval_artifact_path=self.eval_artifact_path,
            error_message=message,
        )
```

### 7.4 QA Plan Orchestrator Shell (`orchestration/qa_plan_orchestrator.py`)

```python
"""
QA Plan Orchestrator - Main Pipeline Controller.

Manages the high-level workflow: Guardrail → Draft → Eval → Refine → Publish.
This is the "shell" that will be filled in during subsequent stages.

Design Reference: docs/2_INPUT_GUARDRAILS_ORCHESTRATION_SHELL_TDD_DESIGN.md
"""

import uuid
from typing import Optional, Union

from agents import Agent, InputGuardrailTripwireTriggered, Runner

from qm_app.services.qa_service.qa_plan_service.agents.work_relevance_guardrail import (
    create_work_relevance_guardrail,
)
from qm_app.services.qa_service.qa_plan_service.config.mcp_config import (
    AgentModelsConfig,
    MCPConfig,
)
from qm_app.services.qa_service.qa_plan_service.models.guardrail import (
    GuardrailRejection,
    WorkRelevanceOutput,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.types import (
    OrchestratorPhase,
    OrchestratorState,
)
from qm_app.services.shared.openai_client_setup import ensure_openai_client_initialized
from qm_app.utils.logger import LoggerManager
from qm_app.utils.retry import api_retry
from qm_app.utils.circuit_breaker import async_circuit_breaker, openai_breaker

logger = LoggerManager.get_logger(__name__)


# =============================================================================
# Result Types
# =============================================================================


class OrchestratorResult:
    """
    Result from orchestrator processing.

    Wraps either success (plan) or failure (rejection) outcomes.
    """

    def __init__(
        self,
        state: OrchestratorState,
        rejection: Optional[GuardrailRejection] = None,
        plan_content: Optional[str] = None,
    ):
        self.state = state
        self.rejection = rejection
        self.plan_content = plan_content

    @property
    def is_rejected(self) -> bool:
        """Check if request was rejected by guardrail."""
        return self.rejection is not None

    @property
    def is_successful(self) -> bool:
        """Check if processing completed successfully."""
        return self.state.phase == OrchestratorPhase.COMPLETED


# =============================================================================
# Orchestrator Class
# =============================================================================


class QAPlanOrchestrator:
    """
    Main orchestrator for QA Plan generation pipeline.

    Manages the workflow: Guardrail → Draft → Eval → Refine → Publish.
    Uses immutable state transitions for predictable behavior.
    """

    def __init__(
        self,
        mcp_config: MCPConfig,
        session_id: Optional[str] = None,
    ):
        """
        Initialize orchestrator with configuration.

        Args:
            mcp_config: MCP and agent model configuration
            session_id: Optional session ID (generates UUID if not provided)
        """
        self._mcp_config = mcp_config
        self._session_id = session_id or str(uuid.uuid4())
        self._state = OrchestratorState(
            session_id=self._session_id,
            phase=OrchestratorPhase.GUARDRAIL,
        )

        # Create guardrail function with config
        self._guardrail = create_work_relevance_guardrail(
            self._mcp_config.agent_models
        )

        logger.info(
            "QAPlanOrchestrator initialized",
            session_id=self._session_id,
        )

    @property
    def state(self) -> OrchestratorState:
        """Current orchestrator state (read-only)."""
        return self._state

    @property
    def session_id(self) -> str:
        """Session ID for this orchestrator instance."""
        return self._session_id

    @async_circuit_breaker(openai_breaker)
    @api_retry
    async def process_request(
        self,
        user_input: str,
    ) -> OrchestratorResult:
        """
        Process a QA plan generation request.

        Main entry point for the pipeline. Runs through:
        1. Input Guardrail validation
        2. Draft generation (Stage 3 - placeholder)
        3. Evaluation (Stage 4 - placeholder)
        4. Publication (Stage 5 - placeholder)

        Args:
            user_input: User's request text

        Returns:
            OrchestratorResult with final state and outcome

        Raises:
            InputGuardrailTripwireTriggered: Captured internally, returns rejection
        """
        logger.info(
            "Processing QA plan request",
            session_id=self._session_id,
            input_length=len(user_input),
        )

        try:
            # Create the initial agent (Draft Agent placeholder) with input guardrails attached
            # TODO: The guardrail will run automatically before the agent processes the input
            draft_agent = Agent(
                name="QAPlanDraftAgent",
                instructions="You are a QA Plan generation agent. (Draft placeholder)",
                model=self._mcp_config.agent_models.draft,
                input_guardrails=[self._guardrail],
            )

            # TODO: Phase 1: Guardrail Check & Phase 2: Draft (Combined execution)
            # If guardrail fails, InputGuardrailTripwireTriggered will be raised
            await Runner.run(draft_agent, user_input)

            # If we get here, guardrail passed
            logger.info("Guardrail passed, proceeding to draft phase")
            self._state = self._state.with_phase(OrchestratorPhase.DRAFT)

            # TODO: Capture draft agent output in Stage 3
            # draft_result = result.final_output

            # For now, return successful completion placeholder
            self._state = self._state.with_phase(OrchestratorPhase.COMPLETED)

            return OrchestratorResult(
                state=self._state,
                plan_content="[Draft phase not yet implemented - Stage 3]",
            )

        except InputGuardrailTripwireTriggered as e:
            logger.info(
                "Guardrail rejected request",
                session_id=self._session_id,
                guardrail_result=str(e.guardrail_result),
            )

            # Extract the WorkRelevanceOutput from the tripwire
            output_info = e.guardrail_result.output.output_info
            if isinstance(output_info, WorkRelevanceOutput):
                rejection = GuardrailRejection.from_work_relevance(output_info)
            else:
                rejection = GuardrailRejection(
                    rejected=True,
                    reasoning="Request did not pass relevance check",
                    refusal_message="This request is outside the scope of QA Plan generation.",
                )

            self._state = self._state.with_phase(OrchestratorPhase.REJECTED)

            return OrchestratorResult(
                state=self._state,
                rejection=rejection,
            )

        except Exception as e:
            logger.error(
                "Orchestrator processing failed",
                session_id=self._session_id,
                error=str(e),
            )
            self._state = self._state.with_error(str(e))
            raise

    @async_circuit_breaker(openai_breaker)
    @api_retry
    async def process_request_stream(
        self,
        user_input: str,
    ):
        """
        Process a QA plan generation request with streaming output.

        Yields events/chunks as they are generated by the agents.
        Crucial for UI responsiveness during long-running plan generation.

        Args:
            user_input: User's request text

        Yields:
             Stream events (implementation dependent on Runner.run_streamed output)
        """
        logger.info(
            "Processing QA plan request (streaming)",
            session_id=self._session_id,
        )

        try:
            # Create the initial agent (Draft Agent placeholder)
            draft_agent = Agent(
                name="QAPlanDraftAgent",
                instructions="You are a QA Plan generation agent. (Draft placeholder)",
                model=self._mcp_config.agent_models.draft,
                input_guardrails=[self._guardrail],
            )

            # Use run_streamed for real-time output
            # Guardrails are checked at the start of the stream
            async for event in Runner.run_streamed(draft_agent, user_input):
                 # In a real impl, we might wrap/transform these events
                 yield event

            # After stream, update state
            logger.info("Streaming completed successfully")
            self._state = self._state.with_phase(OrchestratorPhase.COMPLETED)

        except InputGuardrailTripwireTriggered as e:
            # Handle guardrail rejection in stream
            logger.info("Guardrail rejected request (streaming)", session_id=self._session_id)
            self._state = self._state.with_phase(OrchestratorPhase.REJECTED)
            # Re-raise or yield a specific rejection event depending on UI contract
            raise

        except Exception as e:
            logger.error("Streaming failed", session_id=self._session_id, error=str(e))
            self._state = self._state.with_error(str(e))
            raise




# =============================================================================
# Factory Function
# =============================================================================


def create_orchestrator(
    config_service,
    session_id: Optional[str] = None,
) -> QAPlanOrchestrator:
    """
    Factory function to create QAPlanOrchestrator.

    Loads configuration from ConfigurationService and creates orchestrator.

    Args:
        config_service: ConfigurationService instance
        session_id: Optional session ID

    Returns:
        Configured QAPlanOrchestrator instance
    """
    mcp_config = MCPConfig.from_config(config_service)

    return QAPlanOrchestrator(
        mcp_config=mcp_config,
        session_id=session_id,
    )


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "QAPlanOrchestrator",
    "OrchestratorResult",
    "create_orchestrator",
]
```

---

## 8. Test Strategy

### 8.1 Unit Tests

| Test Case                                      | Type     | Description                                |
| :--------------------------------------------- | :------- | :----------------------------------------- |
| `test_work_relevance_output_valid`             | Happy    | Valid WorkRelevanceOutput creation         |
| `test_work_relevance_output_confidence_bounds` | Edge     | Confidence must be 0.0-1.0                 |
| `test_guardrail_rejection_from_output`         | Happy    | Create rejection from relevance output     |
| `test_agent_models_config_with_guardrail`      | Happy    | AgentModelsConfig includes guardrail       |
| `test_agent_models_config_guardrail_default`   | Edge     | Default guardrail model applied            |
| `test_orchestrator_state_immutability`         | Edge     | State transitions create new objects       |
| `test_orchestrator_phase_transitions`          | Happy    | Valid phase state machine                  |
| `test_create_guardrail_agent`                  | Happy    | Agent created with correct config          |
| `test_guardrail_passes_relevant_input`         | Happy    | Relevant input passes guardrail            |
| `test_guardrail_blocks_irrelevant_input`       | Negative | Irrelevant input triggers tripwire         |
| `test_orchestrator_process_request_passes`     | Happy    | Full pipeline with passing guardrail       |
| `test_orchestrator_process_request_stream`     | Happy    | Streaming pipeline yields events           |
| `test_orchestrator_process_request_rejected`   | Negative | Pipeline stops on guardrail failure        |
| `test_orchestrator_stream_rejection`           | Negative | Streaming pipeline handles rejection       |
| `test_orchestrator_resilience_retry`           | Negative | Retry on transient failures                |
| `test_orchestrator_circuit_breaker`            | Negative | Circuit breaker opens on repeated failures |

### 8.2 Integration Tests

| Test Case                            | Type  | Description                         |
| :----------------------------------- | :---- | :---------------------------------- |
| `test_orchestrator_with_real_config` | Happy | Load config from real YAML          |
| `test_guardrail_with_llm_call`       | Happy | Actual LLM guardrail check (mocked) |
| `test_full_pipeline_placeholder`     | Happy | End-to-end with placeholder stages  |

### 8.3 Test File Location

```
qa_plan_service/tests/
├── test_mcp_config.py           # MODIFY: Add guardrail tests
├── test_guardrail_models.py     # NEW
├── test_guardrail_agent.py      # NEW
├── test_orchestrator.py         # NEW
└── test_orchestrator_integration.py  # NEW
```

### 8.4 Test Skeleton

```python
# qa_plan_service/tests/test_guardrail_models.py
"""Unit tests for guardrail Pydantic models."""

import pytest
from pydantic import ValidationError

from qm_app.services.qa_service.qa_plan_service.models.guardrail import (
    WorkRelevanceOutput,
    GuardrailRejection,
)


class TestWorkRelevanceOutput:
    """Tests for WorkRelevanceOutput Pydantic model."""

    def test_valid_creation(self):
        """Happy path: Valid model creation."""
        output = WorkRelevanceOutput(
            is_relevant=True,
            reasoning="Contains Jira ticket reference",
        )
        assert output.is_relevant is True
        assert output.confidence == 1.0  # default

    def test_confidence_bounds(self):
        """Edge: Confidence must be 0.0 to 1.0."""
        with pytest.raises(ValidationError):
            WorkRelevanceOutput(
                is_relevant=True,
                reasoning="test",
                confidence=1.5,  # Invalid
            )

    def test_required_fields(self):
        """Negative: Required fields must be provided."""
        with pytest.raises(ValidationError):
            WorkRelevanceOutput()  # Missing required fields


class TestGuardrailRejection:
    """Tests for GuardrailRejection Pydantic model."""

    def test_from_work_relevance(self):
        """Happy path: Create rejection from WorkRelevanceOutput."""
        output = WorkRelevanceOutput(
            is_relevant=False,
            reasoning="Not related to QA work",
        )
        rejection = GuardrailRejection.from_work_relevance(output)

        assert rejection.rejected is True
        assert rejection.reasoning == "Not related to QA work"
        assert "MicroStrategy" in rejection.refusal_message
```

```python
# qa_plan_service/tests/test_guardrail_agent.py
"""Unit tests for work relevance guardrail agent."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from qm_app.services.qa_service.qa_plan_service.agents.work_relevance_guardrail import (
    create_guardrail_agent,
    create_work_relevance_guardrail,
    GUARDRAIL_PROMPT,
)
from qm_app.services.qa_service.qa_plan_service.config.mcp_config import (
    AgentModelsConfig,
)


class TestCreateGuardrailAgent:
    """Tests for guardrail agent factory."""

    @patch('qm_app.services.qa_service.qa_plan_service.agents.work_relevance_guardrail.ensure_openai_client_initialized')
    def test_creates_agent_with_correct_model(self, mock_init):
        """Happy path: Agent created with specified model."""
        agent = create_guardrail_agent("gpt-4o-mini")

        assert agent.name == "WorkRelevanceGuardrail"
        assert agent.model == "gpt-4o-mini"

    def test_guardrail_prompt_contains_keywords(self):
        """Verify prompt contains key relevance keywords."""
        assert "MicroStrategy" in GUARDRAIL_PROMPT
        assert "Quality Assurance" in GUARDRAIL_PROMPT
        assert "is_relevant=False" in GUARDRAIL_PROMPT


class TestCreateWorkRelevanceGuardrail:
    """Tests for guardrail factory function."""

    def test_returns_decorated_function(self):
        """Happy path: Factory returns callable guardrail."""
        config = AgentModelsConfig(
            guardrail="gpt-4o-mini",
            draft="gpt-4o",
            eval="gpt-4o-mini",
            refactor="gpt-4o",
            publish="gpt-4o-mini",
        )

        with patch('qm_app.services.qa_service.qa_plan_service.agents.work_relevance_guardrail.ensure_openai_client_initialized'):
            guardrail = create_work_relevance_guardrail(config)

        assert callable(guardrail)
```

```python
# qa_plan_service/tests/test_orchestrator.py
"""Unit tests for QAPlanOrchestrator."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from qm_app.services.qa_service.qa_plan_service.orchestration.qa_plan_orchestrator import (
    QAPlanOrchestrator,
    OrchestratorResult,
    create_orchestrator,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.types import (
    OrchestratorPhase,
    OrchestratorState,
)
from qm_app.services.qa_service.qa_plan_service.config.mcp_config import (
    MCPConfig,
    MCPServerConfig,
    AgentModelsConfig,
)


class TestOrchestratorState:
    """Tests for OrchestratorState dataclass."""

    def test_immutability(self):
        """Edge: State should be frozen."""
        state = OrchestratorState(
            session_id="test-123",
            phase=OrchestratorPhase.GUARDRAIL,
        )

        with pytest.raises(AttributeError):
            state.phase = OrchestratorPhase.DRAFT

    def test_with_phase_creates_new_state(self):
        """Happy path: Phase transition creates new instance."""
        state1 = OrchestratorState(
            session_id="test-123",
            phase=OrchestratorPhase.GUARDRAIL,
        )
        state2 = state1.with_phase(OrchestratorPhase.DRAFT)

        assert state1.phase == OrchestratorPhase.GUARDRAIL
        assert state2.phase == OrchestratorPhase.DRAFT
        assert state1 is not state2


class TestQAPlanOrchestrator:
    """Tests for QAPlanOrchestrator class."""

    def _create_mock_config(self) -> MCPConfig:
        """Create mock MCPConfig for testing."""
        return MCPConfig(
            atlassian=MCPServerConfig(
                name="atlassian",
                command="uvx",
                args=(),
                env_keys=(),
            ),
            github=MCPServerConfig(
                name="github",
                command="github-mcp-server",
                args=(),
                env_keys=(),
            ),
            agent_models=AgentModelsConfig(
                guardrail="gpt-4o-mini",
                draft="gpt-4o",
                eval="gpt-4o-mini",
                refactor="gpt-4o",
                publish="gpt-4o-mini",
            ),
        )

    def test_initialization(self):
        """Happy path: Orchestrator initializes correctly."""
        config = self._create_mock_config()

        with patch('qm_app.services.qa_service.qa_plan_service.agents.work_relevance_guardrail.ensure_openai_client_initialized'):
            orchestrator = QAPlanOrchestrator(config, session_id="test-123")

        assert orchestrator.session_id == "test-123"
        assert orchestrator.state.phase == OrchestratorPhase.GUARDRAIL

    def test_generates_session_id_if_not_provided(self):
        """Happy path: Auto-generates UUID if no session_id."""
        config = self._create_mock_config()

        with patch('qm_app.services.qa_service.qa_plan_service.agents.work_relevance_guardrail.ensure_openai_client_initialized'):
            orchestrator = QAPlanOrchestrator(config)

        assert orchestrator.session_id is not None
        assert len(orchestrator.session_id) == 36  # UUID format


class TestOrchestratorResult:
    """Tests for OrchestratorResult wrapper."""

    def test_is_rejected(self):
        """Happy path: Detects rejection."""
        from qm_app.services.qa_service.qa_plan_service.models.guardrail import (
            GuardrailRejection,
        )

        state = OrchestratorState(
            session_id="test",
            phase=OrchestratorPhase.REJECTED,
        )
        rejection = GuardrailRejection(
            rejected=True,
            reasoning="test",
            refusal_message="test",
        )
        result = OrchestratorResult(state=state, rejection=rejection)

        assert result.is_rejected is True
        assert result.is_successful is False
```

---

## 9. Cross-Cutting Concerns

### 9.1 Logging Strategy

```python
from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)

# Log guardrail check
logger.info(
    "Work relevance check completed",
    is_relevant=output.is_relevant,
    confidence=output.confidence,
    session_id=session_id,
)

# Log orchestrator phase transitions
logger.info(
    "Orchestrator phase transition",
    session_id=self._session_id,
    from_phase=old_phase.name,
    to_phase=new_phase.name,
)
```

### 9.2 Cache Strategy

**Not applicable** for guardrail checks - each request must be evaluated fresh for security reasons. Caching guardrail results could lead to bypass attacks.

### 9.3 Resilience Strategy

```python
from qm_app.utils.retry import api_retry
from qm_app.utils.circuit_breaker import async_circuit_breaker, openai_breaker

@async_circuit_breaker(openai_breaker)
@api_retry
async def process_request(self, user_input: str) -> OrchestratorResult:
    """
    Resilience features:
    - Circuit breaker: Prevents cascade failures when OpenAI is down
    - Retry: Exponential backoff for transient failures
    """
    ...
```

### 9.4 Configuration Strategy

Uses existing ConfigurationService pattern with frozen dataclasses:

```python
# Load via ConfigurationService
from qm_app.services.configuration_service import get_config_service

config_service = get_config_service()
mcp_config = MCPConfig.from_config(config_service)

# Access guardrail model
model = mcp_config.agent_models.guardrail  # "gpt-4o-mini"
```

---

## 10. Verification

### 10.1 Automated Tests

```bash
# Run unit tests
pytest qm_app/services/qa_service/qa_plan_service/tests/test_guardrail_models.py -v
pytest qm_app/services/qa_service/qa_plan_service/tests/test_guardrail_agent.py -v
pytest qm_app/services/qa_service/qa_plan_service/tests/test_orchestrator.py -v
pytest qm_app/services/qa_service/qa_plan_service/tests/test_mcp_config.py -v

# Run all stage 2 tests
pytest qm_app/services/qa_service/qa_plan_service/tests/test_*guardrail*.py -v
pytest qm_app/services/qa_service/qa_plan_service/tests/test_orchestrator*.py -v
```

### 10.2 Manual Verification

```python
# In Python REPL or debug script
import asyncio
from qm_app.services.configuration_service import get_config_service
from qm_app.services.qa_service.qa_plan_service.orchestration.qa_plan_orchestrator import (
    create_orchestrator,
)

async def test_orchestrator():
    config_service = get_config_service()
    orchestrator = create_orchestrator(config_service)

    # Test relevant input
    result = await orchestrator.process_request(
        "Generate QA plan for ticket MSTR-12345"
    )
    print(f"Relevant input: rejected={result.is_rejected}")

    # Test irrelevant input
    orchestrator2 = create_orchestrator(config_service)
    result2 = await orchestrator2.process_request(
        "Write me a poem about clouds"
    )
    print(f"Irrelevant input: rejected={result2.is_rejected}")
    if result2.rejection:
        print(f"Rejection: {result2.rejection.refusal_message}")

asyncio.run(test_orchestrator())
```

---

## 11. Dependencies

| Dependency                         | Type     | Notes                                    |
| :--------------------------------- | :------- | :--------------------------------------- |
| `agents` (OpenAI Agents SDK)       | External | `@input_guardrail`, `Agent`, `Runner`    |
| `ConfigurationService`             | Existing | YAML loading                             |
| `MCPConfig`                        | Existing | Configuration dataclass (to be modified) |
| `app_logger` / `LoggerManager`     | Existing | Logging                                  |
| `api_retry`                        | Existing | Retry decorator                          |
| `async_circuit_breaker`            | Existing | Circuit breaker                          |
| `openai_breaker`                   | Existing | Shared circuit breaker instance          |
| `ensure_openai_client_initialized` | Existing | OpenAI client setup                      |

---

## 12. Open Questions

- [x] Should guardrail results be cached? **NO** - Security concern, each request must be fresh
- [ ] What is the confidence threshold for borderline cases?
- [ ] Should we log rejected requests for analysis?
- [ ] Rate limiting for repeated guardrail failures from same source?

---

## 13. Acceptance Criteria

- [x] `config/qa_plan_service.yaml` contains `guardrail` in `agent_models`
- [x] `AgentModelsConfig` includes `guardrail` field with default
- [x] All existing tests pass after adding guardrail field
- [x] New guardrail model tests pass
- [x] `WorkRelevanceOutput` and `GuardrailRejection` models defined
- [x] `work_relevance_guardrail` agent implemented using `@input_guardrail`
- [x] `QAPlanOrchestrator` shell implemented with guardrail integration
- [x] Logging integrated for guardrail decisions
- [x] Resilience patterns (retry, circuit breaker) applied

---

## 14. Implementation Status

> **Status**: ✅ **COMPLETE**  
> **Started**: 2026-01-25
> **Completed**: 2026-01-25

### Files to Create/Modify

| File                                    | Action | Status                                   |
| :-------------------------------------- | :----- | :--------------------------------------- |
| `config/qa_plan_service.yaml`           | Modify | ✅ Add `guardrail` to `agent_models`     |
| `config/mcp_config.py`                  | Modify | ✅ Add `guardrail` field                 |
| `models/guardrail.py`                   | Create | ✅ Pydantic output models                |
| `orchestration/types.py`                | Create | ✅ State enums and dataclasses           |
| `agents/work_relevance_guardrail.py`    | Create | ✅ Guardrail implementation              |
| `orchestration/qa_plan_orchestrator.py` | Create | ✅ Orchestrator shell                    |
| `tests/test_mcp_config.py`              | Modify | ✅ Add guardrail tests                   |
| `tests/test_guardrail_models.py`        | Create | ✅ Model tests (17 tests passing)        |
| `tests/test_guardrail_agent.py`         | Create | ✅ Agent tests (17 tests passing)        |
| `tests/test_orchestrator.py`            | Create | ✅ Orchestrator tests (20 tests passing) |
