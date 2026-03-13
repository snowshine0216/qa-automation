// static/others/js/activity-summary/__tests__/constants.test.js
/**
 * Unit tests for constants.js
 * Design Reference: ACTIVITY_SUMMARY_UI_TDD_PLAN.md Section 5.1
 */

import { 
    TaskStatus, 
    TERMINAL_STATES, 
    IN_PROGRESS_STATES,
    isTerminalState,
    isInProgressState,
    getStatusMessage
} from '../constants.js';

describe('TaskStatus Constants', () => {
    // Happy Path
    test('should define all expected task statuses', () => {
        expect(TaskStatus.PENDING).toBe('PENDING');
        expect(TaskStatus.STARTED).toBe('STARTED');
        expect(TaskStatus.FETCHING).toBe('FETCHING');
        expect(TaskStatus.SUMMARIZING).toBe('SUMMARIZING');
        expect(TaskStatus.AGGREGATING).toBe('AGGREGATING');
        expect(TaskStatus.COMPLETED).toBe('COMPLETED');
        expect(TaskStatus.FAILED).toBe('FAILED');
        expect(TaskStatus.TIMEOUT).toBe('TIMEOUT');
        expect(TaskStatus.CANCELLED).toBe('CANCELLED');
    });

    test('TaskStatus should be frozen/immutable', () => {
        expect(Object.isFrozen(TaskStatus)).toBe(true);
    });

    test('TERMINAL_STATES should contain completion states', () => {
        expect(TERMINAL_STATES.has('COMPLETED')).toBe(true);
        expect(TERMINAL_STATES.has('FAILED')).toBe(true);
        expect(TERMINAL_STATES.has('TIMEOUT')).toBe(true);
    });

    test('TERMINAL_STATES should not contain in-progress states', () => {
        expect(TERMINAL_STATES.has('PENDING')).toBe(false);
        expect(TERMINAL_STATES.has('FETCHING')).toBe(false);
        expect(TERMINAL_STATES.has('SUMMARIZING')).toBe(false);
    });

    test('IN_PROGRESS_STATES should contain running states', () => {
        expect(IN_PROGRESS_STATES.has('PENDING')).toBe(true);
        expect(IN_PROGRESS_STATES.has('STARTED')).toBe(true);
        expect(IN_PROGRESS_STATES.has('FETCHING')).toBe(true);
        expect(IN_PROGRESS_STATES.has('SUMMARIZING')).toBe(true);
        expect(IN_PROGRESS_STATES.has('AGGREGATING')).toBe(true);
    });

    test('IN_PROGRESS_STATES should not contain terminal states', () => {
        expect(IN_PROGRESS_STATES.has('COMPLETED')).toBe(false);
        expect(IN_PROGRESS_STATES.has('FAILED')).toBe(false);
        expect(IN_PROGRESS_STATES.has('TIMEOUT')).toBe(false);
    });

    // Edge Cases
    test('TERMINAL_STATES and IN_PROGRESS_STATES should not overlap', () => {
        for (const state of TERMINAL_STATES) {
            expect(IN_PROGRESS_STATES.has(state)).toBe(false);
        }
        for (const state of IN_PROGRESS_STATES) {
            expect(TERMINAL_STATES.has(state)).toBe(false);
        }
    });
});

describe('isTerminalState', () => {
    test('should return true for terminal states', () => {
        expect(isTerminalState(TaskStatus.COMPLETED)).toBe(true);
        expect(isTerminalState(TaskStatus.FAILED)).toBe(true);
        expect(isTerminalState(TaskStatus.TIMEOUT)).toBe(true);
    });

    test('should return false for in-progress states', () => {
        expect(isTerminalState(TaskStatus.PENDING)).toBe(false);
        expect(isTerminalState(TaskStatus.FETCHING)).toBe(false);
        expect(isTerminalState(TaskStatus.SUMMARIZING)).toBe(false);
    });

    test('should return false for unknown states', () => {
        expect(isTerminalState('UNKNOWN')).toBe(false);
        expect(isTerminalState(null)).toBe(false);
        expect(isTerminalState(undefined)).toBe(false);
    });
});

describe('isInProgressState', () => {
    test('should return true for in-progress states', () => {
        expect(isInProgressState(TaskStatus.PENDING)).toBe(true);
        expect(isInProgressState(TaskStatus.STARTED)).toBe(true);
        expect(isInProgressState(TaskStatus.FETCHING)).toBe(true);
        expect(isInProgressState(TaskStatus.SUMMARIZING)).toBe(true);
        expect(isInProgressState(TaskStatus.AGGREGATING)).toBe(true);
    });

    test('should return false for terminal states', () => {
        expect(isInProgressState(TaskStatus.COMPLETED)).toBe(false);
        expect(isInProgressState(TaskStatus.FAILED)).toBe(false);
        expect(isInProgressState(TaskStatus.TIMEOUT)).toBe(false);
    });
});

describe('getStatusMessage', () => {
    test('should return human-readable messages for all statuses', () => {
        expect(getStatusMessage(TaskStatus.PENDING)).toBe('Waiting to start...');
        expect(getStatusMessage(TaskStatus.COMPLETED)).toBe('Completed');
        expect(getStatusMessage(TaskStatus.FAILED)).toBe('Failed');
        expect(getStatusMessage(TaskStatus.TIMEOUT)).toBe('Timed out');
    });

    test('should return "Unknown status" for unknown states', () => {
        expect(getStatusMessage('UNKNOWN')).toBe('Unknown status');
    });
});
