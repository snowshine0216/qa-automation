# Visual Diff Service - Frontend Updates

**Related**: [Refactoring Design](./REFACTORING_DESIGN.md), [Celery Tasks](./REFACTORING_CELERY_TASKS.md), [API Design](./REFACTORING_API.md)

## Overview

This document describes the frontend updates for the Visual Diff Service, including simplified cache management and new report history UI.

**Key Principles**:
- ES6 modules with service/component/utility pattern
- Use shared utilities from `/static/js/utils/`
- Webpack asset loading with `{% webpack_js %}` and `{% webpack_css %}`
- No inline JS/CSS in templates
- Component file size: 100-250 lines per file

## 1. Updated Configuration Form

### File: `templates/visual_diff_ui/analysis.html` (UPDATED)

**Current file**: Already exists with old cache toggles that need to be simplified.

#### Simplified Cache Toggle

Replace the two confusing cache toggles with a single clear toggle:

```html
<!-- OLD: Two confusing toggles (LINES 84-96) -->
<div class="form-check form-switch mb-2">
    <input class="form-check-input" type="checkbox" id="useDb" name="use_db" value="true" checked>
    <label class="form-check-label" for="useDb">
        Use Database Cache (faster for repeated analyses)
    </label>
</div>
<div class="form-check form-switch mb-3">
    <input class="form-check-input" type="checkbox" id="forceRefresh" name="force_refresh" value="true">
    <label class="form-check-label" for="forceRefresh">
        Force Refresh (ignore cached results)
    </label>
</div>

<!-- NEW: Single clear toggle -->
<div class="form-check form-switch mb-3">
    <input class="form-check-input" type="checkbox" id="cacheEnabled" name="cache_enabled" value="true" checked>
    <label class="form-check-label" for="cacheEnabled">
        <strong>Use Cache</strong> - Use cached results from previous analyses (faster)
    </label>
    <small class="form-text text-muted d-block mt-1">
        Uncheck to force fresh analysis of all images and ignore cached results.
    </small>
</div>
```

#### Updated JavaScript in `main.js`

**File**: `static/visual_diff/js/main.js` (UPDATED)

Update the `getFormData()` method (around line 148-170):

```javascript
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

    // Build data object with snake_case keys matching API
    const data = {
        jenkins_url: jenkinsUrl,
        username: username,
        api_token: apiToken,
        cache_enabled: cacheEnabled,  // NEW: simplified cache control
        vision_model: visionModel
    };

    // Only include max_jobs if a value is provided
    if (maxJobsValue) {
        data.max_jobs = parseInt(maxJobsValue, 10);
    }

    return data;
}
```

---

## 2. Report History UI (NEW)

### File: `templates/visual_diff_ui/reports.html` (NEW)

**New file** to be created for viewing historical analysis reports.

```html
{% extends 'base.html' %}
{% load static %}

{% block title %}Visual Diff Analysis History{% endblock %}

{% block extra_css %}
{% load webpack_assets %}
{% webpack_css 'visual-diff/reports' %}
{% endblock %}

{% block content %}
<div class="container-fluid">
    <div class="header-section">
        <h1 class="visual-diff-main-title mb-0 text-primary">
            <i class="fas fa-history"></i> Visual Diff Analysis History
        </h1>
        <p class="lead">View and manage previous analysis reports</p>
    </div>

    <!-- Filter Section -->
    <div class="card mb-4">
        <div class="card-header">
            <h5 class="visual-diff-section-title mb-0 text-primary">
                <i class="fas fa-filter"></i> Filter Reports
            </h5>
        </div>
        <div class="card-body">
            <div class="row">
                <div class="col-md-10">
                    <input type="text" class="form-control" id="jenkinsUrlFilter" 
                           placeholder="Filter by Jenkins URL (partial match)">
                </div>
                <div class="col-md-2">
                    <button class="btn btn-primary w-100" id="filterBtn">
                        <i class="fas fa-search"></i> Filter
                    </button>
                </div>
            </div>
        </div>
    </div>

    <!-- Reports Table -->
    <div class="card">
        <div class="card-header">
            <h5 class="visual-diff-section-title mb-0 text-primary">
                <i class="fas fa-table"></i> Analysis Reports
            </h5>
        </div>
        <div class="card-body">
            <div class="table-responsive">
                <table class="table table-hover reports-table">
                    <thead class="table-light">
                        <tr>
                            <th>Date</th>
                            <th>Jenkins URL</th>
                            <th>Model</th>
                            <th>Total Tests</th>
                            <th>Failed</th>
                            <th>Passed</th>
                            <th>Needs Review</th>
                            <th>Actions</th>
                        </tr>
                    </thead>
                    <tbody id="reportsTableBody">
                        <!-- Populated by JavaScript -->
                    </tbody>
                </table>
            </div>

            <!-- Pagination -->
            <nav aria-label="Report pagination" class="mt-3">
                <ul class="pagination justify-content-center" id="pagination">
                    <!-- Populated by JavaScript -->
                </ul>
            </nav>
        </div>
    </div>
</div>
{% endblock %}

{% block extra_js %}
{% load webpack_assets %}
{% webpack_js 'visual-diff/reports' %}
{% endblock %}
```

### CSS: `static/visual_diff/css/reports.css` (NEW)

**New file** for report history styling. Uses Bootstrap classes where possible, custom styles for specific needs.

```css
/* ============================================
   Visual Diff Reports History Styles
   ============================================ */

/* Reports Table Enhancements */
.reports-table {
    font-size: 0.9rem;
}

.reports-table th {
    position: sticky;
    top: 0;
    background-color: #f8f9fa;
    z-index: 10;
}

.reports-table td {
    vertical-align: middle;
}

/* Status Colors */
.reports-table .failed {
    color: #dc3545;
    font-weight: 600;
}

.reports-table .passed {
    color: #28a745;
    font-weight: 600;
}

.reports-table .review {
    color: #ffc107;
    font-weight: 600;
}

/* Truncate Long URLs */
.reports-table .jenkins-url {
    max-width: 300px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
    display: inline-block;
}

.reports-table .jenkins-url:hover {
    overflow: visible;
    white-space: normal;
    word-break: break-all;
}

/* Action Buttons */
.reports-table .btn-group {
    display: flex;
    gap: 5px;
}

.reports-table .btn-sm {
    padding: 4px 8px;
    font-size: 0.875rem;
}

/* Pagination Enhancements */
.pagination .page-link {
    cursor: pointer;
}

.pagination .page-item.disabled .page-link {
    cursor: not-allowed;
}

/* Loading State */
.reports-table .loading-row {
    text-align: center;
    padding: 40px;
}

.reports-table .loading-spinner {
    display: inline-block;
    width: 2rem;
    height: 2rem;
    vertical-align: text-bottom;
    border: 0.25em solid currentColor;
    border-right-color: transparent;
    border-radius: 50%;
    animation: spinner-border 0.75s linear infinite;
}

@keyframes spinner-border {
    to {
        transform: rotate(360deg);
    }
}

/* Empty State */
.reports-table .empty-state {
    text-align: center;
    padding: 60px 20px;
    color: #6c757d;
}

.reports-table .empty-state i {
    font-size: 4rem;
    margin-bottom: 20px;
    opacity: 0.3;
}

/* Responsive Adjustments */
@media (max-width: 768px) {
    .reports-table {
        font-size: 0.8rem;
    }
    
    .reports-table .jenkins-url {
        max-width: 150px;
    }
    
    .reports-table .btn-sm {
        padding: 2px 6px;
        font-size: 0.75rem;
    }
}
```

---

## 3. Report History JavaScript (NEW)

### File: `static/visual_diff/js/reports.js` (NEW)

**New ES6 module** for report history management. Follows project conventions:
- Uses shared utilities from `/static/js/utils/`
- Service/Component pattern
- No global variables (module scope only)
- Proper error handling with toast notifications

```javascript
/**
 * Visual Diff Report History - Main Entry Point
 * Manages the display and interaction with historical analysis reports
 */

import { showToast } from '/static/js/utils/toast.js';
import { showErrorModal } from '/static/js/utils/error-handler.js';
import CONFIG from './config.js';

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
        this.setupEventListeners();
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
            showErrorModal('Failed to Load Reports', error.message);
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
        
        row.innerHTML = `
            <td>${date}</td>
            <td>
                <span class="jenkins-url" title="${this.escapeHtml(report.jenkins_url)}">
                    ${this.escapeHtml(this.truncate(report.jenkins_url, 50))}
                </span>
            </td>
            <td><code>${this.escapeHtml(report.vision_model)}</code></td>
            <td>${report.total_tests}</td>
            <td class="failed">${report.failed_tests}</td>
            <td class="passed">${report.passed_tests}</td>
            <td class="review">${report.needs_review_tests}</td>
            <td>
                <div class="btn-group" role="group">
                    <button type="button" class="btn btn-sm btn-primary view-report-btn" 
                            data-report-id="${report.id}">
                        <i class="fas fa-eye"></i> View
                    </button>
                    <button type="button" class="btn btn-sm btn-secondary reanalyze-btn" 
                            data-jenkins-url="${this.escapeHtml(report.jenkins_url)}">
                        <i class="fas fa-redo"></i> Re-analyze
                    </button>
                </div>
            </td>
        `;
        
        // Add event listeners
        const viewBtn = row.querySelector('.view-report-btn');
        viewBtn?.addEventListener('click', () => this.viewReport(report.id));
        
        const reanalyzeBtn = row.querySelector('.reanalyze-btn');
        reanalyzeBtn?.addEventListener('click', () => this.reanalyze(report.jenkins_url));
        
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
            
            // Store report data and redirect to analysis page
            sessionStorage.setItem('viewReportData', JSON.stringify(data));
            window.location.href = `/visual-diff/?report_id=${reportId}`;
            
        } catch (error) {
            console.error('Failed to load report:', error);
            showErrorModal('Failed to Load Report', error.message);
        }
    }
    
    /**
     * Re-analyze with same Jenkins URL
     * @param {string} jenkinsUrl
     */
    reanalyze(jenkinsUrl) {
        // Redirect to analysis page with URL pre-filled
        const url = new URL('/visual-diff/', window.location.origin);
        url.searchParams.set('jenkins_url', jenkinsUrl);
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
                <td colspan="8">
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
                <td colspan="8">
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
document.addEventListener('DOMContentLoaded', () => {
    const manager = new ReportHistoryManager();
    manager.init();
});
```

---

## 4. Configuration Updates

### File: `static/visual_diff/js/config.js` (UPDATED)

**Action**: Add new API endpoints for report history.

Update the `api.endpoints` section to include all endpoints from the API design:

```javascript
// API endpoints (from visual_diff_urls.py at /visual-diff/)
api: {
    endpoints: {
        // Analysis endpoints
        startAnalysis: '/visual-diff/analyze/',                     // POST - Start new analysis
        taskStatus: (taskId) => `/visual-diff/task-status/${taskId}/`,  // GET - Poll task status
        
        // Report history endpoints (NEW)
        reportList: '/visual-diff/reports/',                        // GET - List all reports with pagination
        reportDetail: (reportId) => `/visual-diff/reports/${reportId}/`,  // GET - Get detailed report
        
        // Utility endpoints
        imageProxy: '/visual-diff/image-proxy/'                     // GET - Image proxy for CORS bypass
    }
},
```

**Changes**:
- ✅ Fixed `taskStatus` endpoint path from `/visual-diff/task/${taskId}/status/` to `/visual-diff/task-status/${taskId}/`
- ✅ Added `reportList` endpoint for fetching report history
- ✅ Added `reportDetail` endpoint for fetching individual report details
- ✅ Added inline comments for clarity

**Note**: The `reports.js` module uses direct URL construction (`/api/visual-diff/reports/`) instead of importing from config. Consider updating `reports.js` to use these config values for consistency:

```javascript
// In reports.js
import CONFIG from './config.js';

// Use config endpoints
const response = await fetch(`${CONFIG.api.endpoints.reportList}?${params}`);
```

---

## 5. Navigation Updates

### File: `templates/base.html` or navigation component (UPDATED)

**Action**: Add navigation link to the Visual Diff menu section.

Check existing navigation structure in `templates/base.html` or the appropriate navigation component, then add:

```html
<!-- Visual Diff Section (find and update) -->
<li class="nav-item dropdown">
    <a class="nav-link dropdown-toggle" href="#" role="button" data-bs-toggle="dropdown">
        <i class="fas fa-images"></i> Visual Diff
    </a>
    <ul class="dropdown-menu">
        <li><a class="dropdown-item" href="{% url 'visual_diff:dashboard' %}">
            <i class="fas fa-chart-line"></i>Visual Diff Analysis
        </a></li>
        <li><a class="dropdown-item" href="{% url 'visual_diff:reports' %}">
            <i class="fas fa-history"></i> Visual Diff Report History
        </a></li>  <!-- NEW -->
    </ul>
</li>
```

**Note**: Adapt to the actual navigation structure used in the project.

---

## 6. Webpack Configuration

### File: `webpack.config.js` (UPDATED)

**Action**: Add webpack entry points for the new report history page.

Add these entries to the existing configuration (around line 21 and line 47):

```javascript
module.exports = {
    entry: {
        // ... existing entries ...
        'visual-diff/main': './static/visual_diff/js/main.js',
        'visual-diff/reports': './static/visual_diff/js/reports.js',  // NEW
        // ... other entries ...
    },
    // ... other config ...
    plugins: [
        new MiniCssExtractPlugin({
            filename: '[name].[contenthash].css',
        }),
        // ... other plugins ...
    ],
    // CSS entries (if separate)
    entry: {
        // ... existing CSS entries ...
        'visual-diff/analysis': './static/visual_diff/css/analysis.css',
        'visual-diff/reports': './static/visual_diff/css/reports.css',  // NEW
        // ... other entries ...
    },
};
```

**After adding entries**, rebuild webpack:
```bash
npm run build:prod
```

---

## 7. Task Progress Integration (EXISTING)

### File: `static/visual_diff/js/services/task-service.js` (NO CHANGES NEEDED)

**Status**: Already implemented and working correctly.

The `TaskService` class already exists and provides:
- Celery task status polling
- Progress tracking with callbacks
- Error handling
- State management

**Usage in `main.js`**:
```javascript
// Already implemented in startPolling() method
this.pollingService = new PollingService({
    onComplete: (data) => this.handleComplete(data),
    onError: (data) => this.handleError(data),
    onProgress: (progress) => this.handleProgress(progress),
    onStatusUpdate: (data) => this.handleStatusUpdate(data)
});

this.pollingService.start(taskId);
```

**No changes required** - the existing implementation is compatible with the new Celery task design.

---

## 8. URL Configuration

### File: `qm_app/urls/visual_diff_urls.py` (TO BE CREATED/UPDATED)

**Action**: Create or update URL patterns for Visual Diff views.

```python
from django.urls import path
from qm_app.views.visual_diff_views import (
    visual_diff_dashboard,
    visual_diff_reports,
    visual_diff_analyze_api,
    visual_diff_task_status_api,
    visual_diff_report_list_api,
    visual_diff_report_detail_api,
)

app_name = 'visual_diff'

urlpatterns = [
    # Dashboard (existing)
    path('', visual_diff_dashboard, name='dashboard'),
    
    # Report History (NEW)
    path('reports/', visual_diff_reports, name='reports'),
    
    # API Endpoints
    path('api/analyze/', visual_diff_analyze_api, name='api-analyze'),
    path('api/task-status/<str:task_id>/', visual_diff_task_status_api, name='api-task-status'),
    path('api/reports/', visual_diff_report_list_api, name='api-report-list'),
    path('api/reports/<int:report_id>/', visual_diff_report_detail_api, name='api-report-detail'),
]
```

**Main URLs Integration** (`qm_app/urls.py`):
```python
from django.urls import path, include

urlpatterns = [
    # ... existing patterns ...
    
    # Visual Diff
    path('visual-diff/', include('qm_app.urls.visual_diff_urls', namespace='visual_diff')),
]
```

---

## User Experience Improvements

### Before (Confusing)
- ❌ Two cache toggles: "Use Database" and "Force Refresh"
- ❌ Unclear interaction between toggles
- ❌ No way to view previous analyses
- ❌ Each analysis is ephemeral
- ❌ No audit trail
- ❌ Threading-based background processing (lost on restart)

### After (Clear)
- ✅ Single cache toggle: "Use Cache" with clear description
- ✅ Clear semantics: checked = use cache, unchecked = fresh analysis
- ✅ Report history page with filtering and pagination
- ✅ Can view, compare, and re-run analyses
- ✅ Persistent reports with MinIO storage
- ✅ Celery-based background processing (survives restarts)
- ✅ Real-time progress tracking with granular updates

---

## Features Summary

### Cache Management
1. ✅ **Simplified Cache Control**: Single `cache_enabled` toggle
2. ✅ **Clear User Guidance**: Tooltip explains what the toggle does
3. ✅ **API Alignment**: Parameter name matches backend API

### Report History
4. ✅ **Report List View**: Table showing all historical analyses
5. ✅ **Filtering**: Search by Jenkins URL (partial match)
6. ✅ **Pagination**: Bootstrap pagination for large datasets
7. ✅ **Status Colors**: Visual indicators for failed/passed/review tests
8. ✅ **Re-analysis**: One-click re-run with pre-filled URL

### Viewing Reports
9. ✅ **Detailed Report View**: Load full report with all test analyses
10. ✅ **MinIO Integration**: Presigned URLs for image access
11. ✅ **Session Storage**: Transfer report data between pages

### Architecture
12. ✅ **ES6 Modules**: Modern JavaScript with proper imports
13. ✅ **No Global Variables**: Module scope only
14. ✅ **Shared Utilities**: Uses project's `/static/js/utils/`
15. ✅ **Error Handling**: Toast notifications and error modals
16. ✅ **CSRF Protection**: Token handling for Django integration
17. ✅ **Responsive Design**: Works on mobile and desktop
18. ✅ **XSS Prevention**: HTML escaping for user-generated content

---

## Implementation Checklist

### Phase 1: Update Existing Template
- [ ] Update `templates/visual_diff_ui/analysis.html`
  - [ ] Replace two cache toggles with single `cacheEnabled` toggle
  - [ ] Update form field names to match API

### Phase 2: Update Existing JavaScript & Config
- [ ] Update `static/visual_diff/js/config.js`
  - [ ] Fix `taskStatus` endpoint path
  - [ ] Add `reportList` endpoint
  - [ ] Add `reportDetail` endpoint
- [ ] Update `static/visual_diff/js/main.js`
  - [ ] Modify `getFormData()` to send `cache_enabled` instead of `use_db`/`force_refresh`
  - [ ] Verify polling integration still works

### Phase 3: Create Report History UI
- [ ] Create `templates/visual_diff_ui/reports.html`
- [ ] Create `static/visual_diff/css/reports.css`
- [ ] Create `static/visual_diff/js/reports.js`

### Phase 4: Update Configuration
- [ ] Update `webpack.config.js` with new entries
- [ ] Run `npm run build:prod` to generate bundles
- [ ] Update navigation in `templates/base.html`

### Phase 5: Create Backend Views (see REFACTORING_API.md)
- [ ] Create `qm_app/urls/visual_diff_urls.py`
- [ ] Create/update views in `qm_app/views/visual_diff_views.py`
- [ ] Update main `qm_app/urls.py`

### Phase 6: Testing
- [ ] Test cache toggle behavior
- [ ] Test report list loading and filtering
- [ ] Test pagination
- [ ] Test report viewing
- [ ] Test re-analysis flow
- [ ] Test responsive design on mobile
- [ ] Verify Webpack assets load correctly

---

## Migration Notes

### Backward Compatibility
- Old analysis submissions with `use_db`/`force_refresh` parameters will need migration
- Consider adding deprecation warnings in API for old parameters
- Frontend should gracefully handle missing report history (empty state)

### Data Migration
- Existing analyses (if any) need to be migrated to new report structure
- Consider creating a management command to backfill historical data

### Rollback Plan
- Keep old template as `.bak` file
- Keep old JavaScript parameters in API for transition period
- Use feature flags to enable/disable report history feature
