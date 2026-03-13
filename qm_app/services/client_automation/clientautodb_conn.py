import sys
import django
import os
from django.conf import settings
from pathlib import Path
from typing import Optional, List


# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()
from qm_app.utils.logger import app_logger as logger
from qm_app.services.db_service.sqlserver_conn import SqlServerConn
import pyodbc


class ClientAutoDbConn(SqlServerConn):
    """Database connection class for CLIENTAUTODB - inherits from SqlServerConn for reusability"""

    def __init__(self):
        # Override the parent's __init__ to use our custom connection method
        self.conn = self._get_client_auto_db_connection()

    def _get_sql_server_connection(self):
        """Override parent method to use CLIENTAUTODB settings"""
        return self._get_client_auto_db_connection()

    def _get_client_auto_db_connection(self):
        """Establish connection to CLIENTAUTODB using settings from settings.py"""
        # Ensure the driver name is properly formatted
        driver_name = settings.SQL_SERVER_DRIVER
        if not driver_name.startswith('{') and not driver_name.endswith('}'):
            driver_name = f"{{{driver_name}}}"

        conn_string = (
            f"DRIVER={driver_name};"
            f"SERVER={settings.CLIENT_AUTO_DB_SERVER};"
            f"PORT={settings.CLIENT_AUTO_DB_PORT};"
            f"DATABASE={settings.CLIENT_AUTO_DB_DATABASE};"
            f"UID={settings.CLIENT_AUTO_DB_USERNAME};"
            f"PWD={settings.CLIENT_AUTO_DB_PASSWORD};"
            f"LoginTimeout={getattr(settings, 'CLIENT_AUTO_DB_LOGIN_TIMEOUT', 30)};"
            f"Timeout={getattr(settings, 'CLIENT_AUTO_DB_QUERY_TIMEOUT', 300)};"
            f"Connection Timeout={getattr(settings, 'CLIENT_AUTO_DB_CONNECTION_TIMEOUT', 30)};"
            f"TrustServerCertificate=yes;"
        )

        logger.debug(
            f"Attempting to connect to Client Automation DB: Server={settings.CLIENT_AUTO_DB_SERVER}, "
            f"Database={settings.CLIENT_AUTO_DB_DATABASE}, Driver={driver_name}")

        try:
            conn = pyodbc.connect(conn_string)
            return conn
        except Exception as e:
            if "Can't open lib" in str(e) and "file not found" in str(e):
                logger.error(f"ODBC Driver not found: {driver_name}")
                logger.error("Please install the required ODBC driver for SQL Server.")
                logger.error("For macOS: brew install microsoft/mssql-release/msodbcsql17")
                logger.error(
                    "For Ubuntu: https://docs.microsoft.com/en-us/sql/connect/odbc/linux-mac/installing-the-microsoft-odbc-driver-for-sql-server")
                logger.error(
                    "For other platforms: https://docs.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server")
            else:
                logger.error(f"Error connecting to CLIENTAUTODB: {e}")
            raise

    def execute_query(self, query: str, params: Optional[List] = None):
        """Execute a query on CLIENTAUTODB with enhanced functionality"""
        cursor = self.conn.cursor()
        try:
            logger.info(f"Executing query: {query[:100]}...")  # Log first 100 chars
            if params:
                logger.debug(f"With parameters: {params}")
                cursor.execute(query, params)
            else:
                cursor.execute(query)

            # Commit for DML operations
            self.conn.commit()

            # Return results for SELECT queries
            if query.strip().upper().startswith('SELECT'):
                return cursor.fetchall()
            else:
                return cursor.rowcount

        except Exception as e:
            logger.error(f"Error executing query: {e}")
            self.conn.rollback()
            raise
        finally:
            cursor.close()

    def close(self):
        """Close the database connection"""
        if self.conn:
            self.conn.close()

    # Inherited methods from SqlServerConn that are now available:
    # - get_table_schema(table_name): Get column information for a table
    # - get_one_value(query, params): Get a single value from the database
    # - get_multiple_values(query, params): Get multiple values from the database
    # - read_data_in_chunks(query, chunk_size, params): Read large datasets in chunks
