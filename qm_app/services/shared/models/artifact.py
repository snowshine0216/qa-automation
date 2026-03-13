"""
Shared Artifact Models.

Pydantic models for artifact tool input/output that are shared
across multiple agent services.

Design Reference: qa_plan_service/docs/4_DRAFT_AGENT_TDD_DESIGN.md
"""

from pydantic import BaseModel, Field


# =============================================================================
# Artifact Tool Models
# =============================================================================


class SaveArtifactInput(BaseModel):
    """Input model for save_artifact tool.

    Defines the parameters the LLM should provide when calling
    the save_artifact function tool.

    Usage Example:
        {
            "filename": "qa_plan.md",
            "content": "# QA Plan...",
            "document_type": "qa_plan"
        }

    Attributes:
        filename: Target filename for the artifact (e.g., 'qa_plan.md')
        content: Markdown content to save
        document_type: Type of document for storage categorization
    """

    filename: str = Field(
        ...,
        description="Filename for the artifact (e.g., 'qa_plan.md')",
    )
    content: str = Field(
        ...,
        description="Markdown content to save",
    )
    document_type: str = Field(
        default="qa_plan",
        description="Document type: qa_plan, background, design, review, qa_context, dev_context, data",
    )


class SaveArtifactOutput(BaseModel):
    """Output model for save_artifact tool.

    Provides structured response from the save operation
    that the agent can use to confirm success or handle errors.

    Attributes:
        success: Whether the save operation succeeded
        artifact_path: Path where artifact was saved (empty on failure)
        message: Human-readable status message
    """

    success: bool = Field(
        ...,
        description="Whether save succeeded",
    )
    artifact_path: str = Field(
        ...,
        description="Path where artifact was saved",
    )
    message: str = Field(
        ...,
        description="Status message",
    )


# =============================================================================
# Load Artifact Models
# =============================================================================


class LoadArtifactInput(BaseModel):
    """Input model for load_artifact tool.

    Defines the parameters the LLM should provide when calling
    the load_artifact function tool. Supports vague matching.

    Usage Example:
        {
            "document_type": "qa_plan"
        }

    Attributes:
        document_type: Type of document to load
    """

    document_type: str = Field(
        ...,
        description="Document type to load: qa_plan, evaluation, refined_plan, etc.",
    )


class LoadArtifactOutput(BaseModel):
    """Output model for load_artifact tool.

    Provides structured response from the load operation
    that the agent can use to access artifact content or handle errors.

    Attributes:
        success: Whether the load operation succeeded
        content: Artifact content (empty on failure)
        artifact_path: Path where artifact was loaded from
        message: Human-readable status message
    """

    success: bool = Field(
        ...,
        description="Whether load succeeded",
    )
    content: str = Field(
        default="",
        description="Loaded artifact content",
    )
    artifact_path: str = Field(
        default="",
        description="Path where artifact was loaded from",
    )
    message: str = Field(
        ...,
        description="Status message",
    )


# =============================================================================
# Module Exports
# =============================================================================

__all__ = [
    "SaveArtifactInput",
    "SaveArtifactOutput",
    "LoadArtifactInput",
    "LoadArtifactOutput",
]
