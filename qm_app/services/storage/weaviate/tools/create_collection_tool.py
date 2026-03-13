"""Create Collection Tool - Dynamic collection creation for LLM agents."""

from typing import List
from agents import function_tool

from qm_app.services.storage.weaviate.weaviate_service import get_weaviate_service
from qm_app.services.storage.weaviate.models import PropertyConfig, WeaviateDataType
from qm_app.services.storage.weaviate.models.weaviate_tool_models import (
    CreateCollectionInput,
    CreateCollectionResult,
    PropertyDefinition,
)
from qm_app.utils.logger import app_logger as logger


def _convert_to_property_configs(
    properties: List[PropertyDefinition],
) -> List[PropertyConfig]:
    """
    Convert PropertyDefinition Pydantic models to PropertyConfig dataclasses.

    Args:
        properties: List of PropertyDefinition from tool input

    Returns:
        List of PropertyConfig for service layer
    """
    return [
        PropertyConfig(
            name=p.name,
            data_type=WeaviateDataType(p.data_type.value),
            vectorize=p.vectorize,
            description=p.description,
        )
        for p in properties
    ]


async def create_collection(
    input_data: CreateCollectionInput,
) -> CreateCollectionResult:
    """
    Create a new Weaviate collection with custom schema.

    Use this tool when you need to create a new collection for storing
    specific types of documents (e.g., RCA reports, test documentation).

    Args:
        input_data: CreateCollectionInput with collection name and properties

    Returns:
        CreateCollectionResult with success status and metadata

    Example:
        >>> from qm_app.services.storage.weaviate.models.weaviate_tool_models import (
        ...     CreateCollectionInput, PropertyDefinition, PropertyDataType
        ... )
        >>> input_data = CreateCollectionInput(
        ...     collection_name="RCAReports",
        ...     properties=[
        ...         PropertyDefinition(name="title", data_type=PropertyDataType.TEXT, vectorize=True),
        ...         PropertyDefinition(name="analysis", data_type=PropertyDataType.TEXT, vectorize=True),
        ...         PropertyDefinition(name="severity", data_type=PropertyDataType.TEXT, vectorize=False),
        ...     ]
        ... )
        >>> result = await create_collection(input_data)
    """
    try:
        service = await get_weaviate_service()

        async with service:
            property_configs = _convert_to_property_configs(input_data.properties)

            created = await service.create_collection(
                input_data.collection_name,
                property_configs,
            )

            return CreateCollectionResult(
                success=True,
                collection_name=input_data.collection_name,
                created=created,
                property_count=len(input_data.properties),
                error_message=None,
            )
    except ValueError as e:
        # Validation errors
        logger.warning(f"Collection validation failed: {e}")
        return CreateCollectionResult(
            success=False,
            collection_name=input_data.collection_name,
            created=False,
            property_count=0,
            error_message=str(e),
        )
    except Exception as e:
        logger.error(f"Create collection failed: {e}", exc_info=True)
        return CreateCollectionResult(
            success=False,
            collection_name=input_data.collection_name,
            created=False,
            property_count=0,
            error_message=str(e),
        )


# Decorated tool for OpenAI Agent SDK
create_collection_tool = function_tool(create_collection)

__all__ = ["create_collection", "create_collection_tool"]
