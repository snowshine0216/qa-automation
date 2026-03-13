/**
 * Progress Tracker Component
 * Displays and updates progress during link operation
 */

class ProgressTracker {
    constructor() {
        this.progressCard = document.getElementById('progressCard');
        this.progressText = document.getElementById('progressText');
        this.progressPercent = document.getElementById('progressPercent');
        this.progressBar = document.getElementById('progressBar');
        this.totalDefects = document.getElementById('totalDefects');
        this.successfulLinks = document.getElementById('successfulLinks');
        this.failedLinks = document.getElementById('failedLinks');
    }

    /**
     * Show progress card
     */
    show() {
        if (this.progressCard) {
            this.progressCard.style.display = 'block';
        }
        this.updateProgress('Initializing...', 0);
        this.updateCounters({ total: 0, successful: 0, failed: 0 });
    }

    /**
     * Hide progress card
     */
    hide() {
        if (this.progressCard) {
            this.progressCard.style.display = 'none';
        }
    }

    /**
     * Update progress bar and message
     * @param {string} message - Progress message
     * @param {number} percent - Progress percentage (0-100)
     */
    updateProgress(message, percent) {
        if (this.progressText) {
            this.progressText.textContent = message;
        }
        
        if (this.progressPercent) {
            this.progressPercent.textContent = `${percent}%`;
        }
        
        if (this.progressBar) {
            this.progressBar.style.width = `${percent}%`;
            
            // Add animation for in-progress states
            if (percent > 0 && percent < 100) {
                this.progressBar.classList.add('progress-bar-animated', 'progress-bar-striped');
            } else {
                this.progressBar.classList.remove('progress-bar-animated', 'progress-bar-striped');
            }
        }
    }

    /**
     * Update statistics counters
     * @param {Object} stats - Statistics object
     * @param {number} stats.total - Total defects
     * @param {number} stats.successful - Successful links
     * @param {number} stats.failed - Failed links
     */
    updateCounters(stats) {
        if (this.totalDefects) {
            this.totalDefects.textContent = stats.total || 0;
        }
        
        if (this.successfulLinks) {
            this.successfulLinks.textContent = stats.successful || 0;
        }
        
        if (this.failedLinks) {
            this.failedLinks.textContent = stats.failed || 0;
        }
    }
}

export default ProgressTracker;
