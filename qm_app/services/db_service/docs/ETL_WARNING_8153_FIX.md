# ETL Warning 8153 Fix Design

## Problem Statement

The ETL stored procedure `spExecute_ETL` fails with the following warning after ~184 seconds:

```
('01003', '[01003] [Microsoft][ODBC Driver 17 for SQL Server][SQL Server]Warning: 
Null value is eliminated by an aggregate or other SET operation. (8153) (SQLExecDirectW)')
```

### Impact

When this warning is raised as an exception by the Python ODBC driver:
- The procedure execution terminates prematurely
- `TEST_RESULT_ITEM_2` table is **NOT updated** because the final `SELECT * INTO TEST_RESULT_ITEM_2` statement is never reached
- Downstream reports and dashboards display stale data

---

## Root Cause Analysis

### What is Warning 8153?

SQL Server warning 8153 is an **informational message** (not an error) that occurs when:
- Aggregate functions (`SUM`, `COUNT`, `AVG`, `MIN`, `MAX`) encounter NULL values
- The NULL values are automatically ignored/eliminated during aggregation

### Where Does This Occur in spExecute_ETL?

| Line Range | Operation | Columns with Potential NULLs |
|------------|-----------|------------------------------|
| 52-59 | `TABA_EXE_BUILD` aggregation | `NBR_PASSED`, `NBR_FAILED`, `NBR_MISMATCHED` |
| 219-225 | `TEMP_TEST_RESULT_ITEM` aggregation | Same columns from `TEST_RESULT_ITEM_AND_NOTE` |

Example problematic code:
```sql
SUM(CASE WHEN SCENARIO_GROUPNAME='ALL' THEN NBR_PASSED ELSE 0 END) as TOT_NBR_PASSED
```

If `NBR_PASSED` is NULL, the CASE expression returns NULL (not 0), and SUM ignores it.

### Why Does Python Raise an Exception?

The pyodbc driver by default treats SQL Server warnings (SQLSTATE 01xxx) as exceptions. While this is technically just a warning, the driver's behavior causes the procedure to abort.

---

## Solution Options

### Option 1: Suppress Warning at Procedure Level (Recommended)

Add `SET ANSI_WARNINGS OFF` at the beginning of the stored procedure.

**Pros:**
- Single line change
- No impact on existing logic
- Addresses all aggregate warnings in the procedure

**Cons:**
- May hide legitimate warnings (though rarely an issue for ETL procedures)

**Implementation:**
```sql
ALTER PROCEDURE spExecute_ETL
AS
BEGIN
SET NOCOUNT ON;
SET ANSI_WARNINGS OFF;  -- Suppress warning 8153

-- Rest of procedure unchanged...
```

---

### Option 2: Handle NULLs Explicitly with COALESCE

Wrap nullable columns in `COALESCE()` to prevent NULL propagation.

**Pros:**
- More explicit handling
- No warning suppression needed

**Cons:**
- Requires multiple code changes
- Must be applied consistently across all aggregations

**Implementation:**
```sql
-- Before
SUM(CASE WHEN SCENARIO_GROUPNAME='ALL' THEN NBR_PASSED ELSE 0 END) as TOT_NBR_PASSED

-- After
SUM(CASE WHEN SCENARIO_GROUPNAME='ALL' THEN COALESCE(NBR_PASSED, 0) ELSE 0 END) as TOT_NBR_PASSED
```

**All columns requiring COALESCE:**
- `NBR_PASSED`
- `NBR_FAILED`
- `NBR_MISMATCHED`

---

### Option 3: Hybrid Approach

Combine both approaches for maximum safety:

```sql
ALTER PROCEDURE spExecute_ETL
AS
BEGIN
SET NOCOUNT ON;
SET ANSI_WARNINGS OFF;

-- Use COALESCE for critical aggregations
SUM(COALESCE(NBR_PASSED, 0)) as TOT_NBR_PASSED
...
```

---

## Recommended Implementation

### Step 1: Alter the Stored Procedure

Execute the following SQL on the ABA database to add `SET ANSI_WARNINGS OFF`:

```sql
ALTER PROCEDURE spExecute_ETL
AS
BEGIN
SET NOCOUNT ON;
SET ANSI_WARNINGS OFF;  -- Fix for warning 8153: Null value eliminated by aggregate

-- ... rest of procedure remains unchanged ...
END
```

### Complete SQL Script to Deploy Fix

Copy and execute this script in SQL Server Management Studio (SSMS):

```sql
-- ============================================================
-- ETL Warning 8153 Fix
-- Adds SET ANSI_WARNINGS OFF to suppress null aggregate warnings
-- ============================================================

USE [YourABADatabase];  -- Replace with actual database name
GO

-- Check current procedure definition (optional)
-- EXEC sp_helptext 'spExecute_ETL';

-- Alter procedure to add ANSI_WARNINGS OFF
ALTER PROCEDURE spExecute_ETL
AS
BEGIN
SET NOCOUNT ON;
SET ANSI_WARNINGS OFF;  -- Fix for warning 8153: Null value eliminated by aggregate

DROP TABLE IF EXISTS dbo.TMP_TEST_LKP;
DROP TABLE IF EXISTS dbo.TEMP_Test_GRP;
DROP TABLE IF EXISTS dbo.TEMP_TEST_RESULT_ITEM;
DROP TABLE IF EXISTS dbo.TEST_RESULT_ITEM_2_Temp;
DROP TABLE IF EXISTS dbo.TEMP_Test_Level_Notes_From_Scenario_Group;
DROP TABLE IF EXISTS dbo.TEMP_Test_Result_Output;
DROP TABLE IF EXISTS dbo.TABA_EXE_BUILD;

-- [Lines 14-350 of original procedure remain unchanged...]
-- Include all existing SELECT INTO, CREATE INDEX statements here

-- Note: The Update_Status logic below uses the corrected order
-- (checks for issues BEFORE result type)

SELECT T.* 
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
-- [Rest of SELECT columns...]
INTO TEST_RESULT_ITEM_2_Temp
FROM TEMP_TEST_RESULT_ITEM T;

-- [Rest of procedure: indexes, final SELECT INTO TEST_RESULT_ITEM_2, cleanup...]

END
GO

-- Verify the change was applied
PRINT 'Procedure altered successfully. Testing execution...';
GO
```

### Minimal Inline Fix (If Full ALTER Not Possible)

If you cannot redeploy the full procedure, run this before calling the ETL:

```sql
-- Run this in the same session/connection before executing ETL
SET ANSI_WARNINGS OFF;
EXEC spExecute_ETL;
```

### Step 2: Verify the Fix

After deploying, run:

```sql
EXEC spExecute_ETL;

-- Verify TEST_RESULT_ITEM_2 was updated
SELECT TOP 1 Data_Refresh_ts FROM TEST_RESULT_ITEM_2;
```

### Step 3: Monitor

Check that:
1. Procedure completes without exceptions
2. `TEST_RESULT_ITEM_2` table has recent `Data_Refresh_ts` values
3. ETL execution time is consistent (~180-200 seconds)

---

## Alternative: Python-Side Fix (Recommended for Application Layer)

**Important:** Python's `warnings.filterwarnings()` does **NOT** work for this issue because pyodbc raises SQL Server warnings as `pyodbc.Error` exceptions, not Python warnings.

### Correct Solution: SET ANSI_WARNINGS OFF in SQL Execution

The fix must be applied at the SQL execution level by prepending `SET ANSI_WARNINGS OFF` to the stored procedure call:

```python
# In etl_service.py - execute_etl_procedure method
cursor.execute(f"SET NOCOUNT ON; SET ANSI_WARNINGS OFF; EXEC {proc_name}")
```

### Why warnings.filterwarnings() Doesn't Work

```python
# THIS DOES NOT WORK for pyodbc!
import warnings
warnings.filterwarnings('ignore', message='.*Null value is eliminated.*')
```

The reason: pyodbc converts SQL Server informational messages (SQLSTATE 01xxx) into `pyodbc.Error` exceptions, not Python `Warning` objects. The Python warnings module only filters `Warning` subclasses.

### Implementation Applied

The fix was applied in `qm_app/services/db_service/etl_service.py`:

```python
def execute_etl_procedure(self, ...):
    try:
        cursor = self.conn.conn.cursor()

        # Execute the stored procedure with:
        # - SET NOCOUNT ON: Prevents row count messages from interfering with result sets
        # - SET ANSI_WARNINGS OFF: Suppresses warning 8153 (null value eliminated by aggregate)
        #   which pyodbc raises as an exception, causing procedure to abort prematurely
        cursor.execute(f"SET NOCOUNT ON; SET ANSI_WARNINGS OFF; EXEC {proc_name}")
        
        # ... rest of procedure handling
```

### Alternative: Modify Stored Procedure Directly

If you prefer fixing at the database level, add `SET ANSI_WARNINGS OFF` inside the stored procedure:

```sql
ALTER PROCEDURE spExecute_ETL
AS
BEGIN
SET NOCOUNT ON;
SET ANSI_WARNINGS OFF;  -- Suppress warning 8153

-- ... rest of procedure
END
```

---

## Verification Checklist

- [ ] Stored procedure modified with `SET ANSI_WARNINGS OFF`
- [ ] ETL completes without exceptions
- [ ] `TEST_RESULT_ITEM_2` table updated with fresh data
- [ ] `Data_Refresh_ts` reflects current execution time
- [ ] Downstream reports show updated data

---

## References

- [SQL Server Warning 8153](https://docs.microsoft.com/en-us/sql/relational-databases/errors-events/database-engine-events-and-errors)
- [SET ANSI_WARNINGS](https://docs.microsoft.com/en-us/sql/t-sql/statements/set-ansi-warnings-transact-sql)
- [pyodbc Warning Handling](https://github.com/mkleehammer/pyodbc/wiki/Exceptions)
