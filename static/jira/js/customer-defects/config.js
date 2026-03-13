/**
 * Customer Defect Analysis Configuration
 * Centralized configuration for customer defect analysis
 */

console.log('🔵 [MODULE] config.js is being evaluated!');

export const CONFIG = {
    // Polling configuration
    polling: {
        interval: 2000,
        maxRetries: 150,
        timeout: 30000
    },

    // API endpoints - matches customer_defect_api_urls.py
    api: {
        endpoints: {
            // Processing Jobs
            startAnalysis: '/api/jira/customer-defects/process/',
            jobStatus: '/api/jira/customer-defects/jobs/',  // append {job_id}/
            recentReports: '/api/jira/customer-defects/jobs/history/?limit=3',
            completedDefects: '/api/jira/customer-defects/details/?status=completed',
            
            // Defect Management
            loadDefects: '/api/jira/customer-defects/details/',  // list defects with filters
            defectDetails: '/api/jira/customer-defects/defect/',  // append {issueKey}/ for single defect
            
            // Team Owner Management
            teamOwners: '/api/jira/customer-defects/owners/',
            updateOwner: '/api/jira/customer-defects/update-owner/',
            
            // Reports
            reports: '/api/jira/customer-defects/reports/',
            downloadReport: '/api/jira/customer-defects/reports/',  // append {report_id}/download/
            
            // Export
            exportDefects: '/api/jira/customer-defects/export/',
            
            // RCA endpoints
            generateRca: '/api/jira/rca/generate/',
            batchRca: '/api/jira/rca/generate-batch/',
            batchRcaStatus: '/api/jira/rca/batch-status/',  // append {task_id}/
            saveRca: '/api/jira/rca/update/',
            updateJiraRca: '/api/jira/rca/update/'
        }
    },

    // Defect categories
    categories: {
        unassigned: {
            id: 'unassigned',
            label: 'Unassigned Defects',
            icon: 'exclamation-triangle',
            color: 'danger'
        },
        needsReview: {
            id: 'needs_review',
            label: 'Needs Review',
            icon: 'search',
            color: 'warning'
        },
        assigned: {
            id: 'assigned',
            label: 'Assigned Defects',
            icon: 'check-circle',
            color: 'success'
        }
    },

    // Priority configuration
    priorities: {
        Critical: { class: 'danger', icon: 'exclamation-circle' },
        High: { class: 'warning', icon: 'arrow-up' },
        Medium: { class: 'info', icon: 'minus' },
        Low: { class: 'secondary', icon: 'arrow-down' }
    },

    // Confidence levels
    confidence: {
        high: { min: 80, class: 'success', label: 'High' },
        medium: { min: 50, class: 'warning', label: 'Medium' },
        low: { min: 0, class: 'danger', label: 'Low' }
    },

    // UI configuration
    ui: {
        consoleMaxEntries: 100,
        animationDuration: 300
    }
};

export default CONFIG;
