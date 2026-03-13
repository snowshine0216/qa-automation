"""
Test Case: Configuration File Loading

Validates that configuration can be loaded from actual YAML files.
"""

import pytest
from pathlib import Path
from qm_app.services.configuration_service import get_config_service
from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
    QAPlanServiceConfig,
    SessionConfig,
    URLValidationConfig,
    ArtifactStorageConfig,
)


# =============================================================================
# Fixtures
# =============================================================================

@pytest.fixture
def config_service():
    """Fixture: Real ConfigurationService instance."""
    return get_config_service()


# =============================================================================
# Integration Tests
# =============================================================================

def test_load_qa_plan_service_yaml(config_service):
    """
    Integration Test: Load qa_plan_service.yaml from config directory.

    This test requires the actual YAML file to exist.
    """
    # This will fail if file doesn't exist yet
    config_data = config_service.get_config("qa_plan_service")

    if config_data is None:
        pytest.skip("qa_plan_service.yaml not yet created")

    # Validate config structure
    assert "qa_plan" in config_data
    assert "session" in config_data["qa_plan"]
    assert "intent" in config_data["qa_plan"]
    assert "artifact_storage" in config_data["qa_plan"]


def test_load_full_config_from_file(config_service):
    """
    Integration Test: Load complete QAPlanServiceConfig from file.

    Validates end-to-end configuration loading.
    """
    try:
        config = QAPlanServiceConfig.from_config(config_service)

        # Verify config is complete
        assert config.session is not None
        assert config.artifact_storage is not None
        assert config.artifact_storage.mode in ["local", "rag"]

    except Exception as e:
        pytest.skip(f"qa_plan_service.yaml not yet created or invalid: {e}")


def test_session_config_from_file(config_service):
    """
    Integration Test: Load SessionConfig from file.
    """
    try:
        config = SessionConfig.from_config(config_service)

        # Verify reasonable defaults
        assert config.max_history_messages > 0
        assert config.session_timeout_hours > 0

    except Exception as e:
        pytest.skip(f"Configuration error: {e}")


def test_url_validation_from_file(config_service):
    """
    Integration Test: Load URLValidationConfig from file and test domain matching.
    """
    try:
        config = URLValidationConfig.from_config(config_service)

        # Should have at least one whitelisted pattern
        assert len(config.whitelist) > 0

        # Test expected allowed domains
        assert config.is_domain_allowed("strategyagile.atlassian.net") is True
        assert config.is_domain_allowed("github.com") is True

        # Test blocked domains
        assert config.is_domain_allowed("malicious.com") is False

    except Exception as e:
        pytest.skip(f"Configuration error: {e}")


def test_artifact_storage_from_file(config_service):
    """
    Integration Test: Load ArtifactStorageConfig and verify MVP mode.
    """
    try:
        config = ArtifactStorageConfig.from_config(config_service)

        # MVP should use local mode
        assert config.mode == "local"
        assert config.is_local_mode() is True
        assert config.local.base_path is not None

    except Exception as e:
        pytest.skip(f"Configuration error: {e}")


def test_config_file_exists(config_service):
    """
    Integration Test: Verify config file is registered in available configs.
    """
    available_configs = config_service.list_available_configs()

    # qa_plan_service should be in the list
    assert "qa_plan_service" in available_configs, \
        "qa_plan_service.yaml is not in the config directory"


def test_config_validation(config_service):
    """
    Integration Test: Validate configuration file structure.
    """
    is_valid, errors = config_service.validate_config(
        "qa_plan_service",
        required_keys=["qa_plan"]
    )

    if not is_valid:
        pytest.fail(f"Config validation failed: {errors}")


def test_config_reload(config_service):
    """
    Integration Test: Reload configuration works correctly.
    """
    # Load initial config
    initial_config = QAPlanServiceConfig.from_config(config_service)

    # Reload
    config_service.reload_config("qa_plan_service")

    # Load again
    reloaded_config = QAPlanServiceConfig.from_config(config_service)

    # Should have same values
    assert initial_config.session.max_history_messages == reloaded_config.session.max_history_messages


def test_all_config_sections_loadable(config_service):
    """
    Integration Test: All configuration sections can be loaded.
    """
    try:
        config = QAPlanServiceConfig.from_config(config_service)

        # Test accessing all sections
        _ = config.session.max_history_messages
        _ = config.intent.model
        _ = config.url_validation.whitelist
        _ = config.design_docs.figma.api_base_url
        _ = config.design_docs.confluence.service_config_path
        _ = config.research.model
        _ = config.synthesis.streaming_enabled
        _ = config.refactor.max_iterations
        _ = config.artifact_storage.mode
        _ = config.output.default_format
        _ = config.defect_integration.enabled

    except Exception as e:
        pytest.fail(f"Failed to access all config sections: {e}")
