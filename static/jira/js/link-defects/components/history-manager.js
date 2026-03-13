/**
 * History Manager Component
 * Displays and manages job history
 */

import LinkAPI from '../services/link-api.js';
import { getStatusIcon, timeAgo } from '../utils/helpers.js';

class HistoryManager {
    constructor() {
        this.api = new LinkAPI();
        this.historyList = document.getElementById('historyList');
    }

    /**
     * Load and display job history
     */
    async loadHistory() {
        if (!this.historyList) return;

        try {
            const jobs = await this.api.loadHistory();
            
            if (jobs.length === 0) {
                this.historyList.innerHTML = '<div class="text-muted text-center">No recent operations</div>';
                return;
            }

            const html = jobs.map((job, index) => this.renderHistoryItem(job, index)).join('');
            this.historyList.innerHTML = html;
        } catch (error) {
            console.error('Error loading history:', error);
            this.historyList.innerHTML = '<div class="text-muted text-center">Error loading recent operations</div>';
        }
    }

    /**
     * Render a single history item
     * @param {Object} job - Job data
     * @param {number} index - Item index
     * @returns {string} HTML string
     */
    renderHistoryItem(job, index) {
        const statusIcon = getStatusIcon(job.status);
        const timeAgoStr = timeAgo(new Date(job.created_at));
        
        // Get results summary from the job
        const totalItems = job.total_items_num || 0;
        const successItems = job.successful_items_num || 0;
        const failedItems = job.failed_items_num || 0;
        
        // Get story and feature keys from filter_criteria
        const filterCriteria = job.filter_criteria || {};
        const storyKey = filterCriteria.story_key || 'Unknown';
        const featureKey = filterCriteria.feature_key || 'Unknown';
        
        return `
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
                        <div class="operation-time text-muted">${timeAgoStr}</div>
                    </div>
                    <div class="operation-actions">
                        <div class="operation-status ${job.status}">${statusIcon}</div>
                    </div>
                </div>
            </div>
        `;
    }
}

export default HistoryManager;
