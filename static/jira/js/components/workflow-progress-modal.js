/**
 * Workflow Progress Modal Component
 * Displays stage-by-stage progress for multi-stage workflows
 * Following the pattern from WORKFLOW_PROGRESS_MODAL_IMPLEMENTATION.md
 * 
 * Workflow stages for Jira Test Set Copy:
 * - Stage 1/2: Submitting Job (pending_confirmation)
 * - Stage 2/2: Confirming and Executing Job (running)
 */
export default class WorkflowProgressModal {
    constructor() {
        this.modalId = 'workflowProgressModal';
        this.modalElement = null;
        this.bsModal = null;
        this.currentStage = 0;
        this.totalStages = 2;
        this.autoHideTimeout = null;
    }

    /**
     * Initialize the modal (creates DOM if not exists)
     */
    init() {
        // Check if modal already exists
        this.modalElement = document.getElementById(this.modalId);
        
        if (!this.modalElement) {
            // Create modal DOM
            this.createModalDOM();
            this.modalElement = document.getElementById(this.modalId);
        }
        
        // Initialize Bootstrap modal
        if (this.modalElement) {
            this.bsModal = new bootstrap.Modal(this.modalElement, {
                backdrop: 'static',  // Prevent closing by clicking outside
                keyboard: false      // Prevent closing with ESC key during workflow
            });
        }
    }

    /**
     * Create modal DOM structure
     */
    createModalDOM() {
        const modalHTML = `
            <div class="modal fade" id="${this.modalId}" tabindex="-1" aria-hidden="true">
                <div class="modal-dialog modal-dialog-centered">
                    <div class="modal-content">
                        <div class="modal-header border-0 pb-0">
                            <h5 class="modal-title">
                                <i class="fas fa-tasks me-2"></i>Workflow Progress
                            </h5>
                        </div>
                        <div class="modal-body text-center py-4">
                            <h4 class="stage-title mb-3">
                                <i class="fas fa-sync fa-spin me-2 text-primary"></i>
                                <span id="workflowStageText">Initializing...</span>
                            </h4>
                            <div class="spinner-border text-primary mb-3" role="status" id="workflowSpinner">
                                <span class="visually-hidden">Loading...</span>
                            </div>
                            <p class="stage-message text-muted mb-2" id="workflowMessage">
                                Please wait...
                            </p>
                            <small class="text-muted d-block" id="workflowHint"></small>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        document.body.insertAdjacentHTML('beforeend', modalHTML);
    }

    /**
     * Show the modal and reset to initial state
     */
    show() {
        if (!this.bsModal) {
            this.init();
        }
        
        this.currentStage = 0;
        this.clearAutoHideTimeout();
        
        // Reset to initial state
        this.updateStage(1, 'Submitting Job', 'Preparing job preview...');
        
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
     * Update the current stage
     * @param {number} stageNumber - Current stage number (1-based)
     * @param {string} stageName - Name of the stage
     * @param {string} message - Status message
     */
    updateStage(stageNumber, stageName, message) {
        this.currentStage = stageNumber;
        
        const stageText = document.getElementById('workflowStageText');
        const messageEl = document.getElementById('workflowMessage');
        const hintEl = document.getElementById('workflowHint');
        const spinner = document.getElementById('workflowSpinner');
        
        if (stageText) {
            stageText.innerHTML = `<span class="text-primary">Stage ${stageNumber}/${this.totalStages}:</span> ${stageName}`;
        }
        
        if (messageEl) {
            messageEl.textContent = message;
        }
        
        if (hintEl) {
            hintEl.textContent = this.getStageHint(stageNumber);
        }
        
        // Show spinner
        if (spinner) {
            spinner.style.display = 'inline-block';
        }
    }

    /**
     * Show success state
     * @param {string} message - Success message
     */
    showSuccess(message) {
        const stageText = document.getElementById('workflowStageText');
        const messageEl = document.getElementById('workflowMessage');
        const hintEl = document.getElementById('workflowHint');
        const spinner = document.getElementById('workflowSpinner');
        
        if (stageText) {
            stageText.innerHTML = '<i class="fas fa-check-circle text-success me-2"></i>Workflow Completed';
        }
        
        if (messageEl) {
            messageEl.textContent = message;
            messageEl.classList.remove('text-muted');
            messageEl.classList.add('text-success');
        }
        
        if (hintEl) {
            hintEl.textContent = '';
        }
        
        // Hide spinner
        if (spinner) {
            spinner.style.display = 'none';
        }
        
        // Auto-hide after 2 seconds
        this.autoHideTimeout = setTimeout(() => {
            this.hide();
        }, 2000);
    }

    /**
     * Show error state
     * @param {string} message - Error message
     * @param {number} stageNumber - Stage where error occurred (optional)
     */
    showError(message, stageNumber = null) {
        const stageText = document.getElementById('workflowStageText');
        const messageEl = document.getElementById('workflowMessage');
        const hintEl = document.getElementById('workflowHint');
        const spinner = document.getElementById('workflowSpinner');
        
        if (stageText) {
            const stageInfo = stageNumber ? ` at Stage ${stageNumber}/${this.totalStages}` : '';
            stageText.innerHTML = `<i class="fas fa-exclamation-triangle text-danger me-2"></i>Workflow Failed${stageInfo}`;
        }
        
        if (messageEl) {
            messageEl.textContent = message;
            messageEl.classList.remove('text-muted');
            messageEl.classList.add('text-danger');
        }
        
        if (hintEl) {
            hintEl.textContent = 'Please check the error message and try again.';
        }
        
        // Hide spinner
        if (spinner) {
            spinner.style.display = 'none';
        }
        
        // Auto-hide after 3 seconds
        this.autoHideTimeout = setTimeout(() => {
            this.hide();
        }, 3000);
    }

    /**
     * Get contextual hint for each stage
     * @param {number} stageNumber - Stage number
     * @returns {string} Hint text
     */
    getStageHint(stageNumber) {
        const hints = {
            1: 'Creating job and generating preview...',
            2: 'Starting execution and initializing progress tracking...'
        };
        return hints[stageNumber] || '';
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
}
