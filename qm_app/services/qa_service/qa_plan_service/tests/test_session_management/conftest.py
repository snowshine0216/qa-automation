"""
Pytest fixtures for session management tests.

Provides async database sessions and mock configurations.
"""

import pytest
import pytest_asyncio
from unittest.mock import MagicMock

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from qm_app.services.qa_service.qa_plan_service.orchestration.db.models import Base


@pytest.fixture
def mock_session_config():
    """Mock SessionConfig for tests."""
    config = MagicMock()
    config.max_history_messages = 50
    config.session_timeout_hours = 24
    config.get_async_database_url.return_value = "sqlite+aiosqlite:///:memory:"

    return config


@pytest_asyncio.fixture
async def async_engine():
    """Create in-memory SQLite engine for testing."""
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        echo=False,
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    await engine.dispose()


@pytest_asyncio.fixture
async def db_session(async_engine):
    """Create async database session for testing."""
    async_session_maker = sessionmaker(
        async_engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with async_session_maker() as session:
        yield session


@pytest.fixture
def sample_user_id() -> str:
    """Sample user ID for testing."""
    return "test-user-123"


@pytest.fixture
def sample_session_id() -> str:
    """Sample session ID for testing."""
    return "qa-plan-test-session"
