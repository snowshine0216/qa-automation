"""
ABA ETL - Build Number ETL Table Generator

This module creates a build number ETL table with build_number and start_time mapping.

Author: System Generated
Created: 2025-01-03
"""

from .base_etl_generator import BaseETLTableGenerator
from qm_app.utils.logger import app_logger as logger
import sys
from pathlib import Path
from typing import List, Dict
from django.db import connection

# Add project root to path
sys.path.append(
    str(Path(__file__).resolve().parent.parent.parent.parent.parent))


class ABABuildNumberETLTableGenerator(BaseETLTableGenerator):
    """
    Generates build number ETL table with build_number and start_time mapping.
    """

    def __init__(self):
        super().__init__("qm_app_aba_build_number_etl_table")
        self.create_sql = f"""
        CREATE TABLE {self.table_name} (
            id BIGSERIAL PRIMARY KEY,
            build_number VARCHAR(50) NOT NULL,
            start_time TIMESTAMP NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(build_number)
        );
        """
        self.index_sqls = [
            f"CREATE INDEX idx_{self.table_name}_build_number ON {self.table_name} (build_number);",
            f"CREATE INDEX idx_{self.table_name}_start_time ON {self.table_name} (start_time);"
        ]

    def get_distinct_build_numbers_with_start_time(self) -> List[Dict]:
        """
        Get distinct build numbers with their start_time from qm_app_aba_testresult.
        Returns only one record per build_number, using the earliest start_time.
        """
        query = """
        SELECT
            build_number,
            MIN(start_time) as start_time
        FROM
            qm_app_aba_testresult
        WHERE
            build_number > %s
            AND start_time IS NOT NULL
        GROUP BY build_number
        ORDER BY build_number ASC;
        """

        try:
            with connection.cursor() as cursor:
                cursor.execute(query, [self.start_build_number])
                columns = [col[0] for col in cursor.description]
                results = []
                for row in cursor.fetchall():
                    results.append(dict(zip(columns, row)))

                logger.info(
                    f"Retrieved {len(results)} distinct build numbers with start_time")
                return results

        except Exception as e:
            logger.error(f"Error retrieving distinct build numbers: {str(e)}")
            raise

    def populate_temp_table(self) -> int:
        """
        Populate the build number ETL table with distinct build numbers and start_time.

        Returns:
            Number of records inserted
        """
        build_data = self.get_distinct_build_numbers_with_start_time()
        insert_count = 0

        insert_sql = f"""
        INSERT INTO {self.table_name} (
            build_number,
            start_time
        ) VALUES (
            %s, %s
        ) ON CONFLICT (build_number) DO NOTHING;
        """

        try:
            with connection.cursor() as cursor:
                for build_info in build_data:
                    cursor.execute(insert_sql, [
                        build_info['build_number'],
                        build_info['start_time']
                    ])
                    insert_count += cursor.rowcount

            logger.info(
                f"Successfully inserted {insert_count} records into build number ETL table")
            return insert_count

        except Exception as e:
            logger.error(f"Error populating build number ETL table: {str(e)}")
            raise

    def generate_build_number_table(self) -> Dict:
        """
        Main method to generate the build number ETL table.

        Returns:
            Dictionary with generation results and statistics
        """
        return self.generate_table(self.create_sql, self.index_sqls)
