"""
Test Case: Configuration Model Validation

Validates that configuration models load correctly from YAML and provide
proper validation, defaults, and type safety.
"""

import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch

from qm_app.services.configuration_service import ConfigurationService
from qm_app.services.qa_service.qa_plan_service.config.qa_plan_config import (
    SessionConfig,
    IntentConfig,
    URLValidationConfig,
    FigmaAPIConfig,
    ConfluenceAPIConfig,
    DesignDocsConfig,
    ResearchConfig,
    SynthesisConfig,
    RefactorConfig,
    LocalStorageConfig,
    RAGStorageConfig,
    ArtifactStorageConfig,
    OutputConfig,
    DefectIntegrationConfig,
    QAPlanServiceConfig,
)


# =============================================================================
# Fixtures
# =============================================================================

@pytest.fixture
def mock_config_service():
    """Fixture: Mock ConfigurationService with sample config."""
    mock_service = MagicMock(spec=ConfigurationService)

    # Note: database_url is no longer in config - it's derived from Django settings
    sample_config = {
        "qa_plan": {
            "session": {
                "max_history_messages": 100,
                "session_timeout_hours": 48,
            },
            "intent": {
                "model": "gpt-4o",
            },
            "url_validation": {
                "whitelist": ["*.atlassian.net", "github.com"],
            },
            "artifact_storage": {
                "mode": "local",
                "local": {
                    "base_path": "/tmp/qa_plans",
                },
            },
            "research": {
                "model": "gpt-4o",
                "max_queries": 5,
                "max_results_per_query": 3,
            },
            "synthesis": {
                "model": "openai/gpt-5-mini",
                "streaming_enabled": True,
            },
            "refactor": {
                "model": "openai/gpt-5-mini",
                "max_iterations": 3,
            },
            "design_docs": {
                "figma": {
                    "api_base_url": "https://api.figma.com/v1",
                    # Note: access_token is now fetched from Django settings
                    "timeout_seconds": 30,
                },
                "confluence": {
                    "service_config_path": "config/confluence_service.yaml",
                },
            },
            "output": {
                "default_format": "markdown",
                "save_local": True,
                "publish_to_confluence": False,
            },
            "defect_integration": {
                "enabled": False,
                "orchestrator_config": "config/qa_defects_service.yaml",
            },
        }
    }

    mock_service.get_config.return_value = sample_config
    return mock_service


@pytest.fixture
def empty_config_service():
    """Fixture: Mock ConfigurationService with empty config."""
    mock_service = MagicMock(spec=ConfigurationService)
    mock_service.get_config.return_value = {"qa_plan": {}}
    return mock_service


# =============================================================================
# Happy Path Tests
# =============================================================================

def test_load_full_config(mock_config_service):
    """
    TC-01: Happy Path - Load complete configuration.

    Validates that all configuration sections are loaded correctly.
    """
    config = QAPlanServiceConfig.from_config(mock_config_service)

    # Verify all sections loaded
    assert config.session is not None
    assert config.intent is not None
    assert config.url_validation is not None
    assert config.design_docs is not None
    assert config.research is not None
    assert config.synthesis is not None
    assert config.refactor is not None
    assert config.artifact_storage is not None
    assert config.output is not None
    assert config.defect_integration is not None

    # Verify sample values
    assert config.session.max_history_messages == 100
    assert config.intent.model == "gpt-4o"
    assert config.artifact_storage.mode == "local"


def test_session_config_defaults(empty_config_service):
    """
    TC-02: Happy Path - SessionConfig loads with defaults.

    Validates that default values are applied correctly when not specified.
    """
    config = SessionConfig.from_config(empty_config_service)

    # Verify defaults (database_url is no longer stored - it's derived from Django settings)
    assert config.max_history_messages == 50
    assert config.session_timeout_hours == 24


def test_url_whitelist_matching(mock_config_service):
    """
    TC-03: Happy Path - URL whitelist pattern matching.

    Validates that domain whitelisting works correctly with glob patterns.
    """
    config = URLValidationConfig.from_config(mock_config_service)

    # Test whitelisted domains
    assert config.is_domain_allowed("strategyagile.atlassian.net") is True
    assert config.is_domain_allowed("github.com") is True

    # Test non-whitelisted domains
    assert config.is_domain_allowed("evil.com") is False
    assert config.is_domain_allowed("example.org") is False


def test_local_storage_mode(mock_config_service):
    """
    TC-04: Happy Path - Local storage mode configuration.

    Validates that local storage config is loaded correctly.
    """
    config = ArtifactStorageConfig.from_config(mock_config_service)

    assert config.mode == "local"
    assert config.is_local_mode() is True
    assert config.is_rag_mode() is False
    assert config.local.base_path == "/tmp/qa_plans"


def test_config_frozen_immutable():
    """
    TC-05: Happy Path - Frozen dataclasses are immutable.

    Ensures configuration objects cannot be modified after creation.
    """
    # Note: database_url is no longer stored in SessionConfig
    config = SessionConfig(
        max_history_messages=50,
        session_timeout_hours=24,
    )

    # Attempt to modify frozen dataclass
    with pytest.raises(AttributeError):
        config.max_history_messages = 100


def test_path_expansion():
    """
    TC-06: Happy Path - Path expansion for ~.

    Validates that home directory paths are expanded correctly.
    """
    config = LocalStorageConfig(base_path="~/output/qa_plans")
    expanded = config.get_expanded_base_path()

    assert "~" not in str(expanded)
    assert str(expanded).endswith("output/qa_plans")


def test_get_async_database_url(empty_config_service):
    """
    TC-07: Happy Path - Get async database URL from Django settings.

    Validates that the database URL is correctly constructed from Django settings.
    """
    config = SessionConfig.from_config(empty_config_service)

    # Mock Django settings
    mock_settings = MagicMock()
    mock_settings.DATABASES = {
        'default': {
            'USER': 'testuser',
            'PASSWORD': 'testpass',
            'HOST': 'localhost',
            'PORT': 5432,
            'NAME': 'testdb'
        }
    }

    with patch('django.conf.settings', mock_settings):
        url = config.get_async_database_url()
        assert url == "postgresql+asyncpg://testuser:testpass@localhost:5432/testdb"


def test_get_figma_access_token():
    """
    TC-08: Happy Path - Get Figma access token from Django settings.

    Validates that the Figma access token is retrieved from Django settings.
    """
    # Test with token configured
    mock_settings = MagicMock()
    mock_settings.FIGMA_ACCESS_TOKEN = "test-figma-token"

    with patch('django.conf.settings', mock_settings):
        token = FigmaAPIConfig.get_access_token()
        assert token == "test-figma-token"

    # Test with token not configured
    mock_settings_no_token = MagicMock(spec=['DEBUG'])  # No FIGMA_ACCESS_TOKEN

    with patch('django.conf.settings', mock_settings_no_token):
        token = FigmaAPIConfig.get_access_token()
        assert token is None


def test_get_tavily_api_key():
    """
    TC-09: Happy Path - Get Tavily API key from Django settings.

    Validates that the Tavily API key is retrieved from Django settings.
    """
    # Test with key configured
    mock_settings = MagicMock()
    mock_settings.TAVILY_API_KEY = "test-tavily-key"

    with patch('django.conf.settings', mock_settings):
        key = ResearchConfig.get_tavily_api_key()
        assert key == "test-tavily-key"

    # Test with key not configured
    mock_settings_no_key = MagicMock(spec=['DEBUG'])  # No TAVILY_API_KEY

    with patch('django.conf.settings', mock_settings_no_key):
        key = ResearchConfig.get_tavily_api_key()
        assert key is None


def test_intent_config_defaults(empty_config_service):
    """
    TC-10: Happy Path - IntentConfig loads with defaults.
    """
    config = IntentConfig.from_config(empty_config_service)
    assert config.model == "gpt-4o"


def test_research_config_defaults(empty_config_service):
    """
    TC-11: Happy Path - ResearchConfig loads with defaults.
    """
    config = ResearchConfig.from_config(empty_config_service)
    assert config.model == "gpt-4o"
    assert config.max_queries == 5
    assert config.max_results_per_query == 3


def test_synthesis_config_defaults(empty_config_service):
    """
    TC-12: Happy Path - SynthesisConfig loads with defaults.
    """
    config = SynthesisConfig.from_config(empty_config_service)
    assert config.model == "openai/gpt-5-mini"
    assert config.streaming_enabled is True


def test_refactor_config_defaults(empty_config_service):
    """
    TC-13: Happy Path - RefactorConfig loads with defaults.
    """
    config = RefactorConfig.from_config(empty_config_service)
    assert config.model == "openai/gpt-5-mini"
    assert config.max_iterations == 3


def test_output_config_defaults(empty_config_service):
    """
    TC-14: Happy Path - OutputConfig loads with defaults.
    """
    config = OutputConfig.from_config(empty_config_service)
    assert config.default_format == "markdown"
    assert config.save_local is True
    assert config.publish_to_confluence is False


def test_defect_integration_config_defaults(empty_config_service):
    """
    TC-15: Happy Path - DefectIntegrationConfig loads with defaults.
    """
    config = DefectIntegrationConfig.from_config(empty_config_service)
    assert config.enabled is False
    assert config.orchestrator_config == "config/qa_defects_service.yaml"


def test_figma_api_config_defaults(empty_config_service):
    """
    TC-16: Happy Path - FigmaAPIConfig loads with defaults.
    """
    config = FigmaAPIConfig.from_config(empty_config_service)
    assert config.api_base_url == "https://api.figma.com/v1"
    assert config.timeout_seconds == 30


def test_confluence_api_config_defaults(empty_config_service):
    """
    TC-17: Happy Path - ConfluenceAPIConfig loads with defaults.
    """
    config = ConfluenceAPIConfig.from_config(empty_config_service)
    assert config.service_config_path == "config/confluence_config.yaml"


def test_design_docs_config(mock_config_service):
    """
    TC-18: Happy Path - DesignDocsConfig loads nested configs.
    """
    config = DesignDocsConfig.from_config(mock_config_service)

    assert config.figma is not None
    assert config.confluence is not None
    assert config.figma.api_base_url == "https://api.figma.com/v1"
    assert config.confluence.service_config_path == "config/confluence_service.yaml"


# =============================================================================
# Negative Path Tests
# =============================================================================

def test_missing_config_file():
    """
    TC-21: Negative Path - Handle missing config file gracefully.

    Validates error handling when configuration file doesn't exist.
    """
    from qm_app.services.configuration_service import get_config_service

    config_service = get_config_service()
    result = config_service.get_config("nonexistent_config_file")

    # ConfigurationService returns None for missing files
    assert result is None


def test_invalid_yaml_syntax():
    """
    TC-22: Negative Path - Handle malformed YAML.

    Validates that invalid YAML syntax is caught and reported.
    """
    import yaml

    invalid_yaml = """
    qa_plan:
        session:
            database_url: "postgresql://localhost/test
            # Missing closing quote - invalid YAML
    """

    with pytest.raises(yaml.YAMLError):
        yaml.safe_load(invalid_yaml)


def test_non_whitelisted_domain(mock_config_service):
    """
    TC-23: Negative Path - Reject non-whitelisted domains.

    Validates that SSRF prevention works by blocking unlisted domains.
    """
    config = URLValidationConfig.from_config(mock_config_service)

    # These should all be rejected
    blocked_domains = [
        "evil.com",
        "malicious.org",
        "192.168.1.1",
        "localhost",
    ]

    for domain in blocked_domains:
        assert config.is_domain_allowed(domain) is False, \
            f"Domain {domain} should be blocked"


def test_none_config_returns_defaults():
    """
    TC-24: Negative Path - None config returns defaults.
    """
    mock_service = MagicMock(spec=ConfigurationService)
    mock_service.get_config.return_value = None

    config = SessionConfig.from_config(mock_service)
    assert config.max_history_messages == 50
    assert config.session_timeout_hours == 24


# =============================================================================
# Edge Cases
# =============================================================================

def test_empty_whitelist():
    """
    TC-31: Edge Case - Empty whitelist blocks all domains.

    Validates behavior when no domains are whitelisted.
    """
    config = URLValidationConfig(whitelist=tuple())

    assert config.is_domain_allowed("github.com") is False
    assert config.is_domain_allowed("any-domain.com") is False


def test_wildcard_whitelist():
    """
    TC-32: Edge Case - Wildcard whitelist allows all domains.

    Validates that '*' pattern matches any domain.
    """
    config = URLValidationConfig(whitelist=("*",))

    assert config.is_domain_allowed("any-domain.com") is True
    assert config.is_domain_allowed("github.com") is True
    assert config.is_domain_allowed("localhost") is True


def test_rag_mode_configuration():
    """
    TC-33: Edge Case - RAG mode configuration.

    Validates that RAG storage config is loaded when mode is 'rag'.
    """
    mock_service = MagicMock(spec=ConfigurationService)

    # Update mock to return RAG mode config
    rag_config = {
        "qa_plan": {
            "artifact_storage": {
                "mode": "rag",
                "local": {
                    "base_path": "/tmp/qa_plans",
                },
                "rag": {
                    "embedding_service": "openai",
                    "vector_store": "chroma",
                    "collection_name": "test_artifacts",
                    "embedding_model": "text-embedding-3-small",
                    "chunk_size": 500,
                    "chunk_overlap": 100,
                    "metadata_fields": ["session_id", "stage"],
                },
            },
        }
    }

    mock_service.get_config.return_value = rag_config

    config = ArtifactStorageConfig.from_config(mock_service)

    assert config.mode == "rag"
    assert config.is_rag_mode() is True
    assert config.rag is not None
    assert config.rag.vector_store == "chroma"
    assert config.rag.chunk_size == 500


def test_url_validation_case_insensitive():
    """
    TC-34: Edge Case - URL validation is case insensitive.
    """
    config = URLValidationConfig(whitelist=("*.ATLASSIAN.NET",))

    assert config.is_domain_allowed("strategyagile.atlassian.net") is True
    assert config.is_domain_allowed("STRATEGYAGILE.ATLASSIAN.NET") is True
    assert config.is_domain_allowed("StrategyAgile.Atlassian.Net") is True


def test_artifact_storage_defaults(empty_config_service):
    """
    TC-35: Edge Case - ArtifactStorageConfig loads with defaults.
    """
    config = ArtifactStorageConfig.from_config(empty_config_service)

    assert config.mode == "local"
    assert config.local.base_path == "output/qa_plans"
    assert config.rag is None


def test_url_validation_default_whitelist(empty_config_service):
    """
    TC-36: Edge Case - URLValidationConfig has sensible default whitelist.
    """
    config = URLValidationConfig.from_config(empty_config_service)

    expected_patterns = [
        "*.atlassian.net",
        "github.com",
        "figma.com",
        "*.figma.com",
        "*.microstrategy.com",
    ]

    assert set(config.whitelist) == set(expected_patterns)


def test_local_storage_path_with_relative_path():
    """
    TC-37: Edge Case - LocalStorageConfig handles relative paths.
    """
    config = LocalStorageConfig(base_path="output/qa_plans")
    expanded = config.get_expanded_base_path()

    assert isinstance(expanded, Path)
    assert str(expanded) == "output/qa_plans"


def test_rag_storage_metadata_fields_immutable():
    """
    TC-38: Edge Case - RAGStorageConfig metadata_fields is immutable tuple.
    """
    config = RAGStorageConfig(
        embedding_service="openai",
        vector_store="chroma",
        collection_name="test",
        embedding_model="text-embedding-3-small",
        chunk_size=1000,
        chunk_overlap=200,
        metadata_fields=("session_id", "stage"),
    )

    assert isinstance(config.metadata_fields, tuple)

    # Attempt to modify should fail
    with pytest.raises(AttributeError):
        config.metadata_fields = ("new_field",)
