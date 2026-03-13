"""
Async SQLAlchemy Engine Creation.

Creates async database engine using Django's database configuration.

Design Notes:
- Uses lru_cache for singleton pattern without global state
- Engine-based pattern for shared connection pool
- Supports both PostgreSQL (asyncpg) and SQLite (aiosqlite) for testing
"""

from functools import lru_cache
from typing import TYPE_CHECKING

from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

if TYPE_CHECKING:
    from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
        SessionConfig,
    )


def _is_sqlite_url(database_url: str) -> bool:
    """Check if URL is for SQLite (used in testing)."""
    return database_url.startswith("sqlite")


def _build_engine_kwargs(database_url: str, echo: bool = False) -> dict:
    """
    Build engine keyword arguments based on database type.

    SQLite doesn't support pool_size and max_overflow, so we only
    add these for PostgreSQL connections.
    """
    base_kwargs = {
        "echo": echo,
    }

    # SQLite doesn't support connection pool parameters
    if not _is_sqlite_url(database_url):
        base_kwargs.update({
            "pool_pre_ping": True,  # Handle stale connections
            "pool_size": 5,
            "max_overflow": 10,
        })

    return base_kwargs


def build_async_database_url(session_config: "SessionConfig") -> str:
    """
    Build async database URL from SessionConfig.

    Uses Django's database settings via SessionConfig.get_async_database_url().

    Args:
        session_config: Session configuration instance

    Returns:
        PostgreSQL+asyncpg connection URL
    """
    return session_config.get_async_database_url()


def create_async_engine_from_config(
    session_config: "SessionConfig",
    echo: bool = False,
) -> AsyncEngine:
    """
    Create async SQLAlchemy engine from configuration.

    Note: This creates a NEW engine each time. For production use,
    use get_cached_engine() to share a single connection pool.

    Args:
        session_config: Session configuration instance
        echo: Enable SQL logging (for debugging)

    Returns:
        Configured AsyncEngine instance
    """
    database_url = build_async_database_url(session_config)
    kwargs = _build_engine_kwargs(database_url, echo)

    return create_async_engine(database_url, **kwargs)


# Cached engine for singleton pattern
@lru_cache(maxsize=1)
def get_cached_engine(database_url: str) -> AsyncEngine:
    """
    Get or create cached async engine.

    Uses functools.lru_cache for singleton pattern without global state.

    IMPORTANT: Call clear_engine_cache() during application shutdown
    before calling engine.dispose() to ensure proper cleanup.

    Args:
        database_url: Database connection URL

    Returns:
        Cached AsyncEngine instance
    """
    kwargs = _build_engine_kwargs(database_url, echo=False)
    return create_async_engine(database_url, **kwargs)


def clear_engine_cache() -> None:
    """
    Clear the engine cache.

    Call this during application shutdown to allow proper engine disposal.
    After clearing, call engine.dispose() to release connections.
    """
    get_cached_engine.cache_clear()
