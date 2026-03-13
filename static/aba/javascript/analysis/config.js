/**
 * ABA Analysis Configuration
 * Centralized configuration for ABA analysis functionality
 */

export const CONFIG = {
    // API endpoints - using proxy pattern through /aba/call-api/
    api: {
        proxyEndpoint: '/aba/call-api/',
        endpoints: {
            syncBuilds: '/api/aba/sync-builds',
            syncTests: '/api/aba/sync-tests',
            syncNotes: '/api/aba/sync-notes',
            storeRagData: '/api/aba/store-rag-data',
            storeNotes: '/api/aba/store-notes',
            analyzeNotes: '/api/aba/analyze-note',
            analyzeResults: '/api/aba/prepare-analysis-data',
            analyzeBuildData: '/api/aba/analyze-build',
            prepareAnalysisData: '/api/aba/prepare-analysis-data',
            generateReport: '/api/aba/generate-report'
        },
        timeout: 300000,  // 5 minutes timeout (increased for long-running operations like report generation)
        retries: 0,  // No retries - fail immediately to show error details
        retryDelay: 0  // No delay needed since no retries
    },

    // Async API endpoints
    asyncApi: {
        startWorkflow: '/aba/api/start-workflow/',
        startStoreRag: '/aba/api/start-store-rag/',
        startAnalyzeResults: '/aba/api/start-analyze-results/',
        taskStatus: (taskId) => `/aba/api/task/${taskId}/status/`,
        startSyncBuilds: '/aba/api/start-sync-builds/',
        startSyncTests: '/aba/api/start-sync-tests/',
        startAnalyze: '/aba/api/start-analyze/'
    },

    // Polling configuration
    polling: {
        interval: 2000,        // Poll every 2 seconds
        maxRetries: 100,       // Max retries before giving up (~3+ minutes of failures)
        timeout: 30000         // Request timeout in milliseconds
    },

    // Workflow stages
    workflow: {
        stages: [
            { id: 'sync_builds', name: 'Sync Builds', endpoint: 'syncBuilds' },
            { id: 'sync_tests', name: 'Sync Tests', endpoint: 'syncTests' },
            { id: 'store_rag', name: 'Store RAG Data', endpoint: 'storeRagData' },
            { id: 'store_notes', name: 'Store Notes', endpoint: 'storeNotes' },
            { id: 'analyze_notes', name: 'Analyze Notes', endpoint: 'analyzeNotes' },
            { id: 'analyze_results', name: 'Analyze Results', endpoint: 'analyzeResults' },
            { id: 'analyze_build', name: 'Analyze Build Data', endpoint: 'analyzeBuildData' },
            { id: 'generate_report', name: 'Generate Report', endpoint: 'generateReport' }
        ]
    },

    // Status configuration
    status: {
        classes: {
            success: 'success',
            error: 'danger',
            warning: 'warning',
            info: 'info',
            running: 'primary'
        },
        icons: {
            success: 'check-circle',
            error: 'times-circle',
            warning: 'exclamation-triangle',
            info: 'info-circle',
            running: 'spinner fa-spin'
        }
    },

    // UI configuration
    ui: {
        loadingModalId: 'loadingModal',
        statusElementId: 'migration-status',
        animationDuration: 300
    },

    // Tracker stats configuration
    trackerStats: {
        enabled: true,
        displayThreshold: 0  // Show stats if any exist
    }
};

export default CONFIG;