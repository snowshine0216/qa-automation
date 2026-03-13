/**
 * Progress Tracker Component
 * Handles progress bar and console message display
 */

import { ConsoleLogger } from '@utils/console-logger.js';
import CONFIG from '../config.js';

export class ProgressTracker {
    constructor(options = {}) {
        this.progressBarId = options.progressBarId || 'analysisProgress';
        this.consoleId = options.consoleId || 'consoleOutput';
        this.statusTextId = options.statusTextId || 'statusText';

        this.progressBar = document.getElementById(this.progressBarId);
        this.statusText = document.getElementById(this.statusTextId);
        this.console = new ConsoleLogger(this.consoleId);

        this.currentProgress = 0;
    }

    /**
     * Update progress bar
     * @param {number} percentage - Progress percentage (0-100)
     * @param {string} message - Status message
     */
    updateProgress(percentage, message = '') {
        this.currentProgress = Math.min(100, Math.max(0, percentage));

        if (this.progressBar) {
            this.progressBar.style.width = `${this.currentProgress}%`;
            this.progressBar.setAttribute('aria-valuenow', this.currentProgress);
            this.progressBar.textContent = `${Math.round(this.currentProgress)}%`;
        }

        if (message && this.statusText) {
            this.statusText.textContent = message;
        }

        // Log to console
        if (message) {
            this.console.info(message);
        }
    }

    /**
     * Set progress to complete
     * @param {string} message - Completion message
     */
    complete(message = 'Analysis complete!') {
        this.updateProgress(100, message);

        if (this.progressBar) {
            this.progressBar.classList.remove('progress-bar-animated');
            this.progressBar.classList.add('bg-success');
        }

        this.console.success(message);
    }

    /**
     * Set progress to error state
     * @param {string} message - Error message
     */
    error(message = 'Analysis failed') {
        if (this.progressBar) {
            this.progressBar.classList.remove('progress-bar-animated');
            this.progressBar.classList.add('bg-danger');
        }

        if (this.statusText) {
            this.statusText.textContent = message;
            this.statusText.classList.add('text-danger');
        }

        this.console.error(message);
    }

    /**
     * Reset progress tracker
     */
    reset() {
        this.currentProgress = 0;

        if (this.progressBar) {
            this.progressBar.style.width = '0%';
            this.progressBar.setAttribute('aria-valuenow', 0);
            this.progressBar.textContent = '0%';
            this.progressBar.classList.remove('bg-success', 'bg-danger');
            this.progressBar.classList.add('progress-bar-animated');
        }

        if (this.statusText) {
            this.statusText.textContent = '';
            this.statusText.classList.remove('text-danger');
        }

        this.console.clear();
    }

    /**
     * Show progress section
     */
    show() {
        const container = this.progressBar?.closest('.progress-container');
        if (container) {
            container.style.display = 'block';
        }
    }

    /**
     * Hide progress section
     */
    hide() {
        const container = this.progressBar?.closest('.progress-container');
        if (container) {
            container.style.display = 'none';
        }
    }

    /**
     * Log message to console
     * @param {string} message - Message to log
     * @param {string} type - Message type (info, success, error, warning)
     */
    log(message, type = 'info') {
        this.console[type](message);
    }
}

export default ProgressTracker;
