/**
 * Utility functions for Jira Link Defects
 */

import CONFIG from '../config.js';

/**
 * Get status icon HTML for a given status
 * @param {string} status - Job status
 * @returns {string} HTML string for icon
 */
export function getStatusIcon(status) {
    const icons = {
        'running': '<i class="fas fa-spinner fa-spin"></i>',
        'completed': '<i class="fas fa-check-circle"></i>',
        'failed': '<i class="fas fa-times-circle"></i>',
        'timeout': '<i class="fas fa-clock"></i>'
    };
    return icons[status] || '<i class="fas fa-question-circle"></i>';
}

/**
 * Format a date as relative time (e.g., "2h ago")
 * @param {Date} date - Date to format
 * @returns {string} Formatted relative time
 */
export function timeAgo(date) {
    const seconds = Math.floor((new Date() - date) / 1000);
    
    if (seconds < 60) return 'Just now';
    if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
    if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
    return `${Math.floor(seconds / 86400)}d ago`;
}

/**
 * Show an alert message
 * @param {string} message - Alert message
 * @param {string} type - Alert type (success, danger, warning, info)
 */
export function showAlert(message, type = 'info') {
    const alertDiv = document.createElement('div');
    alertDiv.className = `alert alert-${type} alert-dismissible fade show`;
    alertDiv.innerHTML = `
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;

    const container = document.querySelector('.container-fluid');
    if (container) {
        container.insertBefore(alertDiv, container.firstElementChild);
    }

    // Auto-dismiss after configured time
    setTimeout(() => {
        if (alertDiv.parentNode) {
            alertDiv.remove();
        }
    }, CONFIG.ui.alertDismissTime);
}

/**
 * Get CSRF token from page
 * @returns {string} CSRF token
 */
export function getCSRFToken() {
    return document.querySelector('meta[name="csrf-token"]')?.getAttribute('content') || 
           document.querySelector('[name=csrfmiddlewaretoken]')?.value || '';
}
