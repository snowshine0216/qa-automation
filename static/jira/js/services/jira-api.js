/**
 * Jira API Service
 * Handles all API communication for Jira test set copy
 * 
 * Workflow:
 * 1. submitCopyJob() - Submit job and get preview (status: pending_confirmation)
 * 2. confirmJob() - Confirm and start execution (status: running)
 * 3. pollJobStatus() - Poll for progress updates
 */

import { apiClient } from '/static/js/utils/api-client.js';
import { ErrorHandler } from '/static/js/utils/error-handler.js';
import CONFIG from '../config.js';

export class JiraAPI {
    constructor() {
        this.baseUrl = '';
    }

    /**
     * Load sprints from Jira
     * @returns {Promise<Array>} Sprints data
     */
    async loadSprintsAndVersions() {
        try {
            const response = await apiClient.get(
                CONFIG.api.endpoints.loadSprintsVersions,
                { timeout: CONFIG.polling.timeout }
            );
            return response;
        } catch (error) {
            ErrorHandler.handle(error, 'JiraAPI.loadSprintsAndVersions');
            throw error;
        }
    }

    /**
     * Load versions/releases from Jira
     * @returns {Promise<Array>} Versions data
     */
    async loadProjectsAndReleases() {
        try {
            const response = await apiClient.get(
                CONFIG.api.endpoints.loadProjectsReleases,
                { timeout: CONFIG.polling.timeout }
            );
            return response;
        } catch (error) {
            ErrorHandler.handle(error, 'JiraAPI.loadProjectsAndReleases');
            throw error;
        }
    }

    /**
     * Load projects from Jira
     * @returns {Promise<Array>} Projects data
     */
    async loadProjects() {
        try {
            const response = await apiClient.get(
                CONFIG.api.endpoints.loadProjects,
                { timeout: CONFIG.polling.timeout }
            );
            return response;
        } catch (error) {
            ErrorHandler.handle(error, 'JiraAPI.loadProjects');
            throw error;
        }
    }

    /**
     * Submit copy job for preview
     * This is the first step - returns a preview that needs confirmation
     * @param {Object} jobData - Job configuration with filter_criteria, sprint_mapping, target_release
     * @returns {Promise<Object>} Job info with preview (status: pending_confirmation)
     */
    async submitCopyJob(jobData) {
        try {
            const response = await apiClient.post(
                CONFIG.api.endpoints.submitJob,
                jobData,
                { timeout: CONFIG.polling.timeout }
            );
            return response;
        } catch (error) {
            ErrorHandler.handle(error, 'JiraAPI.submitCopyJob');
            throw error;
        }
    }

    /**
     * Confirm and execute a pending job
     * This is the second step - starts actual execution after preview review
     * @param {string} jobId - Job ID to confirm
     * @returns {Promise<Object>} Confirmation result (status: running)
     */
    async confirmJob(jobId) {
        try {
            const response = await apiClient.post(
                CONFIG.api.endpoints.confirmJob(jobId),
                {},
                { timeout: CONFIG.polling.timeout }
            );
            return response;
        } catch (error) {
            ErrorHandler.handle(error, 'JiraAPI.confirmJob');
            throw error;
        }
    }

    /**
     * Get detailed job status
     * @param {string} jobId - Job ID
     * @returns {Promise<Object>} Full job details
     */
    async getJobStatus(jobId) {
        try {
            const response = await apiClient.get(
                CONFIG.api.endpoints.jobDetail(jobId),
                { timeout: CONFIG.polling.timeout }
            );
            return response;
        } catch (error) {
            // Don't show error to user for polling requests
            ErrorHandler.handle(error, 'JiraAPI.getJobStatus', {
                showToUser: false
            });
            throw error;
        }
    }

    /**
     * Poll job status (lightweight endpoint for frequent polling)
     * @param {string} jobId - Job ID
     * @returns {Promise<Object>} Job status with progress
     */
    async pollJobStatus(jobId) {
        try {
            const response = await apiClient.get(
                CONFIG.api.endpoints.jobPoll(jobId),
                { timeout: CONFIG.polling.timeout }
            );
            return response;
        } catch (error) {
            // Don't show error to user for polling requests
            ErrorHandler.handle(error, 'JiraAPI.pollJobStatus', {
                showToUser: false
            });
            throw error;
        }
    }

    /**
     * Poll Celery task status
     * @param {string} taskId - Celery task ID
     * @returns {Promise<Object>} Task status with progress
     */
    async pollTaskStatus(taskId) {
        const response = await apiClient.get(
            CONFIG.api.endpoints.taskStatus(taskId),
            { timeout: CONFIG.polling.timeout }
        );
        return response;
    }

    /**
     * Cancel a running or pending job
     * @param {string} jobId - Job ID
     * @returns {Promise<Object>} Cancellation result
     */
    async cancelJob(jobId) {
        try {
            const response = await apiClient.post(
                CONFIG.api.endpoints.cancelJob(jobId),
                {},
                { timeout: CONFIG.polling.timeout }
            );
            return response;
        } catch (error) {
            ErrorHandler.handle(error, 'JiraAPI.cancelJob');
            throw error;
        }
    }

    /**
     * Get list of jobs
     * @param {Object} options - Query options { status, limit, offset, operation }
     * @returns {Promise<Object>} Jobs list with pagination
     */
    async getJobList(options = {}) {
        try {
            const params = new URLSearchParams();
            if (options.status) params.append('status', options.status);
            if (options.limit) params.append('limit', options.limit);
            if (options.offset) params.append('offset', options.offset);
            if (options.operation) params.append('operation', options.operation);

            const url = params.toString()
                ? `${CONFIG.api.endpoints.jobList}?${params.toString()}`
                : CONFIG.api.endpoints.jobList;

            const response = await apiClient.get(url, { timeout: CONFIG.polling.timeout });
            return response;
        } catch (error) {
            ErrorHandler.handle(error, 'JiraAPI.getJobList');
            throw error;
        }
    }

    /**
     * Get job summary
     * @param {string} jobId - Job ID
     * @returns {Promise<Object>} Job summary
     */
    async getJobSummary(jobId) {
        try {
            const response = await apiClient.get(
                CONFIG.api.endpoints.jobSummary(jobId),
                { timeout: CONFIG.polling.timeout }
            );
            return response;
        } catch (error) {
            ErrorHandler.handle(error, 'JiraAPI.getJobSummary');
            throw error;
        }
    }

    /**
     * Get detailed job report
     * @param {string} jobId - Job ID
     * @returns {Promise<Object>} Detailed job report
     */
    async getJobReport(jobId) {
        try {
            const response = await apiClient.get(
                CONFIG.api.endpoints.jobReport(jobId),
                { timeout: CONFIG.polling.timeout }
            );
            return response;
        } catch (error) {
            ErrorHandler.handle(error, 'JiraAPI.getJobReport');
            throw error;
        }
    }

    /**
     * Get saved filter criteria
     * @returns {Promise<Object>} Saved filters list
     */
    async getSavedFilters() {
        try {
            const response = await apiClient.get(
                CONFIG.api.endpoints.filterCriteria,
                { timeout: CONFIG.polling.timeout }
            );
            return response;
        } catch (error) {
            ErrorHandler.handle(error, 'JiraAPI.getSavedFilters');
            throw error;
        }
    }

    /**
     * Save filter criteria
     * @param {Object} filterData - Filter data { saved_name, filter_criteria, is_favorite }
     * @returns {Promise<Object>} Save result
     */
    async saveFilter(filterData) {
        try {
            const response = await apiClient.post(
                CONFIG.api.endpoints.filterCriteria,
                filterData,
                { timeout: CONFIG.polling.timeout }
            );
            return response;
        } catch (error) {
            ErrorHandler.handle(error, 'JiraAPI.saveFilter');
            throw error;
        }
    }

    /**
     * Delete filter criteria
     * @param {string} filterId - Filter ID
     * @returns {Promise<Object>} Delete result
     */
    async deleteFilter(filterId) {
        try {
            const response = await apiClient.delete(
                CONFIG.api.endpoints.filterCriteriaDetail(filterId),
                { timeout: CONFIG.polling.timeout }
            );
            return response;
        } catch (error) {
            ErrorHandler.handle(error, 'JiraAPI.deleteFilter');
            throw error;
        }
    }

    /**
     * Update filter criteria
     * @param {string} filterId - Filter ID
     * @param {Object} filterData - Updated filter data
     * @returns {Promise<Object>} Update result
     */
    async updateFilter(filterId, filterData) {
        try {
            const response = await apiClient.put(
                CONFIG.api.endpoints.filterCriteriaDetail(filterId),
                filterData,
                { timeout: CONFIG.polling.timeout }
            );
            return response;
        } catch (error) {
            ErrorHandler.handle(error, 'JiraAPI.updateFilter');
            throw error;
        }
    }

    /**
     * Get filter criteria details by ID
     * @param {string} filterId - Filter ID
     * @returns {Promise<Object>} Filter details
     */
    async getFilterDetails(filterId) {
        try {
            const response = await apiClient.get(
                CONFIG.api.endpoints.filterCriteriaDetail(filterId),
                { timeout: CONFIG.polling.timeout }
            );
            return response;
        } catch (error) {
            ErrorHandler.handle(error, 'JiraAPI.getFilterDetails');
            throw error;
        }
    }
}

export default JiraAPI;
