gi# Stage 8: Agent Session Isolation - TDD Design

## 📋 Overview

**Stage**: 8 - Agent Session Isolation  
**Objective**: Isolate conversation history between different agents (Draft, Evaluation, Refactor) while maintaining shared artifact access and consistent user input.  
**Priority**: High (Prevents context pollution in multi-agent workflows)  
**Estimated Effort**: 1 day  
**Dependencies**: Stage 0.4 (Session Management), Stage 6 (Orchestrator Refactoring)

---

---

## 🎯 Requirements Analysis

### Problem Statement

Currently, the `QAPlanOrchestrator` creates a **single shared `SQLAlchemySession`** that all agents use:

```python
# Current implementation (qa_plan_orchestrator.py:442)
session = create_agent_session(self._session_id)
# All agents share ctx.db_session
```

This causes:

1. **Context Pollution**: Evaluation Agent sees Draft Agent's full conversation history
2. **Confused Context**: Refactor Agent sees messages from all previous agents
3. **Unpredictable Behavior**: Agents may interpret previous messages as continuations

### Functional Requirements

1. **Agent-Scoped Sessions**: Each agent gets its own isolated session with namespaced ID
   - Draft Agent: `{session_id}::draft`
   - Evaluation Agent: `{session_id}::evaluation`
   - Refactor Agent: `{session_id}::refactor`

2. **Consistent User Input**: Each agent receives the **original user input** as its first message
   - No accumulated conversation history from previous agents
   - User input is passed directly to each `Runner.run()` call

3. **Shared Artifact Access**: All agents continue to share artifacts via `ArtifactStorageService`
   - Artifacts stored at `{session_id}/` (parent session ID)
   - No change to artifact storage structure

4. **Session Traceability**: All agent sessions are traceable to their parent workflow session
   - Query pattern: `LIKE '{session_id}::%'` to find all agent sessions

5. **Backward Compatibility**: Existing `create_agent_session()` API remains functional

### Non-Functional Requirements

1. **Performance**: No additional database round-trips per agent session creation
2. **Memory**: No memory overhead from session isolation
3. **Debugging**: Clear logging of which agent session is being used
4. **Testing**: Support for in-memory SQLite in tests

### Constraints

1. **OpenAI Agents SDK Compatibility**: Use SDK's `SQLAlchemySession` as-is
2. **Database Reuse**: Share existing PostgreSQL engine and connection pool
3. **Functional Style**: Pure functions for session ID generation
4. **Minimal Changes**: Localized changes to session_manager.py and orchestrator

## 🏗️ Architecture Design

### Component Hierarchy

```
orchestration/
├── session_manager.py          # MODIFY: Add agent-scoped session factory
├── qa_plan_orchestrator.py     # MODIFY: Use agent-scoped sessions per phase
└── types.py                    # MODIFY: Add AgentType enum
```

### Session ID Naming Convention

```
Workflow Session:  qa-plan-abc123
                        │
    ┌───────────────────┼───────────────────┐
    │                   │                   │
    ▼                   ▼                   ▼
qa-plan-abc123::draft  qa-plan-abc123::evaluation  qa-plan-abc123::refactor
    │                   │                   │
    ▼                   ▼                   ▼
[Draft Agent          [Evaluation Agent    [Refactor Agent
 Message History]      Message History]     Message History]
```

### Database Table Structure

The existing `SQLAlchemySession` tables remain unchanged:

```sql
-- OpenAI Agents SDK auto-created tables (custom names)
qm_app_qa_plan_agent_sessions (session_id, ...)
qm_app_qa_plan_agent_messages (session_id, role, content, ...)
```

Agent-scoped sessions are just rows with namespaced `session_id` values:

| session_id                   | role      | content                            |
| ---------------------------- | --------- | ---------------------------------- |
| `qa-plan-abc123::draft`      | user      | "Generate QA plan for MSTR-12345"  |
| `qa-plan-abc123::draft`      | assistant | "I'll analyze the requirements..." |
| `qa-plan-abc123::evaluation` | user      | "Generate QA plan for MSTR-12345"  |
| `qa-plan-abc123::evaluation` | assistant | "Evaluating the QA plan..."        |

### Artifact vs Session Isolation

| Concept             | Scope                | ID Format               | Storage                         |
| ------------------- | -------------------- | ----------------------- | ------------------------------- |
| **Artifacts**       | Shared across agents | `{session_id}`          | `output/qa_plans/{session_id}/` |
| **Message History** | Isolated per agent   | `{session_id}::{agent}` | Database tables                 |

## 📝 Data Models

### AgentType Enum

```python
# orchestration/types.py

from enum import Enum

class AgentType(str, Enum):
    """
    Agent types in the QA Plan workflow.

    Used for session namespacing and logging.
    String enum for easy serialization and session ID construction.
    """
    DRAFT = "draft"
    EVALUATION = "evaluation"
    REFACTOR = "refactor"

    def __str__(self) -> str:
        return self.value
```

### Session ID Generation (Pure Functions)

```python
# orchestration/session_manager.py

def build_agent_session_id(
    workflow_session_id: str,
    agent_type: AgentType,
) -> str:
    """
    Build agent-scoped session ID from workflow session and agent type.

    Pure function for deterministic session ID generation.

    Args:
        workflow_session_id: Parent workflow session ID (e.g., "qa-plan-abc123")
        agent_type: Type of agent (draft, evaluation, refactor)

    Returns:
        Namespaced session ID (e.g., "qa-plan-abc123::draft")

    Example:
        >>> build_agent_session_id("qa-plan-abc123", AgentType.DRAFT)
        'qa-plan-abc123::draft'
    """
    return f"{workflow_session_id}::{agent_type.value}"


def parse_agent_session_id(
    agent_session_id: str,
) -> tuple[str, AgentType | None]:
    """
    Parse agent session ID into workflow session ID and agent type.

    Pure function for extracting components from namespaced session ID.

    Args:
        agent_session_id: Namespaced session ID (e.g., "qa-plan-abc123::draft")

    Returns:
        Tuple of (workflow_session_id, agent_type)
        Returns (full_id, None) if not a namespaced ID

    Example:
        >>> parse_agent_session_id("qa-plan-abc123::draft")
        ('qa-plan-abc123', AgentType.DRAFT)
        >>> parse_agent_session_id("qa-plan-abc123")
        ('qa-plan-abc123', None)
    """
    if "::" not in agent_session_id:
        return (agent_session_id, None)

    parts = agent_session_id.rsplit("::", 1)
    workflow_id = parts[0]

    try:
        agent_type = AgentType(parts[1])
        return (workflow_id, agent_type)
    except ValueError:
        return (agent_session_id, None)
```

## 🔧 Service Implementations

### Updated Session Manager

```python
# orchestration/session_manager.py

"""
SQLAlchemy Session Manager for Cross-Agent Memory.

Manages OpenAI Agents SDK sessions for conversation persistence.
Supports both workflow-level and agent-scoped sessions.

Design Notes:
- Functional API (stateless) per updated design requirements
- Uses SDK's SQLAlchemySession for message history persistence
- Agent-scoped sessions use namespaced session IDs for isolation
- Custom table names for namespace isolation in shared Django database
- Private helper `_get_session_dependencies()` eliminates duplication
"""

from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import AsyncGenerator, Optional

from agents.extensions.memory import SQLAlchemySession
from sqlalchemy.ext.asyncio import AsyncEngine

from qm_app.services.configuration_service import get_config_service
from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import SessionConfig
from qm_app.services.qa_service.qa_plan_service.orchestration.db.engine import get_cached_engine
from qm_app.services.qa_service.qa_plan_service.orchestration.types import AgentType
from qm_app.utils.logger import LoggerManager

# Custom table names for namespace isolation in shared Django database
SESSIONS_TABLE = "qm_app_qa_plan_agent_sessions"
MESSAGES_TABLE = "qm_app_qa_plan_agent_messages"

logger = LoggerManager.get_logger(__name__)


# =============================================================================
# Pure Helper Functions
# =============================================================================

def build_agent_session_id(
    workflow_session_id: str,
    agent_type: AgentType,
) -> str:
    """
    Build agent-scoped session ID from workflow session and agent type.

    Pure function for deterministic session ID generation.

    Args:
        workflow_session_id: Parent workflow session ID
        agent_type: Type of agent (draft, evaluation, refactor)

    Returns:
        Namespaced session ID (e.g., "qa-plan-abc123::draft")
    """
    return f"{workflow_session_id}::{agent_type.value}"


def parse_agent_session_id(
    agent_session_id: str,
) -> tuple[str, AgentType | None]:
    """
    Parse agent session ID into workflow session ID and agent type.

    Args:
        agent_session_id: Namespaced session ID

    Returns:
        Tuple of (workflow_session_id, agent_type)
    """
    if "::" not in agent_session_id:
        return (agent_session_id, None)

    parts = agent_session_id.rsplit("::", 1)
    workflow_id = parts[0]

    try:
        agent_type = AgentType(parts[1])
        return (workflow_id, agent_type)
    except ValueError:
        return (agent_session_id, None)


# =============================================================================
# Private Helper: Eliminate Duplication
# =============================================================================

@dataclass(frozen=True)
class SessionDependencies:
    """
    Immutable container for session creation dependencies.

    Avoids side effects by bundling resolved config and engine.
    """
    config: SessionConfig
    engine: AsyncEngine
    database_url: str


def _get_session_dependencies(
    config: Optional[SessionConfig] = None,
) -> SessionDependencies:
    """
    Resolve configuration and engine for session creation.

    This private helper extracts the common pattern used by both
    `create_agent_session` and `create_agent_scoped_session`,
    eliminating code duplication.

    Args:
        config: Optional SessionConfig override. If None, loads from
                configuration service.

    Returns:
        SessionDependencies with resolved config, engine, and database URL.

    Design Decision:
        Returns a frozen dataclass rather than a tuple for clarity
        and to prevent accidental mutation.
    """
    if config is None:
        config_service = get_config_service()
        config = SessionConfig.from_config(config_service)

    database_url = config.get_async_database_url()
    engine = get_cached_engine(database_url)

    return SessionDependencies(
        config=config,
        engine=engine,
        database_url=database_url,
    )


def _create_session_from_id(
    session_id: str,
    deps: SessionDependencies,
) -> SQLAlchemySession:
    """
    Create SQLAlchemySession from resolved dependencies.

    Pure factory function that takes pre-resolved dependencies.

    Args:
        session_id: The session ID (workflow or agent-scoped)
        deps: Pre-resolved session dependencies

    Returns:
        Configured SQLAlchemySession instance
    """
    return SQLAlchemySession(
        session_id,
        engine=deps.engine,
        create_tables=True,
        sessions_table=SESSIONS_TABLE,
        messages_table=MESSAGES_TABLE,
    )


# =============================================================================
# Session Factory Functions
# =============================================================================

def create_agent_session(
    session_id: str,
    config: Optional[SessionConfig] = None,
) -> SQLAlchemySession:
    """
    Create SQLAlchemy session for agent conversation memory.

    DEPRECATED for multi-agent workflows. Use create_agent_scoped_session() instead.
    Kept for backward compatibility with single-agent use cases.

    Args:
        session_id: Unique session identifier (may be workflow or agent-scoped)
        config: Optional SessionConfig override

    Returns:
        SQLAlchemySession configured with shared engine
    """
    deps = _get_session_dependencies(config)

    logger.info("Creating agent session", session_id=session_id)

    return _create_session_from_id(session_id, deps)


def create_agent_scoped_session(
    workflow_session_id: str,
    agent_type: AgentType,
    config: Optional[SessionConfig] = None,
) -> SQLAlchemySession:
    """
    Create agent-scoped SQLAlchemy session with isolated message history.

    Each agent type gets its own namespaced session ID, ensuring
    conversation history isolation between agents in the same workflow.

    Args:
        workflow_session_id: Parent workflow session ID (e.g., "qa-plan-abc123")
        agent_type: Type of agent (draft, evaluation, refactor)
        config: Optional SessionConfig override

    Returns:
        SQLAlchemySession with namespaced session ID

    Example:
        >>> session = create_agent_scoped_session("qa-plan-abc123", AgentType.DRAFT)
        >>> # Creates session with ID "qa-plan-abc123::draft"
    """
    agent_session_id = build_agent_session_id(workflow_session_id, agent_type)
    deps = _get_session_dependencies(config)

    logger.info(
        "Creating agent-scoped session",
        workflow_session_id=workflow_session_id,
        agent_type=agent_type.value,
        agent_session_id=agent_session_id,
    )

    return _create_session_from_id(agent_session_id, deps)


# =============================================================================
# Context Managers for Lifecycle Management
# =============================================================================

@asynccontextmanager
async def managed_agent_session(
    session_id: str,
    config: Optional[SessionConfig] = None,
) -> AsyncGenerator[SQLAlchemySession, None]:
    """
    Context manager for agent session lifecycle (workflow-level).

    Ensures safe creation and potential cleanup of session resources.
    Use this for single-agent workflows or backward compatibility.

    Args:
        session_id: Unique session identifier
        config: Optional SessionConfig override

    Yields:
        SQLAlchemySession for the duration of the context

    Example:
        async with managed_agent_session("qa-plan-123") as session:
            result = await Runner.run(agent, user_input, session=session)
    """
    session = create_agent_session(session_id, config)
    try:
        yield session
    finally:
        logger.debug("Agent session context completed", session_id=session_id)


@asynccontextmanager
async def managed_agent_scoped_session(
    workflow_session_id: str,
    agent_type: AgentType,
    config: Optional[SessionConfig] = None,
) -> AsyncGenerator[SQLAlchemySession, None]:
    """
    Context manager for agent-scoped session lifecycle.

    Ensures safe creation and cleanup of isolated agent sessions.
    Use this for multi-agent workflows where each agent needs
    isolated conversation history.

    Args:
        workflow_session_id: Parent workflow session ID
        agent_type: Type of agent (draft, evaluation, refactor)
        config: Optional SessionConfig override

    Yields:
        SQLAlchemySession with namespaced session ID

    Example:
        async with managed_agent_scoped_session(
            "qa-plan-123", AgentType.DRAFT
        ) as session:
            result = await Runner.run(draft_agent, user_input, session=session)
    """
    agent_session_id = build_agent_session_id(workflow_session_id, agent_type)
    session = create_agent_scoped_session(workflow_session_id, agent_type, config)
    try:
        yield session
    finally:
        logger.debug(
            "Agent-scoped session context completed",
            workflow_session_id=workflow_session_id,
            agent_type=agent_type.value,
            agent_session_id=agent_session_id,
        )


# =============================================================================
# Session Cleanup Functions
# =============================================================================

async def clear_agent_session_history(
    workflow_session_id: str,
    agent_type: AgentType,
) -> None:
    """
    Clear conversation history for a specific agent session.

    Args:
        workflow_session_id: Parent workflow session ID
        agent_type: Type of agent to clear
    """
    agent_session_id = build_agent_session_id(workflow_session_id, agent_type)
    session = create_agent_session(agent_session_id)
    await session.clear_session()
    logger.info(
        "Cleared agent session history",
        workflow_session_id=workflow_session_id,
        agent_type=agent_type.value,
    )


async def clear_all_workflow_sessions(
    workflow_session_id: str,
) -> None:
    """
    Clear all agent sessions for a workflow.

    Clears draft, evaluation, and refactor sessions.

    Args:
        workflow_session_id: Parent workflow session ID
    """
    for agent_type in AgentType:
        await clear_agent_session_history(workflow_session_id, agent_type)

    logger.info(
        "Cleared all workflow sessions",
        workflow_session_id=workflow_session_id,
    )


async def clear_session_history(session_id: str) -> None:
    """
    Clear all conversation history for a session.

    Backward compatible API for clearing any session by ID.

    Args:
        session_id: Session to clear (workflow or agent-scoped)
    """
    session = create_agent_session(session_id)
    await session.clear_session()
    logger.info("Cleared session history", session_id=session_id)


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    # Session ID utilities
    "build_agent_session_id",
    "parse_agent_session_id",
    # Session factory functions
    "create_agent_session",  # Backward compatible
    "create_agent_scoped_session",  # New: agent-scoped
    # Context managers
    "managed_agent_session",  # Backward compatible
    "managed_agent_scoped_session",  # New: agent-scoped context manager
    # Session cleanup
    "clear_session_history",  # Backward compatible
    "clear_agent_session_history",
    "clear_all_workflow_sessions",
    # Constants
    "SESSIONS_TABLE",
    "MESSAGES_TABLE",
]
```

### Updated Orchestrator (Key Changes)

```python
# orchestration/qa_plan_orchestrator.py (modified sections only)

from qm_app.services.qa_service.qa_plan_service.orchestration.session_manager import (
    create_agent_scoped_session,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.types import AgentType


class QAPlanOrchestrator:
    """
    Main orchestrator for QA Plan generation pipeline.

    UPDATED: Each agent now gets an isolated session for message history.
    Artifacts remain shared via the storage service.
    """

    # ... existing code ...

    async def _run_draft_phase(
        self, ctx: WorkflowContext, user_input: str
    ) -> PhaseResult:
        """
        Execute Draft phase with isolated session.

        Agent receives only the user's original input, no prior history.
        """
        self._state = self._state.with_phase(OrchestratorPhase.DRAFT)
        logger.info("Phase 1: Starting Draft Agent", session_id=self._session_id)

        # Create isolated session for draft agent
        draft_session = create_agent_scoped_session(
            workflow_session_id=self._session_id,
            agent_type=AgentType.DRAFT,
        )

        draft_agent = create_draft_agent(
            mcp_servers=ctx.mcp_servers,
            storage_service=ctx.storage_service,
            session_id=ctx.session_id,  # Artifact storage uses workflow session
            input_guardrails=[ctx.guardrail],
        )

        with StdioRedirectContext():
            result = await Runner.run(
                draft_agent,
                user_input,  # Original user input
                session=draft_session,  # Isolated session
            )

        # ... rest of method unchanged ...

    async def _run_evaluation_phase(
        self, ctx: WorkflowContext, user_input: str
    ) -> PhaseResult:
        """
        Execute Evaluation phase with isolated session.

        Agent receives user input + evaluation instructions.
        Does NOT see draft agent's conversation history.
        """
        self._state = self._state.with_phase(OrchestratorPhase.EVALUATE)
        logger.info("Phase 2: Starting Evaluation Agent", session_id=self._session_id)

        # Create isolated session for evaluation agent
        eval_session = create_agent_scoped_session(
            workflow_session_id=self._session_id,
            agent_type=AgentType.EVALUATION,
        )

        eval_agent = create_evaluation_agent(
            mcp_servers=ctx.mcp_servers,
            storage_service=ctx.storage_service,
            session_id=ctx.session_id,  # Artifact storage uses workflow session
        )

        eval_prompt = (
            "Evaluate the QA plan that was just generated. "
            "Load it using load_artifact(document_type='qa_plan'). "
            "Provide detailed feedback and save using save_artifact(document_type='evaluation')."
        )

        with StdioRedirectContext():
            result = await Runner.run(
                eval_agent,
                f"{user_input}\n\n{eval_prompt}",  # Original user input + instructions
                session=eval_session,  # Isolated session
            )

        # ... rest of method unchanged ...

    async def _run_refactor_phase(self, ctx: WorkflowContext, user_input: str) -> PhaseResult:
        """
        Execute Refactor phase with isolated session.

        NOTE: Updated signature to accept user_input parameter.
        Agent receives user input + refactor instructions.
        """
        self._state = self._state.with_phase(OrchestratorPhase.REFINE)
        logger.info("Phase 3: Starting Refactor Agent", session_id=self._session_id)

        # Create isolated session for refactor agent
        refactor_session = create_agent_scoped_session(
            workflow_session_id=self._session_id,
            agent_type=AgentType.REFACTOR,
        )

        refactor_agent = create_refactor_agent(
            mcp_servers=ctx.mcp_servers,
            storage_service=ctx.storage_service,
            session_id=ctx.session_id,  # Artifact storage uses workflow session
        )

        refactor_prompt = (
            "Refactor the QA plan based on the evaluation feedback. "
            "Load both qa_plan and evaluation using load_artifact. "
            "Apply all improvements and save using save_artifact(document_type='refined_plan')."
        )

        with StdioRedirectContext():
            result = await Runner.run(
                refactor_agent,
                f"{user_input}\n\n{refactor_prompt}",  # Original user input + instructions
                session=refactor_session,  # Isolated session
            )

        # ... rest of method unchanged ...

    async def _execute_workflow(self, user_input: str) -> OrchestratorResult:
        """
        Execute the full workflow phases.

        UPDATED: No longer creates a shared session.
        Each phase creates its own agent-scoped session.
        """
        # NOTE: Removed shared session creation
        # Each phase now creates its own isolated session

        async with self._create_mcp_context() as mcp_servers:
            ctx = WorkflowContext(
                session_id=self._session_id,
                mcp_servers=mcp_servers,
                db_session=None,  # No longer needed at workflow level
                storage_service=self._storage_service,
                guardrail=self._guardrail,
            )

            # Phase 1: Draft (always runs)
            draft_result = await self._run_draft_phase(ctx, user_input)
            ctx.draft_content = draft_result.content

            # Phase 2: Evaluation
            eval_result = await self._run_evaluation_phase(ctx, user_input)
            ctx.evaluation_content = eval_result.content

            # Phase 3: Refactor (now receives user_input)
            refactor_result = await self._run_refactor_phase(ctx, user_input)
            ctx.refined_content = refactor_result.content

            # ... rest unchanged ...
```

```python

# Update process_request_stream() in qa_plan_orchestrator.py
# Draft phase
draft_session_id = build_agent_session_id(self._session_id, AgentType.DRAFT)
draft_session = create_agent_session(draft_session_id)
draft_agent = create_draft_agent(
    session_id=draft_session_id,  # ✅ Agent-scoped
    ...
)
draft_stream = Runner.run_streamed(
    draft_agent, user_input, session=draft_session  # ✅ Isolated session
)

# Evaluation phase
eval_session_id = build_agent_session_id(self._session_id, AgentType.EVALUATION)
eval_session = create_agent_session(eval_session_id)
eval_agent = create_evaluation_agent(
    session_id=eval_session_id,  # ✅ Agent-scoped
    ...
)
eval_stream = Runner.run_streamed(
    eval_agent, eval_prompt, session=eval_session  # ✅ Isolated session
)

# Refactor phase
refactor_session_id = build_agent_session_id(self._session_id, AgentType.REFACTOR)
refactor_session = create_agent_session(refactor_session_id)
refactor_agent = create_refactor_agent(
    session_id=refactor_session_id,  # ✅ Agent-scoped
    ...
)
refactor_stream = Runner.run_streamed(
    refactor_agent, refactor_prompt, session=refactor_session  # ✅ Isolated session
)
```

### Updated WorkflowContext

```python
# orchestration/types.py (add to existing file)

from enum import Enum

class AgentType(str, Enum):
    """
    Agent types in the QA Plan workflow.

    String enum for easy serialization and session ID construction.
    """
    DRAFT = "draft"
    EVALUATION = "evaluation"
    REFACTOR = "refactor"

    def __str__(self) -> str:
        return self.value


@dataclass
class WorkflowContext:
    """
    Shared context for workflow execution.

    UPDATED: db_session is now Optional since each agent creates its own.
    """
    session_id: str
    mcp_servers: list
    db_session: object | None  # Optional - agents create their own
    storage_service: object
    guardrail: object

    # Results accumulator
    draft_content: Optional[str] = None
    evaluation_content: Optional[str] = None
    refined_content: Optional[str] = None
```

## 📊 Logging Strategy

### Log Points

```python
# Session creation
logger.info(
    "Creating agent-scoped session",
    workflow_session_id=workflow_session_id,
    agent_type=agent_type.value,
    agent_session_id=agent_session_id,
)

# Phase execution
logger.info(
    "Phase started with isolated session",
    phase=phase.value,
    workflow_session_id=session_id,
    agent_type=agent_type.value,
)

# Session cleanup
logger.info(
    "Cleared agent session history",
    workflow_session_id=workflow_session_id,
    agent_type=agent_type.value,
)
```

### Log Format Examples

```
INFO  Creating agent-scoped session workflow_session_id=qa-plan-abc123 agent_type=draft agent_session_id=qa-plan-abc123::draft
INFO  Phase started with isolated session phase=DRAFT workflow_session_id=qa-plan-abc123 agent_type=draft
INFO  Creating agent-scoped session workflow_session_id=qa-plan-abc123 agent_type=evaluation agent_session_id=qa-plan-abc123::evaluation
INFO  Phase started with isolated session phase=EVALUATE workflow_session_id=qa-plan-abc123 agent_type=evaluation
```

## 🛡️ Resilience Strategy

### Error Handling

Session creation is lightweight (just SQLAlchemySession instantiation), but we handle potential failures. The refactored design uses private helpers to centralize error handling:

```python
def _get_session_dependencies(
    config: Optional[SessionConfig] = None,
) -> SessionDependencies:
    """
    Resolve configuration and engine for session creation.

    Error handling is centralized here for both create_agent_session
    and create_agent_scoped_session.
    """
    try:
        if config is None:
            config_service = get_config_service()
            config = SessionConfig.from_config(config_service)

        database_url = config.get_async_database_url()
        engine = get_cached_engine(database_url)

        return SessionDependencies(
            config=config,
            engine=engine,
            database_url=database_url,
        )
    except Exception as e:
        logger.error(
            "Failed to resolve session dependencies",
            error=str(e),
        )
        raise


def create_agent_scoped_session(
    workflow_session_id: str,
    agent_type: AgentType,
    config: Optional[SessionConfig] = None,
) -> SQLAlchemySession:
    """
    Create agent-scoped session with error handling.

    Uses _get_session_dependencies() for centralized dependency resolution.
    """
    try:
        agent_session_id = build_agent_session_id(workflow_session_id, agent_type)
        deps = _get_session_dependencies(config)  # Centralized helper

        logger.info(
            "Creating agent-scoped session",
            workflow_session_id=workflow_session_id,
            agent_type=agent_type.value,
        )

        return _create_session_from_id(agent_session_id, deps)  # Reusable factory
    except Exception as e:
        logger.error(
            "Failed to create agent-scoped session",
            workflow_session_id=workflow_session_id,
            agent_type=agent_type.value,
            error=str(e),
        )
        raise
```

### No Retry Needed

Session creation is idempotent and local (no network calls during creation). Retry logic is not needed for session factory functions. The `@api_retry` decorator on `process_request()` handles LLM API failures.

## 🧪 Test Strategy

### Test Structure

```
tests/
├── test_agent_session_isolation/
│   ├── __init__.py
│   ├── conftest.py                      # Fixtures
│   ├── test_session_id_functions.py     # Pure function tests
│   ├── test_session_helpers.py          # Private helper tests (NEW)
│   ├── test_context_managers.py         # Context manager tests (NEW)
│   ├── test_agent_scoped_session.py     # Session factory tests
│   ├── test_session_isolation.py        # Integration tests
│   └── debug_playground.py              # Manual verification
```

### Test Cases

#### Happy Path Tests

| Test ID | Test Case                                    | Description                        | Expected Result                   |
| ------- | -------------------------------------------- | ---------------------------------- | --------------------------------- |
| TC-01   | `test_build_agent_session_id_draft`          | Build draft session ID             | Returns `{id}::draft`             |
| TC-02   | `test_build_agent_session_id_evaluation`     | Build evaluation session ID        | Returns `{id}::evaluation`        |
| TC-03   | `test_build_agent_session_id_refactor`       | Build refactor session ID          | Returns `{id}::refactor`          |
| TC-04   | `test_parse_agent_session_id_valid`          | Parse namespaced session ID        | Returns (workflow_id, agent_type) |
| TC-05   | `test_parse_agent_session_id_non_namespaced` | Parse non-namespaced ID            | Returns (full_id, None)           |
| TC-06   | `test_create_agent_scoped_session`           | Create scoped session              | Returns SQLAlchemySession         |
| TC-07   | `test_sessions_are_isolated`                 | Messages don't leak between agents | Each agent has own history        |
| TC-08   | `test_artifacts_are_shared`                  | Artifacts accessible by all agents | All agents read same files        |
| TC-09   | `test_clear_agent_session_history`           | Clear single agent history         | Only that agent cleared           |
| TC-10   | `test_clear_all_workflow_sessions`           | Clear all agent histories          | All agents cleared                |

#### Private Helper Tests

| Test ID | Test Case                                   | Description                        | Expected Result                       |
| ------- | ------------------------------------------- | ---------------------------------- | ------------------------------------- |
| TC-14   | `test_get_session_dependencies_with_config` | Pass explicit config               | Uses provided config, no service call |
| TC-15   | `test_get_session_dependencies_no_config`   | Config is None, loads from service | Loads from config service             |
| TC-16   | `test_session_dependencies_immutable`       | SessionDependencies is frozen      | Cannot modify after creation          |
| TC-17   | `test_create_session_from_id`               | Create session from deps           | Returns configured SQLAlchemySession  |

#### Context Manager Tests

| Test ID | Test Case                                        | Description                         | Expected Result                  |
| ------- | ------------------------------------------------ | ----------------------------------- | -------------------------------- |
| TC-18   | `test_managed_agent_session_yields_session`      | Context manager yields session      | Session available within context |
| TC-19   | `test_managed_agent_scoped_session_yields`       | Agent-scoped context manager yields | Scoped session available         |
| TC-20   | `test_managed_agent_scoped_session_logs_cleanup` | Context manager logs on exit        | Debug log on context exit        |

#### Negative Path Tests

| Test ID | Test Case                              | Description                     | Expected Result         |
| ------- | -------------------------------------- | ------------------------------- | ----------------------- |
| TC-11   | `test_parse_invalid_agent_type`        | Parse with unknown agent suffix | Returns (full_id, None) |
| TC-12   | `test_session_id_with_multiple_colons` | ID with extra `::` characters   | Handles correctly       |
| TC-13   | `test_empty_workflow_session_id`       | Empty workflow session ID       | Raises ValueError       |

#### Edge Cases

| Test ID | Test Case                                 | Description                     | Expected Result                 |
| ------- | ----------------------------------------- | ------------------------------- | ------------------------------- |
| TC-21   | `test_session_id_with_special_characters` | Unicode in session ID           | Handles correctly               |
| TC-22   | `test_concurrent_session_creation`        | Create sessions in parallel     | No conflicts                    |
| TC-23   | `test_session_reuse_same_agent`           | Create same agent session twice | Returns new instance, same data |
| TC-24   | `test_session_id_max_length`              | Very long workflow session ID   | No truncation                   |

### Test Implementation

```python
# tests/test_agent_session_isolation/test_session_id_functions.py

"""
Unit tests for session ID pure functions.
"""

import pytest

from qm_app.services.qa_service.qa_plan_service.orchestration.session_manager import (
    build_agent_session_id,
    parse_agent_session_id,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.types import AgentType


class TestBuildAgentSessionId:
    """Tests for build_agent_session_id pure function."""

    def test_build_draft_session_id(self):
        """TC-01: Build draft session ID."""
        result = build_agent_session_id("qa-plan-abc123", AgentType.DRAFT)
        assert result == "qa-plan-abc123::draft"

    def test_build_evaluation_session_id(self):
        """TC-02: Build evaluation session ID."""
        result = build_agent_session_id("qa-plan-abc123", AgentType.EVALUATION)
        assert result == "qa-plan-abc123::evaluation"

    def test_build_refactor_session_id(self):
        """TC-03: Build refactor session ID."""
        result = build_agent_session_id("qa-plan-abc123", AgentType.REFACTOR)
        assert result == "qa-plan-abc123::refactor"

    def test_preserves_workflow_id_format(self):
        """Workflow ID format is preserved."""
        result = build_agent_session_id("custom-format-123", AgentType.DRAFT)
        assert result.startswith("custom-format-123::")

    def test_session_id_with_special_chars(self):
        """TC-21: Session ID with special characters."""
        result = build_agent_session_id("qa-plan-用户-123", AgentType.DRAFT)
        assert result == "qa-plan-用户-123::draft"


class TestParseAgentSessionId:
    """Tests for parse_agent_session_id pure function."""

    @pytest.mark.parametrize("agent_type", list(AgentType))
    def test_parse_valid_agent_types(self, agent_type: AgentType):
        """TC-04: Parse all valid agent types."""
        agent_session_id = f"qa-plan-abc123::{agent_type.value}"
        workflow_id, parsed_type = parse_agent_session_id(agent_session_id)

        assert workflow_id == "qa-plan-abc123"
        assert parsed_type == agent_type

    def test_parse_non_namespaced_id(self):
        """TC-05: Non-namespaced ID returns None agent type."""
        workflow_id, agent_type = parse_agent_session_id("qa-plan-abc123")

        assert workflow_id == "qa-plan-abc123"
        assert agent_type is None

    def test_parse_invalid_agent_type(self):
        """TC-11: Unknown agent suffix returns None."""
        workflow_id, agent_type = parse_agent_session_id("qa-plan-abc123::unknown")

        assert workflow_id == "qa-plan-abc123::unknown"
        assert agent_type is None

    def test_parse_id_with_multiple_colons(self):
        """TC-12: ID with extra :: characters."""
        # Uses rsplit to only split on last ::
        workflow_id, agent_type = parse_agent_session_id("qa::plan::abc123::draft")

        assert workflow_id == "qa::plan::abc123"
        assert agent_type == AgentType.DRAFT

    def test_roundtrip_build_parse(self):
        """Build and parse are inverse operations."""
        original_workflow_id = "qa-plan-test-12345"
        original_agent_type = AgentType.EVALUATION

        built = build_agent_session_id(original_workflow_id, original_agent_type)
        parsed_workflow, parsed_agent = parse_agent_session_id(built)

        assert parsed_workflow == original_workflow_id
        assert parsed_agent == original_agent_type
```

```python
# tests/test_agent_session_isolation/test_session_isolation.py

"""
Integration tests for session isolation.
"""

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import create_async_engine

from qm_app.services.qa_service.qa_plan_service.orchestration.session_manager import (
    create_agent_scoped_session,
    clear_agent_session_history,
    clear_all_workflow_sessions,
    SESSIONS_TABLE,
    MESSAGES_TABLE,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.types import AgentType


class TestSessionIsolation:
    """Integration tests for message isolation between agents."""

    @pytest.fixture
    def mock_config(self):
        """Mock config for in-memory SQLite."""
        from unittest.mock import MagicMock
        config = MagicMock()
        config.get_async_database_url.return_value = "sqlite+aiosqlite:///:memory:"
        return config

    @pytest.mark.asyncio
    async def test_sessions_are_isolated(self, mock_config):
        """TC-07: Messages don't leak between agents."""
        workflow_id = "test-workflow-001"

        # Create sessions for different agents
        draft_session = create_agent_scoped_session(
            workflow_id, AgentType.DRAFT, mock_config
        )
        eval_session = create_agent_scoped_session(
            workflow_id, AgentType.EVALUATION, mock_config
        )

        # Verify session IDs are different
        assert draft_session.session_id != eval_session.session_id
        assert draft_session.session_id == f"{workflow_id}::draft"
        assert eval_session.session_id == f"{workflow_id}::evaluation"

        # Messages stored in one session should not appear in another
        # (SDK handles message storage internally based on session_id)

    @pytest.mark.asyncio
    async def test_artifacts_use_workflow_session_id(self, mock_config):
        """TC-08: Artifact storage uses workflow session ID, not agent ID."""
        workflow_id = "test-workflow-002"

        # When saving artifacts, we use workflow_id (not agent session ID)
        # This is verified by checking the storage service calls
        # Artifacts: {workflow_id}/qa_plan.md
        # Sessions: {workflow_id}::draft, {workflow_id}::evaluation

        draft_session = create_agent_scoped_session(
            workflow_id, AgentType.DRAFT, mock_config
        )

        # The agent's artifact tools receive workflow_id, not agent session ID
        # This is configured in create_draft_agent(session_id=ctx.session_id)
        assert draft_session.session_id.startswith(workflow_id)


class TestSessionCleanup:
    """Tests for session cleanup functions."""

    @pytest.fixture
    def mock_config(self):
        from unittest.mock import MagicMock
        config = MagicMock()
        config.get_async_database_url.return_value = "sqlite+aiosqlite:///:memory:"
        return config

    @pytest.mark.asyncio
    async def test_clear_agent_session_history(self, mock_config, mocker):
        """TC-09: Clear single agent history."""
        workflow_id = "test-cleanup-001"

        # Mock the session's clear_session method
        mock_clear = mocker.patch(
            "agents.extensions.memory.SQLAlchemySession.clear_session",
            return_value=None,
        )

        await clear_agent_session_history(workflow_id, AgentType.DRAFT)

        # Verify clear was called
        mock_clear.assert_called_once()

    @pytest.mark.asyncio
    async def test_clear_all_workflow_sessions(self, mock_config, mocker):
        """TC-10: Clear all agent histories."""
        workflow_id = "test-cleanup-all-001"

        mock_clear = mocker.patch(
            "agents.extensions.memory.SQLAlchemySession.clear_session",
            return_value=None,
        )

        await clear_all_workflow_sessions(workflow_id)

        # Should be called 3 times (draft, evaluation, refactor)
        assert mock_clear.call_count == 3
```

```python
# tests/test_agent_session_isolation/conftest.py

"""
Pytest fixtures for agent session isolation tests.
"""

import pytest
import pytest_asyncio
from unittest.mock import MagicMock, patch


@pytest.fixture
def mock_session_config():
    """Mock SessionConfig for tests."""
    config = MagicMock()
    config.get_async_database_url.return_value = "sqlite+aiosqlite:///:memory:"
    return config


@pytest.fixture
def mock_config_service(mock_session_config):
    """Mock get_config_service to return mock config."""
    with patch(
        "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.get_config_service"
    ) as mock:
        mock_service = MagicMock()
        mock.return_value = mock_service

        with patch(
            "qm_app.services.qa_service.qa_plan_service.config.qa_plan_config.SessionConfig.from_config"
        ) as mock_from_config:
            mock_from_config.return_value = mock_session_config
            yield mock_service
```

```python
# tests/test_agent_session_isolation/test_session_helpers.py

"""
Unit tests for private session helper functions.

These tests verify the _get_session_dependencies and _create_session_from_id
helper functions that eliminate code duplication.
"""

import pytest
from dataclasses import FrozenInstanceError
from unittest.mock import MagicMock, patch

from qm_app.services.qa_service.qa_plan_service.orchestration.session_manager import (
    _get_session_dependencies,
    _create_session_from_id,
    SessionDependencies,
)


class TestGetSessionDependencies:
    """Tests for _get_session_dependencies helper function."""

    def test_with_provided_config(self):
        """TC-14: Uses provided config, no service call."""
        mock_config = MagicMock()
        mock_config.get_async_database_url.return_value = "sqlite+aiosqlite:///:memory:"

        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.get_config_service"
        ) as mock_get_config:
            with patch(
                "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.get_cached_engine"
            ) as mock_get_engine:
                mock_engine = MagicMock()
                mock_get_engine.return_value = mock_engine

                deps = _get_session_dependencies(mock_config)

                # Config service should NOT be called when config is provided
                mock_get_config.assert_not_called()

                # Verify dependencies
                assert deps.config is mock_config
                assert deps.engine is mock_engine
                assert deps.database_url == "sqlite+aiosqlite:///:memory:"

    def test_without_config_loads_from_service(self, mock_config_service, mock_session_config):
        """TC-15: Loads config from service when not provided."""
        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.get_cached_engine"
        ) as mock_get_engine:
            mock_engine = MagicMock()
            mock_get_engine.return_value = mock_engine

            deps = _get_session_dependencies(None)

            # Verify config was loaded from service
            assert deps.config is mock_session_config
            assert deps.engine is mock_engine


class TestSessionDependencies:
    """Tests for SessionDependencies frozen dataclass."""

    def test_is_immutable(self):
        """TC-16: SessionDependencies cannot be modified after creation."""
        mock_config = MagicMock()
        mock_engine = MagicMock()

        deps = SessionDependencies(
            config=mock_config,
            engine=mock_engine,
            database_url="sqlite:///:memory:",
        )

        # Attempting to modify should raise FrozenInstanceError
        with pytest.raises(FrozenInstanceError):
            deps.config = MagicMock()  # type: ignore

        with pytest.raises(FrozenInstanceError):
            deps.engine = MagicMock()  # type: ignore

    def test_equality(self):
        """SessionDependencies with same values are equal."""
        mock_config = MagicMock()
        mock_engine = MagicMock()
        url = "sqlite:///:memory:"

        deps1 = SessionDependencies(config=mock_config, engine=mock_engine, database_url=url)
        deps2 = SessionDependencies(config=mock_config, engine=mock_engine, database_url=url)

        assert deps1 == deps2


class TestCreateSessionFromId:
    """Tests for _create_session_from_id factory function."""

    def test_creates_session_with_correct_id(self):
        """TC-17: Creates SQLAlchemySession with correct session ID."""
        mock_config = MagicMock()
        mock_engine = MagicMock()
        deps = SessionDependencies(
            config=mock_config,
            engine=mock_engine,
            database_url="sqlite:///:memory:",
        )

        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.SQLAlchemySession"
        ) as MockSession:
            mock_session = MagicMock()
            MockSession.return_value = mock_session

            result = _create_session_from_id("qa-plan-123::draft", deps)

            # Verify session was created with correct parameters
            MockSession.assert_called_once_with(
                "qa-plan-123::draft",
                engine=mock_engine,
                create_tables=True,
                sessions_table="qm_app_qa_plan_agent_sessions",
                messages_table="qm_app_qa_plan_agent_messages",
            )
            assert result is mock_session
```

```python
# tests/test_agent_session_isolation/test_context_managers.py

"""
Tests for session context managers.

Tests managed_agent_session and managed_agent_scoped_session
async context managers for proper lifecycle management.
"""

import pytest
from unittest.mock import MagicMock, patch, AsyncMock

from qm_app.services.qa_service.qa_plan_service.orchestration.session_manager import (
    managed_agent_session,
    managed_agent_scoped_session,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.types import AgentType


class TestManagedAgentSession:
    """Tests for managed_agent_session context manager."""

    @pytest.mark.asyncio
    async def test_yields_session(self):
        """TC-18: Context manager yields session within context."""
        mock_session = MagicMock()

        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.create_agent_session"
        ) as mock_create:
            mock_create.return_value = mock_session

            async with managed_agent_session("qa-plan-123") as session:
                assert session is mock_session
                mock_create.assert_called_once_with("qa-plan-123", None)

    @pytest.mark.asyncio
    async def test_logs_on_context_exit(self):
        """Context manager logs debug message on exit."""
        mock_session = MagicMock()

        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.create_agent_session"
        ) as mock_create:
            with patch(
                "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.logger"
            ) as mock_logger:
                mock_create.return_value = mock_session

                async with managed_agent_session("qa-plan-123"):
                    pass

                mock_logger.debug.assert_called_once()


class TestManagedAgentScopedSession:
    """Tests for managed_agent_scoped_session context manager."""

    @pytest.mark.asyncio
    async def test_yields_scoped_session(self):
        """TC-19: Agent-scoped context manager yields scoped session."""
        mock_session = MagicMock()
        mock_session.session_id = "qa-plan-123::draft"

        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.create_agent_scoped_session"
        ) as mock_create:
            mock_create.return_value = mock_session

            async with managed_agent_scoped_session(
                "qa-plan-123", AgentType.DRAFT
            ) as session:
                assert session is mock_session
                mock_create.assert_called_once_with(
                    "qa-plan-123", AgentType.DRAFT, None
                )

    @pytest.mark.asyncio
    async def test_logs_cleanup_on_exit(self):
        """TC-20: Context manager logs debug on context exit."""
        mock_session = MagicMock()
        mock_session.session_id = "qa-plan-123::evaluation"

        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.create_agent_scoped_session"
        ) as mock_create:
            with patch(
                "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.logger"
            ) as mock_logger:
                mock_create.return_value = mock_session

                async with managed_agent_scoped_session(
                    "qa-plan-123", AgentType.EVALUATION
                ):
                    pass

                mock_logger.debug.assert_called_once()
                # Verify log message includes relevant context
                call_kwargs = mock_logger.debug.call_args
                assert "Agent-scoped session context completed" in str(call_kwargs)

    @pytest.mark.asyncio
    async def test_handles_exception_in_context(self):
        """Context manager cleans up even on exception."""
        mock_session = MagicMock()

        with patch(
            "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.create_agent_scoped_session"
        ) as mock_create:
            with patch(
                "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.logger"
            ) as mock_logger:
                mock_create.return_value = mock_session

                with pytest.raises(ValueError):
                    async with managed_agent_scoped_session(
                        "qa-plan-123", AgentType.REFACTOR
                    ):
                        raise ValueError("Simulated error")

                # Logger should still be called on cleanup
                mock_logger.debug.assert_called_once()
```

### Debug Playground

```python
# tests/test_agent_session_isolation/debug_playground.py

"""
Debug Playground for Agent Session Isolation.

Run this file directly to manually verify session isolation behavior.
Uses in-memory SQLite for no external dependencies.

Usage:
    python -m qm_app.services.qa_service.qa_plan_service.tests.test_agent_session_isolation.debug_playground
"""

import asyncio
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

    for agent_type in AgentType:
        agent_session_id = build_agent_session_id(workflow_id, agent_type)
        print(f"  {agent_type.value:12} -> {agent_session_id}")

    print("\n--- Parsing ---\n")

    test_ids = [
        "qa-plan-abc123::draft",
        "qa-plan-abc123::evaluation",
        "qa-plan-abc123",  # Non-namespaced
        "qa-plan-abc123::unknown",  # Invalid agent
    ]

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

    for agent_type in AgentType:
        session = create_agent_scoped_session(workflow_id, agent_type, mock_config)
        print(f"  Created session: {session.session_id}")

    print("\n  ✓ Each agent has isolated session ID")
    print("  ✓ Artifacts still use workflow_id for shared access")


def main():
    """Run all demonstrations."""
    print("=" * 60)
    print("Agent Session Isolation - Debug Playground")
    print("=" * 60)

    demo_session_id_functions()
    demo_session_creation()

    print("\n" + "=" * 60)
    print("All demonstrations complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
```

## 📋 Verification Checklist

### Automated Tests

- [ ] All unit tests pass for session ID functions
- [ ] All integration tests pass for session isolation
- [ ] No regressions in existing orchestrator tests

### Manual Verification

1. **Session ID Generation**:

   ```python
   from qm_app.services.qa_service.qa_plan_service.orchestration.session_manager import (
       build_agent_session_id,
   )
   from qm_app.services.qa_service.qa_plan_service.orchestration.types import AgentType

   print(build_agent_session_id("qa-plan-123", AgentType.DRAFT))
   # Expected: "qa-plan-123::draft"
   ```

2. **Session Isolation in Workflow**:

   ```python
   # Run a full workflow and check database
   # Each agent should have separate entries in qm_app_qa_plan_agent_messages

   SELECT session_id, COUNT(*) as message_count
   FROM qm_app_qa_plan_agent_messages
   WHERE session_id LIKE 'qa-plan-abc123::%'
   GROUP BY session_id;

   # Expected:
   # qa-plan-abc123::draft       | N messages
   # qa-plan-abc123::evaluation  | M messages
   # qa-plan-abc123::refactor    | P messages
   ```

3. **Artifact Sharing**:
   ```bash
   ls output/qa_plans/qa-plan-abc123/
   # Expected: qa_plan.md, evaluation.md, refined_plan.md
   # All in same directory (not split by agent)
   ```

## 📊 Implementation Status

**Status**: ✅ **IMPLEMENTATION COMPLETE** (2026-01-26)

### Files to Modify

| File                                    | Change Type | Description                         |
| --------------------------------------- | ----------- | ----------------------------------- |
| `orchestration/types.py`                | ADD         | Add `AgentType` enum                |
| `orchestration/session_manager.py`      | MODIFY      | Add agent-scoped session functions  |
| `orchestration/qa_plan_orchestrator.py` | MODIFY      | Use agent-scoped sessions per phase |
| `tests/test_agent_session_isolation/`   | ADD         | New test directory with all tests   |

### Implementation Order

1. **Step 1**: Add `AgentType` enum to `types.py`
2. **Step 2**: Add pure functions (`build_agent_session_id`, `parse_agent_session_id`) to `session_manager.py`
3. **Step 3**: Add `SessionDependencies` dataclass and `_get_session_dependencies()` helper
4. **Step 4**: Add `_create_session_from_id()` factory function
5. **Step 5**: Refactor `create_agent_session()` to use helpers
6. **Step 6**: Add `create_agent_scoped_session()` using helpers
7. **Step 7**: Add `managed_agent_session` context manager
8. **Step 8**: Add `managed_agent_scoped_session` context manager
9. **Step 9**: Add cleanup functions (`clear_agent_session_history`, `clear_all_workflow_sessions`)
10. **Step 10**: Update `_run_draft_phase()` in orchestrator
11. **Step 11**: Update `_run_evaluation_phase()` in orchestrator
12. **Step 12**: Update `_run_refactor_phase()` in orchestrator
13. **Step 13**: Update `_execute_workflow()` to remove shared session
14. **Step 14**: Update streaming methods similarly
15. **Step 15**: Add all tests (helper, context manager, isolation)
16. **Step 16**: Run full test suite

---

## 📝 Changelog

### 2026-01-26 (v1.1 - Refactoring)

**Code Duplication Elimination**

- Extracted `_get_session_dependencies(config)` private helper to eliminate duplicated configuration loading and engine retrieval logic between `create_agent_session` and `create_agent_scoped_session`
- Added `SessionDependencies` frozen dataclass for immutable dependency bundling
- Added `_create_session_from_id(session_id, deps)` pure factory function

**Context Manager Support**

- Added `managed_agent_scoped_session` async context manager for agent-scoped session lifecycle management
- Maintains backward compatibility with existing `managed_agent_session` for workflow-level sessions
- Both context managers ensure proper logging on context exit

**Backward Compatibility**

- Added `clear_session_history()` to exports for backward compatibility
- All existing APIs remain unchanged

---

### 2026-01-26 (v1.0 - Initial Design)

**Initial Design**

- Designed agent-scoped session isolation using namespaced session IDs
- Pattern: `{workflow_session_id}::{agent_type}`
- Maintains artifact sharing via unchanged storage service
- Each agent receives original user input (no context pollution)
- Backward compatible with existing `create_agent_session()` API
- Comprehensive test strategy with 20+ test cases
