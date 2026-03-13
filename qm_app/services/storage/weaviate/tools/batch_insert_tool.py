"""Batch Insert Tool - Bulk document insertion for LLM agents."""

from typing import List
from agents import function_tool

from qm_app.services.storage.weaviate.weaviate_service import get_weaviate_service
from qm_app.services.storage.weaviate.models.weaviate_service_models import (
    DocumentProperties,
)
from qm_app.services.storage.weaviate.models.weaviate_tool_models import (
    BatchInsertInput,
    BatchInsertResult,
    BatchDocumentInput,
    FailedDocumentInfo,
)
from qm_app.utils.logger import app_logger as logger


def _convert_to_document_properties_list(
    documents: List[BatchDocumentInput],
) -> List[DocumentProperties]:
    """
    Convert a list of BatchDocumentInput to a list of DocumentProperties.

    Maps extra_properties from input directly to DocumentProperties,
    enabling dynamic fields (category, severity, etc.) without schema changes.
    """
    return [
        DocumentProperties(
            title=doc.title,
            content=doc.content,
            source_type=doc.source_type.value,
            source_id=doc.source_id,
            extra_properties=doc.extra_properties,
        )
        for doc in documents
    ]


def _convert_failed_documents(
    service_result,
) -> List[FailedDocumentInfo]:
    """
    Convert service layer failed documents to tool output model.

    Args:
        service_result: BatchInsertResult from service layer

    Returns:
        List of FailedDocumentInfo for tool output
    """
    return [
        FailedDocumentInfo(
            index=failed.index,
            error_message=failed.error_message,
            document_id=failed.document_id,
        )
        for failed in service_result.failed_documents
    ]


async def batch_insert_documents(input_data: BatchInsertInput) -> BatchInsertResult:
    """
    Batch insert multiple documents into a Weaviate collection.

    Use this tool for bulk ingestion of QA documents, RCA reports,
    or other knowledge base content. More efficient than individual inserts.

    Args:
        input_data: BatchInsertInput with collection name and documents

    Returns:
        BatchInsertResult with insert counts and any failures

    Example:
        >>> from qm_app.services.storage.weaviate.models.weaviate_tool_models import (
        ...     BatchInsertInput, BatchDocumentInput, SourceType
        ... )
        >>> input_data = BatchInsertInput(
        ...     collection_name="QADocuments",
        ...     documents=[
        ...         BatchDocumentInput(
        ...             title="Test Case 1",
        ...             content="Login flow test scenarios...",
        ...             source_type=SourceType.TEST_CASE,
        ...             source_id="TC-001",
        ...         ),
        ...         BatchDocumentInput(
        ...             title="Test Case 2",
        ...             content="Logout flow test scenarios...",
        ...             source_type=SourceType.TEST_CASE,
        ...             source_id="TC-002",
        ...         ),
        ...     ]
        ... )
        >>> result = await batch_insert_documents(input_data)
    """
    try:
        service = await get_weaviate_service()

        async with service:
            # Ensure collection exists
            if not await service.collection_exists(input_data.collection_name):
                if input_data.collection_name == "QADocuments":
                    await service.ensure_default_collection()
                else:
                    return BatchInsertResult(
                        success=False,
                        collection_name=input_data.collection_name,
                        error_message=f"Collection '{input_data.collection_name}' does not exist",
                    )

            document_props_list = _convert_to_document_properties_list(input_data.documents)
            service_result = await service.batch_insert_documents(
                input_data.collection_name,
                document_props_list,
            )

            return BatchInsertResult(
                success=service_result.success,
                inserted_count=service_result.inserted_count,
                failed_count=service_result.failed_count,
                collection_name=input_data.collection_name,
                failed_documents=_convert_failed_documents(service_result),
                operation_time_ms=service_result.operation_time_ms,
                error_message=service_result.error_message,
            )
    except Exception as e:
        logger.error(f"Batch insert failed: {e}", exc_info=True)
        return BatchInsertResult(
            success=False,
            collection_name=input_data.collection_name,
            error_message=str(e),
        )


# Decorated tool for OpenAI Agent SDK
# Note: strict_mode=False is required because extra_properties uses Dict[str, Any]
# which allows arbitrary keys/values and is not compatible with strict JSON schema
batch_insert_documents_tool = function_tool(batch_insert_documents, strict_mode=False)

__all__ = ["batch_insert_documents", "batch_insert_documents_tool"]
