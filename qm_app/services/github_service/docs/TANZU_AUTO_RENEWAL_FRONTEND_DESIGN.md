# Tanzu Auto-Renewal Service - Frontend Design

> **Status**: ✅ COMPLETED
> 
> **Created**: December 24, 2025
> 
> **Author**: Quality Analyst Team
> 
> **Related**: [Overview Design](./TANZU_AUTO_RENEWAL_DESIGN.md) | [Backend Design](./TANZU_AUTO_RENEWAL_BACKEND_DESIGN.md)

---

## Table of Contents

1. [Overview](#overview)
2. [Page Structure](#page-structure)
3. [UI Components](#ui-components)
4. [File Structure](#file-structure)
5. [JavaScript Architecture](#javascript-architecture)
6. [API Integration](#api-integration)
7. [State Management](#state-management)
8. [User Feedback & Notifications](#user-feedback--notifications)
9. [Error Handling](#error-handling)
10. [Responsive Design](#responsive-design)
11. [Accessibility](#accessibility)
12. [Implementation Checklist](#implementation-checklist)

---

## Overview

### Purpose

The Tanzu Auto-Renewal frontend provides a user interface for:

1. **Registering environments** for auto-renewal
2. **Viewing registered environments** with status and expiry information
3. **Managing registrations** (deactivating/removing)
4. **Viewing renewal history** for audit purposes

### Design Principles

Following the `frontend-conventions.mdc` guidelines:

- **ES6 Modules**: All JavaScript uses modular architecture
- **Service/Component/Utility Pattern**: Separation of concerns
- **Toast Notifications**: Non-blocking user feedback (no `alert()`)
- **Webpack Cache Busting**: All assets loaded via `{% webpack_js %}` / `{% webpack_css %}`
- **External CSS**: No inline styles, use CSS custom properties

---

## Page Structure

### Navigation Integration

Add Tanzu Auto-Renewal as a sub-menu item under the **Automation** dropdown in `base.html`:

```html
<!-- Automation Dropdown -->
<li class="nav-item dropdown">
    <a class="nav-link dropdown-toggle" href="#" id="automationDropdown">
        <i class="fas fa-robot me-1"></i> Automation
    </a>
    <ul class="dropdown-menu" aria-labelledby="automationDropdown">
        <!-- Existing items -->
        <li>
            <a class="dropdown-item" href="{% url 'visual_diff:dashboard' %}">
                <i class="fas fa-chart-line me-2"></i> Visual Diff Analysis
            </a>
        </li>
        <!-- NEW: Tanzu Auto-Renewal -->
        <li>
            <a class="dropdown-item {% if 'tanzu_renewal' in request.resolver_match.url_name or current_section == 'tanzu_renewal' %}active{% endif %}" 
               href="{% url 'tanzu_renewal:dashboard' %}">
                <i class="fas fa-sync-alt me-2"></i> Tanzu Auto-Renewal
            </a>
        </li>
    </ul>
</li>
```

### Page Layout

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         Tanzu Auto-Renewal Dashboard                         │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌────────────────────────────────────────────────────────────────────────┐ │
│  │                      Registration Section                              │ │
│  │  ┌──────────────────────────────────────────────────────────────────┐ │ │
│  │  │  Environment IDs (comma-separated):                               │ │ │
│  │  │  ┌────────────────────────────────────────────────────────────┐  │ │ │
│  │  │  │ u6btx, ac4b2, xyz12                                        │  │ │ │
│  │  │  └────────────────────────────────────────────────────────────┘  │ │ │
│  │  │  [Register Environments]                                          │ │ │
│  │  └──────────────────────────────────────────────────────────────────┘ │ │
│  └────────────────────────────────────────────────────────────────────────┘ │
│                                                                              │
│  ┌────────────────────────────────────────────────────────────────────────┐ │
│  │                    Registered Environments Table                       │ │
│  │  ┌────────────────────────────────────────────────────────────────────┐│ │
│  │  │ [Search] [Status Filter ▼] [Refresh]                     [History]││ │
│  │  ├────────────────────────────────────────────────────────────────────┤│ │
│  │  │ Name       │ Owner    │ Team     │ Expires   │ Status │ Actions   ││ │
│  │  ├────────────┼──────────┼──────────┼───────────┼────────┼───────────┤│ │
│  │  │ mci-u6btx  │ John Doe │ BI-Int   │ 2026-02-21│ Active │ [Remove]  ││ │
│  │  │ mci-ac4b2  │ Jane S.  │ Platform │ 2026-01-15│ Pending│ [Remove]  ││ │
│  │  └────────────────────────────────────────────────────────────────────┘│ │
│  │  [< Prev] Page 1 of 3 [Next >]                                        │ │
│  └────────────────────────────────────────────────────────────────────────┘ │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## UI Components

### 1. Registration Form Component

**Purpose**: Allow users to register multiple environments at once.

```html
<!-- templates/tanzu_renewal/components/registration_form.html -->
<div class="card tanzu-registration-card" id="registrationCard">
    <div class="card-header">
        <h5 class="card-title mb-0">
            <i class="fas fa-plus-circle me-2"></i>Register Environments
        </h5>
    </div>
    <div class="card-body">
        <form id="registrationForm" class="tanzu-registration-form">
            <div class="mb-3">
                <label for="environmentIds" class="form-label">
                    Environment IDs <span class="text-muted">(comma-separated)</span>
                </label>
                <div class="input-group">
                    <span class="input-group-text">mci-</span>
                    <input type="text" 
                           class="form-control" 
                           id="environmentIds" 
                           name="environment_ids"
                           placeholder="u6btx, ac4b2, xyz12"
                           autocomplete="off"
                           required>
                    <span class="input-group-text">-dev</span>
                </div>
                <div class="form-text">
                    Enter environment short IDs. Example: <code>u6btx</code> becomes <code>mci-u6btx-dev</code>
                </div>
            </div>
            <div class="d-flex justify-content-end">
                <button type="submit" class="btn btn-primary" id="registerBtn">
                    <i class="fas fa-paper-plane me-1"></i>Register Environments
                </button>
            </div>
        </form>
    </div>
</div>
```

### 2. Registrations Table Component

**Purpose**: Display and manage registered environments.

```html
<!-- templates/tanzu_renewal/components/registrations_table.html -->
<div class="card tanzu-registrations-card" id="registrationsCard">
    <div class="card-header d-flex justify-content-between align-items-center">
        <h5 class="card-title mb-0">
            <i class="fas fa-list me-2"></i>Registered Environments
            <span id="registrationCount" class="badge bg-secondary ms-2">0</span>
        </h5>
        <div class="btn-group">
            <button type="button" class="btn btn-outline-secondary btn-sm" id="refreshBtn">
                <i class="fas fa-sync-alt me-1"></i>Refresh
            </button>
            <button type="button" class="btn btn-outline-info btn-sm" id="historyBtn">
                <i class="fas fa-history me-1"></i>History
            </button>
        </div>
    </div>
    <div class="card-body">
        <!-- Filters -->
        <div class="row mb-3">
            <div class="col-md-6">
                <div class="input-group">
                    <span class="input-group-text"><i class="fas fa-search"></i></span>
                    <input type="text" 
                           class="form-control" 
                           id="searchInput" 
                           placeholder="Search environments...">
                </div>
            </div>
            <div class="col-md-3">
                <select class="form-select" id="statusFilter">
                    <option value="">All Statuses</option>
                    <option value="active">Active</option>
                    <option value="pending_renewal">Pending Renewal</option>
                    <option value="renewal_failed">Renewal Failed</option>
                    <option value="inactive">Inactive</option>
                </select>
            </div>
        </div>
        
        <!-- Table -->
        <div class="table-responsive">
            <table class="table table-hover tanzu-table" id="registrationsTable">
                <thead>
                    <tr>
                        <th scope="col" data-sort="environment_name">Environment</th>
                        <th scope="col" data-sort="owner_name">Owner</th>
                        <th scope="col" data-sort="owner_team">Team</th>
                        <th scope="col" data-sort="current_expiry">Expires</th>
                        <th scope="col">Days Left</th>
                        <th scope="col" data-sort="status">Status</th>
                        <th scope="col" data-sort="last_renewed_at">Last Renewed</th>
                        <th scope="col" class="text-center">Actions</th>
                    </tr>
                </thead>
                <tbody id="registrationsTableBody">
                    <!-- Populated via JavaScript -->
                </tbody>
            </table>
        </div>
        
        <!-- Empty State -->
        <div id="emptyState" class="text-center py-5 d-none">
            <i class="fas fa-inbox fa-3x text-muted mb-3"></i>
            <p class="text-muted">No environments registered yet.</p>
            <p class="text-muted">Use the form above to register environments for auto-renewal.</p>
        </div>
        
        <!-- Loading State -->
        <div id="loadingState" class="text-center py-5 d-none">
            <div class="spinner-border text-primary" role="status">
                <span class="visually-hidden">Loading...</span>
            </div>
            <p class="text-muted mt-2">Loading registrations...</p>
        </div>
        
        <!-- Pagination -->
        <nav id="pagination" class="d-none" aria-label="Registration pagination">
            <ul class="pagination justify-content-center mb-0">
                <li class="page-item" id="prevPage">
                    <a class="page-link" href="#" aria-label="Previous">
                        <span aria-hidden="true">&laquo;</span>
                    </a>
                </li>
                <li class="page-item active" id="currentPage">
                    <span class="page-link">1</span>
                </li>
                <li class="page-item" id="nextPage">
                    <a class="page-link" href="#" aria-label="Next">
                        <span aria-hidden="true">&raquo;</span>
                    </a>
                </li>
            </ul>
        </nav>
    </div>
</div>
```

### 3. Renewal History Modal

**Purpose**: Display renewal history for audit purposes.

```html
<!-- templates/tanzu_renewal/components/history_modal.html -->
<div class="modal fade" id="historyModal" tabindex="-1" aria-labelledby="historyModalLabel" aria-hidden="true">
    <div class="modal-dialog modal-xl modal-dialog-scrollable">
        <div class="modal-content">
            <div class="modal-header">
                <h5 class="modal-title" id="historyModalLabel">
                    <i class="fas fa-history me-2"></i>Renewal History
                </h5>
                <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Close"></button>
            </div>
            <div class="modal-body">
                <div class="table-responsive">
                    <table class="table table-sm" id="historyTable">
                        <thead>
                            <tr>
                                <th>Environment</th>
                                <th>Status</th>
                                <th>Previous Expiry</th>
                                <th>New Expiry</th>
                                <th>PR</th>
                                <th>Triggered By</th>
                                <th>Date</th>
                            </tr>
                        </thead>
                        <tbody id="historyTableBody">
                            <!-- Populated via JavaScript -->
                        </tbody>
                    </table>
                </div>
                <div id="historyLoading" class="text-center py-4 d-none">
                    <div class="spinner-border spinner-border-sm text-primary" role="status"></div>
                    <span class="ms-2">Loading history...</span>
                </div>
            </div>
            <div class="modal-footer">
                <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Close</button>
            </div>
        </div>
    </div>
</div>
```

### 4. Status Badge Component

**Purpose**: Display registration status with appropriate styling.

```html
<!-- Rendered via JavaScript -->
<!-- Status badges with semantic colors -->
<span class="badge bg-success">Active</span>
<span class="badge bg-warning text-dark">Pending Renewal</span>
<span class="badge bg-danger">Renewal Failed</span>
<span class="badge bg-secondary">Inactive</span>
```

---

## File Structure

Following the modular structure from `frontend-conventions.mdc`:

```
static/tanzu_renewal/
├── css/
│   └── tanzu-renewal.css              # Feature-specific styles
├── js/
│   ├── config.js                      # Configuration constants
│   ├── services/
│   │   └── tanzu-api.js              # API communication (100-150 lines)
│   ├── components/
│   │   ├── registration-form.js       # Form handling (100-150 lines)
│   │   ├── registrations-table.js     # Table rendering & management (150-250 lines)
│   │   └── history-modal.js           # History modal component (80-120 lines)
│   ├── utils/
│   │   └── formatters.js              # Date, status formatters (50-80 lines)
│   └── main.js                        # Entry point & initialization (50-100 lines)
└── templates/
    └── tanzu_renewal/
        ├── dashboard.html             # Main page template
        └── components/
            ├── registration_form.html
            ├── registrations_table.html
            └── history_modal.html
```

**File Size Limits** (per conventions):
- Components: 100-250 lines max
- Services: 100-150 lines max
- Utilities: 150-200 lines max

---

## JavaScript Architecture

### 1. Configuration (`config.js`)

```javascript
/**
 * Tanzu Auto-Renewal Configuration
 * Centralizes all constants and API endpoints
 */
export const CONFIG = {
    api: {
        baseUrl: '/api/tanzu-renewal',
        endpoints: {
            registrations: '/registrations',
            whitelist: '/whitelist',
            history: '/history',
            trigger: '/trigger'
        }
    },
    pagination: {
        defaultPageSize: 20,
        pageSizeOptions: [10, 20, 50, 100]
    },
    polling: {
        enabled: false,  // No auto-refresh by default
        interval: 30000  // 30 seconds if enabled
    },
    status: {
        ACTIVE: 'active',
        INACTIVE: 'inactive',
        PENDING_RENEWAL: 'pending_renewal',
        RENEWAL_FAILED: 'renewal_failed'
    },
    renewalStatus: {
        PENDING: 'pending',
        PR_CREATED: 'pr_created',
        PR_MERGED: 'pr_merged',
        PR_CLOSED: 'pr_closed',
        FAILED: 'failed'
    }
};
```

### 2. API Service (`services/tanzu-api.js`)

```javascript
/**
 * Tanzu Auto-Renewal API Service
 * Handles all API communication with the backend
 */
import { apiClient } from '/static/js/utils/api-client.js';
import { CONFIG } from '../config.js';

export class TanzuApi {
    constructor() {
        this.baseUrl = CONFIG.api.baseUrl;
    }

    /**
     * Fetch all registrations
     * @returns {Promise<Object>} Registration list response
     */
    async getRegistrations() {
        const url = `${this.baseUrl}${CONFIG.api.endpoints.registrations}`;
        return apiClient.get(url);
    }

    /**
     * Get single registration details
     * @param {string} id - Registration UUID
     * @returns {Promise<Object>} Registration details
     */
    async getRegistration(id) {
        const url = `${this.baseUrl}${CONFIG.api.endpoints.registrations}/${id}`;
        return apiClient.get(url);
    }

    /**
     * Register environments for auto-renewal
     * @param {string[]} environmentIds - Array of environment short IDs
     * @returns {Promise<Object>} Registration result
     */
    async registerEnvironments(environmentIds) {
        const url = `${this.baseUrl}${CONFIG.api.endpoints.registrations}`;
        return apiClient.post(url, { environment_ids: environmentIds });
    }

    /**
     * Deactivate a registration
     * @param {string} id - Registration UUID
     * @returns {Promise<Object>} Deactivation result
     */
    async deactivateRegistration(id) {
        const url = `${this.baseUrl}${CONFIG.api.endpoints.registrations}/${id}`;
        return apiClient.delete(url);
    }

    /**
     * Fetch whitelist environments from GitHub
     * @returns {Promise<Object>} Whitelist environments
     */
    async getWhitelistEnvironments() {
        const url = `${this.baseUrl}${CONFIG.api.endpoints.whitelist}`;
        return apiClient.get(url);
    }

    /**
     * Fetch renewal history
     * @param {number} limit - Maximum number of records
     * @returns {Promise<Object>} Renewal history
     */
    async getHistory(limit = 50) {
        const url = `${this.baseUrl}${CONFIG.api.endpoints.history}?limit=${limit}`;
        return apiClient.get(url);
    }
}

// Export singleton instance
export const tanzuApi = new TanzuApi();
```

### 3. Registration Form Component (`components/registration-form.js`)

```javascript
/**
 * Registration Form Component
 * Handles environment registration form submission
 */
import { tanzuApi } from '../services/tanzu-api.js';
import { showToast } from '/static/js/utils/toast.js';

export class RegistrationForm {
    constructor(formId, onSuccess) {
        this.form = document.getElementById(formId);
        this.submitBtn = document.getElementById('registerBtn');
        this.inputField = document.getElementById('environmentIds');
        this.onSuccess = onSuccess;
        
        this._bindEvents();
    }

    _bindEvents() {
        this.form.addEventListener('submit', (e) => this._handleSubmit(e));
    }

    async _handleSubmit(event) {
        event.preventDefault();
        
        const rawInput = this.inputField.value.trim();
        if (!rawInput) {
            showToast('Please enter at least one environment ID', 'warning');
            return;
        }

        // Parse and validate input
        const environmentIds = this._parseInput(rawInput);
        if (environmentIds.length === 0) {
            showToast('Please enter valid environment IDs', 'warning');
            return;
        }

        this._setLoading(true);

        try {
            const result = await tanzuApi.registerEnvironments(environmentIds);
            this._handleResult(result);
        } catch (error) {
            showToast(`Registration failed: ${error.message}`, 'error');
        } finally {
            this._setLoading(false);
        }
    }

    _parseInput(input) {
        return input
            .split(/[,\s]+/)
            .map(id => id.trim().toLowerCase())
            .filter(id => id.length >= 3 && id.length <= 20);
    }

    _handleResult(result) {
        const { successful, failed } = result;
        
        if (successful.length > 0) {
            showToast(
                `Successfully registered ${successful.length} environment(s)`,
                'success'
            );
            this.inputField.value = '';
            if (this.onSuccess) this.onSuccess();
        }

        if (failed.length > 0) {
            const failedNames = failed.map(f => f.environment_id).join(', ');
            showToast(
                `Failed to register: ${failedNames}`,
                'warning',
                5000
            );
        }
    }

    _setLoading(loading) {
        this.submitBtn.disabled = loading;
        this.submitBtn.innerHTML = loading
            ? '<span class="spinner-border spinner-border-sm me-1"></span>Registering...'
            : '<i class="fas fa-paper-plane me-1"></i>Register Environments';
    }
}
```

### 4. Registrations Table Component (`components/registrations-table.js`)

```javascript
/**
 * Registrations Table Component
 * Handles table rendering, filtering, sorting, and actions
 */
import { tanzuApi } from '../services/tanzu-api.js';
import { showToast } from '/static/js/utils/toast.js';
import { formatDate, formatRelativeDate, getStatusBadgeHtml } from '../utils/formatters.js';
import { CONFIG } from '../config.js';

export class RegistrationsTable {
    constructor(tableBodyId, options = {}) {
        this.tableBody = document.getElementById(tableBodyId);
        this.searchInput = document.getElementById('searchInput');
        this.statusFilter = document.getElementById('statusFilter');
        this.refreshBtn = document.getElementById('refreshBtn');
        this.countBadge = document.getElementById('registrationCount');
        this.loadingState = document.getElementById('loadingState');
        this.emptyState = document.getElementById('emptyState');
        
        this.registrations = [];
        this.filteredRegistrations = [];
        this.sortField = 'environment_name';
        this.sortDirection = 'asc';
        
        this._bindEvents();
    }

    _bindEvents() {
        this.searchInput?.addEventListener('input', 
            this._debounce(() => this._applyFilters(), 300)
        );
        this.statusFilter?.addEventListener('change', () => this._applyFilters());
        this.refreshBtn?.addEventListener('click', () => this.loadRegistrations());
        
        // Event delegation for action buttons
        this.tableBody?.addEventListener('click', (e) => this._handleAction(e));
    }

    async loadRegistrations() {
        this._showLoading(true);
        
        try {
            const response = await tanzuApi.getRegistrations();
            this.registrations = response.registrations || [];
            this._applyFilters();
            this._updateCount();
        } catch (error) {
            showToast(`Failed to load registrations: ${error.message}`, 'error');
            this._showEmpty();
        } finally {
            this._showLoading(false);
        }
    }

    _applyFilters() {
        const searchTerm = this.searchInput?.value.toLowerCase() || '';
        const statusValue = this.statusFilter?.value || '';
        
        this.filteredRegistrations = this.registrations.filter(reg => {
            const matchesSearch = !searchTerm || 
                reg.environment_name.toLowerCase().includes(searchTerm) ||
                reg.owner_name.toLowerCase().includes(searchTerm) ||
                reg.owner_team.toLowerCase().includes(searchTerm);
            
            const matchesStatus = !statusValue || reg.status === statusValue;
            
            return matchesSearch && matchesStatus;
        });
        
        this._sortRegistrations();
        this._render();
    }

    _sortRegistrations() {
        this.filteredRegistrations.sort((a, b) => {
            let aVal = a[this.sortField] || '';
            let bVal = b[this.sortField] || '';
            
            if (typeof aVal === 'string') {
                aVal = aVal.toLowerCase();
                bVal = bVal.toLowerCase();
            }
            
            const comparison = aVal < bVal ? -1 : aVal > bVal ? 1 : 0;
            return this.sortDirection === 'asc' ? comparison : -comparison;
        });
    }

    _render() {
        if (this.filteredRegistrations.length === 0) {
            this._showEmpty();
            return;
        }
        
        this.emptyState?.classList.add('d-none');
        this.tableBody.innerHTML = this.filteredRegistrations.map(reg => 
            this._renderRow(reg)
        ).join('');
    }

    _renderRow(registration) {
        const daysLeft = registration.days_until_expiry;
        const daysClass = daysLeft <= 7 ? 'text-danger fw-bold' : 
                         daysLeft <= 14 ? 'text-warning' : '';
        
        return `
            <tr data-id="${registration.id}">
                <td>
                    <strong>${this._escapeHtml(registration.environment_name)}</strong>
                    <br><small class="text-muted">${registration.environment_id}</small>
                </td>
                <td>
                    ${this._escapeHtml(registration.owner_name)}
                    <br><small class="text-muted">${registration.owner_email}</small>
                </td>
                <td>${this._escapeHtml(registration.owner_team)}</td>
                <td>${formatDate(registration.current_expiry)}</td>
                <td class="${daysClass}">${daysLeft} days</td>
                <td>${getStatusBadgeHtml(registration.status)}</td>
                <td>
                    ${registration.last_renewed_at 
                        ? formatRelativeDate(registration.last_renewed_at)
                        : '<span class="text-muted">Never</span>'}
                </td>
                <td class="text-center">
                    ${registration.last_pr_url 
                        ? `<a href="${registration.last_pr_url}" target="_blank" 
                              class="btn btn-sm btn-outline-primary me-1" title="View PR">
                              <i class="fab fa-github"></i>
                           </a>` 
                        : ''}
                    <button type="button" 
                            class="btn btn-sm btn-outline-danger action-remove"
                            data-id="${registration.id}"
                            title="Remove from auto-renewal">
                        <i class="fas fa-times"></i>
                    </button>
                </td>
            </tr>
        `;
    }

    async _handleAction(event) {
        const removeBtn = event.target.closest('.action-remove');
        if (!removeBtn) return;
        
        const id = removeBtn.dataset.id;
        const row = removeBtn.closest('tr');
        const envName = row.querySelector('strong')?.textContent || 'this environment';
        
        // Use confirm() only for destructive actions (per conventions)
        if (!confirm(`Are you sure you want to remove ${envName} from auto-renewal?`)) {
            return;
        }
        
        try {
            await tanzuApi.deactivateRegistration(id);
            showToast(`${envName} removed from auto-renewal`, 'success');
            this.loadRegistrations();
        } catch (error) {
            showToast(`Failed to remove: ${error.message}`, 'error');
        }
    }

    _showLoading(show) {
        this.loadingState?.classList.toggle('d-none', !show);
        if (show) {
            this.tableBody.innerHTML = '';
            this.emptyState?.classList.add('d-none');
        }
    }

    _showEmpty() {
        this.tableBody.innerHTML = '';
        this.emptyState?.classList.remove('d-none');
    }

    _updateCount() {
        if (this.countBadge) {
            this.countBadge.textContent = this.registrations.length;
        }
    }

    _escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    _debounce(func, wait) {
        let timeout;
        return (...args) => {
            clearTimeout(timeout);
            timeout = setTimeout(() => func.apply(this, args), wait);
        };
    }
}
```

### 5. History Modal Component (`components/history-modal.js`)

```javascript
/**
 * History Modal Component
 * Displays renewal history in a modal dialog
 */
import { tanzuApi } from '../services/tanzu-api.js';
import { showToast } from '/static/js/utils/toast.js';
import { formatDate, formatDateTime, getRenewalStatusBadgeHtml } from '../utils/formatters.js';

export class HistoryModal {
    constructor(modalId) {
        this.modal = document.getElementById(modalId);
        this.tableBody = document.getElementById('historyTableBody');
        this.loading = document.getElementById('historyLoading');
        this.historyBtn = document.getElementById('historyBtn');
        
        this.bsModal = null;
        this._bindEvents();
    }

    _bindEvents() {
        this.historyBtn?.addEventListener('click', () => this.show());
        
        // Initialize Bootstrap modal
        if (this.modal) {
            this.bsModal = new bootstrap.Modal(this.modal);
        }
    }

    async show() {
        this.bsModal?.show();
        await this._loadHistory();
    }

    async _loadHistory() {
        this._showLoading(true);
        
        try {
            const response = await tanzuApi.getHistory(100);
            this._render(response.history || []);
        } catch (error) {
            showToast(`Failed to load history: ${error.message}`, 'error');
            this.tableBody.innerHTML = `
                <tr>
                    <td colspan="7" class="text-center text-danger">
                        Failed to load history. Please try again.
                    </td>
                </tr>
            `;
        } finally {
            this._showLoading(false);
        }
    }

    _render(history) {
        if (history.length === 0) {
            this.tableBody.innerHTML = `
                <tr>
                    <td colspan="7" class="text-center text-muted">
                        No renewal history found.
                    </td>
                </tr>
            `;
            return;
        }
        
        this.tableBody.innerHTML = history.map(record => `
            <tr>
                <td>${this._escapeHtml(record.environment_name)}</td>
                <td>${getRenewalStatusBadgeHtml(record.status)}</td>
                <td>${formatDate(record.previous_expiry)}</td>
                <td>${record.new_expiry ? formatDate(record.new_expiry) : '-'}</td>
                <td>
                    ${record.pr_url 
                        ? `<a href="${record.pr_url}" target="_blank">
                             #${record.pr_number}
                           </a>` 
                        : '-'}
                </td>
                <td><span class="badge bg-light text-dark">${record.triggered_by}</span></td>
                <td>${formatDateTime(record.created_at)}</td>
            </tr>
        `).join('');
    }

    _showLoading(show) {
        this.loading?.classList.toggle('d-none', !show);
        if (show) {
            this.tableBody.innerHTML = '';
        }
    }

    _escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}
```

### 6. Utilities (`utils/formatters.js`)

```javascript
/**
 * Utility functions for formatting data
 */
import { CONFIG } from '../config.js';

/**
 * Format date string to locale format
 * @param {string} dateStr - ISO date string
 * @returns {string} Formatted date
 */
export function formatDate(dateStr) {
    if (!dateStr) return '-';
    const date = new Date(dateStr);
    return date.toLocaleDateString('en-US', {
        year: 'numeric',
        month: 'short',
        day: 'numeric'
    });
}

/**
 * Format datetime string to locale format with time
 * @param {string} dateTimeStr - ISO datetime string
 * @returns {string} Formatted datetime
 */
export function formatDateTime(dateTimeStr) {
    if (!dateTimeStr) return '-';
    const date = new Date(dateTimeStr);
    return date.toLocaleString('en-US', {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
    });
}

/**
 * Format datetime to relative time (e.g., "2 days ago")
 * @param {string} dateTimeStr - ISO datetime string
 * @returns {string} Relative time string
 */
export function formatRelativeDate(dateTimeStr) {
    if (!dateTimeStr) return '-';
    
    const date = new Date(dateTimeStr);
    const now = new Date();
    const diffMs = now - date;
    const diffDays = Math.floor(diffMs / (1000 * 60 * 60 * 24));
    
    if (diffDays === 0) return 'Today';
    if (diffDays === 1) return 'Yesterday';
    if (diffDays < 7) return `${diffDays} days ago`;
    if (diffDays < 30) return `${Math.floor(diffDays / 7)} weeks ago`;
    return formatDate(dateTimeStr);
}

/**
 * Get HTML for registration status badge
 * @param {string} status - Registration status
 * @returns {string} Badge HTML
 */
export function getStatusBadgeHtml(status) {
    const badges = {
        [CONFIG.status.ACTIVE]: '<span class="badge bg-success">Active</span>',
        [CONFIG.status.INACTIVE]: '<span class="badge bg-secondary">Inactive</span>',
        [CONFIG.status.PENDING_RENEWAL]: '<span class="badge bg-warning text-dark">Pending Renewal</span>',
        [CONFIG.status.RENEWAL_FAILED]: '<span class="badge bg-danger">Renewal Failed</span>'
    };
    return badges[status] || `<span class="badge bg-light text-dark">${status}</span>`;
}

/**
 * Get HTML for renewal status badge
 * @param {string} status - Renewal status
 * @returns {string} Badge HTML
 */
export function getRenewalStatusBadgeHtml(status) {
    const badges = {
        [CONFIG.renewalStatus.PENDING]: '<span class="badge bg-info">Pending</span>',
        [CONFIG.renewalStatus.PR_CREATED]: '<span class="badge bg-primary">PR Created</span>',
        [CONFIG.renewalStatus.PR_MERGED]: '<span class="badge bg-success">Merged</span>',
        [CONFIG.renewalStatus.PR_CLOSED]: '<span class="badge bg-secondary">Closed</span>',
        [CONFIG.renewalStatus.FAILED]: '<span class="badge bg-danger">Failed</span>'
    };
    return badges[status] || `<span class="badge bg-light text-dark">${status}</span>`;
}
```

### 7. Main Entry Point (`main.js`)

```javascript
/**
 * Tanzu Auto-Renewal Main Entry Point
 * Initializes all components when DOM is ready
 */
import { RegistrationForm } from './components/registration-form.js';
import { RegistrationsTable } from './components/registrations-table.js';
import { HistoryModal } from './components/history-modal.js';

class TanzuRenewalApp {
    constructor() {
        this.registrationForm = null;
        this.registrationsTable = null;
        this.historyModal = null;
    }

    init() {
        // Initialize components
        this.registrationsTable = new RegistrationsTable('registrationsTableBody');
        
        this.registrationForm = new RegistrationForm('registrationForm', () => {
            // Refresh table after successful registration
            this.registrationsTable.loadRegistrations();
        });
        
        this.historyModal = new HistoryModal('historyModal');
        
        // Initial data load
        this.registrationsTable.loadRegistrations();
        
        console.log('Tanzu Auto-Renewal initialized');
    }
}

// Initialize when DOM is ready
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
        const app = new TanzuRenewalApp();
        app.init();
    });
} else {
    // DOM already ready
    const app = new TanzuRenewalApp();
    app.init();
}
```

---

## API Integration

### API Endpoints Consumed

| Endpoint | Method | Component | Purpose |
|----------|--------|-----------|---------|
| `/api/tanzu-renewal/registrations` | GET | `RegistrationsTable` | Fetch all registrations |
| `/api/tanzu-renewal/registrations` | POST | `RegistrationForm` | Register new environments |
| `/api/tanzu-renewal/registrations/<id>` | DELETE | `RegistrationsTable` | Deactivate registration |
| `/api/tanzu-renewal/history` | GET | `HistoryModal` | Fetch renewal history |

### Error Response Handling

```javascript
// API client should handle these error formats:
{
    "error": "Error message here",
    "detail": "Detailed description",
    "code": "ERROR_CODE"
}

// In components:
try {
    const result = await tanzuApi.someMethod();
    // Handle success
} catch (error) {
    // error.message contains user-friendly message
    showToast(`Operation failed: ${error.message}`, 'error');
}
```

---

## State Management

### Component-Level State

Each component manages its own state:

```javascript
// RegistrationsTable state
class RegistrationsTable {
    constructor() {
        this.registrations = [];         // All loaded registrations
        this.filteredRegistrations = []; // After applying filters
        this.sortField = 'environment_name';
        this.sortDirection = 'asc';
    }
}
```

### Cross-Component Communication

Use callback functions for component communication:

```javascript
// In main.js
this.registrationForm = new RegistrationForm('registrationForm', () => {
    // Callback triggered when registration succeeds
    this.registrationsTable.loadRegistrations();
});
```

---

## User Feedback & Notifications

### Toast Notifications (**MANDATORY**)

Per `frontend-conventions.mdc`, use toast notifications instead of `alert()`:

```javascript
// Import from shared utilities
import { showToast } from '/static/js/utils/toast.js';

// Success
showToast('Environment registered successfully!', 'success');

// Error
showToast('Failed to register: Network error', 'error');

// Warning
showToast('Some environments were not found', 'warning');

// Info
showToast('Loading data...', 'info', 2000);
```

### Loading States

Show loading indicators during async operations:

```javascript
// Button loading state
btn.innerHTML = '<span class="spinner-border spinner-border-sm me-1"></span>Loading...';
btn.disabled = true;

// Table loading state
loadingState.classList.remove('d-none');
tableBody.innerHTML = '';
```

### Confirmation Dialogs

Use `confirm()` **ONLY** for destructive actions:

```javascript
// ✅ CORRECT - Confirm before removing
if (!confirm('Are you sure you want to remove this environment from auto-renewal?')) {
    return;
}

// ❌ PROHIBITED - Don't use for non-destructive actions
if (!confirm('Register these environments?')) { return; }
```

---

## Error Handling

### Error Types

```javascript
// Network errors
try {
    await tanzuApi.getRegistrations();
} catch (error) {
    if (error.name === 'NetworkError') {
        showToast('Network error. Please check your connection.', 'error');
    } else {
        showToast(`Error: ${error.message}`, 'error');
    }
}

// Validation errors
const ids = parseInput(input);
if (ids.length === 0) {
    showToast('Please enter valid environment IDs', 'warning');
    return;
}

// API errors
if (response.failed && response.failed.length > 0) {
    const reasons = response.failed.map(f => `${f.environment_id}: ${f.reason}`);
    showToast(`Some registrations failed:\n${reasons.join('\n')}`, 'warning', 5000);
}
```

### Graceful Degradation

```javascript
// Show fallback UI if data fails to load
_render() {
    if (this.registrations.length === 0) {
        this._showEmpty();
        return;
    }
    // Normal rendering
}
```

---

## Responsive Design

### Breakpoints

```css
/* Mobile-first approach */
.tanzu-registration-card {
    margin-bottom: 1rem;
}

@media (min-width: 768px) {
    .tanzu-registration-card {
        margin-bottom: 1.5rem;
    }
}

/* Table responsiveness */
.table-responsive {
    overflow-x: auto;
    -webkit-overflow-scrolling: touch;
}

/* Mobile: Stack filter controls */
@media (max-width: 767px) {
    .tanzu-filters .col-md-6,
    .tanzu-filters .col-md-3 {
        margin-bottom: 0.5rem;
    }
}
```

### Touch-Friendly Elements

```css
/* Larger touch targets on mobile */
@media (max-width: 767px) {
    .action-remove {
        padding: 0.5rem 0.75rem;
    }
    
    .btn-sm {
        min-height: 44px;
        min-width: 44px;
    }
}
```

---

## Accessibility

### ARIA Labels

```html
<!-- Form inputs -->
<input type="text" 
       id="environmentIds" 
       aria-describedby="environmentIdsHelp"
       aria-required="true">
<div id="environmentIdsHelp" class="form-text">Enter comma-separated IDs</div>

<!-- Table -->
<table aria-label="Registered environments for auto-renewal">
    <thead>
        <tr>
            <th scope="col">Environment</th>
            ...
        </tr>
    </thead>
</table>

<!-- Pagination -->
<nav aria-label="Registration pagination">
    <ul class="pagination">
        <li class="page-item">
            <a class="page-link" href="#" aria-label="Previous">
                <span aria-hidden="true">&laquo;</span>
            </a>
        </li>
    </ul>
</nav>
```

### Keyboard Navigation

```javascript
// Enable keyboard activation for action buttons
this.tableBody.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' || e.key === ' ') {
        const target = e.target;
        if (target.classList.contains('action-remove')) {
            e.preventDefault();
            target.click();
        }
    }
});
```

### Focus Management

```javascript
// Return focus after modal closes
historyModal.addEventListener('hidden.bs.modal', () => {
    document.getElementById('historyBtn')?.focus();
});
```

---

## CSS Styling

### Feature-Specific Styles (`css/tanzu-renewal.css`)

```css
/**
 * Tanzu Auto-Renewal Styles
 * Feature-specific styles following BEM naming convention
 */

/* ==========================================================================
   Variables (extends global variables)
   ========================================================================== */
:root {
    --tanzu-header-bg: linear-gradient(135deg, var(--primary-color), var(--secondary-color));
    --tanzu-card-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
}

/* ==========================================================================
   Registration Card
   ========================================================================== */
.tanzu-registration-card {
    border: none;
    border-radius: 0.5rem;
    box-shadow: var(--tanzu-card-shadow);
    margin-bottom: 1.5rem;
}

.tanzu-registration-card .card-header {
    background: var(--tanzu-header-bg);
    color: white;
    border-radius: 0.5rem 0.5rem 0 0;
}

.tanzu-registration-form .input-group-text {
    background-color: var(--bs-gray-200);
    font-family: monospace;
    font-size: 0.9em;
}

/* ==========================================================================
   Registrations Table
   ========================================================================== */
.tanzu-registrations-card {
    border: none;
    border-radius: 0.5rem;
    box-shadow: var(--tanzu-card-shadow);
}

.tanzu-table {
    margin-bottom: 0;
}

.tanzu-table th {
    background-color: var(--bs-gray-100);
    font-weight: 600;
    border-bottom-width: 2px;
    white-space: nowrap;
}

.tanzu-table th[data-sort] {
    cursor: pointer;
    user-select: none;
}

.tanzu-table th[data-sort]:hover {
    background-color: var(--bs-gray-200);
}

.tanzu-table td {
    vertical-align: middle;
}

/* Status badges */
.tanzu-table .badge {
    font-weight: 500;
    padding: 0.35em 0.65em;
}

/* Days left warning colors */
.tanzu-table .text-danger.fw-bold {
    animation: pulse 2s infinite;
}

@keyframes pulse {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.7; }
}

/* ==========================================================================
   Action Buttons
   ========================================================================== */
.action-remove {
    transition: all 0.2s ease;
}

.action-remove:hover {
    transform: scale(1.1);
}

/* ==========================================================================
   Empty & Loading States
   ========================================================================== */
#emptyState,
#loadingState {
    background-color: var(--bs-gray-50);
    border-radius: 0.5rem;
}

#emptyState i,
#loadingState i {
    opacity: 0.5;
}

/* ==========================================================================
   History Modal
   ========================================================================== */
#historyModal .table {
    font-size: 0.9rem;
}

#historyModal .badge {
    font-size: 0.75rem;
}

/* ==========================================================================
   Responsive Adjustments
   ========================================================================== */
@media (max-width: 767px) {
    .tanzu-table {
        font-size: 0.85rem;
    }
    
    .tanzu-table .badge {
        font-size: 0.7rem;
    }
    
    /* Hide less important columns on mobile */
    .tanzu-table th:nth-child(3),
    .tanzu-table td:nth-child(3),
    .tanzu-table th:nth-child(7),
    .tanzu-table td:nth-child(7) {
        display: none;
    }
}
```

---

## Template Integration

### Main Dashboard Template (`templates/tanzu_renewal/dashboard.html`)

```html
{% extends 'base.html' %}
{% load static webpack_assets %}

{% block title %}Tanzu Auto-Renewal | Strategy{% endblock %}

{% block extra_css %}
{% webpack_css 'tanzu_renewal/css/tanzu-renewal' %}
{% endblock %}

{% block content %}
<div class="container-fluid py-4">
    <!-- Page Header -->
    <div class="d-flex justify-content-between align-items-center mb-4">
        <h1 class="h3 mb-0">
            <i class="fas fa-sync-alt me-2 text-primary"></i>
            Tanzu Auto-Renewal
        </h1>
    </div>
    
    <!-- Registration Form -->
    {% include 'tanzu_renewal/components/registration_form.html' %}
    
    <!-- Registrations Table -->
    {% include 'tanzu_renewal/components/registrations_table.html' %}
    
    <!-- History Modal -->
    {% include 'tanzu_renewal/components/history_modal.html' %}
</div>
{% endblock %}

{% block extra_js %}
<!-- Load runtime and common chunks first (no defer) -->
{% webpack_js 'runtime' False %}
{% webpack_js 'common' False %}

<!-- Shared utilities -->
{% webpack_js 'utils/api-client' False %}
{% webpack_js 'utils/toast' False %}

<!-- Feature-specific bundle -->
{% webpack_js 'tanzu_renewal/main' %}
{% endblock %}
```

---

## Webpack Configuration

Add the Tanzu Renewal entry point to `webpack.config.js`:

```javascript
module.exports = {
    entry: {
        // ... existing entries ...
        'tanzu_renewal/main': './static/tanzu_renewal/js/main.js',
        'tanzu_renewal/css/tanzu-renewal': './static/tanzu_renewal/css/tanzu-renewal.css'
    },
    // ... rest of config ...
};
```

---

## Implementation Checklist

### Phase 1: Foundation
- [ ] Create directory structure (`static/tanzu_renewal/`)
- [ ] Create `config.js` with constants
- [ ] Create `tanzu-api.js` service
- [ ] Create `formatters.js` utilities

### Phase 2: Components
- [ ] Implement `RegistrationForm` component
- [ ] Implement `RegistrationsTable` component
- [ ] Implement `HistoryModal` component
- [ ] Create `main.js` entry point

### Phase 3: Templates
- [ ] Create `dashboard.html` main template
- [ ] Create component templates:
  - [ ] `registration_form.html`
  - [ ] `registrations_table.html`
  - [ ] `history_modal.html`

### Phase 4: Styling
- [ ] Create `tanzu-renewal.css`
- [ ] Responsive styles for mobile
- [ ] Loading/empty states styling

### Phase 5: Integration
- [ ] Add Webpack entry point
- [ ] Update navigation in `base.html`
- [ ] Add URL route for dashboard view
- [ ] Test API integration

### Phase 6: Testing & Polish
- [ ] Test all CRUD operations
- [ ] Test error handling
- [ ] Test responsive design
- [ ] Test keyboard navigation
- [ ] Performance optimization

---

## Appendix

### A. URL Configuration

Add to `qm_app/urls/tanzu_renewal_urls.py`:

```python
from django.urls import path
from qm_app.views.tanzu_renewal_views import TanzuRenewalDashboardView

urlpatterns += [
    path(
        'tanzu-renewal/',
        TanzuRenewalDashboardView.as_view(),
        name='dashboard'
    ),
]
```

### B. Dashboard View

Add to `qm_app/views/tanzu_renewal_views.py`:

```python
from django.views.generic import TemplateView

class TanzuRenewalDashboardView(TemplateView):
    """Dashboard view for Tanzu Auto-Renewal management."""
    template_name = 'tanzu_renewal/dashboard.html'
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['current_section'] = 'tanzu_renewal'
        return context
```

### C. Revision History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2025-12-24 | QA Team | Initial frontend design |
