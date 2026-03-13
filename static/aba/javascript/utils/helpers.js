/**
 * ABA Report Utilities
 * Helper functions for ABA report functionality
 */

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

/**
 * Get all rows in a group
 * @param {string} groupId - Group identifier
 * @returns {Array<HTMLElement>} Group rows
 */
export function getGroupRows(groupId) {
    return Array.from(document.querySelectorAll(`tr[data-group="${groupId}"]`));
}

/**
 * Get unique owners from table
 * @param {HTMLElement} table - Table element
 * @returns {Array<string>} Unique owners
 */
export function getUniqueOwners(table) {
    const rows = table.querySelectorAll('tr[data-owner]');
    const owners = new Set();

    rows.forEach(row => {
        const owner = row.getAttribute('data-owner');
        if (owner && owner.trim()) {
            owners.add(owner.trim());
        }
    });

    return Array.from(owners).sort();
}

/**
 * Show/hide element with animation
 * @param {HTMLElement} element - Element to toggle
 * @param {boolean} show - Show or hide
 */
export function toggleElement(element, show) {
    if (!element) return;

    if (show) {
        element.style.display = '';
        element.classList.remove('hidden');
    } else {
        element.style.display = 'none';
        element.classList.add('hidden');
    }
}

/**
 * Scroll to element smoothly
 * @param {HTMLElement} element - Element to scroll to
 */
export function scrollToElement(element) {
    if (!element) return;
    element.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

/**
 * Parse scenario content
 * @param {string} content - Scenario content
 * @returns {Array<string>} Parsed scenarios
 */
export function parseScenarios(content) {
    if (!content) return [];

    try {
        // Try to parse as JSON array
        const parsed = JSON.parse(content);
        return Array.isArray(parsed) ? parsed : [parsed];
    } catch (e) {
        // If not JSON, split by newline or comma
        return content.split(/[\n,]/).map(s => s.trim()).filter(s => s);
    }
}

/**
 * Format date string
 * @param {string} dateString - Date string
 * @returns {string} Formatted date
 */
export function formatDate(dateString) {
    if (!dateString) return '';
    const date = new Date(dateString);
    return date.toLocaleString();
}

/**
 * Debounce function
 * @param {Function} func - Function to debounce
 * @param {number} wait - Wait time in milliseconds
 * @returns {Function} Debounced function
 */
export function debounce(func, wait) {
    let timeout;
    return function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    };
}

/**
 * Get row index in group
 * @param {HTMLElement} row - Row element
 * @param {Array<HTMLElement>} groupRows - All rows in group
 * @returns {number} Row index
 */
export function getRowIndexInGroup(row, groupRows) {
    return groupRows.indexOf(row);
}

/**
 * Check if row is first in group
 * @param {HTMLElement} row - Row element
 * @param {Array<HTMLElement>} groupRows - All rows in group
 * @returns {boolean} True if first row
 */
export function isFirstRowInGroup(row, groupRows) {
    return getRowIndexInGroup(row, groupRows) === 0;
}

/**
 * Update rowspan for cell
 * @param {HTMLElement} cell - Cell element
 * @param {number} rowspan - Rowspan value
 */
export function updateCellRowspan(cell, rowspan) {
    if (!cell) return;

    if (rowspan > 1) {
        cell.setAttribute('rowspan', rowspan);
        cell.style.verticalAlign = 'middle';
    } else {
        cell.removeAttribute('rowspan');
        cell.style.verticalAlign = '';
    }
}

/**
 * Clone element deeply
 * @param {HTMLElement} element - Element to clone
 * @returns {HTMLElement} Cloned element
 */
export function cloneElement(element) {
    return element.cloneNode(true);
}
