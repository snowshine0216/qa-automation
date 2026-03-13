# Implementation Summary: Copy Test Set Celery Frontend Integration

## Overview

Implemented frontend support for Celery-based asynchronous task processing for the "Copy Test Set" feature. This replaces (or augments) the legacy backend thread polling with Celery task ID polling, including adaptive backoff strategies to reduce server load.

## Changes

### 1. Polling Utilities (`static/js/utils/polling-utils.js`)

- **New File**: Created a reusable utility module for polling strategies.
- **Features**:
  - `calculateLinearBackoff`: For consistent or linearly increasing intervals.
  - `calculateExponentialBackoff`: For long-running tasks.
  - `selectAdaptiveStrategy`: Automatically chooses the best strategy based on estimated task duration.

### 2. Configuration (`static/jira/js/config.js`)

- **Added**: `taskStatus` endpoint configuration.
- **Added**: `taskStates` constants (PENDING, STARTED, SUCCESS, FAILURE, etc.).

### 3. API Service (`static/jira/js/services/jira-api.js`)

- **Added**: `pollTaskStatus(taskId)` method to fetch Celery task status.

### 4. Polling Service (`static/jira/js/services/job-polling-service.js`)

- **Refactored**: Completely updated to support both legacy job polling and new Celery task polling.
- **Key Features**:
  - **Adaptive Backoff**: Uses the new utilities to adjust polling frequency.
  - **Lifecycle Management**: Added `dispose()`, `_registerCleanupHandlers()` to clean up timers on page unload or tab visibility changes.
  - **Error Handling**: Enhanced error handling and retry logic.

### 5. Main Application (`static/jira/js/main.js`)

- **Updated**: `confirmAndExecuteJob` now handles the `task_id` response field.
- **Added**:
  - `_estimateTaskDuration`: Estimates task time based on test set count.
  - `startTaskPolling`: Initiates the new polling service with adaptive configuration.
  - `cleanup`: Ensures resources are freed when navigating away.
  - Celery-specific handlers (`handleTaskComplete`, `handleTaskError`, etc.).

## Verification

### Automated Unit Tests

A node-based test script has been created to verify the polling utilities logic.

**Run the test:**

```bash
node static/js/utils/tests/test_polling_utils.mjs
```

### Manual Verification Steps

1.  **Open the Jira Test Set Copy page**.
2.  **Select Filter Criteria**: Choose a Source Sprint, Target Project, etc.
3.  **Submit Job**: Click "Submit Copy Job" -> "Confirm".
4.  **Observe**:
    - The toast "Copy job started successfully!" should appear.
    - The UI should update progress (if the backend sends progress updates).
    - On completion, a success toast should appear and history should refresh.
5.  **Tab Behavior**:
    - Switch tabs while the job is running. Open console logs. You should see "Page hidden, pausing polling".
    - Switch back. "Page visible, resuming polling".

## Backward Compatibility

The implementation checks for `task_id` in the confirm response. If missing (legacy backend), it falls back to the old job polling mechanism, ensuring no breakage during migration.
