# Debug Mode - HTML Template Updates

## Table of Contents

1. [Debug Mode Section](#debug-mode-section)
2. [URL Input Fields](#url-input-fields)
3. [Reusable Reference Images Component](#reusable-reference-images-component)
4. [Feature Context Section](#feature-context-section)
5. [Vision Model Selection](#vision-model-selection)
6. [Validation States](#validation-states)

---

## Fix

### Issue: Feature Context Section Displays Raw Template Code

**Problem:** The Feature Context section displays the raw Django template include code instead of rendering the reference URL input component:

```
{% include 'components/reference-images-url.html' with container_id='debugReferenceUrlsContainer' add_btn_id='debugAddReferenceUrlBtn' input_class='debug-reference-url' %}
```

**Visual Representation of the Bug:**

```
┌─────────────── Feature Context (Bug) ───────────────────┐
│                                                          │
│  ⚙ Optional: Feature Context                           │
│  Additional context for analysis                         │
│                                                          │
│  {% include 'components/reference-images-url.html'...   │  ← Raw code displayed
│                                                          │
│  Test Name                                               │
│  ┌────────────────────────────────────────────────────┐ │
│  │ Debug Analysis                                      │ │
│  └────────────────────────────────────────────────────┘ │
│                                                          │
│  Expected Changes Description                            │
│  ┌────────────────────────────────────────────────────┐ │
│  │ Describe any expected differences (optional)...    │ │
│  └────────────────────────────────────────────────────┘ │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

### Fixed Design

**Solution:** Add an explicit section header for "Reference Images" with proper styling to clearly separate it from other feature context fields.

**Updated Feature Context Section:**

```html
<!-- Optional: Feature Context (Uses reusable component) -->
<div class="card mb-3">
    <div class="card-header">
        <h6 class="mb-0"><i class="fas fa-cog me-2"></i>Optional: Feature Context</h6>
        <small class="text-muted">Additional context for analysis</small>
    </div>
    <div class="card-body">
        <!-- Reference Images Section with Label -->
        <div class="mb-3">
            <label class="form-label">
                <i class="fas fa-images me-1"></i>Reference Images (Optional)
            </label>
            <small class="form-text text-muted d-block mb-2">
                Add URLs to reference images for additional context
            </small>
            <!-- Reference Images - Reusable Component -->
            {% include 'components/reference-images-url.html' with 
                container_id='debugReferenceUrlsContainer'
                add_btn_id='debugAddReferenceUrlBtn'
                input_class='debug-reference-url'
            %}
        </div>
        
        <!-- Test Name -->
        <div class="mb-3">
            <label for="debugTestName" class="form-label">Test Name</label>
            <input type="text" class="form-control" id="debugTestName" 
                   placeholder="Debug Analysis" value="Debug Analysis">
        </div>
        
        <!-- Description -->
        <div class="mb-3">
            <label for="debugDescription" class="form-label">Expected Changes Description</label>
            <textarea class="form-control" id="debugDescription" rows="3"
                      placeholder="Describe any expected differences (optional)..."></textarea>
        </div>
    </div>
</div>
```

**Visual Representation of the Fix:**

```
┌─────────────── Feature Context (Fixed) ─────────────────┐
│                                                          │
│  ⚙ Optional: Feature Context                           │
│  Additional context for analysis                         │
│                                                          │
│  🖼 Reference Images (Optional)                         │
│  Add URLs to reference images for additional context     │
│  ┌────────────────────────────────────────────────────┐ │
│  │ 🔗 │ https://example.com/reference1.png      │ ✓ │ │
│  └────────────────────────────────────────────────────┘ │
│  [+ Add Reference URL]                                   │
│                                                          │
│  Test Name                                               │
│  ┌────────────────────────────────────────────────────┐ │
│  │ Debug Analysis                                      │ │
│  └────────────────────────────────────────────────────┘ │
│                                                          │
│  Expected Changes Description                            │
│  ┌────────────────────────────────────────────────────┐ │
│  │ Describe any expected differences (optional)...    │ │
│  └────────────────────────────────────────────────────┘ │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

### Changes Summary

| Area | Before | After |
|------|--------|-------|
| Reference Images Label | None (raw template code shown) | Explicit label with icon and helper text |
| Section Organization | Template include without context | Wrapped in `mb-3` div with proper labeling |
| Visual Hierarchy | Unclear separation | Clear visual grouping with label and description |

---

## Back to Overview

← [Frontend Overview](./frontend-overview.md)

---

## Debug Mode Section

### New Debug Mode Section for `index.html` (Phase 1: URL Input)

```html
<!-- Debug Mode Section (initially hidden) -->
<div id="debugModeSection" class="mode-section" style="display: none;">
    <div class="alert alert-info mb-3">
        <i class="fas fa-bug me-2"></i>
        <strong>Debug Mode:</strong> Enter image URLs directly for analysis without Jenkins URL.
    </div>
    
    <!-- Image URLs -->
    <div class="card mb-3">
        <div class="card-header">
            <h6 class="mb-0"><i class="fas fa-link me-2"></i>Image URLs</h6>
            <small class="text-muted">Enter image URLs for analysis</small>
        </div>
        <div class="card-body">
            <!-- Baseline URL -->
            <div class="mb-3">
                <label for="debugBaselineUrl" class="form-label">
                    Baseline Image URL
                </label>
                <div class="input-group">
                    <span class="input-group-text"><i class="fas fa-image"></i></span>
                    <input type="url" class="form-control" id="debugBaselineUrl" 
                           placeholder="https://jenkins.example.com/baseline.png">
                    <span id="debugBaselineUrlStatus" class="input-group-text"></span>
                </div>
                <small class="form-text text-muted">URL to the baseline/expected image</small>
            </div>
            
            <!-- Actual URL -->
            <div class="mb-3">
                <label for="debugActualUrl" class="form-label">
                    Actual Image URL
                </label>
                <div class="input-group">
                    <span class="input-group-text"><i class="fas fa-image"></i></span>
                    <input type="url" class="form-control" id="debugActualUrl" 
                           placeholder="https://jenkins.example.com/actual.png">
                    <span id="debugActualUrlStatus" class="input-group-text"></span>
                </div>
                <small class="form-text text-muted">URL to the actual/current image</small>
            </div>
            
            <!-- Mismatch URL -->
            <div class="mb-3">
                <label for="debugMismatchUrl" class="form-label">
                    Mismatch Image URL
                </label>
                <div class="input-group">
                    <span class="input-group-text"><i class="fas fa-not-equal"></i></span>
                    <input type="url" class="form-control" id="debugMismatchUrl" 
                           placeholder="https://jenkins.example.com/diff.png">
                    <span id="debugMismatchUrlStatus" class="input-group-text"></span>
                </div>
                <small class="form-text text-muted">URL to the difference/mismatch image</small>
            </div>
            
            <!-- Validation Message -->
            <div id="debugValidationMessage" class="alert alert-warning mt-3" style="display: none;">
                Please enter at least one image URL
            </div>
        </div>
    </div>
    
    <!-- Optional: Feature Context (Uses reusable component) -->
    <div class="card mb-3">
        <div class="card-header">
            <h6 class="mb-0"><i class="fas fa-cog me-2"></i>Optional: Feature Context</h6>
            <small class="text-muted">Additional context for analysis</small>
        </div>
        <div class="card-body">
            <!-- Reference Images - Reusable Component -->
            {% include 'components/reference-images-url.html' with 
                container_id='debugReferenceUrlsContainer'
                add_btn_id='debugAddReferenceUrlBtn'
                input_class='debug-reference-url'
            %}
            
            <!-- Test Name -->
            <div class="mb-3">
                <label for="debugTestName" class="form-label">Test Name</label>
                <input type="text" class="form-control" id="debugTestName" 
                       placeholder="Debug Analysis" value="Debug Analysis">
            </div>
            
            <!-- Description -->
            <div class="mb-3">
                <label for="debugDescription" class="form-label">Expected Changes Description</label>
                <textarea class="form-control" id="debugDescription" rows="3"
                          placeholder="Describe any expected differences (optional)..."></textarea>
            </div>
        </div>
    </div>
    
    <!-- Vision Model Selection -->
    <div class="card mb-3">
        <div class="card-body">
            <label for="debugVisionModel" class="form-label">Vision Model</label>
            <select class="form-select" id="debugVisionModel">
                <option value="openai/gpt-5.1-codex-mini" selected>openai/gpt-5.1-codex-mini (Default)</option>
                <option value="qwen/qwen3-vl-8b-instruct">qwen/qwen3-vl-8b-instruct</option>
                <!-- Additional models can be added here -->
            </select>
        </div>
    </div>
    
    <!-- Cost Metrics Container (shown after analysis) -->
    <div id="debugMetricsContainer"></div>
</div>
```

---

## Reusable Reference Images Component

The reference images section uses a **reusable component** that can be embedded anywhere in the application.

### Component Location

```
templates/components/reference-images-url.html
```

### Component Usage

Embed the component using Django's `{% include %}` tag:

```django-html
{% include 'components/reference-images-url.html' with 
    container_id='debugReferenceUrlsContainer'
    add_btn_id='debugAddReferenceUrlBtn'
    input_class='debug-reference-url'
%}
```

### Component Features

- **Dynamic Fields**: Add/remove URL input fields dynamically
- **Icon Indicators**: Visual indicators for each field
- **Smart Remove Buttons**: Only shown when multiple fields exist
- **Add Button**: "+ Add Reference URL" to add more fields
- **Auto-management**: Automatic visibility control of remove buttons

### JavaScript API

**Module Location:**
```
static/visual_diff/js/components/reference-url-input.js
```

**Available Functions:**

```javascript
import { 
    initReferenceUrlInput, 
    getReferenceUrls, 
    setReferenceUrls,
    clearReferenceUrls
} from './components/reference-url-input.js';

// 1. Initialize the component (required)
initReferenceUrlInput(
    'debugReferenceUrlsContainer',  // container ID
    'debugAddReferenceUrlBtn',       // add button ID
    'debug-reference-url'            // input CSS class
);

// 2. Get all reference URLs
const urls = getReferenceUrls(
    'debugReferenceUrlsContainer', 
    'debug-reference-url'
);
// Returns: ['https://example.com/ref1.png', 'https://example.com/ref2.png']

// 3. Set URLs programmatically
setReferenceUrls(
    'debugReferenceUrlsContainer',
    'debugAddReferenceUrlBtn',
    'debug-reference-url',
    ['https://example.com/ref1.png', 'https://example.com/ref2.png']
);

// 4. Clear all URLs (reset to single empty field)
clearReferenceUrls(
    'debugReferenceUrlsContainer',
    'debug-reference-url'
);
```

### Example: Using in Another Mode

To use this component in a different analysis mode:

```django-html
<!-- In your template -->
{% include 'components/reference-images-url.html' with 
    container_id='myModeReferenceContainer'
    add_btn_id='myModeAddRefBtn'
    input_class='my-mode-reference-url'
%}
```

```javascript
// In your JavaScript
import { initReferenceUrlInput, getReferenceUrls } from './components/reference-url-input.js';

// Initialize
initReferenceUrlInput('myModeReferenceContainer', 'myModeAddRefBtn', 'my-mode-reference-url');

// Get URLs when submitting form
const referenceUrls = getReferenceUrls('myModeReferenceContainer', 'my-mode-reference-url');
```

---

## Validation States

### Visual Representation

```
┌─────────────── Validation States ───────────────────┐

✓ Valid State 1: Baseline URL + Actual URL
  Baseline URL: [https://jenkins/baseline.png     ✓ Valid]
  Actual URL:   [https://jenkins/actual.png       ✓ Valid]
  Mismatch URL: [                                     ]
  
✓ Valid State 2: Mismatch URL Only
  Baseline URL: [                                     ]
  Actual URL:   [                                     ]
  Mismatch URL: [https://jenkins/diff.png         ✓ Valid]

✓ Valid State 3: All Three URLs
  Baseline URL: [https://jenkins/baseline.png     ✓ Valid]
  Actual URL:   [https://jenkins/actual.png       ✓ Valid]
  Mismatch URL: [https://jenkins/diff.png         ✓ Valid]

✗ Invalid State 1: No URLs Provided
  Baseline URL: [                                 ✗ At least one URL required]
  Actual URL:   [                                     ]
  Mismatch URL: [                                     ]

✗ Invalid State 2: Invalid URL Format
  Baseline URL: [not-a-valid-url                  ✗ Invalid URL format]
  Actual URL:   [                                     ]
  Mismatch URL: [                                     ]

✗ Invalid State 3: URL Not Accessible
  Baseline URL: [https://invalid.com/no-image.png ✗ Image not accessible]
  Actual URL:   [                                     ]
  Mismatch URL: [                                     ]

└─────────────────────────────────────────────────────┘
```

---

## Element IDs Reference

| Element ID | Type | Purpose |
|------------|------|---------|
| `debugModeSection` | `div` | Container for debug mode UI (hidden by default) |
| `debugBaselineUrl` | `input` | URL input for baseline image |
| `debugActualUrl` | `input` | URL input for actual image |
| `debugMismatchUrl` | `input` | URL input for mismatch image |
| `debugBaselineUrlStatus` | `span` | Status indicator for baseline URL |
| `debugActualUrlStatus` | `span` | Status indicator for actual URL |
| `debugMismatchUrlStatus` | `span` | Status indicator for mismatch URL |
| `debugValidationMessage` | `div` | Warning message for invalid input |
| `debugReferenceDropzone` | `div` | Dropzone for reference images |
| `debugReferenceInput` | `input` | Hidden file input for reference images |
| `debugReferencePreviews` | `div` | Container for reference image previews |
| `debugTestName` | `input` | Test name input |
| `debugDescription` | `textarea` | Expected changes description |
| `debugVisionModel` | `select` | Vision model selection dropdown |
| `debugMetricsContainer` | `div` | Container for cost metrics display |

---

## Document History

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0 | 2025-12-17 | AI Assistant | Split from frontend-1.md |
