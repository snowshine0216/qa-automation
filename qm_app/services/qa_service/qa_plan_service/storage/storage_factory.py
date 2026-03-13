"""
Artifact Storage Factory

Creates storage service instances based on configuration.
Implements the Factory pattern for storage mode selection.

Usage:
    from qm_app.services.qa_service.qa_plan_service.config import ArtifactStorageConfig
    from qm_app.services.qa_service.qa_plan_service.storage import ArtifactStorageFactory

    config = ArtifactStorageConfig.from_config(config_service)
    storage = ArtifactStorageFactory.create(config)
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

        Example:
            storage = ArtifactStorageFactory.create(config)
            await storage.save_artifact(session_id, stage, doc_type, content, {})
        """
        if config.is_local_mode():
            return LocalFileStorageService(config.local)
        elif config.is_rag_mode():
            raise NotImplementedError(
                "RAG storage mode not implemented. Use mode='local' for MVP."
            )
        else:
            raise ValueError(f"Unknown storage mode: {config.mode}")
