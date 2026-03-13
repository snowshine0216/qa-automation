"""
Quick test script to verify collection creation works with the fix.
"""
import asyncio
from qm_app.services.storage.weaviate.weaviate_service import get_weaviate_service
from qm_app.services.storage.weaviate.models import PropertyConfig, WeaviateDataType


async def test_create_collection():
    """Test creating a collection with Azure OpenAI vectorizer."""
    # Initialize service
    service = await get_weaviate_service()

    async with service:
        # Delete collection if exists
        collection_name = "TestRCACollection"
        if await service.collection_exists(collection_name):
            await service.delete_collection(collection_name)
            print(f"✓ Deleted existing collection: {collection_name}")

        # Create collection with properties
        properties = [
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
                description="Document content",
            ),
            PropertyConfig(
                name="category",
                data_type=WeaviateDataType.TEXT,
                vectorize=False,
                description="RCA category",
            ),
            PropertyConfig(
                name="severity",
                data_type=WeaviateDataType.TEXT,
                vectorize=False,
                description="Issue severity",
            ),
        ]

        # Create collection
        created = await service.create_collection(
            name=collection_name,
            properties=properties,
            vectorize_properties=["title", "content"],
        )

        if created:
            print(f"✓ Successfully created collection: {collection_name}")
        else:
            print("✗ Collection creation failed")
            return False

        # Verify collection exists
        exists = await service.collection_exists(collection_name)
        if exists:
            print(f"✓ Verified collection exists: {collection_name}")
        else:
            print("✗ Collection does not exist")
            return False

        # Get collection info
        info = await service.get_collection_info(collection_name)
        print(f"✓ Collection info: {info}")

        # Cleanup
        await service.delete_collection(collection_name)
        print(f"✓ Cleaned up collection: {collection_name}")

    print("✓ Test completed successfully!")
    return True


if __name__ == "__main__":
    success = asyncio.run(test_create_collection())
    exit(0 if success else 1)
