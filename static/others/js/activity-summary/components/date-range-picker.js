// static/others/js/activity-summary/components/date-range-picker.js
/**
 * DateRangePicker - Date range input handler with validation.
 * Design Reference: ACTIVITY_SUMMARY_UI_TDD_PLAN.md Section 6.4
 */

import { CONFIG } from '../config.js';
import { 
    getTodayForInput, 
    getDaysAgoForInput, 
    dateToISOWithTimezone,
    isValidDateRange,
    getClientTimezone
} from '../utils/date-utils.js';

export class DateRangePicker {
    constructor(startInputId, endInputId) {
        this.startInput = document.getElementById(startInputId);
        this.endInput = document.getElementById(endInputId);
        this.validationCallback = null;
    }

    /**
     * Initialize date inputs with event listeners
     */
    init() {
        if (!this.startInput || !this.endInput) {
            console.error('DateRangePicker: Date inputs not found');
            return;
        }

        // Set max date to today for both inputs
        const today = getTodayForInput();
        this.startInput.max = today;
        this.endInput.max = today;

        // Set defaults
        this.setDefaultRange(CONFIG.ui.defaultTimeRangeDays);

        // Add change listeners for validation
        this.startInput.addEventListener('change', () => this.validate());
        this.endInput.addEventListener('change', () => this.validate());
    }

    /**
     * Set default date range
     * @param {number} days - Number of days back for start date (default 7)
     */
    setDefaultRange(days = 7) {
        if (this.startInput && this.endInput) {
            this.startInput.value = getDaysAgoForInput(days);
            this.endInput.value = getTodayForInput();
        }
    }

    /**
     * Get date range with timezone
     * @param {string} [timezone] - Timezone name (uses client timezone if not provided)
     * @returns {Object|null} {start_time, end_time, timezone} or null if invalid
     */
    getDateRange(timezone = null) {
        const tz = timezone || getClientTimezone();
        
        // Validate
        if (!this.validate()) {
            return null;
        }

        const startDate = this.startInput.value;
        const endDate = this.endInput.value;

        return {
            start_time: dateToISOWithTimezone(startDate, false, tz),
            end_time: dateToISOWithTimezone(endDate, true, tz),
            timezone: tz
        };
    }

    /**
     * Validate date range
     * @returns {boolean} True if valid
     */
    validate() {
        if (!this.startInput || !this.endInput) return false;

        const startDate = this.startInput.value;
        const endDate = this.endInput.value;

        // Check if both dates are set
        if (!startDate || !endDate) {
            this.showValidationError('Please select both start and end dates');
            return false;
        }

        // Check if end date is on or after start date
        if (!isValidDateRange(startDate, endDate)) {
            this.showValidationError(CONFIG.ui.messages.invalidDateRange);
            return false;
        }

        // Clear validation error
        this.clearValidationError();
        return true;
    }

    /**
     * Show validation error
     * @param {string} message
     */
    showValidationError(message) {
        this.startInput.classList.add('is-invalid');
        this.endInput.classList.add('is-invalid');
        
        // Add or update error message
        const errorId = 'date-range-error';
        let errorEl = document.getElementById(errorId);
        if (!errorEl) {
            errorEl = document.createElement('div');
            errorEl.id = errorId;
            errorEl.className = 'invalid-feedback d-block';
            this.endInput.parentNode.appendChild(errorEl);
        }
        errorEl.textContent = message;

        if (this.validationCallback) {
            this.validationCallback(false, message);
        }
    }

    /**
     * Clear validation error
     */
    clearValidationError() {
        this.startInput.classList.remove('is-invalid');
        this.endInput.classList.remove('is-invalid');
        
        const errorEl = document.getElementById('date-range-error');
        if (errorEl) {
            errorEl.remove();
        }

        if (this.validationCallback) {
            this.validationCallback(true, null);
        }
    }

    /**
     * Set disabled state for both inputs
     * @param {boolean} disabled
     */
    setDisabled(disabled) {
        if (this.startInput) this.startInput.disabled = disabled;
        if (this.endInput) this.endInput.disabled = disabled;
    }

    /**
     * Set validation callback
     * @param {function} callback
     */
    onValidation(callback) {
        this.validationCallback = callback;
    }

    /**
     * Get start date value
     * @returns {string} Date string in YYYY-MM-DD format
     */
    getStartDate() {
        return this.startInput?.value || '';
    }

    /**
     * Get end date value
     * @returns {string} Date string in YYYY-MM-DD format
     */
    getEndDate() {
        return this.endInput?.value || '';
    }
}

export default DateRangePicker;
