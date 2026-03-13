/**
 * AWS Task Monitor
 * Manages HTTP polling progress tracking for AWS operations
 * 
 * NOTE: This implementation uses HTTP polling only (no WebSocket).
 * The backend stores task state in Redis via Celery, which is retrieved
 * via the /api/aws/task-status/<task_id>/ endpoint.
 */

import AWSApiClient from '../services/aws-api-client.js';

/**
 * Simple logger for task monitoring
 */
const logger = {
    info: (msg, data) => console.log(`[AWSTaskMonitor] ${msg}`, data || ''),
    debug: (msg, data) => console.debug(`[AWSTaskMonitor] ${msg}`, data || ''),
    error: (msg, data) => console.error(`[AWSTaskMonitor] ${msg}`, data || '')
};

export class AWSTaskMonitor {
    /**
     * Create a new task monitor
     * @param {string} taskId - Celery task ID to monitor
     */
    constructor(taskId) {
        this.taskId = taskId;
        this.pollingController = null;
        this.progressCallback = null;
        this.completeCallback = null;
        this.errorCallback = null;
    }

    /**
     * Start monitoring the task via HTTP polling
     */
    start() {
        logger.info('Starting task monitoring via HTTP polling', { taskId: this.taskId });

        this.pollingController = AWSApiClient.pollTask(this.taskId, {
            onProgress: (data) => {
                logger.debug('Progress update', data);
                if (this.progressCallback) {
                    this.progressCallback(data);
                }
            },
            onComplete: (data) => {
                logger.info('Task completed', data);
                if (this.completeCallback) {
                    this.completeCallback(data);
                }
            },
            onError: (data) => {
                logger.error('Task error', data);
                if (this.errorCallback) {
                    this.errorCallback(data);
                }
            }
        });
    }

    /**
     * Register progress callback
     * @param {Function} callback - Called on progress updates
     * @returns {AWSTaskMonitor} - For method chaining
     */
    onProgress(callback) {
        this.progressCallback = callback;
        return this;
    }

    /**
     * Register completion callback
     * @param {Function} callback - Called on task completion
     * @returns {AWSTaskMonitor} - For method chaining
     */
    onComplete(callback) {
        this.completeCallback = callback;
        return this;
    }

    /**
     * Register error callback
     * @param {Function} callback - Called on errors
     * @returns {AWSTaskMonitor} - For method chaining
     */
    onError(callback) {
        this.errorCallback = callback;
        return this;
    }

    /**
     * Stop monitoring
     */
    stop() {
        logger.info('Stopping task monitoring', { taskId: this.taskId });
        if (this.pollingController) {
            this.pollingController.stop();
            this.pollingController = null;
        }
    }
}

