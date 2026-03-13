"""
Debug Playground for Weaviate Service.

Interactive sandbox for testing Weaviate operations without running full test suite.
Provides a safe environment to verify connections, create collections, and insert documents.

Usage:
    # Test with mock (no real Weaviate needed)
    python debug_playground_weaviate.py --mock

    # Test with real Weaviate instance
    python debug_playground_weaviate.py --real

    # Test specific operation
    python debug_playground_weaviate.py --operation create_collection
"""

import asyncio
import sys
from typing import Optional

from qm_app.utils.logger import app_logger as logger
from qm_app.services.storage.weaviate.weaviate_service import WeaviateService
from qm_app.services.storage.weaviate.models.weaviate_service_models import (
    DocumentProperties,
)
from qm_app.services.storage.weaviate.tools import (
    create_collection,
    insert_document,
    batch_insert_documents,
)
from qm_app.services.storage.weaviate.models.weaviate_tool_models import (
    CreateCollectionInput,
    PropertyDefinition,
    PropertyDataType,
    InsertDocumentInput,
    BatchInsertInput,
    BatchDocumentInput,
    SourceType,
)


class WeaviatePlayground:
    """Interactive playground for Weaviate operations."""

    def __init__(self, use_mock: bool = False):
        """
        Initialize playground.

        Args:
            use_mock: If True, use mocked service (no real Weaviate)
        """
        self.use_mock = use_mock
        self.service: Optional[WeaviateService] = None

    async def setup(self):
        """Setup the service connection."""
        if self.use_mock:
            print("🎭 Using MOCK mode (no real Weaviate connection)")
            # Could setup mock here if needed
        else:
            print("🔌 Connecting to real Weaviate instance...")
            self.service = WeaviateService()
            await self.service.connect()
            is_ready = await self.service.is_ready()
            if is_ready:
                print("✅ Weaviate connection ready")
            else:
                print("❌ Weaviate not ready")
                sys.exit(1)

    async def cleanup(self):
        """Cleanup resources."""
        if self.service:
            await self.service.close()
            print("🔌 Weaviate connection closed")

    async def test_connection(self):
        """Test 1: Verify Weaviate connection."""
        print("\n" + "=" * 60)
        print("TEST 1: Connection Health Check")
        print("=" * 60)

        if self.use_mock:
            print("⏭️  Skipped in mock mode")
            return

        is_ready = await self.service.is_ready()
        print(f"Health Check: {'✅ READY' if is_ready else '❌ NOT READY'}")

    async def test_create_collection(self):
        """Test 2: Create a test collection."""
        print("\n" + "=" * 60)
        print("TEST 2: Create Collection")
        print("=" * 60)

        collection_input = CreateCollectionInput(
            collection_name="PlaygroundTest",
            properties=[
                PropertyDefinition(
                    name="title", data_type=PropertyDataType.TEXT, vectorize=True
                ),
                PropertyDefinition(
                    name="content", data_type=PropertyDataType.TEXT, vectorize=True
                ),
                PropertyDefinition(
                    name="category",
                    data_type=PropertyDataType.TEXT,
                    vectorize=False,
                ),
            ],
            description="Test collection for playground",
        )

        print(f"Creating collection: {collection_input.collection_name}")
        print(f"Properties: {len(collection_input.properties)}")

        if self.use_mock:
            print("⏭️  Would create collection (mock mode)")
            return

        result = await create_collection(collection_input)
        print(f"Success: {result.success}")
        print(f"Created: {result.created}")
        print(f"Property count: {result.property_count}")
        if result.error_message:
            print(f"Error: {result.error_message}")

    async def test_insert_document(self):
        """Test 3: Insert a single document."""
        print("\n" + "=" * 60)
        print("TEST 3: Insert Single Document")
        print("=" * 60)

        insert_input = InsertDocumentInput(
            title="Playground Test Document",
            content="This is a test document inserted from the debug playground",
            source_type=SourceType.TEST_CASE,
            source_id="PLAYGROUND-001",
            collection_name="PlaygroundTest",
            extra_properties={"test": True, "playground": "weaviate"},
        )

        print(f"Inserting into: {insert_input.collection_name}")
        print(f"Title: {insert_input.title}")

        if self.use_mock:
            print("⏭️  Would insert document (mock mode)")
            return

        result = await insert_document(insert_input)
        print(f"Success: {result.success}")
        print(f"UUID: {result.uuid}")
        print(f"Operation time: {result.operation_time_ms}ms")
        if result.error_message:
            print(f"Error: {result.error_message}")

    async def test_batch_insert(self):
        """Test 4: Batch insert multiple documents."""
        print("\n" + "=" * 60)
        print("TEST 4: Batch Insert Documents")
        print("=" * 60)

        batch_input = BatchInsertInput(
            collection_name="PlaygroundTest",
            documents=[
                BatchDocumentInput(
                    title=f"Batch Document {i}",
                    content=f"Content for batch document number {i}",
                    source_type=SourceType.TEST_CASE,
                    source_id=f"BATCH-{i:03d}",
                )
                for i in range(10)
            ],
        )

        print(f"Batch size: {len(batch_input.documents)}")
        print(f"Target collection: {batch_input.collection_name}")

        if self.use_mock:
            print("⏭️  Would batch insert (mock mode)")
            return

        result = await batch_insert_documents(batch_input)
        print(f"Success: {result.success}")
        print(f"Inserted: {result.inserted_count}")
        print(f"Failed: {result.failed_count}")
        print(f"Success rate: {result.success_rate:.1f}%")
        print(f"Operation time: {result.operation_time_ms}ms")
        if result.failed_documents:
            print(f"Failed documents: {len(result.failed_documents)}")

    async def test_service_operations(self):
        """Test 5: Direct service layer operations."""
        print("\n" + "=" * 60)
        print("TEST 5: Service Layer Operations")
        print("=" * 60)

        if self.use_mock or not self.service:
            print("⏭️  Skipped (requires real service)")
            return

        # Test collection info
        info = await self.service.get_collection_info("PlaygroundTest")
        print(f"Collection: {info.name}")
        print(f"Exists: {info.exists}")
        print(f"Properties: {info.property_count}")

        # Test single document insert
        doc = DocumentProperties(
            title="Service Layer Test",
            content="Direct service layer insertion test",
            source_type="TEST_CASE",
            source_id="SERVICE-001",
        )

        result = await self.service.insert_document("PlaygroundTest", doc)
        print(f"Insert result: {result.success}")
        print(f"UUID: {result.uuid}")

    async def test_delete_collection(self):
        """Test 6: Delete collection."""
        print("\n" + "=" * 60)
        print("TEST 6: Delete Collection")
        print("=" * 60)

        if self.use_mock or not self.service:
            print("⏭️  Skipped (requires real service)")
            return

        result = await self.service.delete_collection("PlaygroundTest")
        print(f"Delete result: {result}")

    async def run_all_tests(self):
        """Run all playground tests."""
        print("\n" + "🎮" * 30)
        print("WEAVIATE DEBUG PLAYGROUND")
        print("🎮" * 30)

        try:
            await self.setup()
            await self.test_connection()
            await self.test_delete_collection()
            await self.test_create_collection()
            await self.test_insert_document()
            await self.test_batch_insert()
            await self.test_service_operations()

            print("\n" + "=" * 60)
            print("✅ All tests completed!")
            print("=" * 60)

        except Exception as e:
            print(f"\n❌ Error during tests: {e}")
            logger.exception("Playground test failed")
        finally:
            await self.cleanup()

    async def run_specific_test(self, operation: str):
        """Run a specific test operation."""
        test_map = {
            "connection": self.test_connection,
            "create_collection": self.test_create_collection,
            "insert": self.test_insert_document,
            "batch": self.test_batch_insert,
            "service": self.test_service_operations,
        }

        test_func = test_map.get(operation)
        if not test_func:
            print(f"❌ Unknown operation: {operation}")
            print(f"Available operations: {', '.join(test_map.keys())}")
            return

        try:
            await self.setup()
            await test_func()
        except Exception as e:
            print(f"\n❌ Error: {e}")
            logger.exception(f"Operation '{operation}' failed")
        finally:
            await self.cleanup()


async def main():

    playground = WeaviatePlayground(use_mock=False)

    await playground.run_all_tests()


if __name__ == "__main__":
    asyncio.run(main())
