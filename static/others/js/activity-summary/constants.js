// static/others/js/activity-summary/constants.js
/**
 * Task status constants following ASYNC_POLLING_BEST_PRACTICES.md
 * Design Reference: ACTIVITY_SUMMARY_UI_TDD_PLAN.md Section 4
 */

export const TaskStatus = Object.freeze({
    PENDING: 'PENDING',
    STARTED: 'STARTED', 
    FETCHING: 'FETCHING',
    SUMMARIZING: 'SUMMARIZING',
    AGGREGATING: 'AGGREGATING',
    COMPLETED: 'COMPLETED',
    FAILED: 'FAILED',
    TIMEOUT: 'TIMEOUT',
    CANCELLED: 'CANCELLED'
});

export const TERMINAL_STATES = Object.freeze(new Set([
    TaskStatus.COMPLETED,
    TaskStatus.FAILED,
    TaskStatus.TIMEOUT
]));

export const IN_PROGRESS_STATES = Object.freeze(new Set([
    TaskStatus.PENDING,
    TaskStatus.STARTED,
    TaskStatus.FETCHING,
    TaskStatus.SUMMARIZING,
    TaskStatus.AGGREGATING
]));

/**
 * Get human-readable status message for a task status
 * @param {string} status - Task status constant
 * @returns {string} Human readable status message
 */
export const getStatusMessage = (status) => {
    const messages = {
        [TaskStatus.PENDING]: 'Waiting to start...',
        [TaskStatus.STARTED]: 'Starting task...',
        [TaskStatus.FETCHING]: 'Fetching data...',
        [TaskStatus.SUMMARIZING]: 'Generating summary...',
        [TaskStatus.AGGREGATING]: 'Aggregating results...',
        [TaskStatus.COMPLETED]: 'Completed',
        [TaskStatus.FAILED]: 'Failed',
        [TaskStatus.TIMEOUT]: 'Timed out',
        [TaskStatus.CANCELLED]: 'Cancelled'
    };
    return messages[status] || 'Unknown status';
};

/**
 * Check if a status is a terminal state
 * @param {string} status - Task status to check
 * @returns {boolean} True if terminal state
 */
export const isTerminalState = (status) => TERMINAL_STATES.has(status);

/**
 * Check if a status is an in-progress state
 * @param {string} status - Task status to check
 * @returns {boolean} True if in-progress state
 */
export const isInProgressState = (status) => IN_PROGRESS_STATES.has(status);
