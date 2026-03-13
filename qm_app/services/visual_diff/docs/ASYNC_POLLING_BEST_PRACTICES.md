# Async Task Polling Best Practices

> **Context**: This document was created after fixing an infinite polling bug where the frontend continued polling after analysis completed because of a status value mismatch between backend (`'pending'`) and frontend (`'PENDING'`).

## Problem Statement

When implementing async task polling between frontend and backend:
- Backend uses Celery states: `PENDING`, `PROGRESS`, `SUCCESS`, `FAILURE`
- Backend API may normalize these to lowercase: `pending`, `running`, `completed`, `failed`
- Frontend must handle ALL possible values, but mismatches cause silent failures

**Root Cause Pattern**: Frontend `if/else` chains that don't handle unknown values result in:
- No `stop()` called → polling continues
- No callback triggered → no user feedback
- Page appears "stuck"

---

## Best Practices

### 1. Define a Single Source of Truth for Status Values

Create a shared constants file that both backend and frontend can reference:

**Backend (`constants.py`)**:
```python
# qm_app/services/visual_diff/constants.py

class TaskStatus:
    """Canonical task status values returned by API."""
    PENDING = 'pending'
    RUNNING = 'running'
    COMPLETED = 'completed'
    FAILED = 'failed'
    
    # All terminal states that should stop polling
    TERMINAL_STATES = {COMPLETED, FAILED}
    
    # All in-progress states that should continue polling
    IN_PROGRESS_STATES = {PENDING, RUNNING}
```

**Frontend (`constants.js`)**:
```javascript
// static/visual_diff/js/constants.js

export const TaskStatus = {
    PENDING: 'pending',
    RUNNING: 'running',
    COMPLETED: 'completed',
    FAILED: 'failed',
};

export const TERMINAL_STATES = new Set([
    TaskStatus.COMPLETED,
    TaskStatus.FAILED
]);

export const IN_PROGRESS_STATES = new Set([
    TaskStatus.PENDING,
    TaskStatus.RUNNING
]);
```

---

### 2. Always Use Exhaustive Status Handling

**❌ Bad Pattern (Silent Failure)**:
```javascript
if (status === 'completed') {
    this.stop();
    this.onComplete(data);
} else if (status === 'failed') {
    this.stop();
    this.onError(data);
} else if (status === 'running') {
    this.onProgress(data);
}
// ⚠️ Unknown status falls through silently!
```

**✅ Good Pattern (Explicit Fallback)**:
```javascript
if (TERMINAL_STATES.has(status)) {
    this.stop();
    if (status === TaskStatus.COMPLETED) {
        this.onComplete(data);
    } else {
        this.onError(data);
    }
} else if (IN_PROGRESS_STATES.has(status)) {
    this.onProgress(data);
} else {
    // ALWAYS handle unknown status explicitly
    console.warn(`Unknown task status: ${status}`);
    this.onProgress(data); // Treat as in-progress by default
}
```

---

### 3. Implement Multiple Safeguards Against Infinite Polling

Polling should **always** terminate. Implement multiple independent safeguards:

| Safeguard | Implementation | Purpose |
|-----------|---------------|---------|
| **Max Retries** | Stop after N consecutive errors | Handles network failures |
| **Max Duration** | Stop after N minutes | Handles backend hangs |
| **Terminal States** | Stop on completion/failure | Normal termination |
| **Unknown States** | Log + continue (don't fail silently) | Defensive handling |

```javascript
class PollingService {
    constructor() {
        this.maxRetries = 100;
        this.maxDurationMs = 30 * 60 * 1000; // 30 minutes
        this.startTime = null;
        this.retryCount = 0;
    }

    async checkStatus() {
        // Safeguard 1: Max duration
        if (Date.now() - this.startTime > this.maxDurationMs) {
            this.stop();
            this.onError({ message: 'Polling timeout' });
            return;
        }

        try {
            const data = await this.getStatus();
            this.retryCount = 0; // Reset on success

            // Safeguard 2: Terminal states
            if (TERMINAL_STATES.has(data.status)) {
                this.stop();
                // ... handle terminal state
            }
            // ... handle in-progress states
        } catch (error) {
            this.retryCount++;
            
            // Safeguard 3: Max retries
            if (this.retryCount >= this.maxRetries) {
                this.stop();
                this.onError({ message: 'Max retries exceeded' });
            }
        }
    }
}
```

---

### 4. Document the API Contract

Create explicit API documentation that lists ALL possible status values:

```markdown
## Task Status API

### Endpoint: GET /visual-diff/task-status/{task_id}/

### Response Schema

| Field | Type | Possible Values |
|-------|------|-----------------|
| `status` | string | `pending`, `running`, `completed`, `failed` |
| `progress` | integer | 0-100 |
| `message` | string | Human-readable status message |

### Status State Machine

```
┌─────────┐     ┌─────────┐     ┌───────────┐
│ pending │ ──▶ │ running │ ──▶ │ completed │
└─────────┘     └─────────┘     └───────────┘
                     │
                     ▼
                ┌────────┐
                │ failed │
                └────────┘
```
```

---

### 5. Write Integration Tests for Status Transitions

Test that frontend correctly handles ALL backend statuses:

```javascript
// tests/polling-service.test.js

describe('PollingService status handling', () => {
    const allStatuses = ['pending', 'running', 'completed', 'failed', 'UNKNOWN'];
    
    allStatuses.forEach(status => {
        it(`should handle status: ${status}`, async () => {
            mockApi.getStatus.mockResolvedValue({ status });
            
            await pollingService.checkStatus();
            
            if (['completed', 'failed'].includes(status)) {
                expect(pollingService.isRunning).toBe(false);
            } else {
                expect(pollingService.isRunning).toBe(true);
            }
        });
    });
    
    it('should stop after max duration', async () => {
        jest.useFakeTimers();
        
        pollingService.start('task-123');
        jest.advanceTimersByTime(31 * 60 * 1000); // 31 minutes
        
        await pollingService.checkStatus();
        
        expect(pollingService.isRunning).toBe(false);
        expect(mockCallbacks.onError).toHaveBeenCalledWith(
            expect.objectContaining({ message: expect.stringContaining('timeout') })
        );
    });
});
```

---

### 6. Use TypeScript or JSDoc for Type Safety

Define explicit types for API responses:

```typescript
// types/api.ts

type TaskStatus = 'pending' | 'running' | 'completed' | 'failed';

interface TaskStatusResponse {
    status: TaskStatus;
    progress: number;
    message: string;
    error?: string;
    report?: ReportData;
}

// This catches mismatches at compile time!
function handleStatus(response: TaskStatusResponse) {
    switch (response.status) {
        case 'pending':
        case 'running':
            // Continue polling
            break;
        case 'completed':
        case 'failed':
            // Stop polling
            break;
        default:
            // TypeScript error if not exhaustive!
            const _exhaustive: never = response.status;
    }
}
```

---

## Checklist for New Polling Implementations

- [ ] Status values defined in shared constants file
- [ ] Frontend handles ALL possible status values (including unknown)
- [ ] Max retry count implemented
- [ ] Max duration timeout implemented
- [ ] API contract documented with all status values
- [ ] Integration tests cover all status transitions
- [ ] Console warnings for unexpected states (debugging aid)
- [ ] `stop()` is ALWAYS called in terminal states

---

## Related Files

- `static/visual_diff/js/services/polling-service.js` - Fixed implementation
- `qm_app/views/visual_diff_views/api_views.py` - Backend status endpoint

---

*Created: 2026-01-06 after fixing infinite polling bug*
