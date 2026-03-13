/**
 * Task service for polling visual diff analysis progress
 * 
 * Provides real-time progress tracking for Celery-based visual diff tasks
 * by polling the task status endpoint at regular intervals.
 * 
 * @module visual_diff/js/services/task-service
 */

export class TaskService {
    /**
     * Create a new TaskService instance
     * @param {string} taskId - Celery task ID to track
     * @param {number} pollInterval - Polling interval in milliseconds (default: 1000)
     */
    constructor(taskId, pollInterval = 1000) {
        this.taskId = taskId;
        this.pollInterval = pollInterval;
        this.pollTimer = null;
        this.isPolling = false;
    }
    
    /**
     * Start polling for task progress
     * 
     * @param {Function} onProgress - Callback for progress updates (progress, message)
     * @param {Function} onComplete - Callback when task completes (result)
     * @param {Function} onError - Callback on error (error)
     * 
     * @example
     * const taskService = new TaskService(taskId);
     * taskService.startPolling(
     *     (progress, message) => {
     *         updateProgressBar(progress);
     *         updateStatusMessage(message);
     *     },
     *     (result) => {
     *         showResults(result);
     *     },
     *     (error) => {
     *         showError(error);
     *     }
     * );
     */
    startPolling(onProgress, onComplete, onError) {
        if (this.isPolling) {
            console.warn('TaskService: Already polling');
            return;
        }
        
        this.isPolling = true;
        
        const poll = async () => {
            try {
                const response = await fetch(
                    `/visual-diff/celery-task/${this.taskId}/status/`
                );
                
                if (!response.ok) {
                    throw new Error(`HTTP ${response.status}: ${response.statusText}`);
                }
                
                const data = await response.json();
                
                switch (data.state) {
                    case 'PROGRESS':
                        // Task is running, update progress
                        onProgress(data.progress || 0, data.message || 'Processing...');
                        break;
                        
                    case 'SUCCESS':
                        // Task completed successfully
                        this.stopPolling();
                        onComplete(data.result);
                        break;
                        
                    case 'FAILURE':
                        // Task failed
                        this.stopPolling();
                        onError(data.error || data.message || 'Task failed');
                        break;
                        
                    case 'PENDING':
                        // Task is queued
                        onProgress(0, data.message || 'Task is queued...');
                        break;
                        
                    default:
                        console.warn(`Unknown task state: ${data.state}`);
                        onProgress(0, 'Unknown task state...');
                }
            } catch (error) {
                console.error('TaskService: Failed to fetch task status', error);
                this.stopPolling();
                onError(`Failed to fetch task status: ${error.message}`);
            }
        };
        
        // Poll immediately, then at intervals
        poll();
        this.pollTimer = setInterval(poll, this.pollInterval);
    }
    
    /**
     * Stop polling
     */
    stopPolling() {
        if (this.pollTimer) {
            clearInterval(this.pollTimer);
            this.pollTimer = null;
        }
        this.isPolling = false;
    }
    
    /**
     * Check if currently polling
     * @returns {boolean} True if polling is active
     */
    isActive() {
        return this.isPolling;
    }
}

// Export as default for easier importing
export default TaskService;
