// static/others/js/activity-summary/main.js
/**
 * ActivitySummaryApp - Main orchestrator for the Activity Summary feature.
 * 
 * Review-Driven Design:
 * - Explicit destroy() always called on unload/navigation to prevent zombie polling
 * - Event listeners tracked for cleanup to prevent memory leaks
 * - Previous polling stopped before starting new one (cancellation handling)
 * - Date range inputs disabled during active polling
 * 
 * Design Reference: ACTIVITY_SUMMARY_UI_TDD_PLAN.md Section 6.7
 */

import { CONFIG } from './config.js';
import { ActivitySummaryAPI } from './services/activity-summary-api.js';
import { DualPollingService } from './services/dual-polling-service.js';
import { TeamMemberSelector } from './components/team-member-selector.js';
import { DateRangePicker } from './components/date-range-picker.js';
import { ProgressTracker } from './components/progress-tracker.js';
import { SummaryRenderer } from './components/summary-renderer.js';
import { getClientTimezone } from './utils/date-utils.js';
import { ConsoleLogger } from '/static/js/utils/console-logger.js';

export class ActivitySummaryApp {
    constructor() {
        this.api = new ActivitySummaryAPI();
        this.console = null;
        this.teamSelector = null;
        this.dateRangePicker = null;
        this.progressTracker = null;
        this.summaryRenderer = null;
        this.pollingService = null;
        this.isGenerating = false;
        
        // Track event listeners for cleanup
        this.boundEventListeners = new Map();
        this.isInitialized = false;
        
        // Bind destroy for window events
        this.boundDestroy = () => this.destroy();
    }

    /**
     * Initialize all components
     */
    async init() {
        // Prevent duplicate initialization
        if (this.isInitialized) {
            console.warn('ActivitySummaryApp: Already initialized, cleaning up first');
            this.cleanupEventListeners();
        }
        this.isInitialized = true;

        try {
            // Initialize console logger
            this.console = new ConsoleLogger('console-output');
            this.console.info('Initializing Activity Summary...');

            // Initialize components
            this.teamSelector = new TeamMemberSelector('team-selector-container');
            this.teamSelector.init();

            this.dateRangePicker = new DateRangePicker('start-date', 'end-date');
            this.dateRangePicker.init();

            this.progressTracker = new ProgressTracker('progress-container');
            this.progressTracker.init();
            this.progressTracker.hide();

            this.summaryRenderer = new SummaryRenderer('results-container');

            // Initialize polling service with callbacks
            this.pollingService = new DualPollingService(this.api, {
                onProgress: (data) => this.handleProgress(data),
                onComplete: (results) => this.handleComplete(results),
                onError: (error) => this.handleError(error),
                onPartialComplete: (service, result) => this.handlePartialComplete(service, result)
            });

            // Set up event listeners
            this.setupEventListeners();

            // Load team members
            await this.loadTeamMembers();

            // Bind window unload events
            window.addEventListener('beforeunload', this.boundDestroy);
            window.addEventListener('pagehide', this.boundDestroy);

            this.console.success('Activity Summary initialized');

        } catch (error) {
            console.error('ActivitySummaryApp: Initialization failed', error);
            if (this.console) {
                this.console.error(`Initialization failed: ${error.message}`);
            }
        }
    }

    /**
     * Clean up and stop polling on destroy
     */
    destroy() {
        if (this.pollingService) {
            this.pollingService.stop();
        }
        this.cleanupEventListeners();
        
        // Remove window listeners
        window.removeEventListener('beforeunload', this.boundDestroy);
        window.removeEventListener('pagehide', this.boundDestroy);
    }

    /**
     * Clean up tracked event listeners
     */
    cleanupEventListeners() {
        for (const [element, listeners] of this.boundEventListeners) {
            for (const { type, handler } of listeners) {
                element.removeEventListener(type, handler);
            }
        }
        this.boundEventListeners.clear();
    }

    /**
     * Add event listener with tracking for cleanup
     */
    addTrackedEventListener(element, type, handler) {
        element.addEventListener(type, handler);
        if (!this.boundEventListeners.has(element)) {
            this.boundEventListeners.set(element, []);
        }
        this.boundEventListeners.get(element).push({ type, handler });
    }

    /**
     * Set up all event listeners
     */
    setupEventListeners() {
        // Generate button with debounce protection
        const generateBtn = document.getElementById('generate-btn');
        if (generateBtn) {
            // CRITICAL: Remove ALL existing click handlers first
            // This handles the case where old cached JS added handlers
            const newBtn = generateBtn.cloneNode(true);
            generateBtn.parentNode.replaceChild(newBtn, generateBtn);
            
            // Debounce to prevent rapid double-clicks from causing race conditions
            let lastClickTime = 0;
            const DEBOUNCE_MS = 500;
            
            // Use onclick property to ensure only ONE handler exists
            newBtn.onclick = () => {
                const now = Date.now();
                if (now - lastClickTime < DEBOUNCE_MS) {
                    console.log('generateSummary: Ignoring rapid click (debounce protection)');
                    return;
                }
                lastClickTime = now;
                console.log('generateSummary: Button clicked, starting validation...');
                this.generateSummary();
            };
        }

        // Clear console button
        const clearConsoleBtn = document.getElementById('clear-console');
        if (clearConsoleBtn) {
            const handler = () => this.console?.clear();
            this.addTrackedEventListener(clearConsoleBtn, 'click', handler);
        }

        // Form submission prevention
        const form = document.getElementById('activity-summary-form');
        if (form) {
            const handler = (e) => e.preventDefault();
            this.addTrackedEventListener(form, 'submit', handler);
        }
    }

    /**
     * Load team members from API
     */
    async loadTeamMembers() {
        try {
            this.console?.info('Loading team members...');
            const response = await this.api.getTeamMembers();
            
            if (response.members && response.members.length > 0) {
                this.teamSelector.populateOptions(response.members);
                this.console?.success(`Loaded ${response.members.length} team members`);
            } else {
                this.console?.warning('No team members found');
            }
        } catch (error) {
            this.console?.error(`Failed to load team members: ${error.message}`);
            console.error('Failed to load team members', error);
        }
    }

    /**
     * Validate form inputs
     * @returns {boolean} True if valid
     */
    validateForm() {
        // Enhanced debugging for team member selection issue
        console.log('validateForm: Starting validation...');
        
        // Check if teamSelector was initialized
        if (!this.teamSelector) {
            console.error('validateForm: teamSelector is not initialized!');
            this.showToast(CONFIG.ui.messages.selectMembers, 'warning');
            return false;
        }
        
        // Debug: Log selectElement state
        if (this.teamSelector.selectElement) {
            const selectEl = this.teamSelector.selectElement;
            console.log('validateForm: selectElement exists', {
                id: selectEl.id,
                optionsCount: selectEl.options.length,
                selectedOptionsCount: selectEl.selectedOptions.length,
                disabled: selectEl.disabled
            });
        } else {
            console.error('validateForm: teamSelector.selectElement is null!');
        }
        
        // Check team member selection
        const hasTeamSelection = this.teamSelector.hasSelection();
        console.log('validateForm: hasSelection result:', hasTeamSelection);
        
        if (!hasTeamSelection) {
            this.showToast(CONFIG.ui.messages.selectMembers, 'warning');
            return false;
        }

        // Check date range
        if (!this.dateRangePicker.validate()) {
            this.showToast(CONFIG.ui.messages.selectDates, 'warning');
            return false;
        }

        console.log('validateForm: All validations passed');
        return true;
    }

    /**
     * Generate summary - main flow
     */
    async generateSummary() {
        // Validate form
        if (!this.validateForm()) {
            return;
        }

        // Stop previous polling if running
        if (this.pollingService && this.pollingService.isPolling()) {
            this.console?.info('Stopping previous generation...');
            this.pollingService.stop();
        }

        // Set generating state
        this.isGenerating = true;
        this.updateGenerateButton(true);

        // Disable date inputs during generation
        this.dateRangePicker.setDisabled(true);
        this.teamSelector.setDisabled(true);

        // Show progress
        this.progressTracker.init();
        this.progressTracker.show();
        this.summaryRenderer.clear();

        this.console?.info('Starting summary generation...');

        try {
            // Build requests
            const { githubRequest, jiraRequest } = this.buildRequests();

            this.console?.info(`GitHub request: ${githubRequest.user_list.length} users`);
            this.console?.info(`Jira request: ${jiraRequest.user_list.length} users`);

            // Start both tasks in parallel
            const [githubResponse, jiraResponse] = await Promise.all([
                this.api.startGitHubSummary(githubRequest),
                this.api.startJiraSummary(jiraRequest)
            ]);

            // Check for errors
            if (!githubResponse.success || !jiraResponse.success) {
                throw new Error('Failed to start summary tasks');
            }

            this.console?.success(`GitHub task started: ${githubResponse.task_id}`);
            this.console?.success(`Jira task started: ${jiraResponse.task_id}`);

            // Start polling
            this.pollingService.start(githubResponse.task_id, jiraResponse.task_id);

        } catch (error) {
            this.console?.error(`Failed to start generation: ${error.message}`);
            this.handleError({ message: error.message });
        }
    }

    /**
     * Build API requests from form data
     * @returns {{githubRequest: Object, jiraRequest: Object}}
     */
    buildRequests() {
        const dateRange = this.dateRangePicker.getDateRange();
        const timezone = getClientTimezone();

        // GitHub request - uses github usernames
        const githubRequest = {
            user_list: this.teamSelector.getGitHubUserList(),
            start_time: dateRange.start_time,
            end_time: dateRange.end_time,
            timezone
        };

        // Jira request - uses emails
        const jiraRequest = {
            user_list: this.teamSelector.getEmailList(),
            start_time: dateRange.start_time,
            end_time: dateRange.end_time,
            timezone
        };

        return { githubRequest, jiraRequest };
    }

    /**
     * Handle progress updates
     */
    handleProgress(progressData) {
        this.progressTracker.updateProgress(progressData);
        this.console?.info(`Progress: ${Math.round(progressData.combined)}%`);
    }

    /**
     * Handle partial completion (one service done)
     */
    handlePartialComplete(service, result) {
        this.console?.info(`${service} summary completed: ${result.status}`);
        this.progressTracker.showPartialComplete(service, result);
    }

    /**
     * Handle completion of all tasks
     */
    async handleComplete(results) {
        this.console?.success('Summary generation complete!');
        this.progressTracker.showComplete();

        // Fetch results from MinIO URL if needed
        const processedResults = await this.processResults(results);

        // Render results
        this.summaryRenderer.render(processedResults);

        // Reset state
        this.resetGeneratingState();
    }

    /**
     * Process results - fetch from MinIO URL if needed
     */
    async processResults(results) {
        const processed = { github: results.github, jira: results.jira };

        // Fetch GitHub result from URL if not inline
        if (results.github?.result_url && !results.github?.result_inline) {
            try {
                processed.github.result = await this.api.fetchResultFromUrl(results.github.result_url);
            } catch (error) {
                this.console?.error(`Failed to fetch GitHub result: ${error.message}`);
            }
        }

        // Fetch Jira result from URL if not inline
        if (results.jira?.result_url && !results.jira?.result_inline) {
            try {
                processed.jira.result = await this.api.fetchResultFromUrl(results.jira.result_url);
            } catch (error) {
                this.console?.error(`Failed to fetch Jira result: ${error.message}`);
            }
        }

        return processed;
    }

    /**
     * Handle errors
     */
    handleError(error) {
        const message = error?.message || 'An error occurred';
        this.console?.error(message);
        
        // Show rate limit message gracefully
        if (error?.isRateLimited) {
            this.showToast(CONFIG.ui.messages.systemBusy, 'warning');
        } else {
            this.progressTracker.showError(error);
        }

        // Reset state
        this.resetGeneratingState();
    }

    /**
     * Reset generating state
     */
    resetGeneratingState() {
        this.isGenerating = false;
        this.updateGenerateButton(false);
        this.dateRangePicker.setDisabled(false);
        this.teamSelector.setDisabled(false);
    }

    /**
     * Update generate button state
     */
    updateGenerateButton(isGenerating) {
        const btn = document.getElementById('generate-btn');
        if (!btn) return;

        if (isGenerating) {
            btn.disabled = true;
            btn.innerHTML = '<i class="fas fa-spinner fa-spin me-2"></i>Generating...';
        } else {
            btn.disabled = false;
            btn.innerHTML = '<i class="fas fa-play me-2"></i>Generate Summary';
        }
    }

    /**
     * Show toast notification
     */
    showToast(message, type = 'info') {
        // Try to use global showToast if available
        if (typeof window.showToast === 'function') {
            window.showToast(message, type);
        } else {
            // Fallback to console
            if (this.console) {
                if (type === 'error') {
                    this.console.error(message);
                } else if (type === 'warning') {
                    this.console.warning(message);
                } else if (type === 'success') {
                    this.console.success(message);
                } else {
                    this.console.info(message);
                }
            }
            // Also show alert as fallback
            if (type === 'error' || type === 'warning') {
                alert(message);
            }
        }
    }
}

// Initialize on DOM ready
let app = null;

const initApp = () => {
    app = new ActivitySummaryApp();
    app.init();
};

if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initApp);
} else {
    initApp();
}

export default ActivitySummaryApp;
