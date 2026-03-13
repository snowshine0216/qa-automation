"""
Tests for Metadata Manager

Tests the pure functions for metadata manipulation.
All functions are side-effect free and easily testable.
"""

import pytest
from datetime import datetime
from pathlib import Path

from qm_app.services.qa_service.qa_plan_service.storage import (
    ArtifactMetadata,
    SessionMetadata,
    build_artifact_path,
    build_lock_path,
    build_metadata_path,
    build_session_dir_path,
    create_artifact_metadata,
    create_session_metadata,
    create_updated_metadata_dict,
    metadata_dict_to_session,
    update_artifact_metadata,
)
from qm_app.services.qa_service.qa_plan_service.storage.metadata_manager import _has_valid_extension


# =============================================================================
# Path Building Tests
# =============================================================================

class TestHasValidExtension:
    """Tests for _has_valid_extension helper."""

    def test_md_extension_returns_true(self):
        assert _has_valid_extension("file.md") is True

    def test_json_extension_returns_true(self):
        assert _has_valid_extension("file.json") is True

    def test_no_extension_returns_false(self):
        assert _has_valid_extension("file") is False

    def test_other_extension_returns_false(self):
        assert _has_valid_extension("file.txt") is False

    def test_md_in_middle_returns_false(self):
        assert _has_valid_extension("file.md.something") is False

    def test_uppercase_md_returns_true(self):
        # Should be case-insensitive
        assert _has_valid_extension("file.MD") is True


class TestPathBuilding:
    """Tests for path building pure functions."""

    def test_build_session_dir_path(self) -> None:
        """TC: Build session directory path correctly."""
        base = Path("/storage")
        session_id = "session-123"

        result = build_session_dir_path(base, session_id)

        assert result == Path("/storage/session-123")

    def test_build_artifact_path(self) -> None:
        """TC: Build artifact file path with .md extension."""
        session_dir = Path("/storage/session-123")

        result = build_artifact_path(session_dir, "qa_plan")

        assert result == Path("/storage/session-123/qa_plan.md")

    def test_build_artifact_path_for_data_type(self) -> None:
        """TC: Build artifact file path with .json extension for data type."""
        session_dir = Path("/storage/session-123")

        result = build_artifact_path(session_dir, "data")

        assert result == Path("/storage/session-123/data.json")
        assert result.suffix == ".json"

    def test_build_artifact_path_with_custom_filename(self) -> None:
        """TC: Build artifact path with custom filename (markdown)."""
        session_dir = Path("/storage/session-123")

        result = build_artifact_path(session_dir, "design", filename="batch_00_jira")

        assert result == Path("/storage/session-123/batch_00_jira.md")

    def test_build_artifact_path_with_custom_filename_data_type(self) -> None:
        """TC: Build artifact path with custom filename (JSON data type)."""
        session_dir = Path("/storage/session-123")

        result = build_artifact_path(session_dir, "data", filename="batch_00_tables")

        assert result == Path("/storage/session-123/batch_00_tables.json")
        assert result.suffix == ".json"

    def test_build_metadata_path(self) -> None:
        """TC: Build metadata.json path."""
        session_dir = Path("/storage/session-123")

        result = build_metadata_path(session_dir)

        assert result == Path("/storage/session-123/metadata.json")

    def test_build_lock_path(self) -> None:
        """TC: Build lock file path with dot prefix."""
        session_dir = Path("/storage/session-123")

        result = build_lock_path(session_dir)

        assert result == Path("/storage/session-123/.metadata.lock")

    @pytest.mark.parametrize("session_id", [
        "simple-id",
        "id_with_underscores",
        "id-with-dashes-123",
        "UPPER-case-ID",
    ])
    def test_build_session_dir_with_various_ids(self, session_id: str) -> None:
        """TC-26: Session ID with special chars handled correctly."""
        base = Path("/storage")
        result = build_session_dir_path(base, session_id)
        assert result.name == session_id

    def test_double_extension_not_added(self) -> None:
        """TC: Regression test - Double extension not added."""
        session_dir = Path("/storage/session-123")

        # Original bug: adding .md to filename that already has it
        result = build_artifact_path(session_dir, "qa_plan", "test_qa_plan.md")

        assert result == Path("/storage/session-123/test_qa_plan.md")
        assert ".md.md" not in str(result)

    def test_double_extension_not_added_uppercase(self) -> None:
        """TC: Regression test - Double extension not added (uppercase)."""
        session_dir = Path("/storage/session-123")

        result = build_artifact_path(session_dir, "qa_plan", "test_qa_plan.MD")

        assert result == Path("/storage/session-123/test_qa_plan.MD")
        assert ".MD.md" not in str(result)

    def test_empty_string_filename(self) -> None:
        """TC: Empty string filename falls back to document type."""
        session_dir = Path("/storage/session-123")

        # Empty string should be treated same as None -> fall back to document_type which is "qa_plan"
        result = build_artifact_path(session_dir, "qa_plan", "")

        assert result == Path("/storage/session-123/qa_plan.md")


# =============================================================================
# Artifact Metadata Tests
# =============================================================================

class TestArtifactMetadata:
    """Tests for artifact metadata creation and update."""

    def test_create_artifact_metadata(self) -> None:
        """TC: Create new artifact metadata with correct values."""
        timestamp = datetime(2024, 1, 15, 10, 30, 0)

        result = create_artifact_metadata(
            document_type="qa_plan",
            stage="synthesis",
            size_bytes=1500,
            timestamp=timestamp,
        )

        assert result.document_type == "qa_plan"
        assert result.stage == "synthesis"
        assert result.size_bytes == 1500
        assert result.version == 1
        assert result.created_at == "2024-01-15T10:30:00"
        assert result.updated_at == "2024-01-15T10:30:00"

    def test_update_artifact_metadata_increments_version(self) -> None:
        """TC-24: Update increments version number."""
        original = ArtifactMetadata(
            document_type="qa_plan",
            stage="synthesis",
            created_at="2024-01-15T10:00:00",
            updated_at="2024-01-15T10:00:00",
            size_bytes=1000,
            version=1,
        )
        new_timestamp = datetime(2024, 1, 15, 11, 0, 0)

        result = update_artifact_metadata(original, size_bytes=2000, timestamp=new_timestamp)

        assert result.version == 2
        assert result.size_bytes == 2000
        assert result.created_at == "2024-01-15T10:00:00"  # Preserved
        assert result.updated_at == "2024-01-15T11:00:00"

    def test_artifact_metadata_is_frozen(self) -> None:
        """TC: ArtifactMetadata is immutable."""
        metadata = create_artifact_metadata(
            document_type="qa_plan",
            stage="synthesis",
            size_bytes=1000,
            timestamp=datetime.now(),
        )

        with pytest.raises(AttributeError):
            metadata.version = 99  # type: ignore


# =============================================================================
# Session Metadata Tests
# =============================================================================

class TestSessionMetadata:
    """Tests for session metadata creation."""

    def test_create_session_metadata(self) -> None:
        """TC: Create new session metadata with correct values."""
        timestamp = datetime(2024, 1, 15, 10, 30, 0)

        result = create_session_metadata(
            session_id="session-123",
            timestamp=timestamp,
        )

        assert result.session_id == "session-123"
        assert result.status == "active"
        assert result.created_at == "2024-01-15T10:30:00"
        assert result.updated_at == "2024-01-15T10:30:00"
        assert result.artifacts == {}

    def test_create_session_metadata_with_status(self) -> None:
        """TC: Create session with custom status."""
        result = create_session_metadata(
            session_id="session-123",
            timestamp=datetime.now(),
            status="completed",
        )

        assert result.status == "completed"


# =============================================================================
# Metadata Dict Operations Tests
# =============================================================================

class TestMetadataDictOperations:
    """Tests for metadata dict operations (for JSON serialization)."""

    def test_create_updated_metadata_dict_new_session(self) -> None:
        """TC-02: Create metadata for new session."""
        existing: dict = {}
        now = "2024-01-15T10:30:00"

        result = create_updated_metadata_dict(
            existing=existing,
            session_id="session-123",
            document_type="qa_plan",
            stage="synthesis",
            size_bytes=1500,
            user_metadata={"user_id": "user-456"},
            now=now,
        )

        assert result["session_id"] == "session-123"
        assert result["status"] == "active"
        assert result["created_at"] == now
        assert result["updated_at"] == now
        assert "qa_plan" in result["artifacts"]
        assert result["artifacts"]["qa_plan"]["version"] == 1
        assert result["artifacts"]["qa_plan"]["user_id"] == "user-456"

    def test_create_updated_metadata_dict_existing_artifact(self) -> None:
        """TC-24: Update existing artifact increments version."""
        existing = {
            "session_id": "session-123",
            "created_at": "2024-01-15T10:00:00",
            "updated_at": "2024-01-15T10:00:00",
            "status": "active",
            "artifacts": {
                "qa_plan": {
                    "stage": "synthesis",
                    "created_at": "2024-01-15T10:00:00",
                    "updated_at": "2024-01-15T10:00:00",
                    "size_bytes": 1000,
                    "version": 1,
                },
            },
        }
        now = "2024-01-15T11:00:00"

        result = create_updated_metadata_dict(
            existing=existing,
            session_id="session-123",
            document_type="qa_plan",
            stage="synthesis",
            size_bytes=2000,
            user_metadata={},
            now=now,
        )

        # Session created_at preserved
        assert result["created_at"] == "2024-01-15T10:00:00"
        # Session updated_at changed
        assert result["updated_at"] == now
        # Artifact version incremented
        assert result["artifacts"]["qa_plan"]["version"] == 2
        # Artifact created_at preserved
        assert result["artifacts"]["qa_plan"]["created_at"] == "2024-01-15T10:00:00"

    def test_create_updated_metadata_dict_multiple_artifacts(self) -> None:
        """TC-07: Multiple artifacts in same session."""
        existing = {
            "artifacts": {
                "background": {"version": 1, "created_at": "2024-01-15T09:00:00"},
            },
        }
        now = "2024-01-15T10:00:00"

        result = create_updated_metadata_dict(
            existing=existing,
            session_id="session-123",
            document_type="design",
            stage="context",
            size_bytes=500,
            user_metadata={},
            now=now,
        )

        # Both artifacts exist
        assert "background" in result["artifacts"]
        assert "design" in result["artifacts"]
        # New artifact has version 1
        assert result["artifacts"]["design"]["version"] == 1

    def test_create_updated_metadata_dict_does_not_mutate_existing(self) -> None:
        """TC: Original dict is not mutated."""
        existing = {
            "artifacts": {"qa_plan": {"version": 1}},
        }
        original_copy = {"artifacts": {"qa_plan": {"version": 1}}}

        create_updated_metadata_dict(
            existing=existing,
            session_id="session-123",
            document_type="qa_plan",
            stage="synthesis",
            size_bytes=1000,
            user_metadata={},
            now="2024-01-15T10:00:00",
        )

        assert existing == original_copy

    def test_metadata_dict_to_session(self) -> None:
        """TC: Convert metadata dict to SessionMetadata dataclass."""
        data = {
            "session_id": "session-123",
            "created_at": "2024-01-15T10:00:00",
            "updated_at": "2024-01-15T11:00:00",
            "status": "active",
            "artifacts": {
                "qa_plan": {
                    "stage": "synthesis",
                    "created_at": "2024-01-15T10:00:00",
                    "updated_at": "2024-01-15T11:00:00",
                    "size_bytes": 1500,
                    "version": 2,
                },
            },
        }

        result = metadata_dict_to_session(data)

        assert isinstance(result, SessionMetadata)
        assert result.session_id == "session-123"
        assert len(result.artifacts) == 1
        assert "qa_plan" in result.artifacts
        assert result.artifacts["qa_plan"].version == 2
