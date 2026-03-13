"""
ABA ETL - Analysis ETL Table Generator

This module creates a temporary table for further ABA analysis by:
1. Dropping existing temporary table if it exists
2. Splitting concatenated notes by comma
3. Querying each individual note to get analysis data
4. Creating a comprehensive temporary table with all required joins

Author: System Generated
Created: 2025-01-03
"""

import sys
import os
from pathlib import Path
from typing import List, Dict, Tuple, Optional, Iterable
from django.db import connection
import django
from concurrent.futures import ThreadPoolExecutor, as_completed

# Add project root to path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent.parent))

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'quality_management.settings')
django.setup()


from qm_app.utils.logger import app_logger as logger
from qm_app.services.aba_v2.aba_etl.note_analysis_cache import (
    get_note_analysis_bulk_cached,
)
from qm_app.services.aba_v2.aba_etl.base_etl_generator import BaseETLTableGenerator
from qm_app.services.aba_v2.aba_etl.build_number_etl_generator import ABABuildNumberETLTableGenerator

# START_BUILD_NUMBER = settings.ABA_ETL_START_BUILD_NUMBER


class ABAAnalysisTableGenerator(BaseETLTableGenerator):
    """
    Generates table for ABA analysis with note splitting functionality.
    """

    def __init__(self):
        super().__init__("qm_app_aba_etl_table")
        self.build_number_etl_table_name = "qm_app_aba_build_number_etl_table"
        self.create_sql = f"""
        CREATE TABLE {self.table_name} (
            id BIGSERIAL PRIMARY KEY,
            test_id INT,
            test_result_id BIGINT,
            fullname VARCHAR(255),
            email VARCHAR(255),
            team_name VARCHAR(48),
            test_name VARCHAR(255),
            original_concatenated_notes TEXT,
            individual_note_id VARCHAR(50),
            build_number VARCHAR(50),
            start_time TIMESTAMP,
            note_title TEXT,
            category_id INT,
            category_type VARCHAR(100),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """

        self.index_sqls = [
            f"CREATE INDEX idx_{self.table_name}_test_result_id ON {self.table_name} (test_result_id);",
            f"CREATE INDEX idx_{self.table_name}_build_number ON {self.table_name} (build_number);",
            f"CREATE INDEX idx_{self.table_name}_start_time ON {self.table_name} (start_time);",
            f"CREATE INDEX idx_{self.table_name}_category_id ON {self.table_name} (category_id);",
            f"CREATE INDEX idx_{self.table_name}_note_id ON {self.table_name} (individual_note_id);"
        ]

    def get_base_test_results(self) -> List[Dict]:
        """
        Get base test results that match the filtering criteria.
        """
        base_query = """
        SELECT
            test_id,
            test_result_id,
            fullname,
            email,
            team_name,
            test_name,
            concatenated_notes,
            build_number
        FROM
            qm_app_aba_testresult
        WHERE
            consolidate_status != 0
            AND tot_nbr > 0
            AND build_number > %s
        ORDER BY test_result_id ASC;
        """

        try:
            with connection.cursor() as cursor:
                cursor.execute(base_query, [self.start_build_number])
                columns = [col[0] for col in cursor.description]
                results = []
                for row in cursor.fetchall():
                    results.append(dict(zip(columns, row)))

                logger.info(f"Retrieved {len(results)} base test results")
                return results

        except Exception as e:
            logger.error(f"Error retrieving base test results: {str(e)}")
            raise

    def get_build_number_start_time_mapping(self) -> Dict[str, str]:
        """
        Get build number to start_time mapping from the build number ETL table.

        Returns:
            Dictionary mapping build_number to start_time
        """
        query = f"""
        SELECT
            build_number,
            start_time
        FROM
            {self.build_number_etl_table_name}
        ORDER BY build_number;
        """

        try:
            with connection.cursor() as cursor:
                cursor.execute(query)
                mapping = {}
                for row in cursor.fetchall():
                    build_number, start_time = row
                    mapping[build_number] = start_time

                logger.info(f"Retrieved {len(mapping)} build number to start_time mappings")
                return mapping

        except Exception as e:
            logger.error(f"Error retrieving build number start_time mapping: {str(e)}")
            return {}

    def get_note_analysis_data(self, note_id: str) -> Optional[Tuple[str, int, str]]:
        """
        Get analysis data for a specific note ID.

        Args:
            note_id: The individual note ID to query

        Returns:
            Tuple of (note_title, category_id, category_type) or None if not found
        """
        query = """
        SELECT
            b.note_title,
            b.category_id,
            c.category_type
        FROM
            qm_app_aba_lu_analysis AS b
        LEFT JOIN
            qm_app_lu_result_category AS c
            ON b.category_id = c.category_id
        WHERE
            b.note_id = %s
        LIMIT 1;
        """

        try:
            with connection.cursor() as cursor:
                cursor.execute(query, [note_id.strip()])
                result = cursor.fetchone()

                if result:
                    return result  # (note_title, category_id, category_type)
                else:
                    return None

        except Exception as e:
            logger.error(f"Error retrieving note analysis data for '{note_id}': {str(e)}")
            return None

    def split_and_process_notes(self, concatenated_notes: str) -> List[str]:
        """
        Split concatenated notes by comma and clean them.

        Args:
            concatenated_notes: Comma-separated note IDs

        Returns:
            List of individual note IDs
        """
        if not concatenated_notes:
            return []

        # Split by comma and clean each note ID
        note_ids = [note.strip() for note in concatenated_notes.split(',') if note.strip()]
        return note_ids

    def _collect_all_note_ids(self, base_results: Iterable[Dict]) -> List[str]:
        """
        Collect and de-duplicate all individual note ids from base results.
        """
        note_ids: List[str] = []
        for result in base_results:
            concatenated_notes = result.get('concatenated_notes', '') or ''
            note_ids.extend(self.split_and_process_notes(concatenated_notes))
        # De-duplicate while preserving order
        seen = set()
        unique_ids: List[str] = []
        for nid in note_ids:
            if nid not in seen:
                seen.add(nid)
                unique_ids.append(nid)
        return unique_ids

    def _build_insert_rows_for_result(self, result: Dict, analysis_map: Dict[str, Optional[Tuple[str, int, str]]], start_time_map: Dict[str, str]) -> List[Tuple]:
        """
        Build insert rows for a single base result using the provided analysis map and start_time mapping.
        """
        concatenated_notes = result.get('concatenated_notes', '') or ''
        individual_notes = self.split_and_process_notes(concatenated_notes)
        build_number = result.get('build_number')
        start_time = start_time_map.get(build_number) if build_number else None

        rows: List[Tuple] = []
        if not individual_notes:
            rows.append((
                result.get('test_id'),
                result.get('test_result_id'),
                result.get('fullname'),
                result.get('email'),
                result.get('team_name'),
                result.get('test_name'),
                concatenated_notes,
                None,
                build_number,
                start_time,
                None,
                None,
                None,
            ))
            return rows

        for note_id in individual_notes:
            analysis_data = analysis_map.get(note_id)
            if analysis_data:
                note_title, category_id, category_type = analysis_data
            else:
                note_title, category_id, category_type = None, None, None
            rows.append((
                result.get('test_id'),
                result.get('test_result_id'),
                result.get('fullname'),
                result.get('email'),
                result.get('team_name'),
                result.get('test_name'),
                concatenated_notes,
                note_id,
                build_number,
                start_time,
                note_title,
                category_id,
                category_type,
            ))
        return rows

    def populate_temp_table(self) -> int:
        """
        Populate the temporary table with processed data.

        Returns:
            Number of records inserted
        """
        base_results = self.get_base_test_results()
        insert_count = 0

        insert_sql = f"""
        INSERT INTO {self.table_name} (
            test_id,
            test_result_id,
            fullname,
            email,
            team_name,
            test_name,
            original_concatenated_notes,
            individual_note_id,
            build_number,
            start_time,
            note_title,
            category_id,
            category_type
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
        );
        """

        try:
            # 1) Preload analysis data with cache + bulk DB for misses
            all_note_ids = self._collect_all_note_ids(base_results)
            analysis_map = get_note_analysis_bulk_cached(all_note_ids)

            # 2) Get build number to start_time mapping
            start_time_map = self.get_build_number_start_time_mapping()

            # 3) Build all rows in parallel (no DB in threads; pure Python + cached map)
            rows: List[Tuple] = []
            with ThreadPoolExecutor(max_workers=8) as executor:
                futures = [executor.submit(self._build_insert_rows_for_result, result, analysis_map, start_time_map) for result in base_results]
                for fut in as_completed(futures):
                    rows.extend(fut.result())

            # 4) Batch insert using executemany in chunks
            CHUNK = 1000
            with connection.cursor() as cursor:
                for i in range(0, len(rows), CHUNK):
                    batch = rows[i:i + CHUNK]
                    cursor.executemany(insert_sql, batch)
                    insert_count += len(batch)
                    if insert_count % 5000 == 0:
                        logger.info(f"Processed {insert_count} records...")

            logger.info(f"Successfully inserted {insert_count} records into temporary table")
            return insert_count

        except Exception as e:
            logger.error(f"Error populating temporary table: {str(e)}")
            raise

    def get_table_statistics(self) -> Dict:
        """
        Get statistics about the created temporary table.
        """
        stats_queries = {
            'total_records': f"SELECT COUNT(*) FROM {self.table_name}",
            'unique_test_results': f"SELECT COUNT(DISTINCT test_result_id) FROM {self.table_name}",
            'unique_notes': f"SELECT COUNT(DISTINCT individual_note_id) FROM {self.table_name} WHERE individual_note_id IS NOT NULL",
            'records_with_analysis': f"SELECT COUNT(*) FROM {self.table_name} WHERE note_title IS NOT NULL",
            'records_without_analysis': f"SELECT COUNT(*) FROM {self.table_name} WHERE note_title IS NULL",
        }

        stats = {}

        try:
            with connection.cursor() as cursor:
                for stat_name, query in stats_queries.items():
                    cursor.execute(query)
                    stats[stat_name] = cursor.fetchone()[0]

            return stats

        except Exception as e:
            logger.error(f"Error retrieving table statistics: {str(e)}")
            return {}

    def generate_analysis_table(self) -> Dict:
        """
        Main method to generate the temporary analysis table.

        Returns:
            Dictionary with generation results and statistics
        """
        build_number_generator = ABABuildNumberETLTableGenerator()
        build_number_result = build_number_generator.generate_build_number_table()
        if not build_number_result['success']:
            raise Exception(f"Failed to generate build number ETL table: {build_number_result['error']}")
        analysis_table_result = self.generate_table(self.create_sql, self.index_sqls)
        if not analysis_table_result['success']:
            raise Exception(f"Failed to generate aba analysis ETL table: {analysis_table_result['error']}")

        # Auto-invalidate ABA consolidation cache after successful ETL table generation
        # This ensures the consolidation page shows fresh data immediately
        try:
            from qm_app.services.cache_service.cache_utils import invalidate_cache_pattern

            invalidated_count = invalidate_cache_pattern("aba_tests_pattern:*")
            logger.info(
                f"Auto-invalidated {invalidated_count} ABA consolidation cache keys after ETL table refresh"
            )
        except Exception as e:
            # Log warning but don't fail the ETL generation if cache invalidation fails
            logger.warning(f"Failed to invalidate ABA consolidation cache after ETL refresh: {str(e)}")

        result = {
            'success': True,
            'build_number_result': build_number_result,
            'analysis_table_result': analysis_table_result
        }
        return result
