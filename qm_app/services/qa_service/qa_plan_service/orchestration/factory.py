"""
Factory functions for creating session management services.

Provides centralized creation of agent sessions with shared engine.

Design Notes:
- Factory functions encapsulate dependency injection
- Shared engine ensures single connection pool across services
- Cleanup function must be called on application shutdown
"""

from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import AsyncEngine
from agents.extensions.memory import SQLAlchemySession

from qm_app.services.qa_service.qa_plan_service.orchestration.db.engine import (
    get_cached_engine,
    build_async_database_url,
    clear_engine_cache,
)
from qm_app.services.qa_service.qa_plan_service.orchestration.session_manager import (
    SESSIONS_TABLE,
    MESSAGES_TABLE,
)

if TYPE_CHECKING:
    from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
        SessionConfig,
    )


def create_session_manager(session_config: "SessionConfig") -> SQLAlchemySession:
    """
    Create SQLAlchemySession with shared engine.

    Uses cached engine to ensure single connection pool.
    NOTE: This is a compatibility wrapper. Prefer using create_agent_session directly.

    Args:
        session_config: Session configuration instance

    Returns:
        SQLAlchemySession with shared AsyncEngine

    Example:
        from qm_app.services.configuration_service import get_config_service
        from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
            SessionConfig,
        )

        config_service = get_config_service()
        session_config = SessionConfig.from_config(config_service)
        session = create_session_manager(session_config)
    """
    import uuid
    database_url = build_async_database_url(session_config)
    engine = get_cached_engine(database_url)

    # Generate a temporary session ID for backward compatibility
    session_id = str(uuid.uuid4())

    return SQLAlchemySession(
        session_id,
        engine=engine,
        create_tables=True,
        sessions_table=SESSIONS_TABLE,
        messages_table=MESSAGES_TABLE,
    )


def get_shared_engine(session_config: "SessionConfig") -> AsyncEngine:
    """
    Get the shared engine instance.

    Use this when you need direct access to the engine for
    creating database sessions.

    Args:
        session_config: Session configuration instance

    Returns:
        Shared AsyncEngine instance
    """
    database_url = build_async_database_url(session_config)
    return get_cached_engine(database_url)


async def dispose_shared_engine(session_config: "SessionConfig") -> None:
    """
    Dispose shared engine on application shutdown.

    MUST be called during application shutdown to release connections.

    Args:
        session_config: Session configuration instance
    """
    database_url = build_async_database_url(session_config)
    engine = get_cached_engine(database_url)
    await engine.dispose()

    # Clear the cache to allow re-creation if needed
    clear_engine_cache()
