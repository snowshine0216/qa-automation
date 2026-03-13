"""
Tests for Storage Factory

Tests the ArtifactStorageFactory creating correct storage implementations.
"""

import pytest
from pathlib import Path
from unittest.mock import MagicMock

from qm_app.services.qa_service.qa_plan_service.config import (
    ArtifactStorageConfig,
    LocalStorageConfig,
    RAGStorageConfig,
)
from qm_app.services.qa_service.qa_plan_service.storage import (
    ArtifactStorageFactory,
    LocalFileStorageService,
)


# =============================================================================
# Fixtures
# =============================================================================

@pytest.fixture
def local_config(tmp_path: Path) -> LocalStorageConfig:
    """Create LocalStorageConfig for testing."""
    return LocalStorageConfig(base_path=str(tmp_path))


@pytest.fixture
def local_artifact_storage_config(local_config: LocalStorageConfig) -> ArtifactStorageConfig:
    """Create ArtifactStorageConfig with local mode."""
    return ArtifactStorageConfig(
        mode="local",
        local=local_config,
        rag=None,
    )


@pytest.fixture
def rag_artifact_storage_config(local_config: LocalStorageConfig) -> ArtifactStorageConfig:
    """Create ArtifactStorageConfig with RAG mode."""
    rag_config = RAGStorageConfig(
        embedding_service="openai",
        vector_store="chroma",
        collection_name="test_artifacts",
        embedding_model="text-embedding-3-small",
        chunk_size=1000,
        chunk_overlap=200,
        metadata_fields=("session_id", "document_type"),
    )
    return ArtifactStorageConfig(
        mode="rag",
        local=local_config,
        rag=rag_config,
    )


# =============================================================================
# Factory Tests
# =============================================================================

class TestArtifactStorageFactory:
    """Tests for ArtifactStorageFactory."""

    def test_create_local_storage(
        self,
        local_artifact_storage_config: ArtifactStorageConfig,
    ) -> None:
        """TC-08: Factory with mode='local' returns LocalFileStorageService."""
        storage = ArtifactStorageFactory.create(local_artifact_storage_config)

        assert isinstance(storage, LocalFileStorageService)

    def test_create_rag_storage_raises_not_implemented(
        self,
        rag_artifact_storage_config: ArtifactStorageConfig,
    ) -> None:
        """TC: Factory with mode='rag' raises NotImplementedError."""
        with pytest.raises(NotImplementedError) as exc_info:
            ArtifactStorageFactory.create(rag_artifact_storage_config)

        assert "RAG storage mode not implemented" in str(exc_info.value)

    def test_create_unknown_mode_raises_value_error(
        self,
        local_config: LocalStorageConfig,
    ) -> None:
        """TC-15: Factory with unknown mode raises ValueError."""
        # Create config with invalid mode by mocking
        config = MagicMock(spec=ArtifactStorageConfig)
        config.mode = "unknown_mode"
        config.is_local_mode.return_value = False
        config.is_rag_mode.return_value = False

        with pytest.raises(ValueError) as exc_info:
            ArtifactStorageFactory.create(config)

        assert "Unknown storage mode: unknown_mode" in str(exc_info.value)

    def test_local_storage_uses_correct_base_path(
        self,
        local_artifact_storage_config: ArtifactStorageConfig,
        local_config: LocalStorageConfig,
    ) -> None:
        """TC: LocalFileStorageService uses config's base_path."""
        storage = ArtifactStorageFactory.create(local_artifact_storage_config)

        assert isinstance(storage, LocalFileStorageService)
        assert storage.base_path == local_config.get_expanded_base_path()
