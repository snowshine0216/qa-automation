/**
 * Polling Service for job status updates
 */

import CONFIG from '../config.js';
import LinkAPI from './link-api.js';

class PollingService {
    constructor() {
        this.api = new LinkAPI();
        this.pollingInterval = null;
        this.pollCount = 0;
        this.callbacks = {
            onProgress: null,
            onComplete: null,
            onError: null,
            onTimeout: null
        };
    }

    /**
     * Set callback functions
     * @param {Object} callbacks - Callback functions
     */
    setCallbacks(callbacks) {
        this.callbacks = { ...this.callbacks, ...callbacks };
    }

    /**
     * Start polling for job status
     * @param {string} jobId - Job ID to poll
     */
    start(jobId) {
        if (!jobId) {
            console.error('No job ID provided for polling');
            return;
        }

        this.stop(); // Stop any existing polling
        this.pollCount = 0;

        this.pollingInterval = setInterval(async () => {
            this.pollCount++;

            try {
                const data = await this.api.fetchJobStatus(jobId);
                this.handleStatusUpdate(data);

                // Check if job is complete
                if (data.is_complete) {
                    this.stop();
                    if (this.callbacks.onComplete) {
                        this.callbacks.onComplete(data);
                    }
                }
            } catch (error) {
                console.error('Error polling job status:', error);
                if (this.callbacks.onError) {
                    this.callbacks.onError(error);
                }
            }

            // Stop polling after max attempts
            if (this.pollCount >= CONFIG.polling.maxPolls) {
                this.stop();
                if (this.callbacks.onTimeout) {
                    this.callbacks.onTimeout();
                }
            }
        }, CONFIG.polling.interval);
    }

    /**
     * Stop polling
     */
    stop() {
        if (this.pollingInterval) {
            clearInterval(this.pollingInterval);
            this.pollingInterval = null;
            this.pollCount = 0;
        }
    }

    /**
     * Handle status update from polling
     * @param {Object} data - Job status data
     */
    handleStatusUpdate(data) {
        const progressPercent = data.progress_percentage || 0;
        const status = data.status;
        const totalItems = data.total_items_num || 0;
        const processedItems = data.processed_items_num || 0;
        const successfulItems = data.successful_items_num || 0;
        const failedItems = data.failed_items_num || 0;

        // Build progress message based on status
        let progressMessage = 'Processing...';
        if (status === 'running') {
            if (totalItems === 0) {
                progressMessage = 'Searching for defects...';
            } else if (processedItems === 0) {
                progressMessage = `Found ${totalItems} defects, starting to link...`;
            } else {
                progressMessage = `Linking defects... (${processedItems}/${totalItems})`;
            }
        } else if (status === 'completed') {
            progressMessage = 'Completed successfully';
        } else if (status === 'failed') {
            progressMessage = 'Operation failed';
        }

        // Call progress callback
        if (this.callbacks.onProgress) {
            this.callbacks.onProgress({
                message: progressMessage,
                percent: progressPercent,
                stats: {
                    total: totalItems,
                    successful: successfulItems,
                    failed: failedItems
                }
            });
        }
    }
}

export default PollingService;
