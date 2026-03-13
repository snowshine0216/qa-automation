"""
Tests for JQL Validation Utility.

File: qm_app/services/jira_service/utils/tests/test_jql_validation.py

Tests for validate_jql function used by the orchestration layer
to validate user-provided JQL queries.

Design Reference: docs/3_SUBAGENT_INTENT_DESIGN.md - Section 3
"""

import pytest
from unittest.mock import patch, MagicMock

from qm_app.services.qa_service.qa_defects_service.models.qa_defects_tool_models import (
    JqlValidationResult,
)


# =============================================================================
# JqlValidationResult Model Tests
# =============================================================================


class TestJqlValidationResultModel:
    """Tests for JqlValidationResult Pydantic model."""

    def test_valid_jql_validation_result(self):
        """Test creating a valid JqlValidationResult."""
        result = JqlValidationResult(
            jql_query="project = BCDA AND status = Open",
            valid=True,
            result_count=25,
            exceeded_threshold=False,
            threshold=100,
            success=True,
            error_message=None,
        )

        assert result.valid is True
        assert result.result_count == 25
        assert result.exceeded_threshold is False
        assert result.success is True

    def test_invalid_jql_validation_result(self):
        """Test JqlValidationResult for invalid JQL."""
        result = JqlValidationResult(
            jql_query="invalid jql syntax",
            valid=False,
            result_count=0,
            exceeded_threshold=False,
            threshold=100,
            success=True,  # Validation completed, JQL is just invalid
            error_message="Invalid JQL syntax: unexpected token 'jql'",
        )

        assert result.valid is False
        assert result.success is True
        assert result.error_message is not None

    def test_exceeded_threshold_result(self):
        """Test JqlValidationResult when threshold is exceeded."""
        result = JqlValidationResult(
            jql_query="project = BCDA",
            valid=True,
            result_count=250,
            exceeded_threshold=True,
            threshold=100,
            success=True,
            error_message="Query returns 250 issues, exceeds threshold of 100",
        )

        assert result.valid is True
        assert result.exceeded_threshold is True
        assert result.result_count == 250

    def test_failed_validation(self):
        """Test JqlValidationResult when validation itself fails."""
        result = JqlValidationResult(
            jql_query="project = BCDA",
            valid=False,
            result_count=0,
            exceeded_threshold=False,
            threshold=100,
            success=False,  # Validation failed to complete
            error_message="JQL validation failed: Network error",
        )

        assert result.success is False
        assert result.valid is False


# =============================================================================
# validate_jql Function Tests
# =============================================================================


class TestValidateJqlSync:
    """Tests for validate_jql_sync function."""

    @pytest.fixture
    def mock_config_service(self):
        """Mock configuration service."""
        with patch(
            "qm_app.services.jira_service.utils.jql_validation.get_config_service"
        ) as mock:
            mock_service = MagicMock()
            mock_service.get_config.return_value = {
                "qa_defects": {
                    "jira": {
                        "validation": {
                            "max_results_threshold": 100,
                            "max_query_length": 2000,
                        }
                    }
                }
            }
            mock.return_value = mock_service
            yield mock

    @pytest.fixture
    def mock_jira_search_service(self):
        """Mock JiraSearchService."""
        with patch(
            "qm_app.services.jira_service.utils.jql_validation.JiraSearchService"
        ) as mock:
            yield mock

    def test_validate_jql_query_too_long(self, mock_config_service, mock_jira_search_service):
        """Test validation fails for JQL exceeding max length."""
        from qm_app.services.jira_service.utils.jql_validation import (
            validate_jql_sync,
        )

        long_jql = "a" * 2001

        result = validate_jql_sync(long_jql)

        assert result.valid is False
        assert result.success is False
        assert "too long" in result.error_message

    def test_validate_jql_valid_query(self, mock_config_service, mock_jira_search_service):
        """Test validation passes for valid JQL."""
        from qm_app.services.jira_service.utils.jql_validation import (
            validate_jql_sync,
        )

        # Setup mock
        mock_jira_results = MagicMock()
        mock_jira_results.total = 25
        mock_service_instance = mock_jira_search_service.return_value
        mock_service_instance.validate_jql.return_value = {
            "valid": True,
            "message": "JQL query is valid",
            "results": mock_jira_results,
        }

        result = validate_jql_sync("project = BCDA AND status = Open")

        assert result.valid is True
        assert result.success is True
        assert result.result_count == 25
        assert result.exceeded_threshold is False

    def test_validate_jql_invalid_syntax(self, mock_config_service, mock_jira_search_service):
        """Test validation fails for invalid JQL syntax."""
        from qm_app.services.jira_service.utils.jql_validation import (
            validate_jql_sync,
        )

        # Setup mock
        mock_service_instance = mock_jira_search_service.return_value
        mock_service_instance.validate_jql.return_value = {
            "valid": False,
            "message": "JQL validation error: unexpected token 'xyz'",
        }

        result = validate_jql_sync("invalid xyz syntax")

        assert result.valid is False
        assert result.success is True  # Validation completed
        assert "unexpected token" in result.error_message

    def test_validate_jql_exceeds_threshold(self, mock_config_service, mock_jira_search_service):
        """Test validation reports when result count exceeds threshold."""
        from qm_app.services.jira_service.utils.jql_validation import (
            validate_jql_sync,
        )

        # Setup mock
        mock_jira_results = MagicMock()
        mock_jira_results.total = 250  # Exceeds threshold of 100
        mock_service_instance = mock_jira_search_service.return_value
        mock_service_instance.validate_jql.return_value = {
            "valid": True,
            "message": "JQL query is valid",
            "results": mock_jira_results,
        }

        result = validate_jql_sync("project = BCDA")

        assert result.valid is True
        assert result.exceeded_threshold is True
        assert result.result_count == 250
        assert result.threshold == 100

    def test_validate_jql_handles_exception(self, mock_config_service, mock_jira_search_service):
        """Test validation handles exceptions gracefully."""
        from qm_app.services.jira_service.utils.jql_validation import (
            validate_jql_sync,
        )

        # Setup mock to raise exception
        mock_service_instance = mock_jira_search_service.return_value
        mock_service_instance.validate_jql.side_effect = Exception("Network error")

        result = validate_jql_sync("project = BCDA")

        assert result.valid is False
        assert result.success is False
        assert "Network error" in result.error_message


class TestValidateJqlAsync:
    """Tests for validate_jql async function."""

    @pytest.fixture
    def mock_validate_jql_sync(self):
        """Mock the sync version of validate_jql."""
        with patch(
            "qm_app.services.jira_service.utils.jql_validation.validate_jql_sync"
        ) as mock:
            yield mock

    @pytest.mark.asyncio
    async def test_validate_jql_async_calls_sync(self, mock_validate_jql_sync):
        """Test async version calls sync version."""
        from qm_app.services.jira_service.utils.jql_validation import (
            validate_jql,
        )

        mock_validate_jql_sync.return_value = JqlValidationResult(
            jql_query="project = BCDA",
            valid=True,
            result_count=10,
            exceeded_threshold=False,
            threshold=100,
            success=True,
            error_message=None,
        )

        result = await validate_jql("project = BCDA")

        assert result.valid is True
        assert result.success is True
