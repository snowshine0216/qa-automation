"""
Weaviate Vector Database Service - Async Implementation.

Provides async connection management, collection operations, and document storage
for QA knowledge base and RCA analysis results.
"""

import asyncio
import time
from typing import Optional, List

import weaviate
from weaviate.classes.config import Configure, Property, DataType
from weaviate.classes.query import MetadataQuery, HybridFusion
from weaviate.exceptions import WeaviateConnectionError, UnexpectedStatusCodeException

from qm_app.utils.logger import app_logger as logger
from qm_app.services.storage.weaviate.models import (
    WeaviateConfig,
    PropertyConfig,
    WeaviateDataType,
)
from qm_app.services.storage.weaviate.models.weaviate_service_models import (
    InsertResult,
    BatchInsertResult,
    DocumentProperties,
    FailedDocument,
    CollectionInfo,
    VectorConfig
)

from qm_app.services.storage.weaviate.models.weaviate_search_models import (
    SearchResult,
    SearchResultItem,
    ObjectMetadata,
    SearchType,
    FetchObjectsInput,
    NearTextSearchInput,
    BM25SearchInput,
    HybridSearchInput,
    HybridFusionType,
)
from qm_app.services.storage.weaviate.models.weaviate_delete_models import (
    DeleteByIdInput,
    DeleteByIdResult,
    DeleteManyInput,
    DeleteManyResult,
)
from qm_app.services.storage.weaviate.utils.filter_builder import build_weaviate_filter


class WeaviateService:
    """
    Async Weaviate vector database service for QA knowledge base.

    Features:
    - Async connection pooling with health checks
    - Dynamic collection creation
    - Async single and batch document insertion
    - Azure OpenAI embedding integration
    - Non-blocking I/O operations
    """

    def __init__(self, config: Optional[WeaviateConfig] = None):
        """Initialize with optional configuration."""
        self._config = config or self._load_default_config()
        self._client: Optional[weaviate.WeaviateAsyncClient] = None
        self._connect_lock: Optional[asyncio.Lock] = None

    @staticmethod
    def _load_default_config() -> WeaviateConfig:
        """Load configuration from Django settings."""
        return WeaviateConfig.from_django_settings()

    # === Connection Management ===

    def _get_headers(self) -> dict[str, str]:
        """
        Build authentication headers for Weaviate.

        Returns:
            Dictionary with Azure API key header
        """
        return {"X-Azure-Api-Key": self._config.embedding.api_key}

    async def connect(self) -> weaviate.WeaviateAsyncClient:
        """
        Establish async connection to Weaviate server.

        Thread-safe connection establishment with internal locking to prevent
        concurrent connection attempts that can lead to resource leaks.

        Returns:
            Connected async Weaviate client

        Raises:
            ConnectionError: If connection fails
        """
        # Initialize lock on first use (lazy initialization)
        if self._connect_lock is None:
            self._connect_lock = asyncio.Lock()

        # Use lock to prevent concurrent connection attempts
        async with self._connect_lock:
            # Check if client needs (re)connection
            needs_connection = (
                self._client is None or
                not self._client.is_connected()
            )

            if needs_connection:
                # Close existing client if present
                if self._client is not None:
                    try:
                        await self._client.close()
                    except Exception:
                        pass  # Ignore errors when closing stale connection
                    self._client = None

                # use_async_with_local returns a client directly (not a coroutine)
                self._client = weaviate.use_async_with_local(
                    host=self._config.connection.host,
                    port=self._config.connection.port,
                    grpc_port=self._config.connection.grpc_port,
                    headers=self._get_headers(),
                )
                # Now connect the client
                await self._client.connect()
                logger.info(
                    f"Connected to Weaviate at {self._config.connection.host}:{self._config.connection.port}"
                )
            return self._client

    async def close(self) -> None:
        """Close async connection and cleanup resources."""
        if self._client:
            await self._client.close()
            self._client = None
            logger.info("Weaviate connection closed")

    async def is_ready(self) -> bool:
        """
        Check if Weaviate is ready for operations.

        Returns:
            True if Weaviate is healthy and ready
        """
        try:
            client = await self.connect()
            return await client.is_ready()
        except Exception as e:
            logger.error(f"Weaviate health check failed: {e}")
            return False

    # === Context Manager ===

    async def __aenter__(self):
        """Enter context manager - establish connection."""
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """
        Exit context manager.

        For singleton pattern, we don't close the connection here.
        Connection persists across context manager uses.
        Only explicitly call close() on shutdown or reset.
        """
        return False

    # === Collection Management ===

    def _build_vector_config(self, source_properties: List[str]) -> VectorConfig:
        """
        Build Azure OpenAI vector configuration.

        Args:
            source_properties: List of property names to vectorize

        Returns:
            VectorConfig with Azure OpenAI settings
        """
        resource_name = self._config.embedding.base_url.split("//")[1].split(".")[0]
        return VectorConfig(
            name="content_vector",
            source_properties=source_properties,
            resource_name=resource_name,
            deployment_id=self._config.embedding.embedding_model,
            base_url=self._config.embedding.base_url,
        )

    def _build_properties(self, schema: List[PropertyConfig]) -> List[Property]:
        """
        Build property list from schema definition.

        Args:
            schema: List of PropertyConfig objects

        Returns:
            List of Property objects for Weaviate
        """
        type_map = {
            WeaviateDataType.TEXT: DataType.TEXT,
            WeaviateDataType.TEXT_ARRAY: DataType.TEXT_ARRAY,
            WeaviateDataType.INT: DataType.INT,
            WeaviateDataType.INT_ARRAY: DataType.INT_ARRAY,
            WeaviateDataType.NUMBER: DataType.NUMBER,
            WeaviateDataType.NUMBER_ARRAY: DataType.NUMBER_ARRAY,
            WeaviateDataType.BOOLEAN: DataType.BOOL,
            WeaviateDataType.BOOLEAN_ARRAY: DataType.BOOL_ARRAY,
            WeaviateDataType.DATE: DataType.DATE,
            WeaviateDataType.UUID: DataType.UUID,
            WeaviateDataType.BLOB: DataType.BLOB,
        }
        return [
            Property(
                name=prop.name,
                data_type=type_map.get(prop.data_type, DataType.TEXT),
                vectorize_property_name=prop.vectorize,
                description=prop.description,
            )
            for prop in schema
        ]

    async def collection_exists(self, name: str) -> bool:
        """
        Check if collection exists.

        Args:
            name: Collection name

        Returns:
            True if collection exists
        """
        client = await self.connect()
        return await client.collections.exists(name)

    async def get_collection_info(self, name: str) -> CollectionInfo:
        """
        Get collection information.

        Args:
            name: Collection name

        Returns:
            CollectionInfo with metadata
        """
        client = await self.connect()
        exists = await client.collections.exists(name)

        if not exists:
            return CollectionInfo(name=name, exists=False)

        collection = client.collections.get(name)
        config = await collection.config.get()

        return CollectionInfo(
            name=name,
            exists=True,
            property_count=len(config.properties) if config.properties else 0,
            document_count=0,  # Would need aggregation query
        )

    async def create_collection(
        self,
        name: str,
        properties: List[PropertyConfig],
        vectorize_properties: Optional[List[str]] = None,
    ) -> bool:
        """
        Create a new collection with schema asynchronously.

        Args:
            name: Collection name (must start with uppercase)
            properties: List of PropertyConfig definitions
            vectorize_properties: Properties to vectorize (default: all TEXT with vectorize=True)

        Returns:
            True if created, False if already exists

        Raises:
            ValueError: If collection name is invalid
        """
        client = await self.connect()

        if await client.collections.exists(name):
            logger.info(f"Collection '{name}' already exists")
            return False

        # Determine vectorize properties
        if vectorize_properties is None:
            vectorize_properties = [
                p.name
                for p in properties
                if p.vectorize and p.data_type == WeaviateDataType.TEXT
            ]

        # Build vector config for Azure OpenAI
        vector_config_data = self._build_vector_config(vectorize_properties)
        property_list = self._build_properties(properties)

        # Configure vector using the new Vectors API (replaces deprecated vectorizer_config)
        # Configure.Vectors returns _VectorConfigCreate which is what vector_config expects
        vector_config_obj = Configure.Vectors.text2vec_azure_openai(
            name=vector_config_data.name,  # Optional: vector name
            resource_name=vector_config_data.resource_name,
            deployment_id=vector_config_data.deployment_id,
            base_url=vector_config_data.base_url,
            vectorize_collection_name=False,
            source_properties=vector_config_data.source_properties,
        )

        await client.collections.create(
            name=name,
            vector_config=vector_config_obj,  # Single _VectorConfigCreate object
            properties=property_list,
        )
        logger.info(f"Created collection '{name}' with {len(properties)} properties")
        return True

    async def delete_collection(self, name: str) -> bool:
        """
        Delete a collection if it exists.

        Args:
            name: Collection name

        Returns:
            True if deleted, False if didn't exist
        """
        client = await self.connect()
        if await client.collections.exists(name):
            await client.collections.delete(name)
            logger.info(f"Deleted collection '{name}'")
            return True
        return False

    async def ensure_default_collection(self) -> None:
        """
        Ensure default QADocuments collection exists.
        Creates collection with predefined schema if missing.
        """
        default_props = [
            PropertyConfig(
                name="title",
                data_type=WeaviateDataType.TEXT,
                vectorize=True,
                description="Document title",
            ),
            PropertyConfig(
                name="content",
                data_type=WeaviateDataType.TEXT,
                vectorize=True,
                description="Document content for semantic search",
            ),
            PropertyConfig(
                name="source_type",
                data_type=WeaviateDataType.TEXT,
                vectorize=False,
                description="Source type: RCA, QA_DOC, TEST_CASE, etc.",
            ),
            PropertyConfig(
                name="source_id",
                data_type=WeaviateDataType.TEXT,
                vectorize=False,
                description="Unique source identifier",
            ),
        ]
        await self.create_collection(
            self._config.default_collection,
            default_props,
            vectorize_properties=["title", "content"],
        )

    # === Document Operations ===

    async def insert_document(
        self,
        collection_name: str,
        properties: DocumentProperties,
    ) -> InsertResult:
        """
        Insert a single document into a collection asynchronously.

        Args:
            collection_name: Target collection
            properties: DocumentProperties with all required fields

        Returns:
            InsertResult with success status and UUID
        """
        start_time = time.time()

        try:
            client = await self.connect()
            collection = client.collections.get(collection_name)

            # Async operation - does NOT block event loop
            uuid = await collection.data.insert(properties.to_dict())
            operation_time = (time.time() - start_time) * 1000

            logger.info(f"Inserted document into '{collection_name}': {uuid}")

            return InsertResult(
                success=True,
                collection_name=collection_name,
                uuid=str(uuid),
                operation_time_ms=operation_time,
            )
        except Exception as e:
            operation_time = (time.time() - start_time) * 1000
            logger.error(f"Insert failed: {e}")
            return InsertResult(
                success=False,
                collection_name=collection_name,
                error_message=str(e),
                operation_time_ms=operation_time,
            )

    async def batch_insert_documents(
        self,
        collection_name: str,
        documents: List[DocumentProperties],
    ) -> BatchInsertResult:
        """
        Batch insert multiple documents asynchronously.

        Args:
            collection_name: Target collection
            documents: List of DocumentProperties objects

        Returns:
            BatchInsertResult with counts and any failures
        """
        start_time = time.time()

        try:
            client = await self.connect()
            collection = client.collections.get(collection_name)

            # Prepare objects for insert_many (async client uses insert_many, not batch)
            data_objects = [doc.to_dict() for doc in documents]

            # Use insert_many for async batch insertion
            response = await collection.data.insert_many(data_objects)

            # Process results
            failed_documents: List[FailedDocument] = []

            if response.has_errors:
                # Extract error information from the response
                for idx, error in response.errors.items():
                    failed_documents.append(
                        FailedDocument(
                            index=idx,
                            error_message=str(error.message),
                            document_id=documents[idx].source_id,
                        )
                    )

                    # Stop tracking if too many errors
                    if len(failed_documents) > self._config.batch.max_errors:
                        logger.warning("Too many errors detected in batch insert")
                        break

            inserted_count = len(response.uuids)
            failed_count = len(response.errors)

            operation_time = (time.time() - start_time) * 1000
            logger.info(f"Batch insert: {inserted_count}/{len(documents)} succeeded")

            return BatchInsertResult(
                success=not response.has_errors,
                collection_name=collection_name,
                inserted_count=inserted_count,
                failed_count=failed_count,
                failed_documents=failed_documents[:10],  # Limit to first 10
                operation_time_ms=operation_time,
            )
        except Exception as e:
            operation_time = (time.time() - start_time) * 1000
            logger.error(f"Batch insert failed: {e}")
            return BatchInsertResult(
                success=False,
                collection_name=collection_name,
                error_message=str(e),
                failed_documents=[],
                operation_time_ms=operation_time,
            )

    # === Search Operations ===

    def _map_to_search_items(self, objects: List[any]) -> List[SearchResultItem]:
        """
        Helper to map Weaviate objects to SearchResultItems.

        Pure function with no side effects.

        Args:
            objects: List of Weaviate objects from query response

        Returns:
            List of SearchResultItem dataclasses
        """
        return [
            SearchResultItem(
                properties=dict(obj.properties),
                metadata=ObjectMetadata(
                    uuid=str(obj.uuid),
                    creation_time=(
                        obj.metadata.creation_time.isoformat()
                        if hasattr(obj.metadata, 'creation_time') and obj.metadata.creation_time
                        else None
                    ),
                    update_time=(
                        obj.metadata.last_update_time.isoformat()
                        if hasattr(obj.metadata, 'last_update_time') and obj.metadata.last_update_time
                        else None
                    ),
                    distance=getattr(obj.metadata, 'distance', None),
                    score=getattr(obj.metadata, 'score', None),
                    explain_score=getattr(obj.metadata, 'explain_score', None),
                ),
            )
            for obj in objects
        ]

    async def fetch_objects(
        self,
        input_data: FetchObjectsInput,
    ) -> SearchResult:
        """
        Fetch objects with pagination and optional filters.

        Args:
            input_data: FetchObjectsInput containing all parameters

        Returns:
            SearchResult with items and metadata
        """
        start_time = time.time()

        try:
            client = await self.connect()
            collection = client.collections.get(input_data.collection_name)

            # Build filter using utility class
            weaviate_filter = build_weaviate_filter(input_data.filters)

            # Execute query
            if input_data.cursor:
                response = await collection.query.fetch_objects(
                    limit=input_data.limit,
                    after=input_data.cursor,
                    filters=weaviate_filter,
                    include_vector=input_data.include_vector,
                    return_metadata=MetadataQuery(
                        creation_time=True,
                        last_update_time=True,
                    ),
                )
            else:
                response = await collection.query.fetch_objects(
                    limit=input_data.limit,
                    offset=input_data.offset,
                    filters=weaviate_filter,
                    include_vector=input_data.include_vector,
                    return_metadata=MetadataQuery(
                        creation_time=True,
                        last_update_time=True,
                    ),
                )

            # Convert to result items using helper
            items = self._map_to_search_items(response.objects)

            # Get cursor for next page
            next_cursor = str(response.objects[-1].uuid) if response.objects else None

            return SearchResult(
                success=True,
                search_type=SearchType.FETCH,
                items=items,
                cursor=next_cursor,
                operation_time_ms=(time.time() - start_time) * 1000,
            )

        except (WeaviateConnectionError, UnexpectedStatusCodeException) as e:
            logger.error(f"Weaviate error in fetch_objects: {e}")
            return SearchResult(
                success=False,
                search_type=SearchType.FETCH,
                error_message=f"Weaviate Error: {str(e)}",
                operation_time_ms=(time.time() - start_time) * 1000,
            )
        except Exception as e:
            logger.error(f"fetch_objects failed: {e}")
            return SearchResult(
                success=False,
                search_type=SearchType.FETCH,
                error_message=str(e),
                operation_time_ms=(time.time() - start_time) * 1000,
            )

    async def search_near_text(
        self,
        input_data: NearTextSearchInput,
    ) -> SearchResult:
        """
        Semantic similarity search using near_text.

        Args:
            input_data: NearTextSearchInput containing all search parameters

        Returns:
            SearchResult with items and distances
        """
        start_time = time.time()

        try:
            client = await self.connect()
            collection = client.collections.get(input_data.collection_name)

            weaviate_filter = build_weaviate_filter(input_data.filters)

            response = await collection.query.near_text(
                query=input_data.query,
                limit=input_data.limit,
                offset=input_data.offset,
                filters=weaviate_filter,
                distance=input_data.distance,
                return_metadata=MetadataQuery(distance=True),
            )

            items = self._map_to_search_items(response.objects)

            return SearchResult(
                success=True,
                search_type=SearchType.NEAR_TEXT,
                items=items,
                operation_time_ms=(time.time() - start_time) * 1000,
            )

        except (WeaviateConnectionError, UnexpectedStatusCodeException) as e:
            logger.error(f"Weaviate error in search_near_text: {e}")
            return SearchResult(
                success=False,
                search_type=SearchType.NEAR_TEXT,
                error_message=f"Weaviate Error: {str(e)}",
                operation_time_ms=(time.time() - start_time) * 1000,
            )
        except Exception as e:
            logger.error(f"search_near_text failed: {e}")
            return SearchResult(
                success=False,
                search_type=SearchType.NEAR_TEXT,
                error_message=str(e),
                operation_time_ms=(time.time() - start_time) * 1000,
            )

    async def search_bm25(
        self,
        input_data: BM25SearchInput,
    ) -> SearchResult:
        """
        Keyword search using BM25F algorithm.

        Args:
            input_data: BM25SearchInput containing all search parameters

        Returns:
            SearchResult with items and scores
        """
        start_time = time.time()

        try:
            client = await self.connect()
            collection = client.collections.get(input_data.collection_name)

            weaviate_filter = build_weaviate_filter(input_data.filters)

            response = await collection.query.bm25(
                query=input_data.query,
                limit=input_data.limit,
                offset=input_data.offset,
                filters=weaviate_filter,
                query_properties=input_data.properties,
                return_metadata=MetadataQuery(score=True),
            )

            items = self._map_to_search_items(response.objects)

            return SearchResult(
                success=True,
                search_type=SearchType.BM25,
                items=items,
                operation_time_ms=(time.time() - start_time) * 1000,
            )

        except (WeaviateConnectionError, UnexpectedStatusCodeException) as e:
            logger.error(f"Weaviate error in search_bm25: {e}")
            return SearchResult(
                success=False,
                search_type=SearchType.BM25,
                error_message=f"Weaviate Error: {str(e)}",
                operation_time_ms=(time.time() - start_time) * 1000,
            )
        except Exception as e:
            logger.error(f"search_bm25 failed: {e}")
            return SearchResult(
                success=False,
                search_type=SearchType.BM25,
                error_message=str(e),
                operation_time_ms=(time.time() - start_time) * 1000,
            )

    async def search_hybrid(
        self,
        input_data: HybridSearchInput,
    ) -> SearchResult:
        """
        Hybrid search combining vector and keyword search.

        Args:
            input_data: HybridSearchInput containing all search parameters

        Returns:
            SearchResult with items and scores
        """
        start_time = time.time()

        try:
            client = await self.connect()
            collection = client.collections.get(input_data.collection_name)

            weaviate_filter = build_weaviate_filter(input_data.filters)

            # Map fusion type
            fusion_map = {
                HybridFusionType.RANKED: HybridFusion.RANKED,
                HybridFusionType.RELATIVE_SCORE: HybridFusion.RELATIVE_SCORE,
            }

            response = await collection.query.hybrid(
                query=input_data.query,
                alpha=input_data.alpha,
                limit=input_data.limit,
                offset=input_data.offset,
                filters=weaviate_filter,
                query_properties=input_data.properties,
                fusion_type=fusion_map[input_data.fusion_type],
                return_metadata=MetadataQuery(score=True, explain_score=True),
            )

            items = self._map_to_search_items(response.objects)

            return SearchResult(
                success=True,
                search_type=SearchType.HYBRID,
                items=items,
                operation_time_ms=(time.time() - start_time) * 1000,
            )

        except (WeaviateConnectionError, UnexpectedStatusCodeException) as e:
            logger.error(f"Weaviate error in search_hybrid: {e}")
            return SearchResult(
                success=False,
                search_type=SearchType.HYBRID,
                error_message=f"Weaviate Error: {str(e)}",
                operation_time_ms=(time.time() - start_time) * 1000,
            )
        except Exception as e:
            logger.error(f"search_hybrid failed: {e}")
            return SearchResult(
                success=False,
                search_type=SearchType.HYBRID,
                error_message=str(e),
                operation_time_ms=(time.time() - start_time) * 1000,
            )

    # === Delete Operations ===

    async def delete_by_id(
        self,
        input_data: DeleteByIdInput,
    ) -> DeleteByIdResult:
        """
        Delete a single object by UUID.

        Args:
            input_data: DeleteByIdInput containing collection and UUID

        Returns:
            DeleteByIdResult with status
        """
        start_time = time.time()

        try:
            client = await self.connect()
            collection = client.collections.get(input_data.collection_name)

            # Check if exists first
            exists = await collection.data.exists(input_data.uuid_to_delete)
            if not exists:
                return DeleteByIdResult(
                    deleted=False,
                    uuid=input_data.uuid_to_delete,
                    error_message="Object not found",
                    operation_time_ms=(time.time() - start_time) * 1000,
                )

            await collection.data.delete_by_id(input_data.uuid_to_delete)

            logger.info(f"Deleted object {input_data.uuid_to_delete} from {input_data.collection_name}")
            return DeleteByIdResult(
                deleted=True,
                uuid=input_data.uuid_to_delete,
                operation_time_ms=(time.time() - start_time) * 1000,
            )

        except Exception as e:
            logger.error(f"delete_by_id failed: {e}")
            return DeleteByIdResult(
                deleted=False,
                uuid=input_data.uuid_to_delete,
                error_message=str(e),
                operation_time_ms=(time.time() - start_time) * 1000,
            )

    async def delete_many(
        self,
        input_data: DeleteManyInput,
    ) -> DeleteManyResult:
        """
        Delete multiple objects matching filter.

        SAFETY INTERACTION:
        1. Caller should first call with dry_run=True to get match count.
        2. Caller presents matches to user for confirmation.
        3. Only upon implicit/explicit confirmation does caller invoke with dry_run=False.

        Args:
            input_data: DeleteManyInput containing collection, filters, and dry_run flag

        Returns:
            DeleteManyResult with counts
        """
        start_time = time.time()

        try:
            client = await self.connect()
            collection = client.collections.get(input_data.collection_name)

            weaviate_filter = build_weaviate_filter(input_data.filters)
            if weaviate_filter is None:
                return DeleteManyResult(
                    success=False,
                    error_message="Refusing to delete all. Filter is required for delete_many.",
                    operation_time_ms=(time.time() - start_time) * 1000,
                )

            # Execute Delete
            result = await collection.data.delete_many(
                where=weaviate_filter,
                dry_run=input_data.dry_run,
            )

            if input_data.dry_run:
                logger.info(f"Dry run: {result.matches} objects would be deleted")
                return DeleteManyResult(
                    success=True,
                    dry_run=True,
                    matches=result.matches,
                    operation_time_ms=(time.time() - start_time) * 1000,
                )

            logger.info(f"Deleted {result.successful} objects from {input_data.collection_name}")
            return DeleteManyResult(
                success=True,
                deleted_count=result.successful,
                failed_count=result.failed,
                dry_run=False,
                operation_time_ms=(time.time() - start_time) * 1000,
            )

        except (WeaviateConnectionError, UnexpectedStatusCodeException) as e:
            logger.error(f"Weaviate error in delete_many: {e}")
            return DeleteManyResult(
                success=False,
                error_message=f"Weaviate Error: {str(e)}",
                operation_time_ms=(time.time() - start_time) * 1000,
            )
        except Exception as e:
            logger.error(f"delete_many failed: {e}")
            return DeleteManyResult(
                success=False,
                error_message=str(e),
                operation_time_ms=(time.time() - start_time) * 1000,
            )


# === Async Singleton Factory with Lazy Initialization ===

_service_instance: Optional[WeaviateService] = None
_init_lock: Optional[asyncio.Lock] = None


def _get_lock() -> asyncio.Lock:
    """Get or create the initialization lock."""
    global _init_lock
    if _init_lock is None:
        _init_lock = asyncio.Lock()
    return _init_lock


async def get_weaviate_service() -> WeaviateService:
    """
    Get or initialize singleton instance (lazy initialization).

    This function is thread-safe and will initialize the service
    on first call. Subsequent calls return the cached instance.

    Returns:
        WeaviateService singleton instance

    Raises:
        ConnectionError: If initialization fails
    """
    global _service_instance

    if _service_instance is None:
        lock = _get_lock()
        async with lock:
            # Double-check pattern: another task might have initialized while we waited
            if _service_instance is None:
                logger.info("Initializing WeaviateService singleton (lazy init)...")
                _service_instance = WeaviateService()
                await _service_instance.connect()
                logger.info("WeaviateService singleton initialized successfully")

    return _service_instance


async def reset_weaviate_service() -> None:
    """
    Reset the singleton instance (mainly for testing).

    Closes existing connection and clears the singleton.
    """
    global _service_instance

    if _service_instance is not None:
        lock = _get_lock()
        async with lock:
            if _service_instance is not None:
                await _service_instance.close()
                _service_instance = None
                logger.info("WeaviateService singleton reset")
