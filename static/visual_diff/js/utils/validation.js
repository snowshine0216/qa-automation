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
