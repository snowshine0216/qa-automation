# Note: Despite the filename suggesting MySQL, these queries use SQL Server syntax
# (POSTTESTDB.dbo.TABLE_NAME format). Consider renaming to sql_server_query_templates.py
# or updating queries to use MySQL syntax if targeting MySQL database.

level_ids = [8, 3, 67, 66]
level_placeholders = ",".join(["?" for _ in level_ids])
level_values = ",".join([str(id) for id in level_ids])


def generate_build_placeholders(build_count: int) -> str:
    """Generate placeholders for build numbers"""
    return ",".join(["?" for _ in range(build_count)])


# Initial sync queries
INITIAL_SYNC_TEST_ITEM_QUERY = """
WITH RankedResults AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY TEST_RESULT_ID ORDER BY [END_TIME] DESC) AS rn
    FROM POSTTESTDB.dbo.TEST_RESULT_ITEM_2
    WHERE BUILD_NUMBER > '11.5.0600.0000'
      AND CONSOLIDATE_STATUS = 2
      AND RESULT_TYPE_ID != 10
      AND RESULT_TYPE != 'In Progress'
)
SELECT * FROM RankedResults WHERE rn = 1
"""

INITIAL_SYNC_TABA_EXE_BUILD_QUERY = """SELECT * FROM POSTTESTDB.dbo.TABA_EXE_BUILD
WHERE BUILD_NUMBER >= '11.4.0600.0000' AND  RESULT_TYPE != 'In Progress'
AND LEVEL_ID IN ({level_placeholders})
""".format(level_placeholders=level_placeholders)

# Incremental sync query for test result item table
# Note: build_placeholders should be formatted at runtime using generate_build_placeholders()
INCREMENTAL_SYNC_TEST_ITEM_QUERY_WITHIN_BUILD_NUMBER = """
WITH RankedResults AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY TEST_RESULT_ID ORDER BY [END_TIME] DESC) AS rn
    FROM POSTTESTDB.dbo.TEST_RESULT_ITEM_2
    WHERE RESULT_TYPE != 'In Progress'
      AND BUILD_NUMBER IN ({{build_placeholders}})
      AND LEVEL_ID IN ({level_values})
      AND RESULT_TYPE_ID != 10
)
SELECT * FROM RankedResults WHERE rn = 1
""".format(level_values=level_values)

INCREMENTAL_SYNC_TEST_ITEM_QUERY_GREATER_THAN_BUILD_NUMBER = """
WITH RankedResults AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY TEST_RESULT_ID ORDER BY [END_TIME] DESC) AS rn
    FROM POSTTESTDB.dbo.TEST_RESULT_ITEM_2
    WHERE RESULT_TYPE != 'In Progress'
      AND BUILD_NUMBER >= ?
      AND LEVEL_ID IN ({level_values})
      AND RESULT_TYPE_ID != 10
)
SELECT * FROM RankedResults WHERE rn = 1
""".format(level_values=level_values)

# Incremental sync query for taba exe build table
TABA_EXE_BUILD_ALL_BUILD_IN_BRANCH_QUERY = """SELECT * FROM POSTTESTDB.dbo.TABA_EXE_BUILD
    WHERE BRANCH_ID = ? AND Planned_Tests = Completed_Tests AND LEVEL_ID IN ({level_values})
""".format(level_values=level_values)

TABA_EXE_BUILD_WITHIN_BUILD_NUMBER_QUERY = """SELECT * FROM POSTTESTDB.dbo.TABA_EXE_BUILD
    WHERE BUILD_NUMBER >= '{{start_build_number}}' AND BUILD_NUMBER <= '{{end_build_number}}' AND LEVEL_ID IN ({level_values})
""".format(level_values=level_values)

TABA_EXE_BUILD_WITH_BUILD_NUMBER_QUERY = """SELECT * FROM POSTTESTDB.dbo.TABA_EXE_BUILD
    WHERE BUILD_NUMBER = '{{build_number}}' AND LEVEL_ID IN ({level_values})
""".format(level_values=level_values)

# Incremental sync query for test result table
TEST_RESULT_ALL_BUILD_IN_BRANCH_QUERY = """
WITH RankedResults AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY TEST_RESULT_ID ORDER BY [END_TIME] DESC) AS rn
    FROM POSTTESTDB.dbo.TEST_RESULT_ITEM_2
    WHERE RESULT_TYPE != 'In Progress'
      AND BRANCH_ID = ?
      AND LEVEL_ID IN ({level_values})
      AND RESULT_TYPE_ID != 10
)
SELECT * FROM RankedResults WHERE rn = 1
""".format(level_values=level_values)

TEST_RESULT_WITHIN_BUILD_NUMBER_QUERY = """
WITH RankedResults AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY TEST_RESULT_ID ORDER BY [END_TIME] DESC) AS rn
    FROM POSTTESTDB.dbo.TEST_RESULT_ITEM_2
    WHERE RESULT_TYPE != 'In Progress'
      AND BUILD_NUMBER >= '{{build_number}}'
      AND BUILD_NUMBER <= '{{build_number}}'
      AND LEVEL_ID IN ({level_values})
      AND RESULT_TYPE_ID != 10
)
SELECT * FROM RankedResults WHERE rn = 1
""".format(level_values=level_values)

TEST_RESULT_WITH_BUILD_NUMBER_QUERY = """
WITH RankedResults AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY TEST_RESULT_ID ORDER BY [END_TIME] DESC) AS rn
    FROM POSTTESTDB.dbo.TEST_RESULT_ITEM_2
    WHERE RESULT_TYPE_ID != 10
      AND BUILD_NUMBER = '{{build_number}}'
      AND LEVEL_ID IN ({level_values})
)
SELECT * FROM RankedResults WHERE rn = 1
""".format(level_values=level_values)


TEST_RESULT_NOTE_ALL_BUILD_IN_BRANCH_QUERY = """
WITH RankedResults AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY TEST_RESULT_ID ORDER BY [END_TIME] DESC) AS rn
    FROM POSTTESTDB.dbo.TEST_RESULT_ITEM_2
    WHERE CONSOLIDATE_STATUS = 2
      AND BRANCH_ID = ?
      AND LEVEL_ID IN ({level_values})
      AND RESULT_TYPE_ID != 10
)
SELECT * FROM RankedResults WHERE rn = 1
""".format(level_values=level_values)

TEST_RESULT_NOTE_WITHIN_BUILD_NUMBER_QUERY = """
WITH RankedResults AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY TEST_RESULT_ID ORDER BY [END_TIME] DESC) AS rn
    FROM POSTTESTDB.dbo.TEST_RESULT_ITEM_2
    WHERE CONSOLIDATE_STATUS = 2
      AND BUILD_NUMBER >= '{{start_build_number}}'
      AND BUILD_NUMBER <= '{{end_build_number}}'
      AND LEVEL_ID IN ({level_values})
      AND RESULT_TYPE_ID != 10
)
SELECT * FROM RankedResults WHERE rn = 1
""".format(level_values=level_values)

TEST_RESULT_NOTE_WITH_BUILD_NUMBER_QUERY = """
WITH RankedResults AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY TEST_RESULT_ID ORDER BY [END_TIME] DESC) AS rn
    FROM POSTTESTDB.dbo.TEST_RESULT_ITEM_2
    WHERE CONSOLIDATE_STATUS = 2
      AND BUILD_NUMBER = '{{build_number}}'
      AND LEVEL_ID IN ({level_values})
      AND RESULT_TYPE_ID != 10
)
SELECT * FROM RankedResults WHERE rn = 1
""".format(level_values=level_values)

# Incremental sync query for taba exe build table - get latest build number
TABA_EXE_BUILD_LATEST_BUILD_QUERY = """SELECT TOP 1 BUILD_NUMBER FROM POSTTESTDB.dbo.TABA_EXE_BUILD WHERE BRANCH_ID = ?
    AND Planned_Tests = Completed_Tests AND LEVEL_ID IN ({level_values})
    GROUP BY BUILD_NUMBER HAVING COUNT(*) >= 2
    ORDER BY BUILD_NUMBER DESC
""".format(level_values=level_values)

# Incremental sync query for taba exe build table - get count of builds
TABA_EXE_BUILD_CNT_QUERY = """SELECT COUNT(*) FROM POSTTESTDB.dbo.TABA_EXE_BUILD WHERE BUILD_NUMBER = ?
    AND Planned_Tests = Completed_Tests AND LEVEL_ID IN ({level_values})
""".format(level_values=level_values)

# Incremental sync query for test result table - get count of builds
TEST_RESULT_CNT_QUERY = """
WITH RankedResults AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY TEST_RESULT_ID ORDER BY [END_TIME] DESC) AS rn
    FROM POSTTESTDB.dbo.TEST_RESULT_ITEM_2
    WHERE BUILD_NUMBER = ?
      AND LEVEL_ID IN ({level_values})
      AND RESULT_TYPE_ID != 10
)
SELECT COUNT(*) FROM RankedResults WHERE rn = 1
""".format(level_values=level_values)

# Incremental sync test result notes - get latest consolidated build number
TABA_EXE_BUILD_LATEST_CONSOLIDATED_BUILD_QUERY = """SELECT TOP 1 BUILD_NUMBER FROM POSTTESTDB.dbo.TABA_EXE_BUILD
    WHERE BRANCH_ID = ? AND LEVEL_ID IN ({level_values}) AND Consolidate_Status = 2
    ORDER BY BUILD_NUMBER DESC
""".format(level_values=level_values)

# Incremental sync test result notes - get count of consolidated test results
TEST_RESULT_CONSOLIDATED_CNT_QUERY = """
WITH RankedResults AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY TEST_RESULT_ID ORDER BY [END_TIME] DESC) AS rn
    FROM POSTTESTDB.dbo.TEST_RESULT_ITEM_2
    WHERE BUILD_NUMBER = ?
      AND CONSOLIDATE_STATUS = 2
      AND LEVEL_ID IN ({level_values})
      AND RESULT_TYPE_ID != 10
)
SELECT COUNT(*) FROM RankedResults WHERE rn = 1
""".format(level_values=level_values)


# Get distinct branch ids
GET_DISTINCT_BRANCH_IDS_QUERY = """SELECT DISTINCT BRANCH_ID FROM POSTTESTDB.dbo.TABA_EXE_BUILD ORDER BY BRANCH_ID DESC"""
