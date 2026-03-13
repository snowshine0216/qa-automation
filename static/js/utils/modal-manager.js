/**
 * Modal Manager
 * Centralized modal management for Bootstrap 5 modals
 */

export class ModalManager {
    constructor(modalId) {
        this.modalId = modalId;
        this.modalElement = document.getElementById(modalId);
        this.modal = null;
    }
    
    show(options = {}) {
        if (!this.modalElement) {
            console.error(`Modal ${this.modalId} not found`);
            return;
        }
        
        // Update content if provided
        if (options.title) {
            this.setTitle(options.title);
        }
        if (options.message) {
            this.setMessage(options.message);
        }
        
        // Show modal using Bootstrap 5
        if (typeof bootstrap !== 'undefined' && bootstrap.Modal) {
            // Get existing instance or create new one
            this.modal = bootstrap.Modal.getInstance(this.modalElement) || 
                         new bootstrap.Modal(this.modalElement);
            this.modal.show();
        } else if (typeof $ !== 'undefined') {
            $(this.modalElement).modal('show');
        }
    }
    
    hide() {
        if (!this.modalElement) {
            return;
        }
        
        // Use Bootstrap's getInstance to get the existing modal instance
        if (typeof bootstrap !== 'undefined' && bootstrap.Modal) {
            const existingModal = bootstrap.Modal.getInstance(this.modalElement);
            if (existingModal) {
                existingModal.hide();
            }
        } else if (typeof $ !== 'undefined') {
            $(this.modalElement).modal('hide');
        }
        
        // Also remove backdrop manually in case of race conditions
        this.cleanupBackdrop();
    }
    
    /**
     * Force cleanup of modal backdrop
     * Handles edge cases where backdrop remains after quick modal transitions
     */
    cleanupBackdrop() {
        // Remove any lingering backdrops
        setTimeout(() => {
            const backdrops = document.querySelectorAll('.modal-backdrop');
            backdrops.forEach(backdrop => {
                // Only remove if no modals are currently shown
                const visibleModals = document.querySelectorAll('.modal.show');
                if (visibleModals.length === 0) {
                    backdrop.remove();
                }
            });
            // Remove modal-open class from body if no modals are shown
            const visibleModals = document.querySelectorAll('.modal.show');
            if (visibleModals.length === 0) {
                document.body.classList.remove('modal-open');
                document.body.style.removeProperty('overflow');
                document.body.style.removeProperty('padding-right');
            }
        }, 150);
    }
    
    setTitle(title) {
        const titleElement = this.modalElement?.querySelector('.modal-title');
        if (titleElement) {
            titleElement.textContent = title;
        }
    }
    
    setMessage(message) {
        const bodyElement = this.modalElement?.querySelector('.modal-body');
        if (bodyElement) {
            bodyElement.innerHTML = message;
        }
    }
    
    setProgress(percentage) {
        const progressBar = this.modalElement?.querySelector('.progress-bar');
        if (progressBar) {
            progressBar.style.width = `${percentage}%`;
            progressBar.setAttribute('aria-valuenow', percentage);
        }
    }
    
    updateMessage(message) {
        const messageElement = this.modalElement?.querySelector('#loading-message');
        if (messageElement) {
            messageElement.textContent = message;
        }
    }
}

// Singleton instance for loading modal to ensure consistent state
let loadingModalInstance = null;

/**
 * Convenience function to show loading modal
 * @param {string} message - Message to display
 * @returns {ModalManager} Modal manager instance
 */
export function showLoadingModal(message = 'Loading...') {
    // Reuse singleton instance
    if (!loadingModalInstance) {
        loadingModalInstance = new ModalManager('loadingModal');
    }
    loadingModalInstance.show({ message });
    return loadingModalInstance;
}

/**
 * Convenience function to hide loading modal
 */
export function hideLoadingModal() {
    // Use singleton instance if available
    if (loadingModalInstance) {
        loadingModalInstance.hide();
    } else {
        // Fallback: create instance and hide using Bootstrap's getInstance
        const modal = new ModalManager('loadingModal');
        modal.hide();
    }
}

/**
 * Toast notification container ID
 */
const TOAST_CONTAINER_ID = 'toastContainer';

/**
 * Get or create toast container
 * @returns {HTMLElement} Toast container element
 */
function getToastContainer() {
    let container = document.getElementById(TOAST_CONTAINER_ID);
    if (!container) {
        container = document.createElement('div');
        container.id = TOAST_CONTAINER_ID;
        container.className = 'toast-container position-fixed top-0 end-0 p-3';
        container.style.zIndex = '1080';
        document.body.appendChild(container);
    }
    return container;
}

/**
 * Show a toast notification
 * Non-blocking user feedback following frontend conventions
 * 
 * @param {string} message - Message to display
 * @param {string} type - Type: 'success', 'error', 'warning', 'info'
 * @param {number} duration - Auto-hide duration in ms (default: 3000)
 */
export function showToast(message, type = 'info', duration = 3000) {
    const container = getToastContainer();
    
    // Map type to Bootstrap classes and icons
    const typeConfig = {
        success: { bg: 'bg-success', icon: 'fa-check-circle', text: 'text-white' },
        error: { bg: 'bg-danger', icon: 'fa-exclamation-circle', text: 'text-white' },
        warning: { bg: 'bg-warning', icon: 'fa-exclamation-triangle', text: 'text-dark' },
        info: { bg: 'bg-info', icon: 'fa-info-circle', text: 'text-white' }
    };
    
    const config = typeConfig[type] || typeConfig.info;
    const toastId = `toast-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
    
    // Create toast HTML
    const toastHtml = `
        <div id="${toastId}" class="toast align-items-center ${config.bg} ${config.text} border-0" 
             role="alert" aria-live="assertive" aria-atomic="true">
            <div class="d-flex">
                <div class="toast-body d-flex align-items-center">
                    <i class="fas ${config.icon} me-2"></i>
                    <span>${escapeHtmlForToast(message)}</span>
                </div>
                <button type="button" class="btn-close ${config.text === 'text-white' ? 'btn-close-white' : ''} me-2 m-auto" 
                        data-bs-dismiss="toast" aria-label="Close"></button>
            </div>
        </div>
    `;
    
    // Insert toast
    container.insertAdjacentHTML('beforeend', toastHtml);
    const toastElement = document.getElementById(toastId);
    
    // Initialize and show using Bootstrap
    if (typeof bootstrap !== 'undefined' && bootstrap.Toast) {
        const toast = new bootstrap.Toast(toastElement, {
            autohide: duration > 0,
            delay: duration
        });
        
        // Remove from DOM after hidden
        toastElement.addEventListener('hidden.bs.toast', () => {
            toastElement.remove();
        });
        
        toast.show();
    } else {
        // Fallback without Bootstrap
        toastElement.classList.add('show');
        if (duration > 0) {
            setTimeout(() => {
                toastElement.classList.remove('show');
                setTimeout(() => toastElement.remove(), 300);
            }, duration);
        }
    }
}

/**
 * Escape HTML for toast messages
 * @param {string} text - Text to escape
 * @returns {string} Escaped HTML
 */
function escapeHtmlForToast(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

