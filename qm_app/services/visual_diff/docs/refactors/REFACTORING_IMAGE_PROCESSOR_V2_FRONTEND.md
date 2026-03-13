# Image Processor V2 - Frontend Design

**Related Documents**:
- [Backend Design](./REFACTORING_IMAGE_PROCESSOR_V2.md)
- [Jinja2 Template Enhancement Design](../../../prompt_templates/docs/JINJA2_TEMPLATE_ENHANCEMENT_DESIGN.md)
- [Frontend Refactoring](./REFACTORING_FRONTEND.md)

## Overview

This document describes the frontend updates for Image Processor V2, including:

1. Reorganized configuration panel with required/optional sections
2. Analysis mode dropdown (standard, regression, feature)
3. Feature mode UI with text input and image uploader
4. MinIO integration for reference image upload

---

## 1. UI Layout Reorganization

### Current Layout (Issue: Flat, No Hierarchy)

Based on the uploaded screenshot, the current layout shows:
- Jenkins Job/View URL (required)
- Jenkins Username (optional)
- Jenkins API Token (optional)
- Max Jobs to Analyze (optional)
- Vision Model (dropdown)
- Use Cache (toggle)

### New Layout (Hierarchy: Required on Top, Optional Collapsed)

```
┌─────────────────────────────────────────────────────────────────┐
│ ⚙️ Analysis Configuration                                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  📋 Required Settings                                           │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │ Jenkins Job/View URL *                                      ││
│  │ [___________________________________________________]       ││
│  │                                                             ││
│  │ Vision Model *              Analysis Mode *                 ││
│  │ [openai/gpt-5.1 ▼]         [Standard Analysis ▼]           ││
│  └─────────────────────────────────────────────────────────────┘│
│                                                                 │
│  ▼ Optional Settings (click to expand)                         │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │ Jenkins Username            Jenkins API Token               ││
│  │ [________________]          [________________]               ││
│  │                                                             ││
│  │ Max Jobs to Analyze                                         ││
│  │ [________________]                                          ││
│  └─────────────────────────────────────────────────────────────┘│
│                                                                 │
│  🔄 Use Cache - Use cached results from previous analyses      │
│  [✓] ___________________________________________                │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │              ▶ Start Analysis                               ││
│  └─────────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────────┘
```

### Feature Mode Expanded (When Analysis Mode = "Feature Change")

```
┌─────────────────────────────────────────────────────────────────┐
│ ⚙️ Analysis Configuration                                       │
├─────────────────────────────────────────────────────────────────┤
│  📋 Required Settings                                           │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │ Jenkins Job/View URL *                                      ││
│  │ [___________________________________________________]       ││
│  │                                                             ││
│  │ Vision Model *              Analysis Mode *                 ││
│  │ [openai/gpt-5.1 ▼]         [Feature Change ▼]              ││
│  └─────────────────────────────────────────────────────────────┘│
│                                                                 │
│  📝 Feature Change Details (shown when mode = feature)         │
│  ┌─────────────────────────────────────────────────────────────┐│
│  │ Expected Changes Description *                              ││
│  │ ┌───────────────────────────────────────────────────────┐  ││
│  │ │ Describe the expected visual changes...               │  ││
│  │ │ e.g., "Header color changed from blue to green,       │  ││
│  │ │ new login button added to top-right corner"           │  ││
│  │ └───────────────────────────────────────────────────────┘  ││
│  │                                                             ││
│  │ Reference Images (mockups, design specs)                    ││
│  │ ┌───────────────────────────────────────────────────────┐  ││
│  │ │  📁 Drop files here or click to upload                │  ││
│  │ │     Supports: PNG, JPG, GIF (max 5MB each)            │  ││
│  │ └───────────────────────────────────────────────────────┘  ││
│  │                                                             ││
│  │  Uploaded Images:                                           ││
│  │  ┌──────┐ ┌──────┐ ┌──────┐                                ││
│  │  │ img1 │ │ img2 │ │  +   │                                ││
│  │  │  ✕   │ │  ✕   │ │      │                                ││
│  │  └──────┘ └──────┘ └──────┘                                ││
│  └─────────────────────────────────────────────────────────────┘│
│                                                                 │
│  ▶ Optional Settings (collapsed)                               │
│  ...                                                            │
└─────────────────────────────────────────────────────────────────┘
```

---

## 2. HTML Template Updates

### File: `templates/visual_diff_ui/analysis.html`

```html
{% extends 'base.html' %}
{% load static %}

{% block content %}
<div class="container-fluid">
    <div class="card">
        <div class="card-header">
            <h5 class="visual-diff-section-title mb-0 text-primary">
                <i class="fas fa-cog"></i> Analysis Configuration
            </h5>
        </div>
        <div class="card-body">
            <form id="analysisForm">
                <!-- REQUIRED SETTINGS SECTION -->
                <div class="required-settings mb-4">
                    <h6 class="text-muted mb-3">
                        <i class="fas fa-asterisk text-danger"></i> Required Settings
                    </h6>
                    
                    <!-- Jenkins URL (Full Width) -->
                    <div class="mb-3">
                        <label for="jenkinsUrl" class="form-label">
                            Jenkins Job/View URL <span class="text-danger">*</span>
                        </label>
                        <input type="url" class="form-control" id="jenkinsUrl" 
                               name="jenkins_url" required
                               placeholder="Enter a Jenkins view URL or specific job URL">
                        <small class="form-text text-muted">
                            Enter a Jenkins view URL or specific job URL
                        </small>
                    </div>
                    
                    <!-- Vision Model & Analysis Mode (Side by Side) -->
                    <div class="row">
                        <div class="col-md-6 mb-3">
                            <label for="visionModel" class="form-label">
                                Vision Model <span class="text-danger">*</span>
                            </label>
                            <select class="form-select" id="visionModel" name="vision_model" required>
                                {% for model in vision_models %}
                                <option value="{{ model.name }}" 
                                        {% if forloop.first %}selected{% endif %}>
                                    {{ model.name }} (${{ model.price }})
                                </option>
                                {% endfor %}
                            </select>
                        </div>
                        
                        <div class="col-md-6 mb-3">
                            <label for="analysisMode" class="form-label">
                                Analysis Mode <span class="text-danger">*</span>
                            </label>
                            <select class="form-select" id="analysisMode" name="analysis_mode">
                                <option value="standard" selected>Standard Analysis</option>
                                <option value="regression">Regression Testing</option>
                                <option value="feature_change">Feature Change</option>
                            </select>
                            <small class="form-text text-muted" id="analysisModeHelp">
                                Normal visual diff analysis with threshold tolerance
                            </small>
                        </div>
                    </div>
                </div>
                
                <!-- FEATURE CHANGE SECTION (Hidden by Default) -->
                <div id="featureChangeSection" class="feature-change-section mb-4" style="display: none;">
                    <h6 class="text-muted mb-3">
                        <i class="fas fa-pencil-alt"></i> Feature Change Details
                    </h6>
                    
                    <div class="card bg-light">
                        <div class="card-body">
                            <!-- Change Description -->
                            <div class="mb-3">
                                <label for="changeDescription" class="form-label">
                                    Expected Changes Description <span class="text-danger">*</span>
                                </label>
                                <textarea class="form-control" id="changeDescription" 
                                          name="change_description" rows="4"
                                          placeholder="Describe the expected visual changes...&#10;e.g., &quot;Header color changed from blue to green, new login button added to top-right corner&quot;"></textarea>
                                <small class="form-text text-muted">
                                    Describe expected changes so the AI knows what differences are intentional
                                </small>
                            </div>
                            
                            <!-- Reference Image Upload -->
                            <div class="mb-3">
                                <label class="form-label">
                                    Reference Images <span class="text-muted">(optional)</span>
                                </label>
                                
                                <!-- Drop Zone -->
                                <div class="reference-image-dropzone" id="referenceDropzone">
                                    <div class="dropzone-content">
                                        <i class="fas fa-cloud-upload-alt fa-3x text-muted mb-2"></i>
                                        <p class="mb-1">Drop files here or click to upload</p>
                                        <small class="text-muted">
                                            Supports: PNG, JPG, GIF (max 5MB each, up to 5 files)
                                        </small>
                                    </div>
                                    <input type="file" id="referenceFileInput" 
                                           accept="image/png,image/jpeg,image/gif" 
                                           multiple hidden>
                                </div>
                                
                                <!-- Preview Container -->
                                <div class="reference-image-previews mt-3" id="referenceImagePreviews">
                                    <!-- Populated by JavaScript -->
                                </div>
                                
                                <!-- Hidden input for uploaded image data URIs -->
                                <input type="hidden" id="referenceImageUrls" name="reference_image_urls" value="[]">
                            </div>
                        </div>
                    </div>
                </div>
                
                <!-- OPTIONAL SETTINGS SECTION (Collapsible) -->
                <div class="optional-settings mb-4">
                    <div class="d-flex align-items-center mb-2">
                        <a class="text-decoration-none" data-bs-toggle="collapse" 
                           href="#optionalSettingsCollapse" role="button" 
                           aria-expanded="false" aria-controls="optionalSettingsCollapse">
                            <h6 class="text-muted mb-0">
                                <i class="fas fa-chevron-right collapse-icon"></i>
                                Optional Settings
                            </h6>
                        </a>
                    </div>
                    
                    <div class="collapse" id="optionalSettingsCollapse">
                        <div class="card bg-light">
                            <div class="card-body">
                                <div class="row">
                                    <div class="col-md-6 mb-3">
                                        <label for="username" class="form-label">
                                            Jenkins Username
                                        </label>
                                        <input type="text" class="form-control" id="username" 
                                               name="username"
                                               placeholder="Leave blank for anonymous access">
                                    </div>
                                    
                                    <div class="col-md-6 mb-3">
                                        <label for="apiToken" class="form-label">
                                            Jenkins API Token
                                        </label>
                                        <input type="password" class="form-control" id="apiToken" 
                                               name="api_token"
                                               placeholder="API token for authentication">
                                    </div>
                                </div>
                                
                                <div class="mb-3">
                                    <label for="maxJobs" class="form-label">
                                        Max Jobs to Analyze
                                    </label>
                                    <input type="number" class="form-control" id="maxJobs" 
                                           name="max_jobs" min="1"
                                           placeholder="Leave blank for all jobs">
                                    <small class="form-text text-muted">
                                        Limit the number of jobs to process (useful for testing)
                                    </small>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
                
                <!-- CACHE TOGGLE -->
                <div class="form-check form-switch mb-4">
                    <input class="form-check-input" type="checkbox" id="cacheEnabled" 
                           name="cache_enabled" value="true" checked>
                    <label class="form-check-label" for="cacheEnabled">
                        <strong>Use Cache</strong> - Use cached results from previous analyses (faster)
                    </label>
                    <small class="form-text text-muted d-block mt-1">
                        Uncheck to force fresh analysis of all images and ignore cached results.
                    </small>
                </div>
                
                <!-- SUBMIT BUTTON -->
                <button type="submit" class="btn btn-primary btn-lg w-100" id="startAnalysisBtn">
                    <i class="fas fa-play"></i> Start Analysis
                </button>
            </form>
        </div>
    </div>
</div>
{% endblock %}
```

---

## 3. CSS Styles

### File: `static/visual_diff/css/analysis.css` (add to existing)

```css
/* ============================================
   Analysis Configuration - V2 Enhancements
   ============================================ */

/* Required/Optional Section Headers */
.required-settings h6,
.optional-settings h6 {
    font-size: 0.875rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}

.required-settings h6 i {
    font-size: 0.5rem;
    vertical-align: super;
}

/* Collapse Icon Animation */
.collapse-icon {
    transition: transform 0.2s ease;
    margin-right: 0.5rem;
}

[aria-expanded="true"] .collapse-icon {
    transform: rotate(90deg);
}

/* Feature Change Section */
.feature-change-section {
    animation: slideDown 0.3s ease;
}

@keyframes slideDown {
    from {
        opacity: 0;
        transform: translateY(-10px);
    }
    to {
        opacity: 1;
        transform: translateY(0);
    }
}

/* Reference Image Dropzone */
.reference-image-dropzone {
    border: 2px dashed #dee2e6;
    border-radius: 8px;
    padding: 40px 20px;
    text-align: center;
    cursor: pointer;
    transition: all 0.2s ease;
    background-color: #f8f9fa;
}

.reference-image-dropzone:hover {
    border-color: #0d6efd;
    background-color: #e7f1ff;
}

.reference-image-dropzone.dragover {
    border-color: #0d6efd;
    background-color: #e7f1ff;
    border-style: solid;
}

.reference-image-dropzone .dropzone-content {
    pointer-events: none;
}

/* Reference Image Previews */
.reference-image-previews {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
}

.reference-image-preview {
    position: relative;
    width: 100px;
    height: 100px;
    border-radius: 8px;
    overflow: hidden;
    border: 1px solid #dee2e6;
}

.reference-image-preview img {
    width: 100%;
    height: 100%;
    object-fit: cover;
}

.reference-image-preview .remove-btn {
    position: absolute;
    top: 4px;
    right: 4px;
    width: 24px;
    height: 24px;
    border-radius: 50%;
    background: rgba(220, 53, 69, 0.9);
    color: white;
    border: none;
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 12px;
    opacity: 0;
    transition: opacity 0.2s ease;
}

.reference-image-preview:hover .remove-btn {
    opacity: 1;
}

.reference-image-preview .filename {
    position: absolute;
    bottom: 0;
    left: 0;
    right: 0;
    padding: 4px;
    background: rgba(0, 0, 0, 0.7);
    color: white;
    font-size: 10px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

/* Upload Progress */
.reference-image-preview.uploading::after {
    content: '';
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    bottom: 0;
    background: rgba(255, 255, 255, 0.8);
    display: flex;
    align-items: center;
    justify-content: center;
}

.reference-image-preview.uploading .spinner {
    position: absolute;
    top: 50%;
    left: 50%;
    transform: translate(-50%, -50%);
    width: 24px;
    height: 24px;
    border: 3px solid #dee2e6;
    border-top-color: #0d6efd;
    border-radius: 50%;
    animation: spin 1s linear infinite;
}

@keyframes spin {
    to { transform: translate(-50%, -50%) rotate(360deg); }
}

/* Analysis Mode Help Text */
#analysisModeHelp {
    transition: opacity 0.2s ease;
}

/* Responsive Adjustments */
@media (max-width: 768px) {
    .reference-image-preview {
        width: 80px;
        height: 80px;
    }
    
    .reference-image-dropzone {
        padding: 20px 10px;
    }
}
```

---

## 4. JavaScript Implementation

### File: `static/visual_diff/js/analysis-mode.js` (NEW)

```javascript
/**
 * Analysis Mode Handler
 * Manages analysis mode selection and feature change UI
 */

import { showToast } from '/static/js/utils/toast.js';
import CONFIG from './config.js';

const ANALYSIS_MODE_DESCRIPTIONS = {
    standard: 'Normal visual diff analysis with threshold tolerance',
    regression: 'Strict mode - all differences are treated as potential failures',
    feature_change: 'Expected changes mode - describe changes and upload reference images'
};

const MAX_FILE_SIZE = 5 * 1024 * 1024;  // 5MB
const MAX_FILES = 5;
const ALLOWED_TYPES = ['image/png', 'image/jpeg', 'image/gif'];

class AnalysisModeManager {
    constructor() {
        this.uploadedImages = [];
        this.sessionId = null;
    }
    
    /**
     * Initialize the manager
     */
    init() {
        this.setupAnalysisModeHandler();
        this.setupReferenceImageUploader();
        this.setupCollapseIcon();
    }
    
    /**
     * Setup analysis mode dropdown handler
     */
    setupAnalysisModeHandler() {
        const modeSelect = document.getElementById('analysisMode');
        const helpText = document.getElementById('analysisModeHelp');
        const featureSection = document.getElementById('featureChangeSection');
        
        if (!modeSelect) return;
        
        modeSelect.addEventListener('change', (e) => {
            const mode = e.target.value;
            
            // Update help text
            if (helpText) {
                helpText.textContent = ANALYSIS_MODE_DESCRIPTIONS[mode] || '';
            }
            
            // Show/hide feature change section
            if (featureSection) {
                if (mode === 'feature_change') {
                    featureSection.style.display = 'block';
                    this.generateSessionId();
                } else {
                    featureSection.style.display = 'none';
                }
            }
        });
    }
    
    /**
     * Generate a unique session ID for reference images
     */
    generateSessionId() {
        if (!this.sessionId) {
            this.sessionId = 'ref-' + Date.now().toString(36) + 
                             Math.random().toString(36).substr(2, 5);
        }
    }
    
    /**
     * Setup reference image uploader (drag & drop + click)
     */
    setupReferenceImageUploader() {
        const dropzone = document.getElementById('referenceDropzone');
        const fileInput = document.getElementById('referenceFileInput');
        
        if (!dropzone || !fileInput) return;
        
        // Click to upload
        dropzone.addEventListener('click', () => fileInput.click());
        
        // File input change
        fileInput.addEventListener('change', (e) => {
            this.handleFiles(e.target.files);
            fileInput.value = '';  // Reset for re-upload of same file
        });
        
        // Drag and drop
        dropzone.addEventListener('dragover', (e) => {
            e.preventDefault();
            e.stopPropagation();
            dropzone.classList.add('dragover');
        });
        
        dropzone.addEventListener('dragleave', (e) => {
            e.preventDefault();
            e.stopPropagation();
            dropzone.classList.remove('dragover');
        });
        
        dropzone.addEventListener('drop', (e) => {
            e.preventDefault();
            e.stopPropagation();
            dropzone.classList.remove('dragover');
            this.handleFiles(e.dataTransfer.files);
        });
    }
    
    /**
     * Handle selected/dropped files
     * @param {FileList} files
     */
    async handleFiles(files) {
        const fileArray = Array.from(files);
        
        // Validate file count
        if (this.uploadedImages.length + fileArray.length > MAX_FILES) {
            showToast(`Maximum ${MAX_FILES} reference images allowed`, 'warning');
            return;
        }
        
        for (const file of fileArray) {
            // Validate type
            if (!ALLOWED_TYPES.includes(file.type)) {
                showToast(`Invalid file type: ${file.name}`, 'error');
                continue;
            }
            
            // Validate size
            if (file.size > MAX_FILE_SIZE) {
                showToast(`File too large: ${file.name} (max 5MB)`, 'error');
                continue;
            }
            
            await this.uploadFile(file);
        }
    }
    
    /**
     * Upload a single file to MinIO
     * @param {File} file
     */
    async uploadFile(file) {
        // Create preview element with loading state
        const previewId = 'preview-' + Date.now();
        this.addPreviewElement(previewId, file.name, null, true);
        
        try {
            // Read file as data URI
            const dataUri = await this.readFileAsDataUri(file);
            
            // Upload to MinIO
            const response = await fetch(CONFIG.api.endpoints.uploadReferenceImages, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCsrfToken()
                },
                body: JSON.stringify({
                    images: [{ data_uri: dataUri, filename: file.name }],
                    session_id: this.sessionId
                })
            });
            
            const result = await response.json();
            
            if (result.success && result.images[0]) {
                const uploadedImage = result.images[0];
                
                // Update preview with actual image
                this.updatePreviewElement(previewId, uploadedImage.data_uri, false);
                
                // Store reference
                this.uploadedImages.push({
                    id: previewId,
                    filename: file.name,
                    data_uri: uploadedImage.data_uri,
                    presigned_url: uploadedImage.presigned_url
                });
                
                this.updateHiddenInput();
            } else {
                throw new Error(result.images?.[0]?.error || 'Upload failed');
            }
            
        } catch (error) {
            console.error('Upload error:', error);
            this.removePreviewElement(previewId);
            showToast(`Failed to upload: ${file.name}`, 'error');
        }
    }
    
    /**
     * Read file as data URI
     * @param {File} file
     * @returns {Promise<string>}
     */
    readFileAsDataUri(file) {
        return new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => resolve(reader.result);
            reader.onerror = reject;
            reader.readAsDataURL(file);
        });
    }
    
    /**
     * Add a preview element
     */
    addPreviewElement(id, filename, imageUrl, isLoading = false) {
        const container = document.getElementById('referenceImagePreviews');
        if (!container) return;
        
        const preview = document.createElement('div');
        preview.id = id;
        preview.className = `reference-image-preview${isLoading ? ' uploading' : ''}`;
        
        preview.innerHTML = `
            ${isLoading ? '<div class="spinner"></div>' : ''}
            ${imageUrl ? `<img src="${imageUrl}" alt="${filename}">` : ''}
            <button type="button" class="remove-btn" data-id="${id}">
                <i class="fas fa-times"></i>
            </button>
            <div class="filename">${this.truncate(filename, 12)}</div>
        `;
        
        // Remove button handler
        preview.querySelector('.remove-btn').addEventListener('click', (e) => {
            e.stopPropagation();
            this.removeImage(id);
        });
        
        container.appendChild(preview);
    }
    
    /**
     * Update a preview element
     */
    updatePreviewElement(id, imageUrl, isLoading) {
        const preview = document.getElementById(id);
        if (!preview) return;
        
        preview.classList.toggle('uploading', isLoading);
        
        if (imageUrl) {
            const existingImg = preview.querySelector('img');
            if (existingImg) {
                existingImg.src = imageUrl;
            } else {
                const img = document.createElement('img');
                img.src = imageUrl;
                preview.insertBefore(img, preview.firstChild);
            }
        }
        
        // Remove spinner
        const spinner = preview.querySelector('.spinner');
        if (spinner) spinner.remove();
    }
    
    /**
     * Remove a preview element
     */
    removePreviewElement(id) {
        const preview = document.getElementById(id);
        if (preview) {
            preview.remove();
        }
    }
    
    /**
     * Remove an uploaded image
     */
    removeImage(id) {
        this.uploadedImages = this.uploadedImages.filter(img => img.id !== id);
        this.removePreviewElement(id);
        this.updateHiddenInput();
    }
    
    /**
     * Update the hidden input with current image data URIs
     */
    updateHiddenInput() {
        const input = document.getElementById('referenceImageUrls');
        if (input) {
            const urls = this.uploadedImages.map(img => img.data_uri);
            input.value = JSON.stringify(urls);
        }
    }
    
    /**
     * Get form data including analysis mode and feature context
     */
    getFormData() {
        const mode = document.getElementById('analysisMode')?.value || 'standard';
        
        const data = {
            analysis_mode: mode
        };
        
        if (mode === 'feature_change') {
            data.feature_context = {
                change_description: document.getElementById('changeDescription')?.value || '',
                reference_image_urls: this.uploadedImages.map(img => img.data_uri)
            };
        }
        
        return data;
    }
    
    /**
     * Setup collapse icon rotation
     */
    setupCollapseIcon() {
        const collapseBtn = document.querySelector('[data-bs-toggle="collapse"]');
        const collapseEl = document.getElementById('optionalSettingsCollapse');
        
        if (collapseEl) {
            collapseEl.addEventListener('show.bs.collapse', () => {
                collapseBtn?.setAttribute('aria-expanded', 'true');
            });
            collapseEl.addEventListener('hide.bs.collapse', () => {
                collapseBtn?.setAttribute('aria-expanded', 'false');
            });
        }
    }
    
    /**
     * Cleanup session images
     */
    async cleanup() {
        if (this.sessionId && this.uploadedImages.length > 0) {
            try {
                await fetch(`${CONFIG.api.endpoints.deleteReferenceImages}${this.sessionId}/`, {
                    method: 'DELETE',
                    headers: { 'X-CSRFToken': this.getCsrfToken() }
                });
            } catch (e) {
                console.warn('Failed to cleanup session images:', e);
            }
        }
    }
    
    truncate(str, maxLen) {
        return str && str.length > maxLen ? str.substring(0, maxLen) + '...' : str;
    }
    
    getCsrfToken() {
        const name = 'csrftoken';
        const cookies = document.cookie.split(';');
        for (let cookie of cookies) {
            const [key, value] = cookie.trim().split('=');
            if (key === name) return value;
        }
        return '';
    }
}

// Export singleton
export const analysisModeManager = new AnalysisModeManager();

// Auto-initialize on DOM ready
document.addEventListener('DOMContentLoaded', () => {
    analysisModeManager.init();
});
```

---

## 5. Config Updates

### File: `static/visual_diff/js/config.js` (add to existing)

```javascript
// Add to api.endpoints
api: {
    endpoints: {
        // Existing endpoints...
        startAnalysis: '/visual-diff/analyze/',
        taskStatus: (taskId) => `/visual-diff/task-status/${taskId}/`,
        reportList: '/visual-diff/reports/',
        reportDetail: (reportId) => `/visual-diff/reports/${reportId}/`,
        
        // NEW: Reference image endpoints
        uploadReferenceImages: '/visual-diff/reference-images/',
        deleteReferenceImages: '/visual-diff/reference-images/'
    }
},
```

---

## 6. Main.js Integration

### File: `static/visual_diff/js/main.js` (update getFormData)

```javascript
import { analysisModeManager } from './analysis-mode.js';

// In VisualDiffAnalyzer class, update getFormData():

getFormData() {
    const form = document.getElementById('analysisForm');
    if (!form) {
        throw new Error('Analysis form not found');
    }

    const jenkinsUrl = document.getElementById('jenkinsUrl')?.value?.trim();
    const username = document.getElementById('username')?.value?.trim() || '';
    const apiToken = document.getElementById('apiToken')?.value?.trim() || '';
    const maxJobsValue = document.getElementById('maxJobs')?.value?.trim();
    const visionModel = document.getElementById('visionModel')?.value;
    const cacheEnabled = document.getElementById('cacheEnabled')?.checked ?? true;
    
    // Get analysis mode data (includes feature_context if applicable)
    const modeData = analysisModeManager.getFormData();

    const data = {
        jenkins_url: jenkinsUrl,
        username: username,
        api_token: apiToken,
        cache_enabled: cacheEnabled,
        vision_model: visionModel,
        ...modeData  // Spreads analysis_mode and feature_context
    };

    if (maxJobsValue) {
        data.max_jobs = parseInt(maxJobsValue, 10);
    }

    return data;
}
```

## 7. Report Rendering with Analysis Mode

### 7.1 Report Detail Template

**File**: `templates/visual_diff_ui/report_detail.html` (NEW or UPDATE existing)

Add analysis mode badge and feature context display:

```html
{% extends 'base.html' %}
{% load static %}

{% block content %}
<div class="container-fluid">
    <!-- Report Header -->
    <div class="card mb-4">
        <div class="card-header d-flex justify-content-between align-items-center">
            <h5 class="mb-0">
                <i class="fas fa-file-alt"></i> Analysis Report
            </h5>
            <div class="d-flex gap-2">
                <!-- Analysis Mode Badge -->
                <span class="badge bg-{{ analysis_mode_color }} fs-6" id="analysisModesBadge">
                    <i class="fas {{ analysis_mode_icon }}"></i>
                    {{ analysis_mode_display }}
                </span>
            </div>
        </div>
        <div class="card-body">
            <div class="row">
                <div class="col-md-6">
                    <p><strong>Jenkins URL:</strong> <a href="{{ jenkins_url }}" target="_blank">{{ jenkins_url }}</a></p>
                    <p><strong>Vision Model:</strong> <code>{{ vision_model }}</code></p>
                    <p><strong>Analyzed At:</strong> {{ analyzed_at }}</p>
                </div>
                <div class="col-md-6">
                    <div class="row text-center">
                        <div class="col-3">
                            <div class="h3">{{ total_tests }}</div>
                            <small class="text-muted">Total</small>
                        </div>
                        <div class="col-3">
                            <div class="h3 text-success">{{ passed_tests }}</div>
                            <small class="text-muted">Passed</small>
                        </div>
                        <div class="col-3">
                            <div class="h3 text-danger">{{ failed_tests }}</div>
                            <small class="text-muted">Failed</small>
                        </div>
                        <div class="col-3">
                            <div class="h3 text-warning">{{ needs_review_tests }}</div>
                            <small class="text-muted">Review</small>
                        </div>
                    </div>
                </div>
            </div>
            
            <!-- Feature Change Context Section (Only shown for feature_change mode) -->
            {% if feature_context %}
            <hr>
            <div class="feature-context-section">
                <h6 class="text-muted mb-3">
                    <i class="fas fa-pencil-alt"></i> Feature Change Context
                </h6>
                
                <!-- Change Description -->
                <div class="mb-3">
                    <strong>Expected Changes:</strong>
                    <div class="card bg-light mt-2">
                        <div class="card-body py-2">
                            <pre class="mb-0" style="white-space: pre-wrap;">{{ feature_context.change_description }}</pre>
                        </div>
                    </div>
                </div>
                
                <!-- Reference Images Gallery -->
                {% if feature_context.reference_image_urls %}
                <div class="mb-3">
                    <strong>Reference Images:</strong>
                    <div class="reference-images-gallery mt-2" id="referenceImagesGallery">
                        {% for img_url in feature_context.reference_image_urls %}
                        <div class="reference-image-card" data-index="{{ forloop.counter0 }}">
                            <img src="{{ img_url }}" alt="Reference Image {{ forloop.counter }}"
                                 class="reference-image-thumbnail"
                                 data-bs-toggle="modal" data-bs-target="#imageModal"
                                 data-image-url="{{ img_url }}">
                            <div class="reference-image-label">Reference {{ forloop.counter }}</div>
                        </div>
                        {% endfor %}
                    </div>
                </div>
                {% endif %}
            </div>
            {% endif %}
        </div>
    </div>
    
    <!-- Test Results Table -->
    <!-- ... existing test results table ... -->
</div>

<!-- Image Modal for Full-size View -->
<div class="modal fade" id="imageModal" tabindex="-1">
    <div class="modal-dialog modal-xl modal-dialog-centered">
        <div class="modal-content">
            <div class="modal-header">
                <h5 class="modal-title">Reference Image</h5>
                <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
            </div>
            <div class="modal-body text-center">
                <img src="" alt="Full size reference image" id="modalImage" 
                     style="max-width: 100%; max-height: 80vh;">
            </div>
        </div>
    </div>
</div>
{% endblock %}
```

### 7.2 CSS for Report Rendering

**File**: `static/visual_diff/css/report.css` (add to existing)

```css
/* ============================================
   Report Detail - Analysis Mode & Feature Context
   ============================================ */

/* Analysis Mode Badges */
.badge.bg-standard {
    background-color: #6c757d !important;
}

.badge.bg-regression {
    background-color: #dc3545 !important;
}

.badge.bg-feature_change {
    background-color: #0d6efd !important;
}

/* Feature Context Section */
.feature-context-section {
    background-color: #f8f9fa;
    border-radius: 8px;
    padding: 15px;
    margin-top: 15px;
}

.feature-context-section pre {
    font-family: inherit;
    font-size: 0.95rem;
    line-height: 1.5;
}

/* Reference Images Gallery */
.reference-images-gallery {
    display: flex;
    flex-wrap: wrap;
    gap: 15px;
}

.reference-image-card {
    position: relative;
    width: 150px;
    border-radius: 8px;
    overflow: hidden;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
    transition: transform 0.2s ease, box-shadow 0.2s ease;
    cursor: pointer;
}

.reference-image-card:hover {
    transform: translateY(-3px);
    box-shadow: 0 4px 15px rgba(0, 0, 0, 0.15);
}

.reference-image-thumbnail {
    width: 100%;
    height: 120px;
    object-fit: cover;
}

.reference-image-label {
    padding: 8px;
    text-align: center;
    font-size: 0.85rem;
    font-weight: 500;
    background-color: #f8f9fa;
    border-top: 1px solid #dee2e6;
}

/* Modal Image */
#modalImage {
    border-radius: 8px;
}

/* Responsive Adjustments */
@media (max-width: 768px) {
    .reference-image-card {
        width: 120px;
    }
    
    .reference-image-thumbnail {
        height: 90px;
    }
    
    .reference-image-label {
        font-size: 0.75rem;
        padding: 6px;
    }
}
```

### 7.3 JavaScript for Report Rendering

**File**: `static/visual_diff/js/report-detail.js` (update existing or create)

```javascript
/**
 * Report Detail Page - Analysis Mode and Reference Images Handler
 */

import CONFIG from './config.js';

class ReportDetailManager {
    constructor() {
        this.reportData = null;
    }
    
    /**
     * Initialize the manager
     */
    init() {
        this.setupImageModal();
        this.loadReportFromUrl();
    }
    
    /**
     * Load report data from URL parameter or session storage
     */
    async loadReportFromUrl() {
        const urlParams = new URLSearchParams(window.location.search);
        const reportId = urlParams.get('report_id');
        
        if (reportId) {
            // Check session storage first
            const cached = sessionStorage.getItem('viewReportData');
            if (cached) {
                try {
                    const data = JSON.parse(cached);
                    if (data.id === parseInt(reportId)) {
                        this.reportData = data;
                        this.renderAnalysisModeInfo(data);
                        sessionStorage.removeItem('viewReportData');
                        return;
                    }
                } catch (e) {
                    console.warn('Failed to parse cached report data');
                }
            }
            
            // Fetch from API
            await this.loadReportFromApi(reportId);
        }
    }
    
    /**
     * Load report from API
     * @param {number|string} reportId
     */
    async loadReportFromApi(reportId) {
        try {
            const response = await fetch(CONFIG.api.endpoints.reportDetail(reportId), {
                method: 'GET',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCsrfToken()
                },
                credentials: 'same-origin'
            });
            
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }
            
            const data = await response.json();
            this.reportData = data;
            this.renderAnalysisModeInfo(data);
            
        } catch (error) {
            console.error('Failed to load report:', error);
        }
    }
    
    /**
     * Render analysis mode badge and feature context
     * @param {Object} data - Report data from API
     */
    renderAnalysisModeInfo(data) {
        // Update analysis mode badge
        const badge = document.getElementById('analysisModesBadge');
        if (badge) {
            badge.className = `badge bg-${data.analysis_mode} fs-6`;
            badge.innerHTML = `
                <i class="fas ${this.getModeIcon(data.analysis_mode)}"></i>
                ${data.analysis_mode_display || data.analysis_mode}
            `;
        }
        
        // Render feature context if present
        if (data.feature_context) {
            this.renderFeatureContext(data.feature_context);
        }
    }
    
    /**
     * Get icon class for analysis mode
     * @param {string} mode
     * @returns {string}
     */
    getModeIcon(mode) {
        const icons = {
            standard: 'fa-check-circle',
            regression: 'fa-exclamation-triangle',
            feature_change: 'fa-pencil-alt'
        };
        return icons[mode] || 'fa-circle';
    }
    
    /**
     * Render feature context section
     * @param {Object} featureContext
     */
    renderFeatureContext(featureContext) {
        const container = document.querySelector('.feature-context-section');
        if (!container) {
            // Create the section if it doesn't exist in the template
            this.createFeatureContextSection(featureContext);
            return;
        }
        
        // Update change description
        const descPre = container.querySelector('pre');
        if (descPre) {
            descPre.textContent = featureContext.change_description || '';
        }
        
        // Render reference images
        const gallery = document.getElementById('referenceImagesGallery');
        if (gallery && featureContext.reference_image_urls?.length > 0) {
            gallery.innerHTML = featureContext.reference_image_urls.map((url, index) => `
                <div class="reference-image-card" data-index="${index}">
                    <img src="${url}" alt="Reference Image ${index + 1}"
                         class="reference-image-thumbnail"
                         data-bs-toggle="modal" data-bs-target="#imageModal"
                         data-image-url="${url}">
                    <div class="reference-image-label">Reference ${index + 1}</div>
                </div>
            `).join('');
            
            // Re-setup modal handlers
            this.setupImageModal();
        }
    }
    
    /**
     * Create feature context section dynamically
     * @param {Object} featureContext
     */
    createFeatureContextSection(featureContext) {
        const cardBody = document.querySelector('.card-body');
        if (!cardBody) return;
        
        const section = document.createElement('div');
        section.className = 'feature-context-section';
        section.innerHTML = `
            <hr>
            <h6 class="text-muted mb-3">
                <i class="fas fa-pencil-alt"></i> Feature Change Context
            </h6>
            
            <div class="mb-3">
                <strong>Expected Changes:</strong>
                <div class="card bg-light mt-2">
                    <div class="card-body py-2">
                        <pre class="mb-0" style="white-space: pre-wrap;">${this.escapeHtml(featureContext.change_description || '')}</pre>
                    </div>
                </div>
            </div>
            
            ${featureContext.reference_image_urls?.length > 0 ? `
            <div class="mb-3">
                <strong>Reference Images:</strong>
                <div class="reference-images-gallery mt-2" id="referenceImagesGallery">
                    ${featureContext.reference_image_urls.map((url, index) => `
                        <div class="reference-image-card" data-index="${index}">
                            <img src="${url}" alt="Reference Image ${index + 1}"
                                 class="reference-image-thumbnail"
                                 data-bs-toggle="modal" data-bs-target="#imageModal"
                                 data-image-url="${url}">
                            <div class="reference-image-label">Reference ${index + 1}</div>
                        </div>
                    `).join('')}
                </div>
            </div>
            ` : ''}
        `;
        
        cardBody.appendChild(section);
        this.setupImageModal();
    }
    
    /**
     * Setup image modal click handlers
     */
    setupImageModal() {
        const modal = document.getElementById('imageModal');
        const modalImage = document.getElementById('modalImage');
        
        if (!modal || !modalImage) return;
        
        // Add click handlers to thumbnails
        document.querySelectorAll('.reference-image-thumbnail').forEach(img => {
            img.addEventListener('click', (e) => {
                const imageUrl = e.target.getAttribute('data-image-url');
                if (imageUrl) {
                    modalImage.src = imageUrl;
                }
            });
        });
    }
    
    /**
     * Escape HTML to prevent XSS
     * @param {string} str
     * @returns {string}
     */
    escapeHtml(str) {
        const div = document.createElement('div');
        div.textContent = str;
        return div.innerHTML;
    }
    
    /**
     * Get CSRF token from cookie
     * @returns {string}
     */
    getCsrfToken() {
        const name = 'csrftoken';
        const cookies = document.cookie.split(';');
        for (let cookie of cookies) {
            const [key, value] = cookie.trim().split('=');
            if (key === name) return value;
        }
        return '';
    }
}

// Initialize on page load
document.addEventListener('DOMContentLoaded', () => {
    const manager = new ReportDetailManager();
    manager.init();
});

export { ReportDetailManager };
```

### 7.4 Reports List Table Update

**File**: `static/visual_diff/js/reports.js` (update existing)

Add analysis mode column to the reports table:

```javascript
// In ReportHistoryManager.createReportRow(), add analysis mode column:

createReportRow(report) {
    const row = document.createElement('tr');
    
    const date = new Date(report.analyzed_at).toLocaleString('en-US', {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
        hour: '2-digit',
        minute: '2-digit'
    });
    
    // Get mode badge color and icon
    const modeColors = {
        standard: 'secondary',
        regression: 'danger',
        feature_change: 'primary'
    };
    const modeIcons = {
        standard: 'fa-check-circle',
        regression: 'fa-exclamation-triangle',
        feature_change: 'fa-pencil-alt'
    };
    const modeColor = modeColors[report.analysis_mode] || 'secondary';
    const modeIcon = modeIcons[report.analysis_mode] || 'fa-circle';
    
    row.innerHTML = `
        <td>${date}</td>
        <td>
            <span class="jenkins-url" title="${this.escapeHtml(report.jenkins_url)}">
                ${this.escapeHtml(this.truncate(report.jenkins_url, 50))}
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
        <td>
            <div class="btn-group" role="group">
                <button type="button" class="btn btn-sm btn-primary view-report-btn" 
                        data-report-id="${report.id}">
                    <i class="fas fa-eye"></i> View
                </button>
                <button type="button" class="btn btn-sm btn-secondary reanalyze-btn" 
                        data-jenkins-url="${this.escapeHtml(report.jenkins_url)}">
                    <i class="fas fa-redo"></i> Re-analyze
                </button>
            </div>
        </td>
    `;
    
    // Add event listeners
    const viewBtn = row.querySelector('.view-report-btn');
    viewBtn?.addEventListener('click', () => this.viewReport(report.id));
    
    const reanalyzeBtn = row.querySelector('.reanalyze-btn');
    reanalyzeBtn?.addEventListener('click', () => this.reanalyze(report.jenkins_url));
    
    return row;
}
```

**Update Table Header** in `templates/visual_diff_ui/reports.html`:

```html
<thead class="table-light">
    <tr>
        <th>Date</th>
        <th>Jenkins URL</th>
        <th>Model</th>
        <th>Analysis Mode</th>  <!-- NEW COLUMN -->
        <th>Total Tests</th>
        <th>Failed</th>
        <th>Passed</th>
        <th>Needs Review</th>
        <th>Actions</th>
    </tr>
</thead>
```

---

## 8. Implementation Checklist

### Phase 1: UI Reorganization
- [ ] Update `analysis.html` with required/optional sections
- [ ] Add Bootstrap collapse for optional settings
- [ ] Add CSS styles for new layout
- [ ] Test responsive design

### Phase 2: Analysis Mode Dropdown
- [ ] Add analysis mode select element
- [ ] Create `analysis-mode.js` module
- [ ] Implement mode change handler
- [ ] Show/hide feature section

### Phase 3: Feature Change UI
- [ ] Add feature change section (hidden by default)
- [ ] Implement change description textarea
- [ ] Create reference image dropzone
- [ ] Add drag & drop handlers
- [ ] Add file validation

### Phase 4: MinIO Integration
- [ ] Implement `uploadFile()` method
- [ ] Add preview elements with loading state
- [ ] Handle upload success/error
- [ ] Update hidden input with data URIs
- [ ] Implement cleanup on page leave

### Phase 5: Form Integration
- [ ] Update `getFormData()` in main.js
- [ ] Include analysis_mode in request
- [ ] Include feature_context when applicable
- [ ] Test form submission

### Phase 6: Report Rendering (NEW)
- [ ] Add analysis mode badge to report header
- [ ] Create feature context section template
- [ ] Add reference images gallery with modal
- [ ] Update reports list table with mode column
- [ ] Add CSS styles for feature context display
- [ ] Implement `ReportDetailManager` class
- [ ] Load feature context from API with presigned URLs
- [ ] Test image modal functionality

### Phase 7: Testing
- [ ] Test standard mode (default)
- [ ] Test regression mode
- [ ] Test feature_change mode with description only
- [ ] Test feature_change mode with images
- [ ] Test file validation (size, type, count)
- [ ] Test drag & drop
- [ ] Test image removal
- [ ] Test mobile responsiveness
- [ ] Test report list with different modes
- [ ] Test report detail with reference images
- [ ] Test presigned URL regeneration

---

## Summary

This frontend design introduces:

1. **Reorganized Layout**: Required settings on top, optional collapsed
2. **Analysis Mode Dropdown**: Standard (default), Regression, Feature Change
3. **Feature Change UI**: Text area + image uploader with MinIO integration
4. **Drag & Drop Upload**: Modern file upload with previews
5. **Form Integration**: Updated getFormData() with mode support
6. **Report List Enhancement**: Analysis mode column with badge and icon
7. **Report Detail Enhancement**: Feature context section with reference images gallery
8. **Image Modal**: Full-size view of reference images from report

See [Backend Design](./REFACTORING_IMAGE_PROCESSOR_V2.md) for server-side implementation including:
- Database schema updates (analysis_mode, feature_context fields)
- Report save/load utilities
- MinIO object key storage for reference images
