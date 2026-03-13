/**
 * Jira Link Defects Manager - Main Entry Point
 * Orchestrates all components for linking defects from feature to story
 */

import LinkAPI from './services/link-api.js';
import PollingService from './services/polling-service.js';
import ConfirmationModal from './components/confirmation-modal.js';
import ProgressTracker from './components/progress-tracker.js';
import ResultsDisplay from './components/results-display.js';
import HistoryManager from './components/history-manager.js';
import { showAlert } from './utils/helpers.js';

class JiraLinkDefectsManager {
    constructor() {
        console.log('JiraLinkDefectsManager initialized - Modular Version');

        // Initialize services
        this.api = new LinkAPI();
        this.pollingService = new PollingService();

        // Initialize components
        this.confirmationModal = new ConfirmationModal();
        this.progressTracker = new ProgressTracker();
        this.resultsDisplay = new ResultsDisplay();
        this.historyManager = new HistoryManager();

        // State
        this.currentJobId = null;

        // Setup polling callbacks
        this.pollingService.setCallbacks({
            onProgress: (progress) => this.handleProgress(progress),
            onComplete: (data) => this.handleComplete(data),
            onError: (error) => this.handleError(error),
            onTimeout: () => this.handleTimeout()
        });
    }

    /**
     * Initialize the application
     */
    async init() {
        this.setupEventListeners();
        await this.historyManager.loadHistory();
        console.log('JiraLinkDefectsManager ready');
    }

    /**
     * Setup event listeners
     */
    setupEventListeners() {
        // Form submission
        const form = document.getElementById('linkForm');
        if (form) {
            form.addEventListener('submit', (e) => {
                e.preventDefault();
                this.startLinkOperation();
            });
        }

        // Input validation
        const storyKeyInput = document.getElementById('storyKey');
        const featureKeyInput = document.getElementById('featureKey');
        
        if (storyKeyInput) {
            storyKeyInput.addEventListener('input', () => this.validateForm());
        }
        
        if (featureKeyInput) {
            featureKeyInput.addEventListener('input', () => this.validateForm());
        }
    }

    /**
     * Validate form inputs
     */
    validateForm() {
        const storyKey = document.getElementById('storyKey')?.value.trim();
        const featureKey = document.getElementById('featureKey')?.value.trim();
        const submitBtn = document.querySelector('button[type="submit"]');
        
        if (submitBtn) {
            submitBtn.disabled = !storyKey || !featureKey;
        }
    }

    /**
     * Start link operation
     */
    async startLinkOperation() {
        const storyKey = document.getElementById('storyKey').value.trim();
        const featureKey = document.getElementById('featureKey').value.trim();

        if (!this.validateInputs(storyKey, featureKey)) {
            return;
        }

        try {
            // Fetch issue details
            const data = await this.api.fetchIssueDetails(storyKey, featureKey);
            
            // Show confirmation modal
            this.confirmationModal.show(
                data.story,
                data.feature,
                storyKey,
                featureKey,
                () => this.executeLinkOperation(storyKey, featureKey)
            );
        } catch (error) {
            console.error('Error fetching issue details:', error);
            showAlert(`Failed to fetch issue details: ${error.message}`, 'danger');
        }
    }

    /**
     * Validate inputs
     * @param {string} storyKey - Story key
     * @param {string} featureKey - Feature key
     * @returns {boolean} True if valid
     */
    validateInputs(storyKey, featureKey) {
        if (!storyKey) {
            showAlert('Please enter a Story Key', 'warning');
            return false;
        }
        if (!featureKey) {
            showAlert('Please enter a Feature Key', 'warning');
            return false;
        }
        return true;
    }

    /**
     * Execute link operation (after confirmation)
     * @param {string} storyKey - Story key
     * @param {string} featureKey - Feature key
     */
    async executeLinkOperation(storyKey, featureKey) {
        try {
            // Show progress
            this.progressTracker.show();
            this.setFormEnabled(false);

            // Start operation
            const data = await this.api.startLinkOperation(storyKey, featureKey);

            if (data.status === 'started') {
                this.currentJobId = data.job_id;
                this.progressTracker.updateProgress('Operation started...', 5);
                
                // Refresh history
                setTimeout(() => this.historyManager.loadHistory(), 1000);

                // Start polling
                this.pollingService.start(data.job_id);
            } else {
                throw new Error(data.error || 'Unknown error');
            }
        } catch (error) {
            console.error('Error starting link operation:', error);
            showAlert(`Request failed: ${error.message}`, 'danger');
            this.setFormEnabled(true);
            this.progressTracker.hide();
        }
    }

    /**
     * Handle progress update
     * @param {Object} progress - Progress data
     */
    handleProgress(progress) {
        this.progressTracker.updateProgress(progress.message, progress.percent);
        this.progressTracker.updateCounters(progress.stats);
    }

    /**
     * Handle operation completion
     * @param {Object} data - Completion data
     */
    handleComplete(data) {
        const isSuccess = data.status === 'completed';
        
        this.progressTracker.updateProgress(
            isSuccess ? 'Completed successfully' : 'Operation failed',
            100
        );

        // Show results
        const results = {
            total_processed: data.total_items_num || 0,
            successful_links: data.successful_items_num || 0,
            failed_links: data.failed_items_num || 0
        };
        
        this.resultsDisplay.show(results);
        this.setFormEnabled(true);
        
        // Refresh history
        this.historyManager.loadHistory();
        
        showAlert('Operation completed', isSuccess ? 'success' : 'warning');
    }

    /**
     * Handle error
     * @param {Error} error - Error object
     */
    handleError(error) {
        console.error('Operation error:', error);
        showAlert(`Operation error: ${error.message}`, 'danger');
        this.setFormEnabled(true);
    }

    /**
     * Handle timeout
     */
    handleTimeout() {
        showAlert('⚠ Operation timed out - check job status manually', 'warning');
        this.progressTracker.updateProgress('Timeout', 100);
        this.setFormEnabled(true);
        this.historyManager.loadHistory();
    }

    /**
     * Enable/disable form inputs
     * @param {boolean} enabled - Whether to enable the form
     */
    setFormEnabled(enabled) {
        const form = document.getElementById('linkForm');
        if (!form) return;
        
        const inputs = form.querySelectorAll('input, button');
        inputs.forEach(input => {
            input.disabled = !enabled;
        });
    }
}

// Initialize with readyState check (per WEBPACK_MODULE_LOADING_FIX.md)
function initializeApp() {
    if (document.getElementById('linkForm')) {
        const manager = new JiraLinkDefectsManager();
        manager.init();
    }
}

if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initializeApp);
} else {
    initializeApp(); // DOM already ready, run immediately
}

export default JiraLinkDefectsManager;
