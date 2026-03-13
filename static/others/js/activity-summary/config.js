// static/others/js/activity-summary/config.js
/**
 * Configuration constants for Activity Summary feature.
 * Design Reference: ACTIVITY_SUMMARY_UI_TDD_PLAN.md Section 3
 */

export const CONFIG = {
    polling: {
        interval: 2000,           // 2 seconds (within rate limit of 60/min)
        maxRetries: 150,          // 5 minutes max
        maxDurationMs: 30 * 60 * 1000,  // 30 minutes absolute max
        timeout: 30000,            // Request timeout
        strategy: 'recursive'      // Use recursive setTimeout (prevents overlap)
    },
    api: {
        endpoints: {
            teamMembers: '/api/others/team-members/',  // New endpoint with email/github mapping
            github: {
                start: '/api/github/activity-summary/',
                status: '/api/github/activity-summary/'  // append {task_id}/
            },
            jira: {
                start: '/api/jira/activity-summary/',
                status: '/api/jira/activity-summary/'    // append {task_id}/
            }
        }
    },
    ui: {
        maxTeamMembers: 50,       // API limit
        defaultTimeRangeDays: 7,
        defaultTimezone: typeof Intl !== 'undefined' 
            ? (Intl.DateTimeFormat().resolvedOptions().timeZone || 'Asia/Shanghai')
            : 'Asia/Shanghai', // Detect client timezone
        messages: {
            systemBusy: 'System is busy. Please wait a moment and try again.',
            rateLimited: 'Too many requests. Please wait before trying again.',
            selectMembers: 'Please select at least one team member.',
            selectDates: 'Please select a valid date range.',
            invalidDateRange: 'End date must be on or after start date.',
            generationStarted: 'Summary generation started...',
            generationComplete: 'Summary generation complete!',
            partialComplete: '%s summary completed. Waiting for %s...',
            bothFailed: 'Both GitHub and Jira summary generation failed.'
        }
    }
};

export default CONFIG;
