"""Insert Document Tool - Single document insertion for LLM agents."""

from agents import function_tool

from qm_app.services.storage.weaviate.weaviate_service import get_weaviate_service
from qm_app.services.storage.weaviate.models.weaviate_service_models import (
    DocumentProperties,
)
from qm_app.services.storage.weaviate.models.weaviate_tool_models import (
    InsertDocumentInput,
    InsertDocumentResult,
)
from qm_app.utils.logger import app_logger as logger


def _convert_to_document_properties(
    input_data: InsertDocumentInput,
) -> DocumentProperties:
    """
    Convert InsertDocumentInput to DocumentProperties.

    Maps extra_properties from input to DocumentProperties.

    Args:
        input_data: Pydantic input model from tool

    Returns:
        DocumentProperties dataclass for service layer
    """
    return DocumentProperties(
        title=input_data.title,
        content=input_data.content,
        source_type=input_data.source_type.value,
        source_id=input_data.source_id,
        extra_properties=input_data.extra_properties,
    )


async def insert_document(
    input_data: InsertDocumentInput,
) -> InsertDocumentResult:
    """
    Insert a document into a Weaviate collection.

    Use this tool to store QA documentation, RCA analysis results,
    or other knowledge base content for semantic search.

    Args:
        input_data: InsertDocumentInput with document properties

    Returns:
        InsertDocumentResult with success status and document UUID

    Example:
        >>> from qm_app.services.storage.weaviate.models.weaviate_tool_models import (
        ...     InsertDocumentInput, SourceType
        ... )
        >>> input_data = InsertDocumentInput(
        ...     title="RCA: Dashboard Loading Issue",
        ...     content="Root cause analysis found memory leak...",
        ...     source_type=SourceType.RCA,
        ...     source_id="BCDA-1234",
        ...     collection_name="QADocuments",
        ...     metadata='{"severity": "high"}',
        ... )
        >>> result = await insert_document(input_data)
    """
    try:
        service = await get_weaviate_service()

        async with service:
            # Ensure collection exists
            if not await service.collection_exists(input_data.collection_name):
                if input_data.collection_name == "QADocuments":
                    await service.ensure_default_collection()
                else:
                    return InsertDocumentResult(
                        success=False,
                        collection_name=input_data.collection_name,
                        error_message=f"Collection '{input_data.collection_name}' does not exist",
                    )

            document_props = _convert_to_document_properties(input_data)
            result = await service.insert_document(
                input_data.collection_name, document_props
            )

            return InsertDocumentResult(
                success=result.success,
                uuid=result.uuid,
                collection_name=input_data.collection_name,
                operation_time_ms=result.operation_time_ms,
                error_message=result.error_message,
            )
    except Exception as e:
        logger.error(f"Insert document failed: {e}", exc_info=True)
        return InsertDocumentResult(
            success=False,
            collection_name=input_data.collection_name,
            error_message=str(e),
        )


# Decorated tool for OpenAI Agent SDK
# Note: strict_mode=False is required because extra_properties uses Dict[str, Any]
# which allows arbitrary keys/values and is not compatible with strict JSON schema
insert_document_tool = function_tool(insert_document, strict_mode=False)

__all__ = ["insert_document", "insert_document_tool"]
