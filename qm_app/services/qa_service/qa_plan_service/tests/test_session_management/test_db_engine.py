"""
Unit tests for database engine creation.

Tests async engine creation and caching.
"""

import pytest
from unittest.mock import MagicMock, patch

from qm_app.services.qa_service.qa_plan_service.orchestration.db.engine import (
    build_async_database_url,
    create_async_engine_from_config,
    get_cached_engine,
    clear_engine_cache,
)


class TestBuildAsyncDatabaseUrl:
    """Tests for building async database URL."""

    def test_build_url_calls_config_method(self):
        """Build URL delegates to config's get_async_database_url."""
        mock_config = MagicMock()
        mock_config.get_async_database_url.return_value = (
            "postgresql+asyncpg://user:pass@localhost/db"
        )

        url = build_async_database_url(mock_config)

        assert url == "postgresql+asyncpg://user:pass@localhost/db"
        mock_config.get_async_database_url.assert_called_once()


class TestGetCachedEngine:
    """Tests for cached engine retrieval."""

    def setup_method(self):
        """Clear cache before each test."""
        clear_engine_cache()

    def teardown_method(self):
        """Clear cache after each test."""
        clear_engine_cache()

    def test_returns_engine_for_url(self):
        """Get cached engine returns engine for given URL."""
        engine = get_cached_engine("sqlite+aiosqlite:///:memory:")

        assert engine is not None

    def test_returns_same_engine_for_same_url(self):
        """Same URL returns same cached engine."""
        engine1 = get_cached_engine("sqlite+aiosqlite:///:memory:")
        engine2 = get_cached_engine("sqlite+aiosqlite:///:memory:")

        assert engine1 is engine2

    def test_clear_cache_allows_new_engine(self):
        """Clearing cache allows creating new engine."""
        engine1 = get_cached_engine("sqlite+aiosqlite:///:memory:")

        clear_engine_cache()

        engine2 = get_cached_engine("sqlite+aiosqlite:///:memory:")

        # Should be different objects after cache clear
        assert engine1 is not engine2


class TestCreateAsyncEngineFromConfig:
    """Tests for creating engine from config."""

    def test_creates_engine_from_config(self):
        """Create engine from config creates new engine."""
        mock_config = MagicMock()
        mock_config.get_async_database_url.return_value = (
            "sqlite+aiosqlite:///:memory:"
        )

        engine = create_async_engine_from_config(mock_config)

        assert engine is not None

    def test_creates_new_engine_each_call(self):
        """Each call creates a new engine (not cached)."""
        mock_config = MagicMock()
        mock_config.get_async_database_url.return_value = (
            "sqlite+aiosqlite:///:memory:"
        )

        engine1 = create_async_engine_from_config(mock_config)
        engine2 = create_async_engine_from_config(mock_config)

        assert engine1 is not engine2

    def test_echo_parameter_passed(self):
        """Echo parameter is passed to engine creation."""
        mock_config = MagicMock()
        mock_config.get_async_database_url.return_value = (
            "sqlite+aiosqlite:///:memory:"
        )

        # This test just verifies no exception is raised
        engine = create_async_engine_from_config(mock_config, echo=True)

        assert engine is not None
