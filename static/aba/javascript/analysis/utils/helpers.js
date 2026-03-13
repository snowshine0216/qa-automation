/**
 * ABA Analysis Utilities
 * Helper functions for ABA analysis
 */

import CONFIG from '../config.js';

/**
 * Escape HTML to prevent XSS
 * @param {string} unsafe - Unsafe text
 * @returns {string} Escaped HTML
 */
export function escapeHtml(unsafe) {
    if (!unsafe) return '';
    return unsafe
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

/**
 * Format duration in seconds to human-readable string
 * @param {number} seconds - Duration in seconds
 * @returns {string} Formatted duration
 */
export function formatDuration(seconds) {
    if (!seconds || seconds < 0) return '0s';

    const hours = Math.floor(seconds / 3600);
    const minutes = Math.floor((seconds % 3600) / 60);
    const secs = Math.floor(seconds % 60);

    const parts = [];
    if (hours > 0) parts.push(`${hours}h`);
    if (minutes > 0) parts.push(`${minutes}m`);
    if (secs > 0 || parts.length === 0) parts.push(`${secs}s`);

    return parts.join(' ');
}

/**
 * Get status badge class
 * @param {string} status - Status string
 * @returns {string} Bootstrap class
 */
export function getStatusBadgeClass(status) {
    if (!status) return CONFIG.status.classes.info;

    const statusLower = status.toLowerCase();

    if (statusLower.includes('success') || statusLower.includes('complete')) {
        return CONFIG.status.classes.success;
    } else if (statusLower.includes('error') || statusLower.includes('fail')) {
        return CONFIG.status.classes.error;
    } else if (statusLower.includes('warning') || statusLower.includes('partial')) {
        return CONFIG.status.classes.warning;
    } else if (statusLower.includes('running') || statusLower.includes('processing')) {
        return CONFIG.status.classes.running;
    }

    return CONFIG.status.classes.info;
}

/**
 * Get status icon
 * @param {string} status - Status string
 * @returns {string} Font Awesome icon class
 */
export function getStatusIcon(status) {
    const badgeClass = getStatusBadgeClass(status);

    switch (badgeClass) {
        case CONFIG.status.classes.success:
            return CONFIG.status.icons.success;
        case CONFIG.status.classes.error:
            return CONFIG.status.icons.error;
        case CONFIG.status.classes.warning:
            return CONFIG.status.icons.warning;
        case CONFIG.status.classes.running:
            return CONFIG.status.icons.running;
        default:
            return CONFIG.status.icons.info;
    }
}

/**
 * Determine final status from API response
 * @param {Object} data - API response data
 * @returns {Object} Status information
 */
export function determineFinalStatus(data) {
    if (!data) {
        return { status: 'error', message: 'No data received' };
    }

    // Check for explicit status field
    if (data.status) {
        return {
            status: data.status,
            message: data.message || data.detail || 'Operation completed'
        };
    }

    // Check tracker stats for errors
    if (data.tracker_stats) {
        const stats = data.tracker_stats;
        const hasErrors = stats.failed > 0 || stats.errors > 0;
        const hasWarnings = stats.warnings > 0;

        if (hasErrors) {
            return {
                status: 'error',
                message: `Completed with ${stats.failed || stats.errors} errors`
            };
        } else if (hasWarnings) {
            return {
                status: 'warning',
                message: `Completed with ${stats.warnings} warnings`
            };
        } else {
            return {
                status: 'success',
                message: `Successfully processed ${stats.total || stats.processed || 0} items`
            };
        }
    }

    // Default to success if no errors found
    return {
        status: 'success',
        message: data.message || 'Operation completed successfully'
    };
}

/**
 * Sleep utility
 * @param {number} ms - Milliseconds to sleep
 * @returns {Promise<void>}
 */
export function sleep(ms) {
    return new Promise(resolve => setTimeout(resolve, ms));
}

/**
 * Format number with commas
 * @param {number} num - Number to format
 * @returns {string} Formatted number
 */
export function formatNumber(num) {
    if (num === null || num === undefined) return '0';
    return num.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
}

/**
 * Calculate percentage
 * @param {number} value - Value
 * @param {number} total - Total
 * @returns {string} Percentage string
 */
export function calculatePercentage(value, total) {
    if (!total || total === 0) return '0%';
    return `${Math.round((value / total) * 100)}%`;
}

/**
 * Create tracker stats display HTML
 * @param {Object} trackerStats - Tracker statistics object
 * @param {boolean} isSuccess - Whether the operation was successful
 * @returns {string} HTML string
 */
export function createTrackerStatsDisplay(trackerStats, isSuccess) {
    if (!trackerStats) return '';
    
    let statsHtml = '<div class="tracker-stats mt-3">';
    
    // Job Information Section
    if (trackerStats.job_id) {
        statsHtml += `
            <div class="job-info mb-2">
                <small class="text-muted">Job ID: <code>${trackerStats.job_id}</code></small>
                ${trackerStats.status ? `<span class="badge ${getStatusBadgeClass(trackerStats.status)} ms-2">${trackerStats.status}</span>` : ''}
            </div>
        `;
    }
    
    // Progress Statistics
    const created = parseInt(trackerStats.created_count) || 0;
    const updated = parseInt(trackerStats.updated_count) || 0;
    const errors = parseInt(trackerStats.error_count) || 0;
    const total = parseInt(trackerStats.total_count) || 0;
    
    // Always show stats section (even if all counts are 0)
    statsHtml += '<div class="progress-stats">';
    
    // Progress bar if total count is available and > 0
    if (total > 0) {
        const processed = created + updated + errors;
        const progressPercentage = Math.min((processed / total) * 100, 100);
        
        statsHtml += `
            <div class="progress mb-2" style="height: 8px;">
                <div class="progress-bar ${isSuccess ? 'bg-success' : 'bg-warning'}" 
                     role="progressbar" 
                     style="width: ${progressPercentage}%" 
                     aria-valuenow="${progressPercentage}" 
                     aria-valuemin="0" 
                     aria-valuemax="100">
                </div>
            </div>
            <div class="progress-text mb-2">
                <small class="text-muted">Progress: ${processed}/${total} items processed (${progressPercentage.toFixed(1)}%)</small>
            </div>
        `;
    }
    
    // Statistics badges - always show
    statsHtml += '<div class="stats-badges">';
    
    if (!isSuccess) {
        // FAILURE CASE - show errors first
        statsHtml += `<span class="badge bg-danger me-2 mb-1">
            <i class="fas fa-exclamation-triangle me-1"></i>${errors} Error${errors !== 1 ? 's' : ''}
        </span>`;
        statsHtml += `<span class="badge bg-success me-2 mb-1">
            <i class="fas fa-plus-circle me-1"></i>${created} Created
        </span>`;
        statsHtml += `<span class="badge bg-info me-2 mb-1">
            <i class="fas fa-edit me-1"></i>${updated} Updated
        </span>`;
    } else {
        // SUCCESS CASE - show created/updated first
        statsHtml += `<span class="badge bg-success me-2 mb-1">
            <i class="fas fa-plus-circle me-1"></i>${created} Created
        </span>`;
        statsHtml += `<span class="badge bg-info me-2 mb-1">
            <i class="fas fa-edit me-1"></i>${updated} Updated
        </span>`;
        if (errors > 0) {
            statsHtml += `<span class="badge bg-warning me-2 mb-1">
                <i class="fas fa-exclamation-triangle me-1"></i>${errors} Error${errors !== 1 ? 's' : ''}
            </span>`;
        }
    }
    
    if (total > 0) {
        statsHtml += `<span class="badge bg-secondary me-2 mb-1">
            <i class="fas fa-database me-1"></i>${total} Total
        </span>`;
    }
    
    statsHtml += '</div></div>';
    
    // Error Details Section
    const shouldShowErrors = (!isSuccess) || (isSuccess && trackerStats.errors && trackerStats.errors.length > 0);
    
    if (shouldShowErrors && trackerStats.errors && trackerStats.errors.length > 0) {
        statsHtml += '<div class="error-details mt-2">';
        statsHtml += '<div class="error-header mb-1">';
        statsHtml += '<small class="text-muted"><strong>Error Details:</strong></small>';
        statsHtml += '</div>';
        
        statsHtml += '<div class="error-list">';
        const maxErrors = isSuccess ? 3 : 5;
        const errorsToShow = trackerStats.errors.slice(-maxErrors);
        
        errorsToShow.forEach(error => {
            let displayError = error;
            let timestamp = '';
            
            const timestampMatch = error.match(/^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?):?\s*(.+)$/);
            if (timestampMatch) {
                timestamp = new Date(timestampMatch[1]).toLocaleTimeString();
                displayError = timestampMatch[2];
            }
            
            const bgColor = isSuccess ? '#f8f9fa' : '#fff3cd';
            const borderColor = isSuccess ? '#6c757d' : '#ffc107';
            const textClass = isSuccess ? 'text-muted' : 'text-warning';
            
            statsHtml += `
                <div class="error-item mb-1 p-2" style="background-color: ${bgColor}; border-left: 3px solid ${borderColor}; border-radius: 3px;">
                    <small class="${textClass}">
                        <i class="fas fa-exclamation-circle me-1"></i>
                        ${timestamp ? `<span class="text-muted">[${timestamp}]</span> ` : ''}
                        <span style="font-family: monospace; font-size: 0.9em;">${escapeHtml(displayError)}</span>
                    </small>
                </div>
            `;
        });
        
        if (trackerStats.errors.length > maxErrors) {
            statsHtml += `<small class="text-muted">... and ${trackerStats.errors.length - maxErrors} more errors</small>`;
        }
        
        statsHtml += '</div></div>';
    }
    
    // Timing Information
    if (trackerStats.start_time || trackerStats.end_time) {
        statsHtml += '<div class="timing-info mt-2">';
        if (trackerStats.start_time) {
            const startTime = new Date(trackerStats.start_time).toLocaleString();
            statsHtml += `<small class="text-muted me-3"><i class="fas fa-play me-1"></i>Started: ${startTime}</small>`;
        }
        if (trackerStats.end_time) {
            const endTime = new Date(trackerStats.end_time).toLocaleString();
            statsHtml += `<small class="text-muted me-3"><i class="fas fa-stop me-1"></i>Completed: ${endTime}</small>`;
        }
        if (trackerStats.start_time && trackerStats.end_time) {
            const duration = Math.round((new Date(trackerStats.end_time) - new Date(trackerStats.start_time)) / 1000);
            statsHtml += `<small class="text-muted"><i class="fas fa-clock me-1"></i>Duration: ${formatDuration(duration)}</small>`;
        }
        statsHtml += '</div>';
    }
    
    statsHtml += '</div>';
    return statsHtml;
}
