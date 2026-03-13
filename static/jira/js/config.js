/**
 * Jira Test Set Copy Configuration
 * Centralized configuration for Jira test set copy functionality
 */

export const CONFIG = {
    // Polling configuration
    polling: {
        interval: 2000,        // Poll every 2 seconds
        maxRetries: 150,       // Maximum number of polling attempts
        timeout: 30000         // Request timeout in milliseconds
    },

    // API endpoints
    api: {
        endpoints: {
            // Jira data endpoints (from jira_urls.py at /api/jira/)
            loadSprintsVersions: '/api/jira/sprints/',
            loadProjectsReleases: '/api/jira/versions/',
            loadProjects: '/api/jira/projects/',
            
            // Job management endpoints (from jira_job_urls.py at /api/jobs/jira/)
            submitJob: '/api/jobs/jira/submit/',
            confirmJob: (jobId) => `/api/jobs/jira/${jobId}/confirm/`,
            jobList: '/api/jobs/jira/',
            jobDetail: (jobId) => `/api/jobs/jira/${jobId}/`,
            jobPoll: (jobId) => `/api/jobs/jira/${jobId}/poll/`,
            cancelJob: (jobId) => `/api/jobs/jira/${jobId}/cancel/`,
            jobSummary: (jobId) => `/api/jobs/jira/${jobId}/summary/`,
            jobReport: (jobId) => `/api/jobs/jira/${jobId}/report/`,
            testSetStatus: (jobId) => `/api/jobs/jira/${jobId}/test-sets/`,
            
            // Celery task status endpoint
            taskStatus: (taskId) => `/api/jobs/jira/task/${taskId}/`,
            
            // Filter criteria endpoints
            filterCriteria: '/api/jobs/jira/filter-criteria/',
            filterCriteriaDetail: (filterId) => `/api/jobs/jira/filter-criteria/${filterId}/`,
            
            // Summary endpoints
            userSummary: '/api/jobs/jira/user-summary/',
            systemSummary: '/api/jobs/jira/system-summary/'
        }
    },

    // UI configuration
    ui: {
        animationDuration: 300,
        maxLinkbarItems: 100,
        searchDebounceDelay: 300
    },

    // Sprint mapping
    sprintMapping: {
        maxMappings: 20,
        defaultMappingId: 1
    },
    
    // NEW: Celery task states
    taskStates: {
        // In-progress states
        PENDING: 'PENDING',
        STARTED: 'STARTED',
        QUEUED: 'QUEUED',
        SEARCHING: 'SEARCHING',
        COPYING: 'COPYING',
        PROGRESS: 'PROGRESS',

        // Terminal states
        COMPLETED: 'COMPLETED',
        SUCCESS: 'SUCCESS',
        FAILED: 'FAILED',
        FAILURE: 'FAILURE',
        REVOKED: 'REVOKED',
        CANCELLED: 'CANCELLED'
    },

    // Job status classes
    statusClasses: {
        pending: 'warning',
        pending_confirmation: 'info',
        queued: 'secondary',
        running: 'info',
        completed: 'success',
        partial_pass: 'warning',
        failed: 'danger',
        cancelled: 'secondary'
    },

    // Messages
    messages: {
        noSprintsSelected: 'No sprints selected',
        noProjectsSelected: 'No projects selected',
        noReleasesSelected: 'No releases selected',
        confirmCancel: 'Are you sure you want to cancel this job?',
        jobCancelled: 'Job cancelled successfully',
        jobSubmitted: 'Job submitted successfully',
        jobConfirmed: 'Job confirmed and execution started'
    }
};

export default CONFIG;
