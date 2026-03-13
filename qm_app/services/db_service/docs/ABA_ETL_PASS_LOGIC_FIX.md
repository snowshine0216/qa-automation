# ABA ETL Pass Logic Fix Document

**Date:** 2026-01-06  
**Author:** Auto-generated  
**Status:** Pending Review  

---

## Problem Statement

The current ETL stored procedure (`dbo.spExecute_ETL`) in `aba_etl.sql` has an inconsistency between the **test case pass logic** and the **"review required" logic**. Specifically:

> **Issue:** Test results remain marked as "Pass" (Not Needed for review) even when there is a memory leak (`IS_LEAK > 1`).

---

## Current Logic Analysis

### Location in `aba_etl.sql` (Lines 290-314)

```sql
, CASE 
    WHEN  LEN(Concatenated_Notes) > 0 THEN 1
    WHEN RESULT_TYPE_ID IN (0, 1, 53) THEN 0          -- <-- Problem: This is checked BEFORE leak check
    WHEN CONSOLIDATE_STATUS IN (1, 2) AND (
        IS_ASSERTION_REPORTED = 1 OR 
        IS_LEAK > 1 OR                                 -- Leak check only happens here
        TOT_NBR_FAILED > 0 OR 
        TOT_NBR_MISMATCHED > 0 OR 
        TOT_NBR = 0
    ) THEN 2
    ELSE 0
END as Update_Status_ID
, CASE 
    WHEN  LEN(Concatenated_Notes) > 0 THEN  'Updated'
    WHEN RESULT_TYPE_ID IN (0, 1, 53) THEN 'Not Needed' -- <-- Same problem
    WHEN CONSOLIDATE_STATUS IN (1, 2) AND (
        IS_ASSERTION_REPORTED = 1 OR 
        IS_LEAK > 1 OR 
        TOT_NBR_FAILED > 0 OR 
        TOT_NBR_MISMATCHED > 0 OR 
        TOT_NBR = 0
    ) THEN  'Update Required'
    ELSE 'Not Needed'
END as Update_Status
```

### Problem Explanation

| Condition | Current Behavior | Expected Behavior |
|-----------|------------------|-------------------|
| `RESULT_TYPE_ID = 1` (Pass) + `IS_LEAK = 0` | ✅ Not Needed | ✅ Not Needed |
| `RESULT_TYPE_ID = 1` (Pass) + `IS_LEAK > 1` | ❌ **Not Needed** | ✅ **Update Required** |
| `RESULT_TYPE_ID = 53` + `IS_LEAK > 1` | ❌ **Not Needed** | ✅ **Update Required** |

The CASE statement evaluates conditions in order, and `RESULT_TYPE_ID IN (0, 1, 53)` is evaluated **before** the leak/assertion/failure checks. This means memory leaks are ignored for tests with these result types.

---

## RESULT_TYPE_ID Reference

| RESULT_TYPE_ID | Meaning |
|----------------|---------|
| 0 | Not Executed / No Result |
| 1 | Pass |
| 53 | Conditional Pass |

---

## Proposed Fix

### Solution
Reorder the CASE statement conditions to check for issues (leak, assertion, failures, mismatches) **before** checking `RESULT_TYPE_ID`. This ensures the pass logic is consistent with the "review required" logic.

### Modified Logic

```sql
, CASE 
    WHEN  LEN(Concatenated_Notes) > 0 THEN 1
    -- NEW: Check for issues BEFORE result type (consistent with review required logic)
    WHEN CONSOLIDATE_STATUS IN (1, 2) AND (
        IS_ASSERTION_REPORTED = 1 OR 
        IS_LEAK > 1 OR 
        TOT_NBR_FAILED > 0 OR 
        TOT_NBR_MISMATCHED > 0 OR 
        TOT_NBR = 0
    ) THEN 2
    WHEN RESULT_TYPE_ID IN (0, 1, 53) THEN 0
    ELSE 0
END as Update_Status_ID
, CASE 
    WHEN  LEN(Concatenated_Notes) > 0 THEN  'Updated'
    -- NEW: Check for issues BEFORE result type (consistent with review required logic)
    WHEN CONSOLIDATE_STATUS IN (1, 2) AND (
        IS_ASSERTION_REPORTED = 1 OR 
        IS_LEAK > 1 OR 
        TOT_NBR_FAILED > 0 OR 
        TOT_NBR_MISMATCHED > 0 OR 
        TOT_NBR = 0
    ) THEN  'Update Required'
    WHEN RESULT_TYPE_ID IN (0, 1, 53) THEN 'Not Needed'
    ELSE 'Not Needed'
END as Update_Status
```

---

## SQL Update Script

### Option 1: Modify the Stored Procedure

Run this script directly in the database to update the stored procedure:

```sql
-- =====================================================
-- ABA ETL Pass Logic Fix
-- Issue: Memory leak results marked as "Pass" 
-- Fix: Reorder CASE conditions to check issues before result type
-- Date: 2026-01-06
-- =====================================================

ALTER PROCEDURE dbo.spExecute_ETL
AS
BEGIN
SET NOCOUNT ON;

DROP TABLE IF EXISTS dbo.TMP_TEST_LKP;
DROP TABLE IF EXISTS dbo.TEMP_Test_GRP;
DROP TABLE IF EXISTS dbo.TEMP_TEST_RESULT_ITEM;
DROP TABLE IF EXISTS dbo.TEST_RESULT_ITEM_2_Temp;
DROP TABLE IF EXISTS dbo.TEMP_Test_Level_Notes_From_Scenario_Group;
DROP TABLE IF EXISTS dbo.TEMP_Test_Result_Output;
DROP TABLE IF EXISTS dbo.TABA_EXE_BUILD;

SELECT
DISTINCT
 T.TEST_GROUP_ID
,T.LEVEL_ID
,T.CONSOLIDATE_STATUS
, CASE WHEN T.CONSOLIDATE_STATUS = 0 THEN 'No Consolidation'  WHEN T.CONSOLIDATE_STATUS = 1 THEN 'In Progress'  WHEN T.CONSOLIDATE_STATUS = 2 THEN 'Closed' ELSE 'Other' END as CONSOLIDATE_STATUS_NM
,T.DEADLINE
,LEVEL_NAME
,IS_SYNCED
,DEPENDS_ON
,IS_EXECUTIVE_LEVEL
INTO dbo.TEMP_Test_GRP
FROM 
RESULT_TEST_GROUP T
JOIN LU_LEVEL L
ON T.LEVEL_ID=L.LEVEL_ID;

CREATE INDEX idx_temp_test_grp_test_group_id ON dbo.TEMP_Test_GRP(TEST_GROUP_ID);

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
,COUNT( DISTINCT TEST_ID) as Planned_Tests
,COUNT( DISTINCT CASE WHEN RESULT_TYPE_ID <>0 and SCENARIO_GROUPNAME= 'ALL' THEN TEST_ID ELSE NULL END) as Completed_Tests
,SUM(  CASE WHEN SCENARIO_GROUPNAME= 'ALL' THEN NBR_PASSED ELSE 0 END) as TOT_NBR_PASSED
,SUM(  CASE WHEN SCENARIO_GROUPNAME= 'ALL' THEN NBR_FAILED ELSE 0 END) as TOT_NBR_FAILED
,SUM(  CASE WHEN SCENARIO_GROUPNAME= 'ALL' THEN NBR_MISMATCHED ELSE 0 END) as TOT_NBR_MISMATCHED
,SUM(  CASE WHEN SCENARIO_GROUPNAME= 'ALL' THEN NBR_PASSED ELSE 0 END) +
SUM(  CASE WHEN SCENARIO_GROUPNAME= 'ALL' THEN NBR_FAILED ELSE 0 END) +
SUM(  CASE WHEN SCENARIO_GROUPNAME= 'ALL' THEN NBR_MISMATCHED ELSE 0 END) as TOT_NBR
,
       '<a href="https://aqueduct.microstrategy.com/MicroStrategyLibrary/app/0730F68F4B8B4B52AA23F0AAB46F3CA8/4421CC1A7F4EB038E00382A45C2C964F/K53--K46?dossier.filters=%5B%7B%22name%22%3A%20%22Build%20Number%22%2C%22selections%22%3A%20%5B%7B%22name%22%3A%20%22' 
       + CAST(BUILD_NUMBER AS NVARCHAR) 
       + '%22%7D%5D%7D%2C%7B%22name%22%3A%20%22OS%22%2C%22selections%22%3A%20%5B%7B%22name%22%3A%20%22'
       + OS 
       + '%22%7D%5D%7D%5D" target="_self"> Consolidation Link</a>' 
AS Build_Consolidation_Link
INTO dbo.TABA_EXE_BUILD
FROM TEST_RESULT_ITEM_AND_NOTE T
JOIN   LU_BUILD L1
ON T.BUILD_NBR_ID = L1.BUILD_NBR_ID
JOIN  LU_BRANCH L2
ON L1.BRANCH_ID = L2.BRANCH_ID
JOIN  dbo.TEMP_Test_GRP L3
ON T.TEST_GROUP_ID = L3.TEST_GROUP_ID
JOIN  LU_OS L4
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
,L4.RALLY_OS_NAME
;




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
FROM  LU_TEST T
LEFT JOIN LU_USER L
ON T.POC_LOGIN = L.LOGIN
LEFT JOIN LU_TEAM L2
ON L.TEAM_ID = L2.TEAM_ID;


CREATE INDEX idx_tmp_test_lkp_id ON dbo.TMP_TEST_LKP(TEST_ID);

DROP TABLE IF EXISTS dbo.TEMP_Test_GRP; 

SELECT
DISTINCT
 T.TEST_GROUP_ID
,T.LEVEL_ID
,T.CONSOLIDATE_STATUS
, CASE WHEN T.CONSOLIDATE_STATUS = 0 THEN 'No Consolidation'  WHEN T.CONSOLIDATE_STATUS = 1 THEN 'In Progress'  WHEN T.CONSOLIDATE_STATUS = 2 THEN 'Closed' ELSE 'Other' END as CONSOLIDATE_STATUS_NM
,T.DEADLINE
,LEVEL_NAME
,IS_SYNCED
,DEPENDS_ON
,IS_EXECUTIVE_LEVEL
INTO dbo.TEMP_Test_GRP
FROM 
RESULT_TEST_GROUP T
JOIN LU_LEVEL L
ON T.LEVEL_ID=L.LEVEL_ID;

CREATE INDEX idx_temp_test_grp_test_group_id2 ON dbo.TEMP_Test_GRP(TEST_GROUP_ID);

DROP TABLE IF EXISTS dbo.TEMP_Test_Level_Notes_From_Scenario_Group;

SELECT * INTO dbo.TEMP_Test_Level_Notes_From_Scenario_Group from Test_Level_Notes_From_Scenario_Group;

CREATE INDEX idx_temp_test_result_item_id1 ON dbo.TEMP_Test_Level_Notes_From_Scenario_Group(TEST_ID);
CREATE INDEX idx_temp_test_result_item_id2 ON dbo.TEMP_Test_Level_Notes_From_Scenario_Group(TEST_GROUP_ID);
CREATE INDEX idx_temp_test_result_item_id3 ON dbo.TEMP_Test_Level_Notes_From_Scenario_Group(OS_ID);

DROP TABLE IF EXISTS dbo.TEMP_Test_Result_Output;

SELECT * INTO dbo.TEMP_Test_Result_Output from Test_Result_Output;
CREATE INDEX idx_temp_test_result_item_id1 ON dbo.TEMP_Test_Result_Output(TEST_ID);
CREATE INDEX idx_temp_test_result_item_id2 ON dbo.TEMP_Test_Result_Output(TEST_GROUP_ID);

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
,SUM(  CASE WHEN SCENARIO_GROUPNAME= 'ALL' THEN NBR_PASSED ELSE 0 END) as TOT_NBR_PASSED
,SUM(  CASE WHEN SCENARIO_GROUPNAME= 'ALL' THEN NBR_FAILED ELSE 0 END) as TOT_NBR_FAILED
,SUM(  CASE WHEN SCENARIO_GROUPNAME= 'ALL' THEN NBR_MISMATCHED ELSE 0 END) as TOT_NBR_MISMATCHED
,SUM(  CASE WHEN SCENARIO_GROUPNAME= 'ALL' THEN NBR_PASSED ELSE 0 END) +
SUM(  CASE WHEN SCENARIO_GROUPNAME= 'ALL' THEN NBR_FAILED ELSE 0 END) +
SUM(  CASE WHEN SCENARIO_GROUPNAME= 'ALL' THEN NBR_MISMATCHED ELSE 0 END) as TOT_NBR
,T.RALLY_TEST_SET_OBJECT_ID
,T.NOTE_MOD_TIME
,T.OS_ID
,L5.RALLY_TC_ID
,L5.RALLY_TC_ID_REG
,T.Note
INTO dbo.TEMP_TEST_RESULT_ITEM
FROM TEST_RESULT_ITEM_AND_NOTE T
JOIN   LU_BUILD L1
ON T.BUILD_NBR_ID = L1.BUILD_NBR_ID
JOIN  LU_BRANCH L2
ON L1.BRANCH_ID = L2.BRANCH_ID
LEFT JOIN  dbo.TEMP_Test_GRP L3
ON T.TEST_GROUP_ID = L3.TEST_GROUP_ID
JOIN  LU_OS L4
ON T.OS_ID = L4.OS_ID
LEFT JOIN  dbo.TMP_TEST_LKP L5
ON T.TEST_ID = L5.TEST_ID
LEFT JOIN  dbo.TEMP_Test_Result_Output L6
ON T.TEST_ID = L6.TEST_ID
and  T.TEST_RESULT_ID = L6.TEST_RESULT_ID
LEFT JOIN  LU_RESULT_TYPE L7
ON T.RESULT_TYPE_ID = L7.RESULT_TYPE_ID
LEFT JOIN  dbo.TEMP_Test_Level_Notes_From_Scenario_Group L8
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
,T.Note
;

CREATE INDEX idx_temp_test_result_item_id4 ON dbo.TEMP_TEST_RESULT_ITEM(TEST_ID);
CREATE INDEX idx_temp_test_result_item_id5 ON dbo.TEMP_TEST_RESULT_ITEM(TEST_GROUP_ID);
CREATE INDEX idx_temp_test_result_item_id6 ON dbo.TEMP_TEST_RESULT_ITEM(OS_ID);

-- =====================================================
-- FIXED SECTION: Reordered CASE conditions
-- Issues are now checked BEFORE result type
-- =====================================================
SELECT T.* 
, CASE 
    WHEN  LEN(Concatenated_Notes) > 0 THEN 1
    -- FIX: Check for issues BEFORE result type (consistent with review required logic)
    WHEN CONSOLIDATE_STATUS IN (1, 2) AND (
        IS_ASSERTION_REPORTED = 1 OR 
        IS_LEAK > 1 OR 
        TOT_NBR_FAILED > 0 OR 
        TOT_NBR_MISMATCHED > 0 OR 
        TOT_NBR = 0
    ) THEN 2
    WHEN RESULT_TYPE_ID IN (0, 1, 53) THEN 0
    ELSE 0
END as Update_Status_ID
, CASE 
    WHEN  LEN(Concatenated_Notes) > 0 THEN  'Updated'
    -- FIX: Check for issues BEFORE result type (consistent with review required logic)
    WHEN CONSOLIDATE_STATUS IN (1, 2) AND (
        IS_ASSERTION_REPORTED = 1 OR 
        IS_LEAK > 1 OR 
        TOT_NBR_FAILED > 0 OR 
        TOT_NBR_MISMATCHED > 0 OR 
        TOT_NBR = 0
    ) THEN  'Update Required'
    WHEN RESULT_TYPE_ID IN (0, 1, 53) THEN 'Not Needed'
    ELSE 'Not Needed'
END as Update_Status
    ,    CASE 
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
    , CASE 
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
     , getdate() as Data_Refresh_ts
     ,COALESCE(NULLIF(trim(T.RALLY_TC_ID_REG), ''),NULLIF(trim(T.RALLY_TC_ID), '')) as RALLY_TC_COAL
    INTO TEST_RESULT_ITEM_2_Temp
from TEMP_TEST_RESULT_ITEM T ;


    CREATE INDEX idx_temp_test_result_item_id10 ON TEST_RESULT_ITEM_2_Temp(TEST_ID);
    CREATE INDEX idx_temp_test_result_item_id11 ON TEST_RESULT_ITEM_2_Temp(TEST_GROUP_ID);
    CREATE INDEX idx_temp_test_result_item_id12 ON TEST_RESULT_ITEM_2_Temp(OS_ID);



	DROP TABLE IF EXISTS dbo.TEST_RESULT_ITEM_2;


    SELECT * INTO TEST_RESULT_ITEM_2 FROM TEST_RESULT_ITEM_2_Temp;

    CREATE INDEX idx_temp_test_result_item_id7 ON TEST_RESULT_ITEM_2(TEST_ID);
    CREATE INDEX idx_temp_test_result_item_id8 ON TEST_RESULT_ITEM_2(TEST_GROUP_ID);
    CREATE INDEX idx_temp_test_result_item_id9 ON TEST_RESULT_ITEM_2(OS_ID);



DROP TABLE IF EXISTS dbo.TMP_TEST_LKP;
DROP TABLE IF EXISTS dbo.TEMP_Test_GRP;
DROP TABLE IF EXISTS dbo.TEMP_TEST_RESULT_ITEM;
DROP TABLE IF EXISTS dbo.TEST_RESULT_ITEM_2_Temp;
DROP TABLE IF EXISTS dbo.TEMP_Test_Level_Notes_From_Scenario_Group;
DROP TABLE IF EXISTS dbo.TEMP_Test_Result_Output;


END
GO
```

---

### Option 2: Quick Fix (Minimal Change)

If you prefer a minimal change that only updates the specific lines, use this:

```sql
-- =====================================================
-- Quick Fix: Update only the CASE statement logic
-- Prerequisite: Backup the current stored procedure first
-- =====================================================

-- Step 1: Backup current procedure (recommended)
-- EXEC sp_helptext 'dbo.spExecute_ETL'

-- Step 2: Drop and recreate with fix
-- Note: This requires running the full ALTER PROCEDURE above

-- Alternative: If you only need to update TEST_RESULT_ITEM_2 table
-- (Does NOT update the stored procedure, only fixes current data)

-- Fix existing data in TEST_RESULT_ITEM_2 table:
UPDATE TEST_RESULT_ITEM_2
SET 
    Update_Status_ID = CASE 
        WHEN LEN(Concatenated_Notes) > 0 THEN 1
        WHEN CONSOLIDATE_STATUS IN (1, 2) AND (
            IS_ASSERTION_REPORTED = 1 OR 
            IS_LEAK > 1 OR 
            TOT_NBR_FAILED > 0 OR 
            TOT_NBR_MISMATCHED > 0 OR 
            TOT_NBR = 0
        ) THEN 2
        WHEN RESULT_TYPE_ID IN (0, 1, 53) THEN 0
        ELSE 0
    END,
    Update_Status = CASE 
        WHEN LEN(Concatenated_Notes) > 0 THEN 'Updated'
        WHEN CONSOLIDATE_STATUS IN (1, 2) AND (
            IS_ASSERTION_REPORTED = 1 OR 
            IS_LEAK > 1 OR 
            TOT_NBR_FAILED > 0 OR 
            TOT_NBR_MISMATCHED > 0 OR 
            TOT_NBR = 0
        ) THEN 'Update Required'
        WHEN RESULT_TYPE_ID IN (0, 1, 53) THEN 'Not Needed'
        ELSE 'Not Needed'
    END
WHERE 
    -- Only update records that are affected by the bug
    RESULT_TYPE_ID IN (0, 1, 53)
    AND IS_LEAK > 1
    AND Update_Status_ID = 0;
```

---

## Verification Query

After applying the fix, run this query to verify the change:

```sql
-- Check for tests that have memory leaks but were incorrectly marked as "Not Needed"
SELECT 
    TEST_ID,
    TEST_NAME,
    RESULT_TYPE_ID,
    IS_LEAK,
    Update_Status_ID,
    Update_Status
FROM TEST_RESULT_ITEM_2
WHERE 
    IS_LEAK > 1
    AND RESULT_TYPE_ID IN (0, 1, 53)
ORDER BY IS_LEAK DESC;

-- Expected: After fix, all rows with IS_LEAK > 1 should have:
--   Update_Status_ID = 2
--   Update_Status = 'Update Required'
```

---

## Impact Analysis

### Before Fix
| Tests with `IS_LEAK > 1` AND `RESULT_TYPE_ID IN (0,1,53)` |
|-----------------------------------------------------------|
| Incorrectly marked as `Not Needed` (Update_Status_ID = 0) |

### After Fix
| Tests with `IS_LEAK > 1` AND `RESULT_TYPE_ID IN (0,1,53)` |
|-----------------------------------------------------------|
| Correctly marked as `Update Required` (Update_Status_ID = 2) |

### Affected Tests
This fix will affect tests where:
- `RESULT_TYPE_ID` is 0, 1, or 53 (indicating Pass/Conditional Pass)
- `IS_LEAK > 1` (indicating memory leak detected)
- `CONSOLIDATE_STATUS` is 1 or 2 (In Progress or Closed)

---

## Rollback Plan

If the fix causes issues, revert to the original logic:

```sql
-- Rollback: Restore original CASE condition order
UPDATE TEST_RESULT_ITEM_2
SET 
    Update_Status_ID = CASE 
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
    END,
    Update_Status = CASE 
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
    END;
```

---

## Checklist

- [ ] Review this document
- [ ] Backup current stored procedure
- [ ] Apply the SQL fix (Option 1 for full fix, Option 2 for quick data fix)
- [ ] Run verification query
- [ ] Update `aba_etl.sql` file in the repository
- [ ] Test ETL execution
- [ ] Monitor for any unexpected changes in reports

---

## Related Files

| File | Purpose |
|------|---------|
| `qm_app/services/db_service/docs/aba_etl.sql` | ETL stored procedure source |
| `qm_app/services/db_service/etl_service.py` | Python service that executes ETL |
| `qm_app/services/db_service/docs/ETL_STORED_PROCEDURE_DESIGN.md` | ETL design documentation |
