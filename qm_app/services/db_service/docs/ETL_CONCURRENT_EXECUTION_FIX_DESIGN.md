# ETL Concurrent Execution Fix Design

## Document Information

| Field | Value |
|-------|-------|
| **Author** | Quality Team |
| **Created** | 2026-01-10 |
| **Status** | Draft |
| **Related Files** | `aba_etl.sql`, `etl_service.py` |

---

## 1. Problem Statement

### 1.1 Observed Errors

The ETL stored procedure `dbo.spExecute_ETL` running every 10 minutes via Jenkins cron produces frequent errors:

```
Error Log Summary (2026-01-09):
├── 14:00:13 - Invalid object name 'dbo.TEMP_Test_GRP' (9.84s)
├── 14:05:10 - NULL value eliminated by aggregate (291.64s)
├── 14:10:08 - NULL value eliminated by aggregate (278.59s)
├── 14:15:03 - NULL value eliminated by aggregate (294.03s)
├── 14:22:24 - Cannot find object 'dbo.TEMP_Test_GRP' (71.35s)
├── 14:22:40 - NULL value eliminated by aggregate (142.51s)
├── 14:45:05 - NULL value eliminated by aggregate (302.12s)
└── 14:50:10 - NULL value eliminated by aggregate (296.14s)
```

### 1.2 Error Classification

| SQLSTATE | Error Type | Count | Severity | Root Cause |
|----------|------------|-------|----------|------------|
| `42S02` | Object Not Found | 1 | Critical | Race condition - concurrent execution |
| `42000` | Object Permission | 1 | Critical | Race condition - concurrent execution |
| `01003` | NULL Warning | 6 | Warning | Aggregate functions on nullable columns |

### 1.3 Root Cause Analysis

#### Issue 1: Race Condition on Temporary Tables

The stored procedure uses **global temporary tables** (prefixed with `dbo.`) that are shared across all sessions:

```sql
-- Current implementation creates shared tables
DROP TABLE IF EXISTS dbo.TEMP_Test_GRP;
SELECT ... INTO dbo.TEMP_Test_GRP FROM ...
```

**Timeline of Race Condition:**

```
Time     Process A (started 14:00)              Process B (started 14:10)
─────────────────────────────────────────────────────────────────────────
14:00    Creates dbo.TEMP_Test_GRP              
14:05    Using dbo.TEMP_Test_GRP                
14:10    Still running...                       Drops dbo.TEMP_Test_GRP ❌
14:11    References dbo.TEMP_Test_GRP           Creates new dbo.TEMP_Test_GRP
         → ERROR: Object not found!
```

#### Issue 2: Warning Treated as Error

SQLSTATE `01003` is an informational warning from SQL Server when `NULL` values are excluded from aggregate operations (`SUM`, `COUNT`, `AVG`). The Python ODBC driver raises this as an exception, which the code incorrectly treats as a failure.

---

## 2. Proposed Solutions

### 2.1 Proposal Summary Matrix

| # | Proposal | Layer | Effort | Risk | Effectiveness |
|---|----------|-------|--------|------|---------------|
| 1 | Python Redis Lock | Application | Medium | Low | High |
| 2 | Session-Scoped Temp Tables | Database | High | Medium | Very High |
| 3 | Ignore SQLSTATE 01003 | Application | Low | Low | Medium |
| 4 | SQL Server Application Lock | Database | Medium | Low | High |
| 5 | Extend ETL Interval | Configuration | Low | Low | Low |

### 2.2 Recommended Implementation Order

```
Priority 1 (Immediate): Proposal 3 - Ignore 01003 warning
           └── Eliminates 75% of logged errors with minimal risk

Priority 2 (Short-term): Proposal 1 - Python Redis lock
           └── Prevents concurrent executions at application level

Priority 3 (Long-term):  Proposal 2 or 4 - Database-level fix
           └── Permanent solution at the source
```

---

## 3. Detailed Proposal Designs

### 3.1 Proposal 1: Python Redis Distributed Lock

**Objective:** Prevent concurrent ETL executions across all application instances.

**Design:**

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  Jenkins    │     │  Jenkins    │     │  Manual     │
│  Cron Job   │     │  Cron Job   │     │  Trigger    │
└──────┬──────┘     └──────┬──────┘     └──────┬──────┘
       │                   │                   │
       ▼                   ▼                   ▼
┌──────────────────────────────────────────────────────┐
│                   ETL Service                        │
│  ┌────────────────────────────────────────────────┐  │
│  │  1. Try acquire Redis lock (etl_running)       │  │
│  │  2. If locked → Return "Already running"       │  │
│  │  3. If acquired → Execute stored procedure     │  │
│  │  4. Release lock on completion/error           │  │
│  └────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────┘
                          │
                          ▼
                   ┌─────────────┐
                   │    Redis    │
                   │  Lock Key:  │
                   │ etl_running │
                   └─────────────┘
```

**Lock Parameters:**
- Key: `qm:etl:execution_lock`
- Timeout: 600 seconds (10 minutes, matches cron interval)
- Mode: Non-blocking (fail immediately if locked)

**Pros:**
- Non-invasive to database
- Works across multiple application instances
- Uses existing Redis infrastructure

**Cons:**
- Requires Redis availability
- Lock may not be released on app crash (timeout handles this)

---

### 3.2 Proposal 2: Session-Scoped Temporary Tables (SQL)

**Objective:** Eliminate race condition by using session-isolated temporary tables.

**Design:**

Replace global `dbo.` prefixed tables with local `#` prefixed tables:

| Current (Global) | Proposed (Session-Local) |
|------------------|--------------------------|
| `dbo.TEMP_Test_GRP` | `#TEMP_Test_GRP` |
| `dbo.TMP_TEST_LKP` | `#TMP_TEST_LKP` |
| `dbo.TEMP_TEST_RESULT_ITEM` | `#TEMP_TEST_RESULT_ITEM` |
| `dbo.TEST_RESULT_ITEM_2_Temp` | `#TEST_RESULT_ITEM_2_Temp` |
| `dbo.TEMP_Test_Level_Notes_From_Scenario_Group` | `#TEMP_Test_Level_Notes_From_Scenario_Group` |
| `dbo.TEMP_Test_Result_Output` | `#TEMP_Test_Result_Output` |

**SQL Server Temp Table Scoping:**

```
┌─────────────────────────────────────────────────────────────┐
│                      SQL Server                             │
│  ┌───────────────────┐    ┌───────────────────┐            │
│  │    Session A      │    │    Session B      │            │
│  │  #TEMP_Test_GRP   │    │  #TEMP_Test_GRP   │            │
│  │  (isolated)       │    │  (isolated)       │            │
│  └───────────────────┘    └───────────────────┘            │
│                                                             │
│  vs. Current (Shared):                                      │
│  ┌─────────────────────────────────────────────┐           │
│  │           dbo.TEMP_Test_GRP                 │           │
│  │     (shared across ALL sessions)            │           │
│  └─────────────────────────────────────────────┘           │
└─────────────────────────────────────────────────────────────┘
```

**Pros:**
- Complete isolation between concurrent executions
- No external dependencies (Redis, etc.)
- Temp tables auto-cleanup on session end

**Cons:**
- Requires stored procedure modification
- Needs DBA review and approval
- Testing required in non-production first

---

### 3.3 Proposal 3: Ignore SQLSTATE 01003 Warning

**Objective:** Stop treating benign SQL warnings as execution failures.

**Design:**

```
┌────────────────────────────────────────────────────────┐
│                  Error Handling Flow                   │
│                                                        │
│  pyodbc.Error caught                                   │
│         │                                              │
│         ▼                                              │
│  ┌─────────────────────┐                               │
│  │ Extract SQLSTATE    │                               │
│  │ from exception      │                               │
│  └──────────┬──────────┘                               │
│             │                                          │
│             ▼                                          │
│  ┌─────────────────────────────────────┐               │
│  │ SQLSTATE in IGNORABLE_WARNINGS?     │               │
│  │ ['01003', '01004', ...]             │               │
│  └──────────┬─────────────┬────────────┘               │
│             │             │                            │
│         YES │             │ NO                         │
│             ▼             ▼                            │
│  ┌──────────────┐  ┌──────────────┐                    │
│  │ Log WARNING  │  │ Log ERROR    │                    │
│  │ Return       │  │ Return       │                    │
│  │ success=True │  │ success=False│                    │
│  └──────────────┘  └──────────────┘                    │
└────────────────────────────────────────────────────────┘
```

**Ignorable SQLSTATE Codes:**

| SQLSTATE | Message | Action |
|----------|---------|--------|
| `01003` | NULL value eliminated by aggregate | Log as warning, continue |
| `01004` | String data truncated | Log as warning, continue |

**Pros:**
- Minimal code change
- Immediate impact (75% error reduction)
- No database changes required

**Cons:**
- Doesn't address the race condition issue
- May mask legitimate warnings in future

---

### 3.4 Proposal 4: SQL Server Application Lock

**Objective:** Implement mutual exclusion at the database level using SQL Server's built-in locking mechanism.

**Design:**

```
┌────────────────────────────────────────────────────────┐
│              spExecute_ETL with App Lock               │
│                                                        │
│  BEGIN PROCEDURE                                       │
│         │                                              │
│         ▼                                              │
│  ┌─────────────────────────────────────┐               │
│  │  EXEC sp_getapplock                 │               │
│  │    @Resource = 'ETL_Execute_Lock'   │               │
│  │    @LockMode = 'Exclusive'          │               │
│  │    @LockTimeout = 0                 │               │
│  └──────────┬─────────────┬────────────┘               │
│             │             │                            │
│    Success  │             │ Failed (lock held)         │
│             ▼             ▼                            │
│  ┌──────────────┐  ┌──────────────────────┐            │
│  │ Execute ETL  │  │ RAISERROR            │            │
│  │ logic...     │  │ 'ETL already running'│            │
│  └──────┬───────┘  │ RETURN               │            │
│         │          └──────────────────────┘            │
│         ▼                                              │
│  ┌─────────────────────────────────────┐               │
│  │  EXEC sp_releaseapplock             │               │
│  │    @Resource = 'ETL_Execute_Lock'   │               │
│  └─────────────────────────────────────┘               │
│                                                        │
│  END PROCEDURE                                         │
└────────────────────────────────────────────────────────┘
```

**Lock Return Values:**

| Value | Meaning | Action |
|-------|---------|--------|
| 0 | Lock granted synchronously | Proceed |
| 1 | Lock granted after wait | Proceed |
| -1 | Lock request timed out | Exit with message |
| -2 | Lock request canceled | Exit with message |
| -3 | Lock request deadlock victim | Exit with message |

**Pros:**
- Database-level enforcement
- Works regardless of calling application
- No external dependencies

**Cons:**
- Requires stored procedure modification
- Lock scope is transaction/session based

---

### 3.5 Proposal 5: Extend ETL Interval

**Objective:** Reduce probability of concurrent execution by increasing the interval.

**Current State:**
- ETL Interval: 10 minutes
- Average Execution Time: ~5 minutes
- Maximum Observed: ~5 minutes (302 seconds)

**Proposed:**
- ETL Interval: 15 minutes
- Buffer: 10 minutes safety margin

**Pros:**
- Zero code changes
- Immediate implementation

**Cons:**
- Does not fix root cause
- Data freshness reduced
- Still vulnerable to slow executions

---

## 4. SQL Implementation for Database-Side Fixes

### 4.1 Modified Stored Procedure with Application Lock and Session Temp Tables

```sql
-- =============================================================================
-- Stored Procedure: spExecute_ETL (Modified)
-- Description: ETL procedure with concurrent execution protection
-- Changes:
--   1. Added sp_getapplock for mutual exclusion
--   2. Converted dbo.* tables to session-scoped #* temp tables
--   3. Added TRY-CATCH for proper lock release
-- =============================================================================

ALTER PROCEDURE spExecute_ETL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    
    -- =========================================================================
    -- Variable declarations (must be outside TRY block for scope visibility)
    -- =========================================================================
    DECLARE @LockResult INT;
    DECLARE @LockResource NVARCHAR(255);
    DECLARE @ErrorMsg NVARCHAR(500);
    DECLARE @ErrorMessage NVARCHAR(4000);
    DECLARE @ErrorSeverity INT;
    DECLARE @ErrorState INT;
    
    -- Initialize variables (separate from DECLARE for SQL Server 2005/2008 compatibility)
    SET @LockResult = -999;
    SET @LockResource = 'ETL_Execute_Lock';
    
    -- =========================================================================
    -- SECTION 1: Acquire Application Lock
    -- =========================================================================
    BEGIN TRY
        -- Try to acquire exclusive lock with no wait (timeout = 0)
        EXEC @LockResult = sp_getapplock 
            @Resource = @LockResource,
            @LockMode = 'Exclusive',
            @LockOwner = 'Session',
            @LockTimeout = 0;
        
        -- Check if lock was acquired
        IF @LockResult < 0
        BEGIN
            SET @ErrorMsg = CASE @LockResult
                WHEN -1 THEN 'ETL procedure is already running (lock timeout)'
                WHEN -2 THEN 'ETL lock request was canceled'
                WHEN -3 THEN 'ETL lock request was chosen as deadlock victim'
                ELSE 'Failed to acquire ETL lock (code: ' + CAST(@LockResult AS VARCHAR) + ')'
            END;
            
            RAISERROR(@ErrorMsg, 16, 1);
            RETURN;
        END
        
        -- Log lock acquisition
        PRINT 'ETL Lock acquired successfully at ' + CONVERT(VARCHAR, GETDATE(), 121);
        
        -- =====================================================================
        -- SECTION 2: ETL Processing (using session-scoped temp tables)
        -- =====================================================================
        
        -- Clean up any existing session temp tables (safety)
        IF OBJECT_ID('tempdb..#TMP_TEST_LKP') IS NOT NULL DROP TABLE #TMP_TEST_LKP;
        IF OBJECT_ID('tempdb..#TEMP_Test_GRP') IS NOT NULL DROP TABLE #TEMP_Test_GRP;
        IF OBJECT_ID('tempdb..#TEMP_TEST_RESULT_ITEM') IS NOT NULL DROP TABLE #TEMP_TEST_RESULT_ITEM;
        IF OBJECT_ID('tempdb..#TEST_RESULT_ITEM_2_Temp') IS NOT NULL DROP TABLE #TEST_RESULT_ITEM_2_Temp;
        IF OBJECT_ID('tempdb..#TEMP_Test_Level_Notes_From_Scenario_Group') IS NOT NULL DROP TABLE #TEMP_Test_Level_Notes_From_Scenario_Group;
        IF OBJECT_ID('tempdb..#TEMP_Test_Result_Output') IS NOT NULL DROP TABLE #TEMP_Test_Result_Output;
        
        -- -----------------------------------------------------------------
        -- Step 1: Create Test Group lookup
        -- -----------------------------------------------------------------
        SELECT DISTINCT
            T.TEST_GROUP_ID,
            T.LEVEL_ID,
            T.CONSOLIDATE_STATUS,
            CASE 
                WHEN T.CONSOLIDATE_STATUS = 0 THEN 'No Consolidation'
                WHEN T.CONSOLIDATE_STATUS = 1 THEN 'In Progress'
                WHEN T.CONSOLIDATE_STATUS = 2 THEN 'Closed'
                ELSE 'Other'
            END AS CONSOLIDATE_STATUS_NM,
            T.DEADLINE,
            LEVEL_NAME,
            IS_SYNCED,
            DEPENDS_ON,
            IS_EXECUTIVE_LEVEL
        INTO #TEMP_Test_GRP
        FROM RESULT_TEST_GROUP T
        JOIN LU_LEVEL L ON T.LEVEL_ID = L.LEVEL_ID;
        
        CREATE INDEX idx_temp_test_grp_test_group_id ON #TEMP_Test_GRP(TEST_GROUP_ID);
        
        PRINT 'Step 1 completed: #TEMP_Test_GRP created';
        
        -- -----------------------------------------------------------------
        -- Step 2: Create Build Execution summary
        -- -----------------------------------------------------------------
        SELECT 
            L2.BRANCH,
            L2.BRANCH_ID,
            L2.RALLY_PRODUCTION_RELEASE,
            L2.IS_ACTIVE,
            L2.RELEASE_TYPE,
            L1.BUILD_NUMBER,
            L1.BUILD_NUMBER AS I,
            L1.BUILD_NUMBER AS C,
            L3.LEVEL_ID,
            L3.LEVEL_NAME,
            L3.IS_SYNCED,
            L3.DEPENDS_ON,
            L3.IS_EXECUTIVE_LEVEL,
            L3.CONSOLIDATE_STATUS,
            L3.CONSOLIDATE_STATUS_NM,
            L3.TEST_GROUP_ID,
            L3.DEADLINE,
            L4.OS,
            L4.URL,
            L4.EXECUTION_OS_ID,
            L4.RALLY_OS_NAME,
            COUNT(DISTINCT TEST_ID) AS Planned_Tests,
            COUNT(DISTINCT CASE WHEN RESULT_TYPE_ID <> 0 AND SCENARIO_GROUPNAME = 'ALL' THEN TEST_ID ELSE NULL END) AS Completed_Tests,
            ISNULL(SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_PASSED ELSE 0 END), 0) AS TOT_NBR_PASSED,
            ISNULL(SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_FAILED ELSE 0 END), 0) AS TOT_NBR_FAILED,
            ISNULL(SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_MISMATCHED ELSE 0 END), 0) AS TOT_NBR_MISMATCHED,
            ISNULL(SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_PASSED ELSE 0 END), 0) +
            ISNULL(SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_FAILED ELSE 0 END), 0) +
            ISNULL(SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_MISMATCHED ELSE 0 END), 0) AS TOT_NBR,
            '<a href="https://aqueduct.microstrategy.com/MicroStrategyLibrary/app/0730F68F4B8B4B52AA23F0AAB46F3CA8/4421CC1A7F4EB038E00382A45C2C964F/K53--K46?dossier.filters=%5B%7B%22name%22%3A%20%22Build%20Number%22%2C%22selections%22%3A%20%5B%7B%22name%22%3A%20%22' 
            + CAST(BUILD_NUMBER AS NVARCHAR) 
            + '%22%7D%5D%7D%2C%7B%22name%22%3A%20%22OS%22%2C%22selections%22%3A%20%5B%7B%22name%22%3A%20%22'
            + OS 
            + '%22%7D%5D%7D%5D" target="_self"> Consolidation Link</a>' AS Build_Consolidation_Link
        INTO dbo.TABA_EXE_BUILD_NEW
        FROM TEST_RESULT_ITEM_AND_NOTE T
        JOIN LU_BUILD L1 ON T.BUILD_NBR_ID = L1.BUILD_NBR_ID
        JOIN LU_BRANCH L2 ON L1.BRANCH_ID = L2.BRANCH_ID
        JOIN #TEMP_Test_GRP L3 ON T.TEST_GROUP_ID = L3.TEST_GROUP_ID
        JOIN LU_OS L4 ON T.OS_ID = L4.OS_ID
        GROUP BY
            L2.BRANCH, L2.BRANCH_ID, L2.RALLY_PRODUCTION_RELEASE, L2.IS_ACTIVE, L2.RELEASE_TYPE,
            L1.BUILD_NUMBER, L3.LEVEL_ID, L3.LEVEL_NAME, L3.IS_SYNCED, L3.DEPENDS_ON,
            L3.IS_EXECUTIVE_LEVEL, L3.CONSOLIDATE_STATUS, L3.CONSOLIDATE_STATUS_NM,
            L3.TEST_GROUP_ID, L3.DEADLINE, L4.OS, L4.URL, L4.EXECUTION_OS_ID, L4.RALLY_OS_NAME;
        
        -- Atomic swap for TABA_EXE_BUILD
        IF OBJECT_ID('dbo.TABA_EXE_BUILD_OLD') IS NOT NULL DROP TABLE dbo.TABA_EXE_BUILD_OLD;
        IF OBJECT_ID('dbo.TABA_EXE_BUILD') IS NOT NULL EXEC sp_rename 'dbo.TABA_EXE_BUILD', 'TABA_EXE_BUILD_OLD';
        EXEC sp_rename 'dbo.TABA_EXE_BUILD_NEW', 'TABA_EXE_BUILD';
        IF OBJECT_ID('dbo.TABA_EXE_BUILD_OLD') IS NOT NULL DROP TABLE dbo.TABA_EXE_BUILD_OLD;
        
        PRINT 'Step 2 completed: TABA_EXE_BUILD refreshed';
        
        -- -----------------------------------------------------------------
        -- Step 3: Create Test lookup
        -- -----------------------------------------------------------------
        SELECT
            T.TEST_ID, T.TEST_NAME, T.POC_LOGIN, T.PATH, T.RALLY_TC_ID,
            T.RALLY_TC_OBJECT_ID, T.RALLY_TC_ID_REG, T.RALLY_TC_OBJECT_ID_REG,
            T.INACTIVE, T.BUILD_TYPE_ID, T.TEST_TYPE_ID, T.LAST_MOD_BY, T.LAST_MOD_TIME,
            L.USER_ID, L.FULLNAME, L.ROLE_TYPE_ID, L.RALLY_USER_OBJECT_ID, L.Email,
            L2.TEAM_ID, L2.TEAM_NAME, L2.TRANSVERSAL, L2.PARENT_TEAM_ID,
            L2.SCRUM_MASTER, L2.TIMEZONE
        INTO #TMP_TEST_LKP
        FROM LU_TEST T
        LEFT JOIN LU_USER L ON T.POC_LOGIN = L.LOGIN
        LEFT JOIN LU_TEAM L2 ON L.TEAM_ID = L2.TEAM_ID;
        
        CREATE INDEX idx_tmp_test_lkp_id ON #TMP_TEST_LKP(TEST_ID);
        
        PRINT 'Step 3 completed: #TMP_TEST_LKP created';
        
        -- -----------------------------------------------------------------
        -- Step 4: Recreate Test Group (needed for next joins)
        -- -----------------------------------------------------------------
        IF OBJECT_ID('tempdb..#TEMP_Test_GRP') IS NOT NULL DROP TABLE #TEMP_Test_GRP;
        
        SELECT DISTINCT
            T.TEST_GROUP_ID, T.LEVEL_ID, T.CONSOLIDATE_STATUS,
            CASE 
                WHEN T.CONSOLIDATE_STATUS = 0 THEN 'No Consolidation'
                WHEN T.CONSOLIDATE_STATUS = 1 THEN 'In Progress'
                WHEN T.CONSOLIDATE_STATUS = 2 THEN 'Closed'
                ELSE 'Other'
            END AS CONSOLIDATE_STATUS_NM,
            T.DEADLINE, LEVEL_NAME, IS_SYNCED, DEPENDS_ON, IS_EXECUTIVE_LEVEL
        INTO #TEMP_Test_GRP
        FROM RESULT_TEST_GROUP T
        JOIN LU_LEVEL L ON T.LEVEL_ID = L.LEVEL_ID;
        
        CREATE INDEX idx_temp_test_grp_test_group_id2 ON #TEMP_Test_GRP(TEST_GROUP_ID);
        
        PRINT 'Step 4 completed: #TEMP_Test_GRP recreated';
        
        -- -----------------------------------------------------------------
        -- Step 5: Copy reference tables to session temp tables
        -- -----------------------------------------------------------------
        SELECT * INTO #TEMP_Test_Level_Notes_From_Scenario_Group 
        FROM Test_Level_Notes_From_Scenario_Group;
        
        CREATE INDEX idx_tlnfsg_test_id ON #TEMP_Test_Level_Notes_From_Scenario_Group(TEST_ID);
        CREATE INDEX idx_tlnfsg_test_group_id ON #TEMP_Test_Level_Notes_From_Scenario_Group(TEST_GROUP_ID);
        CREATE INDEX idx_tlnfsg_os_id ON #TEMP_Test_Level_Notes_From_Scenario_Group(OS_ID);
        
        SELECT * INTO #TEMP_Test_Result_Output FROM Test_Result_Output;
        
        CREATE INDEX idx_tro_test_id ON #TEMP_Test_Result_Output(TEST_ID);
        CREATE INDEX idx_tro_test_group_id ON #TEMP_Test_Result_Output(TEST_GROUP_ID);
        
        PRINT 'Step 5 completed: Reference temp tables created';
        
        -- -----------------------------------------------------------------
        -- Step 6: Create main result item temp table
        -- -----------------------------------------------------------------
        SELECT
            T.TEST_ID, T.TEST_RESULT_ID, T.TEST_GROUP_ID,
            L5.TEAM_ID, L5.TEAM_NAME, L5.FULLNAME, L5.Email,
            L5.TRANSVERSAL, L5.SCRUM_MASTER, L5.TIMEZONE, L5.TEST_NAME,
            L2.BRANCH, L2.BRANCH_ID, L2.IS_ACTIVE, L1.BUILD_NUMBER,
            L3.LEVEL_ID, L3.LEVEL_NAME, L3.CONSOLIDATE_STATUS, L3.CONSOLIDATE_STATUS_NM,
            L4.OS, L6.URL, L6.Result_link,
            T.START_TIME, T.END_TIME,
            CAST(T.DURATION AS DECIMAL(18, 2)) / (24*60*60) AS DURATION,
            L7.RESULT_TYPE_ID, L7.RESULT_TYPE,
            L8.Concatenated_Notes,
            T.IS_GAS_CRASH_REPORTED, T.IS_GTS_ISSUE_REPORTED,
            T.IS_LEAK, T.IS_ASSERTION_REPORTED,
            T.SCENARIO_GROUPNAME, T.RESULT_LOCATION,
            ISNULL(SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_PASSED ELSE 0 END), 0) AS TOT_NBR_PASSED,
            ISNULL(SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_FAILED ELSE 0 END), 0) AS TOT_NBR_FAILED,
            ISNULL(SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_MISMATCHED ELSE 0 END), 0) AS TOT_NBR_MISMATCHED,
            ISNULL(SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_PASSED ELSE 0 END), 0) +
            ISNULL(SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_FAILED ELSE 0 END), 0) +
            ISNULL(SUM(CASE WHEN SCENARIO_GROUPNAME = 'ALL' THEN NBR_MISMATCHED ELSE 0 END), 0) AS TOT_NBR,
            T.RALLY_TEST_SET_OBJECT_ID, T.NOTE_MOD_TIME, T.OS_ID,
            L5.RALLY_TC_ID, L5.RALLY_TC_ID_REG, T.Note
        INTO #TEMP_TEST_RESULT_ITEM
        FROM TEST_RESULT_ITEM_AND_NOTE T
        JOIN LU_BUILD L1 ON T.BUILD_NBR_ID = L1.BUILD_NBR_ID
        JOIN LU_BRANCH L2 ON L1.BRANCH_ID = L2.BRANCH_ID
        LEFT JOIN #TEMP_Test_GRP L3 ON T.TEST_GROUP_ID = L3.TEST_GROUP_ID
        JOIN LU_OS L4 ON T.OS_ID = L4.OS_ID
        LEFT JOIN #TMP_TEST_LKP L5 ON T.TEST_ID = L5.TEST_ID
        LEFT JOIN #TEMP_Test_Result_Output L6 ON T.TEST_ID = L6.TEST_ID AND T.TEST_RESULT_ID = L6.TEST_RESULT_ID
        LEFT JOIN LU_RESULT_TYPE L7 ON T.RESULT_TYPE_ID = L7.RESULT_TYPE_ID
        LEFT JOIN #TEMP_Test_Level_Notes_From_Scenario_Group L8 
            ON T.TEST_ID = L8.TEST_ID AND T.TEST_GROUP_ID = L8.TEST_GROUP_ID AND T.OS_ID = L8.OS_ID
        GROUP BY
            T.TEST_ID, T.TEST_RESULT_ID, T.TEST_GROUP_ID,
            L5.TEAM_ID, L5.TEAM_NAME, L5.FULLNAME, L5.Email,
            L5.TRANSVERSAL, L5.SCRUM_MASTER, L5.TIMEZONE, L5.TEST_NAME,
            L2.BRANCH, L2.BRANCH_ID, L2.IS_ACTIVE, L1.BUILD_NUMBER,
            L3.LEVEL_ID, L3.LEVEL_NAME, L3.CONSOLIDATE_STATUS, L3.CONSOLIDATE_STATUS_NM,
            L4.OS, L6.URL, L6.Result_link,
            T.START_TIME, T.END_TIME, T.DURATION,
            L7.RESULT_TYPE_ID, L7.RESULT_TYPE, L8.Concatenated_Notes,
            T.IS_GAS_CRASH_REPORTED, T.IS_GTS_ISSUE_REPORTED,
            T.IS_LEAK, T.IS_ASSERTION_REPORTED,
            T.SCENARIO_GROUPNAME, T.RESULT_LOCATION,
            T.RALLY_TEST_SET_OBJECT_ID, T.NOTE_MOD_TIME, T.OS_ID,
            L5.RALLY_TC_ID, L5.RALLY_TC_ID_REG, T.Note;
        
        CREATE INDEX idx_tri_test_id ON #TEMP_TEST_RESULT_ITEM(TEST_ID);
        CREATE INDEX idx_tri_test_group_id ON #TEMP_TEST_RESULT_ITEM(TEST_GROUP_ID);
        CREATE INDEX idx_tri_os_id ON #TEMP_TEST_RESULT_ITEM(OS_ID);
        
        PRINT 'Step 6 completed: #TEMP_TEST_RESULT_ITEM created';
        
        -- -----------------------------------------------------------------
        -- Step 7: Create final result table with derived columns
        -- -----------------------------------------------------------------
        SELECT T.*,
            CASE 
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
            END AS Update_Status_ID,
            CASE 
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
            END AS Update_Status,
            CASE 
                WHEN CHARINDEX('DE', Concatenated_Notes) > 0 THEN 
                    SUBSTRING(Concatenated_Notes, CHARINDEX('DE', Concatenated_Notes), 
                        CASE 
                            WHEN CHARINDEX(',', Concatenated_Notes, CHARINDEX('DE', Concatenated_Notes)) > 0 
                            THEN CHARINDEX(',', Concatenated_Notes, CHARINDEX('DE', Concatenated_Notes)) - CHARINDEX('DE', Concatenated_Notes)
                            ELSE LEN(Concatenated_Notes)
                        END)
                ELSE NULL 
            END AS Defect_NBR,
            CASE 
                WHEN CHARINDEX('US', Concatenated_Notes) > 0 THEN 
                    SUBSTRING(Concatenated_Notes, CHARINDEX('US', Concatenated_Notes), 
                        CASE 
                            WHEN CHARINDEX(',', Concatenated_Notes, CHARINDEX('US', Concatenated_Notes)) > 0 
                            THEN CHARINDEX(',', Concatenated_Notes, CHARINDEX('US', Concatenated_Notes)) - CHARINDEX('US', Concatenated_Notes)
                            ELSE LEN(Concatenated_Notes)
                        END)
                ELSE NULL 
            END AS USR_STRY_NBR,
            '<a href="https://aqueduct.microstrategy.com/MicroStrategyLibrary/app/0730F68F4B8B4B52AA23F0AAB46F3CA8/4421CC1A7F4EB038E00382A45C2C964F/K84F900ADB748844E2C3E53928A557254--KA261AA92DC4A38FC96B8388A8B282FEA?dossier.filters=%5B%7B%22name%22%3A%20%22Test%20Name%22%2C%22selections%22%3A%20%5B%7B%22name%22%3A%20%22' 
            + REPLACE(TEST_NAME, ' ', '%20') + '%22%7D%5D%7D%5D" target="_self"> Test History</a>' AS Test_history_Link,
            GETDATE() AS Data_Refresh_ts,
            COALESCE(NULLIF(LTRIM(RTRIM(T.RALLY_TC_ID_REG)), ''), NULLIF(LTRIM(RTRIM(T.RALLY_TC_ID)), '')) AS RALLY_TC_COAL
        INTO #TEST_RESULT_ITEM_2_Temp
        FROM #TEMP_TEST_RESULT_ITEM T;
        
        CREATE INDEX idx_tri2t_test_id ON #TEST_RESULT_ITEM_2_Temp(TEST_ID);
        CREATE INDEX idx_tri2t_test_group_id ON #TEST_RESULT_ITEM_2_Temp(TEST_GROUP_ID);
        CREATE INDEX idx_tri2t_os_id ON #TEST_RESULT_ITEM_2_Temp(OS_ID);
        
        PRINT 'Step 7 completed: #TEST_RESULT_ITEM_2_Temp created';
        
        -- -----------------------------------------------------------------
        -- Step 8: Atomic swap of final table
        -- -----------------------------------------------------------------
        IF OBJECT_ID('dbo.TEST_RESULT_ITEM_2_OLD') IS NOT NULL DROP TABLE dbo.TEST_RESULT_ITEM_2_OLD;
        IF OBJECT_ID('dbo.TEST_RESULT_ITEM_2') IS NOT NULL EXEC sp_rename 'dbo.TEST_RESULT_ITEM_2', 'TEST_RESULT_ITEM_2_OLD';
        
        SELECT * INTO dbo.TEST_RESULT_ITEM_2 FROM #TEST_RESULT_ITEM_2_Temp;
        
        CREATE INDEX idx_tri2_test_id ON dbo.TEST_RESULT_ITEM_2(TEST_ID);
        CREATE INDEX idx_tri2_test_group_id ON dbo.TEST_RESULT_ITEM_2(TEST_GROUP_ID);
        CREATE INDEX idx_tri2_os_id ON dbo.TEST_RESULT_ITEM_2(OS_ID);
        
        IF OBJECT_ID('dbo.TEST_RESULT_ITEM_2_OLD') IS NOT NULL DROP TABLE dbo.TEST_RESULT_ITEM_2_OLD;
        
        PRINT 'Step 8 completed: TEST_RESULT_ITEM_2 refreshed';
        
        -- -----------------------------------------------------------------
        -- Cleanup session temp tables (automatic on session end, but explicit is cleaner)
        -- -----------------------------------------------------------------
        IF OBJECT_ID('tempdb..#TMP_TEST_LKP') IS NOT NULL DROP TABLE #TMP_TEST_LKP;
        IF OBJECT_ID('tempdb..#TEMP_Test_GRP') IS NOT NULL DROP TABLE #TEMP_Test_GRP;
        IF OBJECT_ID('tempdb..#TEMP_TEST_RESULT_ITEM') IS NOT NULL DROP TABLE #TEMP_TEST_RESULT_ITEM;
        IF OBJECT_ID('tempdb..#TEST_RESULT_ITEM_2_Temp') IS NOT NULL DROP TABLE #TEST_RESULT_ITEM_2_Temp;
        IF OBJECT_ID('tempdb..#TEMP_Test_Level_Notes_From_Scenario_Group') IS NOT NULL DROP TABLE #TEMP_Test_Level_Notes_From_Scenario_Group;
        IF OBJECT_ID('tempdb..#TEMP_Test_Result_Output') IS NOT NULL DROP TABLE #TEMP_Test_Result_Output;
        
        PRINT 'ETL completed successfully at ' + CONVERT(VARCHAR, GETDATE(), 121);
        
    END TRY
    BEGIN CATCH
        -- Capture error details
        SET @ErrorMessage = ERROR_MESSAGE();
        SET @ErrorSeverity = ERROR_SEVERITY();
        SET @ErrorState = ERROR_STATE();
        
        PRINT 'ETL Error: ' + @ErrorMessage;
        
        -- Re-raise the error
        RAISERROR(@ErrorMessage, @ErrorSeverity, @ErrorState);
    END CATCH
    
    -- =========================================================================
    -- SECTION 3: Release Application Lock (always executes)
    -- =========================================================================
    IF @LockResult >= 0
    BEGIN
        EXEC sp_releaseapplock @Resource = @LockResource, @LockOwner = 'Session';
        PRINT 'ETL Lock released at ' + CONVERT(VARCHAR, GETDATE(), 121);
    END
    
END
GO
```

---

## 5. Python-Side Changes (Design Only)

### 5.1 Error Classification Logic

```python
# Conceptual design - not actual implementation

IGNORABLE_SQL_WARNINGS = {
    '01003': 'NULL value eliminated by aggregate or other SET operation',
    '01004': 'String data right truncation',
}

CONCURRENT_EXECUTION_ERRORS = {
    '42S02': 'Invalid object name',      # Table doesn't exist
    '42000': 'Object permission error',  # May indicate race condition
}

def classify_sql_error(sqlstate: str, message: str) -> ErrorType:
    """
    Classify SQL errors into actionable categories.
    
    Returns:
        - IGNORABLE_WARNING: Log as warning, treat as success
        - CONCURRENT_EXECUTION: Log, suggest retry with lock
        - REAL_ERROR: Log as error, treat as failure
    """
    if sqlstate in IGNORABLE_SQL_WARNINGS:
        return ErrorType.IGNORABLE_WARNING
    
    if sqlstate in CONCURRENT_EXECUTION_ERRORS:
        if 'TEMP_' in message or 'TMP_' in message:
            return ErrorType.CONCURRENT_EXECUTION
    
    return ErrorType.REAL_ERROR
```

### 5.2 Redis Lock Design

```python
# Conceptual design - not actual implementation

class EtlExecutionLock:
    """
    Distributed lock for ETL execution using Redis.
    
    Usage:
        lock = EtlExecutionLock()
        if lock.acquire():
            try:
                execute_etl()
            finally:
                lock.release()
        else:
            log.info("ETL already running, skipping")
    """
    
    LOCK_KEY = "qm:etl:execution_lock"
    LOCK_TIMEOUT = 600  # 10 minutes
    
    def acquire(self) -> bool:
        """
        Try to acquire the lock.
        Returns True if lock acquired, False if already held.
        """
        pass
    
    def release(self) -> None:
        """Release the lock."""
        pass
    
    def is_locked(self) -> bool:
        """Check if lock is currently held."""
        pass
    
    def get_lock_info(self) -> dict:
        """Get information about current lock holder."""
        pass
```

---

## 6. Testing Plan

### 6.1 Unit Tests

| Test Case | Description | Expected Result |
|-----------|-------------|-----------------|
| TC-01 | Execute ETL with no concurrent process | Success |
| TC-02 | Execute ETL when another is running (with lock) | Graceful skip with message |
| TC-03 | Execute ETL with SQLSTATE 01003 warning | Success (warning logged) |
| TC-04 | Session temp table isolation | No interference between sessions |
| TC-05 | Lock auto-release on timeout | Lock available after timeout |

### 6.2 Integration Tests

| Test Case | Description | Expected Result |
|-----------|-------------|-----------------|
| IT-01 | Concurrent ETL via Jenkins and manual trigger | One executes, one skips |
| IT-02 | ETL crash recovery | Lock released after timeout |
| IT-03 | Full ETL execution with new stored procedure | All tables refreshed correctly |

### 6.3 Load Tests

| Test Case | Description | Expected Result |
|-----------|-------------|-----------------|
| LT-01 | 10 concurrent ETL requests | 1 executes, 9 skip gracefully |
| LT-02 | ETL execution time under load | < 5 minutes |

---

## 7. Rollback Plan

### 7.1 SQL Rollback

```sql
-- Restore original stored procedure from backup
EXEC sp_rename 'dbo.spExecute_ETL', 'spExecute_ETL_NEW';
EXEC sp_rename 'dbo.spExecute_ETL_BACKUP', 'spExecute_ETL';
```

### 7.2 Python Rollback

- Revert `etl_service.py` to previous version
- Remove Redis lock code if deployed
- Restore original error handling

---

## 8. Monitoring & Alerts

### 8.1 New Metrics to Track

| Metric | Description | Alert Threshold |
|--------|-------------|-----------------|
| `etl.execution.skipped` | Count of skipped executions due to lock | > 3 per hour |
| `etl.execution.duration` | ETL execution time | > 400 seconds |
| `etl.lock.timeout` | Lock timeout events | Any occurrence |
| `etl.warning.01003` | NULL aggregate warnings | Informational only |

### 8.2 Dashboard Updates

Add to existing ETL monitoring dashboard:
- Lock status indicator (locked/unlocked)
- Current lock holder (if applicable)
- Historical skip rate chart

---

## 9. Appendix

### A. SQLSTATE Reference

| SQLSTATE | Class | Description |
|----------|-------|-------------|
| 01xxx | Warning | Informational warnings, non-fatal |
| 42S02 | Syntax Error | Table or view not found |
| 42000 | Syntax Error | General syntax or permission error |

### B. SQL Server Lock Modes

| Mode | Description |
|------|-------------|
| Shared (S) | Read operations |
| Update (U) | Prevents deadlocks in read-then-write scenarios |
| Exclusive (X) | Write operations, blocks all other access |
| Intent (IS/IX/SIX) | Hierarchy locks |

### C. References

- [SQL Server sp_getapplock Documentation](https://docs.microsoft.com/en-us/sql/relational-databases/system-stored-procedures/sp-getapplock-transact-sql)
- [Django Cache Framework](https://docs.djangoproject.com/en/5.1/topics/cache/)
- [pyodbc Error Handling](https://github.com/mkleehammer/pyodbc/wiki/Exceptions)
