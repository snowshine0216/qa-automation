/**
 * History Modal Component
 * Displays renewal history in a modal dialog
 */
import { tanzuApi } from '../services/tanzu-api.js';
import { showToast } from '/static/js/utils/modal-manager.js';
import { formatDate, formatDateTime, getRenewalStatusBadgeHtml, escapeHtml } from '../utils/formatters.js';

export class HistoryModal {
    /**
     * Create a HistoryModal instance
     * @param {string} modalId - ID of the modal element
     */
    constructor(modalId) {
        this.modal = document.getElementById(modalId);
        this.tableBody = document.getElementById('historyTableBody');
        this.loading = document.getElementById('historyLoading');
        this.historyBtn = document.getElementById('historyBtn');
        
        this.bsModal = null;
        this._bindEvents();
    }

    /**
     * Bind event handlers
     * @private
     */
    _bindEvents() {
        this.historyBtn?.addEventListener('click', () => this.show());
        
        // Initialize Bootstrap modal
        if (this.modal && typeof bootstrap !== 'undefined') {
            this.bsModal = new bootstrap.Modal(this.modal);
            
            // Return focus after modal closes
            this.modal.addEventListener('hidden.bs.modal', () => {
                this.historyBtn?.focus();
            });
        }
    }

    /**
     * Show the history modal and load data
     */
    async show() {
        if (this.bsModal) {
            this.bsModal.show();
        } else if (this.modal) {
            // Fallback if bootstrap not loaded
            this.modal.classList.add('show');
            this.modal.style.display = 'block';
        }
        await this._loadHistory();
    }

    /**
     * Load renewal history from API
     * @private
     */
    async _loadHistory() {
        this._showLoading(true);
        
        try {
            const response = await tanzuApi.getHistory(100);
            this._render(response.history || []);
        } catch (error) {
            showToast(`Failed to load history: ${error.message}`, 'error');
            this.tableBody.innerHTML = `
                <tr>
                    <td colspan="7" class="text-center text-danger py-4">
                        <i class="fas fa-exclamation-triangle me-2"></i>
                        Failed to load history. Please try again.
                    </td>
                </tr>
            `;
        } finally {
            this._showLoading(false);
        }
    }

    /**
     * Render history table
     * @param {Array} history - History records
     * @private
     */
    _render(history) {
        if (history.length === 0) {
            this.tableBody.innerHTML = `
                <tr>
                    <td colspan="7" class="text-center text-muted py-4">
                        <i class="fas fa-inbox me-2"></i>
                        No renewal history found.
                    </td>
                </tr>
            `;
            return;
        }
        
        this.tableBody.innerHTML = history.map(record => `
            <tr>
                <td>
                    <strong>${escapeHtml(record.environment_name)}</strong>
                </td>
                <td>${getRenewalStatusBadgeHtml(record.status)}</td>
                <td>${formatDate(record.previous_expiry)}</td>
                <td>${record.new_expiry ? formatDate(record.new_expiry) : '-'}</td>
                <td>
                    ${record.pr_url 
                        ? `<a href="${escapeHtml(record.pr_url)}" target="_blank" 
                              class="text-decoration-none">
                             <i class="fab fa-github me-1"></i>#${record.pr_number}
                           </a>` 
                        : '<span class="text-muted">-</span>'}
                </td>
                <td>
                    <span class="badge bg-light text-dark">
                        ${escapeHtml(record.triggered_by)}
                    </span>
                </td>
                <td>
                    <small>${formatDateTime(record.created_at)}</small>
                </td>
            </tr>
        `).join('');
    }

    /**
     * Show/hide loading state
     * @param {boolean} show - Whether to show loading state
     * @private
     */
    _showLoading(show) {
        this.loading?.classList.toggle('d-none', !show);
        if (show && this.tableBody) {
            this.tableBody.innerHTML = '';
        }
    }
}
