/**
 * AWS Service Configuration
 * Centralizes API endpoints, polling settings, and task limits
 */

export const CONFIG = {
    api: {
        // API endpoints under /qm/ prefix (same as the main app)
        baseUrl: '/qm/api/aws/',
        endpoints: {
            updateHosts: 'update-hosts/',
            upgradeLibrary: 'upgrade-library/',
            upgradeCollaboration: 'upgrade-collaboration/',
            taskStatus: 'task-status/'
        }
    },
    polling: {
        interval: 2000,           // 2 seconds
        maxAttempts: 900,         // 30 minutes max (900 * 2s)
        retryDelay: 1000          // 1 second retry delay on error
    },
    taskLimits: {
        timeout: 1800000,         // 30 minutes in milliseconds
        maxRetries: 3
    }
};

