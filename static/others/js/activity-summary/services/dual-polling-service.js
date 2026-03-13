// static/others/js/activity-summary/services/dual-polling-service.js
/**
 * DualPollingService - Manages parallel polling for GitHub and Jira async tasks.
 * 
 * Review-Driven Design Decisions:
 * - Uses recursive setTimeout instead of setInterval to prevent poll overlap
 * - Implements AbortController for graceful request cancellation
 * - Provides explicit stop() for zombie polling prevention
 * - Handles 429 rate limiting with exponential backoff and "System Busy" messaging
 * 
 * Design Reference: ACTIVITY_SUMMARY_UI_TDD_PLAN.md Section 6.2
 */

import { CONFIG } from '../config.js';
import { TaskStatus, TERMINAL_STATES, isTerminalState, getStatusMessage } from '../constants.js';

export class DualPollingService {
    constructor(api, callbacks = {}) {
        this.api = api;
        this.callbacks = {
            onProgress: callbacks.onProgress || (() => {}),
            onComplete: callbacks.onComplete || (() => {}),
            onError: callbacks.onError || (() => {}),
            onPartialComplete: callbacks.onPartialComplete || (() => {})
        };
        this.timeoutId = null;           // For recursive setTimeout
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
        this.currentPollingInterval = CONFIG.polling.interval;
    }

    /**
     * Start polling for both tasks.
     * @param {string} githubTaskId - GitHub task ID
     * @param {string} jiraTaskId - Jira task ID  
     * @param {Object} options - Optional settings
     * @param {boolean} options.force - If true, stops any existing polling first
     */
    start(githubTaskId, jiraTaskId, options = {}) {
        // Force stop previous polling if requested
        if (this.isRunning && options.force) {
            this.stop();
        }

        if (this.isRunning) {
            console.warn('DualPollingService: Already running. Use force option to restart.');
            return;
        }

        // Reset state
        this.githubTaskId = githubTaskId;
        this.jiraTaskId = jiraTaskId;
        this.githubComplete = false;
        this.jiraComplete = false;
        this.githubResult = null;
        this.jiraResult = null;
        this.isRunning = true;
        this.startTime = Date.now();
        this.retryCount = 0;
        this.currentPollingInterval = CONFIG.polling.interval;

        // Create new AbortController for this polling session
        this.abortController = new AbortController();

        // Start polling with recursive setTimeout
        this.scheduleNextPoll();
    }

    /**
     * Stop polling and abort pending requests.
     */
    stop() {
        this.isRunning = false;

        // Clear scheduled timeout
        if (this.timeoutId) {
            clearTimeout(this.timeoutId);
            this.timeoutId = null;
        }

        // Abort pending requests
        if (this.abortController) {
            try {
                this.abortController.abort();
            } catch (e) {
                // Ignore abort errors
            }
            this.abortController = null;
        }
    }

    /**
     * Set AbortController for testing/injection
     */
    setAbortController(controller) {
        this.abortController = controller;
    }

    /**
     * Schedule the next poll using recursive setTimeout
     */
    scheduleNextPoll() {
        if (!this.isRunning) return;

        this.timeoutId = setTimeout(() => this.poll(), this.currentPollingInterval);
    }

    /**
     * Execute a single poll cycle
     */
    async poll() {
        if (!this.isRunning) return;

        // Check max duration
        if (Date.now() - this.startTime > CONFIG.polling.maxDurationMs) {
            this.handleTimeout();
            return;
        }

        try {
            // Poll both APIs in parallel
            const signal = this.abortController?.signal;
            const results = await Promise.allSettled([
                this.githubComplete ? Promise.resolve(null) : this.api.getGitHubStatus(this.githubTaskId, signal),
                this.jiraComplete ? Promise.resolve(null) : this.api.getJiraStatus(this.jiraTaskId, signal)
            ]);

            // Process GitHub result
            const githubResult = results[0];
            if (githubResult.status === 'fulfilled' && githubResult.value) {
                this.handleGitHubStatus(githubResult.value);
            } else if (githubResult.status === 'rejected') {
                this.handleApiError('github', githubResult.reason);
            }

            // Process Jira result
            const jiraResult = results[1];
            if (jiraResult.status === 'fulfilled' && jiraResult.value) {
                this.handleJiraStatus(jiraResult.value);
            } else if (jiraResult.status === 'rejected') {
                this.handleApiError('jira', jiraResult.reason);
            }

            // Report combined progress
            this.reportProgress();

            // Check if both complete
            if (this.checkBothComplete()) {
                this.handleAllComplete();
            } else if (this.isRunning) {
                // Schedule next poll
                this.scheduleNextPoll();
            }

        } catch (error) {
            if (error.name === 'AbortError') {
                // Polling was cancelled, don't retry
                return;
            }
            console.error('DualPollingService: Poll error', error);
            this.scheduleNextPoll();
        }
    }

    /**
     * Handle GitHub status update
     */
    handleGitHubStatus(data) {
        if (!data) return;

        const status = data.status;

        // Handle unknown status
        if (!Object.values(TaskStatus).includes(status)) {
            console.warn(`DualPollingService: Unknown GitHub status: ${status}`);
        }

        // Check for terminal state
        if (isTerminalState(status)) {
            this.githubComplete = true;
            this.githubResult = {
                status,
                result: data.result,
                result_inline: data.result_inline,
                result_url: data.result_url,
                error: data.error
            };

            // Notify partial completion
            this.callbacks.onPartialComplete('github', this.githubResult);
        }
    }

    /**
     * Handle Jira status update
     */
    handleJiraStatus(data) {
        if (!data) return;

        const status = data.status;

        // Handle unknown status
        if (!Object.values(TaskStatus).includes(status)) {
            console.warn(`DualPollingService: Unknown Jira status: ${status}`);
        }

        // Check for terminal state
        if (isTerminalState(status)) {
            this.jiraComplete = true;
            this.jiraResult = {
                status,
                result: data.result,
                result_inline: data.result_inline,
                result_url: data.result_url,
                error: data.error
            };

            // Notify partial completion
            this.callbacks.onPartialComplete('jira', this.jiraResult);
        }
    }

    /**
     * Handle API error for a specific service
     */
    handleApiError(service, error) {
        // Check for rate limiting
        if (error.status === 429) {
            const rateLimitError = this.handleRateLimitError(error);
            this.callbacks.onError(rateLimitError);
            return;
        }

        // Increment retry count
        this.retryCount++;

        // Check max retries
        if (this.retryCount >= CONFIG.polling.maxRetries) {
            if (service === 'github') {
                this.githubComplete = true;
                this.githubResult = { status: TaskStatus.FAILED, error: error.message };
            } else {
                this.jiraComplete = true;
                this.jiraResult = { status: TaskStatus.FAILED, error: error.message };
            }
        }
        
        console.error(`DualPollingService: ${service} API error`, error);
    }

    /**
     * Handle rate limiting with exponential backoff.
     * @returns {Object} Error object with isRateLimited flag
     */
    handleRateLimitError(error) {
        // Exponential backoff - double the interval (max 30 seconds)
        this.currentPollingInterval = Math.min(this.currentPollingInterval * 2, 30000);
        
        return {
            message: CONFIG.ui.messages.systemBusy,
            isRateLimited: true,
            originalError: error
        };
    }

    /**
     * Report combined progress to callback
     */
    reportProgress() {
        const githubProgress = this.getGitHubProgress();
        const jiraProgress = this.getJiraProgress();
        const combined = (githubProgress.percent + jiraProgress.percent) / 2;

        this.callbacks.onProgress({
            github: githubProgress,
            jira: jiraProgress,
            combined
        });
    }

    /**
     * Get GitHub progress info
     */
    getGitHubProgress() {
        if (this.githubComplete) {
            return { percent: 100, message: getStatusMessage(this.githubResult?.status || TaskStatus.COMPLETED) };
        }
        // Simulate progress based on elapsed time
        const elapsed = Date.now() - this.startTime;
        const estimatedDuration = 60000; // 1 minute estimate
        const percent = Math.min(90, Math.floor((elapsed / estimatedDuration) * 100));
        return { percent, message: 'Processing...' };
    }

    /**
     * Get Jira progress info
     */
    getJiraProgress() {
        if (this.jiraComplete) {
            return { percent: 100, message: getStatusMessage(this.jiraResult?.status || TaskStatus.COMPLETED) };
        }
        // Simulate progress based on elapsed time
        const elapsed = Date.now() - this.startTime;
        const estimatedDuration = 60000; // 1 minute estimate
        const percent = Math.min(90, Math.floor((elapsed / estimatedDuration) * 100));
        return { percent, message: 'Processing...' };
    }

    /**
     * Check if both tasks are complete
     */
    checkBothComplete() {
        return this.githubComplete && this.jiraComplete;
    }

    /**
     * Handle completion of all tasks
     */
    handleAllComplete() {
        this.stop();

        // Check if both failed
        const githubFailed = this.githubResult?.status === TaskStatus.FAILED || 
                            this.githubResult?.status === TaskStatus.TIMEOUT;
        const jiraFailed = this.jiraResult?.status === TaskStatus.FAILED || 
                          this.jiraResult?.status === TaskStatus.TIMEOUT;

        if (githubFailed && jiraFailed) {
            this.callbacks.onError({
                message: CONFIG.ui.messages.bothFailed,
                github: this.githubResult,
                jira: this.jiraResult
            });
        } else {
            this.callbacks.onComplete({
                github: this.githubResult,
                jira: this.jiraResult
            });
        }
    }

    /**
     * Handle polling timeout
     */
    handleTimeout() {
        this.stop();
        
        // Mark incomplete tasks as timed out
        if (!this.githubComplete) {
            this.githubResult = { status: TaskStatus.TIMEOUT, error: 'Task timed out' };
        }
        if (!this.jiraComplete) {
            this.jiraResult = { status: TaskStatus.TIMEOUT, error: 'Task timed out' };
        }

        this.callbacks.onError({
            message: 'Polling timeout: Maximum duration exceeded',
            github: this.githubResult,
            jira: this.jiraResult
        });
    }

    /**
     * Check if currently polling
     */
    isPolling() {
        return this.isRunning;
    }

    /**
     * Check if date range can be modified (only when not polling).
     */
    canModifyDateRange() {
        return !this.isRunning;
    }

    /**
     * Get current polling interval (for testing)
     */
    getPollingInterval() {
        return this.currentPollingInterval;
    }

    /**
     * Get GitHub task ID
     */
    getGitHubTaskId() {
        return this.githubTaskId;
    }

    /**
     * Get Jira task ID
     */
    getJiraTaskId() {
        return this.jiraTaskId;
    }
}

export default DualPollingService;
