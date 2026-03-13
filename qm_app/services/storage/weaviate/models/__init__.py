"""Weaviate Service Models - Type-safe data structures."""

from qm_app.services.storage.weaviate.models.weaviate_config import (
    WeaviateConfig,
    WeaviateDataType,
    PropertyConfig,
    SchemaConfig,
    BatchConfig,
    EmbeddingConfig,
    ConnectionConfig,
    EmbeddingProviderType,
    ModelKeyType,
)
from qm_app.services.storage.weaviate.models.weaviate_filter_models import (
    FilterOperator,
    LogicalOperator,
    FilterCondition,
    FilterGroup,
    FilterConditionInput,
)
from qm_app.services.storage.weaviate.models.weaviate_search_models import (
    SearchType,
    HybridFusionType,
    ObjectMetadata,
    SearchResultItem,
    SearchResult,
    FetchObjectsInput,
    NearTextSearchInput,
    BM25SearchInput,
    HybridSearchInput,
)
from qm_app.services.storage.weaviate.models.weaviate_delete_models import (
    DeleteByIdInput,
    DeleteManyInput,
    DeleteByIdResult,
    DeleteManyResult,
)

__all__ = [
    # Config models
    "WeaviateConfig",
    "WeaviateDataType",
    "PropertyConfig",
    "SchemaConfig",
    "BatchConfig",
    "EmbeddingConfig",
    "ConnectionConfig",
    "EmbeddingProviderType",
    "ModelKeyType",
    # Filter models
    "FilterOperator",
    "LogicalOperator",
    "FilterCondition",
    "FilterGroup",
    "FilterConditionInput",
    # Search models
    "SearchType",
    "HybridFusionType",
    "ObjectMetadata",
    "SearchResultItem",
    "SearchResult",
    "FetchObjectsInput",
    "NearTextSearchInput",
    "BM25SearchInput",
    "HybridSearchInput",
    # Delete models
    "DeleteByIdInput",
    "DeleteManyInput",
    "DeleteByIdResult",
    "DeleteManyResult",
]
