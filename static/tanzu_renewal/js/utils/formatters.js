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
    return badges[status] || `<span class="badge bg-light text-dark">${escapeHtml(status)}</span>`;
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
    return badges[status] || `<span class="badge bg-light text-dark">${escapeHtml(status)}</span>`;
}

/**
 * Escape HTML to prevent XSS
 * @param {string} text - Text to escape
 * @returns {string} Escaped HTML
 */
export function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}
