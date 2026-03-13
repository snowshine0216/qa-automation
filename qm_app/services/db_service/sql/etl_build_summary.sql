-- =============================================
-- Script: etl_build_summary.sql
-- Description: Part 1 - Creates TABA_EXE_BUILD table with build-level aggregation
-- Prerequisites: TEMP_Test_GRP must be created first (via etl_utility.sql)
-- Output Table: dbo.TABA_EXE_BUILD
-- =============================================

-- Cleanup output table
DROP TABLE IF EXISTS dbo.TABA_EXE_BUILD;

-- Build summary aggregation
SELECT 
    L2.BRANCH
    ,L2.BRANCH_ID
    ,L2.RALLY_PRODUCTION_RELEASE
    ,L2.IS_ACTIVE
    ,L2.RELEASE_TYPE
    ,L1.BUILD_NUMBER
    ,L1.BUILD_NUMBER as I
    ,L1.BUILD_NUMBER as C
    ,L3.LEVEL_ID
    ,L3.LEVEL_NAME
    ,L3.IS_SYNCED
    ,L3.DEPENDS_ON
    ,L3.IS_EXECUTIVE_LEVEL
    ,L3.CONSOLIDATE_STATUS
    ,L3.CONSOLIDATE_STATUS_NM
    ,L3.TEST_GROUP_ID
    ,L3.DEADLINE
    ,L4.OS
    ,L4.URL
    ,L4.EXECUTION_OS_ID
    ,L4.RALLY_OS_NAME
    ,COUNT(DISTINCT TEST_ID) as Planned_Tests
    ,COUNT(DISTINCT CASE WHEN RESULT_TYPE_ID <> 0 and SCENARIO_GROUPNAME = 'ALL' THEN TEST_ID ELSE NULL END) as Completed_Tests
    ,SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_PASSED ELSE 0 END) as TOT_NBR_PASSED
    ,SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_FAILED ELSE 0 END) as TOT_NBR_FAILED
    ,SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_MISMATCHED ELSE 0 END) as TOT_NBR_MISMATCHED
    ,SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_PASSED ELSE 0 END) +
     SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_FAILED ELSE 0 END) +
     SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_MISMATCHED ELSE 0 END) as TOT_NBR
    ,'<a href="https://aqueduct.microstrategy.com/MicroStrategyLibrary/app/0730F68F4B8B4B52AA23F0AAB46F3CA8/4421CC1A7F4EB038E00382A45C2C964F/K53--K46?dossier.filters=%5B%7B%22name%22%3A%20%22Build%20Number%22%2C%22selections%22%3A%20%5B%7B%22name%22%3A%20%22' 
     + CAST(BUILD_NUMBER AS NVARCHAR) 
     + '%22%7D%5D%7D%2C%7B%22name%22%3A%20%22OS%22%2C%22selections%22%3A%20%5B%7B%22name%22%3A%20%22'
     + OS 
     + '%22%7D%5D%7D%5D" target="_self"> Consolidation Link</a>' 
     AS Build_Consolidation_Link
INTO dbo.TABA_EXE_BUILD
FROM TEST_RESULT_ITEM_AND_NOTE T
JOIN LU_BUILD L1
    ON T.BUILD_NBR_ID = L1.BUILD_NBR_ID
JOIN LU_BRANCH L2
    ON L1.BRANCH_ID = L2.BRANCH_ID
JOIN dbo.TEMP_Test_GRP L3
    ON T.TEST_GROUP_ID = L3.TEST_GROUP_ID
JOIN LU_OS L4
    ON T.OS_ID = L4.OS_ID
GROUP BY
    L2.BRANCH
    ,L2.BRANCH_ID
    ,L2.RALLY_PRODUCTION_RELEASE
    ,L2.IS_ACTIVE
    ,L2.RELEASE_TYPE
    ,L1.BUILD_NUMBER
    ,L3.LEVEL_ID
    ,L3.LEVEL_NAME
    ,L3.IS_SYNCED
    ,L3.DEPENDS_ON
    ,L3.IS_EXECUTIVE_LEVEL
    ,L3.CONSOLIDATE_STATUS
    ,L3.CONSOLIDATE_STATUS_NM
    ,L3.TEST_GROUP_ID
    ,L3.DEADLINE
    ,L4.OS
    ,L4.URL
    ,L4.EXECUTION_OS_ID
    ,L4.RALLY_OS_NAME;

-- NOTE: Do NOT cleanup TEMP_Test_GRP here!
-- It is a shared dependency for etl_test_results.sql when running ALL parts.
-- Cleanup is handled by etl_test_results.sql after all parts complete.
