// static/others/js/activity-summary/components/progress-tracker.js
/**
 * ProgressTracker - Combined progress display for GitHub and Jira tasks.
 * Design Reference: ACTIVITY_SUMMARY_UI_TDD_PLAN.md Section 6.5
 */

import { TaskStatus, getStatusMessage } from '../constants.js';

export class ProgressTracker {
    constructor(containerId) {
        this.containerId = containerId;
        this.container = document.getElementById(containerId);
        this.githubProgress = null;
        this.jiraProgress = null;
        this.combinedProgress = null;
    }

    /**
     * Initialize the progress tracker UI
     */
    init() {
        if (!this.container) {
            console.error(`ProgressTracker: Container ${this.containerId} not found`);
            return;
        }

        this.container.innerHTML = `
            <div class="col-12">
                <div class="card progress-card">
                    <div class="card-body">
                        <h5 class="card-title mb-4">
                            <i class="fas fa-spinner fa-spin me-2"></i>
                            Generating Summaries...
                        </h5>
                        
                        <!-- Combined Progress -->
                        <div class="mb-4">
                            <div class="d-flex justify-content-between align-items-center mb-2">
                                <span class="fw-bold">Overall Progress</span>
                                <span id="combined-percent" class="badge bg-primary">0%</span>
                            </div>
                            <div class="progress" style="height: 20px;">
                                <div id="combined-progress-bar" class="progress-bar progress-bar-striped progress-bar-animated" 
                                     role="progressbar" style="width: 0%"></div>
                            </div>
                        </div>

                        <!-- GitHub Progress -->
                        <div class="row mb-3">
                            <div class="col-md-6">
                                <div class="service-progress">
                                    <div class="d-flex justify-content-between align-items-center mb-2">
                                        <span>
                                            <i class="fab fa-github me-2"></i>GitHub
                                            <span id="github-status-icon" class="ms-2"></span>
                                        </span>
                                        <span id="github-percent" class="text-muted">0%</span>
                                    </div>
                                    <div class="progress" style="height: 10px;">
                                        <div id="github-progress-bar" class="progress-bar bg-dark" 
                                             role="progressbar" style="width: 0%"></div>
                                    </div>
                                    <small id="github-message" class="text-muted">Waiting to start...</small>
                                </div>
                            </div>

                            <!-- Jira Progress -->
                            <div class="col-md-6">
                                <div class="service-progress">
                                    <div class="d-flex justify-content-between align-items-center mb-2">
                                        <span>
                                            <i class="fab fa-jira me-2"></i>Jira
                                            <span id="jira-status-icon" class="ms-2"></span>
                                        </span>
                                        <span id="jira-percent" class="text-muted">0%</span>
                                    </div>
                                    <div class="progress" style="height: 10px;">
                                        <div id="jira-progress-bar" class="progress-bar bg-info" 
                                             role="progressbar" style="width: 0%"></div>
                                    </div>
                                    <small id="jira-message" class="text-muted">Waiting to start...</small>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;

        // Store references
        this.githubProgress = {
            bar: document.getElementById('github-progress-bar'),
            percent: document.getElementById('github-percent'),
            message: document.getElementById('github-message'),
            icon: document.getElementById('github-status-icon')
        };
        this.jiraProgress = {
            bar: document.getElementById('jira-progress-bar'),
            percent: document.getElementById('jira-percent'),
            message: document.getElementById('jira-message'),
            icon: document.getElementById('jira-status-icon')
        };
        this.combinedProgress = {
            bar: document.getElementById('combined-progress-bar'),
            percent: document.getElementById('combined-percent')
        };
    }

    /**
     * Show the progress container
     */
    show() {
        if (this.container) {
            this.container.style.display = '';
        }
    }

    /**
     * Hide the progress container
     */
    hide() {
        if (this.container) {
            this.container.style.display = 'none';
        }
    }

    /**
     * Update progress display
     * @param {Object} progressData - Progress data from polling service
     * @param {Object} progressData.github - {percent, message}
     * @param {Object} progressData.jira - {percent, message}
     * @param {number} progressData.combined - Combined percentage
     */
    updateProgress(progressData) {
        if (!progressData) return;

        // Update GitHub progress
        if (progressData.github && this.githubProgress.bar) {
            const percent = progressData.github.percent || 0;
            this.githubProgress.bar.style.width = `${percent}%`;
            this.githubProgress.percent.textContent = `${percent}%`;
            this.githubProgress.message.textContent = progressData.github.message || '';
        }

        // Update Jira progress
        if (progressData.jira && this.jiraProgress.bar) {
            const percent = progressData.jira.percent || 0;
            this.jiraProgress.bar.style.width = `${percent}%`;
            this.jiraProgress.percent.textContent = `${percent}%`;
            this.jiraProgress.message.textContent = progressData.jira.message || '';
        }

        // Update combined progress
        if (this.combinedProgress.bar) {
            const combined = progressData.combined || 0;
            this.combinedProgress.bar.style.width = `${combined}%`;
            this.combinedProgress.percent.textContent = `${Math.round(combined)}%`;
        }
    }

    /**
     * Show partial completion for a service
     * @param {string} service - 'github' or 'jira'
     * @param {Object} result - Result data with status
     */
    showPartialComplete(service, result) {
        const progressEl = service === 'github' ? this.githubProgress : this.jiraProgress;
        if (!progressEl) return;

        const status = result?.status;
        const isSuccess = status === TaskStatus.COMPLETED;
        const isFailed = status === TaskStatus.FAILED || status === TaskStatus.TIMEOUT;

        // Update bar style
        progressEl.bar.classList.remove('progress-bar-striped', 'progress-bar-animated');
        progressEl.bar.style.width = '100%';
        
        if (isSuccess) {
            progressEl.bar.classList.remove('bg-dark', 'bg-info');
            progressEl.bar.classList.add('bg-success');
            progressEl.icon.innerHTML = '<i class="fas fa-check-circle text-success"></i>';
        } else if (isFailed) {
            progressEl.bar.classList.remove('bg-dark', 'bg-info');
            progressEl.bar.classList.add('bg-danger');
            progressEl.icon.innerHTML = '<i class="fas fa-times-circle text-danger"></i>';
        }

        progressEl.percent.textContent = '100%';
        progressEl.message.textContent = getStatusMessage(status);
    }

    /**
     * Show error state
     * @param {Object} error - Error object
     */
    showError(error) {
        if (!this.container) return;

        const errorMessage = error?.message || 'An error occurred';
        
        this.container.innerHTML = `
            <div class="col-12">
                <div class="alert alert-danger">
                    <i class="fas fa-exclamation-triangle me-2"></i>
                    <strong>Error:</strong> ${this.escapeHtml(errorMessage)}
                </div>
            </div>
        `;
    }

    /**
     * Show completion state
     */
    showComplete() {
        if (!this.combinedProgress.bar) return;

        this.combinedProgress.bar.style.width = '100%';
        this.combinedProgress.bar.classList.remove('progress-bar-striped', 'progress-bar-animated');
        this.combinedProgress.bar.classList.add('bg-success');
        this.combinedProgress.percent.textContent = '100%';

        // Update title
        const title = this.container.querySelector('.card-title');
        if (title) {
            title.innerHTML = '<i class="fas fa-check-circle text-success me-2"></i>Summary Generation Complete';
        }
    }

    /**
     * Reset to initial state
     */
    reset() {
        this.init();
        this.hide();
    }

    /**
     * Escape HTML for safe display
     */
    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}

export default ProgressTracker;
