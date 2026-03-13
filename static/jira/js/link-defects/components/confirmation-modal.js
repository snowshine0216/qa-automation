/**
 * Confirmation Modal Component
 * Displays issue details before starting link operation
 */

class ConfirmationModal {
    constructor() {
        this.modalId = 'confirmationModal';
        this.onConfirmCallback = null;
    }

    /**
     * Show confirmation modal with issue details
     * @param {Object} storyData - Story issue data
     * @param {Object} featureData - Feature issue data
     * @param {string} storyKey - Story key
     * @param {string} featureKey - Feature key
     * @param {Function} onConfirm - Callback when confirmed
     */
    show(storyData, featureData, storyKey, featureKey, onConfirm) {
        this.onConfirmCallback = onConfirm;

        // Remove existing modal if any
        const existingModal = document.getElementById(this.modalId);
        if (existingModal) {
            existingModal.remove();
        }

        // Create modal HTML
        const modalHtml = this.createModalHTML(storyData, featureData);
        document.body.insertAdjacentHTML('beforeend', modalHtml);

        // Show modal
        const modalElement = document.getElementById(this.modalId);
        const modal = new window.bootstrap.Modal(modalElement);
        modal.show();

        // Setup confirm button handler
        const confirmBtn = document.getElementById('confirmLinkBtn');
        if (confirmBtn) {
            confirmBtn.addEventListener('click', () => {
                modal.hide();
                if (this.onConfirmCallback) {
                    this.onConfirmCallback();
                }
            });
        }
    }

    /**
     * Create modal HTML
     * @param {Object} story - Story data
     * @param {Object} feature - Feature data
     * @returns {string} Modal HTML
     */
    createModalHTML(story, feature) {
        return `
        <div class="modal fade" id="${this.modalId}" tabindex="-1" aria-hidden="true">
            <div class="modal-dialog modal-lg">
                <div class="modal-content">
                    <div class="modal-header">
                        <h5 class="modal-title">
                            <i class="fas fa-link me-2"></i>Confirm Link Defects Operation
                        </h5>
                        <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
                    </div>
                    <div class="modal-body">
                        <div class="alert alert-info">
                            <i class="fas fa-info-circle me-2"></i>
                            This will link all defects under the feature to the story with a "relates to" relationship.
                        </div>
                        
                        <div class="row">
                            <div class="col-md-6">
                                ${this.createIssueCard('Story', story)}
                            </div>
                            <div class="col-md-6">
                                ${this.createIssueCard('Feature', feature)}
                            </div>
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">
                            <i class="fas fa-times me-2"></i>Cancel
                        </button>
                        <button type="button" class="btn btn-primary" id="confirmLinkBtn">
                            <i class="fas fa-link me-2"></i>Confirm & Start Linking
                        </button>
                    </div>
                </div>
            </div>
        </div>`;
    }

    /**
     * Create issue card HTML
     * @param {string} title - Card title
     * @param {Object} issue - Issue data
     * @returns {string} Card HTML
     */
    createIssueCard(title, issue) {
        return `
        <div class="card">
            <div class="card-header">
                <h6 class="mb-0">
                    <i class="fas fa-${title === 'Story' ? 'bookmark' : 'layer-group'} me-2"></i>${title}
                </h6>
            </div>
            <div class="card-body">
                <div class="mb-2">
                    <strong>Key:</strong> <span class="badge bg-primary">${issue.key}</span>
                </div>
                <div class="mb-2">
                    <strong>Type:</strong> <span class="badge bg-secondary">${issue.issue_type}</span>
                </div>
                <div class="mb-2">
                    <strong>Status:</strong> <span class="badge bg-success">${issue.status}</span>
                </div>
                <div>
                    <strong>Summary:</strong><br>
                    <span class="text-muted">${issue.summary}</span>
                </div>
            </div>
        </div>`;
    }
}

export default ConfirmationModal;
