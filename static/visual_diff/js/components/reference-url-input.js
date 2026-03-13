/**
 * Reusable Reference Images URL Input Component
 * 
 * Provides functionality for dynamically adding/removing URL input fields
 * for reference images. Can be embedded in multiple modes.
 * 
 * @module components/reference-url-input
 */

/**
 * Initialize reference URL input component
 * @param {string} containerId - ID of the container element
 * @param {string} addBtnId - ID of the "Add Reference URL" button
 * @param {string} inputClass - CSS class for the URL input fields
 */
export function initReferenceUrlInput(containerId, addBtnId, inputClass) {
    const container = document.getElementById(containerId);
    const addBtn = document.getElementById(addBtnId);
    
    if (!container || !addBtn) {
        console.warn(`Reference URL input not found: container=${containerId}, button=${addBtnId}`);
        return;
    }
    
    // Add click handler for "Add Reference URL" button
    addBtn.addEventListener('click', () => {
        addReferenceUrlField(container, inputClass);
    });
    
    // Setup remove handlers for existing fields
    setupRemoveHandlers(container);
}

/**
 * Add a new reference URL input field
 * @param {HTMLElement} container - Container element
 * @param {string} inputClass - CSS class for the URL input
 */
function addReferenceUrlField(container, inputClass) {
    const inputGroup = document.createElement('div');
    inputGroup.className = 'input-group mb-2';
    
    inputGroup.innerHTML = `
        <span class="input-group-text"><i class="fas fa-images"></i></span>
        <input type="url" class="form-control ${inputClass}" 
               placeholder="https://example.com/reference.png">
        <button type="button" class="btn btn-outline-danger btn-sm remove-reference-url-btn">
            <i class="fas fa-times"></i>
        </button>
    `;
    
    container.appendChild(inputGroup);
    
    // Add remove handler for the new field
    const removeBtn = inputGroup.querySelector('.remove-reference-url-btn');
    removeBtn.addEventListener('click', () => {
        removeReferenceUrlField(inputGroup, container);
    });
    
    // Show remove button on all fields if more than one exists
    updateRemoveButtonsVisibility(container);
}

/**
 * Remove a reference URL input field
 * @param {HTMLElement} inputGroup - Input group element to remove
 * @param {HTMLElement} container - Container element
 */
function removeReferenceUrlField(inputGroup, container) {
    inputGroup.remove();
    
    // Update visibility of remove buttons
    updateRemoveButtonsVisibility(container);
}

/**
 * Setup remove handlers for existing fields in the container
 * @param {HTMLElement} container - Container element
 */
function setupRemoveHandlers(container) {
    const removeButtons = container.querySelectorAll('.remove-reference-url-btn');
    
    removeButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            const inputGroup = btn.closest('.input-group');
            if (inputGroup) {
                removeReferenceUrlField(inputGroup, container);
            }
        });
    });
    
    // Initial visibility update
    updateRemoveButtonsVisibility(container);
}

/**
 * Update visibility of remove buttons
 * Show remove buttons only if there's more than one field
 * @param {HTMLElement} container - Container element
 */
function updateRemoveButtonsVisibility(container) {
    const inputGroups = container.querySelectorAll('.input-group');
    const showRemoveButtons = inputGroups.length > 1;
    
    inputGroups.forEach(group => {
        const removeBtn = group.querySelector('.remove-reference-url-btn');
        if (removeBtn) {
            removeBtn.style.display = showRemoveButtons ? 'inline-block' : 'none';
        }
    });
}

/**
 * Get all reference URLs from the component
 * @param {string} containerId - ID of the container element
 * @param {string} inputClass - CSS class for the URL input fields
 * @returns {string[]} Array of valid URL strings
 */
export function getReferenceUrls(containerId, inputClass) {
    const container = document.getElementById(containerId);
    if (!container) return [];
    
    const inputs = container.querySelectorAll(`.${inputClass}`);
    const urls = [];
    
    inputs.forEach(input => {
        const url = input.value.trim();
        if (url) {
            urls.push(url);
        }
    });
    
    return urls;
}

/**
 * Set reference URLs in the component
 * @param {string} containerId - ID of the container element
 * @param {string} addBtnId - ID of the "Add Reference URL" button
 * @param {string} inputClass - CSS class for the URL input fields
 * @param {string[]} urls - Array of URL strings to populate
 */
export function setReferenceUrls(containerId, addBtnId, inputClass, urls) {
    const container = document.getElementById(containerId);
    if (!container || !urls || urls.length === 0) return;
    
    // Clear existing inputs
    container.innerHTML = '';
    
    // Add an input field for each URL
    urls.forEach(url => {
        const inputGroup = document.createElement('div');
        inputGroup.className = 'input-group mb-2';
        
        inputGroup.innerHTML = `
            <span class="input-group-text"><i class="fas fa-images"></i></span>
            <input type="url" class="form-control ${inputClass}" 
                   placeholder="https://example.com/reference.png" value="${url}">
            <button type="button" class="btn btn-outline-danger btn-sm remove-reference-url-btn">
                <i class="fas fa-times"></i>
            </button>
        `;
        
        container.appendChild(inputGroup);
    });
    
    // If no URLs were added, add one empty field
    if (container.children.length === 0) {
        addReferenceUrlField(container, inputClass);
    }
    
    // Setup handlers
    setupRemoveHandlers(container);
}

/**
 * Clear all reference URL inputs
 * @param {string} containerId - ID of the container element
 * @param {string} inputClass - CSS class for the URL input fields
 */
export function clearReferenceUrls(containerId, inputClass) {
    const container = document.getElementById(containerId);
    if (!container) return;
    
    // Clear and reset to a single empty field
    container.innerHTML = `
        <div class="input-group mb-2">
            <span class="input-group-text"><i class="fas fa-images"></i></span>
            <input type="url" class="form-control ${inputClass}" 
                   placeholder="https://example.com/reference.png">
            <button type="button" class="btn btn-outline-danger btn-sm remove-reference-url-btn" 
                    style="display: none;">
                <i class="fas fa-times"></i>
            </button>
        </div>
    `;
    
    setupRemoveHandlers(container);
}
