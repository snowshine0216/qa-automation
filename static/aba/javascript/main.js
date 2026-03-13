/**
 * ABA Report Scripts - Main Entry Point
 * Orchestrates all components for ABA report functionality
 */

import CONFIG from './config.js';
import { escapeHtml, getGroupRows, getUniqueOwners, toggleElement } from './utils/helpers.js';

class ABAReportManager {
    constructor() {
        console.log('ABAReportManager initialized - Modular Version');

        // State
        this.originalTableStructure = new Map();
        this.currentFilter = null;
    }

    /**
     * Initialize the manager
     */
    init() {
        console.log('Initializing ABA Report Manager...');

        // Initialize collapsible sections
        this.initializeSections();

        // Initialize owner filter
        this.initializeOwnerFilter();

        // Initialize new failure highlighting
        this.initializeNewFailureHighlighting();

        // Initialize OS stats merging
        this.initializeOsStatsMerging();

        // Initialize modal functionality
        this.initializeModals();

        console.log('ABA Report Manager ready');
    }

    /**
     * Initialize collapsible sections
     */
    initializeSections() {
        const headers = document.querySelectorAll(`.${CONFIG.sections.headerClass}`);

        headers.forEach(header => {
            header.addEventListener('click', () => {
                const content = header.nextElementSibling;
                if (!content) return;

                const isCollapsed = content.classList.contains(CONFIG.sections.collapsedClass);

                if (isCollapsed) {
                    content.classList.remove(CONFIG.sections.collapsedClass);
                    header.querySelector('i')?.classList.replace('fa-chevron-right', 'fa-chevron-down');
                } else {
                    content.classList.add(CONFIG.sections.collapsedClass);
                    header.querySelector('i')?.classList.replace('fa-chevron-down', 'fa-chevron-right');
                }

                // Track analytics if available
                if (window.abaAnalytics) {
                    const action = isCollapsed ? 'expand' : 'collapse';
                    window.abaAnalytics.trackSectionToggle(
                        header.id,
                        header.textContent,
                        action
                    );
                }
            });
        });
    }

    /**
     * Initialize owner filter
     */
    initializeOwnerFilter() {
        const filterSelect = document.getElementById(CONFIG.filters.ownerFilterId);
        if (!filterSelect) return;

        // Populate filter with unique owners
        const tables = document.querySelectorAll('table');
        const allOwners = new Set();

        tables.forEach(table => {
            const owners = getUniqueOwners(table);
            owners.forEach(owner => allOwners.add(owner));
        });

        // Add options to select
        filterSelect.innerHTML = '<option value="">All Owners</option>';
        Array.from(allOwners).sort().forEach(owner => {
            const option = document.createElement('option');
            option.value = owner;
            option.textContent = owner;
            filterSelect.appendChild(option);
        });

        // Add change listener
        filterSelect.addEventListener('change', (e) => {
            this.filterByOwner(e.target.value);
        });

        // Clear filter button
        const clearBtn = document.getElementById(CONFIG.filters.clearFilterId);
        if (clearBtn) {
            clearBtn.addEventListener('click', () => {
                filterSelect.value = '';
                this.clearOwnerFilter();
            });
        }
    }

    /**
     * Filter tables by owner
     * @param {string} owner - Owner name
     */
    filterByOwner(owner) {
        this.currentFilter = owner;

        const tables = document.querySelectorAll('table');

        tables.forEach(table => {
            const rows = table.querySelectorAll('tr[data-owner]');

            rows.forEach(row => {
                const rowOwner = row.getAttribute('data-owner');

                if (!owner || rowOwner === owner) {
                    row.style.display = '';
                } else {
                    row.style.display = 'none';
                }
            });
        });

        this.updateFilterMessage(owner);
    }

    /**
     * Clear owner filter
     */
    clearOwnerFilter() {
        this.currentFilter = null;

        const tables = document.querySelectorAll('table');
        tables.forEach(table => {
            const rows = table.querySelectorAll('tr[data-owner]');
            rows.forEach(row => {
                row.style.display = '';
            });
        });

        this.updateFilterMessage('');
    }

    /**
     * Update filter message
     * @param {string} owner - Owner name
     */
    updateFilterMessage(owner) {
        const messageDiv = document.getElementById(CONFIG.filters.filterMessageId);
        if (!messageDiv) return;

        if (owner) {
            messageDiv.innerHTML = `
                <div class="alert alert-info">
                    Showing results for: <strong>${escapeHtml(owner)}</strong>
                    <button class="btn btn-sm btn-outline-secondary ms-2" 
                            onclick="window.abaReportManager.clearOwnerFilter()">
                        Clear Filter
                    </button>
                </div>
            `;
            messageDiv.style.display = 'block';
        } else {
            messageDiv.style.display = 'none';
        }
    }

    /**
     * Initialize new failure highlighting
     */
    initializeNewFailureHighlighting() {
        const tables = document.querySelectorAll('table');

        tables.forEach(table => {
            const rows = table.querySelectorAll('tr[data-new-failure="true"]');
            rows.forEach(row => {
                row.classList.add(CONFIG.tables.newFailureClass);
            });
        });
    }

    /**
     * Initialize OS stats column merging
     */
    initializeOsStatsMerging() {
        const tables = document.querySelectorAll('table');

        tables.forEach(table => {
            const groups = new Map();

            // Group rows by data-group attribute
            const rows = table.querySelectorAll(`tr[${CONFIG.tables.rowGroupAttribute}]`);
            rows.forEach(row => {
                const groupId = row.getAttribute(CONFIG.tables.rowGroupAttribute);
                if (!groups.has(groupId)) {
                    groups.set(groupId, []);
                }
                groups.get(groupId).push(row);
            });

            // Merge OS stats cells for each group
            groups.forEach((groupRows, groupId) => {
                if (groupRows.length > 1) {
                    this.mergeOsStatsForGroup(groupRows);
                }
            });
        });
    }

    /**
     * Merge OS stats for a group of rows
     * @param {Array} rows - Group rows
     */
    mergeOsStatsForGroup(rows) {
        if (rows.length === 0) return;

        const firstRow = rows[0];
        const osStatsCell = firstRow.querySelector(`.${CONFIG.tables.osStatsClass}`);

        if (osStatsCell) {
            osStatsCell.setAttribute('rowspan', rows.length);
            osStatsCell.style.verticalAlign = 'middle';

            // Hide OS stats cells in other rows
            for (let i = 1; i < rows.length; i++) {
                const cell = rows[i].querySelector(`.${CONFIG.tables.osStatsClass}`);
                if (cell) {
                    cell.style.display = 'none';
                }
            }
        }
    }

    /**
     * Initialize modal functionality
     */
    initializeModals() {
        const modal = document.getElementById(CONFIG.modal.id);
        if (!modal) return;

        const modalTitle = document.getElementById(CONFIG.modal.titleId);
        const modalBody = document.getElementById(CONFIG.modal.bodyId);

        // Expand buttons
        document.querySelectorAll('.expand-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                const type = btn.dataset.type;
                const content = btn.dataset.content;

                this.showModal(type, content, modalTitle, modalBody);
            });
        });

        // Close button
        const closeBtn = modal.querySelector(`.${CONFIG.modal.closeClass}`);
        if (closeBtn) {
            closeBtn.addEventListener('click', () => {
                modal.style.display = 'none';
            });
        }

        // Click outside to close
        window.addEventListener('click', (e) => {
            if (e.target === modal) {
                modal.style.display = 'none';
            }
        });
    }

    /**
     * Show modal with content
     * @param {string} type - Content type
     * @param {string} content - Content
     * @param {HTMLElement} titleEl - Title element
     * @param {HTMLElement} bodyEl - Body element
     */
    showModal(type, content, titleEl, bodyEl) {
        if (!titleEl || !bodyEl) return;

        titleEl.textContent = this.getModalTitle(type);
        bodyEl.innerHTML = this.formatModalContent(type, content);

        const modal = document.getElementById(CONFIG.modal.id);
        if (modal) {
            modal.style.display = 'block';
        }
    }

    /**
     * Get modal title
     * @param {string} type - Content type
     * @returns {string} Title
     */
    getModalTitle(type) {
        const titles = {
            note: 'Note Details',
            scenario: 'Scenario Details',
            stack_trace: 'Stack Trace',
            error_message: 'Error Message'
        };
        return titles[type] || 'Details';
    }

    /**
     * Format modal content
     * @param {string} type - Content type
     * @param {string} content - Content
     * @returns {string} Formatted HTML
     */
    formatModalContent(type, content) {
        if (!content) return '<p>No content available</p>';

        const escaped = escapeHtml(content);

        if (type === 'stack_trace' || type === 'error_message') {
            return `<pre class="code-block">${escaped}</pre>`;
        }

        return `<div class="content-block">${escaped.replace(/\n/g, '<br>')}</div>`;
    }
}

// Initialize on DOM ready
document.addEventListener('DOMContentLoaded', () => {
    window.abaReportManager = new ABAReportManager();
    window.abaReportManager.init();
});

export default ABAReportManager;
