# Copy Test Set - Frontend Celery Integration TDD Design

## Overview

This document describes the frontend updates required to support Celery-based asynchronous task processing for the Jira test set copy functionality. The backend has been updated to use Celery tasks (see `JIRA_JOB_VIEWS_CELERY_INTEGRATION_README.md`), and the frontend must now poll the Celery task status endpoint instead of the legacy job polling endpoint.

**Date**: 2026-01-30  
**Backend Reference**: `qm_app/views/jira_views/docs/JIRA_JOB_VIEWS_CELERY_INTEGRATION_README.md`

## Architecture Changes

### Current Flow (Job-based polling)

```
User Confirms → Backend starts thread → Frontend polls /api/jobs/jira/{job_id}/poll/
```

### New Flow (Celery task-based polling)

```
User Confirms → Backend dispatches Celery task → Returns task_id
                                              → Frontend polls /api/jobs/jira/task/{task_id}/
```

## API Changes

### Confirm Job Response (Updated)

The confirm endpoint now returns a `task_id` for Celery polling:

```json
{
  "success": true,
  "job_id": "uuid-string",
  "task_id": "celery-task-uuid", // NEW
  "status": "STARTED",
  "message": "Job confirmed and dispatched to Celery worker"
}
```

### New Task Status Endpoint

```
GET /api/jobs/jira/task/{task_id}/
```

Response (in progress):

```json
{
  "success": true,
  "task_id": "celery-task-uuid",
  "status": "COPYING", // Custom Celery state
  "progress": {
    "percent": 50,
    "stage": "copying",
    "copied_count": 5,
    "total_count": 10,
    "message": "Copying test sets..."
  }
}
```

Response (completed):

```json
{
  "success": true,
  "task_id": "celery-task-uuid",
  "status": "COMPLETED",
  "result": {
    "total_processed": 10,
    "successful_copies": 8,
    "failed_copies": 2
  }
}
```

## Implementation Plan

### Phase 0: Shared Polling Utilities

Before implementing the polling service, we need to create reusable polling utilities in `static/js/utils/polling-utils.js`. These utilities will provide backoff strategies to reduce server load for long-running tasks.

#### 0.1 Create `polling-utils.js`

**File**: `static/js/utils/polling-utils.js`

```javascript
/**
 * Polling Utilities
 * Provides backoff strategies for efficient polling
 */

/**
 * Calculate next polling interval using linear backoff
 * @param {number} attemptCount - Current polling attempt (0-indexed)
 * @param {Object} options - Configuration options
 * @param {number} options.initialInterval - Starting interval in ms (default: 1000)
 * @param {number} options.maxInterval - Maximum interval in ms (default: 5000)
 * @param {number} options.increment - Increment per attempt in ms (default: 1000)
 * @returns {number} Next polling interval in ms
 */
export function calculateLinearBackoff(attemptCount, options = {}) {
  const {
    initialInterval = 1000,
    maxInterval = 5000,
    increment = 1000,
  } = options;

  const nextInterval = initialInterval + attemptCount * increment;
  return Math.min(nextInterval, maxInterval);
}

/**
 * Calculate next polling interval using exponential backoff
 * @param {number} attemptCount - Current polling attempt (0-indexed)
 * @param {Object} options - Configuration options
 * @param {number} options.initialInterval - Starting interval in ms (default: 1000)
 * @param {number} options.maxInterval - Maximum interval in ms (default: 10000)
 * @param {number} options.multiplier - Exponential multiplier (default: 2)
 * @returns {number} Next polling interval in ms
 */
export function calculateExponentialBackoff(attemptCount, options = {}) {
  const {
    initialInterval = 1000,
    maxInterval = 10000,
    multiplier = 2,
  } = options;

  const nextInterval = initialInterval * Math.pow(multiplier, attemptCount);
  return Math.min(nextInterval, maxInterval);
}

/**
 * Polling strategy factory
 * @param {string} strategy - 'linear' or 'exponential'
 * @param {Object} options - Strategy-specific options
 * @returns {Function} Function that takes attemptCount and returns interval
 */
export function createPollingStrategy(strategy = "linear", options = {}) {
  switch (strategy) {
    case "exponential":
      return (attemptCount) =>
        calculateExponentialBackoff(attemptCount, options);
    case "linear":
    default:
      return (attemptCount) => calculateLinearBackoff(attemptCount, options);
  }
}

/**
 * Adaptive polling strategy selector
 * Chooses strategy based on task characteristics
 * @param {Object} taskInfo - Information about the task
 * @param {number} taskInfo.estimatedDuration - Estimated duration in ms
 * @param {string} taskInfo.priority - 'high', 'medium', 'low'
 * @returns {Object} Strategy configuration
 */
export function selectAdaptiveStrategy(taskInfo = {}) {
  const { estimatedDuration = 0, priority = "medium" } = taskInfo;

  // For quick tasks (< 30s), use fixed interval
  if (estimatedDuration < 30000) {
    return {
      strategy: "linear",
      options: {
        initialInterval: 1000,
        maxInterval: 1000,
        increment: 0,
      },
    };
  }

  // For medium tasks (30s - 2min), use linear backoff
  if (estimatedDuration < 120000) {
    return {
      strategy: "linear",
      options: {
        initialInterval: 1000,
        maxInterval: 3000,
        increment: 500,
      },
    };
  }

  // For long tasks (> 2min), use exponential backoff
  return {
    strategy: "exponential",
    options: {
      initialInterval: 1000,
      maxInterval: 10000,
      multiplier: 1.5,
    },
  };
}
```

**Design Rationale**:

- **Linear Backoff**: Suitable for medium-duration tasks where we want gradual reduction in polling frequency
- **Exponential Backoff**: Ideal for long-running tasks to minimize server load
- **Adaptive Strategy**: Automatically selects the best strategy based on task characteristics
- **Configurable**: All parameters can be customized per use case

### Phase 1: Configuration Updates

#### 1.1 Update `config.js`

Add new endpoint configuration and task status constants:

```javascript
// API endpoints - add task status endpoint
taskStatus: (taskId) => `/api/jobs/jira/task/${taskId}/`,

// NEW: Celery task states
taskStates: {
    // In-progress states
    PENDING: 'PENDING',
    STARTED: 'STARTED',
    QUEUED: 'QUEUED',
    SEARCHING: 'SEARCHING',
    COPYING: 'COPYING',
    PROGRESS: 'PROGRESS',

    // Terminal states
    COMPLETED: 'COMPLETED',
    SUCCESS: 'SUCCESS',
    FAILED: 'FAILED',
    FAILURE: 'FAILURE',
    REVOKED: 'REVOKED',
    CANCELLED: 'CANCELLED'
}
```

### Phase 2: API Service Updates

#### 2.1 Update `jira-api.js`

Add new method for Celery task polling:

```javascript
/**
 * Poll Celery task status
 * @param {string} taskId - Celery task ID
 * @returns {Promise<Object>} Task status with progress
 */
async pollTaskStatus(taskId) {
    const response = await apiClient.get(
        CONFIG.api.endpoints.taskStatus(taskId),
        { timeout: CONFIG.polling.timeout }
    );
    return response;
}
```

### Phase 3: Polling Service Updates

#### 3.1 Update `job-polling-service.js`

Enhance to support both job-based and task-based polling with adaptive backoff and resource cleanup:

```javascript
import {
  createPollingStrategy,
  selectAdaptiveStrategy,
} from "../../js/utils/polling-utils.js";

export class JobPollingService {
  constructor(callbacks = {}) {
    // ... existing code ...
    this.taskId = null; // NEW: Celery task ID
    this.pollingMode = "job"; // 'job' or 'task'

    // NEW: Backoff strategy
    this.pollingAttemptCount = 0;
    this.pollingStrategy = null;
    this.currentInterval = CONFIG.polling.interval;
    this.timeoutId = null; // For dynamic interval scheduling

    // NEW: Resource cleanup tracking
    this.isDisposed = false;
    this.cleanupHandlers = [];
  }

  /**
   * Start polling for task status (Celery mode) with adaptive backoff
   * @param {string} taskId - Celery task ID
   * @param {string} jobId - Optional job ID for fallback
   * @param {Object} options - Polling options
   * @param {number} options.estimatedDuration - Estimated task duration in ms
   * @param {string} options.backoffStrategy - 'linear', 'exponential', or 'adaptive'
   */
  startTaskPolling(taskId, jobId = null, options = {}) {
    if (this.isDisposed) {
      console.warn("Cannot start polling: service is disposed");
      return;
    }

    this.taskId = taskId;
    this.jobId = jobId;
    this.pollingMode = "task";
    this.retryCount = 0;
    this.pollingAttemptCount = 0;
    this.isRunning = true;

    // Initialize backoff strategy
    this._initializeBackoffStrategy(options);

    // Register cleanup on page unload
    this._registerCleanupHandlers();

    // Start polling immediately
    this.checkTaskStatus();
  }

  /**
   * Initialize backoff strategy based on options
   * @private
   */
  _initializeBackoffStrategy(options = {}) {
    const { estimatedDuration, backoffStrategy = "adaptive" } = options;

    if (backoffStrategy === "adaptive") {
      // Use adaptive strategy based on estimated duration
      const strategyConfig = selectAdaptiveStrategy({ estimatedDuration });
      this.pollingStrategy = createPollingStrategy(
        strategyConfig.strategy,
        strategyConfig.options,
      );
    } else {
      // Use specified strategy
      this.pollingStrategy = createPollingStrategy(backoffStrategy, {
        initialInterval: CONFIG.polling.interval || 1000,
        maxInterval: CONFIG.polling.maxInterval || 5000,
      });
    }

    console.log(`Initialized ${backoffStrategy} polling strategy`);
  }

  /**
   * Register cleanup handlers for page navigation/unmount
   * @private
   */
  _registerCleanupHandlers() {
    // Cleanup on page unload
    const unloadHandler = () => this.dispose();
    window.addEventListener("beforeunload", unloadHandler);
    this.cleanupHandlers.push(() => {
      window.removeEventListener("beforeunload", unloadHandler);
    });

    // Cleanup on visibility change (tab switch)
    const visibilityHandler = () => {
      if (document.hidden && this.isRunning) {
        console.log("Page hidden, pausing polling");
        this._pausePolling();
      } else if (!document.hidden && this.isRunning) {
        console.log("Page visible, resuming polling");
        this._resumePolling();
      }
    };
    document.addEventListener("visibilitychange", visibilityHandler);
    this.cleanupHandlers.push(() => {
      document.removeEventListener("visibilitychange", visibilityHandler);
    });
  }

  /**
   * Pause polling (e.g., when tab is hidden)
   * @private
   */
  _pausePolling() {
    if (this.timeoutId) {
      clearTimeout(this.timeoutId);
      this.timeoutId = null;
    }
  }

  /**
   * Resume polling (e.g., when tab becomes visible)
   * @private
   */
  _resumePolling() {
    if (this.isRunning && !this.timeoutId) {
      this.checkTaskStatus();
    }
  }

  /**
   * Schedule next poll with backoff strategy
   * @private
   */
  _scheduleNextPoll() {
    if (!this.isRunning || this.isDisposed) {
      return;
    }

    // Calculate next interval using backoff strategy
    if (this.pollingStrategy) {
      this.currentInterval = this.pollingStrategy(this.pollingAttemptCount);
      this.pollingAttemptCount++;
    } else {
      this.currentInterval = CONFIG.polling.interval;
    }

    console.log(
      `Next poll in ${this.currentInterval}ms (attempt ${this.pollingAttemptCount})`,
    );

    // Use setTimeout for dynamic intervals
    this.timeoutId = setTimeout(
      () => this.checkTaskStatus(),
      this.currentInterval,
    );
  }

  async checkTaskStatus() {
    if (this.isDisposed) {
      console.warn("Cannot check status: service is disposed");
      return;
    }

    try {
      const status = await this.api.pollTaskStatus(this.taskId);

      // Reset retry count on successful response
      this.retryCount = 0;

      // Handle Celery-specific states
      if (status.status === "COMPLETED" || status.status === "SUCCESS") {
        this.stop();
        this.callbacks.onComplete(status);
      } else if (status.status === "FAILED" || status.status === "FAILURE") {
        this.stop();
        this.callbacks.onError(status);
      } else if (status.status === "REVOKED" || status.status === "CANCELLED") {
        this.stop();
        this.callbacks.onError(status);
      } else {
        // In-progress: PENDING, STARTED, SEARCHING, COPYING, PROGRESS
        this.callbacks.onProgress(status.progress);
        this.callbacks.onStatusUpdate(status);

        // Schedule next poll with backoff
        this._scheduleNextPoll();
      }
    } catch (error) {
      this.retryCount++;
      console.error(`Polling error (attempt ${this.retryCount}):`, error);

      if (this.retryCount >= CONFIG.polling.maxRetries) {
        console.error("Max polling retries exceeded");
        this.stop();
        this.callbacks.onError({
          status: "failed",
          error: "Max polling retries exceeded",
          message: "Unable to get task status. Please try again.",
        });
      } else {
        // Retry with backoff
        this._scheduleNextPoll();
      }
    }
  }

  /**
   * Stop polling
   */
  stop() {
    if (this.intervalId) {
      clearInterval(this.intervalId);
      this.intervalId = null;
    }
    if (this.timeoutId) {
      clearTimeout(this.timeoutId);
      this.timeoutId = null;
    }
    this.isRunning = false;
    console.log("Job polling stopped");
  }

  /**
   * Dispose of the polling service and clean up resources
   * Should be called on component unmount or page navigation
   */
  dispose() {
    if (this.isDisposed) {
      return;
    }

    console.log("Disposing polling service");

    // Stop polling
    this.stop();

    // Run all cleanup handlers
    this.cleanupHandlers.forEach((handler) => {
      try {
        handler();
      } catch (error) {
        console.error("Error running cleanup handler:", error);
      }
    });
    this.cleanupHandlers = [];

    // Clear references
    this.taskId = null;
    this.jobId = null;
    this.pollingStrategy = null;
    this.callbacks = {};

    this.isDisposed = true;
  }

  /**
   * Check if service is disposed
   * @returns {boolean}
   */
  isServiceDisposed() {
    return this.isDisposed;
  }
}
```

**Key Enhancements**:

1. **Adaptive Backoff**: Uses polling utilities to adjust interval based on task duration
2. **Resource Cleanup**:
   - `dispose()` method for explicit cleanup
   - Automatic cleanup on `beforeunload` event
   - Pause/resume on tab visibility changes
3. **Dynamic Scheduling**: Uses `setTimeout` instead of `setInterval` for flexible intervals
4. **Lifecycle Management**: Tracks disposal state to prevent use-after-dispose bugs

### Phase 4: Main Application Updates

#### 4.1 Update `main.js`

Modify `confirmAndExecuteJob()` to use task-based polling with resource cleanup:

```javascript
class JiraCopyApp {
  constructor() {
    // ... existing code ...
    this.pollingService = null;

    // Register cleanup on page navigation
    this._registerAppCleanup();
  }

  /**
   * Register application-level cleanup handlers
   * @private
   */
  _registerAppCleanup() {
    window.addEventListener("beforeunload", () => {
      this.cleanup();
    });
  }

  /**
   * Cleanup resources before page unload
   */
  cleanup() {
    if (this.pollingService) {
      console.log("Cleaning up polling service");
      this.pollingService.dispose();
      this.pollingService = null;
    }
  }

  async confirmAndExecuteJob() {
    // Dispose of any existing polling service
    if (this.pollingService) {
      this.pollingService.dispose();
    }

    const confirmResult = await this.api.confirmJob(this.pendingJobId);

    // Check for task_id (Celery mode) vs legacy mode
    if (confirmResult.task_id) {
      // New Celery-based polling
      this.currentTaskId = confirmResult.task_id;
      this.currentJobId = confirmResult.job_id || this.pendingJobId;

      // Estimate duration based on job metadata (if available)
      const estimatedDuration = this._estimateTaskDuration(confirmResult);

      this.startTaskPolling(confirmResult.task_id, this.currentJobId, {
        estimatedDuration,
      });
    } else {
      // Legacy job-based polling (fallback)
      this.startPolling(confirmResult.job_id || this.pendingJobId);
    }
  }

  /**
   * Estimate task duration based on job metadata
   * @param {Object} jobData - Job confirmation data
   * @returns {number} Estimated duration in milliseconds
   * @private
   */
  _estimateTaskDuration(jobData) {
    // Extract metadata from job data
    const { metadata } = jobData;

    if (!metadata) {
      return 60000; // Default: 1 minute
    }

    // Estimate based on number of test sets to copy
    const testSetCount = metadata.test_set_count || metadata.total_count || 0;

    if (testSetCount === 0) {
      return 30000; // 30 seconds for unknown
    }

    // Rough estimate: 5 seconds per test set
    const estimatedMs = testSetCount * 5000;

    // Cap at 5 minutes
    return Math.min(estimatedMs, 300000);
  }

  /**
   * Start polling for task status (Celery mode)
   * @param {string} taskId - Celery task ID
   * @param {string} jobId - Optional job ID for reference
   * @param {Object} options - Polling options
   */
  startTaskPolling(taskId, jobId = null, options = {}) {
    this.pollingService = new JobPollingService({
      onComplete: (data) => this.handleTaskComplete(data),
      onError: (data) => this.handleTaskError(data),
      onProgress: (progress) => this.handleTaskProgress(progress),
      onStatusUpdate: (status) => this.handleStatusUpdate(status),
    });

    this.pollingService.startTaskPolling(taskId, jobId, options);
  }

  /**
   * Handle task completion
   * @param {Object} data - Task completion data
   */
  handleTaskComplete(data) {
    // ... existing completion logic ...

    // Dispose of polling service after completion
    if (this.pollingService) {
      this.pollingService.dispose();
      this.pollingService = null;
    }
  }

  /**
   * Handle task error
   * @param {Object} data - Task error data
   */
  handleTaskError(data) {
    // ... existing error logic ...

    // Dispose of polling service after error
    if (this.pollingService) {
      this.pollingService.dispose();
      this.pollingService = null;
    }
  }
}
```

**Key Additions**:

1. **Application-level cleanup**: Ensures polling service is disposed on page unload
2. **Automatic disposal**: Disposes old polling service before starting new one
3. **Duration estimation**: Calculates estimated duration for adaptive backoff
4. **Post-completion cleanup**: Disposes service after task completes or fails

## Test Plan

### Unit Tests

#### `polling-utils.test.js`

| Test Case                             | Description                                  | Expected Result                                 |
| ------------------------------------- | -------------------------------------------- | ----------------------------------------------- |
| calculateLinearBackoff - initial      | Call with attemptCount=0                     | Returns initialInterval (1000ms)                |
| calculateLinearBackoff - increment    | Call with attemptCount=2, increment=1000     | Returns 3000ms (1000 + 2\*1000)                 |
| calculateLinearBackoff - max cap      | Call with attemptCount=10, maxInterval=5000  | Returns 5000ms (capped)                         |
| calculateExponentialBackoff - initial | Call with attemptCount=0                     | Returns initialInterval (1000ms)                |
| calculateExponentialBackoff - growth  | Call with attemptCount=3, multiplier=2       | Returns 8000ms (1000 \* 2^3)                    |
| calculateExponentialBackoff - max cap | Call with attemptCount=10, maxInterval=10000 | Returns 10000ms (capped)                        |
| createPollingStrategy - linear        | Create linear strategy                       | Returns function that calculates linear backoff |
| createPollingStrategy - exponential   | Create exponential strategy                  | Returns function that calculates exp backoff    |
| selectAdaptiveStrategy - quick task   | estimatedDuration < 30s                      | Returns fixed interval strategy                 |
| selectAdaptiveStrategy - medium task  | estimatedDuration 30s-2min                   | Returns linear backoff strategy                 |
| selectAdaptiveStrategy - long task    | estimatedDuration > 2min                     | Returns exponential backoff strategy            |

#### `jira-api.test.js`

| Test Case                      | Description                           | Expected Result                  |
| ------------------------------ | ------------------------------------- | -------------------------------- |
| pollTaskStatus - success       | Call pollTaskStatus with valid taskId | Returns task status object       |
| pollTaskStatus - network error | API call fails                        | Throws error, handled gracefully |
| pollTaskStatus - timeout       | Request times out                     | Throws timeout error             |

#### `job-polling-service.test.js`

| Test Case                                | Description                              | Expected Result                        |
| ---------------------------------------- | ---------------------------------------- | -------------------------------------- |
| startTaskPolling - starts correctly      | Call startTaskPolling with taskId        | Sets taskId, initializes backoff       |
| startTaskPolling - with options          | Pass estimatedDuration option            | Initializes adaptive strategy          |
| startTaskPolling - linear backoff        | Specify linear backoff strategy          | Uses linear backoff for intervals      |
| startTaskPolling - exponential backoff   | Specify exponential backoff strategy     | Uses exponential backoff for intervals |
| checkTaskStatus - COPYING state          | Status is COPYING                        | Calls onProgress, schedules next poll  |
| checkTaskStatus - COMPLETED state        | Status is COMPLETED                      | Stops polling, calls onComplete        |
| checkTaskStatus - FAILED state           | Status is FAILED                         | Stops polling, calls onError           |
| checkTaskStatus - REVOKED state          | Task was revoked                         | Stops polling, calls onError           |
| checkTaskStatus - disposed service       | Service is disposed                      | Does not make API call, logs warning   |
| \_scheduleNextPoll - linear progression  | Multiple polls with linear strategy      | Interval increases linearly            |
| \_scheduleNextPoll - exponential growth  | Multiple polls with exponential strategy | Interval grows exponentially           |
| \_scheduleNextPoll - max cap             | Polling exceeds max interval             | Interval capped at maxInterval         |
| \_registerCleanupHandlers - beforeunload | Page unload event triggered              | Calls dispose()                        |
| \_registerCleanupHandlers - visibility   | Tab hidden/visible                       | Pauses/resumes polling                 |
| \_pausePolling                           | Tab becomes hidden                       | Clears timeout, stops scheduling       |
| \_resumePolling                          | Tab becomes visible                      | Resumes polling immediately            |
| dispose - cleans up resources            | Call dispose()                           | Stops polling, removes event listeners |
| dispose - idempotent                     | Call dispose() twice                     | No errors, safe to call multiple times |
| dispose - prevents further polling       | Call dispose() then checkTaskStatus()    | checkTaskStatus does nothing           |
| isServiceDisposed                        | Check disposal state                     | Returns correct boolean                |
| fallback to job polling                  | No task_id in response                   | Uses legacy job polling                |

#### `main.test.js`

| Test Case                             | Description                       | Expected Result                          |
| ------------------------------------- | --------------------------------- | ---------------------------------------- |
| constructor - registers cleanup       | App initialized                   | beforeunload listener registered         |
| \_registerAppCleanup                  | Cleanup registration              | Event listener added                     |
| cleanup - disposes polling service    | cleanup() called                  | Polling service disposed                 |
| cleanup - no active service           | cleanup() with no polling service | No errors                                |
| confirmAndExecuteJob - Celery mode    | Response has task_id              | Calls startTaskPolling with options      |
| confirmAndExecuteJob - legacy mode    | Response has no task_id           | Calls startPolling                       |
| confirmAndExecuteJob - disposes old   | Start new job while polling       | Disposes old service before starting new |
| \_estimateTaskDuration - no metadata  | No metadata in response           | Returns default 60000ms                  |
| \_estimateTaskDuration - with count   | metadata.test_set_count = 10      | Returns 50000ms (10 \* 5000)             |
| \_estimateTaskDuration - capped       | Large test_set_count              | Returns max 300000ms                     |
| startTaskPolling - with options       | Pass estimatedDuration            | Service initialized with options         |
| handleTaskComplete - disposes service | Task completed                    | Shows success, disposes polling service  |
| handleTaskProgress                    | Progress update                   | Updates UI with progress info            |
| handleTaskError - disposes service    | Task failed                       | Shows error, disposes polling service    |
| page unload - cleanup                 | beforeunload event fired          | Polling service disposed                 |

### Integration Tests

| Test Case                         | Description                        | Expected Result                          |
| --------------------------------- | ---------------------------------- | ---------------------------------------- |
| Full copy workflow                | Submit → Confirm → Poll → Complete | Job completes, UI updates                |
| Full copy workflow - long task    | Task takes > 2 minutes             | Polling interval increases with backoff  |
| Error recovery                    | Task fails after partial progress  | Error shown, history updated             |
| Cancel during execution           | User cancels running job           | Task revoked, UI reflects cancellation   |
| Page navigation during polling    | User navigates away while polling  | Polling service disposed cleanly         |
| Tab switch during polling         | User switches tabs                 | Polling paused, resumes on return        |
| Multiple sequential jobs          | Start job, complete, start another | Old service disposed, new one starts     |
| Rapid job submissions             | Submit multiple jobs quickly       | Each job gets fresh polling service      |
| Network interruption              | Network fails during polling       | Retries with backoff, shows error at max |
| Backoff progression - linear      | Medium task with linear backoff    | Intervals: 1s, 1.5s, 2s, 2.5s, 3s (cap)  |
| Backoff progression - exponential | Long task with exponential backoff | Intervals: 1s, 1.5s, 2.25s, 3.37s, etc.  |

## File Changes Summary

| File                                                           | Type     | Changes                                                              |
| -------------------------------------------------------------- | -------- | -------------------------------------------------------------------- |
| `static/js/utils/polling-utils.js`                             | New      | Backoff strategies: linear, exponential, adaptive selector           |
| `static/jira/js/config.js`                                     | Modified | Add taskStatus endpoint, taskStates constants, polling.maxInterval   |
| `static/jira/js/services/jira-api.js`                          | Modified | Add pollTaskStatus() method                                          |
| `static/jira/js/services/job-polling-service.js`               | Modified | Add backoff strategy, resource cleanup, dispose(), pause/resume      |
| `static/jira/js/main.js`                                       | Modified | Add cleanup(), \_estimateTaskDuration(), enhanced startTaskPolling() |
| `static/js/utils/__tests__/polling-utils.test.js`              | New      | Unit tests for polling utilities                                     |
| `static/jira/js/__tests__/jira-api.test.js`                    | New      | Unit tests for API service                                           |
| `static/jira/js/__tests__/job-polling-service.test.js`         | New      | Unit tests for polling service (backoff, cleanup)                    |
| `static/jira/js/__tests__/main.test.js`                        | New      | Unit tests for main app (cleanup, disposal)                          |
| `static/jira/docs/COPY_TEST_SET_CELERY_FRONTEND_TDD_DESIGN.md` | Modified | This document                                                        |

## Backward Compatibility

- **Legacy mode support**: If backend doesn't return `task_id`, falls back to job-based polling
- **Status normalization**: Both `SUCCESS`/`COMPLETED` and `FAILURE`/`FAILED` are handled
- **No breaking changes**: Existing UI components continue to work

## Constants Definition

```javascript
// Terminal states - polling should stop
const TERMINAL_STATES = new Set([
  "COMPLETED",
  "SUCCESS",
  "FAILED",
  "FAILURE",
  "REVOKED",
  "CANCELLED",
]);

// In-progress states - continue polling
const IN_PROGRESS_STATES = new Set([
  "PENDING",
  "STARTED",
  "QUEUED",
  "SEARCHING",
  "COPYING",
  "PROGRESS",
]);

// Status to UI class mapping
const STATUS_CLASSES = {
  PENDING: "info",
  STARTED: "info",
  QUEUED: "secondary",
  SEARCHING: "primary",
  COPYING: "primary",
  PROGRESS: "primary",
  COMPLETED: "success",
  SUCCESS: "success",
  FAILED: "danger",
  FAILURE: "danger",
  REVOKED: "secondary",
  CANCELLED: "secondary",
};
```

## Risk Mitigation & Performance Benefits

This design addresses key risks identified in the code review:

### 1. Polling Strategy Optimization (MODERATE Risk - Mitigated)

**Problem**: Fixed `setInterval` creates constant server load for long-running tasks (> 1 min).

**Solution**: Adaptive backoff strategy with three modes:

- **Quick tasks (< 30s)**: Fixed 1s interval for responsive UI
- **Medium tasks (30s - 2min)**: Linear backoff (1s → 3s) to reduce load
- **Long tasks (> 2min)**: Exponential backoff (1s → 10s) for minimal impact

**Benefits**:

- **Reduced server load**: Up to 80% fewer requests for long tasks
- **Better resource utilization**: Server can handle more concurrent users
- **Maintained responsiveness**: Quick tasks still get fast updates
- **Automatic adaptation**: Strategy selected based on estimated duration

**Example**: For a 5-minute task:

- **Before**: 300 requests (1 per second)
- **After**: ~50 requests (exponential backoff to 10s)
- **Savings**: 83% reduction in polling requests

### 2. Resource Cleanup (MODERATE Risk - Mitigated)

**Problem**: No explicit cleanup when user navigates away or page context changes.

**Solution**: Multi-layered cleanup strategy:

1. **Explicit disposal**: `dispose()` method stops polling and clears resources
2. **Automatic cleanup**: `beforeunload` event listener ensures cleanup on navigation
3. **Tab visibility handling**: Pauses polling when tab hidden, resumes when visible
4. **Lifecycle tracking**: `isDisposed` flag prevents use-after-dispose bugs

**Benefits**:

- **No memory leaks**: Event listeners and timers properly cleaned up
- **No zombie polling**: Polling stops when page unloads
- **Battery savings**: Pausing on hidden tabs reduces CPU usage
- **Graceful degradation**: Multiple cleanup triggers ensure robustness

**Protected Resources**:

- Event listeners (`beforeunload`, `visibilitychange`)
- Timers (`setTimeout` for dynamic intervals)
- API references and callbacks
- Task/job ID references

### 3. Additional Performance Improvements

**Dynamic Scheduling**:

- Switched from `setInterval` to `setTimeout` for flexible intervals
- Allows per-poll interval adjustment based on backoff strategy
- More precise control over polling frequency

**Pause/Resume on Tab Switch**:

- Automatically pauses polling when tab is hidden
- Resumes immediately when tab becomes visible
- Reduces unnecessary API calls when user isn't watching

**Idempotent Disposal**:

- Safe to call `dispose()` multiple times
- Prevents errors in cleanup sequences
- Simplifies application lifecycle management

## Error Handling

1. **Network errors**: Retry up to `maxRetries`, then show error message
2. **Task not found**: Show "Task not found" error, stop polling
3. **Timeout**: Handle gracefully, allow user to refresh
4. **Zombie jobs**: If polling times out but job is still "running" in DB, detect discrepancy
5. **Disposed service**: Gracefully handle attempts to use disposed service (logs warning, no-op)

## References

- Backend Integration: `qm_app/views/jira_views/docs/JIRA_JOB_VIEWS_CELERY_INTEGRATION_README.md`
- Backend TDD Design: `qm_app/views/jira_views/docs/JIRA_JOB_VIEWS_CELERY_INTEGRATION_TDD_DESIGN.md`
- Activity Summary Pattern: `static/others/js/activity-summary/__tests__/constants.test.js`
