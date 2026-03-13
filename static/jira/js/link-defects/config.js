/**
 * Configuration for Jira Link Defects
 */

const CONFIG = {
    // API Endpoints
    api: {
        linkDefects: '/jira/api/link-defects/',
        jobStatus: (jobId) => `/jira/api/link-defects-job/${jobId}/`,
        jobHistory: '/api/jobs/jira/'
    },

    // Polling Configuration
    polling: {
        interval: 3000,        // Poll every 3 seconds
        maxPolls: 120,         // Max 10 minutes (120 * 3 seconds)
        timeout: 600000        // 10 minutes in milliseconds
    },

    // Job Configuration
    job: {
        operation: 'link_defects',
        historyLimit: 10
    },

    // UI Configuration
    ui: {
        alertDismissTime: 5000  // Auto-dismiss alerts after 5 seconds
    }
};

export default CONFIG;
