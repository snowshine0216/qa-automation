/**
 * ABA Analysis - Main Entry Point
 * Orchestrates the full ABA analysis workflow
 */

import CONFIG from './config.js';
import ABAAnalysisAPI from './services/aba-analysis-api.js';
import ABAPollingService from './services/aba-polling-service.js';
import { showLoadingModal, hideLoadingModal } from '/static/js/utils/modal-manager.js';
import { ConsoleLogger } from '/static/js/utils/console-logger.js';
import { apiClient } from '/static/js/utils/api-client.js';
import { formatDuration, getStatusBadgeClass, determineFinalStatus, createTrackerStatsDisplay } from './utils/helpers.js';
import WorkflowProgressModal from './components/workflow-progress-modal.js';
import ProgressTracker from './components/progress-tracker.js';

class ABAAnalysisManager {
    constructor() {
        console.log('=== ABAAnalysisManager Constructor Called ===');

        // Initialize services
        this.api = new ABAAnalysisAPI();
        this.console = new ConsoleLogger('consoleOutput');
        this.progressModal = new WorkflowProgressModal();
        
        // Initialize progress tracker with console
        this.progressTracker = new ProgressTracker({
            progressBarId: 'progressBar',
            consoleId: 'consoleOutput',
            statusTextId: 'progressText'
        });
        
        // Polling service (initialized when needed)
        this.pollingService = null;

        // State
        this.currentStage = 0;
        this.workflowRunning = false;
        
        console.log('ABAAnalysisManager initialized successfully');
    }

    /**
     * Initialize the manager
     */
    init() {
        console.log('Initializing ABA Analysis Manager...');

        // Initialize progress modal
        this.progressModal.init();

        // Setup event listeners
        this.setupEventListeners();

        // Initialize tooltips
        this.initializeTooltips();

        console.log('ABA Analysis Manager ready');
    }

    /**
     * Setup event listeners
     */
    setupEventListeners() {
        console.log('=== Setting up event listeners ===');
        
        // Full workflow button
        const workflowBtn = document.getElementById('runFullWorkflowBtn');
        console.log('runFullWorkflowBtn found:', !!workflowBtn);
        if (workflowBtn) {
            workflowBtn.addEventListener('click', () => this.runFullWorkflow());
        }

        // Store RAG Data button - use async pattern
        const storeRagBtn = document.getElementById('store_ragBtn');
        console.log('store_ragBtn found:', !!storeRagBtn);
        if (storeRagBtn) {
            storeRagBtn.addEventListener('click', () => this.runStoreRagDataAsync());
        }

        // Analyze Results button - use async pattern
        const analyzeResultsBtn = document.getElementById('analyze_resultsBtn');
        console.log('analyze_resultsBtn found:', !!analyzeResultsBtn);
        if (analyzeResultsBtn) {
            analyzeResultsBtn.addEventListener('click', () => this.runAnalyzeResultsAsync());
        }

        // Individual stage buttons (excluding store_rag and analyze_results which use async)
        CONFIG.workflow.stages.forEach((stage, index) => {
            // Skip buttons that now use async pattern
            if (stage.id === 'store_rag' || stage.id === 'analyze_results') {
                return;
            }
            const btn = document.getElementById(`${stage.id}Btn`);
            if (btn) {
                btn.addEventListener('click', () => this.runSingleStage(index));
            }
        });

        // Sync Notes button (standalone migration button)
        const syncNotesBtn = document.getElementById('syncNotesBtn');
        console.log('syncNotesBtn element:', syncNotesBtn);
        console.log('syncNotesBtn found:', !!syncNotesBtn);
        if (syncNotesBtn) {
            console.log('Adding click listener to syncNotesBtn');
            syncNotesBtn.addEventListener('click', () => {
                console.log('=== Sync Notes button clicked! ===');
                this.runSyncNotes();
            });
            console.log('Click listener added successfully');
        } else {
            console.error('syncNotesBtn element not found in DOM!');
        }

        // Generate report button
        const reportBtn = document.getElementById('generateReportBtn');
        console.log('generateReportBtn found:', !!reportBtn);
        if (reportBtn) {
            reportBtn.addEventListener('click', () => this.generateReport());
        }

        // Collapsible section icons
        ['migration', 'analysis', 'report'].forEach(section => {
            const el = document.getElementById(`${section}Section`);
            if (el) {
                el.addEventListener('show.bs.collapse', () => {
                    const icon = document.getElementById(`${section}Icon`);
                    if (icon) icon.classList.replace('fa-chevron-right', 'fa-chevron-down');
                });
                el.addEventListener('hide.bs.collapse', () => {
                    const icon = document.getElementById(`${section}Icon`);
                    if (icon) icon.classList.replace('fa-chevron-down', 'fa-chevron-right');
                });
            }
        });

        // Build selector event delegation
        // Use a named handler to prevent duplicate listeners
        this._buildSelectorHandler = (e) => {
            if (e.target.closest('.build-selector')) {
                e.preventDefault();
                const link = e.target.closest('.build-selector');
                const buildNumber = link.dataset.build;
                this.selectBuildForReport(buildNumber);
            }
        };
        document.addEventListener('click', this._buildSelectorHandler);

        // Clear console button
        const clearConsoleBtn = document.getElementById('clearConsole');
        if (clearConsoleBtn) {
            clearConsoleBtn.addEventListener('click', () => {
                this.console.clear();
                this.progressTracker.reset();
            });
        }
    }

    /**
     * Initialize tooltips
     */
    initializeTooltips() {
        const tooltips = document.querySelectorAll('[data-bs-toggle="tooltip"]');
        tooltips.forEach(el => {
            if (typeof bootstrap !== 'undefined' && bootstrap.Tooltip) {
                new bootstrap.Tooltip(el);
            }
        });
    }

    /**
     * Run full workflow - now uses async pattern
     */
    async runFullWorkflow() {
        // Use the new async workflow pattern
        return this.startAsyncWorkflow();
    }

    /**
     * Get stage message for progress display
     * @param {string} endpoint - Endpoint name
     * @param {string} buildNumber - Build number
     * @returns {string} Status message
     */
    getStageMessage(endpoint, buildNumber) {
        const messages = {
            'syncBuilds': `Syncing build data for ${buildNumber}...`,
            'syncTests': `Syncing test data for ${buildNumber}...`,
            'prepareAnalysisData': `Preparing analysis data for ${buildNumber}...`,
            'analyzeBuildData': `Analyzing build ${buildNumber}...`,
            'generateReport': `Generating report for ${buildNumber}...`
        };
        
        return messages[endpoint] || 'Processing...';
    }

    /**
     * Run single stage
     * @param {number} stageIndex - Stage index
     */
    async runSingleStage(stageIndex) {
        const stage = CONFIG.workflow.stages[stageIndex];
        if (!stage) return;

        this.console.info(`Running: ${stage.name}`);
        this.updateStageStatus(stageIndex, 'running');

        try {
            const success = await this.runStage(stage);

            if (success) {
                this.updateStageStatus(stageIndex, 'success');
                this.console.success(`${stage.name} completed`);
            } else {
                this.updateStageStatus(stageIndex, 'error');
                this.console.error(`${stage.name} failed - check error details above`);
            }

        } catch (error) {
            this.updateStageStatus(stageIndex, 'error');
            this.console.error(`${stage.name} error: ${error.message}`);
        }
    }

    /**
     * Run sync notes (standalone migration button)
     */
    async runSyncNotes() {
        console.log('=== runSyncNotes called ===');
        this.console.info('Syncing test notes...');
        showLoadingModal('Syncing test notes...');

        try {
            console.log('Calling API syncNotes method...');
            const response = await this.api.syncNotes({});

            hideLoadingModal();

            if (response && response.status === 'success') {
                this.console.success('Test notes synced successfully');
                
                // Show tracker stats if available
                if (response.tracker_stats) {
                    const statsDisplay = createTrackerStatsDisplay(response.tracker_stats);
                    if (statsDisplay) {
                        this.console.log(statsDisplay);
                    }
                }
                
                // Show message
                if (response.message) {
                    this.console.info(response.message);
                }
            } else {
                this.console.error('Failed to sync test notes');
            }

        } catch (error) {
            hideLoadingModal();
            this.console.error(`Sync notes error: ${error.message}`);
        }
    }

    /**
     * Show status message in a designated status area
     * @param {string} type - Status type (success, error, warning, info)
     * @param {string} message - Message to display
     */
    showStatus(type, message) {
        const statusDiv = document.getElementById('migration-status');
        if (!statusDiv) return;

        const badgeClass = type === 'success' ? 'alert-success' : 'alert-danger';
        statusDiv.innerHTML = `<div class="alert ${badgeClass}">${message}</div>`;
        statusDiv.style.display = 'block';
    }

    /**
     * Run a workflow stage
     * @param {Object} stage - Stage configuration
     * @returns {Promise<boolean>} Success status
     */
    async runStage(stage) {
        // Track modal state outside try-catch to ensure cleanup
        let modalShown = false;
        let modalTimer = null;
        
        try {
            // Get stage parameters
            const params = this.getStageParams(stage);

            // Validate parameters before showing modal
            const validationError = this.validateStageParams(stage, params);
            if (validationError) {
                // Show error immediately without modal
                const error = new Error(validationError);
                error.responseData = { message: validationError, status: 'error' };
                this.displayStageError(stage, error);
                return false;
            }

            // Start API call and timer
            modalTimer = setTimeout(() => {
                // Show modal only if request takes longer than 500ms
                showLoadingModal(`Running ${stage.name}...`);
                modalShown = true;
            }, 500);

            try {
                // Call API method
                const result = await this.api[stage.endpoint](params);

                // Determine if successful
                const status = determineFinalStatus(result);

                // Display result
                this.displayStageResult(stage, result);

                return status.status === 'success';

            } catch (error) {
                // Re-throw to be handled by outer catch
                throw error;
            }

        } catch (error) {
            console.error(`Stage ${stage.name} error:`, error);
            
            // Display detailed error information
            this.displayStageError(stage, error);
            
            return false;
        } finally {
            // Always clear timer and hide modal if it was shown
            if (modalTimer) {
                clearTimeout(modalTimer);
            }
            if (modalShown) {
                hideLoadingModal();
            }
        }
    }

    /**
     * Get parameters for stage
     * @param {Object} stage - Stage configuration
     * @returns {Object} Parameters
     */
    getStageParams(stage) {
        const params = {};
        
        // Try to get parameters from specific inputs first (Legacy compatibility)
        switch (stage.id) {
            case 'sync_builds':
                const start = document.getElementById('sync-builds-start');
                const end = document.getElementById('sync-builds-end');
                if (start && start.value) params.start_number = start.value;
                if (end && end.value) params.end_number = end.value;
                break;
                
            case 'sync_tests':
                const builds = document.getElementById('sync-tests-builds');
                if (builds && builds.value) {
                    params.build_numbers = builds.value.split(',').map(s => s.trim()).filter(s => s);
                }
                break;
                
            case 'analyze_notes':
                const useExistingAnalysis = document.getElementById('use-existing-analysis');
                if (useExistingAnalysis) {
                    params.use_existing_analysis = useExistingAnalysis.checked;
                }
                break;
                
            case 'analyze_results':
                const arBuild = document.getElementById('analyze-results-build-number');
                const arStatus = document.getElementById('analyze-results-consolidate-status');
                const arDebug = document.getElementById('debug-mode');
                
                if (arBuild && arBuild.value) params.build_number = arBuild.value;
                if (arStatus && arStatus.value && arStatus.value !== 'none') params.consolidate_status = parseInt(arStatus.value);
                if (arDebug) params.debug = arDebug.checked;
                break;
                
            case 'analyze_build':
                const abBuild = document.getElementById('analyze-build-number');
                const abStatus = document.getElementById('analyze-consolidate-status');
                
                if (abBuild && abBuild.value) params.build_number = abBuild.value;
                if (abStatus && abStatus.value && abStatus.value !== 'none') params.consolidate_status = parseInt(abStatus.value);
                break;
                
            case 'generate_report':
                const rBuild = document.getElementById('report-build-number');
                const rStatus = document.getElementById('report-consolidate-status');
                
                if (rBuild && rBuild.value) params.build_number = rBuild.value;
                if (rStatus && rStatus.value && rStatus.value !== 'none') params.consolidate_status = parseInt(rStatus.value);
                break;
        }

        // If no specific params found, try form data as fallback
        if (Object.keys(params).length === 0) {
            const form = document.getElementById('analysisForm');
            if (form) {
                const formData = new FormData(form);
                for (const [key, value] of formData.entries()) {
                    params[key] = value;
                }
            }
        }

        return params;
    }

    /**
     * Validate stage parameters
     * @param {Object} stage - Stage configuration
     * @param {Object} params - Parameters to validate
     * @returns {string|null} Error message if validation fails, null if valid
     */
    validateStageParams(stage, params) {
        switch (stage.id) {
            case 'sync_builds':
                // start_number or end_number should be provided
                if (!params.start_number && !params.end_number) {
                    return 'Start number or end number is required';
                }
                break;
                
            case 'sync_tests':
                // build_numbers is required and must be an array
                if (!params.build_numbers || !Array.isArray(params.build_numbers) || params.build_numbers.length === 0) {
                    return 'build_numbers array is required';
                }
                break;
                
            case 'analyze_results':
            case 'analyze_build':
            case 'generate_report':
                // build_number is required
                if (!params.build_number || params.build_number.trim() === '') {
                    return 'Build number is required';
                }
                break;
                
            // No validation needed for these stages
            case 'sync_notes':
            case 'store_rag':
            case 'store_notes':
            case 'analyze_notes':
                break;
                
            default:
                // Unknown stage, no validation
                break;
        }
        
        return null; // Valid
    }

    /**
     * Update stage status display
     * @param {number} stageIndex - Stage index
     * @param {string} status - Status (running, success, error)
     */
    updateStageStatus(stageIndex, status) {
        const statusEl = document.getElementById(`stage${stageIndex}Status`);
        if (!statusEl) return;

        const badgeClass = CONFIG.status.classes[status] || CONFIG.status.classes.info;
        const icon = CONFIG.status.icons[status] || CONFIG.status.icons.info;

        statusEl.className = `badge bg-${badgeClass}`;
        statusEl.innerHTML = `<i class="fas fa-${icon}"></i> ${status}`;
    }

    /**
     * Display stage result
     * @param {Object} stage - Stage configuration
     * @param {Object} result - Result data
     */
    displayStageResult(stage, result) {
        // Map stage to the correct status div
        let statusDivId;
        if (['sync_builds', 'sync_tests', 'sync_notes'].includes(stage.id)) {
            statusDivId = 'migration-status';
        } else if (['store_rag', 'store_notes', 'analyze_notes', 'analyze_results', 'analyze_build'].includes(stage.id)) {
            statusDivId = 'analysis-status';
        } else if (stage.id === 'generate_report') {
            statusDivId = 'report-status';
        } else {
            statusDivId = 'migration-status'; // Default
        }
        
        const resultDiv = document.getElementById(statusDivId);
        if (!resultDiv) return;

        const status = determineFinalStatus(result);
        const badgeClass = getStatusBadgeClass(status.status);
        const isSuccess = status.status === 'success';

        let html = `
            <div class="alert alert-${badgeClass}">
                <h6>${stage.name} Result</h6>
                <p>${status.message}</p>
        `;

        // Add rich tracker stats if available
        if (result.tracker_stats) {
            html += createTrackerStatsDisplay(result.tracker_stats, isSuccess);
        }

        // Add duration if available
        if (result.duration) {
            html += `<p class="mt-2"><small>Duration: ${formatDuration(result.duration)}</small></p>`;
        }
        
        // Add report URL if available
        if (result.report_url) {
            html += `
                <div class="mt-3">
                    <a href="${result.report_url}" class="btn btn-sm btn-success" target="_blank">
                        <i class="fas fa-external-link-alt"></i> View Report
                    </a>
                </div>
            `;
        }

        html += '</div>';

        resultDiv.innerHTML = html;
        resultDiv.style.display = 'block';
    }

    /**
     * Display stage error
     * @param {Object} stage - Stage configuration
     * @param {Error} error - Error object
     */
    displayStageError(stage, error) {
        // Map stage to the correct status div
        let statusDivId;
        if (['sync_builds', 'sync_tests', 'sync_notes'].includes(stage.id)) {
            statusDivId = 'migration-status';
        } else if (['store_rag', 'store_notes', 'analyze_notes', 'analyze_results', 'analyze_build'].includes(stage.id)) {
            statusDivId = 'analysis-status';
        } else if (stage.id === 'generate_report') {
            statusDivId = 'report-status';
        } else {
            statusDivId = 'migration-status'; // Default
        }
        
        const resultDiv = document.getElementById(statusDivId);
        if (!resultDiv) return;

        // Extract error information
        let errorMessage = 'An error occurred';
        let errorDetails = [];
        let trackerStats = null;
        let status = 'ERROR';

        // Try to parse error response
        if (error.message) {
            errorMessage = error.message;
        }

        // Check if error has response data (from API)
        if (error.responseData) {
            const data = error.responseData;
            
            if (data.message) errorMessage = data.message;
            if (data.detail) errorMessage = data.detail;
            if (data.tracker_stats) trackerStats = data.tracker_stats;
            if (data.status) status = data.status;
            if (data.errors) errorDetails = data.errors;
        }

        // Build error display HTML
        let html = `
            <div class="alert alert-danger">
                <h6><i class="fas fa-exclamation-triangle me-2"></i>${stage.name} Failed</h6>
                <p class="mb-2">${errorMessage}</p>
        `;

        // Add tracker stats if available
        if (trackerStats) {
            html += createTrackerStatsDisplay(trackerStats, false);
        } else {
            // Add basic error details if no tracker stats
            html += `
                <div class="tracker-stats mt-3">
                    <div class="job-info mb-2">
                        <span class="badge bg-danger">ERROR</span>
                        <small class="text-muted ms-2">API call failed</small>
                    </div>
            `;

            // Add error details
            if (errorDetails.length > 0) {
                html += '<div class="error-details mt-2">';
                html += '<div class="error-header mb-1"><small class="text-muted"><strong>Error Details:</strong></small></div>';
                html += '<div class="error-list">';
                
                errorDetails.slice(0, 5).forEach(detail => {
                    html += `
                        <div class="error-item mb-1 p-2" style="background-color: #fff3cd; border-left: 3px solid #ffc107; border-radius: 3px;">
                            <small class="text-warning">
                                <i class="fas fa-exclamation-circle me-1"></i>
                                <span style="font-family: monospace; font-size: 0.9em;">${detail}</span>
                            </small>
                        </div>
                    `;
                });
                
                if (errorDetails.length > 5) {
                    html += `<small class="text-muted">... and ${errorDetails.length - 5} more errors</small>`;
                }
                
                html += '</div></div>';
            }

            html += '</div>';
        }

        // Add troubleshooting tips
        html += `
            <div class="mt-3">
                <small class="text-muted">
                    <strong>Troubleshooting:</strong>
                    <ul class="mb-0 mt-1">
                        <li>Check if the backend service is running</li>
                        <li>Verify the build numbers and parameters are correct</li>
                        <li>Check the browser console for detailed error messages</li>
                        <li>Review the application logs for more information</li>
                    </ul>
                </small>
            </div>
        `;

        html += '</div>';

        resultDiv.innerHTML = html;
        resultDiv.style.display = 'block';
    }

    /**
     * Generate report only - calls /aba/api/generate/ directly (not through proxy)
     */
    async generateReport() {
        // Get build number from report input
        const buildNumberInput = document.getElementById('report-build-number');
        const buildNumber = buildNumberInput ? buildNumberInput.value.trim() : '';

        // Validate build number
        if (!buildNumber) {
            this.showReportError('Build number is required. Please enter a build number before generating a report.');
            return;
        }

        // Get consolidate status
        const consolidateStatusSelect = document.getElementById('report-consolidate-status');
        const consolidateStatusValue = consolidateStatusSelect ? consolidateStatusSelect.value : 'none';
        const consolidateStatus = consolidateStatusValue === 'none' ? null : parseInt(consolidateStatusValue);

        this.console.info('Generating report...');

        try {
            showLoadingModal('Generating report...');

            // Call /aba/api/generate/ directly with the payload
            const payload = {
                build_number: buildNumber,
                consolidate_status: consolidateStatus
            };

            console.log('Calling /aba/api/generate/ with payload:', payload);
            
            const result = await apiClient.post('/aba/api/generate/', payload, {
                timeout: CONFIG.api.timeout
            });

            hideLoadingModal();
            
            console.log('Generate report result:', result);
            
            // Check for success in response
            if (result.success === true || result.status === 'success') {
                this.console.success('Report generated!');
                
                // Show success message in report status
                const reportStatus = document.getElementById('report-status');
                if (reportStatus) {
                    const message = result.message || `Report for build ${buildNumber} has been generated successfully.`;
                    reportStatus.innerHTML = `
                        <div class="alert alert-success">
                            <h6><i class="fas fa-check-circle me-2"></i>Report Generated Successfully</h6>
                            <p>${message}</p>
                            <div class="mt-3">
                                <button class="btn btn-success" onclick="window.location.href='/aba/view-report/'">
                                    <i class="fas fa-list me-1"></i>View All Reports
                                </button>
                                <button class="btn btn-outline-secondary ms-2" onclick="location.reload()">
                                    <i class="fas fa-sync-alt me-1"></i>Refresh Page
                                </button>
                            </div>
                        </div>
                    `;
                    reportStatus.style.display = 'block';
                    reportStatus.scrollIntoView({ behavior: 'smooth', block: 'center' });
                }

                // Refresh the recent reports section
                await this.refreshRecentReports();
                
            } else {
                this.console.error('Report generation failed');
                
                // Show error
                const errorMessage = result.message || result.error || 'Report generation failed';
                this.showReportError(errorMessage);
            }

        } catch (error) {
            hideLoadingModal();
            console.error('Generate report error:', error);
            this.console.error('Failed to generate report');
            
            // Display error
            const errorMessage = error.responseData?.message || error.message || 'An error occurred while generating the report';
            this.showReportError(errorMessage);
        }
    }

    /**
     * Refresh the recent reports section
     */
    async refreshRecentReports() {
        try {
            this.console.info('Refreshing recent reports...');
            
            // Reload the page to show the new report
            // This is the simplest approach since the reports list is server-rendered
            setTimeout(() => {
                location.reload();
            }, 2000);
            
        } catch (error) {
            console.error('Error refreshing recent reports:', error);
            // Fallback to page reload
            setTimeout(() => {
                location.reload();
            }, 2000);
        }
    }

    /**
     * Display report generation error
     * @param {Error} error - Error object
     */
    displayReportError(error) {
        const reportStatus = document.getElementById('report-status');
        if (!reportStatus) return;

        // Extract error information
        let errorMessage = 'An error occurred while generating the report';
        let errorDetails = [];
        let trackerStats = null;

        if (error.message) {
            errorMessage = error.message;
        }

        // Check if error has response data (from API)
        if (error.responseData) {
            const data = error.responseData;
            
            if (data.message) errorMessage = data.message;
            if (data.detail) errorMessage = data.detail;
            if (data.tracker_stats) trackerStats = data.tracker_stats;
            if (data.errors) errorDetails = data.errors;
        }

        // Build error display HTML
        let html = `
            <div class="alert alert-danger">
                <h6><i class="fas fa-exclamation-triangle me-2"></i>Report Generation Failed</h6>
                <p class="mb-2">${errorMessage}</p>
        `;

        // Add tracker stats if available
        if (trackerStats) {
            html += createTrackerStatsDisplay(trackerStats, false);
        } else {
            // Add basic error info
            html += `
                <div class="tracker-stats mt-3">
                    <div class="job-info mb-2">
                        <span class="badge bg-danger">ERROR</span>
                        <small class="text-muted ms-2">API call failed</small>
                    </div>
            `;

            // Add error details
            if (errorDetails.length > 0) {
                html += '<div class="error-details mt-2">';
                html += '<div class="error-header mb-1"><small class="text-muted"><strong>Error Details:</strong></small></div>';
                html += '<div class="error-list">';
                
                errorDetails.slice(0, 5).forEach(detail => {
                    html += `
                        <div class="error-item mb-1 p-2" style="background-color: #fff3cd; border-left: 3px solid #ffc107; border-radius: 3px;">
                            <small class="text-warning">
                                <i class="fas fa-exclamation-circle me-1"></i>
                                <span style="font-family: monospace; font-size: 0.9em;">${detail}</span>
                            </small>
                        </div>
                    `;
                });
                
                if (errorDetails.length > 5) {
                    html += `<small class="text-muted">... and ${errorDetails.length - 5} more errors</small>`;
                }
                
                html += '</div></div>';
            }

            html += '</div>';
        }

        // Add troubleshooting tips
        html += `
            <div class="mt-3">
                <small class="text-muted">
                    <strong>Troubleshooting:</strong>
                    <ul class="mb-0 mt-1">
                        <li>Ensure the build number exists in the database</li>
                        <li>Check if analysis has been completed for this build</li>
                        <li>Verify backend service is running and accessible</li>
                        <li>Check browser console and application logs for details</li>
                    </ul>
                </small>
            </div>
        `;

        html += '</div>';

        reportStatus.innerHTML = html;
        reportStatus.style.display = 'block';
    }

    /**
     * Select build for report generation
     * @param {string} buildNumber - Build number to select
     */
    selectBuildForReport(buildNumber) {
        // Fill in the report build number field
        const reportBuildInput = document.getElementById('report-build-number');
        if (reportBuildInput) {
            reportBuildInput.value = buildNumber;
        }
        
        // Fill in the analyze results build number field
        const analyzeResultsBuildInput = document.getElementById('analyze-results-build-number');
        if (analyzeResultsBuildInput) {
            analyzeResultsBuildInput.value = buildNumber;
        }
        
        // Fill in the analyze build number field
        const analyzeBuildInput = document.getElementById('analyze-build-number');
        if (analyzeBuildInput) {
            analyzeBuildInput.value = buildNumber;
        }
        
        this.console.info(`Selected build: ${buildNumber}`);
        
        // Optionally scroll to the report section
        const reportSection = document.getElementById('reportSection');
        if (reportSection) {
            reportSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
    }

    /**
     * Show workflow success message
     * @param {string} buildNumber - Build number
     * @param {Array} stageResults - Results from each stage
     */
    showWorkflowSuccess(buildNumber, stageResults) {
        const reportStatus = document.getElementById('report-status');
        if (!reportStatus) return;

        // Get the last stage result for report URL
        const lastStage = stageResults[stageResults.length - 1];
        const reportUrl = lastStage.result?.report_url || '';

        let html = `
            <div class="alert alert-success" style="background-color: #d1e7dd; border: 1px solid #badbcc; padding: 1.5rem; border-radius: 0.375rem;">
                <h5 style="color: #0f5132; margin-bottom: 1rem;">
                    <i class="fas fa-check-circle me-2"></i>Full Workflow Completed Successfully for Build ${buildNumber}
                </h5>
        `;

        // Add each stage
        stageResults.forEach((stage, index) => {
            const stageNumber = index + 1;
            html += `
                <div style="margin-bottom: 1rem;">
                    <h6 style="color: #0f5132; margin-bottom: 0.5rem;">
                        Stage ${stageNumber}: ${stage.name}
                        <span class="badge bg-success ms-2">
                            <i class="fas fa-check me-1"></i>Success
                        </span>
                    </h6>
                    <p style="color: #6c757d; margin-bottom: 0; font-size: 0.9rem;">${stage.message}</p>
                </div>
            `;
        });

        // Add refresh button if we have a report URL
        if (reportUrl) {
            html += `
                <div style="margin-top: 1.5rem; padding-top: 1rem; border-top: 1px solid #badbcc;">
                    <a href="${reportUrl}" class="btn btn-outline-primary" target="_blank">
                        <i class="fas fa-sync-alt me-1"></i>Refresh to See New Report
                    </a>
                </div>
            `;
        }

        html += '</div>';

        reportStatus.innerHTML = html;
        reportStatus.style.display = 'block';

        // Scroll to status
        reportStatus.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }

    /**
     * Show workflow error message
     * @param {string} buildNumber - Build number
     * @param {Array} stageResults - Results from each stage (including failed one)
     * @param {Error} error - Error that stopped the workflow
     */
    showWorkflowError(buildNumber, stageResults, error) {
        const reportStatus = document.getElementById('report-status');
        if (!reportStatus) return;

        const failedStageIndex = stageResults.findIndex(s => !s.success);
        const failedStage = failedStageIndex >= 0 ? stageResults[failedStageIndex] : null;

        let html = `
            <div class="alert alert-danger" style="padding: 1.5rem; border-radius: 0.375rem;">
                <h5 style="margin-bottom: 1rem;">
                    <i class="fas fa-exclamation-triangle me-2"></i>Full Workflow Failed for Build ${buildNumber}
                </h5>
                <p style="margin-bottom: 1rem;">
                    The workflow failed at stage ${failedStageIndex + 1}: ${failedStage?.name || 'Unknown'}
                </p>
        `;

        // Show completed stages
        stageResults.forEach((stage, index) => {
            const stageNumber = index + 1;
            const badgeClass = stage.success ? 'bg-success' : 'bg-danger';
            const icon = stage.success ? 'check' : 'times';
            const statusText = stage.success ? 'Success' : 'Failed';

            html += `
                <div style="margin-bottom: 1rem;">
                    <h6 style="margin-bottom: 0.5rem;">
                        Stage ${stageNumber}: ${stage.name}
                        <span class="badge ${badgeClass} ms-2">
                            <i class="fas fa-${icon} me-1"></i>${statusText}
                        </span>
                    </h6>
                    <p style="color: #6c757d; margin-bottom: 0; font-size: 0.9rem;">${stage.message}</p>
                </div>
            `;
        });

        // Add error details
        if (error.responseData) {
            html += `
                <div style="margin-top: 1rem; padding: 1rem; background-color: #fff3cd; border-left: 3px solid #ffc107; border-radius: 3px;">
                    <strong>Error Details:</strong>
                    <p style="margin-bottom: 0; margin-top: 0.5rem; font-family: monospace; font-size: 0.9rem;">
                        ${error.responseData.message || error.message || 'Unknown error'}
                    </p>
                </div>
            `;
        }

        html += '</div>';

        reportStatus.innerHTML = html;
        reportStatus.style.display = 'block';

        // Scroll to status
        reportStatus.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }

    /**
     * Show report generation error
     * @param {string} errorMessage - Error message to display
     */
    showReportError(errorMessage) {
        const reportStatus = document.getElementById('report-status');
        if (!reportStatus) return;

        const html = `
            <div class="alert alert-danger">
                <h6><i class="fas fa-exclamation-triangle me-2"></i>Error</h6>
                <p style="margin-bottom: 0;">${errorMessage}</p>
            </div>
        `;

        reportStatus.innerHTML = html;
        reportStatus.style.display = 'block';

        // Scroll to status
        reportStatus.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }

    /**
     * Start async workflow (new async pattern)
     */
    async startAsyncWorkflow() {
        if (this.workflowRunning) {
            console.warn('Workflow already running');
            return;
        }

        const buildNumberInput = document.getElementById('report-build-number');
        const buildNumber = buildNumberInput ? buildNumberInput.value.trim() : '';

        if (!buildNumber) {
            this.showReportError('Build number is required.');
            return;
        }

        const consolidateStatusSelect = document.getElementById('report-consolidate-status');
        const consolidateStatusValue = consolidateStatusSelect ? consolidateStatusSelect.value : 'none';
        const consolidateStatus = consolidateStatusValue === 'none' ? 0 : parseInt(consolidateStatusValue);

        this.workflowRunning = true;
        
        // Reset and show progress tracker
        this.progressTracker.reset();
        this.progressTracker.show();
        this.progressTracker.log('Starting full workflow...', 'info');

        try {
            // Start the workflow (returns immediately with task_id)
            const response = await apiClient.post(CONFIG.asyncApi.startWorkflow, {
                build_number: buildNumber,
                consolidate_status: consolidateStatus
            });

            if (response.task_id) {
                this.progressTracker.log(`Task started (ID: ${response.task_id})`, 'success');
                this.startPolling(response.task_id);
            } else {
                throw new Error('No task ID received');
            }

        } catch (error) {
            console.error('Failed to start workflow:', error);
            this.progressTracker.error('Failed to start workflow: ' + error.message);
            this.workflowRunning = false;
        }
    }

    /**
     * Start polling for task status
     * @param {string} taskId - Task ID to poll
     */
    startPolling(taskId) {
        this.pollingService = new ABAPollingService({
            onProgress: (progress, message) => {
                this.progressTracker.updateProgress(progress, message);
            },
            onStageChange: (stageNum, totalStages, stageName, message) => {
                this.progressModal.updateStage(stageNum, stageName, message);
            },
            onLog: (logEntry) => {
                // Parse log entry for type (extract from timestamp format)
                const isError = logEntry.toLowerCase().includes('error') || logEntry.includes('❌');
                const isWarning = logEntry.includes('⚠️');
                const type = isError ? 'error' : (isWarning ? 'warning' : 'info');
                this.progressTracker.log(logEntry, type);
            },
            onComplete: (data) => {
                this.handleWorkflowComplete(data);
            },
            onError: (data) => {
                this.handleWorkflowError(data);
            }
        });

        this.pollingService.start(taskId);
    }

    /**
     * Handle workflow completion
     * @param {Object} data - Completion data
     */
    handleWorkflowComplete(data) {
        this.progressTracker.complete('Workflow completed successfully!');
        this.progressModal.showSuccess('Full workflow completed');
        this.workflowRunning = false;

        // Show result with report link
        if (data.result) {
            const buildNumber = data.result.build_number;
            const reportCount = data.result.report_count || 0;
            
            const reportStatus = document.getElementById('report-status');
            if (reportStatus) {
                const html = `
                    <div class="alert alert-success">
                        <h6><i class="fas fa-check-circle me-2"></i>Success</h6>
                        <p>Full workflow completed for build ${buildNumber}</p>
                        <p>Generated ${reportCount} report(s)</p>
                        <div class="mt-3">
                            <button class="btn btn-sm btn-primary" onclick="window.abaAnalysisManager.refreshRecentReports()">
                                <i class="fas fa-sync-alt"></i> Refresh Reports
                            </button>
                        </div>
                    </div>
                `;
                reportStatus.innerHTML = html;
                reportStatus.style.display = 'block';
            }
            
            // Refresh recent reports
            this.refreshRecentReports();
        }
    }

    /**
     * Handle workflow error
     * @param {Object} data - Error data
     */
    handleWorkflowError(data) {
        this.progressTracker.error(data.message || 'Workflow failed');
        this.progressModal.showError(data.error || 'Unknown error', data.stage_number || 0);
        this.workflowRunning = false;
        
        const reportStatus = document.getElementById('report-status');
        if (reportStatus) {
            const html = `
                <div class="alert alert-danger">
                    <h6><i class="fas fa-exclamation-triangle me-2"></i>Error</h6>
                    <p>${data.message || 'Workflow failed'}</p>
                    ${data.error ? `<p><small>Details: ${data.error}</small></p>` : ''}
                </div>
            `;
            reportStatus.innerHTML = html;
            reportStatus.style.display = 'block';
        }
    }

    /**
     * Run Store RAG Data using async pattern with Celery
     */
    async runStoreRagDataAsync() {
        if (this.workflowRunning) {
            console.warn('A workflow is already running');
            return;
        }

        this.workflowRunning = true;
        
        // Reset and show progress tracker
        this.progressTracker.reset();
        this.progressTracker.show();
        this.progressTracker.log('Starting Store RAG Data...', 'info');

        try {
            // Build number is optional for Store RAG Data
            // It can process all pending records if not specified
            const response = await apiClient.post(CONFIG.asyncApi.startStoreRag, {});

            if (response.task_id) {
                this.progressTracker.log(`Task started (ID: ${response.task_id})`, 'success');
                this.progressTracker.log(response.message || 'Processing...', 'info');
                this.startPollingForTask(response.task_id, 'store_rag_data');
            } else {
                throw new Error('No task ID received');
            }

        } catch (error) {
            console.error('Failed to start Store RAG Data:', error);
            this.progressTracker.error('Failed to start Store RAG Data: ' + error.message);
            this.workflowRunning = false;
            
            // Show error in analysis status
            const analysisStatus = document.getElementById('analysis-status');
            if (analysisStatus) {
                analysisStatus.innerHTML = `
                    <div class="alert alert-danger">
                        <h6><i class="fas fa-exclamation-triangle me-2"></i>Error</h6>
                        <p>Failed to start Store RAG Data: ${error.message}</p>
                    </div>
                `;
                analysisStatus.style.display = 'block';
            }
        }
    }

    /**
     * Run Analyze Results using async pattern with Celery
     */
    async runAnalyzeResultsAsync() {
        if (this.workflowRunning) {
            console.warn('A workflow is already running');
            return;
        }

        // Get build number from analyze results input
        const buildNumberInput = document.getElementById('analyze-results-build-number');
        const buildNumber = buildNumberInput ? buildNumberInput.value.trim() : '';

        if (!buildNumber) {
            this.showAnalysisError('Build number is required for Analyze Results.');
            return;
        }

        // Get consolidate status
        const consolidateStatusSelect = document.getElementById('analyze-results-consolidate-status');
        const consolidateStatusValue = consolidateStatusSelect ? consolidateStatusSelect.value : 'none';
        const consolidateStatus = consolidateStatusValue === 'none' ? null : parseInt(consolidateStatusValue);

        // Get debug mode
        const debugCheckbox = document.getElementById('debug-mode');
        const debug = debugCheckbox ? debugCheckbox.checked : false;

        this.workflowRunning = true;
        
        // Reset and show progress tracker
        this.progressTracker.reset();
        this.progressTracker.show();
        this.progressTracker.log(`Starting Analyze Results for build ${buildNumber}...`, 'info');

        try {
            const response = await apiClient.post(CONFIG.asyncApi.startAnalyzeResults, {
                build_number: buildNumber,
                consolidate_status: consolidateStatus,
                debug: debug
            });

            if (response.task_id) {
                this.progressTracker.log(`Task started (ID: ${response.task_id})`, 'success');
                this.progressTracker.log(response.message || 'Processing...', 'info');
                this.startPollingForTask(response.task_id, 'analyze_results');
            } else {
                throw new Error('No task ID received');
            }

        } catch (error) {
            console.error('Failed to start Analyze Results:', error);
            this.progressTracker.error('Failed to start Analyze Results: ' + error.message);
            this.workflowRunning = false;
            this.showAnalysisError('Failed to start Analyze Results: ' + error.message);
        }
    }

    /**
     * Start polling for a specific task type
     * @param {string} taskId - Task ID to poll
     * @param {string} taskType - Type of task (store_rag_data, analyze_results, etc.)
     */
    startPollingForTask(taskId, taskType) {
        this.pollingService = new ABAPollingService({
            onProgress: (progress, message) => {
                this.progressTracker.updateProgress(progress, message);
            },
            onStageChange: (stageNum, totalStages, stageName, message) => {
                this.progressModal.updateStage(stageNum, stageName, message);
            },
            onLog: (logEntry) => {
                // Parse log entry for type (extract from timestamp format)
                const isError = logEntry.toLowerCase().includes('error') || logEntry.includes('❌');
                const isWarning = logEntry.includes('⚠️');
                const type = isError ? 'error' : (isWarning ? 'warning' : 'info');
                this.progressTracker.log(logEntry, type);
            },
            onComplete: (data) => {
                this.handleTaskComplete(data, taskType);
            },
            onError: (data) => {
                this.handleTaskError(data, taskType);
            }
        });

        this.pollingService.start(taskId);
    }

    /**
     * Handle task completion for various task types
     * @param {Object} data - Completion data
     * @param {string} taskType - Type of task
     */
    handleTaskComplete(data, taskType) {
        this.progressTracker.complete(`${this.getTaskTypeName(taskType)} completed successfully!`);
        this.workflowRunning = false;

        const result = data.result || {};
        const statusDiv = document.getElementById('analysis-status');
        
        if (statusDiv) {
            let html = `
                <div class="alert alert-success">
                    <h6><i class="fas fa-check-circle me-2"></i>${this.getTaskTypeName(taskType)} Completed</h6>
            `;
            
            if (result.build_number) {
                html += `<p>Build: ${result.build_number}</p>`;
            }
            
            if (result.total_processed !== undefined) {
                html += `<p>Total Processed: ${result.total_processed}</p>`;
            }
            
            if (result.created_count !== undefined || result.updated_count !== undefined) {
                html += `<p>Created: ${result.created_count || 0}, Updated: ${result.updated_count || 0}</p>`;
            }
            
            if (result.error_count !== undefined && result.error_count > 0) {
                html += `<p class="text-warning">Errors: ${result.error_count}</p>`;
            }
            
            html += '</div>';
            
            statusDiv.innerHTML = html;
            statusDiv.style.display = 'block';
            statusDiv.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
    }

    /**
     * Handle task error for various task types
     * @param {Object} data - Error data
     * @param {string} taskType - Type of task
     */
    handleTaskError(data, taskType) {
        this.progressTracker.error(data.message || `${this.getTaskTypeName(taskType)} failed`);
        this.workflowRunning = false;
        
        const statusDiv = document.getElementById('analysis-status');
        if (statusDiv) {
            const html = `
                <div class="alert alert-danger">
                    <h6><i class="fas fa-exclamation-triangle me-2"></i>${this.getTaskTypeName(taskType)} Failed</h6>
                    <p>${data.message || 'Task failed'}</p>
                    ${data.error ? `<p><small>Details: ${data.error}</small></p>` : ''}
                </div>
            `;
            statusDiv.innerHTML = html;
            statusDiv.style.display = 'block';
        }
    }

    /**
     * Get human-readable task type name
     * @param {string} taskType - Task type identifier
     * @returns {string} Human-readable name
     */
    getTaskTypeName(taskType) {
        const names = {
            'store_rag_data': 'Store RAG Data',
            'analyze_results': 'Analyze Results',
            'full_workflow': 'Full Workflow'
        };
        return names[taskType] || taskType;
    }

    /**
     * Show analysis error message
     * @param {string} errorMessage - Error message to display
     */
    showAnalysisError(errorMessage) {
        const analysisStatus = document.getElementById('analysis-status');
        if (!analysisStatus) return;

        const html = `
            <div class="alert alert-danger">
                <h6><i class="fas fa-exclamation-triangle me-2"></i>Error</h6>
                <p style="margin-bottom: 0;">${errorMessage}</p>
            </div>
        `;

        analysisStatus.innerHTML = html;
        analysisStatus.style.display = 'block';
        analysisStatus.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
}

// Initialize on DOM ready
console.log('=== ABA Analysis Main.js Loaded ===');

function initializeManager() {
    // Prevent duplicate initialization
    if (window.abaAnalysisManager) {
        console.log('ABAAnalysisManager already initialized, skipping duplicate initialization');
        return;
    }
    
    console.log('=== Initializing ABA Analysis Manager ===');
    console.log('Creating ABAAnalysisManager instance...');
    
    window.abaAnalysisManager = new ABAAnalysisManager();
    
    console.log('Calling init...');
    window.abaAnalysisManager.init();
    
    console.log('=== ABA Analysis Manager Ready ===');
}

// Check if DOM is already loaded (common with type="module" scripts)
// Use a flag to prevent duplicate initialization attempts
if (!window._abaAnalysisInitialized) {
    window._abaAnalysisInitialized = true;
    
    if (document.readyState === 'loading') {
        console.log('Document is still loading, waiting for DOMContentLoaded...');
        document.addEventListener('DOMContentLoaded', initializeManager);
    } else {
        console.log('Document already loaded, initializing immediately...');
        initializeManager();
    }
} else {
    console.log('ABA Analysis module already processed, skipping...');
}

export default ABAAnalysisManager;
