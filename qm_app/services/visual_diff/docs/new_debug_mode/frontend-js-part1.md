# Debug Mode - JavaScript Implementation

## Table of Contents

1. [Analysis Mode Manager Extensions](#analysis-mode-manager-extensions)
2. [New Utility Files](#new-utility-files)
   - [helpers.js](#helpersjs-updated)
   - [validation.js](#validationjs-new-file)
3. [Form Validation](./frontend-js-part2.md)
4. [Cost Metrics Display](./frontend-js-part3.md)
5. [Report History Integration](./frontend-js-part4.md)

---

## Back to Overview

← [Frontend Overview](./frontend-overview.md)

---

## Analysis Mode Manager Extensions

### Updated: `analysis-mode.js` (Phase 1: URL Input Only)

> **Note**: Phase 1 implementation uses URL text inputs for baseline/actual/mismatch images. File upload is **NOT** supported for these images in Phase 1.
> 
> Helper functions are moved to `utils/` folder following project conventions.

```javascript
/**
 * Analysis Mode Handler (Extended for Debug Mode - Phase 1: URL Input Only)
 * 
 * For debug mode:
 * - baseline/actual/mismatch: URL text input only (no file upload)
 * - reference images: Reuses existing Feature Change mode uploader
 */

import { showToast } from './utils/toast.js';
import { 
    capitalize, 
    isValidUrlFormat, 
    getCsrfToken, 
    truncate, 
    generateSessionId, 
    readFileAsDataUri 
} from './utils/helpers.js';
import { testImageLoad, updateUrlStatus } from './utils/validation.js';
import CONFIG from './config.js';

const ANALYSIS_MODE_DESCRIPTIONS = {
    standard: 'Normal visual diff analysis with threshold tolerance',
    regression: 'Strict mode - all detectable differences are treated as potential failures',
    feature_change: 'Expected changes mode - describe changes',
    debug: 'Debug mode - enter image URLs directly without Jenkins URL'  // Updated description
};

class AnalysisModeManager {
    constructor() {
        // Feature change mode state
        this.uploadedImages = [];
        this.sessionId = null;
        
        // Debug mode state (URL-based for Phase 1)
        this.debugUrls = {
            baseline: null,
            actual: null,
            mismatch: null
        };
        this.debugUrlValidation = {
            baseline: { valid: false, validating: false },
            actual: { valid: false, validating: false },
            mismatch: { valid: false, validating: false }
        };
        this.validationTimeouts = {};
        // Note: sessionId is used for both feature_change and debug modes
        // debugSessionId removed - use sessionId with 'debug' prefix instead
    }
    
    /**
     * Initialize the manager
     */
    init() {
        this.setupAnalysisModeHandler();
        this.setupReferenceImageUploader();  // Existing - for feature_change and debug reference images
        this.setupDebugUrlInputs();          // NEW: URL inputs for debug mode
        this.setupCollapseIcon();
    }
    
    /**
     * Setup analysis mode dropdown handler
     */
    setupAnalysisModeHandler() {
        const modeSelect = document.getElementById('analysisMode');
        const helpText = document.getElementById('analysisModeHelp');
        const featureSection = document.getElementById('featureChangeSection');
        const debugSection = document.getElementById('debugModeSection');
        const jenkinsUrlGroup = document.getElementById('jenkinsUrlGroup');
        
        if (!modeSelect) return;
        
        modeSelect.addEventListener('change', (e) => {
            const mode = e.target.value;
            
            // Update help text
            if (helpText) {
                helpText.textContent = ANALYSIS_MODE_DESCRIPTIONS[mode] || '';
            }
            
            // Show/hide sections based on mode
            if (featureSection) {
                featureSection.style.display = mode === 'feature_change' ? 'block' : 'none';
            }
            
            if (debugSection) {
                debugSection.style.display = mode === 'debug' ? 'block' : 'none';
            }
            
            // Hide Jenkins URL for debug mode
            if (jenkinsUrlGroup) {
                jenkinsUrlGroup.style.display = mode === 'debug' ? 'none' : 'block';
            }
            
            // Generate session IDs using shared utility function
            if (mode === 'feature_change') {
                this.ensureSessionId('ref');
            } else if (mode === 'debug') {
                this.ensureSessionId('debug');
            }
        });
    }
    
    /**
     * Ensure a session ID exists (using utility function)
     * @param {string} prefix - Prefix for the session ID
     */
    ensureSessionId(prefix = 'session') {
        if (!this.sessionId) {
            this.sessionId = generateSessionId(prefix);
        }
    }
    
    /**
     * Setup debug URL text inputs (Phase 1: URL only, no file upload)
     */
    setupDebugUrlInputs() {
        const imageTypes = ['baseline', 'actual', 'mismatch'];
        
        imageTypes.forEach(type => {
            const inputId = `debug${capitalize(type)}Url`;
            const statusId = `debug${capitalize(type)}UrlStatus`;
            
            const urlInput = document.getElementById(inputId);
            const statusElement = document.getElementById(statusId);
            
            if (!urlInput) return;
            
            // Input event with debounced validation
            urlInput.addEventListener('input', (e) => {
                this.handleDebugUrlInput(type, e.target.value, statusElement);
            });
            
            // Blur event for immediate validation
            urlInput.addEventListener('blur', () => {
                this.validateDebugUrl(type, urlInput.value, statusElement);
            });
        });
    }
    
    /**
     * Handle URL input with debounce
     */
    handleDebugUrlInput(imageType, value, statusElement) {
        // Clear existing timeout
        if (this.validationTimeouts[imageType]) {
            clearTimeout(this.validationTimeouts[imageType]);
        }
        
        const url = value.trim();
        this.debugUrls[imageType] = url || null;
        this.debugUrlValidation[imageType] = { valid: false, validating: false };
        
        if (!url) {
            updateUrlStatus(statusElement, 'empty');
            this.validateDebugMode();
            return;
        }
        
        // Basic URL format validation
        if (!isValidUrlFormat(url)) {
            updateUrlStatus(statusElement, 'invalid', 'Invalid URL format');
            this.validateDebugMode();
            return;
        }
        
        // Debounced accessibility check
        updateUrlStatus(statusElement, 'validating');
        this.debugUrlValidation[imageType].validating = true;
        
        this.validationTimeouts[imageType] = setTimeout(() => {
            this.validateDebugUrl(imageType, url, statusElement);
        }, CONFIG.debug.urlValidationDebounceMs || 500);
    }
    
    /**
     * Validate URL accessibility
     */
    async validateDebugUrl(imageType, url, statusElement) {
        if (!url || this.debugUrlValidation[imageType].validating === false) return;
        
        this.debugUrlValidation[imageType].validating = true;
        updateUrlStatus(statusElement, 'validating');
        
        try {
            const result = await testImageLoad(url, CONFIG.debug.urlLoadTimeoutMs);
            
            if (result.valid) {
                this.debugUrlValidation[imageType] = { valid: true, validating: false };
                updateUrlStatus(statusElement, 'valid');
            } else {
                this.debugUrlValidation[imageType] = { valid: false, validating: false };
                updateUrlStatus(statusElement, 'invalid', result.error || 'Image not accessible');
            }
        } catch (error) {
            this.debugUrlValidation[imageType] = { valid: false, validating: false };
            updateUrlStatus(statusElement, 'invalid', 'Validation failed');
        }
        
        this.validateDebugMode();
    }
    
    /**
     * Validate debug mode form (URL-based)
     */
    validateDebugMode() {
        const hasValidBaseline = this.debugUrls.baseline && this.debugUrlValidation.baseline.valid;
        const hasValidActual = this.debugUrls.actual && this.debugUrlValidation.actual.valid;
        const hasValidMismatch = this.debugUrls.mismatch && this.debugUrlValidation.mismatch.valid;
        
        const isValid = (hasValidBaseline && hasValidActual) || hasValidMismatch;
        
        // Update validation UI
        const validationMsg = document.getElementById('debugValidationMessage');
        const startBtn = document.getElementById('startAnalysisBtn');
        
        if (validationMsg) {
            validationMsg.style.display = isValid ? 'none' : 'block';
        }
        
        // Only affect button if in debug mode
        const mode = document.getElementById('analysisMode')?.value;
        if (mode === 'debug' && startBtn) {
            startBtn.disabled = !isValid;
        }
        
        return isValid;
    }
    
    /**
     * Get form data (with debug URL support)
     */
    getFormData() {
        const mode = document.getElementById('analysisMode')?.value || 'standard';
        
        const data = {
            analysis_mode: mode
        };
        
        if (mode === 'feature_change') {
            data.feature_context = {
                change_description: document.getElementById('changeDescription')?.value || '',
                reference_image_urls: this.uploadedImages.map(img => img.data_uri),
                minio_object_keys: this.uploadedImages.map(img => img.object_key).filter(Boolean)
            };
        } else if (mode === 'debug') {
            // Debug mode data with URL inputs
            data.baseline_image_url = this.debugUrls.baseline || null;
            data.actual_image_url = this.debugUrls.actual || null;
            data.mismatch_image_url = this.debugUrls.mismatch || null;
            data.test_name = document.getElementById('debugTestName')?.value || 'Debug Analysis';
            data.vision_model = document.getElementById('debugVisionModel')?.value || 'openai/gpt-5.1-codex-mini';
            
            // Optional feature context (reference images use existing uploader)
            const changeDescription = document.getElementById('debugDescription')?.value || '';
            const referenceKeys = this.uploadedImages.map(img => img.object_key).filter(Boolean);
            
            if (changeDescription || referenceKeys.length > 0) {
                data.feature_context = {
                    change_description: changeDescription,
                    minio_object_keys: referenceKeys
                };
            }
        }
        
        return data;
    }
    
    /**
     * Set form data (with debug URL support)
     */
    setFormData(formData) {
        if (!formData) return;
        
        const modeSelect = document.getElementById('analysisMode');
        const helpText = document.getElementById('analysisModeHelp');
        const featureSection = document.getElementById('featureChangeSection');
        const debugSection = document.getElementById('debugModeSection');
        const jenkinsUrlGroup = document.getElementById('jenkinsUrlGroup');
        
        if (modeSelect && formData.analysis_mode) {
            modeSelect.value = formData.analysis_mode;
            
            if (helpText) {
                helpText.textContent = ANALYSIS_MODE_DESCRIPTIONS[formData.analysis_mode] || '';
            }
            
            // Show appropriate section
            if (featureSection) {
                featureSection.style.display = formData.analysis_mode === 'feature_change' ? 'block' : 'none';
            }
            
            if (debugSection) {
                debugSection.style.display = formData.analysis_mode === 'debug' ? 'block' : 'none';
            }
            
            if (jenkinsUrlGroup) {
                jenkinsUrlGroup.style.display = formData.analysis_mode === 'debug' ? 'none' : 'block';
            }
        }
        
        // Pre-fill debug mode URLs
        if (formData.analysis_mode === 'debug') {
            this.setDebugUrls(formData);
        }
    }
    
    /**
     * Set debug URLs from form data
     */
    setDebugUrls(formData) {
        this.generateDebugSessionId();
        
        // Pre-fill URL inputs
        const urlFields = ['baseline', 'actual', 'mismatch'];
        urlFields.forEach(type => {
            const urlValue = formData[`${type}_image_url`];
            const inputId = `debug${capitalize(type)}Url`;
            const urlInput = document.getElementById(inputId);
            
            if (urlInput && urlValue) {
                urlInput.value = urlValue;
                this.debugUrls[type] = urlValue;
                // Trigger validation
                const statusElement = document.getElementById(`debug${capitalize(type)}UrlStatus`);
                this.validateDebugUrl(type, urlValue, statusElement);
            }
        });
        
        // Pre-fill test name
        const testNameInput = document.getElementById('debugTestName');
        if (testNameInput && formData.test_name) {
            testNameInput.value = formData.test_name;
        }
        
        // Pre-fill description
        const descInput = document.getElementById('debugDescription');
        if (descInput && formData.feature_context?.change_description) {
            descInput.value = formData.feature_context.change_description;
        }
    }
    
    /**
     * Upload a single file to MinIO
     * Uses utility functions: readFileAsDataUri, getCsrfToken, truncate
     * @param {File} file
     */
    async uploadFile(file) {
        const previewId = 'preview-' + Date.now();
        this.addPreviewElement(previewId, file.name, null, true);
        
        try {
            // Using extracted utility function
            const dataUri = await readFileAsDataUri(file);
            
            const response = await fetch(CONFIG.api.endpoints.uploadReferenceImages, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': getCsrfToken()  // Using extracted utility
                },
                body: JSON.stringify({
                    images: [{ data_uri: dataUri, filename: file.name }],
                    session_id: this.sessionId
                })
            });
            
            const result = await response.json();
            
            if (result.success && result.images[0]) {
                const uploadedImage = result.images[0];
                this.updatePreviewElement(previewId, uploadedImage.data_uri, false);
                
                this.uploadedImages.push({
                    id: previewId,
                    filename: file.name,
                    data_uri: uploadedImage.data_uri,
                    presigned_url: uploadedImage.presigned_url,
                    object_key: uploadedImage.object_key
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
     * Add a preview element (uses truncate utility)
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
            <div class="filename">${truncate(filename, 12)}</div>
        `;
        
        preview.querySelector('.remove-btn').addEventListener('click', (e) => {
            e.stopPropagation();
            this.removeImage(id);
        });
        
        container.appendChild(preview);
    }
    
    // ... other existing methods (see original analysis-mode.js) ...
    
    /**
     * Cleanup session images (uses getCsrfToken utility)
     */
    async cleanup() {
        if (this.sessionId && this.uploadedImages.length > 0) {
            try {
                await fetch(`${CONFIG.api.endpoints.deleteReferenceImages}${this.sessionId}/`, {
                    method: 'DELETE',
                    headers: { 'X-CSRFToken': getCsrfToken() }  // Using extracted utility
                });
            } catch (e) {
                console.warn('Failed to cleanup session images:', e);
            }
        }
    }
    
    // Note: truncate() and getCsrfToken() are no longer class methods
    // They are imported from utils/helpers.js
}

// Export singleton
export const analysisModeManager = new AnalysisModeManager();

// Expose for inline onclick handlers
window.analysisModeManager = analysisModeManager;

// Auto-initialize on DOM ready
document.addEventListener('DOMContentLoaded', () => {
    analysisModeManager.init();
});
```

---

## New Utility Files

### `helpers.js` (Updated)

Add the following new helper functions to the existing `helpers.js`:

> **Note**: These functions are extracted from `analysis-mode.js` to promote code reusability and reduce duplication.

```javascript
// Add to existing helpers.js

/**
 * Capitalize first letter of a string
 * @param {string} str - String to capitalize
 * @returns {string} Capitalized string
 */
export function capitalize(str) {
    if (!str) return '';
    return str.charAt(0).toUpperCase() + str.slice(1);
}

/**
 * Check if URL format is valid (http/https)
 * @param {string} url - URL to validate
 * @returns {boolean} True if valid URL format
 */
export function isValidUrlFormat(url) {
    try {
        const urlObj = new URL(url);
        return ['http:', 'https:'].includes(urlObj.protocol);
    } catch {
        return false;
    }
}

/**
 * Get CSRF token from cookies
 * Extracted from AnalysisModeManager.getCsrfToken()
 * @returns {string} CSRF token value
 */
export function getCsrfToken() {
    const name = 'csrftoken';
    const cookies = document.cookie.split(';');
    for (let cookie of cookies) {
        const [key, value] = cookie.trim().split('=');
        if (key === name) return value;
    }
    return '';
}

/**
 * Truncate string to max length with ellipsis
 * Extracted from AnalysisModeManager.truncate()
 * @param {string} str - String to truncate
 * @param {number} maxLen - Maximum length
 * @returns {string} Truncated string
 */
export function truncate(str, maxLen) {
    return str && str.length > maxLen ? str.substring(0, maxLen) + '...' : str;
}

/**
 * Generate a unique session ID
 * Extracted from AnalysisModeManager.generateSessionId()
 * Used for both feature_change and debug modes
 * @param {string} prefix - Prefix for the session ID (e.g., 'ref', 'debug')
 * @returns {string} Unique session ID
 */
export function generateSessionId(prefix = 'session') {
    return prefix + '-' + Date.now().toString(36) + 
           Math.random().toString(36).substr(2, 5);
}

/**
 * Read a file as a data URI
 * Extracted from AnalysisModeManager.readFileAsDataUri()
 * @param {File} file - File object to read
 * @returns {Promise<string>} Promise resolving to data URI string
 */
export function readFileAsDataUri(file) {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result);
        reader.onerror = reject;
        reader.readAsDataURL(file);
    });
}

/**
 * Format time in milliseconds to human readable format
 * @param {number} ms - Time in milliseconds
 * @returns {string} Formatted time string
 */
export function formatTime(ms) {
    if (!ms) return 'N/A';
    if (ms < 1000) return `${ms}ms`;
    return `${(ms / 1000).toFixed(2)}s`;
}

/**
 * Format model identifier to display name
 * @param {string} model - Full model identifier (e.g., 'openai/gpt-5.1-codex-mini')
 * @returns {string} Display name (e.g., 'gpt-5.1-codex-mini')
 */
export function formatModel(model) {
    if (!model) return 'Unknown';
    // Extract model name from full identifier
    return model.includes('/') ? model.split('/').pop() : model;
}

/**
 * Calculate percentage of part to total
 * @param {number} part - Part value
 * @param {number} total - Total value
 * @returns {number} Percentage with 1 decimal place
 */
export function calcPercent(part, total) {
    if (!total) return 0;
    return ((part / total) * 100).toFixed(1);
}
```

### Utility Function Extraction Summary

The following table shows functions extracted from `analysis-mode.js` to utility files:

| Function | Original Location | New Location | Notes |
|----------|------------------|--------------|-------|
| `getCsrfToken()` | `AnalysisModeManager` class | `helpers.js` | Used for API requests |
| `truncate()` | `AnalysisModeManager` class | `helpers.js` | Used for display formatting |
| `generateSessionId()` | `generateSessionId()` + `generateDebugSessionId()` | `helpers.js` | **Unified** - accepts prefix parameter |
| `readFileAsDataUri()` | `AnalysisModeManager` class | `helpers.js` | Used for file uploads |

### `validation.js` (New File)

Create a new `validation.js` file for URL and form validation utilities:

```javascript
/**
 * Validation Utilities
 * URL and form validation functions for visual diff analysis
 */

/**
 * Test if image URL is loadable
 * @param {string} url - URL to test
 * @param {number} timeoutMs - Timeout in milliseconds (default: 5000)
 * @returns {Promise<{valid: boolean, error?: string, width?: number, height?: number}>}
 */
export function testImageLoad(url, timeoutMs = 5000) {
    return new Promise((resolve) => {
        const img = new Image();
        
        const timeout = setTimeout(() => {
            resolve({ valid: false, error: 'Timeout - image load took too long' });
        }, timeoutMs);
        
        img.onload = () => {
            clearTimeout(timeout);
            resolve({ valid: true, width: img.width, height: img.height });
        };
        
        img.onerror = () => {
            clearTimeout(timeout);
            // Try HEAD request as fallback (for CORS-restricted images)
            tryHeadRequest(url).then(resolve);
        };
        
        img.crossOrigin = 'anonymous';
        img.src = url;
    });
}

/**
 * Fallback HEAD request for CORS-restricted images
 * @param {string} url - URL to check
 * @returns {Promise<{valid: boolean, error?: string, note?: string}>}
 */
export async function tryHeadRequest(url) {
    try {
        await fetch(url, { method: 'HEAD', mode: 'no-cors' });
        // no-cors mode: if fetch succeeds without throwing, resource likely exists
        return { valid: true, note: 'CORS-restricted - validated via HEAD' };
    } catch (error) {
        return { valid: false, error: 'URL not accessible' };
    }
}

/**
 * Update URL status indicator element
 * @param {HTMLElement} statusElement - Element to update
 * @param {string} status - Status type: 'empty', 'validating', 'valid', 'invalid'
 * @param {string} message - Optional tooltip message
 */
export function updateUrlStatus(statusElement, status, message = '') {
    if (!statusElement) return;
    
    const statusConfig = {
        'empty': { icon: '', class: '', text: '' },
        'validating': { 
            icon: '<i class="fas fa-spinner fa-spin"></i>', 
            class: 'text-muted', 
            text: '' 
        },
        'valid': { 
            icon: '<i class="fas fa-check-circle text-success"></i>', 
            class: 'text-success', 
            text: '' 
        },
        'invalid': { 
            icon: '<i class="fas fa-times-circle text-danger"></i>', 
            class: 'text-danger', 
            text: '' 
        }
    };
    
    const config = statusConfig[status] || statusConfig['empty'];
    statusElement.innerHTML = config.icon;
    statusElement.title = message || '';
}

/**
 * Validate debug mode URLs (real-time validation with state)
 * Used by AnalysisModeManager.validateDebugMode()
 * @param {Object} debugUrls - Object with baseline, actual, mismatch URLs
 * @param {Object} debugUrlValidation - Validation state for each URL
 * @returns {{valid: boolean, errors: string[]}}
 */
export function validateDebugUrls(debugUrls, debugUrlValidation) {
    const hasValidBaseline = debugUrls.baseline && debugUrlValidation.baseline?.valid;
    const hasValidActual = debugUrls.actual && debugUrlValidation.actual?.valid;
    const hasValidMismatch = debugUrls.mismatch && debugUrlValidation.mismatch?.valid;
    
    const isValid = (hasValidBaseline && hasValidActual) || hasValidMismatch;
    
    const errors = [];
    if (!isValid) {
        errors.push('Please enter either (baseline + actual) URLs or mismatch URL');
    }
    
    return { valid: isValid, errors };
}

/**
 * Validate debug mode form data (for submission)
 * Validates form data before API submission
 * @param {Object} formData - Form data with baseline_image_url, actual_image_url, mismatch_image_url
 * @returns {{valid: boolean, errors: string[]}}
 */
export function validateDebugForm(formData) {
    const errors = [];
    
    const hasBaseline = formData.baseline_image_url && isValidUrlFormat(formData.baseline_image_url);
    const hasActual = formData.actual_image_url && isValidUrlFormat(formData.actual_image_url);
    const hasMismatch = formData.mismatch_image_url && isValidUrlFormat(formData.mismatch_image_url);
    
    if (!((hasBaseline && hasActual) || hasMismatch)) {
        errors.push('Please enter either (baseline + actual) URLs or mismatch URL');
    }
    
    return {
        valid: errors.length === 0,
        errors: errors
    };
}

/**
 * Check if URL format is valid (http/https)
 * Note: This is also in helpers.js - import from there if already imported,
 * or use this local copy if validation.js is the only import
 * @param {string} url - URL to validate
 * @returns {boolean} True if valid URL format
 */
export function isValidUrlFormat(url) {
    try {
        const urlObj = new URL(url);
        return ['http:', 'https:'].includes(urlObj.protocol);
    } catch {
        return false;
    }
}
```