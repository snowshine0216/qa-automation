# Stage 0.3: Artifact Storage Service (Local Mode) - TDD Design

## 📋 Overview

**Stage**: 0.3 - Foundation & Infrastructure  
**Objective**: Implement artifact storage abstraction layer with local file storage for MVP.  
**Priority**: Critical (Required for content gathering and synthesis stages)  
**Estimated Effort**: 1 day  
**Dependencies**: Stage 0.2 (Configuration Service)

## 🎯 Requirements Analysis

### Functional Requirements

1. **Abstract Interface**: Create `ArtifactStorageService` abstract base class with storage-agnostic API
2. **Local File Implementation**: Implement `LocalFileStorageService` for Markdown file storage
3. **Factory Pattern**: Create `ArtifactStorageFactory` to instantiate storage based on config
4. **Session Directory Management**: Create and manage session-specific directories
5. **Metadata Tracking**: Maintain `metadata.json` for each session with timestamps and status
6. **Artifact Types**: Support 6 document types: `background`, `design`, `qa_plan`, `review`, `qa_context`, `dev_context`

### Non-Functional Requirements

1. **Performance**: Async I/O operations using `aiofiles` for non-blocking file access
2. **Reliability**: Graceful error handling for missing files/directories
3. **Extensibility**: Interface supports future RAG mode without breaking changes
4. **Testability**: Pure functions, dependency injection, no global state
5. **Concurrency Safety**: File locking for metadata operations to prevent race conditions
6. **Type Safety**: Use `DocumentType` literal in all method signatures for static analysis

### Constraints

1. **MVP Scope**: Only implement `mode: "local"`; RAG mode raises `NotImplementedError`
2. **Async-First**: All public methods must be async for consistency with agent workflows
3. **Async-Clean**: No blocking I/O calls inside async methods; use `asyncio.to_thread()` for sync operations
4. **Immutability**: Use frozen dataclasses for result types
5. **Functional Style**: Break operations into small, testable functions (10-20 lines each)

## 🏗️ Architecture Design

### Component Hierarchy

```
storage/
├── __init__.py                    # Export public API
├── artifact_storage_service.py    # Abstract interface + ArtifactSearchResult
├── local_file_storage.py          # LocalFileStorageService implementation
├── storage_factory.py             # ArtifactStorageFactory
└── metadata_manager.py            # Session metadata operations (pure functions)
```

### Storage Directory Structure

```
output/qa_plans/
└── {session_id}/
    ├── background.md      # Stage 1: Research output
    ├── design.md          # Stage 2: Context gathering output
    ├── qa_plan.md         # Stage 3: Synthesized QA plan
    ├── review.md          # Stage 4: Review history & progress
    ├── qa_context.md      # QA-specific context and requirements
    ├── dev_context.md     # Development context and technical details
    └── metadata.json      # Session metadata, timestamps, status
```

### Interface Definition

```python
# storage/artifact_storage_service.py

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, AsyncIterator, Literal, get_args

DocumentType = Literal["background", "design", "qa_plan", "review", "qa_context", "dev_context"]

# Type-safe validation using Literal's args
VALID_DOCUMENT_TYPES: frozenset[str] = frozenset(get_args(DocumentType))


def validate_document_type(document_type: str) -> DocumentType:
    """Validate and narrow document type to DocumentType literal.
    
    Returns the input as DocumentType if valid, enabling type narrowing.
    """
    if document_type not in VALID_DOCUMENT_TYPES:
        raise ValueError(
            f"Invalid document_type: '{document_type}'. "
            f"Must be one of: {sorted(VALID_DOCUMENT_TYPES)}"
        )
    return document_type  # type: ignore[return-value]


@dataclass(frozen=True)
class ArtifactSearchResult:
    """Result from semantic search (RAG mode only)."""
    session_id: str
    document_type: DocumentType
    chunk_content: str
    score: float
    metadata: dict[str, Any]


class ArtifactStorageService(ABC):
    """Abstract interface for artifact storage."""
    
    @abstractmethod
    async def save_artifact(
        self,
        session_id: str,
        stage: str,
        document_type: DocumentType,
        content: str,
        metadata: dict[str, Any],
    ) -> str:
        """Save artifact and return artifact path/ID."""
        pass
    
    @abstractmethod
    async def load_artifact(
        self,
        session_id: str,
        document_type: DocumentType,
    ) -> str:
        """Load artifact content by session and type."""
        pass
    
    @abstractmethod
    async def load_artifact_stream(
        self,
        session_id: str,
        document_type: DocumentType,
        chunk_size: int = 65536,
    ) -> AsyncIterator[str]:
        """Load artifact content as an async stream for memory efficiency.
        
        Use this for large files to avoid loading entire content into memory.
        """
        pass
    
    @abstractmethod
    async def search_artifacts(
        self,
        query: str,
        filters: dict[str, Any] | None = None,
        top_k: int = 5,
    ) -> list[ArtifactSearchResult]:
        """Semantic search across artifacts (RAG mode only)."""
        pass
    
    @abstractmethod
    async def artifact_exists(
        self,
        session_id: str,
        document_type: DocumentType,
    ) -> bool:
        """Check if artifact exists."""
        pass
    
    @abstractmethod
    async def list_session_artifacts(
        self,
        session_id: str,
    ) -> list[DocumentType]:
        """List all artifacts for a session."""
        pass
    
    @abstractmethod
    async def delete_artifact(
        self,
        session_id: str,
        document_type: DocumentType,
    ) -> bool:
        """Delete an artifact. Returns True if deleted, False if not found."""
        pass
    
    @abstractmethod
    async def get_artifact_size(
        self,
        session_id: str,
        document_type: DocumentType,
    ) -> int:
        """Get artifact file size in bytes. Returns 0 if not found."""
        pass
```

## 📝 Data Models

### Metadata Schema

```python
# storage/metadata_manager.py

from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

@dataclass(frozen=True)
class ArtifactMetadata:
    """Metadata for a single artifact."""
    document_type: str
    stage: str
    created_at: str
    updated_at: str
    size_bytes: int
    version: int = 1

@dataclass(frozen=True)
class SessionMetadata:
    """Metadata for an entire session."""
    session_id: str
    created_at: str
    updated_at: str
    status: Literal["active", "completed", "archived"]
    artifacts: dict[str, ArtifactMetadata] = field(default_factory=dict)
```

### Helper Functions (Pure, No Side Effects)

```python
# storage/metadata_manager.py

def create_artifact_metadata(
    document_type: str,
    stage: str,
    size_bytes: int,
    timestamp: datetime,
) -> ArtifactMetadata:
    """Create new artifact metadata."""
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
    """Create updated artifact metadata (immutable)."""
    return ArtifactMetadata(
        document_type=existing.document_type,
        stage=existing.stage,
        created_at=existing.created_at,
        updated_at=timestamp.isoformat(),
        size_bytes=size_bytes,
        version=existing.version + 1,
    )

def build_session_dir_path(base_path: Path, session_id: str) -> Path:
    """Build session directory path."""
    return base_path / session_id

def build_artifact_path(session_dir: Path, document_type: str) -> Path:
    """Build artifact file path."""
    return session_dir / f"{document_type}.md"

def build_metadata_path(session_dir: Path) -> Path:
    """Build metadata.json path."""
    return session_dir / "metadata.json"
```

## 🧪 Test Strategy

### Test Structure

```
tests/
├── test_storage/
│   ├── __init__.py
│   ├── test_artifact_storage_service.py   # Interface tests
│   ├── test_local_file_storage.py         # LocalFileStorage tests
│   ├── test_storage_factory.py            # Factory tests
│   └── test_metadata_manager.py           # Pure function tests
```

### Test Cases

#### Happy Path Tests

| Test ID | Test Case | Description | Expected Result |
|---------|-----------|-------------|-----------------|
| TC-01 | `test_save_artifact_creates_file` | Save artifact to new session | File created, path returned |
| TC-02 | `test_save_artifact_updates_metadata` | Save artifact updates metadata.json | Metadata updated correctly |
| TC-03 | `test_load_artifact_returns_content` | Load existing artifact | Content returned as string |
| TC-04 | `test_artifact_exists_returns_true` | Check existing artifact | Returns True |
| TC-05 | `test_list_session_artifacts` | List all artifacts in session | Returns list of document types |
| TC-06 | `test_delete_artifact_removes_file` | Delete existing artifact | File removed, returns True |
| TC-07 | `test_save_multiple_artifacts_same_session` | Save background, design, qa_plan | All files created |
| TC-08 | `test_factory_creates_local_storage` | Factory with mode="local" | Returns LocalFileStorageService |

#### Negative Path Tests

| Test ID | Test Case | Description | Expected Result |
|---------|-----------|-------------|-----------------|
| TC-11 | `test_load_artifact_not_found` | Load non-existent artifact | Raises `FileNotFoundError` |
| TC-12 | `test_artifact_exists_returns_false` | Check non-existent artifact | Returns False |
| TC-13 | `test_delete_artifact_not_found` | Delete non-existent artifact | Returns False |
| TC-14 | `test_search_artifacts_raises_not_implemented` | Call search in local mode | Raises `NotImplementedError` |
| TC-15 | `test_factory_raises_for_unknown_mode` | Factory with invalid mode | Raises `ValueError` |
| TC-16 | `test_invalid_document_type` | Save with invalid type | Raises `ValueError` |

#### Edge Cases

| Test ID | Test Case | Description | Expected Result |
|---------|-----------|-------------|-----------------|
| TC-21 | `test_save_empty_content` | Save empty string | File created with empty content |
| TC-22 | `test_save_large_content` | Save 10MB content | Completes without memory issues |
| TC-23 | `test_unicode_content` | Save content with unicode | Content preserved correctly |
| TC-24 | `test_overwrite_existing_artifact` | Save to existing artifact | Content replaced, version incremented |
| TC-25 | `test_concurrent_saves_same_session` | Parallel saves to session | All files created correctly, metadata consistent |
| TC-26 | `test_session_id_with_special_chars` | Session ID with dashes/underscores | Handles correctly |
| TC-27 | `test_concurrent_metadata_updates_no_corruption` | Parallel saves verify metadata integrity | No JSON corruption, all versions incremented |
| TC-28 | `test_load_artifact_stream_large_file` | Stream 10MB file in 64KB chunks | Memory usage stays constant |
| TC-29 | `test_get_artifact_size` | Get file size before loading | Returns correct byte count |

## 🔧 Skeleton Implementation

### Abstract Interface

```python
# storage/artifact_storage_service.py

"""
Artifact Storage Service - Abstract Interface

Provides storage abstraction for QA Plan artifacts.
Supports local file storage (MVP) and RAG/vector DB (future).
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, AsyncIterator, Literal, get_args

DocumentType = Literal["background", "design", "qa_plan", "review", "qa_context", "dev_context"]

# Single source of truth: derive from Literal type
VALID_DOCUMENT_TYPES: frozenset[str] = frozenset(get_args(DocumentType))


def validate_document_type(document_type: str) -> DocumentType:
    """Validate and narrow document type to DocumentType literal.
    
    Returns the input as DocumentType if valid, enabling type narrowing.
    """
    if document_type not in VALID_DOCUMENT_TYPES:
        raise ValueError(
            f"Invalid document_type: '{document_type}'. "
            f"Must be one of: {sorted(VALID_DOCUMENT_TYPES)}"
        )
    return document_type  # type: ignore[return-value]


@dataclass(frozen=True)
class ArtifactSearchResult:
    """Result from semantic search (RAG mode only)."""
    session_id: str
    document_type: DocumentType  # Fixed: Use DocumentType, not str
    chunk_content: str
    score: float
    metadata: dict[str, Any]


class ArtifactStorageService(ABC):
    """Abstract interface for artifact storage."""
    
    @abstractmethod
    async def save_artifact(
        self,
        session_id: str,
        stage: str,
        document_type: DocumentType,  # Fixed: Use DocumentType
        content: str,
        metadata: dict[str, Any],
    ) -> str:
        """Save artifact and return artifact path/ID."""
        pass
    
    @abstractmethod
    async def load_artifact(
        self,
        session_id: str,
        document_type: DocumentType,  # Fixed: Use DocumentType
    ) -> str:
        """Load artifact content by session and type."""
        pass
    
    @abstractmethod
    async def load_artifact_stream(
        self,
        session_id: str,
        document_type: DocumentType,
        chunk_size: int = 65536,
    ) -> AsyncIterator[str]:
        """Load artifact content as an async stream.
        
        Use this for large files (>1MB) to avoid memory spikes.
        """
        pass
    
    @abstractmethod
    async def search_artifacts(
        self,
        query: str,
        filters: dict[str, Any] | None = None,
        top_k: int = 5,
    ) -> list[ArtifactSearchResult]:
        """Semantic search across artifacts (RAG mode only)."""
        pass
    
    @abstractmethod
    async def artifact_exists(
        self,
        session_id: str,
        document_type: DocumentType,  # Fixed: Use DocumentType
    ) -> bool:
        """Check if artifact exists."""
        pass
    
    @abstractmethod
    async def list_session_artifacts(
        self,
        session_id: str,
    ) -> list[DocumentType]:  # Fixed: Return list[DocumentType]
        """List all artifacts for a session."""
        pass
    
    @abstractmethod
    async def delete_artifact(
        self,
        session_id: str,
        document_type: DocumentType,  # Fixed: Use DocumentType
    ) -> bool:
        """Delete an artifact. Returns True if deleted."""
        pass
    
    @abstractmethod
    async def get_artifact_size(
        self,
        session_id: str,
        document_type: DocumentType,
    ) -> int:
        """Get artifact file size in bytes. Returns 0 if not found."""
        pass
```

### Local File Storage Implementation

```python
# storage/local_file_storage.py

"""
Local File Storage Service

Stores artifacts as Markdown files on the local filesystem.
MVP implementation of ArtifactStorageService.

Key Design Decisions:
- Uses asyncio.to_thread() for blocking operations (mkdir, glob, exists)
- Uses filelock for metadata.json concurrency safety
- Provides streaming API for large file memory efficiency
"""

import asyncio
import json
from datetime import datetime
from pathlib import Path
from typing import Any, AsyncIterator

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
from ..config.qa_plan_config import LocalStorageConfig


# --- Pure Helper Functions (No I/O) ---

def _build_session_dir(base_path: Path, session_id: str) -> Path:
    """Build session directory path. Pure function."""
    return base_path / session_id


def _build_artifact_path(session_dir: Path, document_type: str) -> Path:
    """Build artifact file path. Pure function."""
    return session_dir / f"{document_type}.md"


def _build_metadata_path(session_dir: Path) -> Path:
    """Build metadata.json path. Pure function."""
    return session_dir / "metadata.json"


def _build_lock_path(session_dir: Path) -> Path:
    """Build metadata lock file path. Pure function."""
    return session_dir / ".metadata.lock"


def _create_updated_metadata(
    existing: dict[str, Any],
    session_name: str,
    document_type: str,
    stage: str,
    size_bytes: int,
    user_metadata: dict[str, Any],
    now: str,
) -> dict[str, Any]:
    """Create updated metadata dict. Pure function, no I/O."""
    artifacts = dict(existing.get("artifacts", {}))
    artifact_entry = artifacts.get(document_type, {})
    
    version = artifact_entry.get("version", 0) + 1
    created_at = artifact_entry.get("created_at", now)
    
    artifacts[document_type] = {
        "stage": stage,
        "created_at": created_at,
        "updated_at": now,
        "size_bytes": size_bytes,
        "version": version,
        **user_metadata,
    }
    
    return {
        "session_id": session_name,
        "created_at": existing.get("created_at", now),
        "updated_at": now,
        "status": "active",
        "artifacts": artifacts,
    }


# --- Sync I/O Operations (to be wrapped with asyncio.to_thread) ---

def _sync_mkdir(directory: Path) -> None:
    """Synchronous mkdir. Use with asyncio.to_thread()."""
    directory.mkdir(parents=True, exist_ok=True)


def _sync_glob_md_files(session_dir: Path) -> list[str]:
    """Synchronous glob for .md files. Use with asyncio.to_thread()."""
    if not session_dir.exists():
        return []
    return [
        p.stem for p in session_dir.glob("*.md")
        if p.stem in VALID_DOCUMENT_TYPES
    ]


def _sync_path_exists(path: Path) -> bool:
    """Synchronous path existence check. Use with asyncio.to_thread()."""
    return path.exists()


def _sync_get_file_size(path: Path) -> int:
    """Synchronous file size check. Use with asyncio.to_thread()."""
    try:
        return path.stat().st_size
    except FileNotFoundError:
        return 0


class LocalFileStorageService(ArtifactStorageService):
    """Store artifacts as local Markdown files.
    
    Thread-safety: Uses file locking for metadata operations.
    Async-safety: All blocking I/O wrapped in asyncio.to_thread().
    """
    
    def __init__(self, config: LocalStorageConfig):
        self._base_path = config.get_expanded_base_path()
    
    @property
    def base_path(self) -> Path:
        """Read-only access to base path."""
        return self._base_path
    
    async def save_artifact(
        self,
        session_id: str,
        stage: str,
        document_type: DocumentType,  # Fixed: Use DocumentType
        content: str,
        metadata: dict[str, Any],
    ) -> str:
        """Save artifact to local filesystem."""
        validated_type = validate_document_type(document_type)
        
        session_dir = _build_session_dir(self._base_path, session_id)
        await asyncio.to_thread(_sync_mkdir, session_dir)  # Fixed: Non-blocking mkdir
        
        artifact_path = _build_artifact_path(session_dir, validated_type)
        await self._write_content(artifact_path, content)
        
        await self._update_metadata_with_lock(
            session_dir, validated_type, stage, len(content.encode('utf-8')), metadata
        )
        
        return str(artifact_path)
    
    async def load_artifact(
        self,
        session_id: str,
        document_type: DocumentType,  # Fixed: Use DocumentType
    ) -> str:
        """Load artifact from local filesystem."""
        validated_type = validate_document_type(document_type)
        
        artifact_path = _build_artifact_path(
            _build_session_dir(self._base_path, session_id), validated_type
        )
        
        exists = await asyncio.to_thread(_sync_path_exists, artifact_path)
        if not exists:
            raise FileNotFoundError(f"Artifact not found: {artifact_path}")
        
        return await self._read_content(artifact_path)
    
    async def load_artifact_stream(
        self,
        session_id: str,
        document_type: DocumentType,
        chunk_size: int = 65536,
    ) -> AsyncIterator[str]:
        """Load artifact content as an async stream for memory efficiency.
        
        Yields content in chunks to avoid loading entire file into memory.
        Useful for artifacts >1MB.
        """
        validated_type = validate_document_type(document_type)
        
        artifact_path = _build_artifact_path(
            _build_session_dir(self._base_path, session_id), validated_type
        )
        
        exists = await asyncio.to_thread(_sync_path_exists, artifact_path)
        if not exists:
            raise FileNotFoundError(f"Artifact not found: {artifact_path}")
        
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
        document_type: DocumentType,  # Fixed: Use DocumentType
    ) -> bool:
        """Check if artifact exists."""
        validated_type = validate_document_type(document_type)
        artifact_path = _build_artifact_path(
            _build_session_dir(self._base_path, session_id), validated_type
        )
        return await asyncio.to_thread(_sync_path_exists, artifact_path)  # Fixed: Non-blocking
    
    async def list_session_artifacts(
        self,
        session_id: str,
    ) -> list[DocumentType]:  # Fixed: Return list[DocumentType]
        """List all artifacts for a session."""
        session_dir = _build_session_dir(self._base_path, session_id)
        stems = await asyncio.to_thread(_sync_glob_md_files, session_dir)  # Fixed: Non-blocking
        # Type narrow to DocumentType
        return [validate_document_type(s) for s in stems]
    
    async def delete_artifact(
        self,
        session_id: str,
        document_type: DocumentType,  # Fixed: Use DocumentType
    ) -> bool:
        """Delete an artifact."""
        validated_type = validate_document_type(document_type)
        artifact_path = _build_artifact_path(
            _build_session_dir(self._base_path, session_id), validated_type
        )
        
        exists = await asyncio.to_thread(_sync_path_exists, artifact_path)
        if not exists:
            return False
        
        await aiofiles.os.remove(artifact_path)
        return True
    
    async def get_artifact_size(
        self,
        session_id: str,
        document_type: DocumentType,
    ) -> int:
        """Get artifact file size in bytes. Returns 0 if not found."""
        validated_type = validate_document_type(document_type)
        artifact_path = _build_artifact_path(
            _build_session_dir(self._base_path, session_id), validated_type
        )
        return await asyncio.to_thread(_sync_get_file_size, artifact_path)
    
    # --- Private I/O Helper Methods ---
    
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
        document_type: str,
        stage: str,
        size_bytes: int,
        user_metadata: dict[str, Any],
    ) -> None:
        """Update metadata.json with file locking for concurrency safety.
        
        Uses filelock to prevent race conditions during read-modify-write.
        Lock acquisition is done in thread to avoid blocking event loop.
        """
        metadata_path = _build_metadata_path(session_dir)
        lock_path = _build_lock_path(session_dir)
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
                updated = _create_updated_metadata(
                    existing, session_dir.name, document_type,
                    stage, size_bytes, user_metadata, now
                )
                
                # Write atomically via temp file
                temp_path = metadata_path.with_suffix(".tmp")
                with open(temp_path, "w", encoding="utf-8") as f:
                    json.dump(updated, f, indent=2)
                temp_path.replace(metadata_path)  # Atomic rename
        
        await asyncio.to_thread(_locked_update)
    
    async def _load_metadata(self, path: Path) -> dict[str, Any]:
        """Load metadata from file or return empty dict."""
        exists = await asyncio.to_thread(_sync_path_exists, path)
        if not exists:
            return {}
        async with aiofiles.open(path, "r", encoding="utf-8") as f:
            return json.loads(await f.read())
```

### Storage Factory

```python
# storage/storage_factory.py

"""
Artifact Storage Factory

Creates storage service instances based on configuration.
"""

from ..config.qa_plan_config import ArtifactStorageConfig
from .artifact_storage_service import ArtifactStorageService
from .local_file_storage import LocalFileStorageService


class ArtifactStorageFactory:
    """Factory to create storage service based on config."""
    
    @staticmethod
    def create(config: ArtifactStorageConfig) -> ArtifactStorageService:
        """
        Create storage service based on configuration mode.
        
        Args:
            config: ArtifactStorageConfig with mode and settings
        
        Returns:
            ArtifactStorageService implementation
        
        Raises:
            ValueError: If mode is unknown
            NotImplementedError: If RAG mode requested (future)
        """
        if config.is_local_mode():
            return LocalFileStorageService(config.local)
        elif config.is_rag_mode():
            raise NotImplementedError(
                "RAG storage mode not implemented. Use mode='local' for MVP."
            )
        else:
            raise ValueError(f"Unknown storage mode: {config.mode}")
```

## 🔄 Integration Points

### With Configuration Service (Stage 0.2)

```python
from qm_app.services.configuration_service import get_config_service
from qm_app.services.qa_service.qa_plan_service.config import ArtifactStorageConfig
from qm_app.services.qa_service.qa_plan_service.storage import ArtifactStorageFactory

# Load config and create storage
config_service = get_config_service()
storage_config = ArtifactStorageConfig.from_config(config_service)
storage = ArtifactStorageFactory.create(storage_config)

# Use storage
artifact_path = await storage.save_artifact(
    session_id="session-123",
    stage="synthesis",
    document_type="qa_plan",
    content="# QA Plan\n...",
    metadata={"user_id": "user-456"},
)
```

### With Future Orchestrator (Stage 7)

```python
class QAPlanOrchestrator:
    def __init__(self, config: QAPlanServiceConfig):
        self.storage = ArtifactStorageFactory.create(config.artifact_storage)
    
    async def _save_stage_output(
        self, session_id: str, stage: str, doc_type: str, content: str
    ) -> None:
        await self.storage.save_artifact(
            session_id=session_id,
            stage=stage,
            document_type=doc_type,
            content=content,
            metadata={"timestamp": datetime.now().isoformat()},
        )
```

## 💾 Memory Usage Solutions

The current `load_artifact()` method reads the entire file into memory, which can cause memory spikes for large files (>10MB). Here are **4 solution options** ranging from simple to comprehensive:

### Option 1: Streaming API (✅ Implemented)

**Approach**: Add `load_artifact_stream()` method that yields content in chunks.

```python
# Already implemented in LocalFileStorageService
async def load_artifact_stream(
    self,
    session_id: str,
    document_type: DocumentType,
    chunk_size: int = 65536,  # 64KB chunks
) -> AsyncIterator[str]:
    """Load artifact content as an async stream."""
    async with aiofiles.open(artifact_path, "r", encoding="utf-8") as f:
        while True:
            chunk = await f.read(chunk_size)
            if not chunk:
                break
            yield chunk
```

**Usage**:
```python
# For processing large files without memory spike
async for chunk in storage.load_artifact_stream(session_id, "qa_plan"):
    process_chunk(chunk)
```

**Pros**: Memory stays constant regardless of file size  
**Cons**: Caller must handle chunked data  
**When to use**: Text processing, sending to APIs with streaming support

---

### Option 2: Size-Aware Loading (✅ Implemented)

**Approach**: Add `get_artifact_size()` method so callers can check before loading.

```python
# Already implemented in LocalFileStorageService
async def get_artifact_size(
    self,
    session_id: str,
    document_type: DocumentType,
) -> int:
    """Get artifact file size in bytes. Returns 0 if not found."""
```

**Usage**:
```python
# Check size before loading
size = await storage.get_artifact_size(session_id, "qa_plan")
if size > MAX_IN_MEMORY_SIZE:
    # Use streaming or reject operation
    raise ValueError(f"File too large: {size} bytes")
content = await storage.load_artifact(session_id, "qa_plan")
```

**Pros**: Simple, gives caller control  
**Cons**: Requires manual size check  
**When to use**: When you need to conditionally handle large files

---

### Option 3: Memory Limit with Auto-Fallback (Future Enhancement)

**Approach**: `load_artifact()` raises error if file exceeds configured limit.

```python
# Future implementation option
class LocalFileStorageService:
    def __init__(self, config: LocalStorageConfig):
        self._base_path = config.get_expanded_base_path()
        self._max_in_memory_bytes = config.max_in_memory_bytes  # e.g., 10MB

    async def load_artifact(
        self,
        session_id: str,
        document_type: DocumentType,
    ) -> str:
        size = await self.get_artifact_size(session_id, document_type)
        if size > self._max_in_memory_bytes:
            raise MemoryError(
                f"Artifact '{document_type}' is {size} bytes, "
                f"exceeds limit of {self._max_in_memory_bytes} bytes. "
                f"Use load_artifact_stream() for large files."
            )
        return await self._read_content(artifact_path)
```

**Pros**: Prevents accidental memory issues  
**Cons**: Breaking change for existing callers  
**When to use**: Production systems with strict memory budgets

---

### Option 4: Hybrid Smart Loading (Future Enhancement)

**Approach**: Add `load_artifact_smart()` that returns content OR a stream based on size.

```python
from typing import Union

@dataclass(frozen=True)
class ArtifactContent:
    """Wrapper for artifact content, either full or streaming."""
    is_streaming: bool
    content: str | None = None  # Set if is_streaming=False
    stream: AsyncIterator[str] | None = None  # Set if is_streaming=True
    size_bytes: int = 0

async def load_artifact_smart(
    self,
    session_id: str,
    document_type: DocumentType,
    stream_threshold_bytes: int = 1_000_000,  # 1MB
) -> ArtifactContent:
    """Smart load: full content for small files, streaming for large."""
    size = await self.get_artifact_size(session_id, document_type)
    
    if size <= stream_threshold_bytes:
        content = await self.load_artifact(session_id, document_type)
        return ArtifactContent(is_streaming=False, content=content, size_bytes=size)
    else:
        stream = self.load_artifact_stream(session_id, document_type)
        return ArtifactContent(is_streaming=True, stream=stream, size_bytes=size)
```

**Usage**:
```python
result = await storage.load_artifact_smart(session_id, "qa_plan")
if result.is_streaming:
    async for chunk in result.stream:
        send_to_client(chunk)
else:
    process_full_content(result.content)
```

**Pros**: Best of both worlds, automatic optimization  
**Cons**: More complex API surface  
**When to use**: When callers vary between small and large files

---

### Recommendation for MVP

1. **Implement Options 1 & 2 (Done)**: `load_artifact_stream()` and `get_artifact_size()` are now in the design
2. **Document thresholds**: Add guidance that `load_artifact()` is safe for files <10MB
3. **Defer Options 3 & 4**: Add these if memory issues are observed in production

### Memory Usage Test Cases

| Test ID | Test Case | Description | Expected Result |
|---------|-----------|-------------|-----------------|
| TC-28 | `test_load_artifact_stream_large_file` | Stream 10MB file | Memory usage stays constant |
| TC-29 | `test_get_artifact_size` | Get size before loading | Returns correct byte count |
| TC-30 | `test_stream_preserves_content` | Compare stream concat vs full load | Content matches exactly |

---

## ✅ Success Criteria

### Functional Validation
- [ ] All 6 document types supported (background, design, qa_plan, review, qa_context, dev_context)
- [ ] Save/load roundtrip preserves content exactly
- [ ] Metadata.json tracks all artifacts with versions
- [ ] Factory correctly instantiates LocalFileStorageService
- [ ] search_artifacts raises NotImplementedError
- [ ] **NEW**: Streaming API works for large files

### Code Quality
- [ ] 100% test coverage for storage module
- [ ] All async methods use aiofiles
- [ ] No mutable state in storage service
- [ ] Pure helper functions in metadata_manager.py
- [ ] **NEW**: No blocking I/O calls in async methods (use `asyncio.to_thread()`)
- [ ] **NEW**: `DocumentType` used in all method signatures (not `str`)

### Concurrency & Thread Safety
- [ ] **NEW**: Metadata updates use file locking (filelock)
- [ ] **NEW**: Concurrent saves to same session produce consistent metadata
- [ ] **NEW**: Atomic writes prevent partial JSON files

### Performance
- [ ] Large file (10MB) save/load completes in < 5 seconds
- [ ] Concurrent saves to same session work correctly
- [ ] **NEW**: Streaming load maintains constant memory usage

## 📊 Verification Checklist

```bash
# 1. Run storage tests
pytest qm_app/services/qa_service/qa_plan_service/tests/test_storage/ -v

# 2. Verify integration with config
python -c "
from qm_app.services.qa_service.qa_plan_service.storage import ArtifactStorageFactory
print('✅ Storage module importable')
"

# 3. Manual verification
python qm_app/services/qa_service/qa_plan_service/tests/debug_playground.py
```

---

**Design Status**: ✅ Complete  
**Implementation Status**: ✅ Complete (2026-01-22)  
**Test Results**: 65/65 tests passed  
**Next Stage**: 0.4 - Session Management

