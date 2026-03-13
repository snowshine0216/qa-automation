/**
 * ABA User Analytics Dashboard - Dashboard-specific JavaScript
 * Handles dashboard initialization, chart creation, and UI interactions
 */

document.addEventListener('DOMContentLoaded', function() {
    // Initialize the analytics dashboard
    if (typeof ABAUserAnalytics !== 'undefined') {
        // Pass data from Django template to JavaScript
        // Note: These variables will be injected by the Django template
        if (typeof window.pageViewsData !== 'undefined' && typeof window.interactionsData !== 'undefined') {
            // Initialize dashboard with data
            ABAUserAnalytics.initializeDashboard({
                pageViewsData: window.pageViewsData,
                interactionsData: window.interactionsData
            });
        }
        
        // Set up form handlers
        ABAUserAnalytics.setupFormHandlers();
    }
    
    // Initialize additional dashboard-specific functionality
    initializeDashboardFeatures();
});

/**
 * Initialize dashboard-specific features
 */
function initializeDashboardFeatures() {
    // Setup filter form auto-submission
    setupFilterFormHandlers();
    
    // Setup table responsive features
    setupTableFeatures();
    
    // Setup loading states
    setupLoadingStates();
}

/**
 * Setup filter form handlers
 */
function setupFilterFormHandlers() {
    const filterForm = document.getElementById('filter-form');
    if (filterForm) {
        // Show loading overlay when form is submitted
        filterForm.addEventListener('submit', function(e) {
            showLoadingOverlay();
        });
        
        // Auto-submit on select change for all select elements
        const selectElements = filterForm.querySelectorAll('select');
        
        selectElements.forEach(select => {
            select.addEventListener('change', function(event) {
                showLoadingOverlay();
                
                // Update URL parameters before submitting
                updateFilterParameters();
                
                // Submit the form
                this.form.submit();
            });
        });
    }
}

/**
 * Setup table features including scrollable tables
 */
function setupTableFeatures() {
    // Make filter activity table scrollable if it has many rows
    const filterTable = document.querySelector('.chart-content .table-responsive');
    if (filterTable) {
        const table = filterTable.querySelector('table');
        if (table) {
            const rows = table.querySelectorAll('tbody tr');
            
            // If there are more than 5 rows, make it scrollable
            if (rows.length > 5) {
                // Add scrollable container class
                filterTable.classList.add('filter-activity-table-container');
                
                // Remove the default table-responsive class as we're handling scrolling differently
                filterTable.classList.remove('table-responsive');
            }
        }
    }
    
    // Setup responsive table behaviors
    setupResponsiveTables();
}

/**
 * Setup responsive table behaviors
 */
function setupResponsiveTables() {
    const tables = document.querySelectorAll('.table');
    tables.forEach(table => {
        // Add hover effects for better UX
        const rows = table.querySelectorAll('tbody tr');
        rows.forEach(row => {
            row.addEventListener('mouseenter', function() {
                this.style.backgroundColor = '#f8f9fa';
            });
            
            row.addEventListener('mouseleave', function() {
                this.style.backgroundColor = '';
            });
        });
    });
}

/**
 * Setup loading states
 */
function setupLoadingStates() {
    // Hide loading overlay on page load
    hideLoadingOverlay();
    
    // Setup auto-hide loading overlay after a timeout
    setTimeout(function() {
        hideLoadingOverlay();
    }, 100);
}

/**
 * Show loading overlay
 */
function showLoadingOverlay() {
    const overlay = document.getElementById('loading-overlay');
    if (overlay) {
        overlay.style.display = 'flex';
    }
}

/**
 * Hide loading overlay
 */
function hideLoadingOverlay() {
    const overlay = document.getElementById('loading-overlay');
    if (overlay) {
        overlay.style.display = 'none';
    }
}

/**
 * Refresh dashboard data
 */
function refreshDashboard() {
    if (typeof ABAUserAnalytics !== 'undefined' && ABAUserAnalytics.refreshData) {
        showLoadingOverlay();
        ABAUserAnalytics.refreshData().finally(() => {
            hideLoadingOverlay();
        });
    }
}

/**
 * Handle window resize for responsive charts
 */
window.addEventListener('resize', function() {
    // Debounce resize events
    clearTimeout(window.resizeTimeout);
    window.resizeTimeout = setTimeout(function() {
        // Resize charts if they exist
        if (typeof ABAUserAnalytics !== 'undefined' && ABAUserAnalytics.dashboard) {
            const dashboard = ABAUserAnalytics.dashboard;
            if (dashboard.charts) {
                Object.values(dashboard.charts).forEach(chart => {
                    if (chart && typeof chart.resize === 'function') {
                        chart.resize();
                    }
                });
            }
        }
    }, 250);
});

/**
 * Utility function to format numbers for display
 */
function formatNumber(num) {
    if (num >= 1000000) {
        return (num / 1000000).toFixed(1) + 'M';
    } else if (num >= 1000) {
        return (num / 1000).toFixed(1) + 'K';
    }
    return num.toString();
}

/**
 * Utility function to format duration in seconds to human readable format
 */
function formatDuration(seconds) {
    if (seconds < 60) {
        return seconds + 's';
    } else if (seconds < 3600) {
        return Math.round(seconds / 60) + 'm';
    } else {
        return Math.round(seconds / 3600) + 'h';
    }
}

/**
 * Update filter parameters in URL
 */
function updateFilterParameters() {
    const form = document.getElementById('filter-form');
    if (form) {
        const formData = new FormData(form);
        const params = new URLSearchParams();
        
        // Add all form parameters
        for (let [key, value] of formData.entries()) {
            if (value) {
                params.append(key, value);
            }
        }
        
        // Update URL without page reload
        const newUrl = window.location.pathname + '?' + params.toString();
        window.history.replaceState({}, '', newUrl);
    }
}

/**
 * Export functions for global access
 */
window.DashboardUtils = {
    showLoadingOverlay,
    hideLoadingOverlay,
    refreshDashboard,
    formatNumber,
    formatDuration,
    updateFilterParameters
};
