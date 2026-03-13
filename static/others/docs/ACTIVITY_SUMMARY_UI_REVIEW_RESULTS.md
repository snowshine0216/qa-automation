# Activity Summary UI - Code & Design Review Results

**Target Document**: `static/others/docs/ACTIVITY_SUMMARY_UI_TDD_PLAN.md`
**Review Workflows**: `code-review`, `performance-review`, `test-review`

---

## 1. Refactor Summary (Architectural Improvements)

### Logic Extraction & DRY
- **DualPollingService Abstraction**: The extraction of `DualPollingService` is a strong design choice. It isolates the complex state management of two asynchronous tasks from the UI layer (`main.js`). This adheres to SRP.
- **Client Wrapper**: The plan correctly uses a shared `apiClient` wrapper, ensuring consistent auth/header handling across the app.
- **Configuration**: Centralizing `CONFIG` allows for easy tuning of polling intervals and timeouts without touching business logic.

### Recommendations
- **Polling Mechanism**: Instead of `setInterval`, consider a recursive `setTimeout` pattern in `DualPollingService`. This prevents "overlap" if a request takes longer than the interval (2s) to complete (though 2s is generous, network lags happen).
- **Component Unmounting**: Ensure `stop()` in `DualPollingService` is robust. Consider adding an `AbortController` signal to the API requests to cancel pending HTTP calls if the user cancels or navigates away.

## 2. Risk Report (Performance & Safety)

### Resource Management
- **Zombie Polling**: There is a risk of polling continuing if the user navigates to another tab within the Single Page Application (if applicable) or if the specific DOM elements are removed. 
    - **Mitigation**: The `main.js` or `ActivitySummaryApp` must explicitly call `pollingService.stop()` on any teardown/reset event.
- **Memory Leaks**: Ensure event listeners setup in `setupEventListeners` are removed or deduplicated if `init()` is called multiple times (e.g. via Turbo/HTMX updates).

### Complexity
- **Big O**: The `TeamMemberSelector` filtering/populating is O(N) where N=50. This is negligible.
- **Network Load**: Concurrent requests for GitHub and Jira are acceptable. Status polling at 2s interval is within the 60/min rate limit (30 req/min * 2 services = 60 req/min). 
    - **Risk**: If multiple browser tabs are open, this limit could be hit.
    - **Mitigation**: Ensure the server-side throttling handles 429s gracefully, and the UI displays a "System Busy" message rather than crashing.

## 3. Test Verification

### Coverage Analysis
- **Unit Tests**: The plan covers `constants`, `api`, `polling-service`, `selector`, and `date-picker`. This looks comprehensive for logic.
- **Integration Tests**: `main.integration.test.js` covers the happy path.

### Scenario Gaps
- **Cancellation**: What happens if the user clicks "Generate" *while* a previous generation is running?
    - *Requirement*: The previous `pollingService` instance must be stopped before starting a new one.
- **Partial Failure**: The plan mentions `onPartialComplete`. Tests should explicitly verify the UI state when GitHub succeeds but Jira times out (or vice versa).
- **Date Changes**: Changing the date range *during* usage.

### Sandbox Requirement
- A "Sandbox" script has been generated to verify the `DualPollingService` logic in isolation, simulating API delays and random failures.

## 4. Debug Guide

**Playground File**: `static/others/js/activity-summary/debug/debug_playground.js`

### Usage
Run this script with Node.js to simulate the Polling Service state machine without a browser or backend:
```bash
node static/others/js/activity-summary/debug/debug_playground.js
```

### Scenario It Covers
1.  **Mock API**: Simulates backend endpoints with random processing times (1-5s).
2.  **Dual Polling**: Starts both "Data" (Jira) and "Git" (GitHub) tasks.
3.  **State Output**: Logs the progress of both tasks to the console in real-time.
4.  **Completion**: Verifies that the service detects when *both* tasks are terminal (Completed/Failed).
