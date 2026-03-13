"""
ABA ETL - Base ETL Table Generator

This module provides the base class for ETL table generators with shared functionality.

Author: System Generated
Created: 2025-01-03
"""

import sys
import os
from pathlib import Path
from typing import List, Dict
from django.db import connection
import django
from django.conf import settings

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from qm_app.utils.logger import app_logger as logger


class BaseETLTableGenerator:
    """
    Base class for ETL table generators with shared functionality.
    """

    def __init__(self, table_name: str):
        self.table_name = table_name
        self.start_build_number = settings.ABA_ETL_START_BUILD_NUMBER
        # self.exclude_build_number = settings.ABA_ETL_EXCLUDE_BUILD_NUMBER

    def populate_temp_table(self):
        """
        Populate the temporary table with processed data.
        """
        pass

    def drop_temp_table_if_exists(self) -> None:
        """
        Drop the temporary table if it exists.
        """
        drop_sql = f"DROP TABLE IF EXISTS {self.table_name};"

        try:
            with connection.cursor() as cursor:
                cursor.execute(drop_sql)
                logger.info(f"Temporary table '{self.table_name}' dropped if existed")
        except Exception as e:
            logger.error(f"Error dropping temporary table: {str(e)}")
            raise

    def create_temp_table_structure(self, create_sql: str, index_sqls: List[str]) -> None:
        """
        Create the structure for the temporary analysis table.
        """

        try:
            with connection.cursor() as cursor:
                # Create the table
                cursor.execute(create_sql)
                logger.info(f"Temporary table '{self.table_name}' structure created")

                # Create indexes
                for index_sql in index_sqls:
                    cursor.execute(index_sql)
                logger.info(f"Indexes created for temporary table '{self.table_name}'")

        except Exception as e:
            logger.error(f"Error creating temporary table structure: {str(e)}")
            raise

    def generate_table(self, create_sql: str, index_sqls: List[str]) -> Dict:
        """
        Main method to generate the ETL table.

        Returns:
            Dictionary with generation results and statistics
        """
        logger.info(f"Starting {self.table_name} ETL table generation starting from build number {self.start_build_number}...")

        try:
            # Manual transaction control
            connection.set_autocommit(False)

            # Step 1: Drop existing table
            self.drop_temp_table_if_exists()

            # Step 2: Create table structure
            self.create_temp_table_structure(create_sql, index_sqls)

            # Step 3: Populate table with processed data
            insert_count = self.populate_temp_table()

            # Commit transaction
            connection.commit()

            result = {
                'success': True,
                'table_name': self.table_name,
                'records_inserted': insert_count,
                'message': f"Successfully generated build number ETL table '{self.table_name}' with {insert_count} records starting from build number {self.start_build_number}"
            }

            logger.info(f"Build number ETL table generation completed successfully: {result['message']}")
            return result

        except Exception as e:
            logger.error(f"Failed to generate build number ETL table: {str(e)}")
            try:
                connection.rollback()
            except Exception:
                pass
            return {
                'success': False,
                'error': str(e),
                'message': f"Failed to generate {self.table_name}: {str(e)} starting from build number {self.start_build_number}"
            }
        finally:
            try:
                connection.set_autocommit(True)
            except Exception:
                pass
