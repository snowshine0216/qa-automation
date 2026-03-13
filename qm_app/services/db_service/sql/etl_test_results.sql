-- =============================================
-- Script: etl_test_results.sql
-- Description: Part 2 - Creates TEST_RESULT_ITEM_2 table with detailed test results
-- Prerequisites: TEMP_Test_GRP must be created first (via etl_utility.sql)
-- Output Table: dbo.TEST_RESULT_ITEM_2
-- =============================================

-- Cleanup all temp tables
DROP TABLE IF EXISTS dbo.TMP_TEST_LKP;
DROP TABLE IF EXISTS dbo.TEMP_TEST_RESULT_ITEM;
DROP TABLE IF EXISTS dbo.TEST_RESULT_ITEM_2_Temp;
DROP TABLE IF EXISTS dbo.TEMP_Test_Level_Notes_From_Scenario_Group;
DROP TABLE IF EXISTS dbo.TEMP_Test_Result_Output;

-- Step 1: Create test lookup table
SELECT
    T.TEST_ID
    ,T.TEST_NAME
    ,T.POC_LOGIN
    ,T.PATH
    ,T.RALLY_TC_ID
    ,T.RALLY_TC_OBJECT_ID
    ,T.RALLY_TC_ID_REG
    ,T.RALLY_TC_OBJECT_ID_REG
    ,T.INACTIVE
    ,T.BUILD_TYPE_ID
    ,T.TEST_TYPE_ID
    ,T.LAST_MOD_BY
    ,T.LAST_MOD_TIME
    ,L.USER_ID
    ,L.FULLNAME
    ,L.ROLE_TYPE_ID
    ,L.RALLY_USER_OBJECT_ID
    ,L.Email
    ,L2.TEAM_ID
    ,L2.TEAM_NAME
    ,L2.TRANSVERSAL
    ,L2.PARENT_TEAM_ID
    ,L2.SCRUM_MASTER
    ,L2.TIMEZONE
INTO dbo.TMP_TEST_LKP
FROM LU_TEST T
LEFT JOIN LU_USER L
    ON T.POC_LOGIN = L.LOGIN
LEFT JOIN LU_TEAM L2
    ON L.TEAM_ID = L2.TEAM_ID;

CREATE INDEX idx_tmp_test_lkp_id ON dbo.TMP_TEST_LKP(TEST_ID);

-- Step 2: Create temp table for level notes
SELECT * INTO dbo.TEMP_Test_Level_Notes_From_Scenario_Group FROM Test_Level_Notes_From_Scenario_Group;

CREATE INDEX idx_temp_notes_test_id ON dbo.TEMP_Test_Level_Notes_From_Scenario_Group(TEST_ID);
CREATE INDEX idx_temp_notes_test_group_id ON dbo.TEMP_Test_Level_Notes_From_Scenario_Group(TEST_GROUP_ID);
CREATE INDEX idx_temp_notes_os_id ON dbo.TEMP_Test_Level_Notes_From_Scenario_Group(OS_ID);

-- Step 3: Create temp table for result output
SELECT * INTO dbo.TEMP_Test_Result_Output FROM Test_Result_Output;

CREATE INDEX idx_temp_output_test_id ON dbo.TEMP_Test_Result_Output(TEST_ID);
CREATE INDEX idx_temp_output_test_group_id ON dbo.TEMP_Test_Result_Output(TEST_GROUP_ID);

-- Step 4: Create intermediate result item table
SELECT
    T.TEST_ID
    ,T.TEST_RESULT_ID
    ,T.TEST_GROUP_ID
    ,L5.TEAM_ID
    ,L5.TEAM_NAME
    ,L5.FULLNAME
    ,L5.Email
    ,L5.TRANSVERSAL
    ,L5.SCRUM_MASTER
    ,L5.TIMEZONE
    ,L5.TEST_NAME
    ,L2.BRANCH
    ,L2.BRANCH_ID
    ,L2.IS_ACTIVE
    ,L1.BUILD_NUMBER
    ,L3.LEVEL_ID
    ,L3.LEVEL_NAME
    ,L3.CONSOLIDATE_STATUS
    ,L3.CONSOLIDATE_STATUS_NM
    ,L4.OS
    ,L6.URL
    ,L6.Result_link
    ,T.START_TIME
    ,T.END_TIME
    ,CAST(T.DURATION AS DECIMAL(18, 2)) / (24*60*60) as DURATION
    ,L7.RESULT_TYPE_ID
    ,L7.RESULT_TYPE
    ,L8.Concatenated_Notes
    ,T.IS_GAS_CRASH_REPORTED
    ,T.IS_GTS_ISSUE_REPORTED
    ,T.IS_LEAK
    ,T.IS_ASSERTION_REPORTED
    ,T.SCENARIO_GROUPNAME
    ,T.RESULT_LOCATION
    ,SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_PASSED ELSE 0 END) as TOT_NBR_PASSED
    ,SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_FAILED ELSE 0 END) as TOT_NBR_FAILED
    ,SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_MISMATCHED ELSE 0 END) as TOT_NBR_MISMATCHED
    ,SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_PASSED ELSE 0 END) +
     SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_FAILED ELSE 0 END) +
     SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_MISMATCHED ELSE 0 END) as TOT_NBR
    ,T.RALLY_TEST_SET_OBJECT_ID
    ,T.NOTE_MOD_TIME
    ,T.OS_ID
    ,L5.RALLY_TC_ID
    ,L5.RALLY_TC_ID_REG
    ,T.Note
INTO dbo.TEMP_TEST_RESULT_ITEM
FROM TEST_RESULT_ITEM_AND_NOTE T
JOIN LU_BUILD L1
    ON T.BUILD_NBR_ID = L1.BUILD_NBR_ID
JOIN LU_BRANCH L2
    ON L1.BRANCH_ID = L2.BRANCH_ID
LEFT JOIN dbo.TEMP_Test_GRP L3
    ON T.TEST_GROUP_ID = L3.TEST_GROUP_ID
JOIN LU_OS L4
    ON T.OS_ID = L4.OS_ID
LEFT JOIN dbo.TMP_TEST_LKP L5
    ON T.TEST_ID = L5.TEST_ID
LEFT JOIN dbo.TEMP_Test_Result_Output L6
    ON T.TEST_ID = L6.TEST_ID
    AND T.TEST_RESULT_ID = L6.TEST_RESULT_ID
LEFT JOIN LU_RESULT_TYPE L7
    ON T.RESULT_TYPE_ID = L7.RESULT_TYPE_ID
LEFT JOIN dbo.TEMP_Test_Level_Notes_From_Scenario_Group L8
    ON T.TEST_ID = L8.TEST_ID
    AND T.TEST_GROUP_ID = L8.TEST_GROUP_ID
    AND T.OS_ID = L8.OS_ID
GROUP BY
    T.TEST_ID
    ,T.TEST_RESULT_ID
    ,T.TEST_GROUP_ID
    ,L5.TEAM_ID
    ,L5.TEAM_NAME
    ,L5.FULLNAME
    ,L5.Email
    ,L5.TRANSVERSAL
    ,L5.SCRUM_MASTER
    ,L5.TIMEZONE
    ,L5.TEST_NAME
    ,L2.BRANCH
    ,L2.BRANCH_ID
    ,L2.IS_ACTIVE
    ,L1.BUILD_NUMBER
    ,L3.LEVEL_ID
    ,L3.LEVEL_NAME
    ,L3.CONSOLIDATE_STATUS
    ,L3.CONSOLIDATE_STATUS_NM
    ,L4.OS
    ,L6.URL
    ,L6.Result_link
    ,T.START_TIME
    ,T.END_TIME
    ,T.DURATION
    ,L7.RESULT_TYPE_ID
    ,L7.RESULT_TYPE
    ,L8.Concatenated_Notes
    ,T.IS_GAS_CRASH_REPORTED
    ,T.IS_GTS_ISSUE_REPORTED
    ,T.IS_LEAK
    ,T.IS_ASSERTION_REPORTED
    ,T.SCENARIO_GROUPNAME
    ,T.RESULT_LOCATION
    ,T.RALLY_TEST_SET_OBJECT_ID
    ,T.NOTE_MOD_TIME
    ,T.OS_ID
    ,L5.RALLY_TC_ID
    ,L5.RALLY_TC_ID_REG
    ,T.Note;

CREATE INDEX idx_temp_result_item_test_id ON dbo.TEMP_TEST_RESULT_ITEM(TEST_ID);
CREATE INDEX idx_temp_result_item_test_group_id ON dbo.TEMP_TEST_RESULT_ITEM(TEST_GROUP_ID);
CREATE INDEX idx_temp_result_item_os_id ON dbo.TEMP_TEST_RESULT_ITEM(OS_ID);

-- Step 5: Create enriched temp table with calculated fields
SELECT 
    T.*
    ,CASE 
        WHEN LEN(Concatenated_Notes) > 0 THEN 1
        WHEN RESULT_TYPE_ID IN (0, 1, 53) THEN 0
        WHEN CONSOLIDATE_STATUS IN (1, 2) AND (
            IS_ASSERTION_REPORTED = 1 OR 
            IS_LEAK > 1 OR 
            TOT_NBR_FAILED > 0 OR 
            TOT_NBR_MISMATCHED > 0 OR 
            TOT_NBR = 0
        ) THEN 2
        ELSE 0
    END as Update_Status_ID
    ,CASE 
        WHEN LEN(Concatenated_Notes) > 0 THEN 'Updated'
        WHEN RESULT_TYPE_ID IN (0, 1, 53) THEN 'Not Needed'
        WHEN CONSOLIDATE_STATUS IN (1, 2) AND (
            IS_ASSERTION_REPORTED = 1 OR 
            IS_LEAK > 1 OR 
            TOT_NBR_FAILED > 0 OR 
            TOT_NBR_MISMATCHED > 0 OR 
            TOT_NBR = 0
        ) THEN 'Update Required'
        ELSE 'Not Needed'
    END as Update_Status
    ,CASE 
        WHEN CHARINDEX('DE', Concatenated_Notes) > 0 THEN 
            SUBSTRING(
                Concatenated_Notes, 
                CHARINDEX('DE', Concatenated_Notes), 
                CASE 
                    WHEN CHARINDEX(',', Concatenated_Notes, CHARINDEX('DE', Concatenated_Notes)) > 0 THEN 
                        CHARINDEX(',', Concatenated_Notes, CHARINDEX('DE', Concatenated_Notes)) - CHARINDEX('DE', Concatenated_Notes)
                    ELSE LEN(Concatenated_Notes)
                END
            ) 
        ELSE NULL 
    END AS Defect_NBR
    ,CASE 
        WHEN CHARINDEX('US', Concatenated_Notes) > 0 THEN 
            SUBSTRING(
                Concatenated_Notes, 
                CHARINDEX('US', Concatenated_Notes), 
                CASE 
                    WHEN CHARINDEX(',', Concatenated_Notes, CHARINDEX('US', Concatenated_Notes)) > 0 THEN 
                        CHARINDEX(',', Concatenated_Notes, CHARINDEX('US', Concatenated_Notes)) - CHARINDEX('US', Concatenated_Notes)
                    ELSE LEN(Concatenated_Notes)
                END
            )
        ELSE NULL 
    END AS USR_STRY_NBR
    ,'<a href="https://aqueduct.microstrategy.com/MicroStrategyLibrary/app/0730F68F4B8B4B52AA23F0AAB46F3CA8/4421CC1A7F4EB038E00382A45C2C964F/K84F900ADB748844E2C3E53928A557254--KA261AA92DC4A38FC96B8388A8B282FEA?dossier.filters=%5B%7B%22name%22%3A%20%22Test%20Name%22%2C%22selections%22%3A%20%5B%7B%22name%22%3A%20%22' + REPLACE(TEST_NAME, ' ', '%20') + '%22%7D%5D%7D%5D" target="_self"> Test History</a>'
     as Test_history_Link
    ,GETDATE() as Data_Refresh_ts
    ,COALESCE(NULLIF(TRIM(T.RALLY_TC_ID_REG), ''), NULLIF(TRIM(T.RALLY_TC_ID), '')) as RALLY_TC_COAL
INTO dbo.TEST_RESULT_ITEM_2_Temp
FROM dbo.TEMP_TEST_RESULT_ITEM T;

CREATE INDEX idx_temp2_test_id ON dbo.TEST_RESULT_ITEM_2_Temp(TEST_ID);
CREATE INDEX idx_temp2_test_group_id ON dbo.TEST_RESULT_ITEM_2_Temp(TEST_GROUP_ID);
CREATE INDEX idx_temp2_os_id ON dbo.TEST_RESULT_ITEM_2_Temp(OS_ID);

-- Step 6: Create final output table
DROP TABLE IF EXISTS dbo.TEST_RESULT_ITEM_2;

SELECT * INTO dbo.TEST_RESULT_ITEM_2 FROM dbo.TEST_RESULT_ITEM_2_Temp;

CREATE INDEX idx_final_test_id ON dbo.TEST_RESULT_ITEM_2(TEST_ID);
CREATE INDEX idx_final_test_group_id ON dbo.TEST_RESULT_ITEM_2(TEST_GROUP_ID);
CREATE INDEX idx_final_os_id ON dbo.TEST_RESULT_ITEM_2(OS_ID);

-- Cleanup all temp tables
DROP TABLE IF EXISTS dbo.TMP_TEST_LKP;
DROP TABLE IF EXISTS dbo.TEMP_Test_GRP;
DROP TABLE IF EXISTS dbo.TEMP_TEST_RESULT_ITEM;
DROP TABLE IF EXISTS dbo.TEST_RESULT_ITEM_2_Temp;
DROP TABLE IF EXISTS dbo.TEMP_Test_Level_Notes_From_Scenario_Group;
DROP TABLE IF EXISTS dbo.TEMP_Test_Result_Output;
