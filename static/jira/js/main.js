/**
 * Jira Test Set Copy - Main Entry Point
 * Orchestrates all components for Jira test set copy
 */

import CONFIG from './config.js';
import JiraAPI from './services/jira-api.js';
import JobPollingService from './services/job-polling-service.js';
import Linkbar from './components/linkbar.js';
import SprintMappingManager from './components/sprint-mapping.js';
import HistoryManager from './components/history-manager.js';
import ConfirmationModal from './components/confirmation-modal.js';
import { showLoadingModal, hideLoadingModal } from '@utils/modal-manager.js';

/**
 * Show a toast notification
 * @param {string} message - Message to display
 * @param {string} type - 'success', 'error', 'info', 'warning'
 * @param {number} duration - Duration in ms (default 3000)
 */
function showToast(message, type = 'success', duration = 3000) {
    // Remove existing toast if any
    const existingToast = document.querySelector('.jira-toast');
    if (existingToast) {
        existingToast.remove();
    }

    // Create toast element
    const toast = document.createElement('div');
    toast.className = `jira-toast jira-toast-${type}`;
    toast.innerHTML = `
        <div class="jira-toast-content">
            <i class="fas ${type === 'success' ? 'fa-check-circle' : type === 'error' ? 'fa-exclamation-circle' : type === 'warning' ? 'fa-exclamation-triangle' : 'fa-info-circle'} me-2"></i>
            <span>${message}</span>
        </div>
    `;

    document.body.appendChild(toast);

    // Trigger animation
    requestAnimationFrame(() => {
        toast.classList.add('show');
    });

    // Auto-remove after duration
    setTimeout(() => {
        toast.classList.remove('show');
        setTimeout(() => toast.remove(), 300);
    }, duration);
}

class JiraTestSetCopy {
    constructor() {
        console.log('JiraTestSetCopy initialized - Modular Version');

        // Initialize services
        this.api = new JiraAPI();
        this.pollingService = null;

        // Initialize components
        this.sprintLinkbar = null;
        this.projectLinkbar = null;
        this.releaseLinkbar = null;
        this.stageLinkbar = null;
        this.sprintMappingManager = null;
        this.historyManager = null;
        this.confirmationModal = null;

        // State
        this.currentJobId = null;
        this.pendingJobId = null;  // Job ID from test/preview (pending_confirmation status)
        this.sprints = [];
        this.projects = [];
        this.releases = [];
        this.versions = [];

        // Register cleanup on page navigation
        this._registerAppCleanup();
    }

    /**
     * Register application-level cleanup handlers
     * @private
     */
    _registerAppCleanup() {
        window.addEventListener("beforeunload", () => {
        this.cleanup();
        });
    }

    /**
     * Cleanup resources before page unload
     */
    cleanup() {
        if (this.pollingService) {
            console.log("Cleaning up polling service");
            this.pollingService.dispose();
            this.pollingService = null;
        }
    }

    /**
     * Initialize the application
     */
    async init() {
        console.log('Initializing Jira Test Set Copy...');

        try {
            // Initialize basic components first (that don't need data)
            this.historyManager = new HistoryManager('jobHistoryContainer', this);
            this.confirmationModal = new ConfirmationModal('confirmCopyModal');

            // Load initial data
            await this.loadInitialData();

            // Initialize data-dependent components
            this.initializeLinkbars();
            this.initializeSprintMapping();
            this.populateTargetReleaseDropdown();

            // Setup event listeners
            this.setupEventListeners();

            console.log('Jira Test Set Copy ready');
        } catch (error) {
            console.error('Initialization failed:', error);
        }
    }

    /**
     * Load initial data - calls all required APIs
     */
    async loadInitialData() {
        showLoadingModal('Loading data...');

        try {
            // Load all data in parallel for better performance
            const [projectsData, sprintsData, versionsData] = await Promise.all([
                this.api.loadProjects(),
                this.api.loadSprintsAndVersions(),
                this.api.loadProjectsAndReleases()
            ]);

            // Process projects - API returns array directly or object with projects
            if (Array.isArray(projectsData)) {
                this.projects = projectsData.map(p => ({
                    id: p.key || p.id,
                    name: p.name || p.key
                }));
            } else if (projectsData.projects) {
                this.projects = projectsData.projects;
            } else {
                this.projects = [];
            }

            // Process sprints - API returns object with sprints array or array directly
            if (Array.isArray(sprintsData)) {
                this.sprints = sprintsData.map(s => ({
                    id: s.id || s.name,
                    name: s.name
                }));
            } else if (sprintsData.sprints) {
                this.sprints = sprintsData.sprints;
            } else {
                this.sprints = [];
            }

            // Process versions/releases - API returns object with versions or array directly
            if (Array.isArray(versionsData)) {
                this.versions = versionsData.map(v => ({
                    id: v.id || v.name,
                    name: v.name
                }));
            } else if (versionsData.versions) {
                this.versions = versionsData.versions;
            } else {
                this.versions = [];
            }

            // Releases are typically same as versions
            this.releases = this.versions;

            console.log('Data loaded:', {
                projects: this.projects.length,
                sprints: this.sprints.length,
                versions: this.versions.length
            });

            // Update confirmation modal with sprints data for name lookup
            if (this.confirmationModal) {
                this.confirmationModal.setSprints(this.sprints);
            }

        } catch (error) {
            console.error('Error loading initial data:', error);
            throw error;
        } finally {
            hideLoadingModal();
        }
    }

    /**
     * Initialize linkbars
     */
    initializeLinkbars() {
        // Sprint linkbar
        this.sprintLinkbar = new Linkbar({
            linkbarId: 'sprintLinkbar',
            searchId: 'sprintSearch',
            summaryId: 'sprintSummary',
            items: this.sprints,
            onSelectionChange: (selected) => {
                this.onSprintSelectionChange(selected);
                this.updateSubmitButtonState();
            }
        });

        // Project linkbar
        this.projectLinkbar = new Linkbar({
            linkbarId: 'projectLinkbar',
            searchId: 'projectSearch',
            summaryId: 'projectSummary',
            items: this.projects,
            onSelectionChange: (selected) => {
                this.onProjectSelectionChange(selected);
                this.updateSubmitButtonState();
            }
        });

        // Release linkbar
        this.releaseLinkbar = new Linkbar({
            linkbarId: 'releaseLinkbar',
            searchId: 'releaseSearch',
            summaryId: 'releaseSummary',
            items: this.releases,
            onSelectionChange: (selected) => {
                this.onReleaseSelectionChange(selected);
                this.updateSubmitButtonState();
            }
        });

        // Stage linkbar is static (already in HTML), just setup click handlers
        this.setupStageLinkbar();
        
        // Initial button state
        this.updateSubmitButtonState();
    }

    /**
     * Setup stage linkbar click handlers
     */
    setupStageLinkbar() {
        const stageLinkbar = document.getElementById('stageLinkbar');
        if (!stageLinkbar) return;

        const stageItems = stageLinkbar.querySelectorAll('.linkbar-item');
        stageItems.forEach(item => {
            item.addEventListener('click', () => {
                item.classList.toggle('selected');
                this.updateStageSummary();
                this.updateSubmitButtonState();
            });
        });
    }

    /**
     * Update stage summary display with badges
     */
    updateStageSummary() {
        const stageLinkbar = document.getElementById('stageLinkbar');
        const stageSummary = document.getElementById('stageSummary');
        if (!stageLinkbar || !stageSummary) return;

        const selectedStages = Array.from(stageLinkbar.querySelectorAll('.linkbar-item.selected'))
            .map(item => item.dataset.value || item.textContent.trim());

        if (selectedStages.length === 0) {
            stageSummary.innerHTML = '<span class="text-muted">No stages selected</span>';
        } else {
            // Display as badges for visual consistency
            const displayStages = selectedStages.slice(0, 5);
            const remainingCount = selectedStages.length - 5;
            
            const badgesHtml = displayStages.map(stage => 
                `<span class="badge bg-primary me-1 mb-1">${this.escapeHtml(stage)}</span>`
            ).join('');
            
            const moreHtml = remainingCount > 0 
                ? `<span class="badge bg-secondary me-1 mb-1">+${remainingCount} more</span>`
                : '';

            stageSummary.innerHTML = badgesHtml + moreHtml;
        }
    }

    /**
     * Update Submit Copy Job button state based on selections
     * Button is enabled only when: project, release, stage, target release, AND sprint mapping are all configured
     */
    updateSubmitButtonState() {
        const submitBtn = document.getElementById('submitCopyJobBtn');
        if (!submitBtn) return;

        // Check required selections
        const hasProjects = this.projectLinkbar && this.projectLinkbar.getSelected().length > 0;
        const hasReleases = this.releaseLinkbar && this.releaseLinkbar.getSelected().length > 0;
        
        // Check stage selection
        const stageLinkbar = document.getElementById('stageLinkbar');
        const hasStages = stageLinkbar && stageLinkbar.querySelectorAll('.linkbar-item.selected').length > 0;
        
        // Check target release
        const targetReleaseSelect = document.getElementById('targetReleaseSelect');
        const hasTargetRelease = targetReleaseSelect && targetReleaseSelect.value !== '';
        
        // Check sprint mapping is configured (at least one valid mapping with target sprint)
        const hasSprintMapping = this.sprintMappingManager && this.sprintMappingManager.isValid();

        // Enable button only if all required fields are selected including sprint mapping
        const isValid = hasProjects && hasReleases && hasStages && hasTargetRelease && hasSprintMapping;
        submitBtn.disabled = !isValid;

        // Update button appearance for better UX
        if (isValid) {
            submitBtn.classList.remove('btn-secondary');
            submitBtn.classList.add('btn-primary');
        } else {
            submitBtn.classList.remove('btn-primary');
            submitBtn.classList.add('btn-secondary');
        }

        // Update tooltip to indicate what's missing
        const missingItems = [];
        if (!hasProjects) missingItems.push('project');
        if (!hasReleases) missingItems.push('release');
        if (!hasStages) missingItems.push('stage');
        if (!hasTargetRelease) missingItems.push('target release');
        if (!hasSprintMapping) missingItems.push('sprint mapping');
        
        submitBtn.title = isValid 
            ? 'Click to submit copy job' 
            : `Please configure: ${missingItems.join(', ')}`;
    }

    /**
     * Populate target release dropdown with versions data
     */
    populateTargetReleaseDropdown() {
        const targetReleaseSelect = document.getElementById('targetReleaseSelect');
        if (!targetReleaseSelect) return;

        // Clear existing options except the placeholder
        targetReleaseSelect.innerHTML = '<option value="">Select Target Release</option>';

        // Add version options
        this.versions.forEach(version => {
            const option = document.createElement('option');
            option.value = version.id || version.name;
            option.textContent = version.name;
            targetReleaseSelect.appendChild(option);
        });
    }

    /**
     * Initialize sprint mapping manager
     */
    initializeSprintMapping() {
        this.sprintMappingManager = new SprintMappingManager('sprintMappingContainer', this.sprints);
        
        // Listen for mapping changes to update button state
        this.sprintMappingManager.onMappingChange = (mappings, isValid) => {
            this.updateSubmitButtonState();
        };
        
        // Add mapping button handler
        const addBtn = document.getElementById('addSprintMappingBtn');
        if (addBtn) {
            addBtn.addEventListener('click', () => {
                this.sprintMappingManager.addMapping();
            });
        }
    }

    /**
     * Setup event listeners
     */
    setupEventListeners() {
        // Test filter button
        const testBtn = document.getElementById('testFilterBtn');
        if (testBtn) {
            testBtn.addEventListener('click', () => this.testFilter());
        }

        // Submit job button (opens confirmation modal)
        const submitBtn = document.getElementById('submitJobBtn');
        if (submitBtn) {
            submitBtn.addEventListener('click', () => this.initiateJobSubmission());
        }

        // Submit Copy Job button (main button)
        const submitCopyJobBtn = document.getElementById('submitCopyJobBtn');
        if (submitCopyJobBtn) {
            submitCopyJobBtn.addEventListener('click', () => this.initiateJobSubmission());
            // Button state will be managed by updateSubmitButtonState
        }

        // Target release change should update button state
        const targetReleaseSelect = document.getElementById('targetReleaseSelect');
        if (targetReleaseSelect) {
            targetReleaseSelect.addEventListener('change', () => this.updateSubmitButtonState());
        }

        // Load Saved Filters button
        const loadSavedFiltersBtn = document.getElementById('loadSavedFiltersBtn');
        if (loadSavedFiltersBtn) {
            loadSavedFiltersBtn.addEventListener('click', () => this.loadSavedFilters());
        }

        // Save Filter button
        const saveFilterBtn = document.getElementById('saveFilterBtn');
        if (saveFilterBtn) {
            saveFilterBtn.addEventListener('click', () => this.showSaveFilterModal());
        }

        // Confirm Save Filter button
        const confirmSaveFilterBtn = document.getElementById('confirmSaveFilterBtn');
        if (confirmSaveFilterBtn) {
            confirmSaveFilterBtn.addEventListener('click', () => this.saveFilter());
        }

        // Clear Filter button
        const clearFilterBtn = document.getElementById('clearFilterBtn');
        if (clearFilterBtn) {
            clearFilterBtn.addEventListener('click', () => this.clearFilter());
        }

        // Configure confirmation modal callbacks
        if (this.confirmationModal) {
            this.confirmationModal.onConfirm = () => this.confirmAndExecuteJob();
            this.confirmationModal.onCancel = () => this.cancelPendingJob();
        }
    }

    /**
     * Load and display saved filters
     */
    async loadSavedFilters() {
        try {
            // Show the modal immediately with loading state
            const modal = new bootstrap.Modal(document.getElementById('loadSavedFiltersModal'));
            modal.show();
            
            // Show loading in the table
            const tbody = document.querySelector('#savedFiltersTable tbody');
            if (tbody) {
                tbody.innerHTML = '<tr><td colspan="5" class="text-center text-muted"><i class="fas fa-spinner fa-spin me-2"></i>Loading saved filters...</td></tr>';
            }
            
            const data = await this.api.getSavedFilters();
            const filters = data.saved_filters || [];

            // Populate the modal with data
            this.populateSavedFiltersModal(filters);

        } catch (error) {
            console.error('Error loading saved filters:', error);
            showToast('Failed to load saved filters: ' + error.message, 'error');
            
            // Close the modal on error
            const modalEl = document.getElementById('loadSavedFiltersModal');
            const modal = bootstrap.Modal.getInstance(modalEl);
            if (modal) modal.hide();
        }
    }

    /**
     * Populate the saved filters modal with data
     * @param {Array} filters - Array of saved filter objects
     */
    populateSavedFiltersModal(filters) {
        const tbody = document.querySelector('#savedFiltersTable tbody');
        if (!tbody) return;

        if (filters.length === 0) {
            tbody.innerHTML = '<tr><td colspan="5" class="text-center text-muted">No saved filters found</td></tr>';
            return;
        }

        tbody.innerHTML = filters.map(filter => `
            <tr>
                <td>${this.escapeHtml(filter.saved_name)}</td>
                <td>${filter.usage_count || 0}</td>
                <td>${filter.is_favorite ? '<i class="fas fa-star text-warning"></i>' : ''}</td>
                <td>${new Date(filter.created_at).toLocaleString()}</td>
                <td>
                    <button class="btn btn-sm btn-outline-primary me-1" onclick="window.jiraTestSetCopy.loadFilter(${filter.id})" title="Load Filter">
                        <i class="fas fa-upload"></i>
                    </button>
                    <button class="btn btn-sm btn-outline-danger" onclick="window.jiraTestSetCopy.deleteFilter(${filter.id})" title="Delete Filter">
                        <i class="fas fa-trash"></i>
                    </button>
                </td>
            </tr>
        `).join('');
    }

    /**
     * Load a specific saved filter
     * @param {number} filterId - Filter ID to load
     */
    async loadFilter(filterId) {
        try {
            // Close the modal immediately for better UX
            const modalEl = document.getElementById('loadSavedFiltersModal');
            const modal = bootstrap.Modal.getInstance(modalEl);
            if (modal) modal.hide();

            // Get the filter details from the API using the service
            const filter = await this.api.getFilterDetails(filterId);
            const criteria = filter.filter_criteria || {};

            // Clear all selections first for a clean slate
            if (this.sprintLinkbar) this.sprintLinkbar.clearSelection();
            if (this.projectLinkbar) this.projectLinkbar.clearSelection();
            if (this.releaseLinkbar) this.releaseLinkbar.clearSelection();
            this.applyStageSelection([]);

            // Apply the filter criteria to the UI
            // Handle both field naming conventions (source_sprints vs sprint)
            const sprints = criteria.source_sprints || criteria.sprint || [];
            if (sprints.length > 0 && this.sprintLinkbar) {
                const sprintValues = Array.isArray(sprints) ? sprints : [sprints];
                this.sprintLinkbar.selectItems(sprintValues);
            }

            // Handle both field naming conventions (target_projects vs project)
            const projects = criteria.target_projects || criteria.project || [];
            if (projects.length > 0 && this.projectLinkbar) {
                const projectValues = Array.isArray(projects) ? projects : [projects];
                this.projectLinkbar.selectItems(projectValues);
            }

            // Handle both field naming conventions (releases vs release)
            const releases = criteria.releases || criteria.release || [];
            if (releases.length > 0 && this.releaseLinkbar) {
                const releaseValues = Array.isArray(releases) ? releases : [releases];
                this.releaseLinkbar.selectItems(releaseValues);
            }

            // Handle stages
            const stages = criteria.stages || criteria.stage || [];
            if (stages.length > 0) {
                const stageValues = Array.isArray(stages) ? stages : [stages];
                this.applyStageSelection(stageValues);
            }

            // Handle keywords
            if (criteria.keywords) {
                const keywordsInput = document.getElementById('keywordsInput');
                if (keywordsInput) {
                    keywordsInput.value = criteria.keywords;
                }
            }

            // Update submit button state after loading filter
            this.updateSubmitButtonState();

            // Show success toast
            showToast('Filter loaded successfully!', 'success');

        } catch (error) {
            console.error('Error loading filter:', error);
            showToast('Failed to load filter: ' + error.message, 'error');
        }
    }

    /**
     * Apply stage selection from saved filter
     * @param {Array} stages - Array of stage values to select
     */
    applyStageSelection(stages) {
        const stageLinkbar = document.getElementById('stageLinkbar');
        if (!stageLinkbar) return;

        // Clear all selections first
        stageLinkbar.querySelectorAll('.linkbar-item').forEach(item => {
            item.classList.remove('selected');
        });

        // Select the saved stages
        stages.forEach(stage => {
            const item = stageLinkbar.querySelector(`[data-value="${stage}"]`);
            if (item) item.classList.add('selected');
        });

        this.updateStageSummary();
    }

    /**
     * Delete a saved filter
     * @param {number} filterId - Filter ID to delete
     */
    async deleteFilter(filterId) {
        if (!confirm('Are you sure you want to delete this saved filter?')) {
            return;
        }

        try {
            await this.api.deleteFilter(filterId);
            
            // Reload the filters list
            await this.loadSavedFilters();
            showToast('Filter deleted successfully!', 'success');
            
        } catch (error) {
            console.error('Error deleting filter:', error);
            showToast('Failed to delete filter: ' + error.message, 'error');
        }
    }

    /**
     * Show save filter modal
     */
    showSaveFilterModal() {
        const modal = new bootstrap.Modal(document.getElementById('saveFilterModal'));
        modal.show();
    }

    /**
     * Save current filter configuration
     */
    async saveFilter() {
        const filterName = document.getElementById('filterName')?.value?.trim();
        const isFavorite = document.getElementById('isFavorite')?.checked || false;

        if (!filterName) {
            showToast('Please enter a filter name', 'warning');
            return;
        }

        try {
            const filterCriteria = this.getCurrentFilterCriteria();

            await this.api.saveFilter({
                saved_name: filterName,
                filter_criteria: filterCriteria,
                is_favorite: isFavorite
            });

            // Close the modal
            const modalEl = document.getElementById('saveFilterModal');
            const modal = bootstrap.Modal.getInstance(modalEl);
            if (modal) modal.hide();

            // Clear the form
            document.getElementById('filterName').value = '';
            document.getElementById('isFavorite').checked = false;

            showToast('Filter saved successfully!', 'success');

        } catch (error) {
            console.error('Error saving filter:', error);
            showToast('Failed to save filter: ' + error.message, 'error');
        }
    }

    /**
     * Get current filter criteria from UI
     * @returns {Object} Filter criteria object
     */
    getCurrentFilterCriteria() {
        const stageLinkbar = document.getElementById('stageLinkbar');
        const selectedStages = stageLinkbar 
            ? Array.from(stageLinkbar.querySelectorAll('.linkbar-item.selected')).map(item => item.dataset.value)
            : [];

        const keywordsInput = document.getElementById('keywordsInput');
        const keywords = keywordsInput ? keywordsInput.value : '';

        return {
            source_sprints: this.sprintLinkbar ? this.sprintLinkbar.getSelected() : [],
            target_projects: this.projectLinkbar ? this.projectLinkbar.getSelected() : [],
            releases: this.releaseLinkbar ? this.releaseLinkbar.getSelected() : [],
            stages: selectedStages,
            keywords: keywords
        };
    }

    /**
     * Clear all filter selections
     */
    clearFilter() {
        if (this.sprintLinkbar) this.sprintLinkbar.clearSelection();
        if (this.projectLinkbar) this.projectLinkbar.clearSelection();
        if (this.releaseLinkbar) this.releaseLinkbar.clearSelection();

        // Clear stage selections
        const stageLinkbar = document.getElementById('stageLinkbar');
        if (stageLinkbar) {
            stageLinkbar.querySelectorAll('.linkbar-item').forEach(item => {
                item.classList.remove('selected');
            });
            this.updateStageSummary();
        }

        // Clear keywords
        const keywordsInput = document.getElementById('keywordsInput');
        if (keywordsInput) {
            keywordsInput.value = '';
        }

        // Update button state after clearing
        this.updateSubmitButtonState();
    }

    /**
     * Escape HTML to prevent XSS
     * @param {string} text - Text to escape
     * @returns {string} Escaped text
     */
    escapeHtml(text) {
        if (!text) return '';
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    /**
     * Show job details modal
     * @param {string} jobId - Job ID to show details for
     */
    async showJobDetails(jobId) {
        try {
            // Show the job details modal immediately with loading state
            const jobDetailsContent = document.getElementById('jobDetailsContent');
            if (jobDetailsContent) {
                jobDetailsContent.innerHTML = `
                    <div class="text-center py-5">
                        <div class="spinner-border text-primary mb-3" role="status">
                            <span class="visually-hidden">Loading...</span>
                        </div>
                        <p class="text-muted">Loading job details...</p>
                    </div>
                `;
            }

            const modal = new bootstrap.Modal(document.getElementById('jobDetailsModal'));
            modal.show();

            // Call the job report API
            const response = await fetch(CONFIG.api.endpoints.jobReport(jobId));
            if (!response.ok) throw new Error('Failed to load job details');

            const report = await response.json();

            // Populate the modal with actual data
            this.populateJobDetailsModal(report, jobId);

        } catch (error) {
            console.error('Error loading job details:', error);
            
            // Show error in the modal instead of closing it
            const jobDetailsContent = document.getElementById('jobDetailsContent');
            if (jobDetailsContent) {
                jobDetailsContent.innerHTML = `
                    <div class="alert alert-danger">
                        <i class="fas fa-exclamation-triangle me-2"></i>
                        Failed to load job details: ${this.escapeHtml(error.message)}
                    </div>
                `;
            }
            
            showToast('Failed to load job details: ' + error.message, 'error');
        }
    }

    /**
     * Populate job details modal with report data
     * @param {Object} report - Job report data from API
     * @param {string} jobId - Job ID
     */
    populateJobDetailsModal(report, jobId) {
        const content = document.getElementById('jobDetailsContent');
        if (!content) return;

        // Extract data - API returns flat structure, not nested job/statistics objects
        const status = report.status || 'N/A';
        const statusClass = this.getStatusClass(status);
        
        // Extract statistics from overall_statistics
        const stats = report.overall_statistics || {};
        const totalItems = stats.total_test_sets || report.total_items_num || 0;
        const successfulItems = stats.successful || report.successful_items_num || 0;
        const failedItems = stats.failed || report.failed_items_num || 0;
        const partialItems = stats.partial_pass || 0;
        const pendingItems = stats.pending || 0;
        
        // Success rate from response or calculate
        const successRate = report.success_rate_percentage !== undefined 
            ? `${report.success_rate_percentage}%`
            : (totalItems > 0 ? `${Math.round((successfulItems / totalItems) * 100)}%` : '0%');
        
        // Duration formatting
        const duration = report.duration_seconds 
            ? this.formatDuration(report.duration_seconds) 
            : 'N/A';
        
        // Filter criteria
        const filterCriteria = report.filter_criteria || {};
        const targetRelease = report.target_release || {};
        const sprintMapping = report.sprint_mapping || {};
        
        // Stage statistics
        const stageStats = report.stage_statistics || {};
        
        // Formatted results (includes test_set_links)
        const formattedResults = report.formatted_results || {};
        const testSetLinks = formattedResults.test_set_links || [];
        
        // Detailed test sets
        const detailedTestSets = report.detailed_test_sets || [];
        
        // Error summary
        const errorSummary = report.error_summary || {};

        // Build filter criteria display
        const filterDisplay = [];
        if (filterCriteria.project && filterCriteria.project.length > 0) {
            const projects = Array.isArray(filterCriteria.project) ? filterCriteria.project : [filterCriteria.project];
            filterDisplay.push(`<strong>Projects:</strong> ${projects.join(', ')}`);
        }
        if (filterCriteria.stage && filterCriteria.stage.length > 0) {
            const stages = Array.isArray(filterCriteria.stage) ? filterCriteria.stage : [filterCriteria.stage];
            filterDisplay.push(`<strong>Stages:</strong> ${stages.join(', ')}`);
        }
        if (filterCriteria.release && filterCriteria.release.length > 0) {
            const releases = Array.isArray(filterCriteria.release) ? filterCriteria.release : [filterCriteria.release];
            filterDisplay.push(`<strong>Source Release:</strong> ${releases.join(', ')}`);
        }
        if (targetRelease.name) {
            filterDisplay.push(`<strong>Target Release:</strong> ${targetRelease.name}`);
        }
        
        // Build sprint mapping display
        const sprintMappingDisplay = Object.entries(sprintMapping)
            .map(([source, target]) => {
                const sourceDisplay = source === 'null' || source === null ? 'All (no sprint filter)' : source;
                return `${sourceDisplay} → Sprint ${target}`;
            })
            .join(', ') || 'N/A';

        content.innerHTML = `
            <div class="row mb-4">
                <div class="col-md-6">
                    <h6 class="text-primary mb-3"><i class="fas fa-info-circle me-2"></i>Job Information</h6>
                    <table class="table table-sm">
                        <tr><th>Job ID:</th><td><a href="#" class="text-primary" onclick="navigator.clipboard.writeText('${jobId}'); return false;" title="Click to copy">${jobId}</a></td></tr>
                        <tr><th>Status:</th><td><span class="badge bg-${statusClass} text-uppercase">${status}</span></td></tr>
                        <tr><th>Progress:</th><td>${report.progress_percentage || 0}%</td></tr>
                        <tr><th>Created:</th><td>${report.created_at ? new Date(report.created_at).toLocaleString() : 'N/A'}</td></tr>
                        <tr><th>Updated:</th><td>${report.updated_at ? new Date(report.updated_at).toLocaleString() : 'N/A'}</td></tr>
                        <tr><th>Duration:</th><td>${duration}</td></tr>
                    </table>
                </div>
                <div class="col-md-6">
                    <h6 class="text-primary mb-3"><i class="fas fa-chart-bar me-2"></i>Statistics</h6>
                    <table class="table table-sm">
                        <tr><th>Total Items:</th><td>${totalItems}</td></tr>
                        <tr><th>Successful:</th><td><span class="text-success">${successfulItems}</span></td></tr>
                        <tr><th>Partial Pass:</th><td><span class="text-warning">${partialItems}</span></td></tr>
                        <tr><th>Failed:</th><td><span class="text-danger">${failedItems}</span></td></tr>
                        <tr><th>Pending:</th><td><span class="text-secondary">${pendingItems}</span></td></tr>
                        <tr><th>Success Rate:</th><td>${successRate}</td></tr>
                    </table>
                </div>
            </div>
            
            ${filterDisplay.length > 0 ? `
            <div class="row mb-3">
                <div class="col-12">
                    <h6 class="text-primary mb-3"><i class="fas fa-filter me-2"></i>Filter Criteria</h6>
                    <div class="card bg-light">
                        <div class="card-body py-2">
                            ${filterDisplay.map(f => `<div class="mb-1">${f}</div>`).join('')}
                            <div><strong>Sprint Mapping:</strong> ${sprintMappingDisplay}</div>
                        </div>
                    </div>
                </div>
            </div>
            ` : ''}
            
            ${Object.keys(stageStats).length > 0 ? `
            <div class="row mb-3">
                <div class="col-12">
                    <h6 class="text-primary mb-3"><i class="fas fa-tasks me-2"></i>Stage Statistics</h6>
                    <div class="table-responsive">
                        <table class="table table-sm table-bordered">
                            <thead class="table-light">
                                <tr>
                                    <th>Stage</th>
                                    <th class="text-center text-success">Success</th>
                                    <th class="text-center text-danger">Failed</th>
                                    <th class="text-center text-warning">Skipped</th>
                                    <th class="text-center text-secondary">Pending</th>
                                </tr>
                            </thead>
                            <tbody>
                                ${Object.entries(stageStats).map(([stage, data]) => `
                                    <tr>
                                        <td>${this.formatStageName(stage)}</td>
                                        <td class="text-center text-success">${data.success || 0}</td>
                                        <td class="text-center text-danger">${data.failed || 0}</td>
                                        <td class="text-center text-warning">${data.skipped || 0}</td>
                                        <td class="text-center text-secondary">${data.pending || 0}</td>
                                    </tr>
                                `).join('')}
                            </tbody>
                        </table>
                    </div>
                </div>
            </div>
            ` : ''}
            
            ${testSetLinks.length > 0 ? `
            <div class="row mb-3">
                <div class="col-12">
                    <h6 class="text-primary mb-3"><i class="fas fa-link me-2"></i>Created Test Sets (${testSetLinks.length})</h6>
                    <div class="card bg-light" style="max-height: 150px; overflow-y: auto;">
                        <div class="card-body py-2">
                            <div class="d-flex flex-wrap gap-2">
                                ${testSetLinks.map(link => {
                                    const key = link.split('/browse/')[1] || link;
                                    return `<a href="${link}" target="_blank" class="badge bg-primary text-decoration-none">${key}</a>`;
                                }).join('')}
                            </div>
                        </div>
                    </div>
                </div>
            </div>
            ` : ''}
            
            ${errorSummary.total_errors > 0 || errorSummary.total_warnings > 0 ? `
            <div class="row mb-3">
                <div class="col-12">
                    <h6 class="text-danger mb-3"><i class="fas fa-exclamation-triangle me-2"></i>Errors & Warnings</h6>
                    ${errorSummary.job_errors && errorSummary.job_errors.length > 0 ? `
                        <div class="alert alert-danger py-2 mb-2">
                            <strong>Job Errors:</strong>
                            <ul class="mb-0 mt-1">${errorSummary.job_errors.map(e => `<li>${typeof e === 'object' ? (e.message || e.type || JSON.stringify(e)) : e}</li>`).join('')}</ul>
                        </div>
                    ` : ''}
                    ${errorSummary.job_warnings && errorSummary.job_warnings.length > 0 ? `
                        <div class="alert alert-warning py-2 mb-2">
                            <strong>Job Warnings:</strong>
                            <ul class="mb-0 mt-1">${errorSummary.job_warnings.map(w => `<li>${typeof w === 'object' ? (w.message || w.type || JSON.stringify(w)) : w}</li>`).join('')}</ul>
                        </div>
                    ` : ''}
                </div>
            </div>
            ` : ''}
            
            ${detailedTestSets.length > 0 ? `
            <h6 class="text-primary mb-3"><i class="fas fa-list me-2"></i>Test Set Details</h6>
            <div class="table-responsive" style="max-height: 300px; overflow-y: auto;">
                <table class="table table-sm table-hover">
                    <thead class="table-light sticky-top">
                        <tr>
                            <th>Original Key</th>
                            <th>New Key</th>
                            <th>Status</th>
                            <th>Progress</th>
                            <th>Stages</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${detailedTestSets.map(ts => `
                            <tr>
                                <td><strong>${ts.test_set_key || 'N/A'}</strong></td>
                                <td>${ts.new_test_set_key 
                                    ? `<a href="https://strategyagile.atlassian.net/browse/${ts.new_test_set_key}" target="_blank" class="text-success">${ts.new_test_set_key}</a>` 
                                    : '<span class="text-muted">-</span>'}</td>
                                <td><span class="badge bg-${this.getStatusClass(ts.overall_status)}">${ts.overall_status || 'N/A'}</span></td>
                                <td>${ts.progress_percentage || 0}%</td>
                                <td>
                                    <div class="d-flex gap-1 flex-wrap">
                                        ${this.renderStageStatus('TS', ts.stages?.create_test_set?.status, 'Create Test Set')}
                                        ${this.renderStageStatus('SP', ts.stages?.update_story_points?.status, 'Update Story Points')}
                                        ${this.renderStageStatus('ST', ts.stages?.create_sub_tasks?.status, 'Create Sub Tasks')}
                                        ${this.renderStageStatus('LN', ts.stages?.create_links?.status, 'Create Links')}
                                    </div>
                                </td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>
            ` : '<p class="text-muted text-center py-3">No test set details available.</p>'}
        `;
    }
    
    /**
     * Format duration in seconds to human readable
     * @param {number} seconds - Duration in seconds
     * @returns {string} Formatted duration
     */
    formatDuration(seconds) {
        if (!seconds || seconds < 0) return 'N/A';
        
        const hours = Math.floor(seconds / 3600);
        const minutes = Math.floor((seconds % 3600) / 60);
        const secs = Math.floor(seconds % 60);
        
        if (hours > 0) {
            return `${hours}h ${minutes}m ${secs}s`;
        } else if (minutes > 0) {
            return `${minutes}m ${secs}s`;
        } else {
            return `${secs}s`;
        }
    }
    
    /**
     * Format stage name from snake_case to Title Case
     * @param {string} stage - Stage name
     * @returns {string} Formatted stage name
     */
    formatStageName(stage) {
        return stage
            .split('_')
            .map(word => word.charAt(0).toUpperCase() + word.slice(1))
            .join(' ');
    }

    /**
     * Render stage status badge
     * @param {string} label - Stage label (short)
     * @param {string} status - Stage status
     * @param {string} title - Full title for tooltip (optional)
     * @returns {string} HTML for stage badge
     */
    renderStageStatus(label, status, title = null) {
        if (!status) return '';
        const statusClass = status === 'success' ? 'success' : status === 'failed' ? 'danger' : 'secondary';
        const titleAttr = title || label;
        return `<span class="badge bg-${statusClass}" title="${titleAttr}">${label}</span>`;
    }

    /**
     * Get Bootstrap badge class for job status
     * @param {string} status - Job status
     * @returns {string} Bootstrap class
     */
    getStatusClass(status) {
        const normalizedStatus = (status || '').toLowerCase();
        switch (normalizedStatus) {
            case 'completed': 
            case 'success': return 'success';
            case 'partial_pass': return 'warning';
            case 'failed': return 'danger';
            case 'running': return 'primary';
            case 'pending':
            case 'pending_confirmation':
            case 'queued': return 'info';
            case 'cancelled': return 'secondary';
            default: return 'secondary';
        }
    }

    /**
     * Handle sprint selection change
     * @param {Array} selected - Selected sprint IDs
     */
    onSprintSelectionChange(selected) {
        console.log('Sprints selected:', selected);
    }

    /**
     * Handle project selection change
     * @param {Array} selected - Selected project IDs
     */
    onProjectSelectionChange(selected) {
        console.log('Projects selected:', selected);
    }

    /**
     * Handle release selection change
     * @param {Array} selected - Selected release IDs
     */
    onReleaseSelectionChange(selected) {
        console.log('Releases selected:', selected);
    }

    /**
     * Test filter - submits job to get preview without confirming execution
     * The new workflow: submit gets preview with 'pending_confirmation' status
     */
    async testFilter() {
        try {
            showLoadingModal('Testing filter...');

            const filterData = this.getFilterData();
            // Submit job to get preview - this creates a job with pending_confirmation status
            const result = await this.api.submitCopyJob(filterData);

            hideLoadingModal();

            // Display preview results
            if (result.preview) {
                this.displayTestResults(result.preview, result.job_id);
            } else {
                this.displayTestResults({ count: 0, test_sets: [] });
            }

        } catch (error) {
            hideLoadingModal();
            console.error('Test filter failed:', error);
            showToast('Test filter failed: ' + error.message, 'error');
        }
    }

    /**
     * Initiate job submission (validation + API call + modal with preview)
     * New workflow: 
     * 1. Submit job to get preview (pending_confirmation status)
     * 2. Show confirmation modal with preview data
     * 3. On confirm: execute job; On cancel: cancel job
     */
    async initiateJobSubmission() {
        // Validate sprint mapping
        if (!this.sprintMappingManager.isValid()) {
            showToast('Please configure at least one valid sprint mapping (Target Sprint is required)', 'warning');
            return;
        }

        const targetProjects = this.projectLinkbar.getSelected();
        if (targetProjects.length === 0) {
            showToast('Please select at least one target project', 'warning');
            return;
        }

        const targetReleases = this.releaseLinkbar.getSelected();
        if (targetReleases.length === 0) {
            showToast('Please select at least one target release', 'warning');
            return;
        }

        try {
            // Get filter data
            const jobData = this.getFilterData();

            // Submit job to get preview (creates job with pending_confirmation status)
            showToast('Preparing job preview...', 'info', 2000);
            const result = await this.api.submitCopyJob(jobData);

            if (!result || !result.job_id) {
                showToast('Failed to get job preview', 'error');
                return;
            }

            // Store pending job ID for confirmation
            this.pendingJobId = result.job_id;

            // Show confirmation modal with preview data
            this.confirmationModal.show({
                job_id: result.job_id,
                preview: result.preview,
                jobData: jobData
            });

        } catch (error) {
            console.error('Failed to submit job:', error);
            showToast('Failed to prepare job: ' + error.message, 'error');
        }
    }

    /**
     * Confirm and execute pending job (called from confirmation modal)
     * The job was already submitted in initiateJobSubmission() with pending_confirmation status
     */
    async confirmAndExecuteJob() {
        if (!this.pendingJobId) {
            showToast('No pending job to confirm', 'error');
            return;
        }

        try {
            // Confirm and start execution
            showToast('Starting copy job...', 'info', 2000);
            const confirmResult = await this.api.confirmJob(this.pendingJobId);

            // Dispose of any existing polling service
            if (this.pollingService) {
                this.pollingService.dispose();
            }

            // Check for task_id (Celery mode) vs legacy mode
            if (confirmResult.task_id) {
                // New Celery-based polling
                const taskId = confirmResult.task_id;
                const jobId = confirmResult.job_id || this.pendingJobId;
                
                this.currentJobId = jobId;
                
                showToast('Copy job started successfully!', 'success');

                // Estimate duration based on job metadata (if available)
                const estimatedDuration = this._estimateTaskDuration(confirmResult);

                this.startTaskPolling(taskId, jobId, {
                    estimatedDuration,
                });
            } else if (confirmResult.status === 'running' || confirmResult.job_id) {
                // Legacy job-based polling
                const jobId = confirmResult.job_id || this.pendingJobId;
                this.currentJobId = jobId;
                
                showToast('Copy job started successfully!', 'success');
                this.startPolling(jobId);
                
                // Refresh history
                if (this.historyManager) {
                    // Small delay to allow server to register the job
                    setTimeout(() => this.historyManager.loadHistory(), 1000);
                }
            } else {
                showToast('Failed to start job', 'error');
            }

        } catch (error) {
            console.error('Confirm job failed:', error);
            showToast('Failed to start job: ' + error.message, 'error');
        }
    }

    /**
     * Estimate task duration based on job metadata
     * @param {Object} jobData - Job confirmation data
     * @returns {number} Estimated duration in milliseconds
     * @private
     */
    _estimateTaskDuration(jobData) {
        // Extract metadata from job data
        const { metadata } = jobData;

        if (!metadata) {
            return 60000; // Default: 1 minute
        }

        // Estimate based on number of test sets to copy
        const testSetCount = metadata.test_set_count || metadata.total_count || 0;

        if (testSetCount === 0) {
            return 30000; // 30 seconds for unknown
        }

        // Rough estimate: 5 seconds per test set
        const estimatedMs = testSetCount * 5000;

        // Cap at 5 minutes
        return Math.min(estimatedMs, 300000);
    }
    
    /**
     * Start polling for task status (Celery mode)
     * @param {string} taskId - Celery task ID
     * @param {string} jobId - Optional job ID for reference
     * @param {Object} options - Polling options
     */
    startTaskPolling(taskId, jobId = null, options = {}) {
        this.pollingService = new JobPollingService({
            onComplete: (data) => this.handleTaskComplete(data),
            onError: (data) => this.handleTaskError(data),
            onProgress: (progress) => this.handleTaskProgress(progress),
            onStatusUpdate: (status) => this.handleStatusUpdate(status),
        });

        this.pollingService.startTaskPolling(taskId, jobId, options);
    }

    /**
     * Handle status update
     * @param {Object} status - Status object
     */
    handleStatusUpdate(status) {
        // Log or update generic status indicator
    }

    /**
     * Handle task completion
     * @param {Object} data - Task completion data
     */
    handleTaskComplete(data) {
        console.log('Task complete:', data);
        showToast('Job completed successfully!', 'success', 5000);
        
        // Dispose of polling service after completion
        if (this.pollingService) {
            this.pollingService.dispose();
            this.pollingService = null;
        }
        
        if (this.historyManager) this.historyManager.loadHistory();
    }

    /**
     * Handle task error
     * @param {Object} data - Task error data
     */
    handleTaskError(data) {
        console.error('Task failed:', data);
        showToast('Job failed: ' + (data.message || 'Unknown error'), 'error', 5000);
        
        // Dispose of polling service after error
        if (this.pollingService) {
            this.pollingService.dispose();
            this.pollingService = null;
        }

        if (this.historyManager) this.historyManager.loadHistory();
    }

    /**
     * Handle task progress
     * @param {Object} progress - Progress data
     */
    handleTaskProgress(progress) {
       console.log('Task progress:', progress);
        if (progress && progress.message) {
             // Optional: Show toast for distinct stages if needed, or just log
             // showToast(progress.message, 'info', 1000);
        }
    }

    /**
     * Cancel pending job (called when confirmation modal is cancelled/closed)
     */
    async cancelPendingJob() {
        if (!this.pendingJobId) {
            return; // No pending job to cancel
        }

        try {
            // Cancel the pending job
            await this.api.cancelJob(this.pendingJobId);
            console.log(`Cancelled pending job: ${this.pendingJobId}`);
            this.pendingJobId = null;
            
            // Refresh history to show cancelled job
            if (this.historyManager) {
                setTimeout(() => this.historyManager.loadHistory(), 500);
            }
        } catch (error) {
            console.error('Failed to cancel pending job:', error);
            // Still clear the pending job ID even if cancel fails
            this.pendingJobId = null;
        }
    }

    /**
     * Submit copy job (legacy method - redirects to new workflow)
     * @deprecated Use initiateJobSubmission() instead
     */
    async submitJob() {
        await this.initiateJobSubmission();
    }

    /**
     * Get filter data formatted for backend API
     * Backend expects: filter_criteria, sprint_mapping, target_release
     * @returns {Object} Filter data
     */
    getFilterData() {
        // Use names for projects and releases (not IDs) as backend expects names
        const selectedProjects = this.projectLinkbar ? this.projectLinkbar.getSelectedNames() : [];
        const selectedReleases = this.releaseLinkbar ? this.releaseLinkbar.getSelectedNames() : [];
        const selectedSprints = this.sprintLinkbar ? this.sprintLinkbar.getSelectedNames() : [];
        
        // Get selected stages
        const stageLinkbar = document.getElementById('stageLinkbar');
        const selectedStages = stageLinkbar 
            ? Array.from(stageLinkbar.querySelectorAll('.linkbar-item.selected')).map(item => item.dataset.value)
            : [];

        // Get keywords
        const keywordsInput = document.getElementById('keywordsInput');
        const keywords = keywordsInput ? keywordsInput.value.trim() : '';

        // Get target release - need both id and name as object
        const targetReleaseSelect = document.getElementById('targetReleaseSelect');
        const selectedOption = targetReleaseSelect ? targetReleaseSelect.options[targetReleaseSelect.selectedIndex] : null;
        const targetRelease = selectedOption && selectedOption.value ? {
            id: selectedOption.value,
            name: selectedOption.textContent.trim()
        } : null;

        // Convert sprint mappings from array format to object format
        // From: [{id: 1, sourceSprint: null, targetSprintId: '471'}]
        // To: {"null": 471} or {"S-38-2025": 471}
        const mappings = this.sprintMappingManager ? this.sprintMappingManager.getMappings() : [];
        const sprintMapping = {};
        mappings.forEach(m => {
            const sourceKey = m.sourceSprint || 'null';
            sprintMapping[sourceKey] = parseInt(m.targetSprintId) || m.targetSprintId;
        });
        
        return {
            // Filter criteria contains all the filter selections
            filter_criteria: {
                project: selectedProjects,
                issue_type: 'Test Set',
                stage: selectedStages,
                sprint: selectedSprints,
                release: selectedReleases,
                keywords: keywords,
                sprint_mapping: sprintMapping
            },
            // Sprint mapping in the format backend expects
            sprint_mapping: sprintMapping,
            // Target release
            target_release: targetRelease
        };
    }

    /**
     * Display test results (preview from job submission)
     * @param {Object} result - Test results/preview data
     * @param {string} jobId - Job ID from pending submission (optional)
     */
    displayTestResults(result, jobId = null) {
        const resultsDiv = document.getElementById('testResults');
        if (!resultsDiv) return;

        // Store the pending job ID for later confirmation
        if (jobId) {
            this.pendingJobId = jobId;
        }

        const testSetCount = result.test_sets?.length || result.count || 0;
        const jobIdMessage = jobId ? ` <small class="text-muted">(Job ID: ${jobId})</small>` : '';

        resultsDiv.innerHTML = `
            <div class="alert alert-info alert-dismissible fade show">
                <h5>Test Results${jobIdMessage}</h5>
                <p>Found ${testSetCount} test sets matching the filter.</p>
                ${testSetCount > 0 ? '<p class="mb-0"><em>Click "Submit Job" to confirm and start copying.</em></p>' : ''}
                <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
            </div>
        `;
        resultsDiv.style.display = 'block';
    }

    /**
     * Start polling for job status
     * @param {string} jobId - Job ID
     */
    startPolling(jobId) {
        this.pollingService = new JobPollingService({
            onComplete: (data) => this.handleJobComplete(data),
            onError: (data) => this.handleJobError(data),
            onProgress: (progress) => this.handleJobProgress(progress)
        });

        this.pollingService.start(jobId);
    }

    /**
     * Handle job completion
     * @param {Object} data - Completion data
     */
    handleJobComplete(data) {
        console.log('Job complete:', data);
        showToast('Job completed successfully!', 'success', 5000);
        if (this.historyManager) this.historyManager.loadHistory();
    }

    /**
     * Handle job error
     * @param {Object} data - Error data
     */
    handleJobError(data) {
        console.error('Job failed:', data);
        showToast('Job failed: ' + (data.message || 'Unknown error'), 'error', 5000);
        if (this.historyManager) this.historyManager.loadHistory();
    }

    /**
     * Handle job progress
     * @param {number} progress - Progress percentage
     */
    handleJobProgress(progress) {
        console.log('Job progress:', progress);
        // Could update a progress bar here if UI has one
    }
}

// Initialize on DOM ready
document.addEventListener('DOMContentLoaded', () => {
    window.jiraTestSetCopy = new JiraTestSetCopy();
    window.jiraTestSetCopy.init();
});

export default JiraTestSetCopy;
