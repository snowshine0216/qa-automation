"""
Client Automation ETL Service

This service handles ETL operations for CLIENTAUTODB, specifically rebuilding
the temp_full_test_info table with consolidated test result data.
"""

import sys
import django
import os
from pathlib import Path
from datetime import datetime
from typing import Dict, Any

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()

from qm_app.utils.logger import app_logger as logger
from .clientautodb_conn import ClientAutoDbConn


class ClientAutoETLService:
    """Service for performing ETL operations on CLIENTAUTODB"""

    def __init__(self):
        self.db_conn = None

    def _get_temp_full_test_info_query(self) -> str:
        """
        Returns the SQL query to rebuild dbo.temp_full_test_info table
        """
        return """
        -- Rebuild dbo.temp_full_test_info in CLIENTAUTODATA
        IF OBJECT_ID('[CLIENTAUTODATA].dbo.temp_full_test_info', 'U') IS NOT NULL
            DROP TABLE [CLIENTAUTODATA].dbo.temp_full_test_info

        SELECT
            r.id                                AS test_result_id,   -- from client_automation_test_case_result
            r.test_suite_id,                                        -- join key to suite
        --    s.id                                AS suite_id,         -- original suite id (kept for completeness)
            s.build_number,
            s.build_week,
            s.product,
            s.test_suit_name,
            s.owner,
            s.date,
        --    s.debug,
            s.consolidate,
            s.server_build,
            r.test_case_name,
            r.passed_step,
            r.failed_step,
            r.elapsed_time,
        --    r.hide,
            CASE WHEN ISNULL(r.failed_step, 0) > 0 THEN 0 ELSE 1 END AS PassOrNot
        INTO [CLIENTAUTODATA].dbo.temp_full_test_info
        FROM [CLIENTAUTODATA].dbo.client_automation_test_case_result AS r
        INNER JOIN [CLIENTAUTODATA].dbo.client_automation_test_suite AS s
            ON s.id = r.test_suite_id
        WHERE s.debug = 0      -- only non-debug suites
          AND r.hide  = 0      -- only active (not hidden/retired) results
          AND s.consolidate = 1
        """

    def rebuild_temp_full_test_info(self) -> Dict[str, Any]:
        """
        Rebuild the temp_full_test_info table in CLIENTAUTODATA

        Returns:
            Dict containing status and details of the operation
        """
        start_time = datetime.now()
        logger.info("Starting temp_full_test_info table rebuild")

        try:
            # Establish database connection
            self.db_conn = ClientAutoDbConn()

            # Get the SQL query
            query = self._get_temp_full_test_info_query()

            # Execute the query
            result = self.db_conn.execute_query(query)

            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()

            logger.info(f"Successfully rebuilt temp_full_test_info table. Duration: {duration:.2f}s")

            return {
                'status': 'success',
                'message': 'temp_full_test_info table rebuilt successfully',
                'start_time': start_time.isoformat(),
                'end_time': end_time.isoformat(),
                'duration_seconds': duration,
                'rows_affected': result if isinstance(result, int) else 'unknown'
            }

        except Exception as e:
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()

            # Use repr() to safely get error representation without triggering attribute errors
            error_str = repr(e) if e else "Unknown error"
            error_msg = f"Error rebuilding temp_full_test_info table: {error_str}"
            logger.error(error_msg, exc_info=True)

            return {
                'status': 'error',
                'message': error_msg,
                'start_time': start_time.isoformat(),
                'end_time': end_time.isoformat(),
                'duration_seconds': duration,
                'error': error_str
            }

        finally:
            # Clean up database connection safely
            if hasattr(self, 'db_conn') and self.db_conn:
                try:
                    self.db_conn.close()
                except Exception as close_error:
                    logger.warning(f"Error closing database connection: {repr(close_error)}")

    def check_table_exists(self) -> Dict[str, Any]:
        """
        Check if temp_full_test_info table exists and get basic stats

        Returns:
            Dict containing table existence and stats
        """
        logger.info("Checking temp_full_test_info table status")

        try:
            # Establish database connection
            self.db_conn = ClientAutoDbConn()

            # Use a single comprehensive query to check table existence and get stats
            comprehensive_query = """
            SELECT
                CASE WHEN EXISTS (
                    SELECT 1 FROM INFORMATION_SCHEMA.TABLES
                    WHERE TABLE_SCHEMA = 'dbo'
                    AND TABLE_NAME = 'temp_full_test_info'
                ) THEN 1 ELSE 0 END as table_exists,
                CASE WHEN EXISTS (
                    SELECT 1 FROM INFORMATION_SCHEMA.TABLES
                    WHERE TABLE_SCHEMA = 'dbo'
                    AND TABLE_NAME = 'temp_full_test_info'
                ) THEN (
                    SELECT COUNT(*) FROM [CLIENTAUTODATA].dbo.temp_full_test_info
                ) ELSE 0 END as row_count,
                CASE WHEN EXISTS (
                    SELECT 1 FROM INFORMATION_SCHEMA.TABLES
                    WHERE TABLE_SCHEMA = 'dbo'
                    AND TABLE_NAME = 'temp_full_test_info'
                ) THEN (
                    SELECT modify_date FROM sys.objects
                    WHERE name = 'temp_full_test_info' AND type = 'U'
                ) ELSE NULL END as last_updated
            """

            result = self.db_conn.get_multiple_values(comprehensive_query)

            if result and len(result) > 0:
                row = result[0]
                table_exists = bool(row[0])
                logger.info(f"Table exists: {table_exists}")
                row_count = row[1] if row[1] is not None else 0
                last_updated = row[2]

                if table_exists:
                    return {
                        'status': 'success',
                        'table_exists': True,
                        'row_count': row_count,
                        'last_updated': last_updated.isoformat() if last_updated else None
                    }
                else:
                    return {
                        'status': 'success',
                        'table_exists': False,
                        'message': 'temp_full_test_info table does not exist'
                    }
            else:
                return {
                    'status': 'error',
                    'message': 'Failed to get table status information',
                    'error': 'No results returned from status query'
                }

        except Exception as e:
            # Use repr() to safely get error representation without triggering attribute errors
            error_str = repr(e) if e else "Unknown error"
            error_msg = f"Error checking table status: {error_str}"
            logger.error(error_msg, exc_info=True)

            return {
                'status': 'error',
                'message': error_msg,
                'error': error_str
            }

        finally:
            # Clean up database connection safely
            if hasattr(self, 'db_conn') and self.db_conn:
                try:
                    self.db_conn.close()
                except Exception as close_error:
                    logger.warning(f"Error closing database connection: {repr(close_error)}")

    def get_table_schema(self) -> Dict[str, Any]:
        """
        Get schema information for temp_full_test_info table

        Returns:
            Dict containing table schema information
        """
        logger.info("Getting temp_full_test_info table schema")

        try:
            # Establish database connection
            self.db_conn = ClientAutoDbConn()

            # Get table schema using inherited method
            schema = self.db_conn.get_table_schema('temp_full_test_info')

            # Convert to a more readable format
            columns = []
            for column in schema:
                columns.append({
                    'name': column[0],
                    'data_type': column[1],
                    'max_length': column[2],
                    'precision': column[3],
                    'scale': column[4]
                })

            return {
                'status': 'success',
                'table_name': 'temp_full_test_info',
                'column_count': len(columns),
                'columns': columns
            }

        except Exception as e:
            # Use repr() to safely get error representation without triggering attribute errors
            error_str = repr(e) if e else "Unknown error"
            error_msg = f"Error getting table schema: {error_str}"
            logger.error(error_msg, exc_info=True)

            return {
                'status': 'error',
                'message': error_msg,
                'error': error_str
            }

        finally:
            # Clean up database connection safely
            if hasattr(self, 'db_conn') and self.db_conn:
                try:
                    self.db_conn.close()
                except Exception as close_error:
                    logger.warning(f"Error closing database connection: {repr(close_error)}")

    def preview_table_data(self, limit: int = 10) -> Dict[str, Any]:
        """
        Get a preview of data from temp_full_test_info table

        Args:
            limit: Number of rows to return (default: 10)

        Returns:
            Dict containing preview data
        """
        logger.info(f"Getting preview of temp_full_test_info table data (limit: {limit})")

        try:
            # Establish database connection
            self.db_conn = ClientAutoDbConn()

            # Get preview data using inherited method
            preview_query = f"""
            SELECT TOP {limit}
                test_result_id,
                test_suite_id,
                build_number,
                build_week,
                product,
                test_suit_name,
                consolidate,
                server_build,
                test_case_name,
                passed_step,
                failed_step,
                elapsed_time,
                PassOrNot
            FROM [CLIENTAUTODATA].dbo.temp_full_test_info
            ORDER BY test_result_id DESC
            """

            results = self.db_conn.get_multiple_values(preview_query)

            # Convert to a more readable format
            data = []
            for row in results:
                data.append({
                    'test_result_id': row[0],
                    'test_suite_id': row[1],
                    'build_number': row[2],
                    'build_week': row[3],
                    'product': row[4],
                    'test_suit_name': row[5],
                    'consolidate': row[6],
                    'server_build': row[7],
                    'test_case_name': row[8],
                    'passed_step': row[9],
                    'failed_step': row[10],
                    'elapsed_time': row[11],
                    'pass_or_not': row[12]
                })

            return {
                'status': 'success',
                'row_count': len(data),
                'preview_limit': limit,
                'data': data
            }

        except Exception as e:
            # Use repr() to safely get error representation without triggering attribute errors
            error_str = repr(e) if e else "Unknown error"
            error_msg = f"Error getting table preview: {error_str}"
            logger.error(error_msg, exc_info=True)

            return {
                'status': 'error',
                'message': error_msg,
                'error': error_str
            }

        finally:
            # Clean up database connection safely
            if hasattr(self, 'db_conn') and self.db_conn:
                try:
                    self.db_conn.close()
                except Exception as close_error:
                    logger.warning(f"Error closing database connection: {repr(close_error)}")


def run_etl():
    """
    Convenience function to run ETL process
    """
    etl_service = ClientAutoETLService()
    return etl_service.rebuild_temp_full_test_info()


def check_table_status():
    """
    Convenience function to check table status
    """
    etl_service = ClientAutoETLService()
    return etl_service.check_table_exists()


def get_table_schema():
    """
    Convenience function to get table schema
    """
    etl_service = ClientAutoETLService()
    return etl_service.get_table_schema()


def preview_table_data(limit: int = 10):
    """
    Convenience function to preview table data
    """
    etl_service = ClientAutoETLService()
    return etl_service.preview_table_data(limit)
