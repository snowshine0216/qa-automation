# Debug Mode - Frontend Configuration

This document covers the configuration updates needed for Debug Mode implementation.

**Related Documents:**
- [Frontend Overview](./frontend-overview.md)
- [Frontend JavaScript 1](./frontend-js-part1.md)
- [Frontend JavaScript 2](./frontend-js-part2.md)
- [Frontend HTML](./frontend-html.md)
- [Frontend CSS](./frontend-css.md)

---

## Table of Contents

1. [Webpack Configuration](#webpack-configuration)
2. [Config.js Updates](#configjs-updates)

---

## Webpack Configuration

> **Important**: New JavaScript and CSS files must be added to the webpack configuration to be bundled properly.

The following entries have been added to `webpack.config.js` for Debug Mode support:

### JavaScript Modules

```javascript
// webpack.config.js - Visual Diff section (lines ~20-47)

module.exports = {
    entry: {
        // Phase 2 - Modular main entry points
        'visual-diff/main': './static/visual_diff/js/main.js',
        'visual-diff/reports': './static/visual_diff/js/reports.js',
        'visual-diff/analysis-mode': './static/visual_diff/js/analysis-mode.js',  // NEW: Analysis mode handler
        
        // Visual Diff utilities
        'visual-diff/validation': './static/visual_diff/js/utils/validation.js',
        'visual-diff/helpers': './static/visual_diff/js/utils/helpers.js',           // NEW: Helper utilities
        'visual-diff/toast': './static/visual_diff/js/utils/toast.js',               // NEW: Toast notifications
        'visual-diff/pagination': './static/visual_diff/js/utils/pagination.js',     // NEW: Pagination utilities
        'visual-diff/report-detail': './static/visual_diff/js/report-detail.js',
        
        // Visual Diff components (NEW section)
        'visual-diff/components/reference-url-input': './static/visual_diff/js/components/reference-url-input.js',
        'visual-diff/components/image-viewer': './static/visual_diff/js/components/image-viewer.js',
        'visual-diff/components/lazy-image-loader': './static/visual_diff/js/components/lazy-image-loader.js',
        'visual-diff/components/progress-tracker': './static/visual_diff/js/components/progress-tracker.js',
        'visual-diff/components/report-renderer': './static/visual_diff/js/components/report-renderer.js',
        'visual-diff/components/test-details-modal': './static/visual_diff/js/components/test-details-modal.js',
        
        // Visual Diff services (NEW section)
        'visual-diff/services/visual-diff-api': './static/visual_diff/js/services/visual-diff-api.js',
        'visual-diff/services/polling-service': './static/visual_diff/js/services/polling-service.js',
        'visual-diff/services/task-service': './static/visual_diff/js/services/task-service.js',
        
        // Visual Diff config (NEW)
        'visual-diff/config': './static/visual_diff/js/config.js',
        
        // Other entries...
    },
    // ... rest of config
};
```

### CSS Styles

```javascript
// CSS bundles section (lines ~52-58)
entry: {
    // ... other CSS entries
    'visual-diff/analysis': './static/visual_diff/css/analysis.css',
    'visual-diff/report': './static/visual_diff/css/report.css',
    'visual-diff/reports-styles': './static/visual_diff/css/reports.css',
    'visual-diff/debug-mode-styles': './static/visual_diff/css/debug-mode.css',  // NEW: Debug mode styles
    // ... other CSS entries
}
```

### File Organization

All Visual Diff modules are organized into:

1. **Main entry points** - Core application logic
   - `main.js` - Main application initialization
   - `reports.js` - Reports list page
   - `analysis-mode.js` - Analysis mode handler (Feature Change & Debug)
   - `report-detail.js` - Individual report detail page

2. **Utilities** (`js/utils/`)
   - `validation.js` - Input validation utilities
   - `helpers.js` - General helper functions
   - `toast.js` - Toast notification system
   - `pagination.js` - Pagination logic

3. **Components** (`js/components/`)
   - `reference-url-input.js` - Reusable reference URL input component
   - `image-viewer.js` - Image comparison viewer
   - `lazy-image-loader.js` - Lazy loading images
   - `progress-tracker.js` - Analysis progress tracking
   - `report-renderer.js` - Report rendering logic
   - `test-details-modal.js` - Test details modal

4. **Services** (`js/services/`)
   - `visual-diff-api.js` - API client for Visual Diff endpoints
   - `polling-service.js` - Task status polling service
   - `task-service.js` - Task management service

5. **Configuration** (`js/config.js`)
   - Centralized configuration including debug mode settings

### Build Commands

After modifying webpack configuration, rebuild the assets:

```bash
# Development build with watch mode
npm run build:dev

# Production build with optimization
npm run build:prod

# Quick build (no watch)
npm run build
```

### Django Template Integration

Load the bundled assets in your templates using the `webpack_js` and `webpack_css` tags:

```django
{% load webpack_tags %}

{# Load CSS bundles #}
{% webpack_css 'visual-diff/debug-mode-styles' %}

{# Load JavaScript modules #}
{% webpack_js 'visual-diff/config' %}
{% webpack_js 'visual-diff/analysis-mode' %}
{% webpack_js 'visual-diff/components/reference-url-input' %}
```

---

## Config.js Updates

Following the [frontend conventions](.cursor/rules/frontend-conventions.mdc), the `config.js` file should be updated with the new debug endpoint:

```javascript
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
```

### Key Changes Summary

1. **Added `debugAnalyze` endpoint**: `/visual-diff/api/debug-analyze/`
2. **Reference image endpoints remain unchanged** (used for both Feature Change and Debug modes)
3. **Added `debug` configuration section** for debug mode specific settings:
   - `maxReferenceImages`: Maximum number of reference images allowed
   - `allowedImageTypes`: Accepted image MIME types
   - `urlValidationDebounceMs`: Debounce time for URL validation (500ms)
   - `urlLoadTimeoutMs`: Timeout for image URL accessibility check (5000ms)
   - `sessionPrefix`: Prefix for debug session IDs
