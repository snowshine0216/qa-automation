/**
 * Customer Defect Analysis - Main Entry Point
 * Orchestrates all components for customer defect analysis
 */

console.log('🔵 [MODULE] main.js is being evaluated!');

import CONFIG from './config.js';
import CustomerDefectAPI from './services/customer-defect-api.js';
import RcaModal from './components/rca-modal.js';
// Note: Loading modal removed - progress shown via console output and connection status badge
import { ConsoleLogger } from '@utils/console-logger.js';

class CustomerDefectAnalyzer {
    constructor() {
        console.log('CustomerDefectAnalyzer initialized - Modular Version');

        // Initialize services
        this.api = new CustomerDefectAPI();
        this.console = new ConsoleLogger('consoleOutput');
        this.rcaModal = new RcaModal();

        // State
        this.currentJobId = null;
        this.analysisRunning = false;
        this.completedDefects = {
            all: [],
            unscheduled: [],
            urgent_research: [],
            future_release: [],
            requires_rca: []
        };
        this.defects = {
            all: [],
            unscheduled: [],
            urgent_research: [],
            future_release: [],
            requires_rca: []
        };
        this.teamOwners = [];
        
        // Pagination settings
        this.pagination = {
            all: { currentPage: 1, itemsPerPage: 20 },
            unscheduled: { currentPage: 1, itemsPerPage: 20 },
            urgent_research: { currentPage: 1, itemsPerPage: 20 },
            future_release: { currentPage: 1, itemsPerPage: 20 },
            requires_rca: { currentPage: 1, itemsPerPage: 20 }
        };
    }

    /**
     * Initialize the analyzer
     */
    async init() {
        console.log('🔵 [DEBUG] init() called');
        console.log('🔵 [DEBUG] this.console:', this.console);
        console.log('🔵 [DEBUG] consoleOutput element:', document.getElementById('consoleOutput'));
        
        console.log('Initializing Customer Defect Analyzer...');
        this.console.info('Initializing Customer Defect Analyzer...');

        try {
            // Initialize RCA modal
            this.rcaModal.init();
            
            // Load initial data
            await this.loadTeamOwners();
            await this.loadRecentReports();
            await this.loadCompletedDefects();

            // Setup event listeners
            this.setupEventListeners();

            // Set connection status to success (green)
            this.updateConnectionStatus('ready');
            
            console.log('Customer Defect Analyzer ready');
            this.console.success('System initialized (polling mode)');
            console.log('🟢 [DEBUG] Initialization complete!');
        } catch (error) {
            console.error('🔴 [DEBUG] Initialization failed:', error);
            this.console.error('Initialization failed: ' + error.message);
        }
    }

    /**
     * Setup event listeners
     */
    setupEventListeners() {
        // Start analysis button
        const startBtn = document.getElementById('startAnalysisBtn');
        if (startBtn) {
            startBtn.addEventListener('click', () => this.startAnalysis());
        }

        // Clear console button
        const clearBtn = document.getElementById('clearConsole');
        if (clearBtn) {
            clearBtn.addEventListener('click', () => this.console.clear());
        }

        // Category tabs
        document.querySelectorAll('[data-bs-toggle="tab"]').forEach(tab => {
            tab.addEventListener('shown.bs.tab', (e) => {
                const targetId = e.target.getAttribute('data-bs-target');
                if (targetId) {
                    const category = targetId.replace('#', '').replace('-panel', '');
                    this.loadDefectsForCategory(category);
                }
            });
        });

        // Owner filter
        const ownerFilter = document.getElementById('ownerFilter');
        if (ownerFilter) {
            ownerFilter.addEventListener('change', (e) => {
                this.filterByOwner(e.target.value);
            });
        }
        
        // Completed owner filter
        const completedOwnerFilter = document.getElementById('completedOwnerFilter');
        if (completedOwnerFilter) {
            completedOwnerFilter.addEventListener('change', (e) => {
                this.filterByOwner(e.target.value);
            });
        }
        
        // Update All Selected RCA Button
        const updateAllRcaBtn = document.getElementById('updateAllRcaBtn');
        if (updateAllRcaBtn) {
            updateAllRcaBtn.addEventListener('click', () => this.handleBatchRcaGeneration());
        }
        
        // Select All RCA checkbox
        const selectAllRca = document.getElementById('selectAllRca');
        if (selectAllRca) {
            selectAllRca.addEventListener('change', (e) => {
                const checkboxes = document.querySelectorAll('.rca-select-checkbox');
                checkboxes.forEach(cb => cb.checked = e.target.checked);
                this.updateRcaSelectionCount();
            });
        }
        
        // Update RCA button in modal
        const updateRcaBtn = document.getElementById('updateRcaBtn');
        if (updateRcaBtn) {
            updateRcaBtn.addEventListener('click', () => this.saveRcaToJira());
        }
        
        // Single Issue RCA Generation - Input field and button
        const singleIssueIdInput = document.getElementById('singleIssueIdInput');
        const singleGenerateRcaBtn = document.getElementById('singleGenerateRcaBtn');
        
        if (singleGenerateRcaBtn) {
            singleGenerateRcaBtn.addEventListener('click', () => this.handleSingleIssueRcaGeneration());
        }
        
        if (singleIssueIdInput) {
            // Enter key handler for input field
            singleIssueIdInput.addEventListener('keypress', (e) => {
                if (e.key === 'Enter') {
                    e.preventDefault();
                    this.handleSingleIssueRcaGeneration();
                }
            });
            
            // Auto-uppercase conversion as user types
            singleIssueIdInput.addEventListener('input', (e) => {
                e.target.value = e.target.value.toUpperCase();
            });
            
            // Paste event - trim whitespace at beginning/end
            singleIssueIdInput.addEventListener('paste', (e) => {
                // Let the paste happen first, then trim after a short delay
                setTimeout(() => {
                    e.target.value = e.target.value.trim().toUpperCase();
                }, 0);
            });
            
            // Restore saved issue ID from localStorage (if any)
            const savedIssueId = localStorage.getItem('customer_defects_last_rca_issue_id');
            if (savedIssueId) {
                singleIssueIdInput.value = savedIssueId;
                console.log(`[RCA] Restored saved issue ID: ${savedIssueId}`);
            }
        }
        
        // Global event delegation for dynamic elements
        document.addEventListener('click', (e) => {
            // Pagination
            if (e.target.matches('.page-link')) {
                e.preventDefault();
                const page = parseInt(e.target.dataset.page);
                const category = e.target.closest('.pagination-container').dataset.category;
                if (page && category) {
                    this.changePage(category, page);
                }
            }
            
            // RCA Generation
            if (e.target.closest('.btn-generate-rca')) {
                const btn = e.target.closest('.btn-generate-rca');
                const issueKey = btn.dataset.issueKey;
                this.handleRcaGeneration(issueKey);
            }
            
            // View Details
            if (e.target.closest('.btn-view-details')) {
                const btn = e.target.closest('.btn-view-details');
                const issueKey = btn.dataset.issueKey;
                const jobId = btn.dataset.jobId;
                this.handleViewDetails(issueKey, jobId);
            }
            
            // Edit Owner
            if (e.target.closest('.btn-edit-owner')) {
                const btn = e.target.closest('.btn-edit-owner');
                const issueKey = btn.dataset.issueKey;
                const jobId = btn.dataset.jobId;
                const currentOwner = btn.dataset.currentOwner;
                this.handleEditOwner(issueKey, jobId, currentOwner);
            }
            
            // Note: Batch RCA checkbox selection removed - now using single issue input
            // Kept for backwards compatibility if individual row checkboxes are re-added
            // if (e.target.matches('.completed-rca-select-checkbox')) {
            //     this.updateCompletedRcaSelectionCount();
            // }
        });
        
        // RCA Checkbox change
        document.addEventListener('change', (e) => {
            if (e.target.classList.contains('rca-select-checkbox')) {
                this.updateRcaSelectionCount();
            }
        });
    }

    /**
     * Load team owners
     */
    async loadTeamOwners() {
        try {
            const owners = await this.api.getTeamOwners();
            this.teamOwners = owners.owners || []; // API returns { owners: [] }
            this.populateOwnerFilter();
        } catch (error) {
            console.error('Failed to load team owners:', error);
        }
    }
    
    /**
     * Load recent reports
     */
    async loadRecentReports() {
        try {
            const result = await this.api.getRecentReports();
            this.displayJobHistory(result.jobs || []);
        } catch (error) {
            console.error('Failed to load recent reports:', error);
        }
    }

    /**
     * Load completed defects
     * Fetches all defects and updates the results table
     */
    async loadCompletedDefects() {
        try {
            // Load ALL defects in a single API call (no category filter)
            const result = await this.api.getCompletedDefects(null);
            const allDefects = result.defects || [];
            this.currentJobId = result.job_id || result.task_id; // Store job_id for later use
            
            // Store all defects
            this.completedDefects.all = allDefects;
            
            // Filter defects by category client-side
            this.completedDefects.unscheduled = allDefects.filter(d => d.category === 'unscheduled');
            this.completedDefects.urgent_research = allDefects.filter(d => d.category === 'urgent_research');
            this.completedDefects.future_release = allDefects.filter(d => d.category === 'future_release');
            this.completedDefects.requires_rca = allDefects.filter(d => d.category === 'requires_rca');
            
            // Display all categories
            this.displayCompletedDefects();
            
            // Log summary for debugging
            console.log(`Loaded ${allDefects.length} defects: ` +
                `${this.completedDefects.unscheduled.length} unscheduled, ` +
                `${this.completedDefects.urgent_research.length} urgent_research, ` +
                `${this.completedDefects.future_release.length} future_release, ` +
                `${this.completedDefects.requires_rca.length} requires_rca`);
        } catch (error) {
            console.error('Failed to load completed defects:', error);
        }
    }

    /**
     * Populate owner filter dropdown
     */
    populateOwnerFilter() {
        // Populate both owner filter dropdowns
        const selects = [
            document.getElementById('ownerFilter'),
            document.getElementById('completedOwnerFilter')
        ];
        
        selects.forEach(select => {
            if (!select) return;
            
            select.innerHTML = '<option value="">All Proposed Owners</option><option value="unassigned">Unassigned</option>';
            this.teamOwners.forEach(owner => {
                const option = document.createElement('option');
                // Handle both string and object formats
                const ownerName = typeof owner === 'string' ? owner : (owner.name || owner);
                option.value = ownerName;
                option.textContent = ownerName;
                select.appendChild(option);
            });
        });
    }

    /**
     * Start analysis
     * Note: No blocking modal - progress shown in console output, button state, and connection status badge
     */
    async startAnalysis() {
        if (this.analysisRunning) {
            console.warn('Analysis already running');
            return;
        }

        try {
            this.analysisRunning = true;
            this.updateConnectionStatus('connecting');
            this.updateAnalysisButton(true); // Show "Analyzing..." state
            this.console.info('Starting analysis...');

            // Get form data
            const formData = this.getFormData();

            // Start analysis
            const response = await this.api.startAnalysis(formData);

            // Handle both job_id and task_id response formats
            // API returns task_id for async processing jobs
            const jobId = response.job_id || response.task_id;
            
            if (jobId) {
                this.currentJobId = jobId;
                this.console.success(`Analysis started (Job ID: ${jobId})`);

                // Poll for completion
                this.pollJobStatus(jobId);
            } else if (response.success && response.status === 'started') {
                // Handle case where response indicates success but no ID yet
                this.console.info('Analysis queued, waiting for job ID...');
                this.analysisRunning = false;
                this.updateAnalysisButton(false); // Restore button
            } else {
                throw new Error('No job ID received from server');
            }

        } catch (error) {
            console.error('Failed to start analysis:', error);
            this.console.error(`Failed to start analysis: ${error.message}`);
            this.updateConnectionStatus('error');
            this.analysisRunning = false;
            this.updateAnalysisButton(false); // Restore button on error
        }
    }

    /**
     * Update analysis button state
     * @param {boolean} isAnalyzing - Whether analysis is in progress
     */
    updateAnalysisButton(isAnalyzing) {
        const btn = document.getElementById('startAnalysisBtn');
        if (!btn) return;

        if (isAnalyzing) {
            // Store original content for restoration
            btn.dataset.originalHtml = btn.innerHTML;
            btn.innerHTML = '<span class="spinner-dots me-2"></span> Analyzing...';
            btn.disabled = true;
            btn.classList.add('analyzing');
        } else {
            // Restore original content
            btn.innerHTML = btn.dataset.originalHtml || '<i class="fas fa-play me-2"></i> Start Analysis';
            btn.disabled = false;
            btn.classList.remove('analyzing');
        }
    }

    /**
     * Get form data
     * @returns {Object} Form data
     */
    getFormData() {
        const form = document.getElementById('analysisForm');
        // If form doesn't exist, create minimal data structure
        if (!form) {
            return {
                categories: this.getSelectedCategories(),
                force_refresh: document.getElementById('forceRefreshCheck')?.checked || false
            };
        }

        const formData = new FormData(form);
        const data = {};

        for (const [key, value] of formData.entries()) {
            data[key] = value;
        }

        return data;
    }
    
    getSelectedCategories() {
        const checkboxes = document.querySelectorAll('input[name="categories"]:checked');
        return Array.from(checkboxes).map(cb => cb.value);
    }

    /**
     * Poll job status
     * @param {string} jobId - Job ID (or task_id)
     */
    async pollJobStatus(jobId) {
        const maxAttempts = CONFIG.polling.maxRetries;
        let attempts = 0;

        const poll = async () => {
            try {
                const status = await this.api.getJobStatus(jobId);
                
                // Normalize status to lowercase for consistent comparison
                const jobStatus = (status.status || '').toLowerCase();

                // Check for completed status (both 'completed' and 'success' formats)
                if (jobStatus === 'completed' || jobStatus === 'success') {
                    this.console.success('Analysis completed!');
                    this.updateConnectionStatus('ready');
                    this.analysisRunning = false;
                    this.updateAnalysisButton(false); // Restore button

                    // Load results - handle both result and results keys
                    const result = status.result || status.results || status;
                    this.displayResults(result);
                    
                    // Refresh job history and defects tables
                    this.console.info('Refreshing job history...');
                    await this.loadRecentReports();
                    
                    this.console.info('Refreshing defects table...');
                    await this.loadCompletedDefects();
                    
                    this.console.success('Data refresh complete!');

                // Check for failed status
                } else if (jobStatus === 'failed' || jobStatus === 'failure' || jobStatus === 'error') {
                    const errorMsg = status.error || status.message || 'Analysis failed';
                    this.console.error(`Analysis failed: ${errorMsg}`);
                    this.updateConnectionStatus('error');
                    this.analysisRunning = false;
                    this.updateAnalysisButton(false); // Restore button on failure

                // Still running (started, pending, running, processing)
                } else {
                    // Log progress if available
                    if (status.progress !== undefined) {
                        this.console.info(`Analysis progress: ${status.progress}%`);
                    }
                    
                    attempts++;
                    if (attempts < maxAttempts) {
                        setTimeout(poll, CONFIG.polling.interval);
                    } else {
                        this.console.error('Polling timeout - analysis may still be running');
                        this.updateConnectionStatus('error');
                        this.analysisRunning = false;
                        this.updateAnalysisButton(false); // Restore button on timeout
                    }
                }

            } catch (error) {
                console.error('Polling error:', error);
                attempts++;
                if (attempts < maxAttempts) {
                    setTimeout(poll, CONFIG.polling.interval);
                } else {
                    this.console.error('Polling failed - please refresh to check status');
                    this.updateConnectionStatus('error');
                    this.analysisRunning = false;
                    this.updateAnalysisButton(false); // Restore button on poll failure
                }
            }
        };

        poll();
    }

    /**
     * Load defects for category
     * @param {string} category - Category name
     */
    async loadDefectsForCategory(category) {
        try {
            // If we already have data and it's not a fresh analysis, don't reload unless forced
            // For now, we'll reload to be safe or if empty
            if (this.defects[category] && this.defects[category].length > 0) {
                this.displayDefects(category, this.defects[category]);
                return;
            }

            // No blocking progress modal - just load the data
            const response = await this.api.loadDefects(category);
            const defects = response.defects || [];
            this.defects[category] = defects;

            // Display defects
            this.displayDefects(category, defects);
            
            // Update counts
            this.updateDefectCount(category, defects.length);

        } catch (error) {
            console.error('Failed to load defects:', error);
        }
    }

    /**
     * Display results
     * @param {Object} result - Analysis result
     */
    displayResults(result) {
        const resultsDiv = document.getElementById('resultsContainer');
        if (!resultsDiv) return;

        resultsDiv.innerHTML = `
            <div class="alert alert-success">
                <h5>Analysis Complete</h5>
                <p>Analyzed ${result.total_defects || 0} defects</p>
                <ul>
                    <li>Unassigned: ${result.unassigned || 0}</li>
                    <li>Needs Review: ${result.needs_review || 0}</li>
                    <li>Assigned: ${result.assigned || 0}</li>
                </ul>
            </div>
        `;
        resultsDiv.style.display = 'block';
    }
    
    /**
     * Display job history
     * @param {Array} jobs - Job list
     */
    displayJobHistory(jobs) {
        const tbody = document.querySelector('#reportsTable tbody');
        if (!tbody) return;
        
        tbody.innerHTML = '';
        
        if (!jobs || jobs.length === 0) {
            tbody.innerHTML = '<tr><td colspan="5" class="text-center text-muted">No job history available</td></tr>';
            return;
        }
        
        jobs.forEach(job => {
            const row = document.createElement('tr');
            const statusBadge = job.status === 'completed' 
                ? '<span class="badge bg-success">Completed</span>'
                : job.status === 'failed'
                ? '<span class="badge bg-danger">Failed</span>'
                : '<span class="badge bg-secondary">' + job.status + '</span>';
            
            row.innerHTML = `
                <td><code>${job.job_id.substring(0, 8)}</code></td>
                <td>${job.category || 'all'}</td>
                <td>${statusBadge}</td>
                <td>${job.total_defects || 0} / ${job.processed_defects || 0}</td>
                <td>${new Date(job.created_at).toLocaleString()}</td>
            `;
            tbody.appendChild(row);
        });
    }

    /**
     * Display completed defects in tabbed interface
     */
    displayCompletedDefects() {
        const categories = ['all', 'unscheduled', 'urgent_research', 'future_release', 'requires_rca'];
        
        categories.forEach(category => {
            const defects = this.completedDefects[category] || [];
            const tbody = document.querySelector(`#completedDefectsTable-${category} tbody`);
            
            if (!tbody) {
                console.warn(`Completed defects table not found for category: ${category}`);
                return;
            }
            
            tbody.innerHTML = '';
            
            // Update count badge
            const countBadge = document.getElementById(`completed-count-${category}`);
            if (countBadge) countBadge.textContent = defects.length;
            
            if (defects.length === 0) {
                // Column count: requires_rca has 7 columns (no checkbox, no category), 'all' has 8 (includes category)
                const colspan = category === 'all' ? 8 : 7;
                tbody.innerHTML = `<tr><td colspan="${colspan}" class="text-center text-muted">No defects in this category</td></tr>`;
                return;
            }
            
            defects.forEach(defect => {
                const row = this.createCompletedDefectRow(defect, category);
                tbody.insertAdjacentHTML('beforeend', row);
            });
        });
        
        // Show the completed defects section
        const section = document.getElementById('completedDefectsSection');
        if (section) section.style.display = 'block';
    }

    /**
     * Create completed defect row HTML
     * @param {Object} defect - Defect data
     * @param {string} category - Category name
     * @returns {string} HTML string
     */
    createCompletedDefectRow(defect, category) {
        const issueKey = defect.key || defect.issue_key;
        const summary = defect.summary || 'No summary';
        const defectCategory = defect.category || 'N/A';
        const priority = defect.priority || 'Medium';
        const status = defect.status || 'Unknown';
        const owner = defect.new_proposed_owner || defect.proposed_owner || 'Unassigned';
        const affectedCustomers = defect.affected_customers || '';
        const showRcaButton = category === 'requires_rca';  // Show RCA button only for requires_rca category
        const showCategory = category === 'all';
        
        return `
            <tr class="completed-defect-row" data-issue-key="${issueKey}" data-job-id="${this.currentJobId}">
                <td class="col-issue-key">
                    <a href="${defect.url || '#'}" target="_blank" class="issue-key">${issueKey}</a>
                </td>
                <td class="col-summary">
                    <div class="summary-cell" title="${this.escapeHtml(summary)}">
                        ${this.escapeHtml(summary)}
                    </div>
                </td>
                <td class="col-affected-customers">
                    <div class="affected-customers-cell" title="${this.escapeHtml(affectedCustomers || '')}">
                        ${affectedCustomers ? this.escapeHtml(affectedCustomers) : '<span class="text-muted">-</span>'}
                    </div>
                </td>
                ${showCategory ? `<td class="col-category"><span class="category-badge category-${defectCategory}">${this.formatCategoryLabel(defectCategory)}</span></td>` : ''}
                <td class="col-priority"><span class="badge bg-${this.getPriorityClass(priority)}">${priority}</span></td>
                <td class="col-status"><span class="badge bg-secondary">${status}</span></td>
                <td class="col-owner">${this.createOwnerDisplay(owner)}</td>
                <td class="col-actions">
                    <div class="btn-group btn-group-sm">
                        ${showRcaButton ? `
                        <button class="btn btn-outline-success btn-generate-rca" 
                                data-issue-key="${issueKey}" title="Generate RCA">
                            <i class="fas fa-magic"></i>
                        </button>` : ''}
                        <button class="btn btn-outline-primary btn-view-details" 
                                data-issue-key="${issueKey}" 
                                data-job-id="${this.currentJobId}"
                                title="View Details">
                            <i class="fas fa-eye"></i>
                        </button>
                        <button class="btn btn-outline-secondary btn-edit-owner" 
                                data-issue-key="${issueKey}"
                                data-job-id="${this.currentJobId}" 
                                data-current-owner="${this.escapeHtml(owner)}"
                                title="Edit Owner">
                            <i class="fas fa-edit"></i>
                        </button>
                    </div>
                </td>
            </tr>
        `;
    }

    /**
     * Format affected customers text for display
     * Shows truncated text with tooltip for full content (same behavior as summary column)
     * @param {string} text - Affected customers text
     * @returns {string} HTML string
     */
    formatAffectedCustomers(text) {
        if (!text || text.trim() === '') {
            return '<span class="text-muted">-</span>';
        }
        return this.escapeHtml(text.trim());
    }

    /**
     * Display defects with pagination
     * @param {string} category - Category
     * @param {Array} defects - Defects
     */
    displayDefects(category, defects) {
        const container = document.getElementById(`${category}Defects`);
        // Also try finding table body if container is not the direct target
        const tbody = document.querySelector(`#defectsTable-${category} tbody`);
        
        const target = tbody || container;
        if (!target) return;

        if (defects.length === 0) {
            target.innerHTML = tbody 
                ? '<tr><td colspan="7" class="text-center text-muted">No defects found</td></tr>'
                : '<p class="text-muted">No defects found</p>';
            return;
        }

        // Pagination logic
        const pageInfo = this.pagination[category];
        const startIdx = (pageInfo.currentPage - 1) * pageInfo.itemsPerPage;
        const endIdx = startIdx + pageInfo.itemsPerPage;
        const paginatedDefects = defects.slice(startIdx, endIdx);

        const html = paginatedDefects.map(defect => this.createDefectRow(defect, category === 'requires_rca')).join('');
        
        if (tbody) {
            tbody.innerHTML = html;
        } else {
            target.innerHTML = `<div class="defect-list">${html}</div>`;
        }
        
        // Render pagination controls
        this.renderPagination(category, defects.length);
    }
    
    /**
     * Change page
     * @param {string} category - Category
     * @param {number} page - Page number
     */
    changePage(category, page) {
        this.pagination[category].currentPage = page;
        this.displayDefects(category, this.defects[category]);
    }
    
    /**
     * Render pagination controls
     */
    renderPagination(category, totalItems) {
        const pageInfo = this.pagination[category];
        const totalPages = Math.ceil(totalItems / pageInfo.itemsPerPage);
        const container = document.querySelector(`#pagination-${category}`) || 
                          document.querySelector(`#${category}Defects + .pagination-container`);
        
        if (!container) return;
        
        if (totalPages <= 1) {
            container.innerHTML = '';
            return;
        }
        
        container.dataset.category = category;
        
        let html = '<nav><ul class="pagination justify-content-center">';
        
        // Previous
        html += `
            <li class="page-item ${pageInfo.currentPage === 1 ? 'disabled' : ''}">
                <a class="page-link" href="#" data-page="${pageInfo.currentPage - 1}">Previous</a>
            </li>
        `;
        
        // Pages
        // Show limited range of pages to avoid overcrowding
        const startPage = Math.max(1, pageInfo.currentPage - 2);
        const endPage = Math.min(totalPages, pageInfo.currentPage + 2);
        
        if (startPage > 1) {
             html += `<li class="page-item"><a class="page-link" href="#" data-page="1">1</a></li>`;
             if (startPage > 2) html += `<li class="page-item disabled"><span class="page-link">...</span></li>`;
        }
        
        for (let i = startPage; i <= endPage; i++) {
            html += `
                <li class="page-item ${i === pageInfo.currentPage ? 'active' : ''}">
                    <a class="page-link" href="#" data-page="${i}">${i}</a>
                </li>
            `;
        }
        
        if (endPage < totalPages) {
             if (endPage < totalPages - 1) html += `<li class="page-item disabled"><span class="page-link">...</span></li>`;
             html += `<li class="page-item"><a class="page-link" href="#" data-page="${totalPages}">${totalPages}</a></li>`;
        }
        
        // Next
        html += `
            <li class="page-item ${pageInfo.currentPage === totalPages ? 'disabled' : ''}">
                <a class="page-link" href="#" data-page="${pageInfo.currentPage + 1}">Next</a>
            </li>
        `;
        
        html += '</ul></nav>';
        container.innerHTML = html;
    }

    /**
     * Create defect row HTML
     * @param {Object} defect - Defect data
     * @param {boolean} showCheckbox - Whether to show selection checkbox
     * @returns {string} HTML
     */
    createDefectRow(defect, showCheckbox = false) {
        // Handle both table row and div formats depending on context
        // Assuming table format based on legacy code structure
        
        const issueKey = defect.key || defect.issue_key;
        const summary = defect.summary || 'No summary';
        const priority = defect.priority || 'Medium';
        const owner = defect.new_proposed_owner || defect.proposed_owner || 'Unassigned';
        const status = defect.status || 'Unknown';
        
        return `
            <tr class="defect-row" data-issue-key="${issueKey}">
                ${showCheckbox ? `
                <td>
                    <input type="checkbox" class="form-check-input rca-select-checkbox" 
                           value="${issueKey}">
                </td>` : ''}
                <td>
                    <a href="${defect.url || '#'}" target="_blank" class="issue-key">${issueKey}</a>
                </td>
                <td>
                    <div class="summary-cell" title="${this.escapeHtml(summary)}">
                        ${this.escapeHtml(summary)}
                    </div>
                </td>
                <td>
                    <span class="badge bg-${this.getPriorityClass(priority)}">
                        ${priority}
                    </span>
                </td>
                <td>
                    <span class="badge bg-secondary">${status}</span>
                </td>
                <td>
                    ${this.createOwnerDisplay(owner)}
                </td>
                <td>
                    <div class="btn-group btn-group-sm">
                        ${showCheckbox ? `
                        <button class="btn btn-outline-success btn-generate-rca" 
                                data-issue-key="${issueKey}" title="Generate RCA">
                            <i class="fas fa-magic"></i>
                        </button>` : ''}
                        <button class="btn btn-outline-primary btn-view-details" 
                                data-issue-key="${issueKey}" title="View Details">
                            <i class="fas fa-eye"></i>
                        </button>
                        <button class="btn btn-outline-secondary btn-edit-owner" 
                                data-issue-key="${issueKey}" 
                                data-current-owner="${this.escapeHtml(owner)}"
                                title="Edit Owner">
                            <i class="fas fa-edit"></i>
                        </button>
                    </div>
                </td>
            </tr>
        `;
    }

    /**
     * Create owner display HTML
     */
    createOwnerDisplay(owner) {
        if (!owner || owner === 'Unassigned') {
            return '<span class="text-muted">Unassigned</span>';
        }
        
        // Simple avatar generation from initials
        const initials = owner.split(' ').map(n => n[0]).join('').substring(0, 2).toUpperCase();
        
        return `
            <div class="d-flex align-items-center">
                <div class="bg-primary text-white rounded-circle d-flex justify-content-center align-items-center me-2" 
                     style="width: 24px; height: 24px; font-size: 10px;">
                    ${initials}
                </div>
                <span>${this.escapeHtml(owner)}</span>
            </div>
        `;
    }

    /**
     * Get priority class
     * @param {string} priority - Priority
     * @returns {string} Bootstrap class
     */
    getPriorityClass(priority) {
        const p = priority.toLowerCase();
        if (p.includes('high') || p.includes('critical')) return 'danger';
        if (p.includes('medium')) return 'warning';
        if (p.includes('low')) return 'success';
        return 'info';
    }

    /**
     * Filter by owner
     * @param {string} owner - Owner name
     */
    filterByOwner(owner) {
        // Get the active category tab
        const activeTab = document.querySelector('.nav-link.active[data-category]');
        const category = activeTab ? activeTab.dataset.category : 'all';
        
        // Filter the defects data
        let filteredDefects;
        if (!owner || owner === '') {
            // Show all defects
            filteredDefects = this.completedDefects[category] || [];
        } else if (owner === 'unassigned') {
            // Show only unassigned
            filteredDefects = (this.completedDefects[category] || []).filter(d => {
                const proposedOwner = d.new_proposed_owner || d.proposed_owner || '';
                return !proposedOwner || proposedOwner === 'Unassigned';
            });
        } else {
            // Filter by specific owner
            filteredDefects = (this.completedDefects[category] || []).filter(d => {
                const proposedOwner = d.new_proposed_owner || d.proposed_owner || '';
                return proposedOwner.includes(owner);
            });
        }
        
        // Re-render the table with filtered data
        const tbody = document.querySelector(`#completedDefectsTable-${category} tbody`);
        if (!tbody) return;
        
        tbody.innerHTML = '';
        
        if (filteredDefects.length === 0) {
            const colspan = category === 'requires_rca' ? 8 : (category === 'all' ? 8 : 7);
            tbody.innerHTML = `<tr><td colspan="${colspan}" class="text-center text-muted">No defects match the filter</td></tr>`;
            return;
        }
        
        filteredDefects.forEach(defect => {
            const row = this.createCompletedDefectRow(defect, category);
            tbody.insertAdjacentHTML('beforeend', row);
        });
    }
    
    /**
     * Update RCA selection count
     */
    updateRcaSelectionCount() {
        const count = document.querySelectorAll('.rca-select-checkbox:checked').length;
        const countSpan = document.getElementById('selectedRcaCount');
        if (countSpan) countSpan.textContent = `${count} selected`;
        
        const btn = document.getElementById('updateAllRcaBtn');
        if (btn) btn.disabled = count === 0;
    }
    
    /**
     * Handle RCA Generation for single issue
     */
    async handleRcaGeneration(issueKey) {
        try {
            this.rcaModal.showProgress(`Generating RCA for ${issueKey}...`, 0);
            this.console.info(`Generating RCA for ${issueKey}...`);
            
            const response = await this.api.generateRca(issueKey);
            
            if (response.success && response.rca_content) {
                this.console.success(`RCA generated for ${issueKey}`);
                this.rcaModal.showSingleRca(issueKey, response.rca_content);
            } else {
                throw new Error('No RCA content received');
            }
            
        } catch (error) {
            console.error('RCA generation failed:', error);
            this.console.error(`Failed to generate RCA for ${issueKey}`);
            this.rcaModal.showError(`Failed to generate RCA: ${error.message}`);
        }
    }
    
    /**
     * Handle Single Issue RCA Generation from input field
     * This is called when user enters an issue key in the input field and clicks Generate RCA
     */
    async handleSingleIssueRcaGeneration() {
        const issueIdInput = document.getElementById('singleIssueIdInput');
        const issueKey = issueIdInput?.value?.trim();
        
        // Validate input - check if empty
        if (!issueKey) {
            this.console.warning('Please enter a Jira Issue ID');
            this.showToast('Please enter a Jira Issue ID', 'warning');
            issueIdInput?.focus();
            return;
        }
        
        // Validate format (e.g., BCIN-123, BCVE-5106)
        const issueKeyPattern = /^[A-Z]+-\d+$/;
        if (!issueKeyPattern.test(issueKey)) {
            this.console.warning('Invalid Issue ID format. Use format: PROJ-123');
            this.showToast('Invalid Issue ID format. Use format: PROJ-123', 'warning');
            issueIdInput?.focus();
            return;
        }
        
        console.log(`[RCA] Generating RCA for single issue from input: ${issueKey}`);
        
        // Save issue ID to localStorage for persistence after page refresh
        localStorage.setItem('customer_defects_last_rca_issue_id', issueKey);
        console.log(`[RCA] Saved issue ID to localStorage: ${issueKey}`);
        
        // Reuse existing handleRcaGeneration method
        await this.handleRcaGeneration(issueKey);
        
        // Note: Input field is intentionally kept populated so it persists after refresh
    }
    
    /**
     * Handle Batch RCA Generation
     */
    async handleBatchRcaGeneration() {
        const selected = Array.from(document.querySelectorAll('.rca-select-checkbox:checked'))
                              .map(cb => cb.value);
        
        if (selected.length === 0) return;
        
        try {
            this.rcaModal.showProgress(`Starting batch RCA for ${selected.length} issues...`, 0);
            this.console.info(`Starting batch RCA for ${selected.length} issues...`);
            
            const response = await this.api.startBatchRca(selected);
            
            if (response.task_id) {
                this.console.success(`Batch RCA started (Task ID: ${response.task_id})`);
                // Poll for batch status
                await this.pollBatchRcaStatus(response.task_id, selected.length);
            } else {
                throw new Error('No task ID received');
            }
            
        } catch (error) {
            console.error('Batch RCA failed:', error);
            this.console.error('Failed to start batch RCA');
            this.rcaModal.showError(`Failed to start batch RCA: ${error.message}`);
        }
    }
    
    /**
     * Poll batch RCA status
     */
    async pollBatchRcaStatus(taskId, totalIssues) {
        const maxAttempts = CONFIG.polling.maxRetries;
        let attempts = 0;
        
        const poll = async () => {
            try {
                const status = await this.api.getBatchRcaStatus(taskId);
                
                if (status.status === 'completed' || status.status === 'SUCCESS') {
                    this.console.success('Batch RCA completed!');
                    
                    // Show batch results in modal
                    if (status.results) {
                        this.rcaModal.showBatchRca(status.results);
                    } else {
                        this.rcaModal.showError('No results received from batch RCA');
                    }
                    
                } else if (status.status === 'failed' || status.status === 'FAILURE') {
                    this.console.error('Batch RCA failed');
                    this.rcaModal.showError('Batch RCA processing failed');
                    
                } else {
                    // Still running, update progress
                    const progress = status.progress || 0;
                    const percentage = (progress / totalIssues) * 100;
                    this.rcaModal.showProgress(
                        `Processing ${progress}/${totalIssues} issues...`,
                        percentage
                    );
                    
                    attempts++;
                    if (attempts < maxAttempts) {
                        setTimeout(poll, CONFIG.polling.interval);
                    } else {
                        this.console.error('Polling timeout');
                        this.rcaModal.showError('Batch RCA polling timeout');
                    }
                }
                
            } catch (error) {
                console.error('Polling error:', error);
                attempts++;
                if (attempts < maxAttempts) {
                    setTimeout(poll, CONFIG.polling.interval);
                } else {
                    this.console.error('Polling failed');
                    this.rcaModal.showError('Failed to poll batch RCA status');
                }
            }
        };
        
        poll();
    }
    
    /**
     * Save RCA to Jira with optional labels
     * UPDATED: Include labels in API request (Phase 3 Frontend)
     */
    async saveRcaToJira() {
        try {
            const { rcaData, labels } = this.rcaModal.getEditedRcaData();
            
            // Build updates array with labels applied to each issue
            const updates = Object.entries(rcaData).map(([issueKey, rca]) => ({
                issue_key: issueKey,
                rca_content: rca,
                labels: labels  // Apply same labels to all issues in batch
            }));
            
            if (updates.length === 0) {
                this.rcaModal.showError('No RCA content to save');
                return;
            }
            
            this.rcaModal.showProgress('Saving RCA to Jira...', 0);
            
            // Log labels info if provided
            if (labels) {
                this.console.info(`Saving RCA for ${updates.length} issue(s) with labels: ${labels}`);
            } else {
                this.console.info(`Saving RCA for ${updates.length} issue(s)...`);
            }
            
            const response = await this.api.updateJiraRca(updates, labels);
            
            if (response.success) {
                // Build success message with labels info
                let successMsg = `RCA saved for ${updates.length} issue(s)`;
                if (response.results && response.results.some(r => r.labels_added && r.labels_added.length > 0)) {
                    const totalLabelsAdded = response.results.reduce(
                        (sum, r) => sum + (r.labels_added?.length || 0), 0
                    );
                    successMsg += ` (${totalLabelsAdded} labels added)`;
                }
                
                this.console.success(successMsg);
                this.rcaModal.showSuccess('RCA successfully saved to Jira!');
                
                // Refresh the requires_rca tab
                setTimeout(() => {
                    this.loadDefectsForCategory('requires_rca');
                }, 2000);
            } else {
                throw new Error(response.message || 'Failed to save RCA');
            }
            
        } catch (error) {
            console.error('Failed to save RCA:', error);
            this.console.error('Failed to save RCA to Jira');
            this.rcaModal.showError(`Failed to save RCA: ${error.message}`);
        }
    }
    
    /**
     * Handle View Details
     */
    async handleViewDetails(issueKey, jobId = null) {
        try {
            // Use provided jobId or fall back to currentJobId
            const effectiveJobId = jobId || this.currentJobId;
            
            if (!effectiveJobId) {
                console.error('No job ID available for viewing details');
                return;
            }
            
            const response = await this.api.getDefectDetails(effectiveJobId, issueKey);
            
            if (response.defect) {
                // Populate and show details modal
                const modalBody = document.getElementById('defectDetailsContent');
                if (modalBody) {
                    const defect = response.defect;
                    modalBody.innerHTML = `
                        <div class="row">
                            <div class="col-md-6">
                                <p><strong>Issue Key:</strong> ${defect.key}</p>
                                <p><strong>Summary:</strong> ${defect.summary}</p>
                                <p><strong>Status:</strong> <span class="badge bg-secondary">${defect.status}</span></p>
                                <p><strong>Priority:</strong> <span class="badge bg-${this.getPriorityClass(defect.priority)}">${defect.priority}</span></p>
                            </div>
                            <div class="col-md-6">
                                <p><strong>Assignee:</strong> ${defect.assignee || 'Unassigned'}</p>
                                <p><strong>Proposed Owner (AI):</strong> ${defect.proposed_owner || 'N/A'}</p>
                                <p><strong>Confidence:</strong> ${defect.confidence ? (defect.confidence * 100).toFixed(0) + '%' : 'N/A'}</p>
                                <p><strong>Project:</strong> ${defect.project || 'N/A'}</p>
                            </div>
                        </div>
                        <hr>
                        <div>
                            <h6>Description:</h6>
                            <p>${defect.description || 'No description available'}</p>
                        </div>
                        ${defect.reason ? `
                        <hr>
                        <div>
                            <h6>Assignment Reason:</h6>
                            <p>${defect.reason}</p>
                        </div>` : ''}
                        <hr>
                        <div class="row">
                            <div class="col-md-6">
                                <p><strong>Created:</strong> ${defect.created ? new Date(defect.created).toLocaleString() : 'N/A'}</p>
                            </div>
                            <div class="col-md-6">
                                <p><strong>Updated:</strong> ${defect.updated ? new Date(defect.updated).toLocaleString() : 'N/A'}</p>
                            </div>
                        </div>
                    `;
                    
                    // Show modal using Bootstrap API
                    const modalEl = document.getElementById('defectDetailsModal');
                    if (modalEl && window.bootstrap) {
                        const modal = new window.bootstrap.Modal(modalEl);
                        modal.show();
                    }
                }
            }
            
        } catch (error) {
            console.error('Failed to load details:', error);
            this.console.error(`Failed to load details for ${issueKey}`);
        }
    }
    
    
    /**
     * Handle Edit Owner
     */
    async handleEditOwner(issueKey, jobId = null, currentOwner = '') {
        // Populate edit owner modal
        const modalIssueKey = document.getElementById('editOwnerIssueKey');
        const modalCurrentOwner = document.getElementById('editOwnerCurrent');
        const modalNewOwnerSelect = document.getElementById('editOwnerSelect');
        
        if (modalIssueKey) modalIssueKey.textContent = issueKey;
        if (modalCurrentOwner) modalCurrentOwner.textContent = currentOwner || 'Unassigned';
        
        // Populate dropdown with team owners
        if (modalNewOwnerSelect) {
            modalNewOwnerSelect.innerHTML = '<option value="">Select new owner...</option>';
            this.teamOwners.forEach(owner => {
                const option = document.createElement('option');
                // Handle both string and object formats
                const ownerName = typeof owner === 'string' ? owner : (owner.name || owner);
                option.value = ownerName;
                option.textContent = ownerName;
                if (ownerName === currentOwner) option.selected = true;
                modalNewOwnerSelect.appendChild(option);
            });
        }
        
        // Store jobId and issueKey for save handler
        this.editOwnerData = { issueKey, jobId: jobId || this.currentJobId };
        
        // Show modal
        const modalEl = document.getElementById('editOwnerModal');
        if (modalEl && window.bootstrap) {
            const modal = new window.bootstrap.Modal(modalEl);
            modal.show();
            
            // Add save handler
            const saveBtn = document.getElementById('saveOwnerBtn');
            if (saveBtn) {
                saveBtn.onclick = () => this.saveOwnerUpdate(modal);
            }
        }
    }
    
    /**
     * Save owner update
     */
    async saveOwnerUpdate(modal) {
        const newOwnerSelect = document.getElementById('editOwnerSelect');
        const newOwner = newOwnerSelect?.value;
        
        if (!newOwner) {
            alert('Please select a new owner');
            return;
        }
        
        try {
            const { issueKey, jobId } = this.editOwnerData;
            
            await this.api.updateOwner(issueKey, newOwner);
            
            this.console.success(`Owner updated for ${issueKey}`);
            modal.hide();
            
            // Refresh completed defects
            await this.loadCompletedDefects();
            
        } catch (error) {
            console.error('Failed to update owner:', error);
            this.console.error(`Failed to update owner`);
        }
    }
    
    /**
     * Update completed RCA selection count
     */
    updateCompletedRcaSelectionCount() {
        const count = document.querySelectorAll('.completed-rca-select-checkbox:checked').length;
        const countSpan = document.getElementById('completedSelectedRcaCount');
        if (countSpan) countSpan.textContent = `${count} selected`;
        
        const btn = document.getElementById('completedBatchRcaBtn');
        if (btn) btn.disabled = count === 0;
    }
    
    /**
     * Handle completed batch RCA generation
     */
    async handleCompletedBatchRcaGeneration() {
        const selected = Array.from(document.querySelectorAll('.completed-rca-select-checkbox:checked'))
                              .map(cb => cb.value);
        
        if (selected.length === 0) return;
        
        // Use the same batch RCA generation logic
        await this.handleBatchRcaGeneration();
    }
    
    /**
     * Update defect count badge
     */
    updateDefectCount(category, count) {
        const badge = document.getElementById(`count-${category}`);
        if (badge) badge.textContent = count;
    }
    
    /**
     * Update connection status badge
     * @param {string} status - Status: 'ready', 'connecting', 'error'
     */
    updateConnectionStatus(status) {
        const badge = document.getElementById('connectionStatus');
        if (!badge) return;

        // Remove all status classes
        badge.classList.remove('bg-secondary', 'bg-success', 'bg-warning', 'bg-danger');

        switch (status) {
            case 'ready':
                badge.classList.add('bg-success');
                badge.textContent = 'Ready';
                break;
            case 'connecting':
                badge.classList.add('bg-warning');
                badge.textContent = 'Connecting...';
                break;
            case 'error':
                badge.classList.add('bg-danger');
                badge.textContent = 'Error';
                break;
            default:
                badge.classList.add('bg-secondary');
                badge.textContent = 'Ready';
        }
    }

    /**
     * Show toast notification
     * @param {string} message - Message to display
     * @param {string} type - Toast type: 'success', 'warning', 'error', 'info'
     */
    showToast(message, type = 'info') {
        // Try to use existing toast container, create if not exists
        let toastContainer = document.getElementById('toastContainer');
        if (!toastContainer) {
            toastContainer = document.createElement('div');
            toastContainer.id = 'toastContainer';
            toastContainer.className = 'toast-container position-fixed bottom-0 end-0 p-3';
            toastContainer.style.zIndex = '9999';
            document.body.appendChild(toastContainer);
        }
        
        // Map type to Bootstrap classes
        const bgClass = {
            'success': 'bg-success',
            'warning': 'bg-warning',
            'error': 'bg-danger',
            'info': 'bg-primary'
        }[type] || 'bg-primary';
        
        const textClass = type === 'warning' ? 'text-dark' : 'text-white';
        
        // Create toast element
        const toastId = `toast-${Date.now()}`;
        const toastHtml = `
            <div id="${toastId}" class="toast align-items-center ${bgClass} ${textClass} border-0" role="alert" aria-live="assertive" aria-atomic="true">
                <div class="d-flex">
                    <div class="toast-body">
                        ${this.escapeHtml(message)}
                    </div>
                    <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button>
                </div>
            </div>
        `;
        
        toastContainer.insertAdjacentHTML('beforeend', toastHtml);
        
        // Initialize and show toast
        const toastElement = document.getElementById(toastId);
        if (toastElement && typeof bootstrap !== 'undefined') {
            const bsToast = new bootstrap.Toast(toastElement, { delay: 4000 });
            bsToast.show();
            
            // Clean up after toast is hidden
            toastElement.addEventListener('hidden.bs.toast', () => {
                toastElement.remove();
            });
        }
    }

    /**
     * Escape HTML
     */
    escapeHtml(unsafe) {
        if (!unsafe) return '';
        return unsafe
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }
    
    /**
     * Format category label for display
     * @param {string} category - Category key (e.g., 'urgent_research')
     * @returns {string} Formatted label (e.g., 'Urgent Research')
     */
    formatCategoryLabel(category) {
        if (!category) return 'N/A';
        
        const labels = {
            'unscheduled': 'Unscheduled',
            'urgent_research': 'Urgent Research',
            'future_release': 'Future Release',
            'requires_rca': 'Requires RCA'
        };
        
        return labels[category] || category.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
    }
}

// Initialize on DOM ready
function initializeApp() {
    console.log('🔵 [DEBUG] Initializing app...');
    console.log('🔵 [DEBUG] Document ready state:', document.readyState);
    console.log('🔵 [DEBUG] Creating CustomerDefectAnalyzer...');
    window.customerDefectAnalyzer = new CustomerDefectAnalyzer();
    console.log('🔵 [DEBUG] Calling init()...');
    window.customerDefectAnalyzer.init();
}

// Check if DOM is already ready (handles defer scripts that load after DOMContentLoaded)
if (document.readyState === 'loading') {
    console.log('🔵 [DEBUG] Document still loading, waiting for DOMContentLoaded...');
    document.addEventListener('DOMContentLoaded', initializeApp);
} else {
    console.log('🔵 [DEBUG] Document already ready, initializing immediately...');
    initializeApp();
}

export default CustomerDefectAnalyzer;
