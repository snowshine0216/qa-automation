// static/others/js/activity-summary/__tests__/date-utils.test.js
/**
 * Unit tests for date-utils.js
 */

import {
    formatDateForInput,
    getTodayForInput,
    getDaysAgoForInput,
    dateToISOWithTimezone,
    getClientTimezone,
    isValidDateRange,
    getDaysBetween
} from '../utils/date-utils.js';

describe('formatDateForInput', () => {
    test('should format date as YYYY-MM-DD', () => {
        const date = new Date(2026, 0, 15); // January 15, 2026
        expect(formatDateForInput(date)).toBe('2026-01-15');
    });

    test('should pad single digit months and days', () => {
        const date = new Date(2026, 0, 5); // January 5, 2026
        expect(formatDateForInput(date)).toBe('2026-01-05');
    });
});

describe('getTodayForInput', () => {
    test('should return today in YYYY-MM-DD format', () => {
        const today = getTodayForInput();
        expect(today).toMatch(/^\d{4}-\d{2}-\d{2}$/);
    });
});

describe('getDaysAgoForInput', () => {
    test('should return date 7 days ago', () => {
        const sevenDaysAgo = getDaysAgoForInput(7);
        const expected = new Date();
        expected.setDate(expected.getDate() - 7);
        expect(sevenDaysAgo).toBe(formatDateForInput(expected));
    });

    test('should return today for 0 days', () => {
        const zero = getDaysAgoForInput(0);
        expect(zero).toBe(getTodayForInput());
    });
});

describe('dateToISOWithTimezone', () => {
    test('should return ISO datetime with timezone offset', () => {
        const result = dateToISOWithTimezone('2026-01-15', false, 'Asia/Shanghai');
        expect(result).toContain('2026-01-15T00:00:00');
        expect(result).toMatch(/[+-]\d{2}:\d{2}$/);
    });

    test('should set end of day when isEndOfDay is true', () => {
        const result = dateToISOWithTimezone('2026-01-15', true, 'UTC');
        expect(result).toContain('2026-01-15T23:59:59');
    });

    test('should return null for empty date string', () => {
        expect(dateToISOWithTimezone('', false, 'UTC')).toBeNull();
        expect(dateToISOWithTimezone(null, false, 'UTC')).toBeNull();
    });
});

describe('getClientTimezone', () => {
    test('should return a timezone string', () => {
        const tz = getClientTimezone();
        expect(typeof tz).toBe('string');
        expect(tz.length).toBeGreaterThan(0);
    });
});

describe('isValidDateRange', () => {
    test('should return true for valid range (start before end)', () => {
        expect(isValidDateRange('2026-01-01', '2026-01-15')).toBe(true);
    });

    test('should return true for same start and end date', () => {
        expect(isValidDateRange('2026-01-15', '2026-01-15')).toBe(true);
    });

    test('should return false for end before start', () => {
        expect(isValidDateRange('2026-01-15', '2026-01-01')).toBe(false);
    });

    test('should return false for missing dates', () => {
        expect(isValidDateRange('', '2026-01-15')).toBe(false);
        expect(isValidDateRange('2026-01-01', '')).toBe(false);
        expect(isValidDateRange(null, null)).toBe(false);
    });
});

describe('getDaysBetween', () => {
    test('should return correct number of days (inclusive)', () => {
        expect(getDaysBetween('2026-01-01', '2026-01-07')).toBe(7);
    });

    test('should return 1 for same date', () => {
        expect(getDaysBetween('2026-01-15', '2026-01-15')).toBe(1);
    });
});
