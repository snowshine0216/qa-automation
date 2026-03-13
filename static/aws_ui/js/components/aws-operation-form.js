/**
 * AWS Operation Form Handler
 * Handles form submission and task monitoring for AWS operations
 */

import AWSApiClient from '../services/aws-api-client.js';
import { AWSTaskMonitor } from './aws-task-monitor.js';
import { showToast } from '../utils/toast.js';

/**
 * Simple logger for form operations
 */
const logger = {
    info: (msg, data) => console.log(`[AWSOperationForm] ${msg}`, data || ''),
    error: (msg, data) => console.error(`[AWSOperationForm] ${msg}`, data || '')
};

export class AWSOperationForm {
    constructor(formElement, operation) {
        this.form = formElement;
        this.operation = operation; // 'update-hosts', 'upgrade-library', 'upgrade-collaboration'
        this.submitBtn = this.form.querySelector('[type="submit"]');
        this.progressContainer = document.getElementById('aws-progress-container');
        this.progressBar = document.getElementById('aws-progress-bar');
        this.progressText = document.getElementById('aws-progress-text');
        this.currentMonitor = null;

        this._attachEventListeners();
    }

    /**
     * Attach form event listeners
     * @private
     */
    _attachEventListeners() {
        this.form.addEventListener('submit', (e) => {
            e.preventDefault();
            this._handleSubmit();
        });
    }

    /**
     * Handle form submission
     * @private
     */
    async _handleSubmit() {
        logger.info('Form submitted', { operation: this.operation });

        // Validate form
        if (!this.form.checkValidity()) {
            this.form.reportValidity();
            return;
        }

        // Collect form data
        const formData = new FormData(this.form);
        const data = Object.fromEntries(formData.entries());

        // Disable form during submission
        this._setFormState(false);
        this._showProgress(0, 'Submitting request...');

        try {
            // Start Celery task based on operation
            const response = await this._startTask(data);
            logger.info('Task started', { task_id: response.task_id });

            // Monitor task progress via HTTP polling
            this._monitorTask(response.task_id);

        } catch (error) {
            logger.error('Failed to start task', { error });
            const errorMessage = error.responseData?.error || error.message || 'Unknown error';
            showToast('Failed to start operation: ' + errorMessage, 'error');
            this._setFormState(true);
            this._hideProgress();
        }
    }

    /**
     * Start Celery task based on operation type
     * @private
     */
    async _startTask(data) {
        switch (this.operation) {
            case 'update-hosts':
                return await AWSApiClient.updateHosts(data);
            case 'upgrade-library':
                return await AWSApiClient.upgradeLibrary(data);
            case 'upgrade-collaboration':
                return await AWSApiClient.upgradeCollaboration(data);
            default:
                throw new Error(`Unknown operation: ${this.operation}`);
        }
    }

    /**
     * Monitor task progress via HTTP polling
     * @private
     */
    _monitorTask(taskId) {
        // Stop existing monitor if any
        if (this.currentMonitor) {
            this.currentMonitor.stop();
        }

        // Create new monitor (uses HTTP polling only)
        this.currentMonitor = new AWSTaskMonitor(taskId);

        this.currentMonitor
            .onProgress((data) => {
                this._showProgress(data.progress || 0, data.message);
            })
            .onComplete((data) => {
                this._showProgress(100, data.message || 'Operation completed successfully');
                showToast(data.message || 'Operation completed', 'success');
                this._setFormState(true);
                setTimeout(() => this._hideProgress(), 3000);
            })
            .onError((data) => {
                this._showProgress(0, data.message || 'Operation failed');
                showToast(data.message || 'Operation failed', 'error');
                this._setFormState(true);
                setTimeout(() => this._hideProgress(), 5000);
            });

        // Start HTTP polling
        this.currentMonitor.start();
    }

    /**
     * Show progress UI
     * @private
     */
    _showProgress(progress, message) {
        if (this.progressContainer) {
            this.progressContainer.style.display = 'block';
        }
        if (this.progressBar) {
            this.progressBar.style.width = `${progress}%`;
            this.progressBar.setAttribute('aria-valuenow', progress);
        }
        if (this.progressText) {
            this.progressText.textContent = message;
        }
    }

    /**
     * Hide progress UI
     * @private
     */
    _hideProgress() {
        if (this.progressContainer) {
            this.progressContainer.style.display = 'none';
        }
        if (this.progressBar) {
            this.progressBar.style.width = '0%';
        }
        if (this.progressText) {
            this.progressText.textContent = '';
        }
    }

    /**
     * Enable/disable form
     * @private
     */
    _setFormState(enabled) {
        if (this.submitBtn) {
            this.submitBtn.disabled = !enabled;
        }
        this.form.querySelectorAll('input, select, textarea').forEach(el => {
            el.disabled = !enabled;
        });
    }
}

// Initialize forms on page load
function initForms() {
    const forms = document.querySelectorAll('[data-aws-operation]');
    forms.forEach(form => {
        const operation = form.dataset.awsOperation;
        new AWSOperationForm(form, operation);
    });
}

// Handle DOM ready state
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initForms);
} else {
    initForms();
}

