/**
 * RCA Generation Modal Component
 * Displays RCA generation progress and allows editing before saving to Jira
 * Following the WorkflowProgressModal pattern from WORKFLOW_PROGRESS_MODAL_IMPLEMENTATION.md
 */
export default class RcaModal {
    constructor() {
        this.modalId = 'rcaGenerationModal';
        this.modalElement = null;
        this.bsModal = null;
        this.currentMode = null; // 'single', 'batch', 'progress'
        this.rcaData = {};
        this.autoHideTimeout = null;
    }

    /**
     * Initialize the modal
     */
    init() {
        this.modalElement = document.getElementById(this.modalId);
        
        if (this.modalElement) {
            this.bsModal = new bootstrap.Modal(this.modalElement, {
                backdrop: 'static',
                keyboard: false
            });
        }
    }

    /**
     * Reset modal to initial state
     * IMPORTANT: This prevents cached state from showing when modal is reopened
     */
    reset() {
        this.clearAutoHideTimeout();
        this.currentMode = null;
        this.rcaData = {};
        
        // Reset modal title to default
        const modalTitle = this.modalElement?.querySelector('.modal-title');
        if (modalTitle) {
            modalTitle.innerHTML = '<i class="fas fa-magic me-2"></i>RCA Generation';
        }
        
        // Reset progress indicator to default structure
        const progressIndicator = document.getElementById('rcaProgressIndicator');
        if (progressIndicator) {
            progressIndicator.innerHTML = `
                <div class="text-center py-4">
                    <div class="spinner-border text-primary mb-3" role="status">
                        <span class="visually-hidden">Loading...</span>
                    </div>
                    <div id="rcaProgressText" class="text-muted">Initializing...</div>
                    <div class="progress mt-3" style="height: 6px;">
                        <div id="rcaProgressBar" class="progress-bar progress-bar-striped progress-bar-animated" 
                             role="progressbar" style="width: 0%">0%</div>
                    </div>
                </div>
            `;
            progressIndicator.style.display = 'none';
        }
        
        // Reset single editor
        const singleEditor = document.getElementById('singleRcaEditor');
        if (singleEditor) {
            singleEditor.style.display = 'none';
            const issueKeyEl = document.getElementById('rcaIssueKey');
            const contentEditor = document.getElementById('rcaContentEditor');
            if (issueKeyEl) issueKeyEl.textContent = '';
            if (contentEditor) contentEditor.value = '';
        }
        
        // Reset labels input
        const labelsInput = document.getElementById('rcaLabelsInput');
        if (labelsInput) labelsInput.value = '';
        
        // Reset batch editor
        const batchEditor = document.getElementById('batchRcaEditor');
        if (batchEditor) {
            batchEditor.style.display = 'none';
            const batchList = document.getElementById('batchRcaList');
            if (batchList) batchList.innerHTML = '';
        }
        
        // Reset update button state
        const updateBtn = document.getElementById('updateRcaBtn');
        if (updateBtn) updateBtn.disabled = true;
    }

    /**
     * Show the modal
     */
    show() {
        if (!this.bsModal) {
            this.init();
        }
        
        this.clearAutoHideTimeout();
        
        if (this.bsModal) {
            this.bsModal.show();
        }
    }

    /**
     * Hide the modal
     */
    hide() {
        this.clearAutoHideTimeout();
        if (this.bsModal) {
            this.bsModal.hide();
        }
    }

    /**
     * Show progress indicator
     * @param {string} message - Progress message
     * @param {number} percentage - Progress percentage (0-100)
     */
    showProgress(message, percentage = 0) {
        // Reset modal state to clear any cached success/error state
        // Only reset on initial progress (0%) to avoid resetting during updates
        if (percentage === 0) {
            this.reset();
        }
        
        this.currentMode = 'progress';
        this.show();
        
        // Hide editors
        const singleEditor = document.getElementById('singleRcaEditor');
        const batchEditor = document.getElementById('batchRcaEditor');
        const progressIndicator = document.getElementById('rcaProgressIndicator');
        
        if (singleEditor) singleEditor.style.display = 'none';
        if (batchEditor) batchEditor.style.display = 'none';
        if (progressIndicator) progressIndicator.style.display = 'block';
        
        // Update progress
        const progressText = document.getElementById('rcaProgressText');
        const progressBar = document.getElementById('rcaProgressBar');
        
        if (progressText) progressText.textContent = message;
        if (progressBar) {
            progressBar.style.width = `${percentage}%`;
            progressBar.textContent = `${Math.round(percentage)}%`;
        }
    }

    /**
     * Show single RCA editor
     * @param {string} issueKey - Issue key
     * @param {string} rcaContent - Generated RCA content
     */
    showSingleRca(issueKey, rcaContent) {
        // Reset modal state to clear any cached success/error state
        this.resetModalTitle();
        this.clearAutoHideTimeout();
        
        this.currentMode = 'single';
        this.rcaData = { [issueKey]: rcaContent };
        this.show();
        
        // Hide progress and batch editor
        const progressIndicator = document.getElementById('rcaProgressIndicator');
        const batchEditor = document.getElementById('batchRcaEditor');
        const singleEditor = document.getElementById('singleRcaEditor');
        
        if (progressIndicator) progressIndicator.style.display = 'none';
        if (batchEditor) batchEditor.style.display = 'none';
        if (singleEditor) singleEditor.style.display = 'block';
        
        // Populate single editor
        const issueKeyEl = document.getElementById('rcaIssueKey');
        const contentEditor = document.getElementById('rcaContentEditor');
        
        if (issueKeyEl) issueKeyEl.textContent = issueKey;
        if (contentEditor) contentEditor.value = rcaContent;
        
        // Enable update button
        const updateBtn = document.getElementById('updateRcaBtn');
        if (updateBtn) updateBtn.disabled = false;
    }

    /**
     * Show batch RCA editor
     * @param {Object} rcaResults - Object with issue keys as keys and RCA content as values
     */
    showBatchRca(rcaResults) {
        // Reset modal state to clear any cached success/error state
        this.resetModalTitle();
        this.clearAutoHideTimeout();
        
        this.currentMode = 'batch';
        this.rcaData = rcaResults;
        this.show();
        
        // Hide progress and single editor
        const progressIndicator = document.getElementById('rcaProgressIndicator');
        const singleEditor = document.getElementById('singleRcaEditor');
        const batchEditor = document.getElementById('batchRcaEditor');
        
        if (progressIndicator) progressIndicator.style.display = 'none';
        if (singleEditor) singleEditor.style.display = 'none';
        if (batchEditor) batchEditor.style.display = 'block';
        
        // Populate batch editor
        const batchList = document.getElementById('batchRcaList');
        if (batchList) {
            batchList.innerHTML = '';
            
            Object.entries(rcaResults).forEach(([issueKey, rcaContent]) => {
                const itemHtml = `
                    <div class="card mb-3" data-issue-key="${issueKey}">
                        <div class="card-header">
                            <strong>${issueKey}</strong>
                        </div>
                        <div class="card-body">
                            <textarea 
                                class="form-control batch-rca-editor" 
                                rows="6"
                                data-issue-key="${issueKey}"
                            >${this.escapeHtml(rcaContent)}</textarea>
                        </div>
                    </div>
                `;
                batchList.insertAdjacentHTML('beforeend', itemHtml);
            });
        }
        
        // Enable update button
        const updateBtn = document.getElementById('updateRcaBtn');
        if (updateBtn) updateBtn.disabled = false;
    }

    /**
     * Reset modal title to default state
     * Lighter weight than full reset() - just restores the title
     */
    resetModalTitle() {
        const modalTitle = this.modalElement?.querySelector('.modal-title');
        if (modalTitle) {
            modalTitle.innerHTML = '<i class="fas fa-magic me-2"></i>RCA Generation';
        }
    }

    /**
     * Show success state
     * @param {string} message - Success message
     */
    showSuccess(message) {
        // Update modal title
        const modalTitle = this.modalElement?.querySelector('.modal-title');
        if (modalTitle) {
            modalTitle.innerHTML = '<i class="fas fa-check-circle text-success me-2"></i>Success';
        }
        
        // Hide all editors and progress
        const singleEditor = document.getElementById('singleRcaEditor');
        const batchEditor = document.getElementById('batchRcaEditor');
        const progressIndicator = document.getElementById('rcaProgressIndicator');
        
        if (singleEditor) singleEditor.style.display = 'none';
        if (batchEditor) batchEditor.style.display = 'none';
        if (progressIndicator) {
            progressIndicator.style.display = 'block';
            progressIndicator.innerHTML = `
                <div class="text-center py-4">
                    <i class="fas fa-check-circle text-success" style="font-size: 48px;"></i>
                    <div class="mt-3 text-success">${this.escapeHtml(message)}</div>
                </div>
            `;
        }
        
        // Auto-hide after 2 seconds
        this.autoHideTimeout = setTimeout(() => {
            this.hide();
        }, 2000);
    }

    /**
     * Show error state
     * @param {string} message - Error message
     */
    showError(message) {
        // Update modal title
        const modalTitle = this.modalElement?.querySelector('.modal-title');
        if (modalTitle) {
            modalTitle.innerHTML = '<i class="fas fa-exclamation-triangle text-danger me-2"></i>Error';
        }
        
        // Hide all editors and show error in progress area
        const singleEditor = document.getElementById('singleRcaEditor');
        const batchEditor = document.getElementById('batchRcaEditor');
        const progressIndicator = document.getElementById('rcaProgressIndicator');
        
        if (singleEditor) singleEditor.style.display = 'none';
        if (batchEditor) batchEditor.style.display = 'none';
        if (progressIndicator) {
            progressIndicator.style.display = 'block';
            progressIndicator.innerHTML = `
                <div class="text-center py-4">
                    <i class="fas fa-exclamation-triangle text-danger" style="font-size: 48px;"></i>
                    <div class="mt-3 text-danger">${this.escapeHtml(message)}</div>
                    <small class="text-muted d-block mt-2">Please check the console for more details.</small>
                </div>
            `;
        }
        
        // Auto-hide after 3 seconds
        this.autoHideTimeout = setTimeout(() => {
            this.hide();
        }, 3000);
    }

    /**
     * Get edited RCA data including optional labels
     * @returns {Object} Object with rcaData (issue key -> RCA content) and labels (comma-separated string or null)
     */
    getEditedRcaData() {
        let rcaData = {};
        
        if (this.currentMode === 'single') {
            const contentEditor = document.getElementById('rcaContentEditor');
            const issueKey = Object.keys(this.rcaData)[0];
            rcaData = {
                [issueKey]: contentEditor?.value || ''
            };
        } else if (this.currentMode === 'batch') {
            const editors = document.querySelectorAll('.batch-rca-editor');
            editors.forEach(editor => {
                const issueKey = editor.dataset.issueKey;
                rcaData[issueKey] = editor.value;
            });
        }
        
        // Get labels value (comma-separated string)
        const labelsInput = document.getElementById('rcaLabelsInput');
        const labelsRaw = labelsInput?.value?.trim() || null;
        
        return {
            rcaData: rcaData,  // { issueKey: rcaContent } object
            labels: labelsRaw  // optional comma-separated labels string (e.g., "label1, label2")
        };
    }

    /**
     * Clear auto-hide timeout
     */
    clearAutoHideTimeout() {
        if (this.autoHideTimeout) {
            clearTimeout(this.autoHideTimeout);
            this.autoHideTimeout = null;
        }
    }

    /**
     * Escape HTML
     */
    escapeHtml(unsafe) {
        if (!unsafe) return '';
        return unsafe
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }
}
