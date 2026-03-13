/**
 * Downloads Management - Delete Modal Component
 * Manages the delete confirmation modal
 */

import { escapeHtml } from '../utils/helpers.js';

export class DeleteModalComponent {
    /**
     * @param {object} options - Component options
     * @param {string} options.modalId - Modal element ID
     * @param {Function} options.onConfirm - Confirm delete callback
     * @param {Function} options.showToast - Toast notification function
     */
    constructor(options) {
        this.modal = document.getElementById(options.modalId);
        this.fileNameElement = this.modal.querySelector('#deleteFileName');
        this.confirmBtn = this.modal.querySelector('#confirmDeleteBtn');
        this.onConfirm = options.onConfirm;
        this.showToast = options.showToast;
        
        this.bsModal = null;
        this.pendingFilename = null;
        
        this.init();
    }

    /**
     * Initialize component
     */
    init() {
        // Initialize Bootstrap modal
        if (window.bootstrap && window.bootstrap.Modal) {
            this.bsModal = new window.bootstrap.Modal(this.modal);
        }
        
        // Confirm delete handler
        this.confirmBtn.addEventListener('click', async () => {
            await this.handleConfirm();
        });
    }

    /**
     * Show delete confirmation modal
     * @param {string} filename - File name to delete
     */
    show(filename) {
        this.pendingFilename = filename;
        this.fileNameElement.textContent = filename;
        
        if (this.bsModal) {
            this.bsModal.show();
        }
    }

    /**
     * Hide modal
     */
    hide() {
        if (this.bsModal) {
            this.bsModal.hide();
        }
        this.pendingFilename = null;
    }

    /**
     * Handle confirm delete action
     */
    async handleConfirm() {
        if (!this.pendingFilename) return;
        
        const filename = this.pendingFilename;
        this.confirmBtn.disabled = true;
        
        try {
            await this.onConfirm(filename);
            this.showToast(`File "${filename}" deleted successfully`, 'success');
            this.hide();
        } catch (error) {
            this.showToast(error.message, 'error');
        } finally {
            this.confirmBtn.disabled = false;
        }
    }
}

export default DeleteModalComponent;








