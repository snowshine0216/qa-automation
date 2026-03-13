/**
 * Tanzu Auto-Renewal Configuration
 * Centralizes all constants and API endpoints
 */
export const CONFIG = {
    api: {
        baseUrl: '/api/tanzu-renewal',
        endpoints: {
            registrations: '/registrations',
            whitelist: '/whitelist',
            history: '/history',
            trigger: '/trigger'
        }
    },
    pagination: {
        defaultPageSize: 20,
        pageSizeOptions: [10, 20, 50, 100]
    },
    polling: {
        enabled: false,  // No auto-refresh by default
        interval: 30000  // 30 seconds if enabled
    },
    status: {
        ACTIVE: 'active',
        INACTIVE: 'inactive',
        PENDING_RENEWAL: 'pending_renewal',
        RENEWAL_FAILED: 'renewal_failed'
    },
    renewalStatus: {
        PENDING: 'pending',
        PR_CREATED: 'pr_created',
        PR_MERGED: 'pr_merged',
        PR_CLOSED: 'pr_closed',
        FAILED: 'failed'
    }
};
