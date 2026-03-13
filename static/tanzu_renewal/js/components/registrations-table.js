/**
 * Registrations Table Component
 * Handles table rendering, filtering, sorting, and actions
 */
import { tanzuApi } from '../services/tanzu-api.js';
import { showToast } from '/static/js/utils/modal-manager.js';
import { formatDate, formatRelativeDate, getStatusBadgeHtml, escapeHtml } from '../utils/formatters.js';

export class RegistrationsTable {
    /**
     * Create a RegistrationsTable instance
     * @param {string} tableBodyId - ID of the table body element
     * @param {Object} options - Configuration options
     */
    constructor(tableBodyId, options = {}) {
        this.tableBody = document.getElementById(tableBodyId);
        this.searchInput = document.getElementById('searchInput');
        this.statusFilter = document.getElementById('statusFilter');
        this.refreshBtn = document.getElementById('refreshBtn');
        this.countBadge = document.getElementById('registrationCount');
        this.loadingState = document.getElementById('loadingState');
        this.emptyState = document.getElementById('emptyState');
        this.table = document.getElementById('registrationsTable');
        
        this.registrations = [];
        this.filteredRegistrations = [];
        this.sortField = 'environment_name';
        this.sortDirection = 'asc';
        
        this._bindEvents();
    }

    /**
     * Bind event handlers
     * @private
     */
    _bindEvents() {
        // Search with debounce
        this.searchInput?.addEventListener('input', 
            this._debounce(() => this._applyFilters(), 300)
        );
        
        // Status filter
        this.statusFilter?.addEventListener('change', () => this._applyFilters());
        
        // Refresh button
        this.refreshBtn?.addEventListener('click', () => this.loadRegistrations());
        
        // Event delegation for action buttons
        this.tableBody?.addEventListener('click', (e) => this._handleAction(e));
        
        // Sortable headers
        this.table?.querySelectorAll('th[data-sort]').forEach(th => {
            th.addEventListener('click', () => this._handleSort(th.dataset.sort));
        });
    }

    /**
     * Load registrations from API
     */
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

    /**
     * Apply current filters to registrations
     * @private
     */
    _applyFilters() {
        const searchTerm = this.searchInput?.value.toLowerCase() || '';
        const statusValue = this.statusFilter?.value || '';
        
        this.filteredRegistrations = this.registrations.filter(reg => {
            const matchesSearch = !searchTerm || 
                reg.environment_name.toLowerCase().includes(searchTerm) ||
                reg.owner_name.toLowerCase().includes(searchTerm) ||
                (reg.owner_team && reg.owner_team.toLowerCase().includes(searchTerm)) ||
                (reg.owner_email && reg.owner_email.toLowerCase().includes(searchTerm));
            
            const matchesStatus = !statusValue || reg.status === statusValue;
            
            return matchesSearch && matchesStatus;
        });
        
        this._sortRegistrations();
        this._render();
    }

    /**
     * Handle column sort click
     * @param {string} field - Field name to sort by
     * @private
     */
    _handleSort(field) {
        if (this.sortField === field) {
            this.sortDirection = this.sortDirection === 'asc' ? 'desc' : 'asc';
        } else {
            this.sortField = field;
            this.sortDirection = 'asc';
        }
        
        this._updateSortIndicators();
        this._sortRegistrations();
        this._render();
    }

    /**
     * Update sort indicators in table headers
     * @private
     */
    _updateSortIndicators() {
        this.table?.querySelectorAll('th[data-sort]').forEach(th => {
            th.classList.remove('sort-asc', 'sort-desc');
            if (th.dataset.sort === this.sortField) {
                th.classList.add(this.sortDirection === 'asc' ? 'sort-asc' : 'sort-desc');
            }
        });
    }

    /**
     * Sort filtered registrations
     * @private
     */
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

    /**
     * Render table rows
     * @private
     */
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

    /**
     * Render single table row
     * @param {Object} registration - Registration data
     * @returns {string} HTML string for table row
     * @private
     */
    _renderRow(registration) {
        return `
            <tr data-id="${registration.id}">
                <td>
                    <strong>${escapeHtml(registration.environment_name)}</strong>
                    <br><small class="text-muted">${escapeHtml(registration.environment_id)}</small>
                </td>
                <td>
                    ${escapeHtml(registration.owner_name)}
                    <br><small class="text-muted">${escapeHtml(registration.owner_email)}</small>
                </td>
                <td>${escapeHtml(registration.owner_team || '-')}</td>
                <td>${formatDate(registration.current_expiry)}</td>
                <td>${getStatusBadgeHtml(registration.status)}</td>
                <td>
                    ${registration.last_renewed_at 
                        ? formatRelativeDate(registration.last_renewed_at)
                        : '<span class="text-muted">Never</span>'}
                </td>
                <td class="text-center">
                    ${registration.last_pr_url 
                        ? `<a href="${escapeHtml(registration.last_pr_url)}" target="_blank" 
                              class="btn btn-sm btn-outline-primary me-1" title="View PR">
                              <i class="fab fa-github"></i>
                           </a>` 
                        : ''}
                    ${registration.status !== 'inactive' 
                        ? `<button type="button" 
                                class="btn btn-sm btn-outline-danger action-remove"
                                data-id="${registration.id}"
                                data-name="${escapeHtml(registration.environment_name)}"
                                title="Remove from auto-renewal">
                            <i class="fas fa-times"></i>
                           </button>` 
                        : ''}
                </td>
            </tr>
        `;
    }

    /**
     * Handle action button clicks
     * @param {Event} event - Click event
     * @private
     */
    async _handleAction(event) {
        const removeBtn = event.target.closest('.action-remove');
        if (!removeBtn) return;
        
        const id = removeBtn.dataset.id;
        const envName = removeBtn.dataset.name || 'this environment';
        
        // Use confirm() only for destructive actions (per conventions)
        if (!confirm(`Are you sure you want to remove "${envName}" from auto-renewal?`)) {
            return;
        }
        
        // Disable button during operation
        removeBtn.disabled = true;
        removeBtn.innerHTML = '<span class="spinner-border spinner-border-sm"></span>';
        
        try {
            await tanzuApi.deactivateRegistration(id);
            showToast(`"${envName}" removed from auto-renewal`, 'success');
            await this.loadRegistrations();
        } catch (error) {
            showToast(`Failed to remove: ${error.message}`, 'error');
            removeBtn.disabled = false;
            removeBtn.innerHTML = '<i class="fas fa-times"></i>';
        }
    }

    /**
     * Show loading state
     * @param {boolean} show - Whether to show loading state
     * @private
     */
    _showLoading(show) {
        this.loadingState?.classList.toggle('d-none', !show);
        if (show) {
            this.tableBody.innerHTML = '';
            this.emptyState?.classList.add('d-none');
        }
    }

    /**
     * Show empty state
     * @private
     */
    _showEmpty() {
        this.tableBody.innerHTML = '';
        this.emptyState?.classList.remove('d-none');
    }

    /**
     * Update registration count badge
     * @private
     */
    _updateCount() {
        if (this.countBadge) {
            this.countBadge.textContent = this.registrations.length;
        }
    }

    /**
     * Debounce function execution
     * @param {Function} func - Function to debounce
     * @param {number} wait - Wait time in milliseconds
     * @returns {Function} Debounced function
     * @private
     */
    _debounce(func, wait) {
        let timeout;
        return (...args) => {
            clearTimeout(timeout);
            timeout = setTimeout(() => func.apply(this, args), wait);
        };
    }
}
