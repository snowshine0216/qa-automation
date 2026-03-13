/**
 * Customer Defect API Service
 * Handles all API communication for customer defect analysis
 */

import { apiClient } from '/static/js/utils/api-client.js';
import { ErrorHandler } from '/static/js/utils/error-handler.js';
import CONFIG from '../config.js';

export class CustomerDefectAPI {
    constructor() {
        this.baseUrl = '';
    }

    /**
     * Start customer defect analysis
     * @param {Object} analysisData - Analysis configuration
     * @returns {Promise<Object>} Job information
     */
    async startAnalysis(analysisData) {
        try {
            const response = await apiClient.post(
                CONFIG.api.endpoints.startAnalysis,
                analysisData,
                { timeout: CONFIG.polling.timeout }
            );
            return response;
        } catch (error) {
            ErrorHandler.handle(error, 'CustomerDefectAPI.startAnalysis');
            throw error;
        }
    }

    /**
     * Get job status
     * @param {string} jobId - Job ID
     * @returns {Promise<Object>} Job status
     */
    async getJobStatus(jobId) {
        try {
            const response = await apiClient.get(
                `${CONFIG.api.endpoints.jobStatus}${jobId}/`,
                { timeout: CONFIG.polling.timeout }
            );
            return response;
        } catch (error) {
            ErrorHandler.handle(error, 'CustomerDefectAPI.getJobStatus', {
                showToUser: false
            });
            throw error;
        }
    }

    /**
     * Load defects for category
     * @param {string} category - Category name
     * @returns {Promise<Array>} Defects
     */
    async loadDefects(category) {
        try {
            const response = await apiClient.get(
                `${CONFIG.api.endpoints.loadDefects}?category=${category}`,
                { timeout: CONFIG.polling.timeout }
            );
            return response;
        } catch (error) {
            ErrorHandler.handle(error, 'CustomerDefectAPI.loadDefects');
            throw error;
        }
    }

    /**
     * Get defect details
     * @param {string} jobId - Job ID
     * @param {string} issueKey - Issue key
     * @returns {Promise<Object>} Defect details
     */
    async getDefectDetails(jobId, issueKey) {
        try {
            const response = await apiClient.get(
                `/api/jira/customer-defects/defect/?job_id=${jobId}&key=${issueKey}`,
                { timeout: CONFIG.polling.timeout }
            );
            return response;
        } catch (error) {
            ErrorHandler.handle(error, 'CustomerDefectAPI.getDefectDetails');
            throw error;
        }
    }

    /**
     * Get team owners
     * @returns {Promise<Array>} Team owners
     */
    async getTeamOwners() {
        try {
            const response = await apiClient.get(
                CONFIG.api.endpoints.teamOwners,
                { timeout: CONFIG.polling.timeout }
            );
            return response;
        } catch (error) {
            ErrorHandler.handle(error, 'CustomerDefectAPI.getTeamOwners');
            throw error;
        }
    }

    /**
     * Update defect owner
     * @param {string} issueKey - Issue key (e.g., "BCDA-7122")
     * @param {string} newProposedOwner - New proposed owner name
     * @returns {Promise<Object>} Update result
     */
    async updateOwner(issueKey, newProposedOwner) {
        try {
            const response = await apiClient.post(
                CONFIG.api.endpoints.updateOwner,
                { key: issueKey, new_proposed_owner: newProposedOwner },
                { timeout: CONFIG.polling.timeout }
            );
            return response;
        } catch (error) {
            ErrorHandler.handle(error, 'CustomerDefectAPI.updateOwner');
            throw error;
        }
    }

    /**
     * Get recent reports
     * @returns {Promise<Array>} Recent reports
     */
    async getRecentReports() {
        try {
            const response = await apiClient.get(
                CONFIG.api.endpoints.recentReports,
                { timeout: CONFIG.polling.timeout }
            );
            return response;
        } catch (error) {
            ErrorHandler.handle(error, 'CustomerDefectAPI.getRecentReports');
            throw error;
        }
    }

    /**
     * Generate RCA for single defect
     * @param {string} issueKey - Issue key
     * @returns {Promise<Object>} RCA result
     */
    async generateRca(issueKey) {
        try {
            const response = await apiClient.post(
                CONFIG.api.endpoints.generateRca,
                { issue_key: issueKey },
                { timeout: CONFIG.polling.timeout }
            );
            // Response format: { success, issue_key, rca_content, pr_urls, processing_time_seconds }
            return response;
        } catch (error) {
            ErrorHandler.handle(error, 'CustomerDefectAPI.generateRca');
            throw error;
        }
    }

    /**
     * Start batch RCA generation
     * @param {Array} issueKeys - Issue keys
     * @returns {Promise<Object>} Task information
     */
    async startBatchRca(issueKeys) {
        try {
            const response = await apiClient.post(
                CONFIG.api.endpoints.batchRca,
                { issue_keys: issueKeys },
                { timeout: CONFIG.polling.timeout }
            );
            // Response format: { success, task_id, status, message, total_issues }
            return response;
        } catch (error) {
            ErrorHandler.handle(error, 'CustomerDefectAPI.startBatchRca');
            throw error;
        }
    }

    /**
     * Save RCA to Jira
     * @param {string} issueKey - Issue key
     * @param {string} rcaContent - RCA content
     * @returns {Promise<Object>} Save result
     */
    async saveRca(issueKey, rcaContent) {
        try {
            const response = await apiClient.post(
                CONFIG.api.endpoints.saveRca,
                { issue_key: issueKey, rca_content: rcaContent },
                { timeout: CONFIG.polling.timeout }
            );
            return response;
        } catch (error) {
            ErrorHandler.handle(error, 'CustomerDefectAPI.saveRca');
            throw error;
        }
    }

    /**
     * Get completed defects
     * @param {string} category - Category filter (optional)
     * @returns {Promise<Object>} Completed defects
     */
    async getCompletedDefects(category = null) {
        try {
            let url = '/api/jira/customer-defects/details/?status=completed&limit=500';
            if (category && category !== 'all') {
                url += `&category=${category}`;
            }
            const response = await apiClient.get(url, { timeout: CONFIG.polling.timeout });
            return response;
        } catch (error) {
            ErrorHandler.handle(error, 'CustomerDefectAPI.getCompletedDefects');
            throw error;
        }
    }

    /**
     * Get batch RCA status
     * @param {string} taskId - Task ID
     * @returns {Promise<Object>} Batch status
     */
    async getBatchRcaStatus(taskId) {
        try {
            const response = await apiClient.get(
                `${CONFIG.api.endpoints.batchRcaStatus}${taskId}/`,
                { timeout: CONFIG.polling.timeout }
            );
            return response;
        } catch (error) {
            ErrorHandler.handle(error, 'CustomerDefectAPI.getBatchRcaStatus', {
                showToUser: false
            });
            throw error;
        }
    }

    /**
     * Update Jira issues with RCA content and optional labels
     * @param {Array} updates - Array of {issue_key, rca_content, labels?} objects
     * @param {string} globalLabels - Optional comma-separated labels to apply to all issues
     * @returns {Promise<Object>} Update result with labels_added info
     */
    async updateJiraRca(updates, globalLabels = null) {
        try {
            const payload = { updates };
            
            // Add global labels if provided
            if (globalLabels) {
                payload.labels = globalLabels;
            }
            
            const response = await apiClient.post(
                CONFIG.api.endpoints.updateJiraRca,
                payload,
                { timeout: CONFIG.polling.timeout }
            );
            return response;
        } catch (error) {
            ErrorHandler.handle(error, 'CustomerDefectAPI.updateJiraRca');
            throw error;
        }
    }

}

export default CustomerDefectAPI;
