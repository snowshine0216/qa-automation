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
import { 
    initReferenceUrlInput, 
    getReferenceUrls, 
    setReferenceUrls 
} from './components/reference-url-input.js';
import CONFIG from './config.js';

const ANALYSIS_MODE_DESCRIPTIONS = {
    standard: 'Normal visual diff analysis with threshold tolerance',
    regression: 'Strict mode - all detectable differences are treated as potential failures',
    feature_change: 'Expected changes mode - describe changes',
    debug: 'Debug mode - enter image URLs directly without Jenkins URL'  // Updated description
};

const MAX_FILE_SIZE = 5 * 1024 * 1024;  // 5MB
const MAX_FILES = 5;
const ALLOWED_TYPES = ['image/png', 'image/jpeg', 'image/gif'];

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
    }
    
    /**
     * Initialize the manager
     */
    init() {
        this.setupAnalysisModeHandler();
        this.setupReferenceImageUploader();  // Existing - for feature_change and debug reference images
        this.setupDebugUrlInputs();          // NEW: URL inputs for debug mode
        this.setupDebugReferenceUrls();      // NEW: Reference URL component for debug mode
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
     * Setup debug reference URL component (reusable component)
     */
    setupDebugReferenceUrls() {
        initReferenceUrlInput(
            'debugReferenceUrlsContainer',
            'debugAddReferenceUrlBtn',
            'debug-reference-url'
        );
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
     * Uses utility functions: readFileAsDataUri, getCsrfToken, truncate
     * @param {File} file
     */
    async uploadFile(file) {
        // Create preview element with loading state
        const previewId = 'preview-' + Date.now();
        this.addPreviewElement(previewId, file.name, null, true);
        
        try {
            // Using extracted utility function
            const dataUri = await readFileAsDataUri(file);
            
            // Upload to MinIO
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
                
                // Update preview with actual image
                this.updatePreviewElement(previewId, uploadedImage.data_uri, false);
                
                // Store reference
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
            
            // Optional feature context
            const changeDescription = document.getElementById('debugDescription')?.value || '';
            const referenceImageUrls = getReferenceUrls('debugReferenceUrlsContainer', 'debug-reference-url');
            
            if (changeDescription || referenceImageUrls.length > 0) {
                data.feature_context = {
                    change_description: changeDescription,
                    reference_image_urls: referenceImageUrls
                };
            }
        }
        
        return data;
    }
    
    /**
     * Set form data (with debug URL support)
     */
    setFormData(data) {
        if (!data) return;
        
        // Set analysis mode dropdown
        const modeSelect = document.getElementById('analysisMode');
        const helpText = document.getElementById('analysisModeHelp');
        const featureSection = document.getElementById('featureChangeSection');
        const debugSection = document.getElementById('debugModeSection');
        const jenkinsUrlGroup = document.getElementById('jenkinsUrlGroup');
        
        if (modeSelect && data.analysis_mode) {
            modeSelect.value = data.analysis_mode;
            
            // Update help text
            if (helpText) {
                helpText.textContent = ANALYSIS_MODE_DESCRIPTIONS[data.analysis_mode] || '';
            }
            
            // Show appropriate section
            if (featureSection) {
                featureSection.style.display = data.analysis_mode === 'feature_change' ? 'block' : 'none';
            }
            
            if (debugSection) {
                debugSection.style.display = data.analysis_mode === 'debug' ? 'block' : 'none';
            }
            
            if (jenkinsUrlGroup) {
                jenkinsUrlGroup.style.display = data.analysis_mode === 'debug' ? 'none' : 'block';
            }
        }
        
        // Pre-fill debug mode URLs
        if (data.analysis_mode === 'debug') {
            this.setDebugUrls(data);
        }
        
        // Pre-fill feature context if mode is feature_change
        if (data.analysis_mode === 'feature_change' && data.feature_context) {
            this.setFeatureContext(data.feature_context);
        }
    }
    
    /**
     * Set debug URLs from form data
     */
    setDebugUrls(formData) {
        this.ensureSessionId('debug');
        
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
        
        // Pre-fill reference URLs using reusable component
        const referenceUrls = formData.feature_context?.reference_image_urls || [];
        if (referenceUrls.length > 0) {
            setReferenceUrls(
                'debugReferenceUrlsContainer',
                'debugAddReferenceUrlBtn',
                'debug-reference-url',
                referenceUrls
            );
        }
    }
    
    /**
     * Set feature context data (change description and reference images)
     * @param {Object} featureContext - Feature context with change_description and reference images
     */
    setFeatureContext(featureContext) {
        if (!featureContext) return;
        
        // Pre-fill change description
        const changeDescInput = document.getElementById('changeDescription');
        if (changeDescInput && featureContext.change_description) {
            changeDescInput.value = featureContext.change_description;
        }
        
        // Render existing reference images (pass all data types)
        const presignedUrls = featureContext.reference_image_presigned_urls || [];
        const dataUris = featureContext.reference_image_urls || [];
        const objectKeys = featureContext.minio_object_keys || [];
        
        // Use presigned URLs for display, fall back to data URIs
        const displayUrls = presignedUrls.length > 0 ? presignedUrls : dataUris;
        
        if (displayUrls.length > 0) {
            this.renderExistingImages({
                displayUrls: displayUrls,
                dataUris: dataUris,
                objectKeys: objectKeys
            });
        }
    }
    
    /**
     * Render existing reference images from stored report
     * @param {Object} options - { displayUrls, dataUris, objectKeys }
     */
    renderExistingImages({ displayUrls, dataUris = [], objectKeys = [] }) {
        const container = document.getElementById('referenceImagePreviews');
        if (!container) return;
        
        // Clear existing previews
        container.innerHTML = '';
        this.uploadedImages = [];
        
        displayUrls.forEach((displayUrl, index) => {
            const previewId = `preview-existing-${index}`;
            const filename = `Reference ${index + 1}`;
            
            // Create preview element
            const preview = document.createElement('div');
            preview.id = previewId;
            preview.className = 'reference-image-preview';
            
            preview.innerHTML = `
                <img src="${displayUrl}" alt="${filename}">
                <button type="button" class="remove-btn" data-id="${previewId}">
                    <i class="fas fa-times"></i>
                </button>
                <div class="filename">${filename}</div>
            `;
            
            // Remove button handler
            preview.querySelector('.remove-btn').addEventListener('click', (e) => {
                e.stopPropagation();
                this.removeImage(previewId);
            });
            
            container.appendChild(preview);
            
            // Store in uploadedImages array with all URL types
            this.uploadedImages.push({
                id: previewId,
                filename: filename,
                data_uri: dataUris[index] || null,
                presigned_url: displayUrl,
                object_key: objectKeys[index] || null
            });
        });
        
        // Update hidden input
        this.updateHiddenInput();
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
    
    /**
     * Handle clicking "View" button for a debug report.
     * Fetches report details and prefills image URL inputs.
     * 
     * @param {number} reportId - The report ID to view
     */
    async handleViewDebugReport(reportId) {
        try {
            // Fetch report details
            const response = await fetch(CONFIG.api.endpoints.reportDetail(reportId), {
                method: 'GET',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': getCsrfToken()
                },
                credentials: 'same-origin'
            });
            
            if (!response.ok) {
                throw new Error('Failed to fetch report details');
            }
            
            const reportData = await response.json();
            
            // Check if this is a debug mode report
            if (reportData.analysis_mode === 'debug') {
                // Switch to debug mode in the analysis mode selector
                this.setAnalysisMode('debug');
                
                // Extract image URLs from test_analyses (first test case)
                // Path: test_analyses[0].image_results[0].image_data.original_urls
                const testAnalysis = reportData.test_analyses?.[0];
                const imageResult = testAnalysis?.image_results?.[0];
                if (imageResult?.image_data?.original_urls) {
                    this.prefillDebugImageUrls(imageResult.image_data.original_urls);
                }
            }
            
            return reportData;
            
        } catch (error) {
            console.error('Error loading debug report:', error);
            showToast(`Failed to load report details: ${error.message}`, 'error', 5000);
            throw error;
        }
    }
    
    /**
     * Prefill debug mode image URL input fields.
     * 
     * @param {Object} originalUrls - Original URLs object from API response (image_data.original_urls)
     * @param {string} originalUrls.baseline - Baseline image URL
     * @param {string} originalUrls.current - Current/actual image URL
     * @param {string} originalUrls.mismatch - Mismatch image URL (may be null)
     */
    prefillDebugImageUrls(originalUrls) {
        const fields = {
            'debugBaselineUrl': originalUrls.baseline,
            'debugActualUrl': originalUrls.current,
            'debugMismatchUrl': originalUrls.mismatch
        };
        
        for (const [fieldId, url] of Object.entries(fields)) {
            const input = document.getElementById(fieldId);
            const statusElement = document.getElementById(`${fieldId}Status`);
            
            if (input && url) {
                input.value = url;
                // Trigger validation after prefilling
                input.dispatchEvent(new Event('input', { bubbles: true }));
                
                // Update status indicator to show "prefilled"
                if (statusElement) {
                    updateUrlStatus(statusElement, 'valid', 'Prefilled from report');
                }
                
                // Update internal state
                const imageType = fieldId.replace('debug', '').replace('Url', '').toLowerCase();
                this.debugUrls[imageType] = url;
                this.debugUrlValidation[imageType] = { valid: true, validating: false };
            }
        }
        
        // Validate debug mode after prefilling
        this.validateDebugMode();
        
        // CRITICAL FIX: Force hide validation message if any valid URL combo exists
        const hasValidUrls = (this.debugUrls.baseline && this.debugUrls.actual) || this.debugUrls.mismatch;
        if (hasValidUrls) {
            const validationMsg = document.getElementById('debugValidationMessage');
            if (validationMsg) {
                validationMsg.style.display = 'none';
            }
            
            // Also enable the submit button
            const startBtn = document.getElementById('startAnalysisBtn');
            if (startBtn) {
                startBtn.disabled = false;
            }
        }
        
        // Scroll to image URL section if not visible
        const debugSection = document.getElementById('debugModeSection');
        if (debugSection) {
            debugSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }
    }
    
    /**
     * Set the analysis mode programmatically
     * @param {string} mode - Mode to set ('standard', 'regression', 'feature_change', 'debug')
     */
    setAnalysisMode(mode) {
        const modeSelect = document.getElementById('analysisMode');
        if (modeSelect && modeSelect.value !== mode) {
            modeSelect.value = mode;
            // Trigger change event to update UI
            modeSelect.dispatchEvent(new Event('change', { bubbles: true }));
        }
    }
}

// Export singleton
export const analysisModeManager = new AnalysisModeManager();

// Expose for inline onclick handlers
window.analysisModeManager = analysisModeManager;

// Auto-initialize on DOM ready
document.addEventListener('DOMContentLoaded', () => {
    analysisModeManager.init();
});
