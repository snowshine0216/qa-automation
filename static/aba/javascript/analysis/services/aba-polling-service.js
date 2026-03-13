/**
 * ABA Polling Service
 * Handles periodic status checks for long-running ABA tasks
 */

import CONFIG from '../config.js';

export class ABAPollingService {
    constructor(callbacks = {}) {
        this.callbacks = {
            onProgress: callbacks.onProgress || (() => {}),
            onStageChange: callbacks.onStageChange || (() => {}),
            onLog: callbacks.onLog || (() => {}),
            onComplete: callbacks.onComplete || (() => {}),
            onError: callbacks.onError || (() => {})
        };
        this.intervalId = null;
        this.taskId = null;
        this.isRunning = false;
        this.retryCount = 0;
        this.lastLogIndex = 0;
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
        this.lastLogIndex = 0;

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

        try {
            const response = await fetch(`/aba/api/task/${this.taskId}/status/`);
            const data = await response.json();

            // Reset retry count on successful response
            this.retryCount = 0;

            // Process new log entries
            if (data.logs && data.logs.length > this.lastLogIndex) {
                const newLogs = data.logs.slice(this.lastLogIndex);
                newLogs.forEach(log => this.callbacks.onLog(log));
                this.lastLogIndex = data.logs.length;
            }

            // Update progress
            this.callbacks.onProgress(data.progress, data.message);

            // Check for stage change
            this.callbacks.onStageChange(
                data.stage_number,
                data.total_stages,
                data.current_stage,
                data.message
            );

            // Handle status
            if (data.status === 'completed') {
                this.stop();
                this.callbacks.onComplete(data);
            } else if (data.status === 'failed') {
                this.stop();
                this.callbacks.onError(data);
            }

        } catch (error) {
            this.retryCount++;
            console.error(`Polling error (attempt ${this.retryCount}):`, error);

            if (this.retryCount >= CONFIG.polling.maxRetries) {
                this.stop();
                this.callbacks.onError({
                    status: 'failed',
                    error: 'Max polling retries exceeded',
                    message: 'Unable to get task status. Please try again.'
                });
            }
        }
    }
}

export default ABAPollingService;
