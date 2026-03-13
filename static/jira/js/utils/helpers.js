/**
 * Jira Helper Utilities
 * Common utility functions for Jira test set copy
 */

/**
 * Format date string
 * @param {string} dateString - Date string to format
 * @returns {string} Formatted date
 */
export function formatDate(dateString) {
    if (!dateString) return '';
    const date = new Date(dateString);
    return date.toLocaleString();
}

/**
 * Get CSRF token from page
 * @returns {string} CSRF token
 */
export function getCSRFToken() {
    return document.querySelector('[name=csrfmiddlewaretoken]')?.value || '';
}

/**
 * Validate form data
 * @param {Object} data - Form data to validate
 * @returns {Object} Validation result {valid: boolean, errors: Array}
 */
export function validateFormData(data) {
    const errors = [];

    if (!data.source_sprints || data.source_sprints.length === 0) {
        errors.push('Please select at least one source sprint');
    }

    if (!data.target_projects || data.target_projects.length === 0) {
        errors.push('Please select at least one target project');
    }

    if (!data.target_release) {
        errors.push('Please select a target release');
    }

    return {
        valid: errors.length === 0,
        errors
    };
}

/**
 * Create summary text for selected items
 * @param {Array} items - Selected items
 * @param {string} emptyMessage - Message when no items selected
 * @returns {string} Summary text
 */
export function createSummary(items, emptyMessage = 'None selected') {
    if (!items || items.length === 0) {
        return emptyMessage;
    }

    if (items.length <= 3) {
        return items.join(', ');
    }

    return `${items.slice(0, 3).join(', ')} and ${items.length - 3} more`;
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
 * Generate unique ID
 * @param {string} prefix - Prefix for ID
 * @returns {string} Unique ID
 */
export function generateId(prefix = 'id') {
    return `${prefix}_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
}

/**
 * Deep clone object
 * @param {Object} obj - Object to clone
 * @returns {Object} Cloned object
 */
export function deepClone(obj) {
    return JSON.parse(JSON.stringify(obj));
}

/**
 * Filter array by search term
 * @param {Array} items - Items to filter
 * @param {string} searchTerm - Search term
 * @param {string} property - Property to search in
 * @returns {Array} Filtered items
 */
export function filterBySearch(items, searchTerm, property = 'name') {
    if (!searchTerm) return items;

    const term = searchTerm.toLowerCase();
    return items.filter(item => {
        const value = item[property] || '';
        return value.toLowerCase().includes(term);
    });
}

/**
 * Sort array by property
 * @param {Array} items - Items to sort
 * @param {string} property - Property to sort by
 * @param {boolean} ascending - Sort ascending or descending
 * @returns {Array} Sorted items
 */
export function sortBy(items, property, ascending = true) {
    return [...items].sort((a, b) => {
        const aVal = a[property] || '';
        const bVal = b[property] || '';

        if (aVal < bVal) return ascending ? -1 : 1;
        if (aVal > bVal) return ascending ? 1 : -1;
        return 0;
    });
}
