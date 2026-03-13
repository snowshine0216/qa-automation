/**
 * Jira Link Defects Manager - Handles Jira defect linking operations
 * Uses polling for status updates instead of WebSockets (following jira_job_views.js pattern)
 */
class JiraLinkDefectsManager {
    constructor() {
        this.currentJobId = null;
        this.pollingInterval = null;
        // Remove localStorage dependency - history now comes from API
        
        this.init();
    }

    init() {
        this.setupEventListeners();
        this.loadHistory();
    }

    setupEventListeners() {
        // Form submission
        const form = document.getElementById('linkForm');
        if (form) {
            form.addEventListener('submit', (e) => {
                e.preventDefault();
                this.startLinkOperation();
            });
        }

        // Input validation
        document.getElementById('storyKey')?.addEventListener('input', this.validateForm.bind(this));
        document.getElementById('featureKey')?.addEventListener('input', this.validateForm.bind(this));
    }

    startLinkOperation() {
        const storyKey = document.getElementById('storyKey').value.trim();
        const featureKey = document.getElementById('featureKey').value.trim();

        if (!this.validateInputs(storyKey, featureKey)) {
            return;
        }

        // Show confirmation dialog with issue summaries
        this.showConfirmationDialog(storyKey, featureKey);
    }

    showConfirmationDialog(storyKey, featureKey) {
        // Fetch issue summaries
        fetch(`/jira/api/link-defects/?story_key=${encodeURIComponent(storyKey)}&feature_key=${encodeURIComponent(featureKey)}`)
            .then(response => response.json())
            .then(data => {
                if (data.error) {
                    this.showAlert(data.error, 'danger');
                    return;
                }
                
                // Create and show confirmation modal
                this.createConfirmationModal(data.story, data.feature, storyKey, featureKey);
            })
            .catch(error => {
                console.error('Error fetching issue details:', error);
                this.showAlert('Failed to fetch issue details', 'danger');
            });
    }

    createConfirmationModal(story, feature, storyKey, featureKey) {
        // Remove existing modal if any
        const existingModal = document.getElementById('confirmationModal');
        if (existingModal) {
            existingModal.remove();
        }

        // Create modal HTML
        const modalHtml = `
        <div class="modal fade" id="confirmationModal" tabindex="-1" aria-hidden="true">
            <div class="modal-dialog modal-lg">
                <div class="modal-content">
                    <div class="modal-header">
                        <h5 class="modal-title">
                            <i class="fas fa-link me-2"></i>Confirm Link Defects Operation
                        </h5>
                        <button type="button" class="btn-close" data-bs-dismiss="modal"></button>
                    </div>
                    <div class="modal-body">
                        <div class="alert alert-info">
                            <i class="fas fa-info-circle me-2"></i>
                            This will link all defects under the feature to the story with a "relates to" relationship.
                        </div>
                        
                        <div class="row">
                            <div class="col-md-6">
                                <div class="card">
                                    <div class="card-header">
                                        <h6 class="mb-0"><i class="fas fa-bookmark me-2"></i>Story</h6>
                                    </div>
                                    <div class="card-body">
                                        <div class="mb-2">
                                            <strong>Key:</strong> <span class="badge bg-primary">${story.key}</span>
                                        </div>
                                        <div class="mb-2">
                                            <strong>Type:</strong> <span class="badge bg-secondary">${story.issue_type}</span>
                                        </div>
                                        <div class="mb-2">
                                            <strong>Status:</strong> <span class="badge bg-success">${story.status}</span>
                                        </div>
                                        <div>
                                            <strong>Summary:</strong><br>
                                            <span class="text-muted">${story.summary}</span>
                                        </div>
                                    </div>
                                </div>
                            </div>
                            <div class="col-md-6">
                                <div class="card">
                                    <div class="card-header">
                                        <h6 class="mb-0"><i class="fas fa-layer-group me-2"></i>Feature</h6>
                                    </div>
                                    <div class="card-body">
                                        <div class="mb-2">
                                            <strong>Key:</strong> <span class="badge bg-primary">${feature.key}</span>
                                        </div>
                                        <div class="mb-2">
                                            <strong>Type:</strong> <span class="badge bg-secondary">${feature.issue_type}</span>
                                        </div>
                                        <div class="mb-2">
                                            <strong>Status:</strong> <span class="badge bg-success">${feature.status}</span>
                                        </div>
                                        <div>
                                            <strong>Summary:</strong><br>
                                            <span class="text-muted">${feature.summary}</span>
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">
                            <i class="fas fa-times me-2"></i>Cancel
                        </button>
                        <button type="button" class="btn btn-primary" id="confirmLinkBtn">
                            <i class="fas fa-link me-2"></i>Confirm & Start Linking
                        </button>
                    </div>
                </div>
            </div>
        </div>`;

        // Add modal to page
        document.body.insertAdjacentHTML('beforeend', modalHtml);
        
        // Show modal
        const modal = new window.bootstrap.Modal(document.getElementById('confirmationModal'));
        modal.show();

        // Handle confirm button
        document.getElementById('confirmLinkBtn').addEventListener('click', () => {
            modal.hide();
            this.executeLinkOperation(storyKey, featureKey);
        });
    }

    executeLinkOperation(storyKey, featureKey) {
        const requestData = {
            story_key: storyKey,
            feature_key: featureKey
        };

        this.showProgress();
        this.setFormEnabled(false);

        fetch('/jira/api/link-defects/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': this.getCSRFToken()
            },
            body: JSON.stringify(requestData)
        })
        .then(response => response.json())
        .then(data => {
            if (data.status === 'started') {
                this.currentJobId = data.job_id;
                this.updateProgress('Operation started...', 5);
                
                // Refresh history to show the new job
                this.loadHistory();

                // Start polling for real job updates
                this.startPolling(data.job_id);
            } else {
                this.showAlert(data.error || 'Unknown error', 'danger');
                this.setFormEnabled(true);
                this.hideProgress();
            }
        })
        .catch(error => {
            this.showAlert(`Request failed: ${error}`, 'danger');
            this.setFormEnabled(true);
            this.hideProgress();
        });
    }

    // Real polling method using job tracking
    startPolling(jobId) {
        if (!jobId) {
            console.error('No job ID provided for polling');
            return;
        }
        
        let pollCount = 0;
        const maxPolls = 120; // Max 10 minutes of polling (120 * 5 seconds)

        this.pollingInterval = setInterval(() => {
            pollCount++;
            
            // Poll the job status endpoint
            fetch(`/jira/api/link-defects-job/${jobId}/`, {
                method: 'GET',
                headers: {
                    'X-CSRFToken': this.getCSRFToken()
                }
            })
            .then(response => response.json())
            .then(data => {
                if (data.error) {
                    console.error('Error polling job:', data.error);
                    return;
                }
                
                // Update progress based on real job data
                const progressPercent = data.progress_percentage || 0;
                const status = data.status;
                const totalItems = data.total_items_num || 0;
                const processedItems = data.processed_items_num || 0;
                const successfulItems = data.successful_items_num || 0;
                const failedItems = data.failed_items_num || 0;
                
                // Update progress message based on status
                let progressMessage = 'Processing...';
                if (status === 'running') {
                    if (totalItems === 0) {
                        progressMessage = 'Searching for defects...';
                    } else if (processedItems === 0) {
                        progressMessage = `Found ${totalItems} defects, starting to link...`;
                    } else {
                        progressMessage = `Linking defects... (${processedItems}/${totalItems})`;
                    }
                } else if (status === 'completed') {
                    progressMessage = 'Completed successfully';
                } else if (status === 'failed') {
                    progressMessage = 'Operation failed';
                }
                
                this.updateProgress(progressMessage, progressPercent);
                this.updateCounters({
                    total: totalItems,
                    successful: successfulItems,
                    failed: failedItems
                });
                
                // Check if job is complete
                if (data.is_complete) {
                    // Fetch detailed results before completing
                    this.fetchDetailedResults(jobId, data);
                    this.stopPolling();
                }
            })
            .catch(error => {
                console.error('Error polling job status:', error);
            });

            // Stop polling after max attempts
            if (pollCount >= maxPolls) {
                this.handleOperationTimeout();
                this.stopPolling();
            }
        }, 3000); // Poll every 3 seconds for more responsive updates
    }

    stopPolling() {
        if (this.pollingInterval) {
            clearInterval(this.pollingInterval);
            this.pollingInterval = null;
        }
    }

    fetchDetailedResults(jobId, basicData) {
        // For now, just use the basic data we already have
        // In the future, we could fetch more detailed results if needed
        this.handleOperationComplete(basicData);
    }

    handleOperationComplete(jobData) {
        const status = jobData ? jobData.status : 'completed';
        const isSuccess = status === 'completed';
        
        this.updateProgress(isSuccess ? 'Completed successfully' : 'Operation failed', 100);
        
        // Prepare results from real job data
        const results = {
            total_processed: jobData ? jobData.total_items_num || 0 : 0,
            successful_links: jobData ? jobData.successful_items_num || 0 : 0,
            failed_links: jobData ? jobData.failed_items_num || 0 : 0,
            // Add empty link_details for now - could be enhanced later
            link_details: []
        };
        
        this.showResults(results);
        this.setFormEnabled(true);
        
        // Refresh history to show updated results
        this.loadHistory();
    }

    handleOperationTimeout() {
        this.showAlert('⚠ Operation timed out - check job status manually', 'warning');
        this.updateProgress('Timeout', 100);
        this.setFormEnabled(true);
        
        // Refresh history
        this.loadHistory();
    }

    validateInputs(storyKey, featureKey) {
        if (!storyKey) {
            this.showAlert('Please enter a Story Key', 'warning');
            return false;
        }
        if (!featureKey) {
            this.showAlert('Please enter a Feature Key', 'warning');
            return false;
        }
        return true;
    }

    validateForm() {
        const storyKey = document.getElementById('storyKey').value.trim();
        const featureKey = document.getElementById('featureKey').value.trim();
        const submitBtn = document.querySelector('button[type="submit"]');
        
        if (submitBtn) {
            submitBtn.disabled = !storyKey || !featureKey;
        }
    }

    showProgress() {
        const progressCard = document.getElementById('progressCard');
        if (progressCard) {
            progressCard.style.display = 'block';
        }
        this.updateProgress('Initializing...', 0);
        this.updateCounters({ total: 0, successful: 0, failed: 0 });
    }

    hideProgress() {
        const progressCard = document.getElementById('progressCard');
        if (progressCard) {
            progressCard.style.display = 'none';
        }
    }

    updateProgress(message, percent) {
        const progressText = document.getElementById('progressText');
        const progressPercent = document.getElementById('progressPercent');
        const progressBar = document.getElementById('progressBar');
        
        if (progressText) progressText.textContent = message;
        if (progressPercent) progressPercent.textContent = `${percent}%`;
        
        if (progressBar) {
            progressBar.style.width = `${percent}%`;
            
            if (percent > 0 && percent < 100) {
                progressBar.classList.add('progress-bar-animated', 'progress-bar-striped');
            } else {
                progressBar.classList.remove('progress-bar-animated', 'progress-bar-striped');
            }
        }
    }

    updateCounters(stats) {
        const totalDefects = document.getElementById('totalDefects');
        const successfulLinks = document.getElementById('successfulLinks');
        const failedLinks = document.getElementById('failedLinks');
        
        if (totalDefects) totalDefects.textContent = stats.total || 0;
        if (successfulLinks) successfulLinks.textContent = stats.successful || 0;
        if (failedLinks) failedLinks.textContent = stats.failed || 0;
    }

    showResults(results) {
        const resultsCard = document.getElementById('resultsCard');
        const resultsContent = document.getElementById('resultsContent');
        
        if (!resultsCard || !resultsContent) return;

        let html = '<div class="alert alert-success"><h6>Operation Completed!</h6></div>';
        
        html += `
            <div class="row mb-3">
                <div class="col-md-4">
                    <div class="card bg-primary text-white text-center">
                        <div class="card-body py-2">
                            <div class="h4 mb-0">${results.total_processed || 0}</div>
                            <small>Total Processed</small>
                        </div>
                    </div>
                </div>
                <div class="col-md-4">
                    <div class="card bg-success text-white text-center">
                        <div class="card-body py-2">
                            <div class="h4 mb-0">${results.successful_links || 0}</div>
                            <small>Successful Links</small>
                        </div>
                    </div>
                </div>
                <div class="col-md-4">
                    <div class="card bg-danger text-white text-center">
                        <div class="card-body py-2">
                            <div class="h4 mb-0">${results.failed_links || 0}</div>
                            <small>Failed Links</small>
                        </div>
                    </div>
                </div>
            </div>
        `;

        resultsContent.innerHTML = html;
        resultsCard.style.display = 'block';
    }

    setFormEnabled(enabled) {
        const form = document.getElementById('linkForm');
        if (!form) return;
        
        const inputs = form.querySelectorAll('input, button');
        inputs.forEach(input => {
            input.disabled = !enabled;
        });
    }



    async loadHistory() {
        const historyList = document.getElementById('historyList');
        if (!historyList) return;

        try {
            // Load history from API instead of localStorage
            const response = await fetch('/api/jobs/jira/?operation=link_defects&limit=10');
            
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }
            
            const data = await response.json();
            const jobs = data.jobs || [];
            
            if (jobs.length === 0) {
                historyList.innerHTML = '<div class="text-muted text-center">No recent operations</div>';
                return;
            }

            let html = '';
            jobs.forEach((job, index) => {
                const statusIcon = this.getStatusIcon(job.status);
                const timeAgo = this.timeAgo(new Date(job.created_at));
                
                // Get results summary from the job
                const totalItems = job.total_items_num || 0;
                const successItems = job.successful_items_num || 0;
                const failedItems = job.failed_items_num || 0;
                
                // Get story and feature keys from filter_criteria
                const filterCriteria = job.filter_criteria || {};
                const storyKey = filterCriteria.story_key || 'Unknown';
                const featureKey = filterCriteria.feature_key || 'Unknown';
            
                // Expandable details for keys (for future implementation)
                const expandId = `expand-${index}`;
                
                html += `
                    <div class="operation-item">
                        <div class="operation-header">
                            <div class="operation-main">
                                <div class="operation-keys">
                                    <strong>Story:</strong> ${storyKey} 
                                    <span class="text-muted mx-2">←</span> 
                                    <strong>Feature:</strong> ${featureKey}
                                </div>
                                <div class="operation-stats">
                                    <span class="badge bg-primary">Total: ${totalItems}</span>
                                    <span class="badge bg-success">Success: ${successItems}</span>
                                    <span class="badge bg-danger">Failed: ${failedItems}</span>
                                </div>
                                <div class="operation-time text-muted">${timeAgo}</div>
                            </div>
                            <div class="operation-actions">
                                <div class="operation-status ${job.status}">${statusIcon}</div>
                            </div>
                        </div>
                    </div>
                `;
            });

            historyList.innerHTML = html;
        } catch (error) {
            console.error('Error loading history:', error);
            historyList.innerHTML = '<div class="text-muted text-center">Error loading recent operations</div>';
        }
    }



    getStatusIcon(status) {
        const icons = {
            'running': '<i class="fas fa-spinner fa-spin"></i>',
            'completed': '<i class="fas fa-check-circle"></i>',
            'failed': '<i class="fas fa-times-circle"></i>',
            'timeout': '<i class="fas fa-clock"></i>'
        };
        return icons[status] || '<i class="fas fa-question-circle"></i>';
    }

    timeAgo(date) {
        const seconds = Math.floor((new Date() - date) / 1000);
        
        if (seconds < 60) return 'Just now';
        if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
        if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
        return `${Math.floor(seconds / 86400)}d ago`;
    }



    showAlert(message, type) {
        const alertDiv = document.createElement('div');
        alertDiv.className = `alert alert-${type} alert-dismissible fade show`;
        alertDiv.innerHTML = `
            ${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `;

        const container = document.querySelector('.container-fluid');
        if (container) {
            container.insertBefore(alertDiv, container.firstElementChild);
        }

        setTimeout(() => {
            if (alertDiv.parentNode) {
                alertDiv.remove();
            }
        }, 5000);
    }

    getCSRFToken() {
        return document.querySelector('meta[name="csrf-token"]')?.getAttribute('content') || 
               document.querySelector('[name=csrfmiddlewaretoken]')?.value || '';
    }
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    // Initialize Jira Link Defects Manager if on link defects page
    if (document.getElementById('linkForm')) {
        window.jiraLinkDefectsManager = new JiraLinkDefectsManager();
    }
});
