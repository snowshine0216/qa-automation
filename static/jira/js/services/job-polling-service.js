/**
 * Job Polling Service
 * Handles periodic status checks for Jira copy jobs
 */

import CONFIG from '../config.js';
import JiraAPI from './jira-api.js';
import {
  createPollingStrategy,
  selectAdaptiveStrategy,
} from "/static/js/utils/polling-utils.js";

export class JobPollingService {
  constructor(callbacks = {}) {
    this.api = new JiraAPI();
    this.callbacks = {
      onStatusUpdate: callbacks.onStatusUpdate || (() => { }),
      onComplete: callbacks.onComplete || (() => { }),
      onError: callbacks.onError || (() => { }),
      onProgress: callbacks.onProgress || (() => { })
    };
    
    this.taskId = null; // NEW: Celery task ID
    this.jobId = null;
    this.pollingMode = "job"; // 'job' or 'task'

    // NEW: Backoff strategy
    this.pollingAttemptCount = 0;
    this.pollingStrategy = null;
    this.currentInterval = CONFIG.polling.interval;
    this.timeoutId = null; // For dynamic interval scheduling

    // NEW: Resource cleanup tracking
    this.isDisposed = false;
    this.cleanupHandlers = [];
  }

  /**
   * Start polling for job status (Legacy Mode)
   * @param {string} jobId - Job ID to poll
   */
  start(jobId) {
    if (this.isDisposed) {
      console.warn("Cannot start polling: service is disposed");
      return;
    }

    if (this.isRunning) {
        console.warn('Polling already running');
        return;
    }

    this.jobId = jobId;
    this.pollingMode = "job";
    this.retryCount = 0;
    this.isRunning = true;

    console.log(`Starting job polling for: ${jobId}`);

    // Poll immediately
    this.checkStatus();

    // Then poll at regular intervals using simple interval for legacy mode
    // We could upgrade this to backoff too, but keeping it simple for now
    // to match legacy behavior or we can use the new scheduler.
    // Let's use the new scheduler for consistency.
    this._scheduleNextPoll();
  }

  /**
   * Start polling for task status (Celery mode) with adaptive backoff
   * @param {string} taskId - Celery task ID
   * @param {string} jobId - Optional job ID for fallback
   * @param {Object} options - Polling options
   * @param {number} options.estimatedDuration - Estimated task duration in ms
   * @param {string} options.backoffStrategy - 'linear', 'exponential', or 'adaptive'
   */
  startTaskPolling(taskId, jobId = null, options = {}) {
    if (this.isDisposed) {
      console.warn("Cannot start polling: service is disposed");
      return;
    }

    this.taskId = taskId;
    this.jobId = jobId;
    this.pollingMode = "task";
    this.retryCount = 0;
    this.pollingAttemptCount = 0;
    this.isRunning = true;
    
    console.log(`Starting task polling for: ${taskId}`);

    // Initialize backoff strategy
    this._initializeBackoffStrategy(options);

    // Register cleanup on page unload
    this._registerCleanupHandlers();

    // Start polling immediately
    this.checkTaskStatus();
  }

  /**
   * Initialize backoff strategy based on options
   * @private
   */
  _initializeBackoffStrategy(options = {}) {
    const { estimatedDuration, backoffStrategy = "adaptive" } = options;

    if (backoffStrategy === "adaptive") {
      // Use adaptive strategy based on estimated duration
      const strategyConfig = selectAdaptiveStrategy({ estimatedDuration });
      this.pollingStrategy = createPollingStrategy(
        strategyConfig.strategy,
        strategyConfig.options,
      );
    } else {
      // Use specified strategy
      this.pollingStrategy = createPollingStrategy(backoffStrategy, {
        initialInterval: CONFIG.polling.interval || 1000,
        maxInterval: CONFIG.polling.maxInterval || 5000,
      });
    }

    console.log(`Initialized ${backoffStrategy} polling strategy`);
  }

  /**
   * Register cleanup handlers for page navigation/unmount
   * @private
   */
  _registerCleanupHandlers() {
    // Cleanup on page unload
    const unloadHandler = () => this.dispose();
    window.addEventListener("beforeunload", unloadHandler);
    this.cleanupHandlers.push(() => {
      window.removeEventListener("beforeunload", unloadHandler);
    });

    // Cleanup on visibility change (tab switch)
    const visibilityHandler = () => {
      if (document.hidden && this.isRunning) {
        console.log("Page hidden, pausing polling");
        this._pausePolling();
      } else if (!document.hidden && this.isRunning) {
        console.log("Page visible, resuming polling");
        this._resumePolling();
      }
    };
    document.addEventListener("visibilitychange", visibilityHandler);
    this.cleanupHandlers.push(() => {
      document.removeEventListener("visibilitychange", visibilityHandler);
    });
  }

  /**
   * Pause polling (e.g., when tab is hidden)
   * @private
   */
  _pausePolling() {
    if (this.timeoutId) {
      clearTimeout(this.timeoutId);
      this.timeoutId = null;
    }
  }

  /**
   * Resume polling (e.g., when tab becomes visible)
   * @private
   */
  _resumePolling() {
    if (this.isRunning && !this.timeoutId) {
        if (this.pollingMode === 'task') {
            this.checkTaskStatus();
        } else {
            this.checkStatus();
        }
    }
  }

  /**
   * Schedule next poll with backoff strategy
   * @private
   */
  _scheduleNextPoll() {
    if (!this.isRunning || this.isDisposed) {
      return;
    }

    // Calculate next interval using backoff strategy
    if (this.pollingStrategy) {
      this.currentInterval = this.pollingStrategy(this.pollingAttemptCount);
      this.pollingAttemptCount++;
    } else {
      this.currentInterval = CONFIG.polling.interval;
    }

    console.log(
      `Next poll in ${this.currentInterval}ms (attempt ${this.pollingAttemptCount})`,
    );

    // Use setTimeout for dynamic intervals
    this.timeoutId = setTimeout(
      () => {
          if (this.pollingMode === 'task') {
              this.checkTaskStatus();
          } else {
              this.checkStatus();
          }
      },
      this.currentInterval,
    );
  }

  /**
   * Check task status (Celery mode)
   */
  async checkTaskStatus() {
    if (this.isDisposed) {
      console.warn("Cannot check status: service is disposed");
      return;
    }

    try {
      const status = await this.api.pollTaskStatus(this.taskId);

      // Reset retry count on successful response
      this.retryCount = 0;

      // Handle Celery-specific states
      if (status.status === CONFIG.taskStates.COMPLETED || status.status === CONFIG.taskStates.SUCCESS) {
        this.stop();
        this.callbacks.onComplete(status);
      } else if (status.status === CONFIG.taskStates.FAILED || status.status === CONFIG.taskStates.FAILURE) {
        this.stop();
        this.callbacks.onError(status);
      } else if (status.status === CONFIG.taskStates.REVOKED || status.status === CONFIG.taskStates.CANCELLED) {
        this.stop();
        this.callbacks.onError(status);
      } else {
        // In-progress: PENDING, STARTED, SEARCHING, COPYING, PROGRESS
        this.callbacks.onProgress(status.progress);
        this.callbacks.onStatusUpdate(status);

        // Schedule next poll with backoff
        this._scheduleNextPoll();
      }
    } catch (error) {
      this.retryCount++;
      console.error(`Polling error (attempt ${this.retryCount}):`, error);

      if (this.retryCount >= CONFIG.polling.maxRetries) {
        console.error("Max polling retries exceeded");
        this.stop();
        this.callbacks.onError({
          status: "failed",
          error: "Max polling retries exceeded",
          message: "Unable to get task status. Please try again.",
        });
      } else {
        // Retry with backoff
        this._scheduleNextPoll();
      }
    }
  }

  /**
   * Check job status (Legacy mode override)
   */
  async checkStatus() {
    if (!this.jobId) {
        console.error('No job ID set');
        this.stop();
        return;
    }

    try {
        const status = await this.api.getJobStatus(this.jobId);

        // Reset retry count on successful response
        this.retryCount = 0;

        // Call status update callback
        this.callbacks.onStatusUpdate(status);

        // Handle different statuses
        if (status.status === 'completed' || status.status === 'SUCCESS') {
            this.stop();
            this.callbacks.onComplete(status);
        } else if (status.status === 'failed' || status.status === 'FAILURE') {
            this.stop();
            this.callbacks.onError(status);
        } else if (status.status === 'cancelled') {
            this.stop();
            this.callbacks.onError(status);
        } else if (status.status === 'running' || status.status === 'PENDING') {
            // Update progress if available
            if (status.progress !== undefined) {
                this.callbacks.onProgress(status.progress);
            }
            
            // Schedule next poll
            this._scheduleNextPoll();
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
                message: 'Unable to get job status. Please try again.'
            });
        } else {
             this._scheduleNextPoll();
        }
    }
  }

  /**
   * Stop polling
   */
  stop() {
    if (this.intervalId) {
      clearInterval(this.intervalId);
      this.intervalId = null;
    }
    if (this.timeoutId) {
      clearTimeout(this.timeoutId);
      this.timeoutId = null;
    }
    this.isRunning = false;
    console.log("Job polling stopped");
  }

  /**
   * Dispose of the polling service and clean up resources
   * Should be called on component unmount or page navigation
   */
  dispose() {
    if (this.isDisposed) {
      return;
    }

    console.log("Disposing polling service");

    // Stop polling
    this.stop();

    // Run all cleanup handlers
    this.cleanupHandlers.forEach((handler) => {
      try {
        handler();
      } catch (error) {
        console.error("Error running cleanup handler:", error);
      }
    });
    this.cleanupHandlers = [];

    // Clear references
    this.taskId = null;
    this.jobId = null;
    this.pollingStrategy = null;
    this.callbacks = {};

    this.isDisposed = true;
  }

  /**
   * Check if service is disposed
   * @returns {boolean}
   */
  isServiceDisposed() {
    return this.isDisposed;
  }
  
  /**
     * Check if polling is currently running
     * @returns {boolean}
     */
    isPolling() {
        return this.isRunning;
    }

    /**
     * Get current job ID
     * @returns {string|null}
     */
    getCurrentJobId() {
        return this.jobId;
    }
}

export default JobPollingService;
