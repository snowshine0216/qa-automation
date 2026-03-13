/**
 * AWS API Client - Celery task integration with HTTP polling
 * Handles task initiation and status polling
 */

import { ApiClient } from '/static/js/utils/api-client.js';
import { CONFIG } from '../config.js';

/**
 * Simple logger for AWS API operations
 */
const logger = {
    info: (msg, data) => console.log(`[AWSApiClient] ${msg}`, data || ''),
    debug: (msg, data) => console.debug(`[AWSApiClient] ${msg}`, data || ''),
    warn: (msg, data) => console.warn(`[AWSApiClient] ${msg}`, data || ''),
    error: (msg, data) => console.error(`[AWSApiClient] ${msg}`, data || '')
};

class AWSApiClient extends ApiClient {
    constructor() {
        super(CONFIG.api.baseUrl);
        this.endpoints = CONFIG.api.endpoints;
        this.pollInterval = CONFIG.polling.interval;
        this.maxPollAttempts = CONFIG.polling.maxAttempts;
    }

    /**
     * Start update hosts operation
     * @param {Object} data - Request payload
     * @param {string} data.env_id - AWS environment ID
     * @param {string} data.username - SSH username
     * @param {string} data.password - SSH password
     * @param {string} [data.api_key] - Optional AWS API key
     * @returns {Promise<{task_id: string, status: string}>}
     */
    async updateHosts(data) {
        logger.info('Starting update hosts operation', { env_id: data.env_id });
        return this.post(this.endpoints.updateHosts, data);
    }

    /**
     * Start library upgrade operation
     * @param {Object} data - Request payload
     * @param {string} data.env_id - AWS environment ID
     * @param {string} data.username - SSH username
     * @param {string} data.password - SSH password
     * @param {string} [data.api_key] - Optional AWS API key
     * @param {string} [data.branch] - Branch name (default: m2021)
     * @param {string} [data.download_link] - Direct download link (overrides branch)
     * @returns {Promise<{task_id: string, status: string}>}
     */
    async upgradeLibrary(data) {
        logger.info('Starting library upgrade', { env_id: data.env_id, branch: data.branch });
        return this.post(this.endpoints.upgradeLibrary, data);
    }

    /**
     * Start collaboration upgrade operation
     * @param {Object} data - Request payload
     * @param {string} data.env_id - AWS environment ID
     * @param {string} data.username - SSH username
     * @param {string} data.password - SSH password
     * @param {string} [data.api_key] - Optional AWS API key
     * @param {string} [data.branch] - Branch name (default: m2021)
     * @param {string} [data.download_link] - Direct download link (overrides branch)
     * @returns {Promise<{task_id: string, status: string}>}
     */
    async upgradeCollaboration(data) {
        logger.info('Starting collaboration upgrade', { env_id: data.env_id, branch: data.branch });
        return this.post(this.endpoints.upgradeCollaboration, data);
    }

    /**
     * Get task status via HTTP
     * @param {string} taskId - Celery task ID
     * @returns {Promise<{state: string, progress: number, message: string, result?: object}>}
     */
    async getTaskStatus(taskId) {
        return this.get(`${this.endpoints.taskStatus}${taskId}/`);
    }

    /**
     * Poll task until completion
     * @param {string} taskId - Celery task ID
     * @param {Object} callbacks - Callback functions
     * @param {Function} callbacks.onProgress - Progress callback
     * @param {Function} callbacks.onComplete - Completion callback
     * @param {Function} callbacks.onError - Error callback
     * @returns {Object} - Polling controller with stop() method
     */
    pollTask(taskId, { onProgress, onComplete, onError } = {}) {
        let attempts = 0;
        let stopped = false;
        let timerId = null;
        let errorRetryCount = 0;

        const poll = async () => {
            if (stopped) return;

            if (attempts >= this.maxPollAttempts) {
                const errorMsg = 'Max poll attempts reached (30 minutes)';
                logger.error(errorMsg, { taskId, attempts });
                onError?.({ message: errorMsg, error: 'timeout' });
                return;
            }

            attempts++;

            try {
                const status = await this.getTaskStatus(taskId);
                // Reset error retry count on successful request
                errorRetryCount = 0;

                switch (status.state) {
                    case 'PROGRESS':
                        onProgress?.(status);
                        if (!stopped) {
                            timerId = setTimeout(poll, this.pollInterval);
                        }
                        break;

                    case 'SUCCESS':
                        logger.info('Task completed successfully', { taskId });
                        onComplete?.(status);
                        break;

                    case 'FAILURE':
                        logger.error('Task failed', { taskId, status });
                        onError?.(status);
                        break;

                    case 'PENDING':
                        onProgress?.({ progress: 0, message: 'Task queued...', status: 'pending' });
                        if (!stopped) {
                            timerId = setTimeout(poll, this.pollInterval);
                        }
                        break;

                    default:
                        logger.warn('Unknown task state', { state: status.state, taskId });
                        if (!stopped) {
                            timerId = setTimeout(poll, this.pollInterval);
                        }
                }
            } catch (error) {
                errorRetryCount++;
                logger.error('Polling error, will retry', { error, taskId, attempt: attempts, errorRetryCount });
                
                // Continue polling on temporary errors with retry delay
                if (!stopped && errorRetryCount < CONFIG.taskLimits.maxRetries) {
                    timerId = setTimeout(poll, CONFIG.polling.retryDelay);
                } else if (!stopped) {
                    timerId = setTimeout(poll, this.pollInterval);
                }
            }
        };

        // Start polling
        poll();

        // Return controller
        return {
            stop: () => {
                stopped = true;
                if (timerId) {
                    clearTimeout(timerId);
                    timerId = null;
                }
                logger.info('Polling stopped', { taskId, attempts });
            }
        };
    }
}

// Export singleton instance
export default new AWSApiClient();

