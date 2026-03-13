/**
 * Owner Filter Component
 * Handles owner filtering functionality for ABA reports
 */

import { filterTablesByOwner, updateFilterMessage } from './table-filter.js';

/**
 * Initialize owner filter
 */
export function initializeOwnerFilter() {
    const ownerFilter = document.getElementById('owner-filter');
    if (!ownerFilter) return;
    
    ownerFilter.addEventListener('change', function() {
        const selectedOwner = this.value;
        filterTablesByOwner(selectedOwner);
        
        // Track filter operation analytics
        if (window.abaAnalytics) {
            window.abaAnalytics.trackFilterOperation('owner', selectedOwner, null, {
                previous_value: this.getAttribute('data-previous-value') || 'all'
            });
            this.setAttribute('data-previous-value', selectedOwner);
        }
    });
}

/**
 * Clear owner filter
 */
export function clearOwnerFilter() {
    // Track clear filter button click
    if (window.abaAnalytics) {
        window.abaAnalytics.trackButtonClick('clear_filter', 'Clear Filter');
    }
    
    console.log('Clear filter button clicked - reloading page...');
    
    try {
        window.location.reload();
    } catch (error) {
        console.error('Error during page reload:', error);
        try {
            window.location.href = window.location.href;
        } catch (error2) {
            console.error('Error during page redirect:', error2);
            // Manual reset fallback
            const ownerFilter = document.getElementById('owner-filter');
            if (ownerFilter) {
                ownerFilter.value = 'all';
                filterTablesByOwner('all');
            }
        }
    }
}

// Make clearOwnerFilter available globally
if (typeof window !== 'undefined') {
    window.clearOwnerFilter = clearOwnerFilter;
}

