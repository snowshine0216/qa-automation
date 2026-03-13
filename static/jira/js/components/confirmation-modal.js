/**
 * Confirmation Modal Manager
 * Handles the job confirmation modal with preview data display
 * 
 * Workflow:
 * 1. User submits job -> API returns preview with job_id (pending_confirmation status)
 * 2. Modal displays preview: JQL query, test set keys, target configuration
 * 3. User can confirm (execute job) or cancel (cancel pending job)
 */
export default class ConfirmationModal {
    constructor(modalId) {
        this.modalId = modalId;
        this.modalElement = document.getElementById(modalId);
        this.bsModal = null;
        this.onConfirm = null;
        this.onCancel = null;
        this.currentJobId = null;
        
        this.init();
    }

    init() {
        if (!this.modalElement) {
            // Gracefully skip initialization if modal doesn't exist
            console.debug('ConfirmationModal: Modal element not found, skipping initialization');
            return;
        }
        
        // Initialize Bootstrap modal
        this.bsModal = new bootstrap.Modal(this.modalElement);
        
        // Bind confirm button
        const confirmBtn = this.modalElement.querySelector('.btn-confirm') ||
                          this.modalElement.querySelector('#confirmCopyBtn') ||
                          this.modalElement.querySelector('[data-action="confirm"]');
        if (confirmBtn) {
            confirmBtn.addEventListener('click', () => {
                if (this.onConfirm) this.onConfirm();
                this.hide();
            });
        } else {
            console.debug('ConfirmationModal: Confirm button not found');
        }

        // Bind cancel button
        const cancelBtn = this.modalElement.querySelector('#cancelCopyBtn') ||
                          this.modalElement.querySelector('.btn-secondary[data-bs-dismiss="modal"]');
        if (cancelBtn) {
            cancelBtn.addEventListener('click', () => {
                this.handleCancel();
            });
        }

        // Handle modal close via X button or backdrop click
        this.modalElement.addEventListener('hidden.bs.modal', () => {
            // Only trigger cancel if we have a pending job
            if (this.currentJobId && this.onCancel) {
                this.handleCancel();
            }
        });
    }

    /**
     * Handle cancel action
     */
    handleCancel() {
        if (this.onCancel && this.currentJobId) {
            this.onCancel();
        }
        this.currentJobId = null;
    }

    /**
     * Show modal with preview data
     * @param {Object} data - Contains job_id, preview, jobData
     */
    show(data) {
        if (!this.bsModal) return;
        
        this.currentJobId = data.job_id;
        this.renderPreviewContent(data);
        this.bsModal.show();
    }

    hide() {
        this.currentJobId = null;
        if (this.bsModal) {
            this.bsModal.hide();
        }
    }

    /**
     * Render preview content from API response
     * @param {Object} data - Contains job_id, preview (with jql, test_set_keys, target_version, sprint_mapping)
     */
    renderPreviewContent(data) {
        const { job_id, preview } = data;
        
        if (!preview) {
            console.error('No preview data provided');
            return;
        }

        // Extract preview data
        const jql = preview.jql || 'N/A';
        const testSetKeys = preview.test_set_keys || [];
        const totalCount = preview.total_count || testSetKeys.length;
        const targetVersion = preview.target_version || {};
        const sprintMapping = preview.sprint_mapping || {};
        const filterCriteria = preview.filter_criteria || {};

        // Update JQL display
        const jqlElement = this.modalElement.querySelector('#previewJQL');
        if (jqlElement) {
            jqlElement.textContent = jql;
        }

        // Update test set count
        const countElement = this.modalElement.querySelector('#previewTestSetCount');
        if (countElement) {
            countElement.textContent = totalCount;
        }

        // Update test set keys display as badges
        const keysContainer = this.modalElement.querySelector('#previewTestSetKeys');
        if (keysContainer) {
            if (testSetKeys.length > 0) {
                keysContainer.innerHTML = testSetKeys.map(key => 
                    `<a href="https://strategyagile.atlassian.net/browse/${this.escapeHtml(key)}" 
                        target="_blank" 
                        class="badge bg-primary text-decoration-none"
                        title="Click to view in Jira">
                        ${this.escapeHtml(key)}
                    </a>`
                ).join('');
            } else {
                keysContainer.innerHTML = '<span class="text-muted">No test sets found matching the criteria</span>';
            }
        }

        // Update target release
        const releaseElement = this.modalElement.querySelector('#previewTargetRelease');
        if (releaseElement) {
            releaseElement.textContent = targetVersion.name || 'Not specified';
        }

        // Update sprint mappings display
        const mappingsElement = this.modalElement.querySelector('#previewSprintMappings');
        if (mappingsElement) {
            const mappingEntries = Object.entries(sprintMapping);
            if (mappingEntries.length > 0) {
                const mappingsDisplay = mappingEntries.map(([source, target]) => {
                    const sourceDisplay = source === 'null' || source === null 
                        ? 'All (no sprint filter)' 
                        : this.getSprintName(source);
                    const targetDisplay = this.getSprintName(target);
                    return `${sourceDisplay} → ${targetDisplay}`;
                }).join(', ');
                mappingsElement.textContent = `${mappingEntries.length} mapping(s) configured`;
                mappingsElement.title = mappingsDisplay;
            } else {
                mappingsElement.textContent = 'No mappings configured';
            }
        }
    }

    /**
     * Legacy method for backward compatibility
     * @param {Object} jobData - Job data from filter form
     * @deprecated Use show() with preview data instead
     */
    renderContent(jobData) {
        const contentBody = this.modalElement.querySelector('.modal-body');
        if (!contentBody) return;

        const { source_sprints, target_projects, target_releases, sprint_mappings } = jobData;
        
        let html = `
            <div class="alert alert-info">
                <i class="fas fa-info-circle me-2"></i>
                Please review the copy job details below.
            </div>
            
            <div class="mb-3">
                <h6><i class="fas fa-exchange-alt me-2"></i>Sprint Mappings (${sprint_mappings ? sprint_mappings.length : 0})</h6>
                <div class="list-group list-group-flush border rounded">
                    ${sprint_mappings && sprint_mappings.length > 0 ? sprint_mappings.map(m => `
                        <div class="list-group-item py-2">
                            <div class="row align-items-center">
                                <div class="col-5 text-end text-muted small">${m.sourceSprint || 'No Source'}</div>
                                <div class="col-2 text-center"><i class="fas fa-arrow-right text-primary"></i></div>
                                <div class="col-5 fw-bold">${this.getSprintName(m.targetSprintId)}</div>
                            </div>
                        </div>
                    `).join('') : '<div class="p-2 text-muted text-center">No mappings</div>'}
                </div>
            </div>

            <div class="row">
                <div class="col-md-6">
                    <div class="mb-3">
                        <h6><i class="fas fa-project-diagram me-2"></i>Target Projects (${target_projects ? target_projects.length : 0})</h6>
                        <div class="d-flex flex-wrap gap-1">
                            ${target_projects && target_projects.length > 0 ? target_projects.map(p => 
                                `<span class="badge bg-secondary">${p}</span>`
                            ).join('') : '<span class="text-muted small">None selected</span>'}
                        </div>
                    </div>
                </div>
                <div class="col-md-6">
                    <div class="mb-3">
                        <h6><i class="fas fa-tag me-2"></i>Target Releases (${target_releases ? target_releases.length : 0})</h6>
                        <div class="d-flex flex-wrap gap-1">
                            ${target_releases && target_releases.length > 0 ? target_releases.map(r => 
                                `<span class="badge bg-info text-dark">${r}</span>`
                            ).join('') : '<span class="text-muted small">None selected</span>'}
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        contentBody.innerHTML = html;
    }

    /**
     * Set sprints data for name lookup
     * @param {Array} sprints - Array of sprint objects with id and name
     */
    setSprints(sprints) {
        this.sprints = sprints || [];
    }

    /**
     * Get sprint name from ID
     * @param {string|number} sprintId - Sprint ID
     * @returns {string} Sprint name or ID if not found
     */
    getSprintName(sprintId) {
        if (!sprintId) return 'Not specified';
        if (!this.sprints) return sprintId;
        const sprint = this.sprints.find(s => s.id == sprintId || s.name == sprintId);
        return sprint ? sprint.name : `Sprint ${sprintId}`;
    }

    /**
     * Escape HTML to prevent XSS
     * @param {string} text - Text to escape
     * @returns {string} Escaped text
     */
    escapeHtml(text) {
        if (!text) return '';
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}
