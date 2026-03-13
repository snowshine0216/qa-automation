import sys
import django
import os
from django.conf import settings
import pandas as pd
from pathlib import Path
from typing import List, Any, Optional

from qm_app.services.db_service.query_builder.mysql_query import get_query_builder

# Lazy import pyodbc to avoid ImportError during Django startup
# if unixODBC is not installed (common in dev environments)
pyodbc = None

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()
from qm_app.utils.logger import app_logger as logger


class SqlServerConn:
    """Base class for SQL Server database connections using pyodbc"""

    def __init__(self, autocommit: bool = False):
        """Initialize SqlServerConn.

        Args:
            autocommit: If True, each SQL statement is committed automatically.
                       Default is False (transaction mode). Set to True for
                       stored procedures that perform DML operations.
        """
        self._autocommit = autocommit
        self.conn = self._get_sql_server_connection()

    def _get_sql_server_connection(self):
        """Establish connection to SQL Server using settings from settings.py"""
        global pyodbc
        if pyodbc is None:
            try:
                import pyodbc as _pyodbc
                pyodbc = _pyodbc
            except ImportError as e:
                logger.error("Failed to import pyodbc. Please install unixODBC:")
                logger.error("  macOS: brew install unixodbc")
                logger.error("  Ubuntu: sudo apt-get install unixodbc unixodbc-dev")
                raise ImportError(
                    "pyodbc requires unixODBC to be installed. "
                    "On macOS: brew install unixodbc"
                ) from e

        # Ensure the driver name is properly formatted
        driver_name = settings.SQL_SERVER_DRIVER
        if not driver_name.startswith('{') and not driver_name.endswith('}'):
            driver_name = f"{{{driver_name}}}"

        conn_string = (
            f"DRIVER={driver_name};"
            f"SERVER={settings.ABA_SQL_SERVER};"
            f"PORT={settings.ABA_SQL_SERVER_PORT};"
            f"DATABASE={settings.ABA_SQL_SERVER_DATABASE};"
            f"UID={settings.ABA_SQL_SERVER_USERNAME};"
            f"PWD={settings.ABA_SQL_SERVER_PASSWORD};"
            f"LoginTimeout={getattr(settings, 'ABA_SQL_SERVER_LOGIN_TIMEOUT', 30)};"
            f"Timeout={getattr(settings, 'ABA_SQL_SERVER_QUERY_TIMEOUT', 300)};"
            f"Connection Timeout={getattr(settings, 'ABA_SQL_SERVER_CONNECTION_TIMEOUT', 30)};"
            f"TrustServerCertificate=yes;"
        )

        logger.debug(
            f"Attempting to connect to ABA SQL Server: Server={settings.ABA_SQL_SERVER}, Database={settings.ABA_SQL_SERVER_DATABASE}, Driver={driver_name}")

        try:
            conn = pyodbc.connect(conn_string, autocommit=self._autocommit)
            return conn
        except pyodbc.Error as e:
            if "Can't open lib" in str(e) and "file not found" in str(e):
                logger.error(f"ODBC Driver not found: {driver_name}")
                logger.error(
                    "Please install the required ODBC driver for SQL Server.")
                logger.error(
                    "For macOS: brew install microsoft/mssql-release/msodbcsql17")
                logger.error(
                    "For Ubuntu: https://docs.microsoft.com/en-us/sql/connect/odbc/linux-mac/installing-the-microsoft-odbc-driver-for-sql-server")
                logger.error(
                    "For other platforms: https://docs.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server")
            else:
                logger.error(f"Error connecting to SQL Server: {e}")
            raise

    def get_table_schema(self, table_name):
        """Get column information for a table in SQL Server"""
        cursor = self.conn.cursor()
        try:
            query = f"""
            SELECT COLUMN_NAME, DATA_TYPE, CHARACTER_MAXIMUM_LENGTH, NUMERIC_PRECISION, NUMERIC_SCALE
            FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_NAME = '{table_name}'
            ORDER BY ORDINAL_POSITION
            """
            cursor.execute(query)
            columns = cursor.fetchall()
            return columns
        except Exception as e:
            logger.error(f"Error getting schema for {table_name}: {e}")
            raise
        finally:
            cursor.close()

    def get_one_value(self, query: str, params: Optional[List] = None):
        """Get a single value from the SQL Server"""
        cursor = self.conn.cursor()
        try:
            logger.debug(f"Executing query to get latest value: {query}")
            if params:
                logger.debug(f"With parameters: {params}")
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            result = cursor.fetchone()
            if result:
                return result[0]
            else:
                return None
        except Exception as e:
            logger.error(f"Error executing query: {e}")
            raise
        finally:
            cursor.close()

    def get_one_value_with_query_type(self, query_type: str, input_values: List[int]) -> List[Any]:
        """Get a single value from the SQL Server with type conversion"""
        query_builder = get_query_builder(query_type)
        query = query_builder.query
        params = query_builder.query_params
        result = []

        try:
            for input_value in input_values:
                params[0] = input_value
                value = self.get_one_value(query, params)
                result.append(value)
            return result
        except Exception as e:
            logger.error(f"Error in get_one_value_with_query_type: {e}")
            raise
        finally:
            # Close connection after all queries are complete
            self.close()

    def get_multiple_values(self, query: str, params: Optional[List] = None):
        """Get multiple values from the SQL Server"""
        cursor = self.conn.cursor()
        try:
            logger.info(f"Executing query: {query}")
            if params:
                logger.debug(f"With parameters: {params}")
                cursor.execute(query, params)
            else:
                cursor.execute(query)
            return cursor.fetchall()
        except Exception as e:
            logger.error(f"Error executing query: {e}")
            raise
        finally:
            cursor.close()

    def read_data_in_chunks(self, query: str, chunk_size: int = 100000, params: Optional[List] = None):
        """Read large datasets from SQL Server in chunks to reduce memory usage and improve performance.

        Args:
            query: SQL query to execute
            chunk_size: Number of records to fetch in each chunk
            params: Optional list of parameters for the SQL query

        Returns:
            Generator yielding pandas DataFrames for each chunk
        """
        logger.info(f"Starting chunked data read with chunk size: {chunk_size}")

        try:
            # Set options for better performance
            self.conn.setdecoding(pyodbc.SQL_CHAR, encoding='utf-8')
            self.conn.setdecoding(pyodbc.SQL_WCHAR, encoding='utf-8')
            self.conn.setencoding(encoding='utf-8')

            # Create server-side cursor to avoid fetching all data at once
            cursor = self.conn.cursor()

            # Execute the query with parameters if provided
            logger.info(f"Executing query: {query}")
            if params:
                logger.debug(f"With parameters: {params}")
                cursor.execute(query, params)
            else:
                cursor.execute(query)

            # Fetch data in chunks
            columns = [column[0] for column in cursor.description]
            total_rows = 0
            chunk_num = 0

            while True:
                # Fetch a chunk of rows
                rows = cursor.fetchmany(chunk_size)

                # If no more rows, we're done
                if not rows:
                    break

                # Convert to DataFrame
                chunk_df = pd.DataFrame.from_records(rows, columns=columns)
                total_rows += len(chunk_df)
                chunk_num += 1

                logger.info(
                    f"Read chunk {chunk_num} with {len(chunk_df)} rows (total: {total_rows})")

                # Yield this chunk for processing
                yield chunk_df

            # Close cursor and connection
            cursor.close()
            self.conn.close()
            logger.info(
                f"Completed reading {total_rows} rows in {chunk_num} chunks")

        except Exception as e:
            logger.error(f"Error during chunked data read: {e}")
            # Make sure to close connection on error
            if 'conn' in locals() and self.conn:
                self.conn.close()
            raise

    def close(self):
        """Close the database connection"""
        if hasattr(self, 'conn') and self.conn:
            try:
                self.conn.close()
                logger.debug("Database connection closed successfully")
            except Exception as e:
                logger.error(f"Error closing database connection: {e}")
