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

Design Reference: docs/8_AGENT_SESSION_ISOLATION_TDD_DESIGN.md
Stage: 8 - Agent Session Isolation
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


# =============================================================================
# Private Helper: Eliminate Duplication
# =============================================================================


@dataclass(frozen=True)
class SessionDependencies:
    """
    Immutable container for session creation dependencies.

    Avoids side effects by bundling resolved config and engine.
    Frozen dataclass prevents accidental mutation.

    Attributes:
        config: Session configuration
        engine: SQLAlchemy async engine
        database_url: Database connection URL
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

    Usage:
        session = create_agent_session("qa-plan-123")
        result = await Runner.run(agent, user_input, session=session)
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
    # Private helpers (exposed for testing)
    "SessionDependencies",
    "_get_session_dependencies",
    "_create_session_from_id",
]
