"""
Artifact Storage Services

Provides storage abstraction for QA Plan artifacts:
- ArtifactStorageService: Abstract interface
- LocalFileStorageService: Local file system implementation (MVP)
- RAGStorage: RAG/vector DB implementation (future)
- ArtifactStorageFactory: Factory pattern for storage instantiation
"""

from .artifact_storage_service import (
    ArtifactSearchResult,
    ArtifactStorageService,
    DocumentType,
    VALID_DOCUMENT_TYPES,
    validate_document_type,
)
from .local_file_storage import LocalFileStorageService
from .metadata_manager import (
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
from .storage_factory import ArtifactStorageFactory

__all__ = [
    # Core interface
    "ArtifactStorageService",
    "ArtifactSearchResult",
    # Type validation
    "DocumentType",
    "VALID_DOCUMENT_TYPES",
    "validate_document_type",
    # Implementations
    "LocalFileStorageService",
    # Factory
    "ArtifactStorageFactory",
    # Metadata models
    "ArtifactMetadata",
    "SessionMetadata",
    # Metadata functions
    "build_artifact_path",
    "build_lock_path",
    "build_metadata_path",
    "build_session_dir_path",
    "create_artifact_metadata",
    "create_session_metadata",
    "create_updated_metadata_dict",
    "metadata_dict_to_session",
    "update_artifact_metadata",
]
