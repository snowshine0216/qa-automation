/**
 * Visual Diff Report History - Main Entry Point
 * Manages the display and interaction with historical analysis reports
 */

import CONFIG from './config.js';
import { showToast } from './utils/toast.js';
import { formatTime } from './utils/helpers.js';

console.log('Reports module loaded');

/**
 * Report History Manager
 * Handles loading, filtering, and displaying historical reports
 */
class ReportHistoryManager {
    constructor() {
        this.currentPage = 1;
        this.pageSize = 20;
        this.isLoading = false;
    }
    
    /**
     * Initialize the manager
     */
    init() {
        console.log('ReportHistoryManager.init() called');
        this.setupEventListeners();
        console.log('About to load reports...');
        this.loadReports();
    }
    
    /**
     * Setup event listeners
     */
    setupEventListeners() {
        // Filter button
        const filterBtn = document.getElementById('filterBtn');
        if (filterBtn) {
            filterBtn.addEventListener('click', () => this.handleFilter());
        }
        
        // Enter key in filter input
        const filterInput = document.getElementById('jenkinsUrlFilter');
        if (filterInput) {
            filterInput.addEventListener('keypress', (e) => {
                if (e.key === 'Enter') {
                    this.handleFilter();
                }
            });
        }
    }
    
    /**
     * Handle filter action
     */
    handleFilter() {
        this.currentPage = 1;
        this.loadReports();
    }
    
    /**
     * Load reports from API
     * @param {number} page - Page number to load
     */
    async loadReports(page = 1) {
        if (this.isLoading) return;
        
        try {
            this.isLoading = true;
            this.showLoadingState();
            
            const params = new URLSearchParams({
                page: page,
                page_size: this.pageSize
            });
            
            const filter = document.getElementById('jenkinsUrlFilter')?.value?.trim();
            if (filter) {
                params.append('jenkins_url', filter);
            }
            
            const response = await fetch(`${CONFIG.api.endpoints.reportList}?${params}`, {
                method: 'GET',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCsrfToken()
                },
                credentials: 'same-origin'
            });
            
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: ${response.statusText}`);
            }
            
            const data = await response.json();
            
            this.currentPage = page;
            this.renderReports(data.reports);
            this.renderPagination(data.page, data.total_pages, data.total);
            
        } catch (error) {
            console.error('Failed to load reports:', error);
            showToast(`Failed to load reports: ${error.message}`, 'error', 5000);
            this.showEmptyState('Failed to load reports. Please try again.');
        } finally {
            this.isLoading = false;
        }
    }
    
    /**
     * Render reports table
     * @param {Array} reports - List of reports
     */
    renderReports(reports) {
        const tbody = document.getElementById('reportsTableBody');
        if (!tbody) return;
        
        tbody.innerHTML = '';
        
        if (!reports || reports.length === 0) {
            this.showEmptyState('No reports found. Start an analysis to create your first report.');
            return;
        }
        
        reports.forEach(report => {
            const row = this.createReportRow(report);
            tbody.appendChild(row);
        });
    }
    
    /**
     * Create a table row for a report
     * @param {Object} report - Report data
     * @returns {HTMLTableRowElement}
     */
    createReportRow(report) {
        const row = document.createElement('tr');
        
        const date = new Date(report.analyzed_at).toLocaleString('en-US', {
            year: 'numeric',
            month: 'short',
            day: 'numeric',
            hour: '2-digit',
            minute: '2-digit'
        });
        
        // Get mode badge color and icon
        const modeColors = {
            standard: 'secondary',
            regression: 'danger',
            feature_change: 'primary',
            debug: 'warning'
        };
        const modeIcons = {
            standard: 'fa-check-circle',
            regression: 'fa-exclamation-triangle',
            feature_change: 'fa-pencil-alt',
            debug: 'fa-bug'
        };
        const modeColor = modeColors[report.analysis_mode] || 'secondary';
        const modeIcon = modeIcons[report.analysis_mode] || 'fa-circle';
        
        // Cost metrics extraction
        const costMetrics = report.cost_metrics || {};
        const costDisplay = costMetrics.estimated_cost_usd 
            ? `$${costMetrics.estimated_cost_usd.toFixed(4)}`
            : '-';
        const timeDisplay = formatTime(costMetrics.response_time_ms);
        
        row.innerHTML = `
            <td>${date}</td>
            <td>
                <span class="jenkins-url" title="${this.escapeHtml(report.jenkins_url || '')}">
                    ${this.escapeHtml(report.jenkins_url || 'Debug Mode')}
                </span>
            </td>
            <td><code>${this.escapeHtml(report.vision_model)}</code></td>
            <td>
                <span class="badge bg-${modeColor}">
                    <i class="fas ${modeIcon}"></i>
                    ${this.escapeHtml(report.analysis_mode_display || report.analysis_mode)}
                </span>
                ${report.has_feature_context ? '<i class="fas fa-image text-info ms-1" title="Has reference images"></i>' : ''}
            </td>
            <td>${report.total_tests}</td>
            <td class="failed">${report.failed_tests}</td>
            <td class="passed">${report.passed_tests}</td>
            <td class="review">${report.needs_review_tests}</td>
            <td class="cost-column">
                <span class="cost-badge" title="Estimated cost for this analysis">
                    ${costDisplay}
                </span>
                <small class="text-muted d-block">
                    ${timeDisplay}
                </small>
            </td>
            <td>
                <div class="btn-group" role="group">
                    <button type="button" class="btn btn-sm btn-primary view-report-btn" 
                            data-report-id="${report.id}">
                        <i class="fas fa-eye"></i> View
                    </button>
                    <button type="button" class="btn btn-sm btn-secondary reanalyze-btn" 
                            data-jenkins-url="${this.escapeHtml(report.jenkins_url || '')}"
                            data-vision-model="${this.escapeHtml(report.vision_model)}">
                        <i class="fas fa-redo"></i> Re-analyze
                    </button>
                </div>
            </td>
        `;
        
        // Add event listeners
        const viewBtn = row.querySelector('.view-report-btn');
        viewBtn?.addEventListener('click', () => this.viewReport(report.id));
        
        const reanalyzeBtn = row.querySelector('.reanalyze-btn');
        reanalyzeBtn?.addEventListener('click', () => this.reanalyze(report.jenkins_url, report.vision_model));
        
        return row;
    }
    
    /**
     * Render pagination controls
     * @param {number} currentPage
     * @param {number} totalPages
     * @param {number} totalReports
     */
    renderPagination(currentPage, totalPages, totalReports) {
        const pagination = document.getElementById('pagination');
        if (!pagination) return;
        
        pagination.innerHTML = '';
        
        if (totalPages <= 1) return;
        
        // Previous button
        const prevItem = this.createPaginationItem('Previous', currentPage - 1, currentPage === 1);
        pagination.appendChild(prevItem);
        
        // Page numbers (show max 5 pages)
        const startPage = Math.max(1, currentPage - 2);
        const endPage = Math.min(totalPages, startPage + 4);
        
        for (let i = startPage; i <= endPage; i++) {
            const item = this.createPaginationItem(i, i, false, i === currentPage);
            pagination.appendChild(item);
        }
        
        // Next button
        const nextItem = this.createPaginationItem('Next', currentPage + 1, currentPage === totalPages);
        pagination.appendChild(nextItem);
    }
    
    /**
     * Create pagination item
     * @param {string|number} text
     * @param {number} page
     * @param {boolean} disabled
     * @param {boolean} active
     * @returns {HTMLLIElement}
     */
    createPaginationItem(text, page, disabled = false, active = false) {
        const li = document.createElement('li');
        li.className = `page-item${disabled ? ' disabled' : ''}${active ? ' active' : ''}`;
        
        const link = document.createElement('a');
        link.className = 'page-link';
        link.href = '#';
        link.textContent = text;
        
        if (!disabled) {
            link.addEventListener('click', (e) => {
                e.preventDefault();
                this.loadReports(page);
            });
        }
        
        li.appendChild(link);
        return li;
    }
    
    /**
     * View a specific report
     * @param {number} reportId
     */
    async viewReport(reportId) {
        try {
            showToast('Loading report...', 'info', 2000);
            
            const response = await fetch(CONFIG.api.endpoints.reportDetail(reportId), {
                method: 'GET',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCsrfToken()
                },
                credentials: 'same-origin'
            });
            
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}: ${response.statusText}`);
            }
            
            const data = await response.json();
            
            // If debug mode, use special handler
            if (data.analysis_mode === 'debug') {
                this.handleViewDebugReport(data);
                return;
            }
            
            // Store report data and redirect to analysis page
            sessionStorage.setItem('viewReportData', JSON.stringify(data));
            window.location.href = `/visual-diff/?report_id=${reportId}`;
            
        } catch (error) {
            console.error('Failed to load report:', error);
            showToast(`Failed to load report: ${error.message}`, 'error', 5000);
        }
    }
    
    /**
     * When viewing a debug mode report from history,
     * store context and navigate to analysis page with prefill
     * @param {Object} reportData - Full report data from API
     */
    handleViewDebugReport(reportData) {
        // Store in sessionStorage for page reload
        sessionStorage.setItem('viewReportData', JSON.stringify(reportData));
        sessionStorage.setItem('prefillDebugUrls', 'true');
        
        // Navigate to analysis page with report_id
        window.location.href = `/visual-diff/?report_id=${reportData.id}`;
    }
    
    /**
     * Re-analyze with same Jenkins URL and model
     * @param {string} jenkinsUrl
     * @param {string} visionModel
     */
    reanalyze(jenkinsUrl, visionModel) {
        // Redirect to analysis page with URL and model pre-filled
        const url = new URL('/visual-diff/', window.location.origin);
        url.searchParams.set('jenkins_url', jenkinsUrl);
        if (visionModel) {
            url.searchParams.set('vision_model', visionModel);
        }
        window.location.href = url.toString();
    }
    
    /**
     * Show loading state
     */
    showLoadingState() {
        const tbody = document.getElementById('reportsTableBody');
        if (!tbody) return;
        
        tbody.innerHTML = `
            <tr class="loading-row">
                <td colspan="9">
                    <div class="loading-spinner"></div>
                    <div class="mt-2">Loading reports...</div>
                </td>
            </tr>
        `;
    }
    
    /**
     * Show empty state
     * @param {string} message
     */
    showEmptyState(message) {
        const tbody = document.getElementById('reportsTableBody');
        if (!tbody) return;
        
        tbody.innerHTML = `
            <tr class="empty-state">
                <td colspan="9">
                    <div>
                        <i class="fas fa-inbox"></i>
                        <p class="mt-3">${this.escapeHtml(message)}</p>
                    </div>
                </td>
            </tr>
        `;
    }
    
    /**
     * Truncate string to max length
     * @param {string} str
     * @param {number} maxLen
     * @returns {string}
     */
    truncate(str, maxLen) {
        return str && str.length > maxLen ? str.substring(0, maxLen) + '...' : str;
    }
    
    /**
     * Escape HTML to prevent XSS
     * @param {string} str
     * @returns {string}
     */
    escapeHtml(str) {
        const div = document.createElement('div');
        div.textContent = str;
        return div.innerHTML;
    }
    
    /**
     * Get CSRF token from cookie
     * @returns {string}
     */
    getCsrfToken() {
        const name = 'csrftoken';
        const cookies = document.cookie.split(';');
        for (let cookie of cookies) {
            const [key, value] = cookie.trim().split('=');
            if (key === name) return value;
        }
        return '';
    }
}

// Initialize on page load
console.log('Setting up DOMContentLoaded listener');
document.addEventListener('DOMContentLoaded', () => {
    console.log('DOMContentLoaded fired, initializing ReportHistoryManager');
    const manager = new ReportHistoryManager();
    manager.init();
    console.log('ReportHistoryManager initialized');
});
