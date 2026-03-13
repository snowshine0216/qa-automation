/**
 * History Manager
 * Handles fetching and displaying job history with detailed table view
 */

export default class HistoryManager {
    constructor(containerId, mainApp = null) {
        this.container = document.getElementById(containerId);
        this.mainApp = mainApp;  // Reference to main app for calling showJobDetails
        this.jobs = [];
        
        this.init();
    }

    init() {
        if (!this.container) {
            // Gracefully skip initialization if container doesn't exist
            console.debug('HistoryManager: Container not found, skipping initialization');
            return;
        }
        this.loadHistory();
    }

    async loadHistory() {
        try {
            this.container.innerHTML = '<div class="text-center text-muted"><i class="fas fa-spinner fa-spin me-2"></i>Loading history...</div>';
            
            const response = await fetch('/api/jobs/jira/?operation=copy_test_sets&limit=20');
            if (!response.ok) throw new Error('Failed to load history');
            
            const data = await response.json();
            this.jobs = data.jobs || [];
            this.render();
        } catch (error) {
            console.error('Error loading history:', error);
            this.container.innerHTML = '<div class="text-center text-danger">Failed to load history</div>';
        }
    }

    render() {
        if (!this.container) return;

        if (this.jobs.length === 0) {
            this.container.innerHTML = '<div class="text-center text-muted p-3">No recent jobs found</div>';
            return;
        }

        this.container.innerHTML = `
            <div class="table-responsive">
                <table class="table table-hover align-middle">
                    <thead class="table-light">
                        <tr>
                            <th>Job ID</th>
                            <th>Status</th>
                            <th>Progress</th>
                            <th>Total Items</th>
                            <th>Successful</th>
                            <th>Failed</th>
                            <th>Created</th>
                            <th>Actions</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${this.jobs.map(job => this.createJobRowHTML(job)).join('')}
                    </tbody>
                </table>
            </div>
        `;

        // Bind event listeners after rendering
        this.bindEvents();
    }

    createJobRowHTML(job) {
        // Use job_id from API response (with fallback to id for compatibility)
        const jobId = job.job_id || job.id || 'unknown';
        const status = job.status || 'unknown';
        const statusClass = this.getStatusClass(status);
        const createdTime = job.created_at ? new Date(job.created_at).toLocaleString() : 'N/A';
        
        // Safely truncate job ID for display
        const shortJobId = typeof jobId === 'string' && jobId.length > 10 
            ? jobId.substring(0, 10) + '...'
            : jobId;
        
        // Calculate progress bar width and color
        const progress = job.progress_percentage || 0;
        const progressBarClass = status === 'completed' ? 'bg-success' : 
                                  status === 'failed' ? 'bg-danger' : 
                                  status === 'partial_pass' ? 'bg-warning' : 'bg-primary';

        // Extract statistics from overall_statistics if available, fallback to direct properties
        const stats = job.overall_statistics || {};
        const totalItems = stats.total_test_sets || job.total_items_num || 0;
        const successfulItems = stats.successful || job.successful_items_num || 0;
        const failedItems = stats.failed || job.failed_items_num || 0;

        return `
            <tr>
                <td>
                    <a href="#" class="text-primary text-decoration-none job-id-link" 
                       data-job-id="${jobId}" title="${jobId}">
                        ${shortJobId}
                    </a>
                </td>
                <td>
                    <span class="badge bg-${statusClass} text-uppercase">${status}</span>
                </td>
                <td>
                    <div class="d-flex align-items-center">
                        <div class="progress flex-grow-1 me-2" style="height: 8px; min-width: 60px;">
                            <div class="progress-bar ${progressBarClass}" role="progressbar" 
                                 style="width: ${progress}%"></div>
                        </div>
                        <small class="text-muted">${progress}%</small>
                    </div>
                </td>
                <td>${totalItems}</td>
                <td><span class="text-success">${successfulItems}</span></td>
                <td><span class="text-danger">${failedItems}</span></td>
                <td><small>${createdTime}</small></td>
                <td>
                    <button class="btn btn-sm btn-outline-primary view-details-btn" 
                            data-job-id="${jobId}" title="View Details">
                        <i class="fas fa-eye"></i>
                    </button>
                </td>
            </tr>
        `;
    }

    /**
     * Bind event listeners for action buttons
     */
    bindEvents() {
        // View details buttons
        this.container.querySelectorAll('.view-details-btn').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const jobId = e.currentTarget.dataset.jobId;
                this.viewJobDetails(jobId);
            });
        });

        // Job ID links
        this.container.querySelectorAll('.job-id-link').forEach(link => {
            link.addEventListener('click', (e) => {
                e.preventDefault();
                const jobId = e.currentTarget.dataset.jobId;
                this.viewJobDetails(jobId);
            });
        });
    }

    /**
     * View job details - calls the main app's showJobDetails method
     * @param {string} jobId - Job ID to view
     */
    viewJobDetails(jobId) {
        if (this.mainApp && typeof this.mainApp.showJobDetails === 'function') {
            this.mainApp.showJobDetails(jobId);
        } else {
            // Fallback: use global reference
            if (window.jiraTestSetCopy && typeof window.jiraTestSetCopy.showJobDetails === 'function') {
                window.jiraTestSetCopy.showJobDetails(jobId);
            } else {
                console.error('Cannot show job details: main app reference not available');
            }
        }
    }

    getStatusClass(status) {
        const normalizedStatus = (status || '').toLowerCase();
        switch (normalizedStatus) {
            case 'completed': return 'success';
            case 'partial_pass': return 'warning';
            case 'failed': return 'danger';
            case 'running': return 'primary';
            case 'pending': 
            case 'pending_confirmation':
            case 'queued': return 'info';
            case 'cancelled': return 'secondary';
            default: return 'secondary';
        }
    }

    getStatusIcon(status) {
        const normalizedStatus = (status || '').toLowerCase();
        switch (normalizedStatus) {
            case 'completed': return 'fas fa-check-circle';
            case 'partial_pass': return 'fas fa-exclamation-circle';
            case 'failed': return 'fas fa-times-circle';
            case 'running': return 'fas fa-spinner fa-spin';
            case 'pending':
            case 'pending_confirmation':
            case 'queued': return 'fas fa-hourglass-start';
            case 'cancelled': return 'fas fa-ban';
            default: return 'fas fa-circle';
        }
    }
}
