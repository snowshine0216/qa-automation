/**
 * Downloads Management - Toast Notification Component
 * Provides non-blocking user notifications
 */

import CONFIG from '../config.js';

export class ToastComponent {
    constructor() {
        this.container = null;
        this.init();
    }

    /**
     * Initialize toast container
     */
    init() {
        // Create toast container if not exists
        this.container = document.getElementById('toastContainer');
        if (!this.container) {
            this.container = document.createElement('div');
            this.container.id = 'toastContainer';
            this.container.className = 'toast-container position-fixed bottom-0 end-0 p-3';
            this.container.style.zIndex = '1055';
            document.body.appendChild(this.container);
        }
    }

    /**
     * Show a toast notification
     * @param {string} message - Message to display
     * @param {string} type - 'success', 'error', 'warning', 'info'
     * @param {number} duration - Duration in ms (default from config)
     */
    show(message, type = 'info', duration = CONFIG.ui.toastDurationMs) {
        const icons = {
            'success': 'fa-check-circle',
            'error': 'fa-exclamation-circle',
            'warning': 'fa-exclamation-triangle',
            'info': 'fa-info-circle'
        };
        
        const bgColors = {
            'success': 'bg-success',
            'error': 'bg-danger',
            'warning': 'bg-warning',
            'info': 'bg-info'
        };
        
        const textColors = {
            'success': 'text-white',
            'error': 'text-white',
            'warning': 'text-dark',
            'info': 'text-white'
        };

        const toastId = `toast-${Date.now()}`;
        const icon = icons[type] || icons.info;
        const bgColor = bgColors[type] || bgColors.info;
        const textColor = textColors[type] || textColors.info;

        const toastHtml = `
            <div id="${toastId}" class="toast align-items-center ${bgColor} ${textColor} border-0" role="alert" aria-live="assertive" aria-atomic="true">
                <div class="d-flex">
                    <div class="toast-body">
                        <i class="fas ${icon} me-2"></i>
                        ${message}
                    </div>
                    <button type="button" class="btn-close ${textColor === 'text-white' ? 'btn-close-white' : ''} me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button>
                </div>
            </div>
        `;

        this.container.insertAdjacentHTML('beforeend', toastHtml);
        
        const toastElement = document.getElementById(toastId);
        
        // Use Bootstrap toast if available
        if (window.bootstrap && window.bootstrap.Toast) {
            const toast = new window.bootstrap.Toast(toastElement, {
                autohide: true,
                delay: duration
            });
            toast.show();
            
            // Clean up after hidden
            toastElement.addEventListener('hidden.bs.toast', () => {
                toastElement.remove();
            });
        } else {
            // Fallback: manually show and hide
            toastElement.classList.add('show');
            setTimeout(() => {
                toastElement.classList.remove('show');
                setTimeout(() => toastElement.remove(), 300);
            }, duration);
        }
    }
}

// Factory function for easy use
let toastInstance = null;

export function showToast(message, type = 'info', duration) {
    if (!toastInstance) {
        toastInstance = new ToastComponent();
    }
    toastInstance.show(message, type, duration);
}

export default ToastComponent;








