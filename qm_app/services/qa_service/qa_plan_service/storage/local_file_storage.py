"""
Local File Storage Service

Stores artifacts as Markdown files on the local filesystem.
MVP implementation of ArtifactStorageService.

Key Design Decisions:
- Uses asyncio.to_thread() for blocking operations (mkdir, glob, exists)
- Uses filelock for metadata.json concurrency safety
- Provides streaming API for large file memory efficiency
- All blocking I/O wrapped to avoid blocking the event loop
"""

import os
import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import Any, AsyncIterator, Optional

import aiofiles
import aiofiles.os
from filelock import FileLock

from .artifact_storage_service import (
    ArtifactSearchResult,
    ArtifactStorageService,
    DocumentType,
    VALID_DOCUMENT_TYPES,
    validate_document_type,
)
from .metadata_manager import (
    build_session_dir_path,
    build_artifact_path,
    build_metadata_path,
    build_lock_path,
    create_updated_metadata_dict,
)
from ..config.qa_plan_config import LocalStorageConfig


# =============================================================================
# Sync I/O Operations (to be wrapped with asyncio.to_thread)
# =============================================================================

def _sync_mkdir(directory: Path) -> None:
    """
    Synchronous mkdir.

    Use with asyncio.to_thread() to avoid blocking the event loop.

    Args:
        directory: Directory path to create
    """
    directory.mkdir(parents=True, exist_ok=True)


def _sync_glob_md_files(session_dir: Path) -> list[str]:
    """
    Synchronous glob for .md and .json files.

    Use with asyncio.to_thread() to avoid blocking the event loop.

    Args:
        session_dir: Session directory to search

    Returns:
        List of document type names (file stems) that are valid
    """
    if not session_dir.exists():
        return []
    # Collect both .md and .json files
    md_files = [
        p.stem for p in session_dir.glob("*.md")
        if p.stem in VALID_DOCUMENT_TYPES
    ]
    json_files = [
        p.stem for p in session_dir.glob("*.json")
        if p.stem in VALID_DOCUMENT_TYPES
    ]
    return list(set(md_files + json_files))  # Remove duplicates


def _sync_path_exists(path: Path) -> bool:
    """
    Synchronous path existence check.

    Use with asyncio.to_thread() to avoid blocking the event loop.

    Args:
        path: Path to check

    Returns:
        True if path exists
    """
    return path.exists()


def _sync_get_file_size(path: Path) -> int:
    """
    Synchronous file size check.

    Use with asyncio.to_thread() to avoid blocking the event loop.

    Args:
        path: Path to file

    Returns:
        File size in bytes, or 0 if not found
    """
    try:
        return path.stat().st_size
    except FileNotFoundError:
        return 0


def _sync_unlink_file(path: Path) -> None:
    """
    Synchronous file deletion.

    Use with asyncio.to_thread() for async context.

    Args:
        path: Path to file to delete
    """
    path.unlink()


def _sync_find_artifact_path(
    base_path: Path,
    session_id: str,
    document_type: str,
) -> Path | None:
    """
    Find artifact path with vague matching support.

    Priority:
    1. Exact match: {document_type}.{ext}
    2. Vague match: *{document_type}*.{ext}

    Args:
        base_path: Base storage path
        session_id: Session identifier
        document_type: Document type to search for

    Returns:
        Path to artifact if found, None otherwise
    """
    session_dir = build_session_dir_path(base_path, session_id)
    if not session_dir.exists():
        return None

    # 1. Check exact match
    exact_path = build_artifact_path(session_dir, document_type, filename=None)
    if exact_path.exists():
        return exact_path

    # 2. Vague match
    # Check all files in directory
    matches = []
    try:
        with os.scandir(session_dir) as entries:
            for entry in entries:
                if entry.name == "metadata.json":
                    continue
                # entry.is_file() uses cached direntry info - no extra syscall
                if entry.is_file() and entry.name.endswith(('.md', '.json')):
                    if document_type in entry.name:
                        matches.append(entry.path)
    except OSError:
        pass

    if matches:
        matches.sort()
        return Path(matches[0])

    return None


# =============================================================================
# Local File Storage Service
# =============================================================================

class LocalFileStorageService(ArtifactStorageService):
    """
    Store artifacts as local Markdown files.

    Thread-safety: Uses file locking for metadata operations.
    Async-safety: All blocking I/O wrapped in asyncio.to_thread().

    Storage Structure:
        {base_path}/{session_id}/
        ├── background.md
        ├── design.md
        ├── qa_plan.md
        ├── review.md
        ├── qa_context.md
        ├── dev_context.md
        └── metadata.json
    """

    def __init__(self, config: Optional[LocalStorageConfig] = None) -> None:
        """
        Initialize local file storage service.

        Args:
            config: Optional LocalStorageConfig with base_path.
                   If None, defaults to 'output/qa_plans'.
        """
        if config is None:
            self._base_path = Path("output/qa_plans").expanduser()
        else:
            self._base_path = config.get_expanded_base_path()

    @property
    def base_path(self) -> Path:
        """Read-only access to base path."""
        return self._base_path

    # =========================================================================
    # Core CRUD Operations
    # =========================================================================

    async def save_artifact(
        self,
        session_id: str,
        stage: str,
        document_type: DocumentType,
        content: str,
        metadata: dict[str, Any],
    ) -> str:
        """Save artifact to local filesystem."""
        validated_type = validate_document_type(document_type)

        session_dir = build_session_dir_path(self._base_path, session_id)
        await asyncio.to_thread(_sync_mkdir, session_dir)

        # Use filename from metadata if provided, otherwise fallback to document_type
        filename = metadata.get("filename")
        artifact_path = build_artifact_path(session_dir, validated_type, filename)
        await self._write_content(artifact_path, content)

        await self._update_metadata_with_lock(
            session_dir,
            session_id,
            validated_type,
            stage,
            len(content.encode('utf-8')),
            metadata,
        )

        return str(artifact_path)

    async def load_artifact(
        self,
        session_id: str,
        document_type: DocumentType,
    ) -> str:
        """Load artifact from local filesystem."""
        validated_type = validate_document_type(document_type)

        artifact_path = await asyncio.to_thread(
            _sync_find_artifact_path,
            self._base_path,
            session_id,
            validated_type,
        )

        if not artifact_path:
            # Construct expected path for error message
            expected_path = build_artifact_path(
                build_session_dir_path(self._base_path, session_id),
                validated_type,
                filename=None,
            )
            raise FileNotFoundError(f"Artifact not found: {expected_path} (searched for {validated_type})")

        return await self._read_content(artifact_path)

    async def load_artifact_stream(
        self,
        session_id: str,
        document_type: DocumentType,
        chunk_size: int = 65536,
    ) -> AsyncIterator[str]:
        """
        Load artifact content as an async stream for memory efficiency.

        Yields content in chunks to avoid loading entire file into memory.
        Useful for artifacts >1MB.

        Args:
            session_id: Unique session identifier
            document_type: Type of document to load
            chunk_size: Size of each chunk in bytes (default 64KB)

        Yields:
            Content chunks as strings
        """
        validated_type = validate_document_type(document_type)

        artifact_path = await asyncio.to_thread(
            _sync_find_artifact_path,
            self._base_path,
            session_id,
            validated_type,
        )

        if not artifact_path:
            expected_path = build_artifact_path(
                build_session_dir_path(self._base_path, session_id),
                validated_type,
                filename=None,
            )
            raise FileNotFoundError(f"Artifact not found: {expected_path}")

        async with aiofiles.open(artifact_path, "r", encoding="utf-8") as f:
            while True:
                chunk = await f.read(chunk_size)
                if not chunk:
                    break
                yield chunk

    async def search_artifacts(
        self,
        query: str,
        filters: dict[str, Any] | None = None,
        top_k: int = 5,
    ) -> list[ArtifactSearchResult]:
        """Search not supported in local mode."""
        raise NotImplementedError(
            "Semantic search requires RAG mode. "
            "Set artifact_storage.mode='rag' to enable."
        )

    async def artifact_exists(
        self,
        session_id: str,
        document_type: DocumentType,
    ) -> bool:
        """Check if artifact exists."""
        validated_type = validate_document_type(document_type)

        artifact_path = await asyncio.to_thread(
            _sync_find_artifact_path,
            self._base_path,
            session_id,
            validated_type,
        )
        return artifact_path is not None

    async def list_session_artifacts(
        self,
        session_id: str,
    ) -> list[DocumentType]:
        """List all artifacts for a session."""
        session_dir = build_session_dir_path(self._base_path, session_id)
        stems = await asyncio.to_thread(_sync_glob_md_files, session_dir)
        # Type narrow to DocumentType
        return [validate_document_type(s) for s in stems]

    async def delete_artifact(
        self,
        session_id: str,
        document_type: DocumentType,
    ) -> bool:
        """Delete an artifact."""
        validated_type = validate_document_type(document_type)

        artifact_path = await asyncio.to_thread(
            _sync_find_artifact_path,
            self._base_path,
            session_id,
            validated_type,
        )

        if not artifact_path:
            return False

        await asyncio.to_thread(_sync_unlink_file, artifact_path)
        return True

    async def get_artifact_size(
        self,
        session_id: str,
        document_type: DocumentType,
    ) -> int:
        """Get artifact file size in bytes. Returns 0 if not found."""
        validated_type = validate_document_type(document_type)

        artifact_path = await asyncio.to_thread(
            _sync_find_artifact_path,
            self._base_path,
            session_id,
            validated_type,
        )

        if not artifact_path:
            return 0

        return await asyncio.to_thread(_sync_get_file_size, artifact_path)

    # =========================================================================
    # Private I/O Helper Methods
    # =========================================================================

    async def _write_content(self, path: Path, content: str) -> None:
        """Write content to file asynchronously."""
        async with aiofiles.open(path, "w", encoding="utf-8") as f:
            await f.write(content)

    async def _read_content(self, path: Path) -> str:
        """Read content from file asynchronously."""
        async with aiofiles.open(path, "r", encoding="utf-8") as f:
            return await f.read()

    async def _update_metadata_with_lock(
        self,
        session_dir: Path,
        session_id: str,
        document_type: str,
        stage: str,
        size_bytes: int,
        user_metadata: dict[str, Any],
    ) -> None:
        """
        Update metadata.json with file locking for concurrency safety.

        Uses filelock to prevent race conditions during read-modify-write.
        Lock acquisition is done in thread to avoid blocking event loop.

        Args:
            session_dir: Path to session directory
            session_id: Unique session identifier
            document_type: Type of document being saved
            stage: Workflow stage
            size_bytes: Size of content in bytes
            user_metadata: Additional metadata from caller
        """
        metadata_path = build_metadata_path(session_dir)
        lock_path = build_lock_path(session_dir)
        now = datetime.now().isoformat()

        def _locked_update() -> None:
            """Perform locked read-modify-write. Runs in thread."""
            with FileLock(str(lock_path), timeout=10):
                # Read existing
                existing: dict[str, Any] = {}
                if metadata_path.exists():
                    with open(metadata_path, "r", encoding="utf-8") as f:
                        existing = json.load(f)

                # Compute updated (pure function)
                updated = create_updated_metadata_dict(
                    existing,
                    session_id,
                    document_type,
                    stage,
                    size_bytes,
                    user_metadata,
                    now,
                )

                # Write atomically via temp file
                temp_path = metadata_path.with_suffix(".tmp")
                with open(temp_path, "w", encoding="utf-8") as f:
                    json.dump(updated, f, indent=2)
                temp_path.replace(metadata_path)  # Atomic rename

        await asyncio.to_thread(_locked_update)

    async def load_metadata(self, session_id: str) -> dict[str, Any]:
        """
        Load session metadata.

        Args:
            session_id: Unique session identifier

        Returns:
            Metadata dict or empty dict if not found
        """
        metadata_path = build_metadata_path(
            build_session_dir_path(self._base_path, session_id)
        )
        exists = await asyncio.to_thread(_sync_path_exists, metadata_path)
        if not exists:
            return {}

        async with aiofiles.open(metadata_path, "r", encoding="utf-8") as f:
            return json.loads(await f.read())
