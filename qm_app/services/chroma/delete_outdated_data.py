# qm_app/services/chroma/delete_outdated_data.py
"""
Script to delete outdated build data from ChromaDB.
Reads build numbers from to_delete_builds.txt and deletes corresponding documents.
"""
import sys
from pathlib import Path
import os

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))

# Set environment variable for Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')

# Configure Django before importing models
import django
django.setup()

from qm_app.utils.logger import app_logger as logger
from qm_app.services.chroma.chroma_service import ChromaService

# Path to the build numbers file
BUILDS_FILE_PATH = Path(__file__).parent / "to_delete_builds.txt"

# Batch size for deletion to avoid large filter operations
DELETE_BATCH_SIZE = 20


def read_build_numbers(file_path: Path = BUILDS_FILE_PATH) -> list[str]:
    """
    Read build numbers from a text file.

    Args:
        file_path: Path to the file containing build numbers (one per line)

    Returns:
        List of build numbers
    """
    if not file_path.exists():
        logger.warning(f"Build numbers file not found: {file_path}")
        return []

    with open(file_path, 'r') as f:
        # Read lines and strip whitespace, filter out empty lines
        build_numbers = [line.strip() for line in f.readlines() if line.strip()]

    logger.info(f"Read {len(build_numbers)} build numbers from {file_path}")
    return build_numbers


def delete_builds_from_chroma(build_numbers: list[str], batch_size: int = DELETE_BATCH_SIZE) -> dict:
    """
    Delete documents from ChromaDB where build_number matches the provided list.

    Args:
        build_numbers: List of build numbers to delete
        batch_size: Number of build numbers to process per batch

    Returns:
        Dictionary with deletion statistics
    """
    if not build_numbers:
        logger.warning("No build numbers provided for deletion")
        return {"total_builds": 0, "batches_processed": 0, "status": "skipped"}

    chroma_service = ChromaService()
    collection = chroma_service.get_chroma_collection()

    total_deleted = 0
    batches_processed = 0
    errors = []

    # Process in batches to avoid large filter operations
    for i in range(0, len(build_numbers), batch_size):
        batch = build_numbers[i:i + batch_size]
        batch_num = (i // batch_size) + 1

        try:
            # First, get the count of documents matching this batch
            where_filter = {"build_number": {"$in": batch}}
            result = collection.get(where=where_filter)  # type: ignore

            docs_in_batch = len(result.get('ids', []))

            if docs_in_batch > 0:
                # Delete documents matching the build numbers in this batch
                collection.delete(where=where_filter)  # type: ignore
                total_deleted += docs_in_batch
                logger.info(f"Batch {batch_num}: Deleted {docs_in_batch} documents for builds: {batch[:3]}...")
            else:
                logger.info(f"Batch {batch_num}: No documents found for builds: {batch[:3]}...")

            batches_processed += 1

        except Exception as e:
            error_msg = f"Batch {batch_num}: Error deleting builds {batch[:3]}... - {str(e)}"
            logger.error(error_msg)
            errors.append(error_msg)

    result = {
        "total_builds": len(build_numbers),
        "total_deleted": total_deleted,
        "batches_processed": batches_processed,
        "errors": errors,
        "status": "completed" if not errors else "completed_with_errors"
    }

    logger.info(f"Deletion completed: {result}")
    return result


def delete_outdated_builds(file_path: Path = BUILDS_FILE_PATH, batch_size: int = DELETE_BATCH_SIZE) -> dict:
    """
    Main function to read build numbers from file and delete them from ChromaDB.

    Args:
        file_path: Path to the file containing build numbers
        batch_size: Number of build numbers to process per batch

    Returns:
        Dictionary with deletion statistics
    """
    logger.info(f"Starting deletion of outdated builds from {file_path}")

    # Read build numbers from file
    build_numbers = read_build_numbers(file_path)

    if not build_numbers:
        return {"status": "no_builds_found", "file_path": str(file_path)}

    # Delete builds from ChromaDB
    result = delete_builds_from_chroma(build_numbers, batch_size)
    result["file_path"] = str(file_path)

    return result


if __name__ == "__main__":
    # Run the deletion
    result = delete_outdated_builds()
    print(f"Deletion result: {result}")
