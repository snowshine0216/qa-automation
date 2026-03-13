# Debug Mode - JavaScript Implementation

## Table of Contents

1. [Analysis Mode Manager Extensions](./frontend-js-part1.md)
2. [New Utility Files](./frontend-js-part1.md)
   - [helpers.js](./frontend-js-part1.md)
   - [validation.js](./frontend-js-part1.md)
3. [Form Validation](#form-validation)
4. [Cost Metrics Display](#cost-metrics-display)
5. [Report History Integration](#report-history-integration)

---

## Back to Overview

← [Frontend Overview](./frontend-overview.md)
---

## Form Validation

> **Note**: Phase 1 only validates URL inputs. File upload validation will be added in Phase 2.

### Usage in AnalysisModeManager

The validation functions from `validation.js` are used by `AnalysisModeManager`:

```javascript
// In analysis-mode.js
import { validateDebugUrls, validateDebugForm, testImageLoad, updateUrlStatus } from './utils/validation.js';

// Real-time validation (as user types)
validateDebugMode() {
    const result = validateDebugUrls(this.debugUrls, this.debugUrlValidation);
    // Update UI based on result.valid
}

// Pre-submission validation
async handleSubmit() {
    const formData = this.getFormData();
    const validation = validateDebugForm(formData);
    
    if (!validation.valid) {
        showToast(validation.errors[0], 'error');
        return;
    }
    
    // Proceed with API call...
}
```

### Validation Functions Summary

All validation logic is centralized in `validation.js`:

| Function | Purpose | When Used |
|----------|---------|-----------|
| `testImageLoad(url, timeout)` | Check if image URL is loadable | Real-time URL validation |
| `tryHeadRequest(url)` | Fallback for CORS-restricted images | Called by testImageLoad |
| `updateUrlStatus(element, status, msg)` | Update status indicator UI | After URL validation |
| `validateDebugUrls(urls, state)` | Validate URL combination with state | Real-time form validation |
| `validateDebugForm(formData)` | Validate form data before submit | Pre-submission validation |
| `isValidUrlFormat(url)` | Check URL format (http/https) | Used by other validators |

---

## Cost Metrics Display

### Display Requirements

Cost metrics are **shown by default** for **all analysis modes** (standard, regression, feature_change, debug) in:
1. **Report Overview/List**: Each report shows its aggregated cost metrics
2. **Report Details**: Detailed cost breakdown at report and test analysis levels

### Report List View (Cost Metrics Visible by Default)

> **File**: `static/visual_diff/js/reports.js`
> **Class**: `ReportHistoryManager`
> **Method**: `createReportRow(report)` (update existing method, lines 136-203)

The existing `createReportRow` method in `ReportHistoryManager` should be updated to display cost metrics. This is **NOT a new file** - it's an update to the existing `reports.js`.

#### Current Code Location

```
static/visual_diff/js/
├── reports.js              <-- Update this file
│   └── ReportHistoryManager.createReportRow()  <-- Update this method
├── utils/
│   └── helpers.js          <-- Import formatTime from here
```

#### Integration: Update `createReportRow` in `reports.js`

```javascript
// In reports.js - ReportHistoryManager class
import { formatTime } from './utils/helpers.js';  // Add to imports

/**
 * Create a table row for a report (UPDATED with cost metrics)
 * @param {Object} report - Report data
 * @returns {HTMLTableRowElement}
 */
createReportRow(report) {
    const row = document.createElement('tr');
    
    // Existing date formatting
    const date = new Date(report.analyzed_at).toLocaleString('en-US', {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
    });
    
    // Existing mode badge code
    const modeColors = {
        standard: 'secondary',
        regression: 'danger',
        feature_change: 'primary',
        debug: 'warning'  // NEW: Add debug mode color
    };
    const modeIcons = {
        standard: 'fa-check-circle',
        regression: 'fa-exclamation-triangle',
        feature_change: 'fa-pencil-alt',
        debug: 'fa-bug'  // NEW: Add debug mode icon
    };
    const modeColor = modeColors[report.analysis_mode] || 'secondary';
    const modeIcon = modeIcons[report.analysis_mode] || 'fa-circle';
    
    // NEW: Cost metrics extraction
    const costMetrics = report.cost_metrics || {};
    const costDisplay = costMetrics.estimated_cost_usd 
        ? `$${costMetrics.estimated_cost_usd.toFixed(4)}`
        : '-';
    const timeDisplay = formatTime(costMetrics.response_time_ms);
    
    row.innerHTML = `
        <td>${date}</td>
        <td>
            <span class="jenkins-url" title="${this.escapeHtml(report.jenkins_url || '')}">
                ${this.escapeHtml(report.jenkins_url || 'Debug Mode')}
            </span>
        </td>
        <td><code>${this.escapeHtml(report.vision_model)}</code></td>
        <td>
            <span class="badge bg-${modeColor}">
                <i class="fas ${modeIcon}"></i>
                ${this.escapeHtml(report.analysis_mode_display || report.analysis_mode)}
            </span>
            ${report.has_feature_context ? '<i class="fas fa-image text-info ms-1" title="Has reference images"></i>' : ''}
        </td>
        <td>${report.total_tests}</td>
        <td class="failed">${report.failed_tests}</td>
        <td class="passed">${report.passed_tests}</td>
        <td class="review">${report.needs_review_tests}</td>
        <!-- NEW: Cost Metrics Column -->
        <td class="cost-column">
            <span class="cost-badge" title="Estimated cost for this analysis">
                ${costDisplay}
            </span>
            <small class="text-muted d-block">
                ${timeDisplay}
            </small>
        </td>
        <td>
            <div class="btn-group" role="group">
                <button type="button" class="btn btn-sm btn-primary view-report-btn" 
                        data-report-id="${report.id}">
                    <i class="fas fa-eye"></i> View
                </button>
                <button type="button" class="btn btn-sm btn-secondary reanalyze-btn" 
                        data-jenkins-url="${this.escapeHtml(report.jenkins_url || '')}"
                        data-vision-model="${this.escapeHtml(report.vision_model)}">
                    <i class="fas fa-redo"></i> Re-analyze
                </button>
            </div>
        </td>
    `;
    
    // Event listeners (existing)
    const viewBtn = row.querySelector('.view-report-btn');
    viewBtn?.addEventListener('click', () => this.viewReport(report.id));
    
    const reanalyzeBtn = row.querySelector('.reanalyze-btn');
    reanalyzeBtn?.addEventListener('click', () => this.reanalyze(report.jenkins_url, report.vision_model));
    
    return row;
}
```

#### HTML Table Header Update Required

The table header in `reports.html` must also be updated to include the new Cost column:

```html
<!-- In templates/visual_diff/reports.html -->
<thead>
    <tr>
        <th>Date</th>
        <th>Jenkins URL</th>
        <th>Model</th>
        <th>Mode</th>
        <th>Total</th>
        <th>Failed</th>
        <th>Passed</th>
        <th>Review</th>
        <th>Cost</th>  <!-- NEW column -->
        <th>Actions</th>
    </tr>
</thead>
```

Also update `colspan` in loading/empty states from `8` to `9`:
- `showLoadingState()`: `colspan="9"`
- `showEmptyState()`: `colspan="9"`

### Report Detail View (Cost Metrics Component)

> **File**: `static/visual_diff/js/report-detail.js`
> **Class**: Add `CostMetricsDisplay` class to this file
> **Integration**: Call from `ReportDetailManager.renderAnalysisModeInfo()`

The `CostMetricsDisplay` class should be added to `report-detail.js` and used by `ReportDetailManager` to display cost metrics when viewing a report.

#### Current Code Location

```
static/visual_diff/js/
├── report-detail.js        <-- Add CostMetricsDisplay class here
│   └── ReportDetailManager
│       ├── renderAnalysisModeInfo()  <-- Call renderCostMetrics() from here
│       └── renderCostMetrics()       <-- NEW method to add
├── utils/
│   └── helpers.js          <-- Import formatTime, formatModel, calcPercent
```

#### Integration: Update `report-detail.js`

```javascript
// In report-detail.js - add imports at top
import CONFIG from './config.js';
import { formatTime, formatModel, calcPercent } from './utils/helpers.js';  // NEW import

/**
 * Cost Metrics Display Component
 * Renders cost metrics card for report and test-level views
 */
class CostMetricsDisplay {
    constructor(containerId) {
        this.container = document.getElementById(containerId);
    }
    
    /**
     * Render cost metrics from analysis report
     * @param {Object} metrics - Cost metrics from API (cost_metrics field)
     */
    render(metrics) {
        if (!this.container || !metrics) return;
        
        this.container.innerHTML = `
            <div class="cost-metrics-card">
                <h5><i class="fas fa-chart-line"></i> Cost Metrics</h5>
                
                <div class="metrics-grid">
                    <div class="metric-item">
                        <span class="metric-label">Test Count</span>
                        <span class="metric-value">${metrics.test_count || 1}</span>
                    </div>
                    
                    <div class="metric-item">
                        <span class="metric-label">Response Time</span>
                        <span class="metric-value">${formatTime(metrics.response_time_ms)}</span>
                    </div>
                    
                    <div class="metric-item">
                        <span class="metric-label">Model</span>
                        <span class="metric-value model-name">${formatModel(metrics.model_used)}</span>
                    </div>
                    
                    <div class="metric-item highlight">
                        <span class="metric-label">Estimated Cost</span>
                        <span class="metric-value cost">$${(metrics.estimated_cost_usd || 0).toFixed(6)}</span>
                    </div>
                </div>
                
                <div class="token-usage">
                    <h6>Token Usage</h6>
                    <div class="token-bar">
                        <div class="token-segment prompt" 
                             style="width: ${calcPercent(metrics.prompt_tokens, metrics.total_tokens)}%"
                             title="Prompt: ${metrics.prompt_tokens} tokens">
                        </div>
                        <div class="token-segment completion" 
                             style="width: ${calcPercent(metrics.completion_tokens, metrics.total_tokens)}%"
                             title="Completion: ${metrics.completion_tokens} tokens">
                        </div>
                    </div>
                    <div class="token-legend">
                        <span class="legend-item prompt">
                            <i class="fas fa-square"></i> Prompt: ${metrics.prompt_tokens?.toLocaleString() || 0}
                        </span>
                        <span class="legend-item completion">
                            <i class="fas fa-square"></i> Completion: ${metrics.completion_tokens?.toLocaleString() || 0}
                        </span>
                        <span class="legend-item total">
                            <strong>Total: ${metrics.total_tokens?.toLocaleString() || 0}</strong>
                        </span>
                    </div>
                </div>
            </div>
        `;
    }
}

class ReportDetailManager {
    // ... existing constructor and methods ...
    
    /**
     * Render analysis mode badge and feature context
     * @param {Object} data - Report data from API
     */
    renderAnalysisModeInfo(data) {
        // Existing badge update code...
        const badge = document.getElementById('analysisModesBadge');
        if (badge) {
            badge.className = `badge bg-${data.analysis_mode} fs-6`;
            badge.innerHTML = `
                <i class="fas ${this.getModeIcon(data.analysis_mode)}"></i>
                ${data.analysis_mode_display || data.analysis_mode}
            `;
        }
        
        // Render feature context if present (existing)
        if (data.feature_context) {
            this.renderFeatureContext(data.feature_context);
        }
        
        // NEW: Render cost metrics (for all analysis modes)
        this.renderCostMetrics(data);
    }
    
    /**
     * NEW: Render cost metrics for report and test levels
     * @param {Object} data - Report data from API
     */
    renderCostMetrics(data) {
        // Report-level cost metrics (always shown if available)
        if (data.cost_metrics) {
            const reportCostDisplay = new CostMetricsDisplay('reportCostMetrics');
            reportCostDisplay.render(data.cost_metrics);
        }
        
        // Test-level cost metrics (in expandable sections)
        if (data.test_analyses) {
            data.test_analyses.forEach((test, index) => {
                if (test.cost_metrics) {
                    const testCostDisplay = new CostMetricsDisplay(`testCostMetrics-${index}`);
                    testCostDisplay.render(test.cost_metrics);
                }
            });
        }
    }
    
    // ... continue with existing getModeIcon, renderFeatureContext, etc. ...
}
```

#### HTML Container Requirements

Add the following container to the report detail template to display report-level cost metrics:

```html
<!-- In templates/visual_diff/report_detail.html or main template -->
<!-- Add after analysis mode badge section -->
<div id="reportCostMetrics" class="mt-3">
    <!-- CostMetricsDisplay will render here -->
</div>

<!-- For test-level cost metrics, add in each test card: -->
<div id="testCostMetrics-${index}" class="mt-2">
    <!-- Test-level CostMetricsDisplay will render here -->
</div>
```

#### Integration Flow

```
User clicks "View Report" in reports.js
    ↓
ReportDetailManager.loadReportFromUrl()
    ↓
ReportDetailManager.loadReportFromApi(reportId)
    ↓
ReportDetailManager.renderAnalysisModeInfo(data)  <-- UPDATE THIS
    ├── renderFeatureContext() (existing)
    └── renderCostMetrics(data)  <-- NEW call
        ├── CostMetricsDisplay('reportCostMetrics').render()
        └── For each test: CostMetricsDisplay('testCostMetrics-N').render()
```



---

## Report History Integration

> **File**: `static/visual_diff/js/reports.js`
> **Class**: `ReportHistoryManager`
> **Methods**: Add `handleViewDebugReport()` and integrate with `viewReport()` method

When users view a debug mode report from the report history list, the application needs to:
1. Store report data for page navigation
2. Navigate to the analysis page with the report ID
3. On page load, restore the debug context and display metrics

### File Location & Integration

```
static/visual_diff/js/
├── reports.js                      <-- Update this file
│   └── ReportHistoryManager
│       ├── viewReport(reportId)    <-- UPDATE: Call handleViewDebugReport for debug mode
│       └── handleViewDebugReport() <-- NEW: Add this method
├── analysis.js                     <-- Update this file
│   └── AnalysisPageManager (or main init)
│       └── initFromHistory()       <-- NEW: Call loadDebugReportFromHistory on page load
└── utils/
    └── helpers.js                  <-- Import CostMetricsDisplay if needed
```

### Updated Report View Button Handler

```javascript
// In reports.js - ReportHistoryManager class

class ReportHistoryManager {
    // ... existing methods ...
    
    /**
     * Handle view report button click (UPDATE existing method)
     * @param {string} reportId - Report ID to view
     */
    async viewReport(reportId) {
        try {
            // Fetch report data first to check mode
            const response = await fetch(`/visual-diff/api/reports/${reportId}/`);
            const reportData = await response.json();
            
            // If debug mode, use special handler
            if (reportData.analysis_mode === 'debug') {
                this.handleViewDebugReport(reportData);
                return;
            }
            
            // Standard navigation for other modes
            window.location.href = `/visual-diff/report/${reportId}/`;
        } catch (error) {
            console.error('Failed to load report:', error);
            showToast('Failed to load report', 'error');
        }
    }
    
    /**
     * When viewing a debug mode report from history,
     * store context and navigate to analysis page
     * @param {Object} reportData - Full report data from API
     */
    handleViewDebugReport(reportData) {
        // Store in sessionStorage for page reload
        sessionStorage.setItem('viewReportData', JSON.stringify(reportData));
        
        // Navigate to analysis page with report_id
        window.location.href = `/visual-diff/?report_id=${reportData.id}`;
    }
}
```

### Page Load Handler (in analysis.js)

```javascript
// In analysis.js or main page initialization

/**
 * Check for and load debug report from history on page load
 * Called during page initialization
 */
function initFromHistory() {
    const storedData = sessionStorage.getItem('viewReportData');
    if (!storedData) return;
    
    try {
        const reportData = JSON.parse(storedData);
        
        // Clear storage to prevent reload loops
        sessionStorage.removeItem('viewReportData');
        
        // Only handle debug mode reports
        if (reportData.analysis_mode === 'debug') {
            loadDebugReportFromHistory(reportData);
        }
    } catch (error) {
        console.error('Failed to parse stored report data:', error);
        sessionStorage.removeItem('viewReportData');
    }
}

/**
 * Load debug report on page load
 * Restores form state and displays previous analysis results
 * @param {Object} reportData - Report data from sessionStorage
 */
function loadDebugReportFromHistory(reportData) {
    // Set form to debug mode
    if (window.analysisModeManager) {
        analysisModeManager.setFormData({
            analysis_mode: 'debug',
            debug_context: reportData.feature_context  // Stored in feature_context field
        });
    }
    
    // Display cost metrics if available
    if (reportData.cost_metrics) {
        const costDisplay = new CostMetricsDisplay('debugMetricsContainer');
        costDisplay.render(reportData.cost_metrics);
    }
    
    // Enable re-analysis button
    const startBtn = document.getElementById('startAnalysisBtn');
    if (startBtn) {
        startBtn.textContent = 'Re-run Analysis';
    }
    
    // Optionally display previous results
    if (reportData.test_analyses && reportData.test_analyses.length > 0) {
        // Display previous analysis results in results container
        displayPreviousResults(reportData);
    }
}

// Call on DOM ready
document.addEventListener('DOMContentLoaded', () => {
    // ... other initialization ...
    initFromHistory();
});
```

### Integration Flow

```
User clicks "View" on debug report in reports.js
    ↓
ReportHistoryManager.viewReport(reportId)
    ↓
Fetch report data, check analysis_mode === 'debug'
    ↓
ReportHistoryManager.handleViewDebugReport(reportData)
    ├── Store in sessionStorage
    └── Navigate to /visual-diff/?report_id=XXX
    
Page loads (analysis.js)
    ↓
initFromHistory()
    ├── Check sessionStorage for viewReportData
    └── loadDebugReportFromHistory(reportData)
        ├── analysisModeManager.setFormData() - restore debug mode form
        ├── CostMetricsDisplay.render() - show cost metrics
        └── Update button text to "Re-run Analysis"
```

### HTML Container Requirements

Add the following container to the analysis page template for debug cost metrics:

```html
<!-- In templates/visual_diff/analysis.html -->
<!-- Add inside debug mode panel -->
<div id="debugMetricsContainer" class="mt-3">
    <!-- CostMetricsDisplay will render here when viewing history -->
</div>
```

---

## Document History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2025-12-17 | AI Assistant | Split from frontend-1.md |
| 1.1 | 2025-12-17 | AI Assistant | Enhanced with utility extraction: `generateSessionId`, `readFileAsDataUri`, `getCsrfToken`, `truncate` moved to `helpers.js`. Unified session ID generation for feature_change and debug modes. Added extraction summary table. |
| 1.2 | 2025-12-17 | AI Assistant | Consolidated validation logic: removed duplicate `DebugValidation` object, integrated `validateDebugForm()` and `isValidUrlFormat()` into `validation.js`. Added validation functions summary table. |
| 1.3 | 2025-12-17 | AI Assistant | Clarified Report List integration: cost metrics should be added to existing `ReportHistoryManager.createReportRow()` in `reports.js`. Added file location, code integration details, and HTML header update requirements. |
| 1.4 | 2025-12-17 | AI Assistant | Clarified Report Detail View: `CostMetricsDisplay` class should be added to `report-detail.js`. Added `renderCostMetrics()` method to `ReportDetailManager`. Added HTML container requirements and integration flow diagram. |
