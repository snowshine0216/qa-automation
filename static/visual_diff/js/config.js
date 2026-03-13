/**
 * Visual Diff Analysis Configuration
 * Centralized configuration for the visual diff analysis module
 */

export const CONFIG = {
    // Polling configuration
    polling: {
        interval: 2000,        // Poll every 2 seconds
        maxRetries: 100,       // Maximum number of polling attempts
        timeout: 30000         // Request timeout in milliseconds
    },

    // Pagination configuration
    pagination: {
        defaultItemsPerPage: 10,
        options: [10, 25, 50, 100],
        maxPageButtons: 5      // Maximum number of page buttons to show
    },

    // Image configuration
    images: {
        maxHeight: '400px',
        lazyLoadThreshold: 0.1,  // Intersection observer threshold
        placeholderColor: '#f0f0f0',
        errorPlaceholder: '/static/visual_diff/images/error-placeholder.png'
    },

    // API endpoints (from visual_diff_urls.py at /visual-diff/)
    api: {
        endpoints: {
            // Analysis endpoints
            startAnalysis: '/visual-diff/api/analyze/',                     // POST - Start new analysis
            taskStatus: (taskId) => `/visual-diff/task-status/${taskId}/`,  // GET - Poll task status
            
            // Report history endpoints
            reportList: '/visual-diff/api/reports/',                        // GET - List all reports with pagination
            reportDetail: (reportId) => `/visual-diff/api/reports/${reportId}/`,  // GET - Get detailed report
            
            // Reference image endpoints (unchanged - used by both Feature Change and Debug modes)
            uploadReferenceImages: '/visual-diff/api/reference-images/',    // POST - Upload reference images
            deleteReferenceImages: '/visual-diff/api/reference-images/',    // DELETE - Delete session images
            
            // Debug mode endpoint (NEW)
            debugAnalyze: '/visual-diff/api/debug-analyze/',                // POST - Start debug analysis with URL inputs
            
            // Utility endpoints
            imageProxy: '/visual-diff/image-proxy/'                         // GET - Image proxy for CORS bypass
        }
    },

    // UI configuration
    ui: {
        animationDuration: 300,  // milliseconds
        consoleMaxEntries: 100,
        progressUpdateInterval: 500  // milliseconds
    },

    // Test status classes
    statusClasses: {
        passed: 'success',
        failed: 'danger',
        warning: 'warning',
        skipped: 'secondary'
    },

    // Debug mode configuration (NEW)
    debug: {
        maxReferenceImages: 5,
        allowedImageTypes: ['image/png', 'image/jpeg', 'image/gif'],
        urlValidationDebounceMs: 500,  // Debounce time for URL validation
        urlLoadTimeoutMs: 5000,        // Timeout for image URL accessibility check
        sessionPrefix: 'debug-'
    }
};

export default CONFIG;
