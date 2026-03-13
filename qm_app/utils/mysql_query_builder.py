# SQL Query Templates
from typing import Any, Dict, List, Tuple

# Initial sync queries
INITIAL_SYNC_TEST_ITEM_QUERY = """SELECT * FROM POSTTESTDB.dbo.TEST_RESULT_ITEM_2
WHERE BUILD_NUMBER >= ? AND BUILD_NUMBER <= ?
AND RESULT_TYPE != ? AND LEVEL_ID IN ({level_placeholders})
ORDER BY BUILD_NUMBER DESC
"""

INITIAL_SYNC_TABA_EXE_BUILD_QUERY = """SELECT * FROM POSTTESTDB.dbo.TABA_EXE_BUILD
WHERE IS_ACTIVE = ? AND BUILD_NUMBER >= ? AND BUILD_NUMBER <= ?
AND LEVEL_ID IN ({level_placeholders}) {extra_conditions}
ORDER BY BUILD_NUMBER DESC
"""

# Incremental sync query for specific build numbers
INCREMENTAL_SYNC_TEST_ITEM_QUERY = """
SELECT * FROM POSTTESTDB.dbo.TEST_RESULT_ITEM_2
WHERE RESULT_TYPE != 'In Progress' AND BUILD_NUMBER IN ({build_placeholders}) AND LEVEL_ID IN ({level_placeholders})
ORDER BY BUILD_NUMBER DESC
"""

TABA_EXE_BUILD_NONE_BUILD_QUERY = """
    SELECT * FROM POSTTESTDB.dbo.TABA_EXE_BUILD
    WHERE BRANCH_ID = ? AND IS_ACTIVE = ? AND {extra_conditions} AND LEVEL_ID IN ({level_placeholders})
    ORDER BY BUILD_NUMBER DESC
"""

TABA_EXE_BUILD_NEW_BUILD_QUERY = """
    SELECT * FROM POSTTESTDB.dbo.TABA_EXE_BUILD
    WHERE BRANCH_ID = ? AND BUILD_NUMBER >= ? AND BUILD_NUMBER <= ?
    AND IS_ACTIVE = ? AND {extra_conditions} AND LEVEL_ID IN ({level_placeholders})
    ORDER BY BUILD_NUMBER DESC
"""

TABA_EXE_BUILD_SAME_BUILD_QUERY = """
    SELECT * FROM POSTTESTDB.dbo.TABA_EXE_BUILD
    WHERE BRANCH_ID = ? AND BUILD_NUMBER = ?
    AND IS_ACTIVE = ? AND {extra_conditions} AND LEVEL_ID IN ({level_placeholders})
    ORDER BY BUILD_NUMBER DESC
"""

TEST_RESULT_NONE_BUILD_QUERY = """
    SELECT * FROM POSTTESTDB.dbo.TEST_RESULT_ITEM_2
    WHERE {extra_conditions}
    AND BRANCH_ID = ? AND LEVEL_ID IN ({level_placeholders})
    ORDER BY BUILD_NUMBER DESC
"""

TEST_RESULT_NEW_BUILD_QUERY = """
    SELECT * FROM POSTTESTDB.dbo.TEST_RESULT_ITEM_2
    WHERE {extra_conditions}
    AND BRANCH_ID = ?
    AND BUILD_NUMBER >= ?
    AND BUILD_NUMBER <= ?
    AND LEVEL_ID IN ({level_placeholders})
"""

TEST_RESULT_SAME_BUILD_QUERY = """
    SELECT * FROM POSTTESTDB.dbo.TEST_RESULT_ITEM_2
    WHERE {extra_conditions}
    AND BRANCH_ID = ?
    AND BUILD_NUMBER = ?
    AND LEVEL_ID IN ({level_placeholders})
"""

TABA_EXE_BUILD_LATEST_BUILD_QUERY = """
    SELECT TOP 1 BUILD_NUMBER FROM POSTTESTDB.dbo.TABA_EXE_BUILD
    WHERE BRANCH_ID = ?
    AND IS_ACTIVE = ?
    AND LEVEL_ID IN ({level_placeholders})
    AND {extra_conditions}
    GROUP BY BUILD_NUMBER HAVING COUNT(*) >= 2
    ORDER BY BUILD_NUMBER DESC
"""

TABA_EXE_BUILD_CNT_QUERY = """
    SELECT COUNT(*) FROM POSTTESTDB.dbo.TABA_EXE_BUILD
    WHERE BUILD_NUMBER = ?
    AND IS_ACTIVE = ?
    AND LEVEL_ID IN ({level_placeholders})
    AND {extra_conditions}
"""

# extra_conditions: RESULT_TYPE != "In Progress"
TEST_RESULT_CNT_QUERY = """
    SELECT COUNT(*) FROM POSTTESTDB.dbo.TEST_RESULT_ITEM_2
    WHERE BUILD_NUMBER = ?
    AND LEVEL_ID IN ({level_placeholders})
    AND {extra_conditions}
"""

TABA_EXE_BUILD_LATEST_CONSOLIDATED_BUILD_QUERY = """
    SELECT TOP 1 BUILD_NUMBER FROM POSTTESTDB.dbo.TABA_EXE_BUILD
    WHERE BRANCH_ID = ?
    AND IS_ACTIVE = ?
    AND LEVEL_ID IN ({level_placeholders})
    AND {extra_conditions}
    ORDER BY BUILD_NUMBER DESC
"""

TEST_RESULT_CONSOLIDATED_CNT_QUERY = """
    SELECT COUNT(*) FROM POSTTESTDB.dbo.TEST_RESULT_ITEM_2
    WHERE BUILD_NUMBER = ?
    AND IS_ACTIVE = ?
    AND LEVEL_ID IN ({level_placeholders})
    AND {extra_conditions}
"""

level_ids = [8, 3, 67, 66]
level_placeholders = ",".join(["?" for _ in level_ids])
# build_status_filter = " AND Planned_Tests = Completed_Tests "

# Default parameters for initial sync
initial_sync_test_item_params = ['11.4.0600.000', '11.5.0500.0035', 'In Progress'] + level_ids
initial_sync_taba_exe_build_params = [1, '11.4.0600.000', '11.5.0500.0035'] + level_ids


class SyncQueryBuilder:
    """Builder class for generating sync queries based on sync type"""

    def __init__(self, sync_type: str):
        self.sync_type = sync_type
        self.query_templates = self._get_query_templates()
        self.extra_conditions = self._get_extra_conditions()

    def _get_query_templates(self) -> Dict[str, str]:
        """Get query templates based on sync type"""
        if self.sync_type == 'taba_exe_build':
            return {
                'none_build': TABA_EXE_BUILD_NONE_BUILD_QUERY,
                'new_build': TABA_EXE_BUILD_NEW_BUILD_QUERY,
                'same_build': TABA_EXE_BUILD_SAME_BUILD_QUERY
            }
        elif self.sync_type == 'test_result_note':
            return {
                'none_build': TEST_RESULT_NONE_BUILD_QUERY,
                'new_build': TEST_RESULT_NEW_BUILD_QUERY,
                'same_build': TEST_RESULT_SAME_BUILD_QUERY
            }
        elif self.sync_type == 'taba_exe_latest_build':
            return TABA_EXE_BUILD_LATEST_BUILD_QUERY
        elif self.sync_type == 'taba_exe_build_cnt':
            return TABA_EXE_BUILD_CNT_QUERY
        elif self.sync_type == 'test_result_cnt':
            return TEST_RESULT_CNT_QUERY
        elif self.sync_type == 'taba_exe_latest_consolidated_build':
            return TABA_EXE_BUILD_LATEST_CONSOLIDATED_BUILD_QUERY
        elif self.sync_type == 'initial_sync_test_item':
            return INITIAL_SYNC_TEST_ITEM_QUERY
        elif self.sync_type == 'initial_sync_taba_exe_build':
            return INITIAL_SYNC_TABA_EXE_BUILD_QUERY
        elif self.sync_type == 'incremental_sync_test_item':
            return INCREMENTAL_SYNC_TEST_ITEM_QUERY
        elif self.sync_type == 'test_result_consolidated_cnt':
            return TEST_RESULT_CONSOLIDATED_CNT_QUERY
        else:
            raise ValueError(f"Unknown sync type: {self.sync_type}")

    def _get_extra_conditions(self) -> str:
        """Get extra conditions based on sync type"""
        if self.sync_type in ['taba_exe_build', 'taba_exe_latest_build', 'taba_exe_build_cnt', 'initial_sync_taba_exe_build']:
            return "Planned_Tests = Completed_Tests"
        elif self.sync_type == 'test_result_note':
            return "Concatenated_Notes IS NOT NULL"
        elif self.sync_type == 'test_result_cnt':
            return "RESULT_TYPE != 'In Progress'"
        elif self.sync_type == 'taba_exe_latest_consolidated_build':
            return "CONSOLIDATE_STATUS = 2"
        elif self.sync_type == 'test_result_consolidated_cnt':
            return "CONSOLIDATE_STATUS = 2"
        else:
            return None

    def build_query(self, query_type: str = None) -> Tuple[str, List[Any]]:
        """Build query and params based on query type"""
        if isinstance(self.query_templates, dict):
            query = self.query_templates[query_type].format(
                level_placeholders=level_placeholders,
                extra_conditions=self.extra_conditions
            )
        # elif self.sync_type == 'initial_sync_test_item':
        #     query = self.query_templates.format(level_placeholders)
        #     return query, initial_sync_test_item_params
        # elif self.sync_type == 'initial_sync_taba_exe_build':
        #     query = self.query_templates.format(level_placeholders, self.extra_conditions)
        #     return query, initial_sync_taba_exe_build_params
        # elif self.sync_type == 'incremental_sync_test_item':
        #     # This will be configured in the calling function with specific build_number_list
        #     return self.query_templates, []
        # else:
        #     query = self.query_templates
        elif self.sync_type == 'incremental_sync_test_item':
            query = self.query_templates
        else:
            query = self.query_templates.format(
                level_placeholders=level_placeholders,
                extra_conditions=self.extra_conditions
            ) if self.extra_conditions else self.query_templates.format(level_placeholders=level_placeholders)

        # Build params based on sync type and query type
        if self.sync_type == 'taba_exe_build':
            if query_type == 'none_build':
                params = [None, 1] + level_ids  # branch_id, is_active, level_ids
            elif query_type == 'new_build':
                params = [None, None, None, 1] + level_ids  # branch_id, build_start, build_end, is_active, level_ids
            else:  # same_build
                params = [None, None, 1] + level_ids  # branch_id, build_number, is_active, level_ids
        elif self.sync_type == 'test_result_note':
            if query_type == 'none_build':
                params = [None] + level_ids  # branch_id, level_ids
            elif query_type == 'new_build':
                params = [None, None, None] + level_ids  # branch_id, build_start, build_end, level_ids
            else:  # same_build
                params = [None, None] + level_ids  # branch_id, build_number, level_ids
        elif 'taba_exe' in self.sync_type:
            params = [None, 1] + level_ids  # branch_id, is_active, level_ids
        elif 'cnt' in self.sync_type:
            params = [None, 1] + level_ids  # build_number, is_active, level_ids
        elif self.sync_type == 'initial_sync_test_item':
            params = initial_sync_test_item_params
        elif self.sync_type == 'initial_sync_taba_exe_build':
            params = initial_sync_taba_exe_build_params

        else:
            params = []

        return query, params
