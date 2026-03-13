"""
Unit Tests for QA Defects Service Configuration Models

Tests for frozen dataclasses loaded from qa_defects_service.yaml.
Following TDD principles with minimal mocks.
"""

import pytest
from unittest.mock import MagicMock, patch
from typing import Dict, Any

from qm_app.services.qa_service.qa_defects_service.models.qa_defects_config_models import (
    QADefectsLLMConfig,
    QADefectsBatchConfig,
    QADefectsJiraConfig,
    QADefectsGitHubConfig,
    QADefectsReportConfig,
)


# =============================================================================
# Test Fixtures
# =============================================================================


@pytest.fixture
def mock_config_service() -> MagicMock:
    """Create a mock ConfigurationService."""
    mock = MagicMock()
    return mock


@pytest.fixture
def full_config() -> Dict[str, Any]:
    """Full configuration matching qa_defects_service.yaml."""
    return {
        "qa_defects": {
            "intent": {
                "model": "meta-llama/llama-3.3-70b-instruct"
            },
            "summarize": {
                "model": {
                    "pr": "anthropic/claude-3.5-haiku",
                    "issue": "openai/gpt-5.2",
                    "default": "openai/gpt-4o"
                }
            },
            "categorize": {
                "model": "meta-llama/llama-3.3-70b-instruct"
            },
            "synthesize": {
                "model": "openai/gpt-5.2"
            },
            "batch": {
                "categorize_threshold": 20,
                "batch_size": 10,
                "max_concurrent_batches": 5
            },
            "jira": {
                "max_issues": 50,
                "allowed_domains": ["strategyagile.atlassian.net"]
            },
            "github": {
                "max_prs_per_issue": 5,
                "file_changes": {
                    "fetch_file_changes": True,
                    "include_patch": True,
                    "max_preview_lines": 20,
                    "max_files_per_item": 50,
                    "max_commits_per_pr": 50,
                    "exclude_patterns": ["*.lock", "*.min.js"],
                    "skip_details_patterns": ["*.md", "*.txt", "*.yaml"],
                    "exclude_authors": ["bot-user"]
                }
            },
            "report": {
                "output_format": "markdown",
                "include_risk_emoji": True,
                "include_risk_matrix_table": True,
                "include_grouped_recommendations": True,
                "max_defects_in_flat_view": 15
            }
        }
    }


@pytest.fixture
def empty_config() -> Dict[str, Any]:
    """Empty configuration to test defaults."""
    return {}


# =============================================================================
# QADefectsLLMConfig Tests
# =============================================================================


class TestQADefectsLLMConfig:
    """Tests for QADefectsLLMConfig dataclass."""

    def test_from_config_with_full_config(
        self, mock_config_service: MagicMock, full_config: Dict[str, Any]
    ) -> None:
        """Test loading config with all values specified."""
        mock_config_service.get_config.return_value = full_config

        config = QADefectsLLMConfig.from_config(mock_config_service)

        assert config.intent_model == "meta-llama/llama-3.3-70b-instruct"
        assert config.summarize_model_pr == "anthropic/claude-3.5-haiku"
        assert config.summarize_model_issue == "openai/gpt-5.2"
        assert config.summarize_model_default == "openai/gpt-4o"
        assert config.categorize_model == "meta-llama/llama-3.3-70b-instruct"
        assert config.synthesize_model == "openai/gpt-5.2"
        mock_config_service.get_config.assert_called_once_with("qa_defects_service")

    def test_from_config_with_defaults(
        self, mock_config_service: MagicMock, empty_config: Dict[str, Any]
    ) -> None:
        """Test loading config with fallback defaults."""
        mock_config_service.get_config.return_value = empty_config

        config = QADefectsLLMConfig.from_config(mock_config_service)

        # Verify defaults are used
        assert config.intent_model == "meta-llama/llama-3.3-70b-instruct"
        assert config.summarize_model_pr == "anthropic/claude-3.5-haiku"
        assert config.summarize_model_issue == "openai/gpt-5.2"
        assert config.summarize_model_default == "openai/gpt-4o"
        assert config.categorize_model == "meta-llama/llama-3.3-70b-instruct"
        assert config.synthesize_model == "openai/gpt-5.2"

    def test_frozen_immutability(
        self, mock_config_service: MagicMock, full_config: Dict[str, Any]
    ) -> None:
        """Test that config is frozen (immutable)."""
        mock_config_service.get_config.return_value = full_config
        config = QADefectsLLMConfig.from_config(mock_config_service)

        with pytest.raises(AttributeError):
            config.intent_model = "different-model"  # type: ignore


# =============================================================================
# QADefectsBatchConfig Tests
# =============================================================================


class TestQADefectsBatchConfig:
    """Tests for QADefectsBatchConfig dataclass."""

    def test_from_config_with_full_config(
        self, mock_config_service: MagicMock, full_config: Dict[str, Any]
    ) -> None:
        """Test loading batch config with all values specified."""
        mock_config_service.get_config.return_value = full_config

        config = QADefectsBatchConfig.from_config(mock_config_service)

        assert config.categorize_threshold == 20
        assert config.batch_size == 10
        assert config.max_concurrent_batches == 5

    def test_from_config_with_defaults(
        self, mock_config_service: MagicMock, empty_config: Dict[str, Any]
    ) -> None:
        """Test loading batch config with fallback defaults."""
        mock_config_service.get_config.return_value = empty_config

        config = QADefectsBatchConfig.from_config(mock_config_service)

        assert config.categorize_threshold == 20
        assert config.batch_size == 10
        assert config.max_concurrent_batches == 5

    def test_frozen_immutability(
        self, mock_config_service: MagicMock, full_config: Dict[str, Any]
    ) -> None:
        """Test that config is frozen (immutable)."""
        mock_config_service.get_config.return_value = full_config
        config = QADefectsBatchConfig.from_config(mock_config_service)

        with pytest.raises(AttributeError):
            config.batch_size = 50  # type: ignore


# =============================================================================
# QADefectsJiraConfig Tests
# =============================================================================


class TestQADefectsJiraConfig:
    """Tests for QADefectsJiraConfig dataclass."""

    def test_from_config_with_full_config(
        self, mock_config_service: MagicMock, full_config: Dict[str, Any]
    ) -> None:
        """Test loading Jira config with all values specified."""
        mock_config_service.get_config.return_value = full_config

        config = QADefectsJiraConfig.from_config(mock_config_service)

        assert config.max_issues == 50
        assert config.max_prs_per_issue == 5
        assert config.allowed_domains == ("strategyagile.atlassian.net",)

    def test_from_config_with_defaults(
        self, mock_config_service: MagicMock, empty_config: Dict[str, Any]
    ) -> None:
        """Test loading Jira config with fallback defaults."""
        mock_config_service.get_config.return_value = empty_config

        config = QADefectsJiraConfig.from_config(mock_config_service)

        assert config.max_issues == 50
        assert config.max_prs_per_issue == 5
        assert config.allowed_domains == ("strategyagile.atlassian.net",)

    def test_is_domain_allowed_positive(
        self, mock_config_service: MagicMock, full_config: Dict[str, Any]
    ) -> None:
        """Test domain allowlist check - valid domain."""
        mock_config_service.get_config.return_value = full_config
        config = QADefectsJiraConfig.from_config(mock_config_service)

        assert config.is_domain_allowed("strategyagile.atlassian.net") is True
        assert config.is_domain_allowed("STRATEGYAGILE.ATLASSIAN.NET") is True  # Case insensitive

    def test_is_domain_allowed_negative(
        self, mock_config_service: MagicMock, full_config: Dict[str, Any]
    ) -> None:
        """Test domain allowlist check - invalid domain."""
        mock_config_service.get_config.return_value = full_config
        config = QADefectsJiraConfig.from_config(mock_config_service)

        assert config.is_domain_allowed("evil.attacker.com") is False
        assert config.is_domain_allowed("other.atlassian.net") is False

    def test_frozen_immutability(
        self, mock_config_service: MagicMock, full_config: Dict[str, Any]
    ) -> None:
        """Test that config is frozen (immutable)."""
        mock_config_service.get_config.return_value = full_config
        config = QADefectsJiraConfig.from_config(mock_config_service)

        with pytest.raises(AttributeError):
            config.max_issues = 100  # type: ignore


# =============================================================================
# QADefectsGitHubConfig Tests
# =============================================================================


class TestQADefectsGitHubConfig:
    """Tests for QADefectsGitHubConfig dataclass."""

    def test_from_config_with_full_config(
        self, mock_config_service: MagicMock, full_config: Dict[str, Any]
    ) -> None:
        """Test loading GitHub config with all values specified."""
        mock_config_service.get_config.return_value = full_config

        config = QADefectsGitHubConfig.from_config(mock_config_service)

        assert config.max_prs_per_issue == 5
        assert config.fetch_file_changes is True
        assert config.include_patch is True
        assert config.max_preview_lines == 20
        assert config.max_files_per_item == 50
        assert config.max_commits_per_pr == 50
        assert config.exclude_patterns == ("*.lock", "*.min.js")
        assert config.skip_details_patterns == ("*.md", "*.txt", "*.yaml")
        assert config.exclude_authors == ("bot-user",)
        mock_config_service.get_config.assert_called_once_with("qa_defects_service")

    def test_from_config_with_defaults(
        self, mock_config_service: MagicMock, empty_config: Dict[str, Any]
    ) -> None:
        """Test loading GitHub config with fallback defaults."""
        mock_config_service.get_config.return_value = empty_config

        config = QADefectsGitHubConfig.from_config(mock_config_service)

        # Verify defaults are used
        assert config.max_prs_per_issue == 5
        assert config.fetch_file_changes is True
        assert config.include_patch is True
        assert config.max_preview_lines == 20
        assert config.max_files_per_item == 50
        assert config.max_commits_per_pr == 50
        # Default exclude patterns
        assert config.exclude_patterns == (
            '*.lock',
            'package-lock.json',
            'yarn.lock',
            '*.min.js',
            '*.min.css',
            '*.map'
        )
        # Default skip_details patterns
        assert config.skip_details_patterns == (
            '*.md',
            '*.txt',
            '*.yaml'
        )
        assert config.exclude_authors == ()

    def test_to_file_changes_fetch_config(
        self, mock_config_service: MagicMock, full_config: Dict[str, Any]
    ) -> None:
        """Test conversion to FileChangesFetchConfig."""
        mock_config_service.get_config.return_value = full_config
        config = QADefectsGitHubConfig.from_config(mock_config_service)

        fetch_config = config.to_file_changes_fetch_config()

        # Verify all fields are passed through correctly
        assert fetch_config.fetch_file_changes is True
        assert fetch_config.include_patch is True
        assert fetch_config.max_preview_lines == 20
        assert fetch_config.max_files_per_item == 50
        assert fetch_config.max_commits_per_pr == 50
        assert fetch_config.exclude_patterns == ("*.lock", "*.min.js")
        assert fetch_config.skip_details_patterns == ("*.md", "*.txt", "*.yaml")
        assert fetch_config.exclude_authors == ("bot-user",)

    def test_frozen_immutability(
        self, mock_config_service: MagicMock, full_config: Dict[str, Any]
    ) -> None:
        """Test that config is frozen (immutable)."""
        mock_config_service.get_config.return_value = full_config
        config = QADefectsGitHubConfig.from_config(mock_config_service)

        with pytest.raises(AttributeError):
            config.max_prs_per_issue = 10  # type: ignore


# =============================================================================
# QADefectsReportConfig Tests
# =============================================================================


class TestQADefectsReportConfig:
    """Tests for QADefectsReportConfig dataclass."""

    def test_from_config_with_full_config(
        self, mock_config_service: MagicMock, full_config: Dict[str, Any]
    ) -> None:
        """Test loading report config with all values specified."""
        mock_config_service.get_config.return_value = full_config

        config = QADefectsReportConfig.from_config(mock_config_service)

        assert config.output_format == "markdown"
        assert config.include_risk_emoji is True
        assert config.include_risk_matrix_table is True
        assert config.include_grouped_recommendations is True
        assert config.max_defects_in_flat_view == 15

    def test_from_config_with_defaults(
        self, mock_config_service: MagicMock, empty_config: Dict[str, Any]
    ) -> None:
        """Test loading report config with fallback defaults."""
        mock_config_service.get_config.return_value = empty_config

        config = QADefectsReportConfig.from_config(mock_config_service)

        assert config.output_format == "markdown"
        assert config.include_risk_emoji is True

    def test_get_risk_emoji_enabled(
        self, mock_config_service: MagicMock, full_config: Dict[str, Any]
    ) -> None:
        """Test risk emoji retrieval when enabled."""
        mock_config_service.get_config.return_value = full_config
        config = QADefectsReportConfig.from_config(mock_config_service)

        assert config.get_risk_emoji("HIGH") == "🔴"
        assert config.get_risk_emoji("High") == "🔴"
        assert config.get_risk_emoji("MEDIUM") == "🟡"
        assert config.get_risk_emoji("Medium") == "🟡"
        assert config.get_risk_emoji("LOW") == "🟢"
        assert config.get_risk_emoji("Low") == "🟢"
        assert config.get_risk_emoji("UNKNOWN") == "⚪"

    def test_get_risk_emoji_disabled(
        self, mock_config_service: MagicMock
    ) -> None:
        """Test risk emoji retrieval when disabled."""
        config_data = {
            "qa_defects": {
                "report": {
                    "include_risk_emoji": False
                }
            }
        }
        mock_config_service.get_config.return_value = config_data
        config = QADefectsReportConfig.from_config(mock_config_service)

        assert config.get_risk_emoji("HIGH") == ""
        assert config.get_risk_emoji("Medium") == ""

    def test_frozen_immutability(
        self, mock_config_service: MagicMock, full_config: Dict[str, Any]
    ) -> None:
        """Test that config is frozen (immutable)."""
        mock_config_service.get_config.return_value = full_config
        config = QADefectsReportConfig.from_config(mock_config_service)

        with pytest.raises(AttributeError):
            config.output_format = "json"  # type: ignore
