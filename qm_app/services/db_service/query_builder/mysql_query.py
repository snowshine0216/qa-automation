from typing import List, Optional
from .mysql_query_templates import *

# Import level_ids from templates
level_ids = [8, 3, 67, 66]


class MySQLQueryBuilder:
    def __init__(self, query_type: str, query_template: str, params: Optional[List] = None):
        self.query_type = query_type
        self.query_template = query_template
        self.params = params or []
        self.query_collection = {}
        self.query_collection[query_type] = self

    @property
    def query(self):
        """Return the formatted query template"""
        return self.query_template

    @property
    def query_params(self):
        """Return the parameters for the query"""
        return self.params

    def build_query(self, **kwargs):
        """Build the query with provided parameters"""
        if kwargs:
            return self.query_template.format(**kwargs)
        return self.query_template

    def build_query_with_build_numbers(self, build_numbers: List):
        """Build query with dynamic build number placeholders"""
        if "{build_placeholders}" in self.query_template:
            build_placeholders = generate_build_placeholders(len(build_numbers))
            return self.query_template.format(build_placeholders=build_placeholders)
        return self.query_template

    def build_query_with_string_params(self, **kwargs):
        """Build query with string parameters for queries that use string formatting"""
        return self.query_template.format(**kwargs)

    def execute_params(self, *args):
        """Return parameters for query execution"""
        return list(args) if args else self.params


# Initial sync queries
init_sync_test_item_sql = MySQLQueryBuilder(
    query_type="init_sync_test_item",
    query_template=INITIAL_SYNC_TEST_ITEM_QUERY,
    params=level_ids
)

init_sync_build_sql = MySQLQueryBuilder(
    query_type="init_sync_build",
    query_template=INITIAL_SYNC_TABA_EXE_BUILD_QUERY,
    params=level_ids
)

# Incremental sync queries for test result item table
incremental_syn_test_item_within_build_number_sql = MySQLQueryBuilder(
    query_type="incremental_syn_test_item_within_build_number",
    query_template=INCREMENTAL_SYNC_TEST_ITEM_QUERY_WITHIN_BUILD_NUMBER,
)

incremental_syn_test_item_greater_than_build_number_sql = MySQLQueryBuilder(
    query_type="incremental_syn_test_item_greater_than_build_number",
    query_template=INCREMENTAL_SYNC_TEST_ITEM_QUERY_GREATER_THAN_BUILD_NUMBER,
    params=[None]
)

# TABA EXE BUILD queries
taba_exe_build_all_build_in_branch_sql = MySQLQueryBuilder(
    query_type="taba_exe_build_all_build_in_branch",
    query_template=TABA_EXE_BUILD_ALL_BUILD_IN_BRANCH_QUERY,
    params=[None]  # BRANCH_ID parameter
)

taba_exe_build_within_build_number_sql = MySQLQueryBuilder(
    query_type="taba_exe_build_within_build_number",
    query_template=TABA_EXE_BUILD_WITHIN_BUILD_NUMBER_QUERY,
    params=[]  # No params needed, uses string formatting
)

taba_exe_build_with_build_number_sql = MySQLQueryBuilder(
    query_type="taba_exe_build_with_build_number",
    query_template=TABA_EXE_BUILD_WITH_BUILD_NUMBER_QUERY,
    params=[]  # No params needed, uses string formatting
)

taba_exe_build_latest_build_sql = MySQLQueryBuilder(
    query_type="taba_exe_build_latest_build",
    query_template=TABA_EXE_BUILD_LATEST_BUILD_QUERY,
    params=[None]  # BRANCH_ID parameter
)

taba_exe_build_cnt_sql = MySQLQueryBuilder(
    query_type="taba_exe_build_cnt",
    query_template=TABA_EXE_BUILD_CNT_QUERY,
    params=[None]  # BUILD_NUMBER parameter
)

taba_exe_build_latest_consolidated_build_sql = MySQLQueryBuilder(
    query_type="taba_exe_build_latest_consolidated_build",
    query_template=TABA_EXE_BUILD_LATEST_CONSOLIDATED_BUILD_QUERY,
    params=[None]  # BRANCH_ID parameter
)

# TEST RESULT queries
test_result_all_build_in_branch_sql = MySQLQueryBuilder(
    query_type="test_result_all_build_in_branch",
    query_template=TEST_RESULT_ALL_BUILD_IN_BRANCH_QUERY,
    params=[None]  # BRANCH_ID parameter
)

test_result_within_build_number_sql = MySQLQueryBuilder(
    query_type="test_result_within_build_number",
    query_template=TEST_RESULT_WITHIN_BUILD_NUMBER_QUERY,
    params=[None, None]  # BUILD_NUMBER_MIN, BUILD_NUMBER_MAX parameters
)

test_result_with_build_number_sql = MySQLQueryBuilder(
    query_type="test_result_with_build_number",
    query_template=TEST_RESULT_WITH_BUILD_NUMBER_QUERY,
    params=[None]  # BUILD_NUMBER parameters
)

test_result_cnt_sql = MySQLQueryBuilder(
    query_type="test_result_cnt",
    query_template=TEST_RESULT_CNT_QUERY,
    params=[None]  # BUILD_NUMBER parameter
)

test_result_consolidated_cnt_sql = MySQLQueryBuilder(
    query_type="test_result_consolidated_cnt",
    query_template=TEST_RESULT_CONSOLIDATED_CNT_QUERY,
    params=[None]  # BUILD_NUMBER parameter
)

# TEST RESULT NOTE queries (for consolidated test results with notes)
test_result_note_all_build_in_branch_sql = MySQLQueryBuilder(
    query_type="test_result_note_all_build_in_branch",
    query_template=TEST_RESULT_NOTE_ALL_BUILD_IN_BRANCH_QUERY,
    params=[None]  # BRANCH_ID parameter
)

test_result_note_within_build_number_sql = MySQLQueryBuilder(
    query_type="test_result_note_within_build_number",
    query_template=TEST_RESULT_NOTE_WITHIN_BUILD_NUMBER_QUERY,
    params=[]  # No params needed, uses string formatting
)

test_result_note_with_build_number_sql = MySQLQueryBuilder(
    query_type="test_result_note_with_build_number",
    query_template=TEST_RESULT_NOTE_WITH_BUILD_NUMBER_QUERY,
    params=[]  # No params needed, uses string formatting
)

# Get distinct branch ids
get_distinct_branch_ids_sql = MySQLQueryBuilder(
    query_type="get_distinct_branch_ids",
    query_template=GET_DISTINCT_BRANCH_IDS_QUERY,
)

# Query collection for easy access
QUERY_BUILDERS = {
    # Initial sync
    "init_sync_test_item": init_sync_test_item_sql,
    "init_sync_build": init_sync_build_sql,

    # Incremental sync - test items
    "incremental_syn_test_item_within_build_number": incremental_syn_test_item_within_build_number_sql,
    "incremental_syn_test_item_greater_than_build_number": incremental_syn_test_item_greater_than_build_number_sql,

    # TABA EXE BUILD queries
    "taba_exe_build_all_build_in_branch": taba_exe_build_all_build_in_branch_sql,
    "taba_exe_build_within_build_number": taba_exe_build_within_build_number_sql,
    "taba_exe_build_with_build_number": taba_exe_build_with_build_number_sql,
    "taba_exe_build_latest_build": taba_exe_build_latest_build_sql,
    "taba_exe_build_cnt": taba_exe_build_cnt_sql,
    "taba_exe_build_latest_consolidated_build": taba_exe_build_latest_consolidated_build_sql,

    # TEST RESULT queries
    "test_result_all_build_in_branch": test_result_all_build_in_branch_sql,
    "test_result_within_build_number": test_result_within_build_number_sql,
    "test_result_with_build_number": test_result_with_build_number_sql,
    "test_result_cnt": test_result_cnt_sql,
    "test_result_consolidated_cnt": test_result_consolidated_cnt_sql,

    # TEST RESULT NOTE queries
    "test_result_note_all_build_in_branch": test_result_note_all_build_in_branch_sql,
    "test_result_note_within_build_number": test_result_note_within_build_number_sql,
    "test_result_note_with_build_number": test_result_note_with_build_number_sql,

    # Get distinct branch ids
    "get_distinct_branch_ids": get_distinct_branch_ids_sql,
}


def get_query_builder(query_type: str) -> MySQLQueryBuilder:
    """Get a query builder by type"""
    if query_type not in QUERY_BUILDERS:
        raise ValueError(f"Unknown query type: {query_type}")
    return QUERY_BUILDERS[query_type]


def list_available_queries() -> List[str]:
    """List all available query types"""
    return list(QUERY_BUILDERS.keys())
