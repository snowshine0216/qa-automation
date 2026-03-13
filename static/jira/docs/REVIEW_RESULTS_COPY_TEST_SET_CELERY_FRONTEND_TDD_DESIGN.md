# Review Results: Copy Test Set Celery Frontend TDD Design

## 1. Refactor Summary

**Status: SOLID**

The design demonstrates a thoughtful approach to backward compatibility and code reuse.

- **Dual-Mode Polling**: extending `JobPollingService` to handle both `job_id` (legacy) and `task_id` (Celery) is a clean, DRY compliant solution. It avoids duplicating the polling machinery.
- **Centralized Configuration**: Moving task states and endpoints to `config.js` is excellent for maintainability and separation of concerns.
- **Separation of Concerns**: The distinction between `jira-api.js` (data fetching) and `job-polling-service.js` (logic/state) is well-maintained.

**Suggestions**:

- **Status Normalization**: While handling specific Celery states in `checkTaskStatus` is fine, consider a helper method `normalizeStatus(status)` if you anticipate more terminal states in the future.
- **Type Safety**: Since this is JS, ensure JSDoc comments are strictly maintained (as proposed) to help with IntelliSense and maintainability.

## 2. Risk Report

**Status: MODERATE**

Some potential risks regarding performance and resource management were identified:

- **Polling Strategy (MODERATE)**: The design uses a fixed usage of `setInterval`. For longer-running tasks (if copy takes > 1 min), this creates constant load.
  - _Mitigation_: Consider implementing **linear or exponential backoff** (e.g., start at 1s, increase to 5s if still pending).
- **Resource Cleanup (MODERATE)**: There is no explicit mention of how the polling service cleans up if the user navigates away or if the page context changes before completion.
  - _Mitigation_: Ensure `JobPollingService` has a `dispose()` or `destroy()` method that is called on page unload or component unmount.
- **Zombie Jobs (POLISH)**: The design mentions handling "Zombie jobs," which is good. Ensure there is a client-side "max timeout" as a failsafe to stop polling eventually even if the server claims "PENDING" forever.

## 3. Test Verification

**Status: ACTION REQUIRED**

The test plan is comprehensive regarding unit and integration strategies but misses a critical workflow requirement.

- **Happy Path**: Well covered (Success states).
- **Negative Path**: Network errors and failure states are covered.
- **Edge Cases**: Timeout and "zombie" scenarios are mentioned.
- **CRITICAL GAP**: The design **MISSES** the **Debug Sandbox** (`debug_playground`) requirement.
  - According to the `/test-review` workflow, a runnable file simulating real-world data for interactive debugging is required.
  - **Action**: You must add a `debug_playground.js` or HTML harness to the "Test Plan" section.

## 4. Debug Guide

**Status: PENDING IMPLEMENTATION**

Since the `debug_playground` is currently missing from the design, here is the recommendation for where and how to include it:

- **Location**: `static/jira/docs/debug_playground_celery_frontend.html` (or a JS file that can be run in a browser console/harness).
- **Purpose**: A standalone HTML/JS file that imports `JobPollingService` and mocks the `jira-api.js` response. This allows developers to tweak progress bars and error states visually without triggering real backend jobs.

### Recommended Addition to Design:

```javascript
// static/jira/js/debug_playground_celery.js
// A standalone script to simulate polling behavior in the console or a test page

import { JobPollingService } from "./services/job-polling-service.js";

// Mock API
const mockApi = {
  pollTaskStatus: async (taskId) => {
    // Simulate random progress or states based on taskId
    if (taskId === "demo-success") return { status: "COMPLETED", result: {} };
    return { status: "COPYING", progress: { percent: Math.random() * 100 } };
  },
};

// Usage
const poller = new JobPollingService();
poller.api = mockApi; // Inject mock
poller.startTaskPolling("demo-success");
```
