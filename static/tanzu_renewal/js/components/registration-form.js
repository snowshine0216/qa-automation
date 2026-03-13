/**
 * Registration Form Component
 * Handles environment registration form submission
 */
import { tanzuApi } from '../services/tanzu-api.js';
import { showToast } from '/static/js/utils/modal-manager.js';

export class RegistrationForm {
    /**
     * Create a RegistrationForm instance
     * @param {string} formId - ID of the form element
     * @param {Function} onSuccess - Callback function when registration succeeds
     */
    constructor(formId, onSuccess) {
        this.form = document.getElementById(formId);
        this.submitBtn = document.getElementById('registerBtn');
        this.inputField = document.getElementById('environmentIds');
        this.onSuccess = onSuccess;
        
        if (this.form) {
            this._bindEvents();
        }
    }

    /**
     * Bind event handlers
     * @private
     */
    _bindEvents() {
        this.form.addEventListener('submit', (e) => this._handleSubmit(e));
        
        // Clear validation state on input
        this.inputField?.addEventListener('input', () => {
            this.inputField.classList.remove('is-invalid');
        });
    }

    /**
     * Handle form submission
     * @param {Event} event - Form submit event
     * @private
     */
    async _handleSubmit(event) {
        event.preventDefault();
        
        const rawInput = this.inputField.value.trim();
        if (!rawInput) {
            this._showValidationError('Please enter at least one environment ID');
            return;
        }

        // Parse and validate input
        const environmentIds = this._parseInput(rawInput);
        if (environmentIds.length === 0) {
            this._showValidationError('Please enter valid environment IDs (3-20 characters each)');
            return;
        }

        this._setLoading(true);

        try {
            const result = await tanzuApi.registerEnvironments(environmentIds);
            this._handleResult(result);
        } catch (error) {
            showToast(`Registration failed: ${error.message}`, 'error');
        } finally {
            this._setLoading(false);
        }
    }

    /**
     * Parse comma-separated input into array of IDs
     * @param {string} input - Raw input string
     * @returns {string[]} Parsed environment IDs
     * @private
     */
    _parseInput(input) {
        return input
            .split(/[,\s]+/)
            .map(id => id.trim().toLowerCase())
            .filter(id => id.length >= 3 && id.length <= 20);
    }

    /**
     * Handle registration result
     * @param {Object} result - Registration result from API
     * @private
     */
    _handleResult(result) {
        const { successful = [], failed = [] } = result;
        
        if (successful.length > 0) {
            const envNames = successful.map(s => s.environment_name || s.environment_id).join(', ');
            showToast(
                `Successfully registered ${successful.length} environment(s): ${envNames}`,
                'success'
            );
            this.inputField.value = '';
            if (this.onSuccess) this.onSuccess();
        }

        if (failed.length > 0) {
            const failedDetails = failed.map(f => `${f.environment_id}: ${f.reason}`).join('; ');
            showToast(
                `Failed to register: ${failedDetails}`,
                'warning',
                5000
            );
        }
    }

    /**
     * Show validation error on input field
     * @param {string} message - Error message
     * @private
     */
    _showValidationError(message) {
        this.inputField.classList.add('is-invalid');
        showToast(message, 'warning');
        this.inputField.focus();
    }

    /**
     * Set loading state
     * @param {boolean} loading - Whether form is in loading state
     * @private
     */
    _setLoading(loading) {
        if (this.submitBtn) {
            this.submitBtn.disabled = loading;
            this.submitBtn.innerHTML = loading
                ? '<span class="spinner-border spinner-border-sm me-1"></span>Registering...'
                : '<i class="fas fa-paper-plane me-1"></i>Register Environments';
        }
        if (this.inputField) {
            this.inputField.disabled = loading;
        }
    }
}
