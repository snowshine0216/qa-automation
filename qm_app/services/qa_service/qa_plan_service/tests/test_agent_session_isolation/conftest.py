"""
Pytest fixtures for agent session isolation tests.
"""

import pytest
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


@pytest.fixture
def mock_engine():
    """Mock AsyncEngine for tests."""
    engine = MagicMock()
    return engine


@pytest.fixture
def mock_get_cached_engine(mock_engine):
    """Patch get_cached_engine to return mock engine."""
    with patch(
        "qm_app.services.qa_service.qa_plan_service.orchestration.session_manager.get_cached_engine"
    ) as mock:
        mock.return_value = mock_engine
        yield mock
