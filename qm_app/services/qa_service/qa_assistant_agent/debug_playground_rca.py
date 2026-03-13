"""
Debug Playground for RCA Categorization Workflow

This script provides a manual testing environment for the RCA categorization
system with NO MOCKS. It runs the actual workflow against real services.

Usage:
    # Activate venv first
    source .venv/bin/activate
    
    # Run with default dates (yesterday to today)
    python debug_playground.py
    
    # Run with custom date range
    python debug_playground.py --start 2025-12-01 --end 2025-12-07
"""

import asyncio
import argparse
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(project_root))

import django
import os

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from qm_app.services.qa_service.qa_assistant_agent.workflows.rca_categorization_workflow import (
    run_rca_categorization_pipeline
)
from qm_app.services.storage.weaviate import get_weaviate_service
from qm_app.services.storage.weaviate.models import (
    PropertyConfig,
    WeaviateDataType,
)

from qm_app.utils.logger import LoggerManager

logger = LoggerManager.get_logger(__name__)
RCA_COLLECTION_NAME = "RCAReports"


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Debug playground for RCA categorization workflow"
    )
    parser.add_argument(
        '--start',
        type=str,
        help='Start date (YYYY-MM-DD). Defaults to yesterday.',
        default=None
    )
    parser.add_argument(
        '--end',
        type=str,
        help='End date (YYYY-MM-DD). Defaults to today.',
        default=None
    )
    parser.add_argument(
        '--verbose',
        action='store_true',
        help='Enable verbose logging'
    )

    return parser.parse_args()


async def create_collection_if_not_existing():
    """Create the RCA collection. If it exists, delete and recreate it."""
    service = await get_weaviate_service()

    async with service:
        # Check if collection exists
        if await service.collection_exists(RCA_COLLECTION_NAME):
            print(f"Collection '{RCA_COLLECTION_NAME}' exists. Deleting...")
            await service.delete_collection(RCA_COLLECTION_NAME)
            print(f"Collection '{RCA_COLLECTION_NAME}' deleted.")

        # Create the collection
        print(f"Creating collection '{RCA_COLLECTION_NAME}'...")
        await service.create_collection(
            RCA_COLLECTION_NAME,
            [
                PropertyConfig(
                    name="title",
                    data_type=WeaviateDataType.TEXT,
                    vectorize=True,
                    description="Category name as title",
                ),
                PropertyConfig(
                    name="content",
                    data_type=WeaviateDataType.TEXT,
                    vectorize=True,
                    description="Main content including patterns and recommendations",
                ),
                PropertyConfig(
                    name="source_type",
                    data_type=WeaviateDataType.TEXT,
                    vectorize=False,
                    description="Source type identifier",
                ),
                PropertyConfig(
                    name="source_id",
                    data_type=WeaviateDataType.TEXT,
                    vectorize=False,
                    description="Source identifier",
                ),
                PropertyConfig(
                    name="type",
                    data_type=WeaviateDataType.TEXT,
                    vectorize=False,
                    description="Document type (rca)",
                ),
                PropertyConfig(
                    name="category",
                    data_type=WeaviateDataType.TEXT_ARRAY,
                    vectorize=False,
                    description="Hierarchical category path as array (e.g., ['export', 'excel', 'performance'])",
                ),
                PropertyConfig(
                    name="severity",
                    data_type=WeaviateDataType.TEXT,
                    vectorize=False,
                    description="Severity level: critical|high|medium|low",
                ),
                PropertyConfig(
                    name="related_issues",
                    data_type=WeaviateDataType.TEXT_ARRAY,
                    vectorize=False,
                    description="List of related Jira issue keys as array",
                ),
            ],
        )
        print(f"Collection '{RCA_COLLECTION_NAME}' created successfully.")


async def main():
    """Main entry point for debug playground."""
    # args = parse_args()
    start = '2025-09-01'
    end = '2026-02-10'

    logger.info("=" * 80)
    logger.info("RCA Categorization Workflow - Debug Playground")
    logger.info("=" * 80)
    logger.info(f"Start Date: {start or 'default (yesterday)'}")
    logger.info(f"End Date: {end or 'default (today)'}")
    logger.info("=" * 80)

    try:
        # Run the actual workflow (NO MOCKS)
        await create_collection_if_not_existing()
        output_path = await run_rca_categorization_pipeline(
            resolved_start=start,
            resolved_end=end
        )

        logger.info("=" * 80)
        logger.info("✅ Workflow completed successfully!")
        logger.info(f"📄 Report saved to: {output_path}")
        logger.info("=" * 80)

        # Print report contents
        if output_path.exists():
            logger.info("\n" + "=" * 80)
            logger.info("REPORT CONTENTS")
            logger.info("=" * 80)
            print(output_path.read_text())

        return 0

    except Exception as e:
        logger.error("=" * 80)
        logger.error("❌ Workflow failed with error:")
        logger.error("=" * 80)
        logger.error(str(e), exc_info=True)
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
