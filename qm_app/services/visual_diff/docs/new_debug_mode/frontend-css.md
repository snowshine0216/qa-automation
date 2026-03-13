# Debug Mode - Frontend CSS Styles

This document contains the CSS styles for Debug Mode components.

**Related Documents:**
- [Frontend Overview](./frontend-overview.md)
- [Frontend JavaScript](./frontend-js.md)
- [Frontend HTML](./frontend-html.md)
- [Frontend Config](./fontend-config.md)

---

## Table of Contents

1. [Cost Metrics Styles](#cost-metrics-styles)
2. [Debug Mode Section Styles](#debug-mode-section-styles)

---

## Cost Metrics Styles

Add these styles to `debug-mode.css`:

```css
/* debug-mode.css - Cost Metrics Styles */

.cost-metrics-card {
    background: var(--card-bg);
    border-radius: 8px;
    padding: 1.5rem;
    margin-top: 1rem;
    border: 1px solid var(--border-color);
}

.cost-metrics-card h5 {
    color: var(--text-primary);
    margin-bottom: 1rem;
    font-size: 1rem;
}

.metrics-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
    gap: 1rem;
    margin-bottom: 1.5rem;
}

.metric-item {
    background: var(--surface-bg);
    padding: 0.75rem;
    border-radius: 6px;
    text-align: center;
}

.metric-item.highlight {
    background: linear-gradient(135deg, var(--success-light) 0%, var(--surface-bg) 100%);
    border: 1px solid var(--success-color);
}

.metric-label {
    display: block;
    font-size: 0.75rem;
    color: var(--text-secondary);
    margin-bottom: 0.25rem;
}

.metric-value {
    display: block;
    font-size: 1.25rem;
    font-weight: 600;
    color: var(--text-primary);
}

.metric-value.cost {
    color: var(--success-color);
}

.metric-value.model-name {
    font-size: 0.9rem;
    font-family: monospace;
}

/* Token Usage Visualization */
.token-usage {
    margin-bottom: 1rem;
}

.token-usage h6 {
    font-size: 0.85rem;
    color: var(--text-secondary);
    margin-bottom: 0.5rem;
}

.token-bar {
    height: 20px;
    background: var(--surface-bg);
    border-radius: 4px;
    display: flex;
    overflow: hidden;
    margin: 0.5rem 0;
}

.token-segment {
    transition: width 0.3s ease;
}

.token-segment.prompt {
    background: var(--info-color);
}

.token-segment.completion {
    background: var(--success-color);
}

.token-legend {
    display: flex;
    gap: 1rem;
    font-size: 0.75rem;
    color: var(--text-secondary);
    flex-wrap: wrap;
}

.legend-item {
    display: flex;
    align-items: center;
    gap: 0.25rem;
}

.legend-item.prompt i {
    color: var(--info-color);
}

.legend-item.completion i {
    color: var(--success-color);
}

.legend-item.total {
    margin-left: auto;
}

/* Cost Estimate Footer */
.cost-estimate {
    display: flex;
    justify-content: space-between;
    padding: 0.5rem 0;
    border-top: 1px solid var(--border-color);
    margin-top: 0.5rem;
}

.cost-value {
    font-weight: 600;
    color: var(--success-color);
}

/* Report List Cost Column */
.cost-column {
    text-align: right;
    white-space: nowrap;
}

.cost-badge {
    display: inline-block;
    padding: 0.25rem 0.5rem;
    background: var(--success-light);
    color: var(--success-color);
    border-radius: 4px;
    font-weight: 600;
    font-size: 0.85rem;
}

.cost-column small {
    display: block;
    margin-top: 0.25rem;
    font-size: 0.75rem;
}
```

---

## Debug Mode Section Styles

Additional styles for the Debug Mode form section:

```css
/* debug-mode.css - Debug Mode Section Styles */

/* Debug Mode Alert */
#debugModeSection .alert-info {
    background: linear-gradient(135deg, var(--info-light) 0%, var(--surface-bg) 100%);
    border: 1px solid var(--info-color);
    border-left: 4px solid var(--info-color);
}

#debugModeSection .alert-info i.fa-bug {
    color: var(--info-color);
}

/* URL Input Groups */
#debugModeSection .input-group {
    margin-bottom: 0.5rem;
}

#debugModeSection .input-group-text {
    min-width: 40px;
    justify-content: center;
}

/* URL Status Indicators */
#debugModeSection .input-group-text:last-child {
    min-width: 35px;
    padding: 0.375rem 0.5rem;
}

#debugModeSection .input-group-text .fa-spinner {
    color: var(--info-color);
}

#debugModeSection .input-group-text .fa-check-circle {
    color: var(--success-color);
}

#debugModeSection .input-group-text .fa-times-circle {
    color: var(--danger-color);
}

/* Validation Message */
#debugValidationMessage {
    border-left: 4px solid var(--warning-color);
}

/* Reference Dropzone (Debug Mode) */
#debugReferenceDropzone {
    border: 2px dashed var(--border-color);
    border-radius: 8px;
    padding: 2rem;
    text-align: center;
    cursor: pointer;
    transition: all 0.2s ease;
    background: var(--surface-bg);
}

#debugReferenceDropzone:hover {
    border-color: var(--primary-color);
    background: var(--primary-light);
}

#debugReferenceDropzone i {
    font-size: 2rem;
    color: var(--text-secondary);
    margin-bottom: 0.5rem;
    display: block;
}

#debugReferenceDropzone span {
    color: var(--text-secondary);
    font-size: 0.9rem;
}

/* Reference Image Previews */
#debugReferencePreviews {
    display: flex;
    flex-wrap: wrap;
    gap: 0.5rem;
    margin-top: 1rem;
}

#debugReferencePreviews .preview-item {
    position: relative;
    width: 80px;
    height: 80px;
    border-radius: 6px;
    overflow: hidden;
    border: 1px solid var(--border-color);
}

#debugReferencePreviews .preview-item img {
    width: 100%;
    height: 100%;
    object-fit: cover;
}

#debugReferencePreviews .preview-item .remove-btn {
    position: absolute;
    top: -8px;
    right: -8px;
    width: 20px;
    height: 20px;
    border-radius: 50%;
    background: var(--danger-color);
    color: white;
    border: none;
    font-size: 0.7rem;
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: center;
}

/* Vision Model Selector */
#debugVisionModel {
    font-family: monospace;
}

/* Debug Metrics Container */
#debugMetricsContainer {
    margin-top: 1.5rem;
}

/* Mode Section Cards */
#debugModeSection .card {
    border: 1px solid var(--border-color);
    border-radius: 8px;
    overflow: hidden;
}

#debugModeSection .card-header {
    background: var(--surface-bg);
    border-bottom: 1px solid var(--border-color);
    padding: 0.75rem 1rem;
}

#debugModeSection .card-header h6 {
    margin: 0;
    font-weight: 600;
    color: var(--text-primary);
}

#debugModeSection .card-header small {
    display: block;
    margin-top: 0.25rem;
}

#debugModeSection .card-body {
    padding: 1.25rem;
}
```

---

## CSS Variables Reference

Ensure these CSS variables are defined in your main stylesheet:

```css
:root {
    /* Colors */
    --primary-color: #007bff;
    --primary-light: rgba(0, 123, 255, 0.1);
    --success-color: #28a745;
    --success-light: rgba(40, 167, 69, 0.1);
    --danger-color: #dc3545;
    --warning-color: #ffc107;
    --info-color: #17a2b8;
    --info-light: rgba(23, 162, 184, 0.1);
    
    /* Backgrounds */
    --card-bg: #ffffff;
    --surface-bg: #f8f9fa;
    --border-color: #dee2e6;
    
    /* Text */
    --text-primary: #212529;
    --text-secondary: #6c757d;
}

/* Dark mode overrides */
[data-theme="dark"] {
    --card-bg: #1e1e1e;
    --surface-bg: #2d2d2d;
    --border-color: #404040;
    --text-primary: #e0e0e0;
    --text-secondary: #a0a0a0;
}
```
