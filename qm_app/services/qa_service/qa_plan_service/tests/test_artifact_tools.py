"""
Unit Tests for Artifact Tools.

Tests the save_artifact tool factory and handler functions.

Usage:
    source .venv/bin/activate
    pytest qm_app/services/qa_service/qa_plan_service/tests/test_artifact_tools.py -v

Design Reference: docs/4_DRAFT_AGENT_TDD_DESIGN.md
"""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from qm_app.services.shared.models.artifact import (
    SaveArtifactInput,
    SaveArtifactOutput,
)
from qm_app.services.shared.tools.artifact_tools import (
    _create_save_artifact_handler,
    create_save_artifact_tool,
)


# =============================================================================
# Fixtures
# =============================================================================


@pytest.fixture
def mock_storage_service():
    """Create a mock storage service."""
    service = MagicMock()
    service.save_artifact = AsyncMock(return_value="/path/to/artifact.md")
    return service


# =============================================================================
# Model Tests
# =============================================================================


class TestSaveArtifactInput:
    """Tests for SaveArtifactInput Pydantic model."""

    def test_create_with_required_fields(self):
        """Test creating input with required fields."""
        input_model = SaveArtifactInput(
            filename="qa_plan.md",
            content="# QA Plan",
        )
        assert input_model.filename == "qa_plan.md"
        assert input_model.content == "# QA Plan"
        assert input_model.document_type == "qa_plan"

    def test_create_with_custom_document_type(self):
        """Test creating input with custom document type."""
        input_model = SaveArtifactInput(
            filename="background.md",
            content="# Background",
            document_type="background",
        )
        assert input_model.document_type == "background"

    def test_serialization(self):
        """Test serialization to dict."""
        input_model = SaveArtifactInput(
            filename="test.md",
            content="Test content",
        )
        data = input_model.model_dump()
        assert data["filename"] == "test.md"
        assert data["content"] == "Test content"


class TestSaveArtifactOutput:
    """Tests for SaveArtifactOutput Pydantic model."""

    def test_create_success_output(self):
        """Test creating success output."""
        output = SaveArtifactOutput(
            success=True,
            artifact_path="/path/to/file.md",
            message="Saved successfully",
        )
        assert output.success is True
        assert output.artifact_path == "/path/to/file.md"
        assert output.message == "Saved successfully"

    def test_create_failure_output(self):
        """Test creating failure output."""
        output = SaveArtifactOutput(
            success=False,
            artifact_path="",
            message="Failed to save: Permission denied",
        )
        assert output.success is False
        assert output.artifact_path == ""
        assert "Failed" in output.message


# =============================================================================
# Handler Tests
# =============================================================================


class TestCreateSaveArtifactHandler:
    """Tests for _create_save_artifact_handler function."""

    @pytest.mark.asyncio
    async def test_handler_saves_artifact(self, mock_storage_service):
        """Test that handler saves artifact correctly."""
        handler = _create_save_artifact_handler(
            mock_storage_service, "test-session-123"
        )

        result = await handler(
            filename="qa_plan.md",
            content="# QA Plan\nTest content",
            document_type="qa_plan",
        )

        assert result.success is True
        assert result.artifact_path == "/path/to/artifact.md"
        assert "qa_plan.md" in result.message

    @pytest.mark.asyncio
    async def test_handler_calls_storage_correctly(self, mock_storage_service):
        """Test that handler calls storage service with correct params."""
        handler = _create_save_artifact_handler(
            mock_storage_service, "session-456"
        )

        await handler(
            filename="test.md",
            content="Test content",
            document_type="background",
        )

        mock_storage_service.save_artifact.assert_called_once_with(
            session_id="session-456",
            stage="draft",
            document_type="background",
            content="Test content",
            metadata={"filename": "test.md"},
        )

    @pytest.mark.asyncio
    async def test_handler_returns_failure_on_invalid_type(self, mock_storage_service):
        """Test that handler returns failure for invalid document type."""
        handler = _create_save_artifact_handler(
            mock_storage_service, "test-session"
        )

        result = await handler(
            filename="test.md",
            content="Content",
            document_type="invalid_type",
        )

        assert result.success is False
        assert "Invalid document type" in result.message

    @pytest.mark.asyncio
    async def test_handler_returns_failure_on_storage_error(
        self, mock_storage_service
    ):
        """Test that handler returns failure when storage fails."""
        mock_storage_service.save_artifact = AsyncMock(
            side_effect=IOError("Disk full")
        )

        handler = _create_save_artifact_handler(
            mock_storage_service, "test-session"
        )

        result = await handler(
            filename="test.md",
            content="Content",
            document_type="qa_plan",
        )

        assert result.success is False
        assert "Disk full" in result.message

    @pytest.mark.asyncio
    async def test_handler_uses_default_document_type(self, mock_storage_service):
        """Test that handler uses qa_plan as default document type."""
        handler = _create_save_artifact_handler(
            mock_storage_service, "test-session"
        )

        await handler(filename="test.md", content="Content")

        call_args = mock_storage_service.save_artifact.call_args
        assert call_args.kwargs["document_type"] == "qa_plan"


# =============================================================================
# Tool Factory Tests
# =============================================================================


class TestCreateSaveArtifactTool:
    """Tests for create_save_artifact_tool function."""

    @patch("qm_app.services.shared.tools.artifact_tools.function_tool")
    @patch("qm_app.services.shared.tools.artifact_tools._create_save_artifact_handler")
    def test_creates_function_tool(
        self, mock_create_handler, mock_function_tool, mock_storage_service
    ):
        """Test that function_tool decorator is applied."""
        mock_handler = AsyncMock()
        mock_create_handler.return_value = mock_handler
        mock_function_tool.return_value = "decorated_tool"

        result = create_save_artifact_tool(mock_storage_service, "test-session")

        mock_function_tool.assert_called_once()
        assert result == "decorated_tool"

    @patch("qm_app.services.shared.tools.artifact_tools.function_tool")
    @patch("qm_app.services.shared.tools.artifact_tools._create_save_artifact_handler")
    def test_uses_correct_name_override(
        self, mock_create_handler, mock_function_tool, mock_storage_service
    ):
        """Test that tool has correct name override."""
        mock_create_handler.return_value = AsyncMock()

        create_save_artifact_tool(mock_storage_service, "test-session")

        call_kwargs = mock_function_tool.call_args.kwargs
        assert call_kwargs["name_override"] == "save_artifact"

    @patch("qm_app.services.shared.tools.artifact_tools.function_tool")
    @patch("qm_app.services.shared.tools.artifact_tools._create_save_artifact_handler")
    def test_has_description_override(
        self, mock_create_handler, mock_function_tool, mock_storage_service
    ):
        """Test that tool has description override."""
        mock_create_handler.return_value = AsyncMock()

        create_save_artifact_tool(mock_storage_service, "test-session")

        call_kwargs = mock_function_tool.call_args.kwargs
        assert "description_override" in call_kwargs
        assert "QA plan" in call_kwargs["description_override"]

    @patch("qm_app.services.shared.tools.artifact_tools.function_tool")
    def test_creates_handler_with_storage_and_session(
        self, mock_function_tool, mock_storage_service
    ):
        """Test that handler is created with correct storage and session."""
        with patch(
            "qm_app.services.shared.tools.artifact_tools._create_save_artifact_handler"
        ) as mock_create:
            mock_create.return_value = AsyncMock()

            create_save_artifact_tool(mock_storage_service, "my-session-id")

            mock_create.assert_called_once_with(
                mock_storage_service, "my-session-id"
            )
