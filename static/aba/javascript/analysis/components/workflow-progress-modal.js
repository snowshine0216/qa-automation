/**
 * Workflow Progress Modal Component
 * Displays stage-by-stage progress for the Full Workflow
 */

export class WorkflowProgressModal {
    constructor() {
        this.modalId = 'workflowProgressModal';
        this.modalElement = null;
        this.modal = null;
        this.currentStage = 0;
        this.totalStages = 5;
        this.stages = [
            { name: 'Sync Builds', id: 'syncBuilds' },
            { name: 'Sync Tests', id: 'syncTests' },
            { name: 'Analysis Preparation', id: 'prepareAnalysis' },
            { name: 'Build Analysis', id: 'analyzeBuild' },
            { name: 'Report Generation', id: 'generateReport' }
        ];
    }

    /**
     * Initialize modal (create if it doesn't exist)
     */
    init() {
        // Check if modal already exists
        this.modalElement = document.getElementById(this.modalId);
        
        if (!this.modalElement) {
            // Create modal if it doesn't exist
            this.createModal();
        }
    }

    /**
     * Create the modal HTML structure
     */
    createModal() {
        const modalHTML = `
            <div class="modal fade" id="${this.modalId}" tabindex="-1" role="dialog" 
                 aria-labelledby="${this.modalId}Label" aria-hidden="true" 
                 data-bs-backdrop="static" data-bs-keyboard="false">
                <div class="modal-dialog modal-dialog-centered">
                    <div class="modal-content">
                        <div class="modal-header border-0">
                            <h5 class="modal-title" id="${this.modalId}Label">Full Workflow</h5>
                        </div>
                        <div class="modal-body text-center py-4">
                            <div class="workflow-progress-container">
                                <!-- Stage Title -->
                                <h4 class="stage-title mb-4" id="stageTitle">
                                    Stage 1/5: Sync Builds
                                </h4>
                                
                                <!-- Loading Spinner -->
                                <div class="spinner-border text-primary mb-3" role="status" 
                                     style="width: 3rem; height: 3rem;">
                                    <span class="visually-hidden">Loading...</span>
                                </div>
                                
                                <!-- Status Message -->
                                <p class="stage-message mb-2" id="stageMessage">
                                    Initializing workflow...
                                </p>
                                
                                <!-- Hint Text -->
                                <div class="mt-3">
                                    <small class="text-muted" id="stageHint">
                                        This usually takes a few moments...
                                    </small>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        // Append to body
        document.body.insertAdjacentHTML('beforeend', modalHTML);
        this.modalElement = document.getElementById(this.modalId);
    }

    /**
     * Show the modal
     */
    show() {
        if (!this.modalElement) {
            this.init();
        }
        
        // Reset to initial state
        this.currentStage = 0;
        this.updateStage(1, this.stages[0].name, 'Initializing workflow...');
        
        // Show modal
        if (typeof bootstrap !== 'undefined' && bootstrap.Modal) {
            this.modal = new bootstrap.Modal(this.modalElement);
            this.modal.show();
        }
    }

    /**
     * Hide the modal
     */
    hide() {
        if (this.modal && this.modal.hide) {
            this.modal.hide();
        }
    }

    /**
     * Update the current stage
     * @param {number} stageNumber - Stage number (1-5)
     * @param {string} stageName - Stage name
     * @param {string} message - Status message
     */
    updateStage(stageNumber, stageName, message) {
        this.currentStage = stageNumber;
        
        // Update title
        const titleElement = document.getElementById('stageTitle');
        if (titleElement) {
            titleElement.innerHTML = `
                <i class="fas fa-sync fa-spin me-2"></i>
                Stage ${stageNumber}/${this.totalStages}: ${stageName}
            `;
        }
        
        // Update message
        const messageElement = document.getElementById('stageMessage');
        if (messageElement) {
            messageElement.textContent = message;
        }
        
        // Update hint based on stage
        this.updateHint(stageNumber);
    }

    /**
     * Update hint text based on stage
     * @param {number} stageNumber - Current stage number
     */
    updateHint(stageNumber) {
        const hintElement = document.getElementById('stageHint');
        if (!hintElement) return;
        
        const hints = {
            1: 'This usually takes a few moments...',
            2: 'Syncing test data may take longer for large builds...',
            3: 'Preparing analysis data...',
            4: 'Analyzing build results...',
            5: 'Generating comprehensive report...'
        };
        
        hintElement.textContent = hints[stageNumber] || 'Processing...';
    }

    /**
     * Show success state
     * @param {string} message - Success message
     */
    showSuccess(message) {
        const titleElement = document.getElementById('stageTitle');
        if (titleElement) {
            titleElement.innerHTML = `
                <i class="fas fa-check-circle text-success me-2"></i>
                Workflow Completed
            `;
        }
        
        const messageElement = document.getElementById('stageMessage');
        if (messageElement) {
            messageElement.textContent = message;
        }
        
        const hintElement = document.getElementById('stageHint');
        if (hintElement) {
            hintElement.textContent = 'All stages completed successfully!';
        }
        
        // Hide spinner
        const spinner = this.modalElement.querySelector('.spinner-border');
        if (spinner) {
            spinner.style.display = 'none';
        }
        
        // Auto-hide after 2 seconds
        setTimeout(() => {
            this.hide();
        }, 2000);
    }

    /**
     * Show error state
     * @param {string} message - Error message
     * @param {number} stageNumber - Stage that failed
     */
    showError(message, stageNumber) {
        const stageName = this.stages[stageNumber - 1]?.name || 'Unknown';
        
        const titleElement = document.getElementById('stageTitle');
        if (titleElement) {
            titleElement.innerHTML = `
                <i class="fas fa-exclamation-triangle text-danger me-2"></i>
                Stage ${stageNumber}/${this.totalStages}: ${stageName} Failed
            `;
        }
        
        const messageElement = document.getElementById('stageMessage');
        if (messageElement) {
            messageElement.textContent = message;
        }
        
        const hintElement = document.getElementById('stageHint');
        if (hintElement) {
            hintElement.textContent = 'Check the error details below for more information.';
        }
        
        // Hide spinner
        const spinner = this.modalElement.querySelector('.spinner-border');
        if (spinner) {
            spinner.style.display = 'none';
        }
        
        // Auto-hide after 3 seconds
        setTimeout(() => {
            this.hide();
        }, 3000);
    }
}

export default WorkflowProgressModal;
