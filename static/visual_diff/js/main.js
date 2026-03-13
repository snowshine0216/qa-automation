/**
 * Visual Diff Analysis - Main Entry Point
 * Orchestrates all components for visual diff analysis
 */

import CONFIG from './config.js';
import VisualDiffAPI from './services/visual-diff-api.js';
import PollingService from './services/polling-service.js';
import ProgressTracker from './components/progress-tracker.js';
import LazyImageLoader from './components/lazy-image-loader.js';
import ImageViewer from './components/image-viewer.js';
import ReportRenderer from './components/report-renderer.js';
import TestDetailsModal from './components/test-details-modal.js';
import { analysisModeManager } from './analysis-mode.js';
import { escapeHtml, getQueryParam } from './utils/helpers.js';

class VisualDiffAnalyzer {
    constructor() {
        console.log('VisualDiffAnalyzer initialized - Modular Version');

        // Initialize services
        this.api = new VisualDiffAPI();
        this.pollingService = null;

        // Initialize components
        this.progressTracker = new ProgressTracker({
            progressBarId: 'progressBar',
            consoleId: 'consoleOutput',
            statusTextId: 'progressText'
        });

        this.lazyImageLoader = new LazyImageLoader();
        this.imageViewer = new ImageViewer({ modalId: 'imageModal' });
        this.reportRenderer = new ReportRenderer();
        this.testDetailsModal = new TestDetailsModal();
        
        // Wire up view details callback
        this.reportRenderer.setViewDetailsCallback((testCase, groupName) => {
            this.testDetailsModal.show(testCase, groupName);
        });

        // State
        this.currentTaskId = null;
        this.analysisRunning = false;
        this.currentReport = null;
        
        this.init();
    }

    /**
     * Initialize the analyzer
     */
    init() {
        this.progressTracker.log('Initializing Visual Diff Analyzer...', 'info');
        this.updateConnectionStatus('connecting');

        // Initialize lazy loading
        this.lazyImageLoader.init();

        // Setup event listeners
        this.setupEventListeners();

        this.updateConnectionStatus('connected');
        this.progressTracker.log('System initialized (polling mode)', 'success');
        
        // Check for URL parameters and pre-fill form
        this.checkUrlParameters();
        
        // Check for report_id in URL and load stored report
        this.checkAndLoadStoredReport();
    }

    /**
     * Setup event listeners
     */
    setupEventListeners() {
        // Prevent form submission
        const form = document.getElementById('analysisForm');
        if (form) {
            form.addEventListener('submit', (e) => {
                e.preventDefault();
                this.startAnalysis();
            });
        }

        // Start analysis button
        const startBtn = document.getElementById('startAnalysisBtn');
        if (startBtn) {
            startBtn.addEventListener('click', (e) => {
                e.preventDefault();
                this.startAnalysis();
            });
        }

        // Image click handlers (delegated)
        document.addEventListener('click', (e) => {
            if (e.target.classList.contains('image-thumbnail')) {
                const imageUrl = e.target.dataset.fullUrl || e.target.src;
                const title = e.target.alt || 'Image';
                this.imageViewer.show(imageUrl, title);
            }
        });
        // Clear console
        const clearBtn = document.getElementById('clearConsole');
        if (clearBtn) {
            clearBtn.addEventListener('click', () => {
                this.progressTracker.console.clear();
                this.progressTracker.log('Console cleared', 'info');
            });
        }
    }

    /**
     * Start analysis
     */
    async startAnalysis() {
        if (this.analysisRunning) {
            console.warn('Analysis already running');
            return;
        }

        try {
            this.analysisRunning = true;
            this.progressTracker.reset();
            this.progressTracker.show();
            this.progressTracker.log('Starting analysis...', 'info');

            // Get form data
            const formData = this.getFormData();

            // Determine which API endpoint to call based on analysis mode
            let response;
            if (formData.analysis_mode === 'debug') {
                // Call debug-specific endpoint (no jenkins_url required)
                response = await this.api.startDebugAnalysis(formData);
            } else {
                // Call standard analysis endpoint (requires jenkins_url)
                response = await this.api.startAnalysis(formData);
            }

            if (response.task_id) {
                this.currentTaskId = response.task_id;
                this.progressTracker.log(`Analysis started (Task ID: ${response.task_id})`, 'success');

                // Start polling
                this.startPolling(response.task_id);
            } else {
                throw new Error('No task ID received');
            }

        } catch (error) {
            console.error('Failed to start analysis:', error);
            this.progressTracker.error('Failed to start analysis');
            this.analysisRunning = false;
        }
    }

    /**
     * Get form data with proper type conversion for API
     * @returns {Object} Form data matching API snake_case parameters
     */
    getFormData() {
        const form = document.getElementById('analysisForm');
        if (!form) {
            throw new Error('Analysis form not found');
        }

        // Get values directly from form elements for proper type handling
        const jenkinsUrl = document.getElementById('jenkinsUrl')?.value?.trim();
        const username = document.getElementById('username')?.value?.trim() || '';
        const apiToken = document.getElementById('apiToken')?.value?.trim() || '';
        const maxJobsValue = document.getElementById('maxJobs')?.value?.trim();
        const visionModel = document.getElementById('visionModel')?.value;
        
        // NEW: Single cache toggle (replaces useDb + forceRefresh)
        const cacheEnabled = document.getElementById('cacheEnabled')?.checked ?? true;
        
        // Get analysis mode data (includes feature_context if applicable)
        const modeData = analysisModeManager.getFormData();

        // Build data object with snake_case keys matching API
        const data = {
            jenkins_url: jenkinsUrl,
            username: username,
            api_token: apiToken,
            cache_enabled: cacheEnabled,  // NEW: simplified cache control
            vision_model: visionModel,
            ...modeData  // Spreads analysis_mode and feature_context
        };

        // Only include max_jobs if a value is provided
        if (maxJobsValue) {
            data.max_jobs = parseInt(maxJobsValue, 10);
        }

        return data;
    }

    /**
     * Start polling for task status
     * @param {string} taskId - Task ID
     */
    startPolling(taskId) {
        this.pollingService = new PollingService({
            onComplete: (data) => this.handleComplete(data),
            onError: (data) => this.handleError(data),
            onProgress: (progress) => this.handleProgress(progress),
            onStatusUpdate: (data) => this.handleStatusUpdate(data)
        });

        this.pollingService.start(taskId);
    }

    /**
     * Handle task completion
     * @param {Object} data - Completion data
     */
    async handleComplete(data) {
        console.log('Analysis complete:', data);
        this.progressTracker.complete('Analysis completed successfully!');
        this.analysisRunning = false;

        // Check if we have a report_id that needs to be fetched
        if (data.report && data.report.report_id) {
            try {
                this.progressTracker.log(`Fetching detailed report (ID: ${data.report.report_id})...`, 'info');
                
                // Fetch the detailed report using the report_id
                // This is the ONLY place we fetch the detailed report to avoid duplicate calls
                const detailedReport = await this.api.getDetailedReport(data.report.report_id);
                
                // Transform new API format (test_analyses) to renderer format (groups)
                const transformedReport = this.transformReportData(detailedReport);
                
                // Store and render the complete report
                this.currentReport = transformedReport;
                this.renderReport(transformedReport);
                
                // Update URL to the new report_id without page reload
                const newUrl = new URL(window.location.href);
                newUrl.searchParams.set('report_id', data.report.report_id);
                window.history.replaceState({}, '', newUrl);
                
                this.progressTracker.log(`Report loaded and rendered (ID: ${data.report.report_id})`, 'success');
            } catch (error) {
                console.error('Failed to fetch detailed report:', error);
                this.progressTracker.log('Failed to load detailed report', 'error');
                // Fall back to displaying whatever data we have (still transform it)
                const fallbackReport = this.transformReportData(data.report);
                this.currentReport = fallbackReport;
                this.renderReport(fallbackReport);
            }
        } else if (data.report) {
            // Legacy path: report data may still need transformation
            const legacyReport = this.transformReportData(data.report);
            this.currentReport = legacyReport;
            this.renderReport(legacyReport);
            
            // If we're on a report_id page, update the URL to the new report
            const currentReportId = getQueryParam('report_id');
            if (currentReportId && data.report.id) {
                // Update URL to new report_id without page reload
                const newUrl = new URL(window.location.href);
                newUrl.searchParams.set('report_id', data.report.id);
                window.history.replaceState({}, '', newUrl);
                
                this.progressTracker.log(`Page updated to show new report (ID: ${data.report.id})`, 'success');
            }
        }
    }

    /**
     * Handle task error
     * @param {Object} data - Error data
     */
    handleError(data) {
        console.error('Analysis failed:', data);
        this.progressTracker.error(data.message || 'Analysis failed');
        this.analysisRunning = false;
    }

    /**
     * Handle progress update
     * @param {number} progress - Progress percentage
     */
    handleProgress(progress) {
        this.progressTracker.updateProgress(progress);
    }

    /**
     * Handle status update
     * @param {Object} data - Status data
     */
    handleStatusUpdate(data) {
        if (data.message) {
            this.progressTracker.log(data.message, 'info');
        }
    }

    /**
     * Render report using ReportRenderer component
     * @param {Object} report - Report data
     */
    renderReport(report) {
        // Use the ReportRenderer component
        this.reportRenderer.render(report);

        // Refresh lazy loading for new images
        this.lazyImageLoader.refresh();

        // Log summary to console
        this.progressTracker.log(`Report: ${report.total_tests || 0} tests, ${report.failed_tests || 0} failed, ${report.passed_tests || 0} passed`, 'info');
    }

    /**
     * Update connection status badge
     * @param {string} status - Status (connected, disconnected, connecting)
     */
    updateConnectionStatus(status) {
        const statusBadge = document.getElementById('connectionStatus');
        if (statusBadge) {
            statusBadge.className = `badge bg-${this.getStatusColor(status)}`;
            statusBadge.textContent = status.charAt(0).toUpperCase() + status.slice(1);
        }
    }

    /**
     * Get status color
     * @param {string} status - Status string
     * @returns {string} Bootstrap color class suffix
     */
    getStatusColor(status) {
        const colors = {
            'connected': 'success',
            'disconnected': 'danger',
            'connecting': 'warning'
        };
        return colors[status] || 'secondary';
    }
    
    /**
     * Check URL parameters and pre-fill form fields
     */
    checkUrlParameters() {
        const jenkinsUrl = getQueryParam('jenkins_url');
        const visionModel = getQueryParam('vision_model');
        
        if (jenkinsUrl) {
            const jenkinsUrlInput = document.getElementById('jenkinsUrl');
            if (jenkinsUrlInput) {
                jenkinsUrlInput.value = jenkinsUrl;
                this.progressTracker.log('Jenkins URL pre-filled from URL parameter', 'info');
            }
        }
        
        if (visionModel) {
            const visionModelSelect = document.getElementById('visionModel');
            if (visionModelSelect) {
                // Check if the model exists in the select options
                const option = Array.from(visionModelSelect.options).find(
                    opt => opt.value === visionModel
                );
                if (option) {
                    visionModelSelect.value = visionModel;
                    this.progressTracker.log('Vision model pre-filled from URL parameter', 'info');
                }
            }
        }
    }
    
    /**
     * Check for stored report in sessionStorage and load it
     */
    checkAndLoadStoredReport() {
        const reportId = getQueryParam('report_id');
        
        if (reportId) {
            const storedData = sessionStorage.getItem('viewReportData');
            
            if (storedData) {
                try {
                    const reportData = JSON.parse(storedData);
                    console.log('Loading stored report:', reportData);
                    
                    // Check if this is a debug mode report
                    if (reportData.analysis_mode === 'debug') {
                        this.loadDebugReportFromHistory(reportData);
                        return;
                    }
                    
                    // Pre-fill form with stored values
                    if (reportData.jenkins_url) {
                        const jenkinsUrlInput = document.getElementById('jenkinsUrl');
                        if (jenkinsUrlInput) {
                            jenkinsUrlInput.value = reportData.jenkins_url;
                        }
                    }
                    
                    if (reportData.vision_model) {
                        const visionModelSelect = document.getElementById('visionModel');
                        if (visionModelSelect) {
                            visionModelSelect.value = reportData.vision_model;
                        }
                    }
                    
                    // Pre-fill analysis mode and feature context
                    if (reportData.analysis_mode || reportData.feature_context) {
                        analysisModeManager.setFormData(reportData);
                        this.progressTracker.log(
                            `Analysis mode: ${reportData.analysis_mode || 'standard'}` +
                            (reportData.feature_context ? ' (with feature context)' : ''),
                            'info'
                        );
                    }
                    
                    // Transform new API format to old renderer format if needed
                    const transformedData = this.transformReportData(reportData);
                    
                    // Render the report
                    this.currentReport = transformedData;
                    this.renderReport(transformedData);
                    
                    // Display cost metrics for ALL analysis modes
                    if (reportData.cost_metrics) {
                        this.displayCostMetrics(reportData.cost_metrics, reportData.analysis_mode);
                    }
                    
                    // Clear sessionStorage after loading
                    sessionStorage.removeItem('viewReportData');
                    
                    // Log to console
                    this.progressTracker.log(`Loaded stored report (ID: ${reportId})`, 'success');
                    
                } catch (error) {
                    console.error('Failed to parse stored report data:', error);
                    this.progressTracker.log('Failed to load stored report', 'error');
                }
            } else {
                console.warn('report_id in URL but no stored data found');
                this.progressTracker.log('Report data not found in session', 'warning');
            }
        }
    }
    
    /**
     * Load debug report on page load
     * Restores form state and displays previous analysis results
     * @param {Object} reportData - Report data from sessionStorage
     */
    loadDebugReportFromHistory(reportData) {
        console.log('Loading debug mode report from history:', reportData);
        
        // Set form to debug mode
        if (analysisModeManager) {
            analysisModeManager.setFormData({
                analysis_mode: 'debug',
                debug_context: reportData.feature_context  // Stored in feature_context field
            });
            this.progressTracker.log('Debug mode context restored', 'info');
            
            // Check if we should prefill URLs
            const shouldPrefill = sessionStorage.getItem('prefillDebugUrls');
            if (shouldPrefill === 'true') {
                // Extract image URLs from test_analyses (first test case)
                // Path: test_analyses[0].image_results[0].image_data.original_urls
                const testAnalysis = reportData.test_analyses?.[0];
                const imageResult = testAnalysis?.image_results?.[0];
                if (imageResult?.image_data?.original_urls) {
                    analysisModeManager.prefillDebugImageUrls(imageResult.image_data.original_urls);
                    this.progressTracker.log('Image URLs prefilled from report', 'success');
                }
                sessionStorage.removeItem('prefillDebugUrls');
            }
        }
        
        // Transform and render the report
        const transformedData = this.transformReportData(reportData);
        this.currentReport = transformedData;
        this.renderReport(transformedData);
        
        // Display cost metrics (uses unified container in Analysis Report section)
        if (reportData.cost_metrics) {
            this.displayCostMetrics(reportData.cost_metrics, 'debug');
        }
        
        // Update button text to indicate re-run
        const startBtn = document.getElementById('startAnalysisBtn');
        if (startBtn) {
            startBtn.textContent = 'Re-run Analysis';
        }
        
        // Clear sessionStorage after loading
        sessionStorage.removeItem('viewReportData');
        
        this.progressTracker.log(`Loaded debug report (ID: ${reportData.id})`, 'success');
    }
    
    /**
     * Display cost metrics for ALL analysis modes (standard, regression, feature_change, debug)
     * Uses the unified reportCostMetrics container in the Analysis Report section
     * @param {Object} metrics - Cost metrics object
     * @param {string} analysisMode - The analysis mode (standard, regression, feature_change, debug)
     */
    displayCostMetrics(metrics, analysisMode) {
        const container = document.getElementById('reportCostMetrics');
        if (!container) return;
        
        const costDisplay = metrics.estimated_cost_usd 
            ? `$${metrics.estimated_cost_usd.toFixed(6)}`
            : 'N/A';
        const timeDisplay = this.formatTime(metrics.response_time_ms);
        const modelDisplay = this.formatModel(metrics.model_used);
        const modeDisplay = this.formatAnalysisMode(analysisMode);
        
        container.innerHTML = `
            <div class="alert alert-info cost-summary">
                <div class="metrics-row">
                    <div class="metric-title">
                        <i class="fas fa-chart-line me-2"></i>Analysis Metrics
                    </div>
                    <div class="metric-item">
                        <strong>Cost:</strong> ${costDisplay}
                    </div>
                    <div class="metric-item">
                        <strong>Time:</strong> ${timeDisplay}
                    </div>
                    <div class="metric-item">
                        <strong>Model:</strong> ${modelDisplay}
                    </div>
                    <div class="metric-item">
                        <strong>Tests:</strong> ${metrics.test_count || 1}
                    </div>
                    <div class="metric-item">
                        <strong>Mode:</strong> ${modeDisplay}
                    </div>
                </div>
            </div>
        `;
    }
    
    /**
     * Format analysis mode for display
     * @param {string} mode - Analysis mode (standard, regression, feature_change, debug)
     * @returns {string} Formatted mode name
     */
    formatAnalysisMode(mode) {
        if (!mode) return 'Standard';
        const modeMap = {
            'standard': 'Standard',
            'regression': 'Regression',
            'feature_change': 'Feature Change',
            'debug': 'Debug'
        };
        return modeMap[mode] || mode.charAt(0).toUpperCase() + mode.slice(1);
    }
    
    /**
     * Format time helper (matches helpers.js)
     * @param {number} ms - Time in milliseconds
     * @returns {string} Formatted time string
     */
    formatTime(ms) {
        if (!ms) return 'N/A';
        if (ms < 1000) return `${ms}ms`;
        return `${(ms / 1000).toFixed(2)}s`;
    }
    
    /**
     * Format model helper (matches helpers.js)
     * @param {string} model - Full model identifier
     * @returns {string} Display name
     */
    formatModel(model) {
        if (!model) return 'Unknown';
        return model.includes('/') ? model.split('/').pop() : model;
    }
    
    /**
     * Transform new API report format to old renderer format
     * @param {Object} reportData - Report data from API
     * @returns {Object} Transformed report data
     */
    transformReportData(reportData) {
        // If already in old format (has groups), return as-is
        if (reportData.likely_failed_groups || reportData.likely_passed_groups) {
            return reportData;
        }
        
        // If in new format (has test_analyses), transform it
        if (reportData.test_analyses && Array.isArray(reportData.test_analyses)) {
            console.log('Transforming new API format to old renderer format');
            
            // Group test analyses by group_name and result
            const groupsMap = {
                failed: new Map(),
                passed: new Map(),
                review: new Map()
            };
            
            reportData.test_analyses.forEach(test => {
                // Determine which category this test belongs to
                // Needs Human Review only happens if likely_passed is true AND needs_review is true
                // If likely_passed is false, categorize as likely failed regardless of needs_review
                let category;
                if (test.test_likely_passed === false) {
                    category = 'failed';
                } else if (test.test_likely_passed === true && test.needs_human_review) {
                    category = 'review';
                } else if (test.test_likely_passed === true) {
                    category = 'passed';
                } else {
                    // Default to failed for null/undefined cases
                    category = 'failed';
                }
                
                const groupName = test.group_name || 'Unknown';
                
                // Get or create group
                if (!groupsMap[category].has(groupName)) {
                    groupsMap[category].set(groupName, {
                        job_name: groupName,
                        test_url: test.test_url || '',
                        test_cases: []
                    });
                }
                
                // Transform test analysis to test case format
                const testCase = {
                    test_id: test.test_id,
                    test_name: test.scenario || test.test_id,
                    test_url: test.test_url,
                    status: test.match_result || 'unknown',
                    // Keep both field names for compatibility
                    likely_passed: test.test_likely_passed,
                    test_likely_passed: test.test_likely_passed,
                    needs_review: test.needs_human_review,
                    needs_human_review: test.needs_human_review,
                    categories: this.extractCategories(test.differences),
                    differences: test.differences || [],
                    groupName: groupName,
                    // Cost metrics for modal display
                    cost_metrics: test.cost_metrics || null
                };
                
                // Add image URLs from API response
                // Priority: image_results with original_urls (contains actual URLs)
                // Fallback: images array (may only contain minio_keys without full URLs)
                const imageResults = test.image_results || [];
                const images = test.images || [];
                
                // Check if image_results has original_urls (preferred source)
                const hasOriginalUrls = imageResults.length > 0 && 
                    imageResults[0]?.image_data?.original_urls;
                
                if (hasOriginalUrls) {
                    // Use image_results with image_data.original_urls
                    const firstImgResult = imageResults[0];
                    const imageData = firstImgResult.image_data || {};
                    const originalUrls = imageData.original_urls || {};
                    
                    // Set main image URLs for card display
                    testCase.expected_image_url = originalUrls.baseline || '';
                    testCase.actual_image_url = originalUrls.current || '';
                    testCase.diff_image_url = originalUrls.mismatch || '';
                    
                    // Store all images for modal display
                    testCase.images = imageResults.map(imgResult => {
                        const data = imgResult.image_data || {};
                        const urls = data.original_urls || {};
                        
                        return {
                            screenshot_name: imgResult.screenshot_name || '',
                            baseline_image_url: urls.baseline || '',
                            current_image_url: urls.current || '',
                            mismatch_image_url: urls.mismatch || '',
                            differences: imgResult.differences || []
                        };
                    });
                } else if (images.length > 0) {
                    // Fallback: images array with expected_url, actual_url, mismatch_url
                    const firstImg = images[0];
                    
                    // Set main image URLs for card display
                    testCase.expected_image_url = firstImg.expected_url || firstImg.baseline_url || '';
                    testCase.actual_image_url = firstImg.actual_url || firstImg.current_url || '';
                    testCase.diff_image_url = firstImg.mismatch_url || firstImg.diff_url || '';
                    
                    // Store all images for modal display
                    testCase.images = images.map(img => {
                        return {
                            screenshot_name: img.screenshot_name || '',
                            baseline_image_url: img.expected_url || img.baseline_url || '',
                            current_image_url: img.actual_url || img.current_url || '',
                            mismatch_image_url: img.mismatch_url || img.diff_url || '',
                            differences: img.differences || []
                        };
                    });
                }
                
                groupsMap[category].get(groupName).test_cases.push(testCase);
            });
            
            // Convert maps to arrays
            return {
                ...reportData,
                likely_failed_groups: Array.from(groupsMap.failed.values()),
                likely_passed_groups: Array.from(groupsMap.passed.values()),
                needs_human_review_groups: Array.from(groupsMap.review.values())
            };
        }
        
        // Return as-is if format is unknown
        return reportData;
    }
    
    /**
     * Extract category names from differences array
     * @param {Array} differences - Array of difference objects
     * @returns {Array} Array of category strings
     */
    extractCategories(differences) {
        if (!differences || !Array.isArray(differences)) return [];
        
        const categories = new Set();
        differences.forEach(diff => {
            if (diff.category) {
                categories.add(diff.category);
            }
        });
        
        return Array.from(categories);
    }
}

/**
 * Toggle a collapsible section
 * @param {string} sectionId - The ID of the section to toggle
 */
function toggleSection(sectionId) {
    const section = document.getElementById(sectionId);
    const icon = document.getElementById(`${sectionId}Icon`);
    
    if (section) {
        const isCollapsed = section.style.display === 'none';
        section.style.display = isCollapsed ? 'block' : 'none';
        
        if (icon) {
            icon.classList.toggle('fa-chevron-down', isCollapsed);
            icon.classList.toggle('fa-chevron-right', !isCollapsed);
        }
    }
}

/**
 * Expand all collapsible sections
 */
function expandAllSections() {
    const sections = document.querySelectorAll('.collapsible-content');
    sections.forEach(section => {
        section.style.display = 'block';
    });
    
    const icons = document.querySelectorAll('.section-toggle-icon');
    icons.forEach(icon => {
        icon.classList.remove('fa-chevron-right');
        icon.classList.add('fa-chevron-down');
    });
}

/**
 * Collapse all collapsible sections
 */
function collapseAllSections() {
    const sections = document.querySelectorAll('.collapsible-content');
    sections.forEach(section => {
        section.style.display = 'none';
    });
    
    const icons = document.querySelectorAll('.section-toggle-icon');
    icons.forEach(icon => {
        icon.classList.remove('fa-chevron-down');
        icon.classList.add('fa-chevron-right');
    });
}

// Expose functions globally for onclick handlers in template
window.toggleSection = toggleSection;
window.expandAllSections = expandAllSections;
window.collapseAllSections = collapseAllSections;

/**
 * Initialize the application
 * Uses document.readyState check to handle DOMContentLoaded timing with webpack
 * See docs/WEBPACK_MODULE_LOADING_FIX.md for details
 */
function initializeApp() {
    console.log('Initializing Visual Diff Analyzer...');
    window.visualDiffAnalyzer = new VisualDiffAnalyzer();
}

// Handle DOMContentLoaded timing issue with webpack deferred loading
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initializeApp);
} else {
    // DOM already ready, run immediately
    initializeApp();
}

export default VisualDiffAnalyzer;
