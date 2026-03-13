-- =============================================
-- Script: etl_utility.sql
-- Description: Creates or refreshes TEMP_Test_GRP table with consolidation status
-- Called by: etl_build_summary.sql, etl_test_results.sql (via Python service)
-- Output Table: dbo.TEMP_Test_GRP
-- =============================================

-- Cleanup existing temp table
DROP TABLE IF EXISTS dbo.TEMP_Test_GRP;

-- Create temp table with test group info and consolidation status
SELECT DISTINCT
    T.TEST_GROUP_ID
    ,T.LEVEL_ID
    ,T.CONSOLIDATE_STATUS
    ,CASE 
        WHEN T.CONSOLIDATE_STATUS = 0 THEN 'No Consolidation'
        WHEN T.CONSOLIDATE_STATUS = 1 THEN 'In Progress'
        WHEN T.CONSOLIDATE_STATUS = 2 THEN 'Closed'
        ELSE 'Other'
    END AS CONSOLIDATE_STATUS_NM
    ,T.DEADLINE
    ,L.LEVEL_NAME
    ,L.IS_SYNCED
    ,L.DEPENDS_ON
    ,L.IS_EXECUTIVE_LEVEL
INTO dbo.TEMP_Test_GRP
FROM RESULT_TEST_GROUP T
JOIN LU_LEVEL L ON T.LEVEL_ID = L.LEVEL_ID;

-- Create index for performance
CREATE INDEX idx_temp_test_grp_test_group_id ON dbo.TEMP_Test_GRP(TEST_GROUP_ID);
