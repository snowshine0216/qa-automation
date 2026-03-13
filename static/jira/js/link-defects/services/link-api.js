/**
 * API Service for Jira Link Defects operations
 */

import CONFIG from '../config.js';
import { getCSRFToken } from '../utils/helpers.js';

class LinkAPI {
    /**
     * Fetch issue details for story and feature
     * @param {string} storyKey - Story issue key
     * @param {string} featureKey - Feature issue key
     * @returns {Promise<Object>} Issue details
     */
    async fetchIssueDetails(storyKey, featureKey) {
        const url = `${CONFIG.api.linkDefects}?story_key=${encodeURIComponent(storyKey)}&feature_key=${encodeURIComponent(featureKey)}`;
        
        const response = await fetch(url);
        
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}: Failed to fetch issue details`);
        }
        
        const data = await response.json();
        
        if (data.error) {
            throw new Error(data.error);
        }
        
        return data;
    }

    /**
     * Start link defects operation
     * @param {string} storyKey - Story issue key
     * @param {string} featureKey - Feature issue key
     * @returns {Promise<Object>} Job start response
     */
    async startLinkOperation(storyKey, featureKey) {
        const response = await fetch(CONFIG.api.linkDefects, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCSRFToken()
            },
            body: JSON.stringify({
                story_key: storyKey,
                feature_key: featureKey
            })
        });

        if (!response.ok) {
            throw new Error(`HTTP ${response.status}: Failed to start link operation`);
        }

        const data = await response.json();
        
        if (data.error) {
            throw new Error(data.error);
        }
        
        return data;
    }

    /**
     * Fetch job status
     * @param {string} jobId - Job ID
     * @returns {Promise<Object>} Job status data
     */
    async fetchJobStatus(jobId) {
        const response = await fetch(CONFIG.api.jobStatus(jobId), {
            method: 'GET',
            headers: {
                'X-CSRFToken': getCSRFToken()
            }
        });

        if (!response.ok) {
            throw new Error(`HTTP ${response.status}: Failed to fetch job status`);
        }

        const data = await response.json();
        
        if (data.error) {
            throw new Error(data.error);
        }
        
        return data;
    }

    /**
     * Load job history
     * @returns {Promise<Array>} Array of job history items
     */
    async loadHistory() {
        const url = `${CONFIG.api.jobHistory}?operation=${CONFIG.job.operation}&limit=${CONFIG.job.historyLimit}`;
        
        const response = await fetch(url);
        
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}: Failed to load history`);
        }
        
        const data = await response.json();
        return data.jobs || [];
    }
}

export default LinkAPI;
