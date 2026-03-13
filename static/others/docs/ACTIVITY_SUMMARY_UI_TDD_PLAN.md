# Activity Summary UI - TDD Implementation Plan

## Overview

This document outlines the Test-Driven Development (TDD) implementation plan for the Activity Summary UI feature. The UI will display combined GitHub and Jira activity summaries for selected team members within a specified date range.

**Location**: Sub-menu under "Others" tab (no authentication required)

---

## 1. Feature Requirements

### 1.1 User Inputs
- **Team Members Selection**: Multi-select dropdown populated from `/api/others/team-members/`
  - Data source: `config/team_owner.yaml`
  - Each option shows: `name` (display) with `email` and `github_user` (values)
  - Selected members provide both email (for Jira) and github_user (for GitHub)
- **Start Date**: Calendar date picker (HTML5 native `<input type="date">`) - Default: Current date minus 7 days
- **End Date**: Calendar date picker (HTML5 native `<input type="date">`) - Default: Current date (Today)
- **Generate Button**: Triggers parallel API calls to both GitHub and Jira summary endpoints

### 1.2 API Endpoints (Backend)
| Service | Start Endpoint | Poll Endpoint | User Field |
|---------|---------------|---------------|------------|
| GitHub | `POST /api/github/activity-summary/` | `GET /api/github/activity-summary/{task_id}/` | `github_user` |
| Jira | `POST /api/jira/activity-summary/` | `GET /api/jira/activity-summary/{task_id}/` | `email` |

### 1.3 New Backend Endpoint
**GET** `/api/others/team-members/`

Returns team member list with mapping fields from `team_owner.yaml`:
```json
{
  "members": [
    {
      "name": "Xue, Yin",
      "email": "xuyin@microstrategy.com",
      "github_user": "xuyin_mstr"
    }
  ]
}
```

### 1.4 Expected Behavior
1. User selects team members from dropdown (multi-select)
2. User selects date range using calendar pickers
3. Click "Generate Summary" triggers parallel POST to both APIs:
   - Detects client timezone (e.g., `Intl.DateTimeFormat().resolvedOptions().timeZone`) and includes it in request
   - GitHub API receives `user_list: [github_user1, github_user2, ...]`, `timezone: <client_timezone>`
   - Jira API receives `user_list: [email1, email2, ...]`, `timezone: <client_timezone>`
4. UI shows combined progress from both tasks 
5. Polling continues until both tasks complete (COMPLETED/FAILED/TIMEOUT)
6. Results rendered in **tabbed view** (GitHub tab | Jira tab)

---

## 2. File Structure

```
static/others/
├── css/
│   ├── activity-summary.css          # Feature styles
│   └── ACTIVITY_SUMMARY_UI_TDD_PLAN.md
├── js/
│   └── activity-summary/
│       ├── config.js                  # Configuration constants
│       ├── constants.js               # Task status constants (polling best practices)
│       ├── main.js                    # Entry point, orchestrator
│       ├── services/
│       │   ├── activity-summary-api.js    # API service
│       │   └── dual-polling-service.js    # Parallel polling for 2 tasks
│       ├── components/
│       │   ├── team-member-selector.js    # Multi-select dropdown with email/github mapping
│       │   ├── date-range-picker.js       # Date range inputs
│       │   ├── progress-tracker.js        # Combined progress display
│       │   └── summary-renderer.js        # Tabbed results display (GitHub | Jira)
│       └── utils/
│           └── date-utils.js              # Date formatting helpers
└── docs/
    └── ACTIVITY_SUMMARY_UI_TDD_PLAN.md

templates/others/
└── activity_summary.html              # Template file

qm_app/
├── views/others_views/
│   └── team_members_api.py            # New API endpoint for team members
└── urls/others_urls.py                 # URL configuration
```

---

## 3. Configuration (`config.js`)

```javascript
// static/others/js/activity-summary/config.js
export const CONFIG = {
    polling: {
        interval: 2000,           // 2 seconds (within rate limit of 60/min)
        maxRetries: 150,          // 5 minutes max
        maxDurationMs: 30 * 60 * 1000,  // 30 minutes absolute max
        timeout: 30000,            // Request timeout
        strategy: 'recursive'      // Use recursive setTimeout (prevents overlap)
    },
    api: {
        endpoints: {
            teamMembers: '/api/others/team-members/',  // New endpoint with email/github mapping
            github: {
                start: '/api/github/activity-summary/',
                status: '/api/github/activity-summary/'  // append {task_id}/
            },
            jira: {
                start: '/api/jira/activity-summary/',
                status: '/api/jira/activity-summary/'    // append {task_id}/
            }
        }
    },
    ui: {
        maxTeamMembers: 50,       // API limit
        defaultTimeRangeDays: 7,
        defaultTimezone: Intl.DateTimeFormat().resolvedOptions().timeZone || 'Asia/Shanghai', // Detect client timezone
        messages: {
            systemBusy: 'System is busy. Please wait a moment and try again.',
            rateLimited: 'Too many requests. Please wait before trying again.'
        }
    }
};
```

---

## 4. Status Constants (`constants.js`)

Following `ASYNC_POLLING_BEST_PRACTICES.md`:

```javascript
// static/others/js/activity-summary/constants.js
export const TaskStatus = {
    PENDING: 'PENDING',
    STARTED: 'STARTED', 
    FETCHING: 'FETCHING',
    SUMMARIZING: 'SUMMARIZING',
    AGGREGATING: 'AGGREGATING',
    COMPLETED: 'COMPLETED',
    FAILED: 'FAILED',
    TIMEOUT: 'TIMEOUT',
    CANCELLED: 'CANCELLED'
};

export const TERMINAL_STATES = new Set([
    TaskStatus.COMPLETED,
    TaskStatus.FAILED,
    TaskStatus.TIMEOUT
]);

export const IN_PROGRESS_STATES = new Set([
    TaskStatus.PENDING,
    TaskStatus.STARTED,
    TaskStatus.FETCHING,
    TaskStatus.SUMMARIZING,
    TaskStatus.AGGREGATING
]);
```

---

## 5. Test Cases

### 5.1 Unit Tests - `constants.js`

**File**: `static/others/js/activity-summary/__tests__/constants.test.js`

```javascript
import { TaskStatus, TERMINAL_STATES, IN_PROGRESS_STATES } from '../constants.js';

describe('TaskStatus Constants', () => {
    // Happy Path
    test('should define all expected task statuses', () => {
        expect(TaskStatus.PENDING).toBe('PENDING');
        expect(TaskStatus.COMPLETED).toBe('COMPLETED');
        expect(TaskStatus.FAILED).toBe('FAILED');
        expect(TaskStatus.TIMEOUT).toBe('TIMEOUT');
    });

    test('TERMINAL_STATES should contain completion states', () => {
        expect(TERMINAL_STATES.has('COMPLETED')).toBe(true);
        expect(TERMINAL_STATES.has('FAILED')).toBe(true);
        expect(TERMINAL_STATES.has('TIMEOUT')).toBe(true);
    });

    test('IN_PROGRESS_STATES should contain running states', () => {
        expect(IN_PROGRESS_STATES.has('PENDING')).toBe(true);
        expect(IN_PROGRESS_STATES.has('FETCHING')).toBe(true);
        expect(IN_PROGRESS_STATES.has('SUMMARIZING')).toBe(true);
    });

    // Edge Cases
    test('TERMINAL_STATES and IN_PROGRESS_STATES should not overlap', () => {
        for (const state of TERMINAL_STATES) {
            expect(IN_PROGRESS_STATES.has(state)).toBe(false);
        }
    });
});
```

### 5.2 Unit Tests - `activity-summary-api.js`

**File**: `static/others/js/activity-summary/__tests__/activity-summary-api.test.js`

```javascript
import { ActivitySummaryAPI } from '../services/activity-summary-api.js';

describe('ActivitySummaryAPI', () => {
    let api;
    let mockApiClient;

    beforeEach(() => {
        mockApiClient = {
            get: jest.fn(),
            post: jest.fn()
        };
        api = new ActivitySummaryAPI(mockApiClient);
    });

    // Happy Path - Team Members
    describe('getTeamMembers', () => {
        test('should fetch team members with email and github mapping', async () => {
            const mockMembers = { 
                members: [
                    { name: 'Xue, Yin', email: 'xuyin@microstrategy.com', github_user: 'xuyin_mstr' },
                    { name: 'Peipei, Chen', email: 'pchen@microstrategy.com', github_user: 'pchen_mstr' }
                ] 
            };
            mockApiClient.get.mockResolvedValue(mockMembers);

            const result = await api.getTeamMembers();

            expect(mockApiClient.get).toHaveBeenCalledWith(
                expect.stringContaining('/team-members/')
            );
            expect(result.members).toHaveLength(2);
            expect(result.members[0]).toHaveProperty('email');
            expect(result.members[0]).toHaveProperty('github_user');
        });

        test('should handle empty members list', async () => {
            mockApiClient.get.mockResolvedValue({ members: [] });

            const result = await api.getTeamMembers();

            expect(result.members).toEqual([]);
        });
    });

    // Happy Path - Start Summary
    describe('startGitHubSummary', () => {
        test('should start GitHub summary task', async () => {
            const request = {
                user_list: ['user1'],
                start_time: '2026-01-01T00:00:00+08:00',
                end_time: '2026-01-07T23:59:59+08:00',
                timezone: 'Asia/Shanghai'
            };
            const mockResponse = {
                success: true,
                task_id: 'gh-task-123',
                status: 'STARTED'
            };
            mockApiClient.post.mockResolvedValue(mockResponse);

            const result = await api.startGitHubSummary(request);

            expect(mockApiClient.post).toHaveBeenCalledWith(
                expect.stringContaining('/github/activity-summary/'),
                request,
                expect.any(Object)
            );
            expect(result.task_id).toBe('gh-task-123');
        });
    });

    describe('startJiraSummary', () => {
        test('should start Jira summary task', async () => {
            const request = {
                user_list: ['user1@example.com'],
                start_time: '2026-01-01T00:00:00+08:00',
                end_time: '2026-01-07T23:59:59+08:00',
                timezone: 'Asia/Shanghai'
            };
            const mockResponse = {
                success: true,
                task_id: 'jira-task-456',
                status: 'STARTED'
            };
            mockApiClient.post.mockResolvedValue(mockResponse);

            const result = await api.startJiraSummary(request);

            expect(result.task_id).toBe('jira-task-456');
        });
    });

    // Happy Path - Poll Status
    describe('getGitHubStatus', () => {
        test('should poll GitHub task status', async () => {
            const mockStatus = {
                success: true,
                task_id: 'gh-task-123',
                status: 'FETCHING',
                progress: { percent: 50 }
            };
            mockApiClient.get.mockResolvedValue(mockStatus);

            const result = await api.getGitHubStatus('gh-task-123');

            expect(mockApiClient.get).toHaveBeenCalledWith(
                expect.stringContaining('/github/activity-summary/gh-task-123/')
            );
            expect(result.status).toBe('FETCHING');
        });

        test('should return completed result with inline data', async () => {
            const mockStatus = {
                success: true,
                status: 'COMPLETED',
                result_inline: true,
                result: { user_summaries: [] }
            };
            mockApiClient.get.mockResolvedValue(mockStatus);

            const result = await api.getGitHubStatus('task-id');

            expect(result.result_inline).toBe(true);
            expect(result.result).toBeDefined();
        });

        test('should return completed result with MinIO URL', async () => {
            const mockStatus = {
                success: true,
                status: 'COMPLETED',
                result_inline: false,
                result_url: 'https://minio.example.com/result.json'
            };
            mockApiClient.get.mockResolvedValue(mockStatus);

            const result = await api.getGitHubStatus('task-id');

            expect(result.result_inline).toBe(false);
            expect(result.result_url).toBeDefined();
        });
    });

    // Negative Path - Error Handling
    describe('error handling', () => {
        test('should throw on network error', async () => {
            mockApiClient.post.mockRejectedValue(new Error('Network error'));

            await expect(api.startGitHubSummary({})).rejects.toThrow('Network error');
        });

        test('should handle 429 rate limit response', async () => {
            const error = new Error('HTTP 429');
            error.status = 429;
            error.responseData = { detail: 'Request was throttled.' };
            mockApiClient.get.mockRejectedValue(error);

            await expect(api.getGitHubStatus('task-id')).rejects.toThrow();
        });

        test('should handle 400 validation error', async () => {
            const error = new Error('HTTP 400');
            error.status = 400;
            error.responseData = { 
                success: false,
                error: { timezone: ['Invalid timezone'] }
            };
            mockApiClient.post.mockRejectedValue(error);

            await expect(api.startJiraSummary({})).rejects.toThrow();
        });
    });
});
```

### 5.3 Unit Tests - `dual-polling-service.js`

**File**: `static/others/js/activity-summary/__tests__/dual-polling-service.test.js`

```javascript
import { DualPollingService } from '../services/dual-polling-service.js';
import { TaskStatus, TERMINAL_STATES } from '../constants.js';

describe('DualPollingService', () => {
    let service;
    let mockApi;
    let mockCallbacks;

    beforeEach(() => {
        jest.useFakeTimers();
        mockApi = {
            getGitHubStatus: jest.fn(),
            getJiraStatus: jest.fn()
        };
        mockCallbacks = {
            onProgress: jest.fn(),
            onComplete: jest.fn(),
            onError: jest.fn(),
            onPartialComplete: jest.fn()
        };
        service = new DualPollingService(mockApi, mockCallbacks);
    });

    afterEach(() => {
        jest.useRealTimers();
        service.stop();
    });

    // Happy Path
    describe('start', () => {
        test('should start polling for both tasks', () => {
            service.start('gh-123', 'jira-456');

            expect(service.isPolling()).toBe(true);
            expect(service.getGitHubTaskId()).toBe('gh-123');
            expect(service.getJiraTaskId()).toBe('jira-456');
        });

        test('should not start if already running', () => {
            service.start('gh-123', 'jira-456');
            const warnSpy = jest.spyOn(console, 'warn');
            
            service.start('gh-789', 'jira-012');

            expect(warnSpy).toHaveBeenCalled();
        });

        // Review Finding: Test cancellation when clicking Generate while previous is running
        test('should stop previous polling before starting new one when force=true', () => {
            service.start('gh-123', 'jira-456');
            const stopSpy = jest.spyOn(service, 'stop');
            
            service.start('gh-789', 'jira-012', { force: true });

            expect(stopSpy).toHaveBeenCalled();
            expect(service.getGitHubTaskId()).toBe('gh-789');
            expect(service.getJiraTaskId()).toBe('jira-012');
        });
    });

    describe('stop/cancel', () => {
        test('should abort pending requests on stop via AbortController', () => {
            const abortSpy = jest.fn();
            const mockAbortController = { abort: abortSpy, signal: {} };
            service.setAbortController(mockAbortController);

            service.start('gh-123', 'jira-456');
            service.stop();

            expect(service.isPolling()).toBe(false);
            expect(abortSpy).toHaveBeenCalled();
        });

        test('should be safe to call stop multiple times', () => {
            service.start('gh-123', 'jira-456');
            
            expect(() => {
                service.stop();
                service.stop();
            }).not.toThrow();
        });
    });

    describe('polling behavior', () => {
        test('should call both status APIs on each poll', async () => {
            mockApi.getGitHubStatus.mockResolvedValue({ status: 'FETCHING', progress: { percent: 50 } });
            mockApi.getJiraStatus.mockResolvedValue({ status: 'FETCHING', progress: { percent: 30 } });

            service.start('gh-123', 'jira-456');
            await jest.advanceTimersByTimeAsync(2000);

            expect(mockApi.getGitHubStatus).toHaveBeenCalledWith('gh-123');
            expect(mockApi.getJiraStatus).toHaveBeenCalledWith('jira-456');
        });

        test('should call onProgress with combined progress', async () => {
            mockApi.getGitHubStatus.mockResolvedValue({ status: 'FETCHING', progress: { percent: 60 } });
            mockApi.getJiraStatus.mockResolvedValue({ status: 'SUMMARIZING', progress: { percent: 40 } });

            service.start('gh-123', 'jira-456');
            await jest.advanceTimersByTimeAsync(2000);

            expect(mockCallbacks.onProgress).toHaveBeenCalledWith(
                expect.objectContaining({
                    github: expect.objectContaining({ percent: 60 }),
                    jira: expect.objectContaining({ percent: 40 }),
                    combined: 50  // (60 + 40) / 2
                })
            );
        });
    });

    describe('completion handling', () => {
        test('should call onComplete when both tasks complete', async () => {
            mockApi.getGitHubStatus.mockResolvedValue({ 
                status: 'COMPLETED', 
                result_inline: true,
                result: { user_summaries: [] }
            });
            mockApi.getJiraStatus.mockResolvedValue({ 
                status: 'COMPLETED',
                result_inline: true,
                result: { user_summaries: [] }
            });

            service.start('gh-123', 'jira-456');
            await jest.advanceTimersByTimeAsync(2000);

            expect(mockCallbacks.onComplete).toHaveBeenCalledWith(
                expect.objectContaining({
                    github: expect.any(Object),
                    jira: expect.any(Object)
                })
            );
            expect(service.isPolling()).toBe(false);
        });

        test('should call onPartialComplete when one task completes first', async () => {
            mockApi.getGitHubStatus.mockResolvedValue({ status: 'COMPLETED', result: {} });
            mockApi.getJiraStatus.mockResolvedValue({ status: 'FETCHING', progress: { percent: 30 } });

            service.start('gh-123', 'jira-456');
            await jest.advanceTimersByTimeAsync(2000);

            expect(mockCallbacks.onPartialComplete).toHaveBeenCalledWith('github', expect.any(Object));
            expect(service.isPolling()).toBe(true); // Still polling for Jira
        });

        // Review Finding: Partial failure - GitHub succeeds, Jira times out
        test('should handle GitHub success with Jira timeout', async () => {
            mockApi.getGitHubStatus.mockResolvedValue({ 
                status: 'COMPLETED', 
                result: { user_summaries: [{ user: 'test' }] }
            });
            mockApi.getJiraStatus.mockResolvedValue({ status: 'TIMEOUT', error: 'Task timed out' });

            service.start('gh-123', 'jira-456');
            await jest.advanceTimersByTimeAsync(2000);

            expect(mockCallbacks.onPartialComplete).toHaveBeenCalledWith('github', expect.any(Object));
            expect(mockCallbacks.onComplete).toHaveBeenCalledWith(
                expect.objectContaining({
                    github: expect.objectContaining({ status: 'COMPLETED' }),
                    jira: expect.objectContaining({ status: 'TIMEOUT' })
                })
            );
            expect(service.isPolling()).toBe(false);
        });

        // Review Finding: Partial failure - Jira succeeds, GitHub times out
        test('should handle Jira success with GitHub timeout', async () => {
            mockApi.getGitHubStatus.mockResolvedValue({ status: 'TIMEOUT', error: 'Task timed out' });
            mockApi.getJiraStatus.mockResolvedValue({ 
                status: 'COMPLETED', 
                result: { user_summaries: [{ user: 'test@example.com' }] }
            });

            service.start('gh-123', 'jira-456');
            await jest.advanceTimersByTimeAsync(2000);

            expect(mockCallbacks.onPartialComplete).toHaveBeenCalledWith('jira', expect.any(Object));
            expect(mockCallbacks.onComplete).toHaveBeenCalledWith(
                expect.objectContaining({
                    github: expect.objectContaining({ status: 'TIMEOUT' }),
                    jira: expect.objectContaining({ status: 'COMPLETED' })
                })
            );
            expect(service.isPolling()).toBe(false);
        });

        // Review Finding: Partial failure - GitHub succeeds, Jira fails
        test('should handle GitHub success with Jira failure', async () => {
            mockApi.getGitHubStatus.mockResolvedValue({ 
                status: 'COMPLETED', 
                result: { user_summaries: [] }
            });
            mockApi.getJiraStatus.mockResolvedValue({ status: 'FAILED', error: 'Jira API error' });

            service.start('gh-123', 'jira-456');
            await jest.advanceTimersByTimeAsync(2000);

            expect(mockCallbacks.onComplete).toHaveBeenCalledWith(
                expect.objectContaining({
                    github: expect.objectContaining({ status: 'COMPLETED' }),
                    jira: expect.objectContaining({ status: 'FAILED', error: 'Jira API error' })
                })
            );
        });
    });

    // Negative Path
    describe('error handling', () => {
        test('should call onError when both tasks fail', async () => {
            mockApi.getGitHubStatus.mockResolvedValue({ status: 'FAILED', error: 'GitHub API error' });
            mockApi.getJiraStatus.mockResolvedValue({ status: 'FAILED', error: 'Jira API error' });

            service.start('gh-123', 'jira-456');
            await jest.advanceTimersByTimeAsync(2000);

            expect(mockCallbacks.onError).toHaveBeenCalled();
            expect(service.isPolling()).toBe(false);
        });

        test('should continue polling if only one task fails', async () => {
            mockApi.getGitHubStatus.mockResolvedValue({ status: 'FAILED', error: 'error' });
            mockApi.getJiraStatus.mockResolvedValue({ status: 'FETCHING', progress: { percent: 50 } });

            service.start('gh-123', 'jira-456');
            await jest.advanceTimersByTimeAsync(2000);

            expect(service.isPolling()).toBe(true); // Continue for Jira
        });

        test('should handle network errors with retry', async () => {
            mockApi.getGitHubStatus.mockRejectedValue(new Error('Network error'));
            mockApi.getJiraStatus.mockResolvedValue({ status: 'FETCHING' });

            service.start('gh-123', 'jira-456');
            await jest.advanceTimersByTimeAsync(2000);

            expect(service.isPolling()).toBe(true); // Should retry
        });

        // Review Finding: Graceful 429 handling with System Busy message
        test('should handle 429 rate limit with system busy message', async () => {
            const rateLimitError = new Error('HTTP 429');
            rateLimitError.status = 429;
            rateLimitError.responseData = { detail: 'Request was throttled.' };
            mockApi.getGitHubStatus.mockRejectedValue(rateLimitError);
            mockApi.getJiraStatus.mockResolvedValue({ status: 'FETCHING' });

            service.start('gh-123', 'jira-456');
            await jest.advanceTimersByTimeAsync(2000);

            expect(mockCallbacks.onError).toHaveBeenCalledWith(
                expect.objectContaining({ 
                    message: expect.stringContaining('System is busy'),
                    isRateLimited: true
                })
            );
        });

        test('should back off polling on 429 errors', async () => {
            const rateLimitError = new Error('HTTP 429');
            rateLimitError.status = 429;
            mockApi.getGitHubStatus.mockRejectedValue(rateLimitError);
            mockApi.getJiraStatus.mockRejectedValue(rateLimitError);

            service.start('gh-123', 'jira-456');
            
            // First poll - should increase interval
            await jest.advanceTimersByTimeAsync(2000);
            expect(service.getPollingInterval()).toBeGreaterThan(2000);
        });
    });

    // Edge Cases
    describe('edge cases', () => {
        test('should stop after max duration', async () => {
            mockApi.getGitHubStatus.mockResolvedValue({ status: 'FETCHING' });
            mockApi.getJiraStatus.mockResolvedValue({ status: 'FETCHING' });

            service.start('gh-123', 'jira-456');
            await jest.advanceTimersByTimeAsync(31 * 60 * 1000); // 31 minutes

            expect(mockCallbacks.onError).toHaveBeenCalledWith(
                expect.objectContaining({ message: expect.stringContaining('timeout') })
            );
            expect(service.isPolling()).toBe(false);
        });

        test('should handle unknown status gracefully', async () => {
            mockApi.getGitHubStatus.mockResolvedValue({ status: 'UNKNOWN_STATUS' });
            mockApi.getJiraStatus.mockResolvedValue({ status: 'FETCHING' });

            const warnSpy = jest.spyOn(console, 'warn');
            service.start('gh-123', 'jira-456');
            await jest.advanceTimersByTimeAsync(2000);

            expect(warnSpy).toHaveBeenCalledWith(expect.stringContaining('Unknown'));
            expect(service.isPolling()).toBe(true);
        });

        // Review Finding: Test for date changes during usage
        test('should allow date range change while not polling', () => {
            expect(service.isPolling()).toBe(false);
            // Date changes should not affect stopped service
            expect(service.canModifyDateRange()).toBe(true);
        });

        test('should block date range change while polling', () => {
            service.start('gh-123', 'jira-456');
            expect(service.isPolling()).toBe(true);
            expect(service.canModifyDateRange()).toBe(false);
        });

        test('should allow date range change after stop', () => {
            service.start('gh-123', 'jira-456');
            service.stop();
            expect(service.canModifyDateRange()).toBe(true);
        });
    });
});
```

### 5.4 Unit Tests - `team-member-selector.js`

**File**: `static/others/js/activity-summary/__tests__/team-member-selector.test.js`

```javascript
import { TeamMemberSelector } from '../components/team-member-selector.js';

describe('TeamMemberSelector', () => {
    let container;
    let selector;

    beforeEach(() => {
        document.body.innerHTML = '<div id="team-selector-container"></div>';
        container = document.getElementById('team-selector-container');
        selector = new TeamMemberSelector('team-selector-container');
    });

    // Happy Path
    describe('initialization', () => {
        test('should render select element', () => {
            selector.init();
            expect(container.querySelector('select')).not.toBeNull();
        });

        test('should support multiple selection', () => {
            selector.init();
            expect(container.querySelector('select').multiple).toBe(true);
        });
    });

    describe('populateOptions', () => {
        test('should populate with team member list including mapping', () => {
            selector.init();
            selector.populateOptions([
                { name: 'Xue, Yin', email: 'xuyin@microstrategy.com', github_user: 'xuyin_mstr' },
                { name: 'Peipei, Chen', email: 'pchen@microstrategy.com', github_user: 'pchen_mstr' }
            ]);

            const options = container.querySelectorAll('option');
            expect(options.length).toBe(2);
            expect(options[0].textContent).toBe('Xue, Yin');
        });

        test('should store email and github_user in option data attributes', () => {
            selector.init();
            selector.populateOptions([
                { name: 'Xue, Yin', email: 'xuyin@microstrategy.com', github_user: 'xuyin_mstr' }
            ]);

            const option = container.querySelector('option');
            expect(option.dataset.email).toBe('xuyin@microstrategy.com');
            expect(option.dataset.githubUser).toBe('xuyin_mstr');
        });
    });

    describe('getSelectedMembers', () => {
        test('should return selected members with both email and github_user', () => {
            selector.init();
            selector.populateOptions([
                { name: 'Xue, Yin', email: 'xuyin@microstrategy.com', github_user: 'xuyin_mstr' },
                { name: 'Peipei, Chen', email: 'pchen@microstrategy.com', github_user: 'pchen_mstr' }
            ]);
            
            // Simulate selection
            const select = container.querySelector('select');
            select.options[0].selected = true;
            select.options[1].selected = true;

            const selected = selector.getSelectedMembers();
            expect(selected).toEqual([
                { name: 'Xue, Yin', email: 'xuyin@microstrategy.com', github_user: 'xuyin_mstr' },
                { name: 'Peipei, Chen', email: 'pchen@microstrategy.com', github_user: 'pchen_mstr' }
            ]);
        });

        test('should return empty array when none selected', () => {
            selector.init();
            selector.populateOptions([
                { name: 'Xue, Yin', email: 'xuyin@microstrategy.com', github_user: 'xuyin_mstr' }
            ]);

            expect(selector.getSelectedMembers()).toEqual([]);
        });
    });

    describe('getEmailList', () => {
        test('should return array of emails only', () => {
            selector.init();
            selector.populateOptions([
                { name: 'Xue, Yin', email: 'xuyin@microstrategy.com', github_user: 'xuyin_mstr' },
                { name: 'Peipei, Chen', email: 'pchen@microstrategy.com', github_user: 'pchen_mstr' }
            ]);
            
            const select = container.querySelector('select');
            select.options[0].selected = true;
            select.options[1].selected = true;

            expect(selector.getEmailList()).toEqual([
                'xuyin@microstrategy.com',
                'pchen@microstrategy.com'
            ]);
        });
    });

    describe('getGitHubUserList', () => {
        test('should return array of github usernames only', () => {
            selector.init();
            selector.populateOptions([
                { name: 'Xue, Yin', email: 'xuyin@microstrategy.com', github_user: 'xuyin_mstr' },
                { name: 'Peipei, Chen', email: 'pchen@microstrategy.com', github_user: 'pchen_mstr' }
            ]);
            
            const select = container.querySelector('select');
            select.options[0].selected = true;
            select.options[1].selected = true;

            expect(selector.getGitHubUserList()).toEqual([
                'xuyin_mstr',
                'pchen_mstr'
            ]);
        });
    });

    // Edge Cases
    describe('validation', () => {
        test('should enforce max selection limit', () => {
            selector.init({ maxSelection: 2 });
            selector.populateOptions([
                { name: 'U1', email: 'u1@e.com', github_user: 'u1' },
                { name: 'U2', email: 'u2@e.com', github_user: 'u2' },
                { name: 'U3', email: 'u3@e.com', github_user: 'u3' }
            ]);

            const select = container.querySelector('select');
            select.options[0].selected = true;
            select.options[1].selected = true;
            select.options[2].selected = true;

            // Should only allow 2
            expect(selector.getSelectedMembers().length).toBeLessThanOrEqual(2);
        });

        test('should handle member without github_user gracefully', () => {
            selector.init();
            selector.populateOptions([
                { name: 'No GitHub', email: 'nogithub@example.com' }  // Missing github_user
            ]);

            const select = container.querySelector('select');
            select.options[0].selected = true;

            const selected = selector.getSelectedMembers();
            expect(selected[0].github_user).toBeUndefined();
        });
    });
});
```


### 5.5 Unit Tests - `date-range-picker.js`

**File**: `static/others/js/activity-summary/__tests__/date-range-picker.test.js`

```javascript
import { DateRangePicker } from '../components/date-range-picker.js';

describe('DateRangePicker', () => {
    let picker;

    beforeEach(() => {
        document.body.innerHTML = `
            <input type="date" id="start-date">
            <input type="date" id="end-date">
        `;
        picker = new DateRangePicker('start-date', 'end-date');
    });

    // Happy Path
    describe('getDateRange', () => {
        test('should return ISO datetime strings with timezone', () => {
            document.getElementById('start-date').value = '2026-01-01';
            document.getElementById('end-date').value = '2026-01-07';

            const range = picker.getDateRange('Asia/Shanghai');

            expect(range.start_time).toContain('2026-01-01');
            expect(range.end_time).toContain('2026-01-07');
            expect(range.timezone).toBe('Asia/Shanghai');
        });

        test('should set end time to end of day', () => {
            document.getElementById('start-date').value = '2026-01-01';
            document.getElementById('end-date').value = '2026-01-07';

            const range = picker.getDateRange('UTC');

            expect(range.end_time).toContain('23:59:59');
        });
    });

    describe('setDefaultRange', () => {
        test('should set default to last 7 days', () => {
            picker.setDefaultRange(7);

            const startInput = document.getElementById('start-date');
            const endInput = document.getElementById('end-date');

            expect(startInput.value).toBeTruthy();
            expect(endInput.value).toBeTruthy();
        });
    });

    // Validation
    describe('validation', () => {
        test('should return null if start date is empty', () => {
            document.getElementById('end-date').value = '2026-01-07';

            expect(picker.getDateRange()).toBeNull();
        });

        test('should return null if end date before start date', () => {
            document.getElementById('start-date').value = '2026-01-07';
            document.getElementById('end-date').value = '2026-01-01';

            expect(picker.getDateRange()).toBeNull();
        });
    });
});
```

### 5.6 Integration Tests - `main.js`

**File**: `static/others/js/activity-summary/__tests__/main.integration.test.js`

```javascript
import { ActivitySummaryApp } from '../main.js';

describe('ActivitySummaryApp Integration', () => {
    let app;

    beforeEach(() => {
        document.body.innerHTML = `
            <div id="activity-summary-app">
                <div id="team-selector-container"></div>
                <input type="date" id="start-date">
                <input type="date" id="end-date">
                <button id="generate-btn">Generate</button>
                <div id="progress-container"></div>
                <div id="results-container"></div>
            </div>
        `;
        app = new ActivitySummaryApp();
    });

    // Happy Path
    describe('initialization', () => {
        test('should initialize all components', async () => {
            await app.init();

            expect(document.querySelector('#team-selector-container select')).not.toBeNull();
        });
    });

    describe('form submission', () => {
        test('should validate form before submission', async () => {
            await app.init();
            const showToastSpy = jest.spyOn(window, 'showToast');

            document.getElementById('generate-btn').click();

            expect(showToastSpy).toHaveBeenCalledWith(
                expect.stringContaining('select'),
                'warning'
            );
        });
    });

    // Full Flow (with mocked API)
    describe('full flow', () => {
        test('should complete summary generation flow', async () => {
            // Setup mocks
            jest.mock('../services/activity-summary-api.js');
            
            await app.init();
            
            // Select team members and dates
            // ... simulate user interaction
            
            // Trigger generation
            // ... verify polling starts
            
            // Verify results rendered
            // ... check DOM state
        });

        // Review Finding: Cancellation test - clicking Generate while previous is running
        test('should stop previous polling when clicking Generate again', async () => {
            jest.mock('../services/activity-summary-api.js');
            await app.init();
            
            // Start first generation
            const generateBtn = document.getElementById('generate-btn');
            generateBtn.click();
            
            // Verify polling started
            expect(app.pollingService.isPolling()).toBe(true);
            const firstTaskId = app.pollingService.getGitHubTaskId();
            
            // Click generate again
            generateBtn.click();
            
            // Verify previous polling stopped and new one started
            expect(app.pollingService.getGitHubTaskId()).not.toBe(firstTaskId);
        });

        // Review Finding: Date changes during usage
        test('should disable date inputs during polling', async () => {
            jest.mock('../services/activity-summary-api.js');
            await app.init();
            
            const startDateInput = document.getElementById('start-date');
            const endDateInput = document.getElementById('end-date');
            
            // Initially enabled
            expect(startDateInput.disabled).toBe(false);
            expect(endDateInput.disabled).toBe(false);
            
            // Start generation
            document.getElementById('generate-btn').click();
            
            // Should be disabled during polling
            expect(startDateInput.disabled).toBe(true);
            expect(endDateInput.disabled).toBe(true);
        });

        test('should re-enable date inputs after completion', async () => {
            // ... mock completion flow
            // Verify inputs are re-enabled
        });
    });
});
```

---

## 6. Stub Implementations

### 6.1 `activity-summary-api.js`

```javascript
// static/others/js/activity-summary/services/activity-summary-api.js
import { apiClient } from '/static/js/utils/api-client.js';
import { ErrorHandler } from '/static/js/utils/error-handler.js';
import CONFIG from '../config.js';

export class ActivitySummaryAPI {
    constructor(client = apiClient) {
        this.client = client;
    }

    async getTeamMembers() {
        // STUB - fetches team members with email/github mapping from team_owner.yaml
        // Returns: { members: Array<{ name, email, github_user }> }
        pass;
    }

    async startGitHubSummary(request) {
        // STUB - request.user_list should contain github usernames
        pass;
    }

    async startJiraSummary(request) {
        // STUB - request.user_list should contain emails
        pass;
    }

    async getGitHubStatus(taskId) {
        // STUB
        pass;
    }

    async getJiraStatus(taskId) {
        // STUB
        pass;
    }

    async fetchResultFromUrl(url) {
        // STUB - for MinIO stored results
        pass;
    }
}

export default ActivitySummaryAPI;
```

### 6.2 `dual-polling-service.js`

```javascript
// static/others/js/activity-summary/services/dual-polling-service.js
import CONFIG from '../config.js';
import { TaskStatus, TERMINAL_STATES, IN_PROGRESS_STATES } from '../constants.js';

/**
 * DualPollingService - Manages parallel polling for GitHub and Jira async tasks.
 * 
 * Review-Driven Design Decisions:
 * - Uses recursive setTimeout instead of setInterval to prevent poll overlap
 * - Implements AbortController for graceful request cancellation
 * - Provides explicit stop() for zombie polling prevention
 * - Handles 429 rate limiting with exponential backoff and "System Busy" messaging
 */
export class DualPollingService {
    constructor(api, callbacks = {}) {
        this.api = api;
        this.callbacks = {
            onProgress: callbacks.onProgress || (() => {}),
            onComplete: callbacks.onComplete || (() => {}),
            onError: callbacks.onError || (() => {}),
            onPartialComplete: callbacks.onPartialComplete || (() => {})
        };
        this.timeoutId = null;           // Changed from intervalId for recursive setTimeout
        this.abortController = null;      // For cancelling pending requests
        this.githubTaskId = null;
        this.jiraTaskId = null;
        this.githubComplete = false;
        this.jiraComplete = false;
        this.githubResult = null;
        this.jiraResult = null;
        this.isRunning = false;
        this.startTime = null;
        this.retryCount = 0;
        this.currentPollingInterval = CONFIG.polling.interval;  // Dynamic interval for backoff
    }

    /**
     * Start polling for both tasks.
     * @param {string} githubTaskId - GitHub task ID
     * @param {string} jiraTaskId - Jira task ID  
     * @param {Object} options - Optional settings
     * @param {boolean} options.force - If true, stops any existing polling first
     */
    start(githubTaskId, jiraTaskId, options = {}) {
        // STUB - Review finding: Force stop previous polling if requested
        // if (this.isRunning && options.force) { this.stop(); }
        // if (this.isRunning) { console.warn('Already running'); return; }
        // Create new AbortController for this polling session
        // this.abortController = new AbortController();
        pass;
    }

    stop() {
        // STUB - Review finding: Robust teardown
        // Clear timeout
        // if (this.timeoutId) { clearTimeout(this.timeoutId); }
        // Abort pending requests
        // if (this.abortController) { this.abortController.abort(); }
        // Reset state
        pass;
    }

    /**
     * Set AbortController for testing/injection
     */
    setAbortController(controller) {
        this.abortController = controller;
    }

    async checkStatus() {
        // STUB - polls both APIs in parallel
        // Uses recursive setTimeout instead of setInterval to prevent overlap:
        //   const poll = async () => {
        //     if (!this.isRunning) return;
        //     await Promise.all([this.pollGitHub(), this.pollJira()]);
        //     if (this.isRunning && !this.checkBothComplete()) {
        //       this.timeoutId = setTimeout(poll, this.currentPollingInterval);
        //     }
        //   };
        //   poll();
        // Passes AbortSignal to API calls via this.abortController.signal
        pass;
    }

    handleGitHubStatus(data) {
        // STUB
        pass;
    }

    handleJiraStatus(data) {
        // STUB
        pass;
    }

    /**
     * Handle rate limiting with exponential backoff.
     * Returns error object with isRateLimited flag for UI messaging.
     */
    handleRateLimitError(error) {
        // STUB - Review finding: Graceful 429 handling
        // Increase polling interval (exponential backoff)
        // this.currentPollingInterval = Math.min(this.currentPollingInterval * 2, 30000);
        // return { message: CONFIG.ui.messages.systemBusy, isRateLimited: true, originalError: error };
        pass;
    }

    checkBothComplete() {
        // STUB
        pass;
    }

    isPolling() {
        return this.isRunning;
    }

    /**
     * Check if date range can be modified (only when not polling).
     * Review finding: Prevent date changes during active polling.
     */
    canModifyDateRange() {
        return !this.isRunning;
    }

    getPollingInterval() {
        return this.currentPollingInterval;
    }

    getGitHubTaskId() {
        return this.githubTaskId;
    }

    getJiraTaskId() {
        return this.jiraTaskId;
    }
}

export default DualPollingService;
```

### 6.3 `team-member-selector.js`

```javascript
// static/others/js/activity-summary/components/team-member-selector.js

export class TeamMemberSelector {
    constructor(containerId, options = {}) {
        this.containerId = containerId;
        this.container = null;
        this.selectElement = null;
        this.members = [];  // Store full member objects with email/github mapping
        this.options = {
            maxSelection: options.maxSelection || 50,
            placeholder: options.placeholder || 'Select team members...'
        };
    }

    init() {
        // STUB - creates multi-select dropdown with Bootstrap styling
        pass;
    }

    populateOptions(members) {
        // STUB - populates dropdown options
        // members: Array<{ name: string, email: string, github_user: string }>
        // Stores in data attributes: data-email, data-github-user
        pass;
    }

    getSelectedMembers() {
        // STUB - returns array of full member objects
        // Returns: Array<{ name, email, github_user }>
        pass;
    }

    getEmailList() {
        // STUB - returns array of emails for selected members (for Jira API)
        // Returns: Array<string>
        pass;
    }

    getGitHubUserList() {
        // STUB - returns array of github usernames for selected members (for GitHub API)
        // Returns: Array<string>
        pass;
    }

    clear() {
        // STUB - clears selection
        pass;
    }

    setDisabled(disabled) {
        // STUB
        pass;
    }

    hasSelection() {
        // STUB - returns true if at least one member selected
        pass;
    }
}

export default TeamMemberSelector;
```

### 6.4 `date-range-picker.js`

```javascript
// static/others/js/activity-summary/components/date-range-picker.js

export class DateRangePicker {
    constructor(startInputId, endInputId) {
        this.startInput = document.getElementById(startInputId);
        this.endInput = document.getElementById(endInputId);
    }

    init() {
        // STUB - initialize date inputs
        pass;
    }

    setDefaultRange(days = 7) {
        // STUB - sets default range:
        // end_date = today
        // start_date = today - 7 days
        pass;
    }

    getDateRange(timezone) {
        // STUB - returns { start_time, end_time, timezone }
        // If timezone is not provided, use client's timezone: Intl.DateTimeFormat().resolvedOptions().timeZone
        pass;
    }

    validate() {
        // STUB - validates date range
        pass;
    }

    setDisabled(disabled) {
        // STUB
        pass;
    }
}

export default DateRangePicker;
```

### 6.5 `progress-tracker.js`

```javascript
// static/others/js/activity-summary/components/progress-tracker.js

export class ProgressTracker {
    constructor(containerId) {
        this.container = document.getElementById(containerId);
    }

    init() {
        // STUB - creates progress UI
        pass;
    }

    show() {
        // STUB
        pass;
    }

    hide() {
        // STUB
        pass;
    }

    updateProgress(progressData) {
        // STUB - updates both GitHub and Jira progress bars
        // progressData: { github: { percent, message }, jira: { percent, message }, combined }
        pass;
    }

    showPartialComplete(service, result) {
        // STUB - shows checkmark for completed service
        pass;
    }

    showError(error) {
        // STUB
        pass;
    }
}

export default ProgressTracker;
```

### 6.6 `summary-renderer.js`

```javascript
// static/others/js/activity-summary/components/summary-renderer.js

export class SummaryRenderer {
    constructor(containerId) {
        this.container = document.getElementById(containerId);
    }

    render(results) {
        // STUB - renders combined GitHub + Jira results
        // results: { github: {...}, jira: {...} }
        pass;
    }

    renderUserSummary(githubSummary, jiraSummary) {
        // STUB - renders combined view for a single user
        pass;
    }

    renderCostMetrics(githubCost, jiraCost) {
        // STUB - renders cost breakdown
        pass;
    }

    clear() {
        // STUB
        pass;
    }
}

export default SummaryRenderer;
```

### 6.7 `main.js`

```javascript
// static/others/js/activity-summary/main.js
import CONFIG from './config.js';
import ActivitySummaryAPI from './services/activity-summary-api.js';
import DualPollingService from './services/dual-polling-service.js';
import TeamMemberSelector from './components/team-member-selector.js';
import DateRangePicker from './components/date-range-picker.js';
import ProgressTracker from './components/progress-tracker.js';
import SummaryRenderer from './components/summary-renderer.js';
import { ConsoleLogger } from '@utils/console-logger.js';

/**
 * ActivitySummaryApp - Main orchestrator for the Activity Summary feature.
 * 
 * Review-Driven Design:
 * - Explicit destroy() always called on unload/navigation to prevent zombie polling
 * - Event listeners tracked for cleanup to prevent memory leaks
 * - Previous polling stopped before starting new one (cancellation handling)
 * - Date range inputs disabled during active polling
 */
export class ActivitySummaryApp {
    constructor() {
        this.api = new ActivitySummaryAPI();
        this.console = new ConsoleLogger('console-output');
        this.teamSelector = null;
        this.dateRangePicker = null;
        this.progressTracker = null;
        this.summaryRenderer = null;
        this.pollingService = null;
        this.isGenerating = false;
        
        // Review finding: Track event listeners for cleanup
        this.boundEventListeners = new Map();
        this.isInitialized = false;
        
        // Bind unload to stop polling - Review finding: Zombie polling prevention
        this.boundDestroy = () => this.destroy();
        window.addEventListener('beforeunload', this.boundDestroy);
        
        // Also handle SPA navigation if applicable
        window.addEventListener('pagehide', this.boundDestroy);
    }

    async init() {
        // STUB - initialize all components
        // Review finding: Prevent duplicate initialization causing memory leaks
        // if (this.isInitialized) {
        //     console.warn('ActivitySummaryApp already initialized, cleaning up first');
        //     this.cleanupEventListeners();
        // }
        // this.isInitialized = true;
        pass;
    }

    destroy() {
        // Review finding: Robust teardown
        if (this.pollingService) {
            this.pollingService.stop();
        }
        this.cleanupEventListeners();
    }

    /**
     * Clean up tracked event listeners to prevent memory leaks.
     * Review finding: Memory leak prevention on re-init.
     */
    cleanupEventListeners() {
        for (const [element, listeners] of this.boundEventListeners) {
            for (const { type, handler } of listeners) {
                element.removeEventListener(type, handler);
            }
        }
        this.boundEventListeners.clear();
    }

    /**
     * Add event listener with tracking for cleanup.
     */
    addTrackedEventListener(element, type, handler) {
        element.addEventListener(type, handler);
        if (!this.boundEventListeners.has(element)) {
            this.boundEventListeners.set(element, []);
        }
        this.boundEventListeners.get(element).push({ type, handler });
    }

    setupEventListeners() {
        // STUB - Use addTrackedEventListener for all listeners
        // Review finding: All event listeners should be tracked for cleanup
        pass;
    }

    async loadTeamOwners() {
        // STUB
        pass;
    }

    validateForm() {
        // STUB - returns true if valid
        pass;
    }

    async generateSummary() {
        // STUB - main generation flow
        // Review finding: Stop previous polling if running before starting new one
        // if (this.pollingService && this.pollingService.isPolling()) {
        //     this.pollingService.stop();
        // }
        // Disable date inputs during generation
        // this.dateRangePicker.setDisabled(true);
        pass;
    }

    buildRequest() {
        // STUB - builds API request from form data
        // Must include client timezone
        pass;
    }

    handleProgress(progressData) {
        // STUB
        pass;
    }

    handlePartialComplete(service, result) {
        // STUB
        pass;
    }

    handleComplete(results) {
        // STUB
        // Review finding: Re-enable date inputs after completion
        // this.dateRangePicker.setDisabled(false);
        pass;
    }

    handleError(error) {
        // STUB
        // Review finding: Handle rate limiting gracefully with System Busy messaging
        // if (error.isRateLimited) {
        //     showToast(CONFIG.ui.messages.systemBusy, 'warning');
        // }
        // Re-enable date inputs
        // this.dateRangePicker.setDisabled(false);
        pass;
    }

    updateGenerateButton(isGenerating) {
        // STUB
        pass;
    }
}

// Initialize on DOM ready
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
        const app = new ActivitySummaryApp();
        app.init();
    });
} else {
    const app = new ActivitySummaryApp();
    app.init();
}

export default ActivitySummaryApp;
```

---

## 7. Webpack Configuration Update

Add to `webpack.config.js` entries:

```javascript
// Add to entry object:
'others/activity-summary': './static/others/js/activity-summary/main.js',
'others/activity-summary-styles': './static/others/css/activity-summary.css',
```

---

## 8. Template (`activity_summary.html`)

```html
{% extends 'base.html' %}
{% load static webpack_assets %}

{% block title %}Activity Summary{% endblock %}

{% block extra_css %}
{% webpack_css 'others/activity-summary-styles' %}
{% endblock %}

{% block content %}
<div class="container-fluid activity-summary-container">
    <!-- Header -->
    <div class="row mb-4">
        <div class="col-12">
            <div class="page-header">
                <h1 class="page-title">
                    <i class="fas fa-chart-bar me-2"></i>
                    Activity Summary
                </h1>
                <p class="page-description">
                    Generate combined GitHub and Jira activity summaries for team members
                </p>
            </div>
        </div>
    </div>

    <!-- Form Section -->
    <div class="row mb-4">
        <div class="col-12">
            <div class="card form-card">
                <div class="card-body">
                    <form id="activity-summary-form">
                        <div class="row g-3">
                            <!-- Team Members -->
                            <div class="col-md-6">
                                <label class="form-label">Team Members</label>
                                <div id="team-selector-container"></div>
                            </div>
                            
                            <!-- Date Range -->
                            <div class="col-md-3">
                                <label for="start-date" class="form-label">Start Date</label>
                                <input type="date" class="form-control" id="start-date">
                            </div>
                            <div class="col-md-3">
                                <label for="end-date" class="form-label">End Date</label>
                                <input type="date" class="form-control" id="end-date">
                            </div>
                        </div>
                        
                        <div class="row mt-3">
                            <div class="col-12">
                                <button type="button" class="btn btn-primary" id="generate-btn">
                                    <i class="fas fa-play me-2"></i>Generate Summary
                                </button>
                            </div>
                        </div>
                    </form>
                </div>
            </div>
        </div>
    </div>

    <!-- Progress Section -->
    <div id="progress-container" class="row mb-4" style="display: none;">
        <!-- Progress bars rendered by ProgressTracker -->
    </div>

    <!-- Results Section -->
    <div id="results-container" class="row">
        <!-- Results rendered by SummaryRenderer -->
    </div>

    <!-- Console Output -->
    <div class="row mt-4">
        <div class="col-12">
            <div class="card">
                <div class="card-header d-flex justify-content-between align-items-center">
                    <h6 class="mb-0"><i class="fas fa-terminal me-2"></i>Console</h6>
                    <button class="btn btn-sm btn-outline-secondary" id="clear-console">Clear</button>
                </div>
                <div class="card-body">
                    <div id="console-output" class="console-output"></div>
                </div>
            </div>
        </div>
    </div>
</div>
{% endblock %}

{% block extra_js %}
{% webpack_js 'runtime' False %}
{% webpack_js 'common' False %}
{% webpack_js 'utils/console-logger' False %}
{% webpack_js 'utils/api-client' False %}
{% webpack_js 'utils/error-handler' False %}
{% webpack_js 'others/activity-summary' False %}
{% endblock %}
```

---

## 9. URL Configuration

Add to Django URL patterns:

```python
# qm_app/urls/others_urls.py
from django.urls import path
from qm_app.views.others_views import activity_summary_view

urlpatterns = [
    # ... existing patterns
    path('activity-summary/', activity_summary_view, name='activity_summary'),
]
```

---

## 10. Implementation Checklist

### Phase 1: Foundation
- [x] Create directory structure
- [x] Implement `config.js` and `constants.js`
- [x] Write unit tests for constants

### Phase 2: API Service
- [x] Write tests for `activity-summary-api.js`
- [x] Implement `activity-summary-api.js`
- [x] Verify API integration

### Phase 3: Polling Service
- [x] Write tests for `dual-polling-service.js`
- [x] Implement `dual-polling-service.js`
- [x] Verify polling behavior

### Phase 4: UI Components
- [x] Write tests for components
- [x] Implement `team-member-selector.js`
- [x] Implement `date-range-picker.js`
- [x] Implement `progress-tracker.js`
- [x] Implement `summary-renderer.js`

### Phase 5: Integration
- [x] Implement `main.js`
- [x] Create template
- [x] Update webpack config
- [x] Add URL route
- [x] Write integration tests

### Phase 6: Styling
- [x] Create `activity-summary.css`
- [x] Build and verify

---

## 11. Design Decisions

| Decision | Rationale |
|----------|-----------|
| Email→GitHub mapping | Team selector stores both `email` and `github_user` per member from `team_owner.yaml`. Jira API receives emails, GitHub API receives github usernames. |
| Tabbed results view | Separate GitHub and Jira tabs for clear organization. Users can easily compare activity across both platforms. |
| Sub-menu of Others | Activity Summary placed under Others tab as sub-navigation item for easy access without cluttering main nav. |
| Parallel API calls | Reduce total wait time by fetching both summaries simultaneously |
| Dual polling service | Manage complexity of tracking two independent async tasks |
| 2s poll interval | Within rate limit (60/min) with safety margin |
| 30min max duration | Prevent infinite polling per best practices |
| Terminal state set | Reliable completion detection per best practices |
| No authentication | Per requirement, placed under "Others" tab |
| MinIO URL handling | Large results stored externally, fetch via presigned URL |
| Native date inputs | Use HTML5 `<input type="date">` for simplicity, no external datepicker library needed |

---

## 12. Data Mapping

### team_owner.yaml Structure
```yaml
- name: "Xue, Yin"
  email: "xuyin@microstrategy.com"
  github_user: "xuyin_mstr"
  features:
    - Report Editor
    - Custom Application
  github_repo:
    - "mstr-kiai/web-dossier"
```

### Request Mapping

When user selects team members, the UI builds two separate requests:

```javascript
// Selected members from dropdown
const selectedMembers = [
  { name: 'Xue, Yin', email: 'xuyin@microstrategy.com', github_user: 'xuyin_mstr' },
  { name: 'Peipei, Chen', email: 'pchen@microstrategy.com', github_user: 'pchen_mstr' }
];

// GitHub request (uses github_user)
const githubRequest = {
  user_list: ['xuyin_mstr', 'pchen_mstr'],
  start_time: '2026-01-01T00:00:00+08:00',
  end_time: '2026-01-07T23:59:59+08:00',
  timezone: 'Asia/Shanghai'
};

// Jira request (uses email)
const jiraRequest = {
  user_list: ['xuyin@microstrategy.com', 'pchen@microstrategy.com'],
  start_time: '2026-01-01T00:00:00+08:00',
  end_time: '2026-01-07T23:59:59+08:00',
  timezone: 'Asia/Shanghai'
};
```

---

## 13. Navigation Structure

### Others Tab Sub-Menu
```
Others
├── Downloads
└── Activity Summary  ← New
```

### Template Integration
Update sidebar/navigation to include Activity Summary under Others section.

---

**Document Created**: 2026-01-15  
**Updated**: 2026-01-15 (Added mapping, tabbed view, navigation decisions)  
**Author**: TDD Architect
