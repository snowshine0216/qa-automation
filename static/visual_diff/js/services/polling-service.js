/**
 * Polling Service
 * Handles periodic status checks for running tasks
 */

import CONFIG from '../config.js';
import VisualDiffAPI from './visual-diff-api.js';

export class PollingService {
    constructor(callbacks = {}) {
        this.api = new VisualDiffAPI();
        this.callbacks = {
            onComplete: callbacks.onComplete || (() => { }),
            onError: callbacks.onError || (() => { }),
            onProgress: callbacks.onProgress || (() => { }),
            onStatusUpdate: callbacks.onStatusUpdate || (() => { })
        };
        this.intervalId = null;
        this.taskId = null;
        this.retryCount = 0;
        this.isRunning = false;
        this.startTime = null;
        // Maximum polling duration: 30 minutes (prevents infinite polling)
        this.maxPollDurationMs = 30 * 60 * 1000;
    }

    /**
     * Start polling for task status
     * @param {string} taskId - Task ID to poll
     */
    start(taskId) {
        if (this.isRunning) {
            console.warn('Polling already running');
            return;
        }

        this.taskId = taskId;
        this.retryCount = 0;
        this.isRunning = true;
        this.startTime = Date.now();

        console.log(`Starting polling for task: ${taskId}`);

        // Start polling immediately
        this.checkStatus();

        // Then poll at regular intervals
        this.intervalId = setInterval(
            () => this.checkStatus(),
            CONFIG.polling.interval
        );
    }

    /**
     * Stop polling
     */
    stop() {
        if (this.intervalId) {
            clearInterval(this.intervalId);
            this.intervalId = null;
        }
        this.isRunning = false;
        console.log('Polling stopped');
    }

    /**
     * Check task status
     */
    async checkStatus() {
        if (!this.taskId) {
            console.error('No task ID set');
            this.stop();
            return;
        }

        // Check maximum poll duration to prevent infinite polling
        if (this.startTime && (Date.now() - this.startTime) > this.maxPollDurationMs) {
            console.error('Maximum polling duration exceeded (30 minutes)');
            this.stop();
            this.callbacks.onError({
                status: 'failed',
                error: 'Polling timeout',
                message: 'Analysis timed out after 30 minutes. Please check the task status manually or try again.'
            });
            return;
        }

        try {
            const data = await this.api.getTaskStatus(this.taskId);

            // Reset retry count on successful response
            this.retryCount = 0;

            // Handle different statuses
            // Terminal states: completed, SUCCESS, failed, FAILURE
            if (data.status === 'completed' || data.status === 'SUCCESS') {
                this.stop();
                // Only call onComplete - no need for status update on completion
                // to avoid potential double rendering with partial data
                this.callbacks.onComplete(data);
            } else if (data.status === 'failed' || data.status === 'FAILURE') {
                this.stop();
                this.callbacks.onError(data);
            } else if (data.status === 'running' || data.status === 'PENDING' || data.status === 'pending') {
                // In-progress states: running, PENDING, pending
                // Call status update callback for running tasks only
                this.callbacks.onStatusUpdate(data);
                // Update progress if available
                if (data.progress !== undefined) {
                    this.callbacks.onProgress(data.progress);
                }
            } else {
                // Unknown status - treat as in-progress but log warning
                // This prevents silent failures where polling continues indefinitely
                // without any feedback to the user
                console.warn(`Unknown task status received: ${data.status}. Continuing to poll...`);
                this.callbacks.onStatusUpdate({
                    ...data,
                    message: data.message || `Task status: ${data.status}`
                });
            }

        } catch (error) {
            this.retryCount++;

            console.error(`Polling error (attempt ${this.retryCount}):`, error);

            // Stop polling if max retries exceeded
            if (this.retryCount >= CONFIG.polling.maxRetries) {
                console.error('Max polling retries exceeded');
                this.stop();
                this.callbacks.onError({
                    status: 'failed',
                    error: 'Max polling retries exceeded',
                    message: 'Unable to get task status. Please try again.'
                });
            }
        }
    }

    /**
     * Check if polling is currently running
     * @returns {boolean}
     */
    isPolling() {
        return this.isRunning;
    }

    /**
     * Get current task ID
     * @returns {string|null}
     */
    getCurrentTaskId() {
        return this.taskId;
    }
}

export default PollingService;
