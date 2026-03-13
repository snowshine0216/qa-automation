"""
Pytest Configuration and Shared Fixtures

Provides reusable fixtures for QA Plan Service tests.
"""

import pytest
from pathlib import Path
from typing import Any

from qm_app.services.qa_service.qa_plan_service.config import LocalStorageConfig


@pytest.fixture
def package_root() -> Path:
    """Fixture: QA Plan Service package root directory."""
    return Path(__file__).parent.parent


@pytest.fixture
def tmp_storage_dir(tmp_path: Path) -> Path:
    """Fixture: Temporary directory for artifact storage tests."""
    storage_dir = tmp_path / "qa_plans"
    storage_dir.mkdir(parents=True, exist_ok=True)
    return storage_dir


@pytest.fixture
def sample_session_id() -> str:
    """Fixture: Sample session ID for testing."""
    return "test-session-abc-123"


@pytest.fixture
def local_storage_config(tmp_storage_dir: Path) -> LocalStorageConfig:
    """Fixture: LocalStorageConfig pointing to temp directory."""
    return LocalStorageConfig(base_path=str(tmp_storage_dir))


@pytest.fixture
def sample_document_content() -> str:
    """Fixture: Sample markdown content for testing."""
    return """# Sample Document

## Overview
This is a sample document for testing.

## Content
- Item 1
- Item 2
"""


@pytest.fixture
def sample_artifact_metadata() -> dict[str, Any]:
    """Fixture: Sample metadata for artifact testing."""
    return {
        "user_id": "test-user-123",
        "topic": "test feature",
        "source": "unit_test",
    }
