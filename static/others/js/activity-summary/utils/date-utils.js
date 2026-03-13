// static/others/js/activity-summary/utils/date-utils.js
/**
 * Date utility functions for Activity Summary feature.
 * Design Reference: ACTIVITY_SUMMARY_UI_TDD_PLAN.md Section 2
 */

/**
 * Format a date as YYYY-MM-DD for input elements
 * @param {Date} date - Date to format
 * @returns {string} Formatted date string
 */
export const formatDateForInput = (date) => {
    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, '0');
    const day = String(date.getDate()).padStart(2, '0');
    return `${year}-${month}-${day}`;
};

/**
 * Get today's date formatted for input element
 * @returns {string} Today's date as YYYY-MM-DD
 */
export const getTodayForInput = () => formatDateForInput(new Date());

/**
 * Get date N days ago formatted for input element
 * @param {number} days - Number of days to subtract
 * @returns {string} Date as YYYY-MM-DD
 */
export const getDaysAgoForInput = (days) => {
    const date = new Date();
    date.setDate(date.getDate() - days);
    return formatDateForInput(date);
};

/**
 * Convert date input value to ISO datetime string with timezone
 * @param {string} dateStr - Date string from input (YYYY-MM-DD)
 * @param {boolean} isEndOfDay - If true, set time to 23:59:59
 * @param {string} timezone - Timezone name (e.g., 'Asia/Shanghai')
 * @returns {string} ISO datetime string with timezone offset
 */
export const dateToISOWithTimezone = (dateStr, isEndOfDay = false, timezone) => {
    if (!dateStr) return null;
    
    const [year, month, day] = dateStr.split('-').map(Number);
    
    // Create date in local timezone
    const date = new Date(year, month - 1, day);
    
    if (isEndOfDay) {
        date.setHours(23, 59, 59, 999);
    } else {
        date.setHours(0, 0, 0, 0);
    }
    
    // Format with timezone offset
    const offset = date.getTimezoneOffset();
    const offsetHours = Math.abs(Math.floor(offset / 60));
    const offsetMinutes = Math.abs(offset % 60);
    const offsetSign = offset <= 0 ? '+' : '-';
    const offsetStr = `${offsetSign}${String(offsetHours).padStart(2, '0')}:${String(offsetMinutes).padStart(2, '0')}`;
    
    const isoBase = isEndOfDay 
        ? `${dateStr}T23:59:59`
        : `${dateStr}T00:00:00`;
    
    return `${isoBase}${offsetStr}`;
};

/**
 * Get the client's timezone
 * @returns {string} Timezone name (e.g., 'Asia/Shanghai')
 */
export const getClientTimezone = () => {
    try {
        return Intl.DateTimeFormat().resolvedOptions().timeZone || 'Asia/Shanghai';
    } catch {
        return 'Asia/Shanghai';
    }
};

/**
 * Validate date range (start date must be <= end date)
 * @param {string} startDate - Start date string (YYYY-MM-DD)
 * @param {string} endDate - End date string (YYYY-MM-DD)
 * @returns {boolean} True if valid range
 */
export const isValidDateRange = (startDate, endDate) => {
    if (!startDate || !endDate) return false;
    return new Date(startDate) <= new Date(endDate);
};

/**
 * Calculate number of days between two dates
 * @param {string} startDate - Start date string (YYYY-MM-DD)
 * @param {string} endDate - End date string (YYYY-MM-DD)
 * @returns {number} Number of days (inclusive)
 */
export const getDaysBetween = (startDate, endDate) => {
    const start = new Date(startDate);
    const end = new Date(endDate);
    const diffTime = Math.abs(end - start);
    const diffDays = Math.ceil(diffTime / (1000 * 60 * 60 * 24));
    return diffDays + 1; // Inclusive
};
