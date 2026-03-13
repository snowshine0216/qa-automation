# Stage 6: Orchestrator Refactoring - TDD Design

> **Status**: ✅ **IMPLEMENTED**  
> **Last Updated**: 2026-01-26  
> **Parent**: [1_REFACTORED_IMPLEMENTATION_PLAN.md](./1_REFACTORED_IMPLEMENTATION_PLAN.md)  
> **Related**: [5_EVALUATION_REFINEMENT_TDD_DESIGN.md](./5_EVALUATION_REFINEMENT_TDD_DESIGN.md)

---

## 1. Objective

Refactor `QAPlanOrchestrator` to consolidate the full workflow (Draft → Evaluation → Refactor) into `process_request` and `process_request_stream`, eliminating the redundant `process_full_workflow` method while ensuring proper resource cleanup via `dispose_engine`.

**Key Goals:**

1. **Eliminate Redundancy**: Remove `process_full_workflow` method, integrate its logic into `process_request`
2. **Unified Entry Points**: `process_request` for async execution, `process_request_stream` for streaming
3. **Consistent Resource Management**: Ensure `dispose_engine` is called exactly once at the end of any workflow
4. **Functional Pipeline Design**: Decompose workflow into composable, testable phases

---

## 2. Problem Analysis

### 2.1 Current Issues

| Issue | Description | Impact |
|:------|:------------|:-------|
| **Redundant Method** | `process_full_workflow` duplicates orchestration logic | Code duplication, maintenance burden |
| **Inconsistent Behavior** | `process_request` only runs Draft, `process_full_workflow` runs full pipeline | Confusing API contract |
| **Incomplete Streaming** | `process_request_stream` only handles Draft phase | Users can't stream full workflow |
| **MCP Context Duplication** | Both methods create MCP contexts independently | DRY violation |
| **Session Handling** | `process_request` doesn't use shared session for cross-agent memory | Inconsistent memory behavior |

### 2.2 Current Code Structure (Lines 271-545)

```python
# Current: THREE methods with overlapping responsibilities
class QAPlanOrchestrator:
    async def process_request(self, user_input: str) -> OrchestratorResult:
        # Only runs Draft phase, disposes engine
        ...
    
    async def process_full_workflow(self, user_input: str) -> OrchestratorResult:
        # Runs Draft → Eval → Refactor, disposes engine
        ...
    
    async def process_request_stream(self, user_input: str):
        # Only streams Draft phase, disposes engine
        ...
```

### 2.3 Desired State

```python
# Target: TWO methods with clear responsibilities
class QAPlanOrchestrator:
    async def process_request(
        self,
        user_input: str,
    ) -> OrchestratorResult:
        # Unified entry point: Guardrail -> Draft -> Eval -> Refactor
        # Disposes engine at the end
        ...
    
    async def process_request_stream(
        self,
        user_input: str,
    ):  # AsyncIterator
        # Same workflow as process_request, but streaming
        # Disposes engine at the end
        ...
```

---

## 3. Architecture

### 3.1 Refactored Component Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                     QAPlanOrchestrator                               │
│  ┌────────────────────────────────────────────────────────────────┐ │
│  │                    Public API (Entry Points)                    │ │
│  │  ┌──────────────────────┐  ┌───────────────────────────────┐  │ │
│  │  │   process_request()  │  │   process_request_stream()    │  │ │
│  │  │   (async -> Result)  │  │   (AsyncIterator -> Events)   │  │ │
│  │  └────────────┬─────────┘  └──────────────┬────────────────┘  │ │
│  │               │                            │                   │ │
│  │               ▼                            ▼                   │ │
│  │  ┌────────────────────────────────────────────────────────┐   │ │
│  │  │              _execute_workflow_phases()                │   │ │
│  │  │  (Core Pipeline Execution - Shared Logic)              │   │ │
│  │  └────────────────────────────────────────────────────────┘   │ │
│  │               │                                                │ │
│  │               ▼                                                │ │
│  │  ┌────────────────────────────────────────────────────────┐   │ │
│  │  │              Workflow Phases (Composable)              │   │ │
│  │  │  ┌───────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐ │   │ │
│  │  │  │_run_draft │→│_run_eval │→│_run_refine│→│ COMPLETE │ │   │ │
│  │  │  └───────────┘ └──────────┘ └──────────┘ └──────────┘ │   │ │
│  │  └────────────────────────────────────────────────────────┘   │ │
│  │               │                                                │ │
│  │               ▼                                                │ │
│  │  ┌────────────────────────────────────────────────────────┐   │ │
│  │  │              finally: _dispose_engine()                │   │ │
│  │  │              (Resource Cleanup - ALWAYS called)        │   │ │
│  │  └────────────────────────────────────────────────────────┘   │ │
│  └────────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────────┘
```

### 3.2 Data Flow

```
┌──────────────────────────────────────────────────────────────────────────┐
│ Entry: process_request(user_input)                                    │
└────────────────────────────────┬─────────────────────────────────────────┘
                                 │
                                 ▼
┌──────────────────────────────────────────────────────────────────────────┐
│ Create Shared Resources:                                                  │
│  - session = create_agent_session(session_id)                            │
│  - async with _create_mcp_context() as mcp_servers                       │
└────────────────────────────────┬─────────────────────────────────────────┘
                                 │
        ┌────────────────────────┼────────────────────────┐
        ▼                        │                        ▼
      [Success]                  │                [Error/Exception]
        │                        │                        │
        ▼                        │                        │
        │     ┌─────────────────────────────────────┐     │
        │     │ Phase 1: _run_draft_phase()         │     │
        │     │   - Create draft agent              │     │
        │     │   - Run with guardrails             │     │
        │     │   - Save qa_plan artifact           │     │
        │     └───────────────────┬─────────────────┘     │
        │                         │                       │
        │                         ▼                       │
        │     ┌─────────────────────────────────────┐     │
        │     │ Phase 2: _run_evaluation_phase()    │     │
        │     │   - Create eval agent               │     │
        │     │   - Load qa_plan, analyze           │     │
        │     │   - Save evaluation artifact        │     │
        │     └───────────────────┬─────────────────┘     │
        │                         │                       │
        │                         ▼                       │
        │     ┌─────────────────────────────────────┐     │
        │     │ Phase 3: _run_refactor_phase()      │     │
        │     │   - Create refactor agent           │     │
        │     │   - Apply feedback, refine plan     │     │
        │     │   - Save refined_plan artifact      │     │
        │     └───────────────────┬─────────────────┘     │
        │                         │                       │
        ▼                         ▼                       ▼
┌──────────────────────────────────────────────────────────────────────────┐
│ finally: await self._dispose_engine()                                     │
│   - Cleans up SQLAlchemy engine connection pool                          │
│   - ALWAYS executed regardless of success/failure                        │
└──────────────────────────────────────────────────────────────────────────┘
```

---

## 4. Data Models

### 4.1 Updated OrchestratorState (ADD with_refine method)

```python
# Location: qm_app/services/qa_service/qa_plan_service/orchestration/types.py

@dataclass(frozen=True)
class OrchestratorState:
    """Immutable state snapshot for the orchestrator."""
    session_id: str
    phase: OrchestratorPhase
    started_at: datetime = field(default_factory=datetime.utcnow)
    draft_artifact_path: Optional[str] = None
    eval_artifact_path: Optional[str] = None
    refine_artifact_path: Optional[str] = None  # ADD: refined_plan path
    error_message: Optional[str] = None

    def with_refine(self, artifact_path: str) -> "OrchestratorState":
        """Create new state with refine artifact path set."""
        return OrchestratorState(
            session_id=self.session_id,
            phase=self.phase,
            started_at=self.started_at,
            draft_artifact_path=self.draft_artifact_path,
            eval_artifact_path=self.eval_artifact_path,
            refine_artifact_path=artifact_path,
            error_message=self.error_message,
        )
```

### 4.2 PhaseResult (NEW - Internal Result Type)

```python
# Location: qm_app/services/qa_service/qa_plan_service/orchestration/types.py

@dataclass(frozen=True)
class PhaseResult:
    """
    Result from a single workflow phase.
    
    Internal type for passing data between phases.
    Not exposed to external API.
    """
    phase: OrchestratorPhase
    content: Optional[str] = None
    artifact_path: Optional[str] = None
    success: bool = True
    error_message: Optional[str] = None
```

### 4.3 WorkflowContext (NEW - Shared Context)

```python
# Location: qm_app/services/qa_service/qa_plan_service/orchestration/types.py

from agents.extensions.memory import SQLAlchemySession
from agents.mcp import MCPServerStdio

@dataclass
class WorkflowContext:
    """
    Shared context for workflow execution.
    
    Encapsulates all resources needed by workflow phases.
    Mutable container to allow resource updates.
    """
    session_id: str
    mcp_servers: List[MCPServerStdio]
    db_session: SQLAlchemySession
    storage_service: ArtifactStorageService
    guardrail: Any  # InputGuardrail type
    # REMOVED: workflow_mode
    
    # Results accumulator
    draft_content: Optional[str] = None
    evaluation_content: Optional[str] = None
    refined_content: Optional[str] = None
```

---

## 5. Implementation Plan

### 5.1 File Changes

| File | Action | Description |
|:-----|:-------|:------------|
| `orchestration/types.py` | Modify | Add `PhaseResult`, `WorkflowContext` |
| `orchestration/qa_plan_orchestrator.py` | Modify | Refactor to consolidate methods |

### 5.2 Method Decomposition

```
BEFORE (Current):
├── process_request()           # 78 lines, Draft-only
├── process_full_workflow()     # 189 lines, Full pipeline 
└── process_request_stream()    # 65 lines, Draft-only streaming

AFTER (Refactored):
├── process_request()           # ~40 lines, Full pipeline (default)
├── process_request_stream()    # ~50 lines, Full pipeline streaming
├── _execute_workflow()         # ~30 lines, Core orchestration (private)
├── _run_draft_phase()          # ~25 lines, Draft phase (private)
├── _run_evaluation_phase()     # ~25 lines, Eval phase (private)
├── _run_refactor_phase()       # ~30 lines, Refactor phase (private)
└── _finalize_result()          # ~15 lines, Build result (private)
```

---

## 6. Skeleton Implementation

### 6.1 Updated Types (`orchestration/types.py`)

```python
"""
Orchestrator Types and State Models.

Design Reference: docs/6_ORCHESTRATOR_REFACTORING_TDD_DESIGN.md
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto
from typing import Any, List, Optional

from agents.extensions.memory import SQLAlchemySession
from agents.mcp import MCPServerStdio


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
    """Immutable state snapshot for the orchestrator."""
    session_id: str
    phase: OrchestratorPhase
    started_at: datetime = field(default_factory=datetime.utcnow)
    draft_artifact_path: Optional[str] = None
    eval_artifact_path: Optional[str] = None
    refine_artifact_path: Optional[str] = None
    error_message: Optional[str] = None

    def with_phase(self, new_phase: OrchestratorPhase) -> "OrchestratorState":
        """Create new state with updated phase."""
        return OrchestratorState(
            session_id=self.session_id,
            phase=new_phase,
            started_at=self.started_at,
            draft_artifact_path=self.draft_artifact_path,
            eval_artifact_path=self.eval_artifact_path,
            refine_artifact_path=self.refine_artifact_path,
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
            refine_artifact_path=self.refine_artifact_path,
            error_message=self.error_message,
        )

    def with_eval(self, artifact_path: str) -> "OrchestratorState":
        """Create new state with eval artifact path set."""
        return OrchestratorState(
            session_id=self.session_id,
            phase=self.phase,
            started_at=self.started_at,
            draft_artifact_path=self.draft_artifact_path,
            eval_artifact_path=artifact_path,
            refine_artifact_path=self.refine_artifact_path,
            error_message=self.error_message,
        )

    def with_refine(self, artifact_path: str) -> "OrchestratorState":
        """Create new state with refine artifact path set."""
        return OrchestratorState(
            session_id=self.session_id,
            phase=self.phase,
            started_at=self.started_at,
            draft_artifact_path=self.draft_artifact_path,
            eval_artifact_path=self.eval_artifact_path,
            refine_artifact_path=artifact_path,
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
            refine_artifact_path=self.refine_artifact_path,
            error_message=message,
        )


@dataclass(frozen=True)
class PhaseResult:
    """
    Result from a single workflow phase.
    
    Internal type for passing data between phases.
    """
    phase: OrchestratorPhase
    content: Optional[str] = None
    artifact_path: Optional[str] = None
    success: bool = True
    error_message: Optional[str] = None


@dataclass
class WorkflowContext:
    """
    Shared context for workflow execution.
    
    Encapsulates all resources needed by workflow phases.
    """
    session_id: str
    mcp_servers: List[MCPServerStdio]
    db_session: SQLAlchemySession
    storage_service: Any  # ArtifactStorageService
    guardrail: Any
    
    # Results accumulator (mutable for phase updates)
    draft_content: Optional[str] = None
    evaluation_content: Optional[str] = None
    refined_content: Optional[str] = None


__all__ = [
    "OrchestratorPhase",
    "OrchestratorState",
    "PhaseResult",
    "WorkflowContext",
]
```

### 6.2 Refactored Orchestrator (`orchestration/qa_plan_orchestrator.py`)

```python
"""
QA Plan Orchestrator - Main Pipeline Controller.

Manages the high-level workflow: Guardrail → Draft → Eval → Refine → Publish.
Uses MCP servers for external context and draft agent for QA plan generation.

Design Reference: docs/6_ORCHESTRATOR_REFACTORING_TDD_DESIGN.md
                 docs/2_INPUT_GUARDRAILS_ORCHESTRATION_SHELL_TDD_DESIGN.md
"""

import uuid
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, AsyncIterator, Optional

from agents import Agent, InputGuardrailTripwireTriggered, Runner

from qm_app.services.qa_service.qa_plan_service.agents.draft_agent import (
    create_draft_agent,
)
from qm_app.services.qa_service.qa_plan_service.agents.evaluation_agent import (
    create_evaluation_agent,
)
from qm_app.services.qa_service.qa_plan_service.agents.refactor_agent import (
    create_refactor_agent,
)
from qm_app.services.qa_service.qa_plan_service.agents.work_relevance_guardrail import (
    create_work_relevance_guardrail,
)
from qm_app.services.qa_service.qa_plan_service.config.mcp_config import MCPConfig
from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import SessionConfig
from qm_app.services.qa_service.qa_plan_service.models.guardrail import (
    GuardrailRejection,
    WorkRelevanceOutput,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.factory import (
    dispose_shared_engine,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.session_manager import (
    create_agent_session,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.types import (
    OrchestratorPhase,
    OrchestratorState,
    PhaseResult,
    WorkflowContext,
)
from qm_app.services.qa_service.qa_plan_service.storage import LocalFileStorageService
from qm_app.services.shared.mcp_servers import (
    StdioRedirectContext,
    create_atlassian_mcp,
    create_github_mcp,
)
from qm_app.services.configuration_service import get_config_service
from qm_app.utils.circuit_breaker import async_circuit_breaker, openai_breaker
from qm_app.utils.logger import LoggerManager
from qm_app.utils.retry import api_retry

if TYPE_CHECKING:
    from qm_app.services.configuration_service import ConfigurationService

logger = LoggerManager.get_logger(__name__)


# =============================================================================
# Result Types
# =============================================================================


class OrchestratorResult:
    """
    Result from orchestrator processing.

    Wraps either success (plan content) or failure (rejection) outcomes.
    """

    def __init__(
        self,
        state: OrchestratorState,
        rejection: Optional[GuardrailRejection] = None,
        plan_content: Optional[str] = None,
        evaluation_content: Optional[str] = None,
        refined_content: Optional[str] = None,
    ):
        self.state = state
        self.rejection = rejection
        self.plan_content = plan_content
        self.evaluation_content = evaluation_content
        self.refined_content = refined_content

    @property
    def is_rejected(self) -> bool:
        """Check if request was rejected by guardrail."""
        return self.rejection is not None

    @property
    def is_successful(self) -> bool:
        """Check if processing completed successfully."""
        return self.state.phase == OrchestratorPhase.COMPLETED

    @property
    def is_error(self) -> bool:
        """Check if processing failed with an error."""
        return self.state.error_message is not None

    @property
    def has_refined_plan(self) -> bool:
        """Check if refined plan was generated."""
        return self.refined_content is not None and len(self.refined_content) > 0


# =============================================================================
# Orchestrator Class
# =============================================================================


class QAPlanOrchestrator:
    """
    Main orchestrator for QA Plan generation pipeline.

    Manages the workflow: Guardrail → Draft → Eval → Refine → Publish.
    Uses immutable state transitions for predictable behavior.
    
    Design Principles:
    - Single Responsibility: Each private method handles one phase

    - Resource Safety: dispose_engine always called in finally block

    Attributes:
        state: Current orchestrator state (read-only)
        session_id: Unique session identifier
    """

    def __init__(
        self,
        mcp_config: MCPConfig,
        session_config: Optional[SessionConfig] = None,
        session_id: Optional[str] = None,
    ):
        """Initialize orchestrator with configuration."""
        self._mcp_config = mcp_config
        self._session_config = session_config or SessionConfig.from_config(
            get_config_service()
        )
        self._session_id = session_id or str(uuid.uuid4())
        self._state = OrchestratorState(
            session_id=self._session_id,
            phase=OrchestratorPhase.GUARDRAIL,
        )
        self._guardrail = create_work_relevance_guardrail()
        self._storage_service = LocalFileStorageService()

        logger.info("QAPlanOrchestrator initialized", session_id=self._session_id)

    @property
    def state(self) -> OrchestratorState:
        """Current orchestrator state (read-only)."""
        return self._state

    @property
    def session_id(self) -> str:
        """Session ID for this orchestrator instance."""
        return self._session_id

    # =========================================================================
    # Resource Management (Private)
    # =========================================================================

    @asynccontextmanager
    async def _create_mcp_context(self) -> AsyncIterator[list]:
        """Create MCP servers in a managed context."""
        github_server = create_github_mcp()
        atlassian_server = create_atlassian_mcp()

        async with github_server as github, atlassian_server as atlassian:
            yield [github, atlassian]

    async def _dispose_engine(self) -> None:
        """
        Dispose shared engine to release resources.

        IMPORTANT: Must be called exactly once at the end of any workflow.
        """
        try:
            if self._session_config:
                await dispose_shared_engine(self._session_config)
                logger.debug("Disposed shared engine", session_id=self._session_id)
        except Exception as e:
            logger.warning(
                "Failed to dispose shared engine",
                session_id=self._session_id,
                error=str(e),
            )

    def _extract_rejection(
        self, e: InputGuardrailTripwireTriggered
    ) -> GuardrailRejection:
        """Extract GuardrailRejection from tripwire exception."""
        output_info = e.guardrail_result.output.output_info
        if isinstance(output_info, WorkRelevanceOutput):
            return GuardrailRejection.from_work_relevance(output_info)
        return GuardrailRejection(
            rejected=True,
            reasoning="Request did not pass relevance check",
            refusal_message="This request is outside the scope of QA Plan generation.",
        )

    # =========================================================================
    # Workflow Phases (Private)
    # =========================================================================

    async def _run_draft_phase(
        self, ctx: WorkflowContext, user_input: str
    ) -> PhaseResult:
        """
        Execute Draft phase: Generate initial QA plan.
        
        Args:
            ctx: Workflow context with shared resources
            user_input: Original user request
            
        Returns:
            PhaseResult with draft content
        """
        self._state = self._state.with_phase(OrchestratorPhase.DRAFT)
        logger.info("Phase 1: Starting Draft Agent", session_id=self._session_id)

        draft_agent = create_draft_agent(
            mcp_servers=ctx.mcp_servers,
            storage_service=ctx.storage_service,
            session_id=ctx.session_id,
            input_guardrails=[ctx.guardrail],
        )

        with StdioRedirectContext():
            result = await Runner.run(draft_agent, user_input, session=ctx.db_session)

        content = result.final_output
        artifact_path = f"{ctx.session_id}/qa_plan.md"
        self._state = self._state.with_draft(artifact_path)

        logger.info(
            "Draft completed",
            session_id=self._session_id,
            output_length=len(content) if content else 0,
        )

        return PhaseResult(
            phase=OrchestratorPhase.DRAFT,
            content=content,
            artifact_path=artifact_path,
        )

    async def _run_evaluation_phase(
        self, ctx: WorkflowContext, user_input: str
    ) -> PhaseResult:
        """
        Execute Evaluation phase: Critique the draft QA plan.
        
        Args:
            ctx: Workflow context with shared resources
            user_input: Original user request (for context)
            
        Returns:
            PhaseResult with evaluation feedback
        """
        self._state = self._state.with_phase(OrchestratorPhase.EVALUATE)
        logger.info("Phase 2: Starting Evaluation Agent", session_id=self._session_id)

        eval_agent = create_evaluation_agent(
            mcp_servers=ctx.mcp_servers,
            storage_service=ctx.storage_service,
            session_id=ctx.session_id,
        )

        eval_prompt = (
            "Evaluate the QA plan that was just generated. "
            "Load it using load_artifact(document_type='qa_plan'). "
            "Provide detailed feedback and save using save_artifact(document_type='evaluation')."
        )

        with StdioRedirectContext():
            result = await Runner.run(
                eval_agent, f"{user_input}\n\n{eval_prompt}", session=ctx.db_session
            )

        content = result.final_output
        artifact_path = f"{ctx.session_id}/evaluation.md"
        self._state = self._state.with_eval(artifact_path)

        logger.info(
            "Evaluation completed",
            session_id=self._session_id,
            output_length=len(content) if content else 0,
        )

        return PhaseResult(
            phase=OrchestratorPhase.EVALUATE,
            content=content,
            artifact_path=artifact_path,
        )

    async def _run_refactor_phase(self, ctx: WorkflowContext) -> PhaseResult:
        """
        Execute Refactor phase: Apply feedback to improve QA plan.
        
        Args:
            ctx: Workflow context with shared resources
            
        Returns:
            PhaseResult with refined plan content
        """
        self._state = self._state.with_phase(OrchestratorPhase.REFINE)
        logger.info("Phase 3: Starting Refactor Agent", session_id=self._session_id)

        refactor_agent = create_refactor_agent(
            mcp_servers=ctx.mcp_servers,
            storage_service=ctx.storage_service,
            session_id=ctx.session_id,
        )

        refactor_prompt = (
            "Refactor the QA plan based on the evaluation feedback. "
            "Load both qa_plan and evaluation using load_artifact. "
            "Apply all improvements and save using save_artifact(document_type='refined_plan')."
        )

        with StdioRedirectContext():
            await Runner.run(refactor_agent, refactor_prompt, session=ctx.db_session)

        artifact_path = f"{ctx.session_id}/refined_plan.md"
        self._state = self._state.with_refine(artifact_path)

        # Load the refined plan content from storage
        refined_content = ""
        try:
            refined_content = await ctx.storage_service.load_artifact(
                session_id=ctx.session_id,
                document_type="refined_plan",
            )
        except Exception as e:
            logger.warning(
                "Could not load refined plan",
                session_id=self._session_id,
                error=str(e),
            )

        logger.info(
            "Refactor completed",
            session_id=self._session_id,
            plan_length=len(refined_content),
        )

        return PhaseResult(
            phase=OrchestratorPhase.REFINE,
            content=refined_content,
            artifact_path=artifact_path,
        )

    # =========================================================================
    # Core Workflow Execution (Private)
    # =========================================================================

    async def _execute_workflow(
        self, user_input: str
    ) -> OrchestratorResult:
        """
        Execute the workflow phases.
        
        This is the core orchestration logic, shared between
        process_request and process_request_stream.
        
        Args:
            user_input: User's request text
            
        Returns:
            OrchestratorResult with all generated content
        """
        session = create_agent_session(self._session_id)

        async with self._create_mcp_context() as mcp_servers:
            ctx = WorkflowContext(
                session_id=self._session_id,
                mcp_servers=mcp_servers,
                db_session=session,
                storage_service=self._storage_service,
                guardrail=self._guardrail,
            )

            # Phase 1: Draft (always runs)
            draft_result = await self._run_draft_phase(ctx, user_input)
            ctx.draft_content = draft_result.content

            # Phase 2 & 3: Evaluation and Refactor (always runs in FULL mode, which is now default)
            eval_result = await self._run_evaluation_phase(ctx, user_input)
            ctx.evaluation_content = eval_result.content

            refactor_result = await self._run_refactor_phase(ctx)
            ctx.refined_content = refactor_result.content

            # Mark complete
            self._state = self._state.with_phase(OrchestratorPhase.COMPLETED)

            logger.info(
                "Workflow completed",
                session_id=self._session_id,
            )

            return OrchestratorResult(
                state=self._state,
                plan_content=ctx.draft_content,
                evaluation_content=ctx.evaluation_content,
                refined_content=ctx.refined_content,
            )

    # =========================================================================
    # Public API
    # =========================================================================

    @async_circuit_breaker(openai_breaker)
    @api_retry
    async def process_request(
        self,
        user_input: str,
    ) -> OrchestratorResult:
        """
        Process a QA plan generation request.

        Main entry point for the pipeline. Runs through:
        1. Input Guardrail validation (via draft agent)
        2. Draft generation with MCP context
        3. Evaluation
        4. Refactor

        Args:
            user_input: User's request text

        Returns:
            OrchestratorResult with final state and all generated content

        Raises:
            Exception: Re-raises non-guardrail exceptions after logging
        """
        logger.info(
            "Processing QA plan request",
            session_id=self._session_id,
            input_length=len(user_input),
        )

        try:
            return await self._execute_workflow(user_input)

        except InputGuardrailTripwireTriggered as e:
            logger.info(
                "Guardrail rejected request",
                session_id=self._session_id,
                guardrail_result=str(e.guardrail_result),
            )
            rejection = self._extract_rejection(e)
            self._state = self._state.with_phase(OrchestratorPhase.REJECTED)
            return OrchestratorResult(state=self._state, rejection=rejection)

        except Exception as e:
            logger.error(
                "Orchestrator processing failed",
                session_id=self._session_id,
                error=str(e),
            )
            self._state = self._state.with_error(str(e))
            raise

        finally:
            await self._dispose_engine()

    @async_circuit_breaker(openai_breaker)
    @api_retry
    async def process_request_stream(
        self,
        user_input: str,
    ):
        """
        Process a QA plan generation request with streaming output.

        Yields events/chunks as they are generated by each phase.
        Crucial for UI responsiveness during long-running plan generation.

        Args:
            user_input: User's request text

        Yields:
            Stream events from Runner.run_streamed for each phase

        Raises:
            InputGuardrailTripwireTriggered: If guardrail rejects the request
            Exception: Re-raises other exceptions after logging
        """
        logger.info(
            "Processing QA plan request (streaming)",
            session_id=self._session_id,
            input_length=len(user_input),
        )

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
                async for event in draft_stream.stream_events():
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
                async for event in eval_stream.stream_events():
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
                async for event in refactor_stream.stream_events():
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


# =============================================================================
# Factory Function
# =============================================================================


def create_orchestrator(
    config_service: "ConfigurationService",
    session_id: Optional[str] = None,
) -> QAPlanOrchestrator:
    """
    Factory function to create QAPlanOrchestrator.

    Usage:
        orchestrator = create_orchestrator(get_config_service())
        
        # Full workflow (default)
        result = await orchestrator.process_request("Generate QA plan for MSTR-12345")
    """
    mcp_config = MCPConfig.from_config(config_service)
    session_config = SessionConfig.from_config(config_service)

    return QAPlanOrchestrator(
        mcp_config=mcp_config,
        session_config=session_config,
        session_id=session_id,
    )


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "QAPlanOrchestrator",
    "OrchestratorResult",
    "OrchestratorResult",
    "create_orchestrator",
]
```

---

## 7. Migration Guide

### 7.1 Breaking Changes

| Change | Before | After | Migration |
|:-------|:-------|:------|:----------|
| `process_full_workflow` | Separate method | **REMOVED** | Use `process_request()` |
| Default behavior | Draft-only | Full pipeline | Now the only behavior |
| Streaming | Draft-only | Full pipeline | Now streams full workflow |

### 7.2 Code Migration Examples

```python
# BEFORE: Using process_full_workflow
result = await orchestrator.process_full_workflow(user_input)

# AFTER: Use process_request
result = await orchestrator.process_request(user_input)

```

---

## 8. Test Strategy

### 8.1 Unit Tests

| Test Case | Description |
|:----------|:------------|
| `test_process_request_runs_all_phases` | Verify Draft -> Eval -> Refactor executed |
| `test_dispose_engine_called_on_success` | Verify cleanup on normal completion |
| `test_dispose_engine_called_on_guardrail_rejection` | Verify cleanup on rejection |
| `test_dispose_engine_called_on_exception` | Verify cleanup on error |
| `test_phase_results_accumulated` | Verify all content populated in result |

### 8.2 Integration Tests

| Test Case | Description |
|:----------|:------------|
| `test_end_to_end_full_workflow` | Full pipeline with real MCP servers |
| `test_end_to_end_streaming` | Streaming with event verification |
| `test_artifact_persistence` | Verify all artifacts saved correctly |

---

## 9. Success Criteria

- [x] `process_full_workflow` method removed
- [x] `process_request` runs full pipeline (Draft -> Eval -> Refactor)
- [x] `process_request_stream` streams all phases
- [x] `_dispose_engine()` called exactly once in finally block of both public methods
- [x] All existing tests pass with migration updates (31 tests passing)
- [x] New tests cover full workflow
- [x] Code follows functional style (immutable state, composable phases)

---

## 10. References

- [5_EVALUATION_REFINEMENT_TDD_DESIGN.md](./5_EVALUATION_REFINEMENT_TDD_DESIGN.md)
- [2_INPUT_GUARDRAILS_ORCHESTRATION_SHELL_TDD_DESIGN.md](./2_INPUT_GUARDRAILS_ORCHESTRATION_SHELL_TDD_DESIGN.md)
- [OpenAI Agents SDK - Runner](https://openai.github.io/openai-agents-python/ref/run/)
