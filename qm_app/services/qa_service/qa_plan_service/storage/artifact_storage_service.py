"""
Artifact Storage Service - Abstract Interface

Provides storage abstraction for QA Plan artifacts.
Supports local file storage (MVP) and RAG/vector DB (future).

Design Decisions:
- Uses DocumentType Literal for type-safe document type validation
- Async-first interface for consistency with agent workflows
- Frozen dataclasses for immutable result types
- Streaming API support for large file memory efficiency
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, AsyncIterator, Literal, get_args


# =============================================================================
# Document Types
# =============================================================================

DocumentType = Literal[
    "background",
    "design",
    "qa_plan",
    "review",
    "qa_context",
    "dev_context",
    "data",
    "evaluation",
    "refined_plan",
]

# Single source of truth: derive from Literal type
VALID_DOCUMENT_TYPES: frozenset[str] = frozenset(get_args(DocumentType))


def validate_document_type(document_type: str) -> DocumentType:
    """
    Validate and narrow document type to DocumentType literal.

    Returns the input as DocumentType if valid, enabling type narrowing.

    Args:
        document_type: String to validate

    Returns:
        The validated DocumentType

    Raises:
        ValueError: If document_type is not a valid DocumentType
    """
    if document_type not in VALID_DOCUMENT_TYPES:
        raise ValueError(
            f"Invalid document_type: '{document_type}'. "
            f"Must be one of: {sorted(VALID_DOCUMENT_TYPES)}"
        )
    return document_type  # type: ignore[return-value]


# =============================================================================
# Data Models
# =============================================================================

@dataclass(frozen=True)
class ArtifactSearchResult:
    """
    Result from semantic search (RAG mode only).

    Attributes:
        session_id: Session ID where artifact was found
        document_type: Type of the document
        chunk_content: Retrieved text chunk
        score: Similarity score (0-1)
        metadata: Additional metadata from storage
    """
    session_id: str
    document_type: DocumentType
    chunk_content: str
    score: float
    metadata: dict[str, Any]


# =============================================================================
# Abstract Interface
# =============================================================================

class ArtifactStorageService(ABC):
    """
    Abstract interface for artifact storage.

    This interface supports two storage modes:
    - Local file storage (MVP): Stores artifacts as Markdown files
    - RAG/vector DB storage (future): Stores artifacts with embeddings

    All methods are async for consistency with the agent workflow.
    """

    @abstractmethod
    async def save_artifact(
        self,
        session_id: str,
        stage: str,
        document_type: DocumentType,
        content: str,
        metadata: dict[str, Any],
    ) -> str:
        """
        Save artifact and return artifact path/ID.

        Args:
            session_id: Unique session identifier
            stage: Workflow stage (e.g., "research", "synthesis")
            document_type: Type of document to save
            content: Artifact content (Markdown text)
            metadata: Additional metadata to store

        Returns:
            Artifact path (local mode) or ID (RAG mode)
        """
        pass

    @abstractmethod
    async def load_artifact(
        self,
        session_id: str,
        document_type: DocumentType,
    ) -> str:
        """
        Load artifact content by session and type.

        Args:
            session_id: Unique session identifier
            document_type: Type of document to load

        Returns:
            Artifact content as string

        Raises:
            FileNotFoundError: If artifact does not exist
        """
        pass

    @abstractmethod
    async def load_artifact_stream(
        self,
        session_id: str,
        document_type: DocumentType,
        chunk_size: int = 65536,
    ) -> AsyncIterator[str]:
        """
        Load artifact content as an async stream for memory efficiency.

        Use this for large files (>1MB) to avoid memory spikes.
        Yields content in chunks to maintain constant memory usage.

        Args:
            session_id: Unique session identifier
            document_type: Type of document to load
            chunk_size: Size of each chunk in bytes (default 64KB)

        Yields:
            Content chunks as strings

        Raises:
            FileNotFoundError: If artifact does not exist
        """
        pass

    @abstractmethod
    async def search_artifacts(
        self,
        query: str,
        filters: dict[str, Any] | None = None,
        top_k: int = 5,
    ) -> list[ArtifactSearchResult]:
        """
        Semantic search across artifacts (RAG mode only).

        Args:
            query: Search query text
            filters: Optional filters (e.g., {"session_id": "..."})
            top_k: Maximum number of results to return

        Returns:
            List of search results sorted by relevance

        Raises:
            NotImplementedError: In local mode (no semantic search)
        """
        pass

    @abstractmethod
    async def artifact_exists(
        self,
        session_id: str,
        document_type: DocumentType,
    ) -> bool:
        """
        Check if artifact exists.

        Args:
            session_id: Unique session identifier
            document_type: Type of document to check

        Returns:
            True if artifact exists, False otherwise
        """
        pass

    @abstractmethod
    async def list_session_artifacts(
        self,
        session_id: str,
    ) -> list[DocumentType]:
        """
        List all artifacts for a session.

        Args:
            session_id: Unique session identifier

        Returns:
            List of document types that exist for this session
        """
        pass

    @abstractmethod
    async def delete_artifact(
        self,
        session_id: str,
        document_type: DocumentType,
    ) -> bool:
        """
        Delete an artifact.

        Args:
            session_id: Unique session identifier
            document_type: Type of document to delete

        Returns:
            True if deleted, False if not found
        """
        pass

    @abstractmethod
    async def get_artifact_size(
        self,
        session_id: str,
        document_type: DocumentType,
    ) -> int:
        """
        Get artifact file size in bytes.

        Use this to check size before loading to avoid memory issues.

        Args:
            session_id: Unique session identifier
            document_type: Type of document to check

        Returns:
            File size in bytes, or 0 if not found
        """
        pass
