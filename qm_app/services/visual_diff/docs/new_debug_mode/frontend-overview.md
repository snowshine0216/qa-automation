# Debug Mode - Frontend Design Overview

## Table of Contents

1. [Overview](#overview)
2. [UI Components](./frontend-html.md)
3. [File Changes](#file-changes)
4. [Analysis Mode Manager](./frontend-js-part1.md#analysis-mode-manager-extensions)
5. [Validation Utilities](./frontend-js-part2.md#form-validation)
6. [Cost Metrics Display](./frontend-js-part2.md#cost-metrics-display)
7. [Report History Integration](./frontend-js-part2.md#report-history-integration)
8. [CSS Styles](./frontend-css.md)
9. [Config Updates](./fontend-config.md)
10. [Implementation Checklist](#implementation-checklist)

---

## Document Structure

This frontend design has been split into multiple documents for better organization:

| Document | Description |
|----------|-------------|
| [frontend-overview.md](./frontend-overview.md) | This document - Overview, file changes, and implementation checklist |
| [frontend-js.md](./frontend-js.md) | JavaScript implementation - Analysis Mode Manager, Utils, Validation |
| [frontend-html.md](./frontend-html.md) | HTML template updates for debug mode section |
| [frontend-css.md](./frontend-css.md) | CSS styles for debug mode and cost metrics |
| [fontend-config.md](./fontend-config.md) | Configuration updates (config.js, webpack) |

---

## Overview

This document details the frontend implementation for Debug Mode, which allows users to:
- Upload images directly (baseline, actual, mismatch, reference)
- Skip Jenkins URL requirement
- View detailed cost/performance metrics
- Re-run analysis on previously uploaded images

### Key Differences from Feature Change Mode

| Aspect | Feature Change Mode | Debug Mode |
|--------|-------------------|------------|
| Jenkins URL | Required | **Hidden/Optional** |
| Image Inputs | Reference images (file upload) | **URL text inputs for baseline, actual, mismatch** |
| Image Types | Reference only | **baseline, actual, mismatch via URL; reference via existing uploader** |
| Validation | Jenkins URL required | **Image URL combination required** |
| Cost Display | Shown by default | Shown by default |

> **Note**: Cost metrics are now displayed by default for **all analysis modes** (standard, regression, feature_change, debug) in both report list and report detail views.

### Phase 1 Scope (URL-Only)

**Important**: Phase 1 implementation supports **URL input only** for baseline/actual/mismatch images. File upload support will be added in Phase 2.

- **Debug Images**: Text input fields for image URLs (baseline, actual, mismatch)
- **Reference Images**: Reuses the existing reference image upload component from Feature Change mode
- **Reference Image API**: Uses existing `/visual-diff/api/reference-images/` endpoint (not changed)

---

## UI Components

### Debug Mode Form Layout (Phase 1: URL Input)

```
┌─────────────────────────────────────────────────────────────────────┐
│  Visual Diff Analysis                                                │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│  Analysis Mode: [Standard ▼] [Regression] [Feature Change] [Debug] │
│  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━│
│                                                                     │
│  ┌─────────────────────────────────────────────────────────────────┐
│  │  🔧 DEBUG MODE                                                  │
│  │  Enter image URLs directly for analysis without Jenkins.        │
│  └─────────────────────────────────────────────────────────────────┘
│                                                                     │
│  ┏━━━━━━━━━━━━━━━ Image URLs (Required) ━━━━━━━━━━━━━━━┓            │
│  ┃                                                     ┃            │
│  ┃  Option A: Baseline + Actual URLs                   ┃            │
│  ┃  ┌───────────────────────────────────────────────┐  ┃            │
│  ┃  │ Baseline URL: [https://example.com/base.png ] │  ┃            │
│  ┃  └───────────────────────────────────────────────┘  ┃            │
│  ┃  ┌───────────────────────────────────────────────┐  ┃            │
│  ┃  │ Actual URL:   [https://example.com/actual.png]│  ┃            │
│  ┃  └───────────────────────────────────────────────┘  ┃            │
│  ┃                                                     ┃            │
│  ┃  ━━━━━━━━━━━━━━━━━━ OR ━━━━━━━━━━━━━━━━━━━          ┃            │
│  ┃                                                     ┃            │
│  ┃  Option B: Mismatch URL                             ┃            │
│  ┃  ┌───────────────────────────────────────────────┐  ┃            │
│  ┃  │ Mismatch URL: [https://example.com/diff.png ] │  ┃            │
│  ┃  └───────────────────────────────────────────────┘  ┃            │
│  ┃                                                     ┃            │
│  ┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛            │
│                                                                     │
│  ┌─────────────── Optional: Feature Context ─────────┐              │
│  │  (Reuses existing Feature Change mode components) │              │
│  │                                                   │              │
│  │  Reference Images (for additional context)        │              │
│  │  ┌───────┐ ┌───────┐ ┌───────┐                    │              │
│  │  │ Ref 1 │ │ Ref 2 │ │ [+]   │  ← File Upload     │              │
│  │  └───────┘ └───────┘ └───────┘                    │              │
│  │                                                   │              │
│  │  Expected Changes Description: (Optional)         │              │
│  │  ┌─────────────────────────────────────────────┐  │              │
│  │  │                                             │  │              │
│  │  └─────────────────────────────────────────────┘  │              │
│  └───────────────────────────────────────────────────┘              │
│                                                                     │
│  Test Name: [Debug Analysis________________________]                │
│                                                                     │
│  Vision Model: [openai/gpt-5.1-codex-mini ▼]                        │
│                                                                     │
│  [🚀 Start Analysis]                                                │
│                                                                     │
│  ※ Jenkins URL is NOT required for Debug Mode                       │
└─────────────────────────────────────────────────────────────────────┘
```

### Validation States (URL Input)

```
┌─────────────── Validation States ───────────────────┐

✓ Valid State 1: Baseline URL + Actual URL
  Baseline URL: [https://jenkins/baseline.png     ✓ Valid]
  Actual URL:   [https://jenkins/actual.png       ✓ Valid]
  
✓ Valid State 2: Mismatch URL Only
  Mismatch URL: [https://jenkins/diff.png         ✓ Valid]

✗ Invalid State 1: Missing Required URL
  Baseline URL: [https://jenkins/baseline.png     ✓ Valid]
  Actual URL:   [                                 ✗ Required!]

✗ Invalid State 2: Invalid URL Format
  Baseline URL: [not-a-valid-url                  ✗ Invalid URL format]

✗ Invalid State 3: URL Not Accessible
  Baseline URL: [https://invalid.com/no-image.png ✗ Image not accessible]

└─────────────────────────────────────────────────────┘
```

---

## File Changes

### New Files

| File | Purpose |
|------|---------|
| `static/visual_diff/css/debug-mode.css` | Debug mode styles |
| `static/visual_diff/js/utils/validation.js` | URL validation utilities |

### Modified Files

| File | Changes |
|------|---------|
| `analysis-mode.js` | Add debug mode handling |
| `config.js` | Add debug API endpoints |
| `main.js` | Handle debug mode form submission |
| `templates/visual_diff/index.html` | Add debug mode UI section |
| `static/visual_diff/js/utils/helpers.js` | Add formatting helpers (capitalize, formatTime, formatModel, calcPercent, etc.) |

---

## Implementation Checklist

> **Note**: This checklist is organized for Phase 1 (URL-only) implementation. File upload for debug images is deferred to Phase 2.

### Phase 1: Core UI (URL Input Mode)
- [ ] Add `debug` option to analysis mode dropdown
- [ ] Create debug mode section with URL text inputs in HTML template
- [ ] Implement hide/show logic for Jenkins URL field when debug mode is selected
- [ ] Update `config.js` with `debugAnalyze` endpoint
- [ ] Add `debug` configuration section to `config.js`

### Phase 1: URL Input Validation
- [ ] Create `DebugUrlInput` component for URL text inputs
- [ ] Implement URL format validation (http/https)
- [ ] Implement image load test for URL accessibility (with debounce)
- [ ] Add fallback HEAD request for CORS-restricted URLs
- [ ] Create status indicators (validating ⏳, valid ✓, invalid ✗)

### Phase 1: Form Validation
- [ ] Implement `validateDebugUrls()` method
- [ ] Validate: (baseline URL + actual URL) OR mismatch URL is provided
- [ ] Show/hide validation messages
- [ ] Enable/disable submit button based on URL validation

### Phase 1: Form Submission
- [ ] Update `getFormData()` for debug mode
- [ ] Build request body with `baseline_image_url`, `actual_image_url`, `mismatch_image_url`
- [ ] Create debug-specific API call to `/visual-diff/api/debug-analyze/`
- [ ] Handle debug task polling using existing `taskStatus` endpoint

### Phase 1: Feature Context (Reuse)
- [ ] Reuse existing reference image uploader component from Feature Change mode
- [ ] Use existing `/visual-diff/api/reference-images/` endpoint (unchanged)
- [ ] Include `feature_context` in debug request body when reference images are uploaded

### Phase 1: Cost Metrics Display (All Modes)
- [ ] Create `CostMetricsDisplay` component
- [ ] Show cost metrics by default in report overview (list view) for **all analysis modes**
- [ ] Show cost metrics by default in report details view for **all analysis modes**
- [ ] Implement token usage visualization (bar chart)
- [ ] Style metrics grid with estimated cost

### Phase 1: Report Integration
- [ ] Update report list to show `cost_metrics` column for **all reports (all modes)**
- [ ] Update report detail view to display `cost_metrics` section for **all modes**
- [ ] Show analysis mode indicator badge in report list (standard, regression, feature_change, debug)

### Phase 1: Testing
- [ ] Manual testing of URL input validation states
- [ ] Test baseline + actual URL combination
- [ ] Test mismatch URL only
- [ ] Test invalid URL handling
- [ ] Test feature context with reference image upload
- [ ] Verify cost metrics display in report list
- [ ] Verify cost metrics display in report details

---

### Future: Phase 2 (File Upload for Debug Images)
- [ ] Add input mode toggle (URL/Upload) for each image type
- [ ] Create single-image dropzone component for debug images
- [ ] Implement typed upload API call for debug images
- [ ] Add image preview with remove functionality
- [ ] Support mixed mode (some URLs, some uploads)

---

## Document History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2025-12-17 | AI Assistant | Initial frontend design |
| 1.1 | 2025-12-17 | AI Assistant | Added URL Input Mode section |
| 1.2 | 2025-12-17 | AI Assistant | Updated for Phase 1 URL-only implementation; cost metrics shown by default; config.js updates per frontend conventions |
| 1.3 | 2025-12-17 | AI Assistant | Removed file upload logic from analysis-mode.js for baseline/actual/mismatch; Phase 1 is URL-only |
| 1.4 | 2025-12-17 | AI Assistant | Refactored helper functions to utils folder (helpers.js, validation.js) following project conventions |
| 1.5 | 2025-12-17 | AI Assistant | Added formatTime, formatModel, calcPercent to helpers.js; updated report list to show response time |
| 1.6 | 2025-12-17 | AI Assistant | Added webpack configuration instructions for new files; updated file changes list |
| 1.7 | 2025-12-17 | AI Assistant | Split document into separate files for better organization |
