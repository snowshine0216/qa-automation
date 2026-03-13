"""
Metadata Manager - Pure Functions for Session Metadata

Contains pure helper functions for building and updating session metadata.
All functions are side-effect free and return new data structures.

Design Decisions:
- Frozen dataclasses for immutable metadata structures
- Pure functions for easy testing and predictability
- Path building functions separated from I/O operations
"""

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Literal


# =============================================================================
# Data Models
# =============================================================================

@dataclass(frozen=True)
class ArtifactMetadata:
    """
    Metadata for a single artifact.

    Attributes:
        document_type: Type of the document
        stage: Workflow stage when artifact was created
        created_at: ISO timestamp when first created
        updated_at: ISO timestamp when last updated
        size_bytes: Size of artifact content in bytes
        version: Version number (incremented on each update)
    """
    document_type: str
    stage: str
    created_at: str
    updated_at: str
    size_bytes: int
    version: int = 1


@dataclass(frozen=True)
class SessionMetadata:
    """
    Metadata for an entire session.

    Attributes:
        session_id: Unique session identifier
        created_at: ISO timestamp when session was created
        updated_at: ISO timestamp when session was last updated
        status: Current session status
        artifacts: Map of document_type to ArtifactMetadata
    """
    session_id: str
    created_at: str
    updated_at: str
    status: Literal["active", "completed", "archived"]
    artifacts: dict[str, ArtifactMetadata] = field(default_factory=dict)


# =============================================================================
# Pure Path Building Functions
# =============================================================================

def build_session_dir_path(base_path: Path, session_id: str) -> Path:
    """
    Build session directory path.

    Args:
        base_path: Base storage directory
        session_id: Unique session identifier

    Returns:
        Path to session directory
    """
    return base_path / session_id


# Valid artifact extensions
VALID_EXTENSIONS = {".md", ".json"}


def _has_valid_extension(filename: str) -> bool:
    """
    Check if filename already has a valid artifact extension.

    Args:
        filename: Filename to check

    Returns:
        True if filename ends with a valid extension
    """
    return any(filename.lower().endswith(ext) for ext in VALID_EXTENSIONS)


def _get_extension_for_document_type(document_type: str) -> str:
    """
    Get appropriate extension for document type.

    Args:
        document_type: Type of document

    Returns:
        Extension string (e.g., ".md" or ".json")
    """
    return ".json" if document_type == "data" else ".md"


def build_artifact_path(
    session_dir: Path,
    document_type: str,
    filename: str | None = None,
) -> Path:
    """
    Build artifact file path.

    Args:
        session_dir: Path to session directory
        document_type: Type of document
        filename: Optional custom filename. If None, uses document_type.
                  If filename already has a valid extension, it is preserved.

    Returns:
        Path to the artifact file
    """
    name = filename if filename else document_type

    # Only append extension if filename doesn't already have a valid one
    if _has_valid_extension(name):
        return session_dir / name

    extension = _get_extension_for_document_type(document_type)
    return session_dir / f"{name}{extension}"


def build_metadata_path(session_dir: Path) -> Path:
    """
    Build metadata.json path.

    Args:
        session_dir: Path to session directory

    Returns:
        Path to metadata.json file
    """
    return session_dir / "metadata.json"


def build_lock_path(session_dir: Path) -> Path:
    """
    Build metadata lock file path.

    Args:
        session_dir: Path to session directory

    Returns:
        Path to .metadata.lock file
    """
    return session_dir / ".metadata.lock"


# =============================================================================
# Pure Metadata Creation Functions
# =============================================================================

def create_artifact_metadata(
    document_type: str,
    stage: str,
    size_bytes: int,
    timestamp: datetime,
) -> ArtifactMetadata:
    """
    Create new artifact metadata.

    Args:
        document_type: Type of the document
        stage: Workflow stage
        size_bytes: Size of content in bytes
        timestamp: Creation timestamp

    Returns:
        New ArtifactMetadata instance
    """
    iso_timestamp = timestamp.isoformat()
    return ArtifactMetadata(
        document_type=document_type,
        stage=stage,
        created_at=iso_timestamp,
        updated_at=iso_timestamp,
        size_bytes=size_bytes,
        version=1,
    )


def update_artifact_metadata(
    existing: ArtifactMetadata,
    size_bytes: int,
    timestamp: datetime,
) -> ArtifactMetadata:
    """
    Create updated artifact metadata (immutable update).

    Preserves created_at and increments version.

    Args:
        existing: Existing metadata to update
        size_bytes: New content size in bytes
        timestamp: Update timestamp

    Returns:
        New ArtifactMetadata with updated values
    """
    return ArtifactMetadata(
        document_type=existing.document_type,
        stage=existing.stage,
        created_at=existing.created_at,
        updated_at=timestamp.isoformat(),
        size_bytes=size_bytes,
        version=existing.version + 1,
    )


def create_session_metadata(
    session_id: str,
    timestamp: datetime,
    status: Literal["active", "completed", "archived"] = "active",
) -> SessionMetadata:
    """
    Create new session metadata.

    Args:
        session_id: Unique session identifier
        timestamp: Creation timestamp
        status: Initial session status

    Returns:
        New SessionMetadata instance
    """
    iso_timestamp = timestamp.isoformat()
    return SessionMetadata(
        session_id=session_id,
        created_at=iso_timestamp,
        updated_at=iso_timestamp,
        status=status,
        artifacts={},
    )


# =============================================================================
# Metadata Dict Operations (for JSON serialization)
# =============================================================================

def create_updated_metadata_dict(
    existing: dict[str, Any],
    session_id: str,
    document_type: str,
    stage: str,
    size_bytes: int,
    user_metadata: dict[str, Any],
    now: str,
) -> dict[str, Any]:
    """
    Create updated metadata dict for JSON storage.

    Pure function that creates a new dict without mutating existing.
    Handles both new artifacts and updates to existing ones.

    Args:
        existing: Existing metadata dict (can be empty)
        session_id: Unique session identifier
        document_type: Type of document being saved
        stage: Workflow stage
        size_bytes: Size of content in bytes
        user_metadata: Additional metadata from caller
        now: ISO timestamp string

    Returns:
        New metadata dict ready for JSON serialization
    """
    # Copy existing artifacts to avoid mutation
    artifacts = dict(existing.get("artifacts", {}))
    artifact_entry = artifacts.get(document_type, {})

    # Calculate version and preserve created_at
    version = artifact_entry.get("version", 0) + 1
    created_at = artifact_entry.get("created_at", now)

    # Create new artifact entry
    artifacts[document_type] = {
        "stage": stage,
        "created_at": created_at,
        "updated_at": now,
        "size_bytes": size_bytes,
        "version": version,
        **user_metadata,
    }

    # Return complete metadata structure
    return {
        "session_id": session_id,
        "created_at": existing.get("created_at", now),
        "updated_at": now,
        "status": "active",
        "artifacts": artifacts,
    }


def metadata_dict_to_session(data: dict[str, Any]) -> SessionMetadata:
    """
    Convert metadata dict from JSON to SessionMetadata dataclass.

    Args:
        data: Metadata dict loaded from JSON

    Returns:
        SessionMetadata instance
    """
    artifacts = {}
    for doc_type, artifact_data in data.get("artifacts", {}).items():
        artifacts[doc_type] = ArtifactMetadata(
            document_type=doc_type,
            stage=artifact_data.get("stage", "unknown"),
            created_at=artifact_data.get("created_at", ""),
            updated_at=artifact_data.get("updated_at", ""),
            size_bytes=artifact_data.get("size_bytes", 0),
            version=artifact_data.get("version", 1),
        )

    return SessionMetadata(
        session_id=data.get("session_id", ""),
        created_at=data.get("created_at", ""),
        updated_at=data.get("updated_at", ""),
        status=data.get("status", "active"),
        artifacts=artifacts,
    )
