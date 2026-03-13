/**
 * ABA Report Scripts - Main Entry Point
 * Modular and refactored version
 */

import { initializeSectionToggle } from './components/section-toggle.js';
import { initializeOwnerFilter } from './components/owner-filter.js';
import { initializeModalHandlers, initializeGoToTopButtons } from './components/modal-handler.js';
import { initializeNewFailureHighlighting } from './components/failure-highlight.js';
import { initializeOsStatsColumnMerging } from './components/table-manager.js';

/**
 * Initialize all report functionality
 */
function initializeReportScripts() {
    // Initialize collapsible sections
    initializeSectionToggle();
    
    // Initialize owner filter
    initializeOwnerFilter();
    
    // Initialize modal handlers
    initializeModalHandlers();
    
    // Initialize go to top buttons
    initializeGoToTopButtons();
    
    // Initialize new failure highlighting
    initializeNewFailureHighlighting();
    
    // Initialize OS/Stats column merging
    initializeOsStatsColumnMerging();
    
    console.log('ABA Report Scripts initialized');
}

// Initialize when DOM is loaded
document.addEventListener("DOMContentLoaded", initializeReportScripts);

