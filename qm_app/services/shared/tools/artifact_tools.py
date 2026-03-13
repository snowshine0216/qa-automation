"""
Artifact Storage Tools for OpenAI Agent SDK.

Provides function tools for agents to save artifacts to persistent storage.
Uses functional patterns with dependency injection for testability.

Design Reference: qa_plan_service/docs/4_DRAFT_AGENT_TDD_DESIGN.md
"""

from typing import Callable

from agents import function_tool

from qm_app.services.qa_service.qa_plan_service.storage import (
    ArtifactStorageService,
    validate_document_type,
)
from qm_app.services.shared.models.artifact import SaveArtifactOutput
from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)


# =============================================================================
# Handler Factory (Pure Functions)
# =============================================================================


def _create_save_artifact_handler(
    storage_service: ArtifactStorageService,
    session_id: str,
) -> Callable:
    """
    Create a save_artifact handler bound to specific storage and session.

    Pure factory function that returns a handler with bound context.
    The returned handler is async and can be used as an agent tool.

    Args:
        storage_service: Storage service instance for artifact persistence
        session_id: Session identifier for artifact namespacing

    Returns:
        Async handler function bound to the storage and session
    """

    async def save_artifact_handler(
        filename: str,
        content: str,
        document_type: str = "qa_plan",
    ) -> SaveArtifactOutput:
        """
        Save artifact to storage.

        This handler is called by the agent when it wants to persist
        a generated artifact (e.g., QA plan markdown).

        Args:
            filename: Target filename (e.g., 'qa_plan.md')
            content: Markdown content to save
            content: Markdown content to save
            document_type: Type of document (qa_plan, background, design, review, etc.)
            metadata: Optional metadata to save with the artifact

        Returns:
            SaveArtifactOutput with success status and path
        """
        try:
            # Validate document type
            validated_type = validate_document_type(document_type)

            # Prepare metadata
            final_metadata = {"filename": filename}

            # Save artifact using storage service
            artifact_path = await storage_service.save_artifact(
                session_id=session_id,
                stage="draft",
                document_type=validated_type,
                content=content,
                metadata=final_metadata,
            )

            logger.info(
                "Artifact saved successfully",
                session_id=session_id,
                filename=filename,
                document_type=document_type,
                path=artifact_path,
            )

            return SaveArtifactOutput(
                success=True,
                artifact_path=artifact_path,
                message=f"Saved {filename} successfully",
            )

        except ValueError as e:
            # Invalid document type
            logger.warning(
                "Invalid document type for artifact",
                session_id=session_id,
                filename=filename,
                document_type=document_type,
                error=str(e),
            )
            return SaveArtifactOutput(
                success=False,
                artifact_path="",
                message=f"Invalid document type: {str(e)}",
            )

        except Exception as e:
            logger.error(
                "Failed to save artifact",
                session_id=session_id,
                filename=filename,
                error=str(e),
            )
            return SaveArtifactOutput(
                success=False,
                artifact_path="",
                message=f"Failed to save: {str(e)}",
            )

    return save_artifact_handler


# =============================================================================
# Tool Factory (Public API)
# =============================================================================


def create_save_artifact_tool(
    storage_service: ArtifactStorageService,
    session_id: str,
):
    """
    Create save_artifact function tool for agent.

    Factory function that creates a configured function tool
    with storage service and session context bound.

    Args:
        storage_service: Storage service instance
        session_id: Session identifier

    Returns:
        Decorated function tool for agent use

    Usage:
        tool = create_save_artifact_tool(storage, session_id)
        agent = Agent(..., tools=[tool])
    """
    handler = _create_save_artifact_handler(storage_service, session_id)

    return function_tool(
        handler,
        name_override="save_artifact",
        description_override=(
            "Save a QA plan or other artifact to storage. "
            "Call this after generating the complete QA plan markdown. "
            "Parameters: filename (str), content (str), document_type (str, default='qa_plan'), metadata (dict, optional)"
        ),
    )


# =============================================================================
# Load Artifact Tool
# =============================================================================


def _create_load_artifact_handler(
    storage_service: ArtifactStorageService,
    session_id: str,
) -> Callable:
    """
    Create a load_artifact handler bound to specific storage and session.

    Pure factory function that returns a handler with bound context.
    The returned handler is async and can be used as an agent tool.

    Args:
        storage_service: Storage service instance for artifact retrieval
        session_id: Session identifier for artifact namespacing

    Returns:
        Async handler function bound to the storage and session
    """
    from qm_app.services.shared.models.artifact import LoadArtifactOutput

    async def load_artifact_handler(document_type: str) -> LoadArtifactOutput:
        """
        Load artifact from storage.

        This handler is called by the agent when it wants to retrieve
        a previously saved artifact (e.g., QA plan, evaluation).

        Args:
            document_type: Type of document to load (qa_plan, evaluation, refined_plan, etc.)

        Returns:
            LoadArtifactOutput with success status and content
        """
        try:
            # Validate document type
            validated_type = validate_document_type(document_type)

            # Check if artifact exists
            exists = await storage_service.artifact_exists(
                session_id=session_id,
                document_type=validated_type,
            )

            if not exists:
                logger.warning(
                    "Artifact not found",
                    session_id=session_id,
                    document_type=document_type,
                )
                return LoadArtifactOutput(
                    success=False,
                    content="",
                    artifact_path="",
                    message=f"Artifact '{document_type}' not found for session",
                )

            # Load artifact content
            content = await storage_service.load_artifact(
                session_id=session_id,
                document_type=validated_type,
            )

            artifact_path = f"{session_id}/{document_type}.md"

            logger.info(
                "Artifact loaded successfully",
                session_id=session_id,
                document_type=document_type,
                content_length=len(content),
            )

            return LoadArtifactOutput(
                success=True,
                content=content,
                artifact_path=artifact_path,
                message=f"Loaded {document_type} successfully",
            )

        except ValueError as e:
            # Invalid document type
            logger.warning(
                "Invalid document type for load",
                session_id=session_id,
                document_type=document_type,
                error=str(e),
            )
            return LoadArtifactOutput(
                success=False,
                content="",
                artifact_path="",
                message=f"Invalid document type: {str(e)}",
            )

        except FileNotFoundError:
            logger.warning(
                "Artifact file not found",
                session_id=session_id,
                document_type=document_type,
            )
            return LoadArtifactOutput(
                success=False,
                content="",
                artifact_path="",
                message=f"Artifact '{document_type}' file not found",
            )

        except Exception as e:
            logger.error(
                "Failed to load artifact",
                session_id=session_id,
                document_type=document_type,
                error=str(e),
            )
            return LoadArtifactOutput(
                success=False,
                content="",
                artifact_path="",
                message=f"Failed to load: {str(e)}",
            )

    return load_artifact_handler


def create_load_artifact_tool(
    storage_service: ArtifactStorageService,
    session_id: str,
):
    """
    Create load_artifact function tool for agent.

    Factory function that creates a configured function tool
    for loading previously saved artifacts.

    Args:
        storage_service: Storage service instance
        session_id: Session identifier

    Returns:
        Decorated function tool for agent use

    Usage:
        tool = create_load_artifact_tool(storage, session_id)
        agent = Agent(..., tools=[tool])
    """
    handler = _create_load_artifact_handler(storage_service, session_id)

    return function_tool(
        handler,
        name_override="load_artifact",
        description_override=(
            "Load a previously saved artifact from storage. "
            "Supports vague matching if exact type is not found (e.g., searches for filenames containing the type). "
            "Use this to retrieve QA plans, evaluations, or other saved documents. "
            "Parameters: document_type (str) - qa_plan, evaluation, refined_plan, etc."
        ),
    )


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "create_save_artifact_tool",
    "create_load_artifact_tool",
]
