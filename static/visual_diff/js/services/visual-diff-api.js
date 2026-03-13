/**
 * Visual Diff API Service
 * Handles all API communication for visual diff analysis
 */

import { apiClient } from '/static/js/utils/api-client.js';
import { ErrorHandler } from '/static/js/utils/error-handler.js';
import CONFIG from '../config.js';

export class VisualDiffAPI {
    constructor() {
        this.baseUrl = '';
    }

    /**
     * Start a new visual diff analysis
     * @param {Object} analysisData - Analysis configuration data
     * @returns {Promise<Object>} Task information
     */
    async startAnalysis(analysisData) {
        try {
            const response = await apiClient.post(
                CONFIG.api.endpoints.startAnalysis,
                analysisData,
                { timeout: CONFIG.polling.timeout }
            );

            console.log('Analysis started:', response);
            return response;

        } catch (error) {
            ErrorHandler.handle(error, 'VisualDiffAPI.startAnalysis', {
                showToUser: true,
                logToConsole: true
            });
            throw error;
        }
    }

    /**
     * Start a debug mode analysis (no Jenkins URL required)
     * @param {Object} debugData - Debug analysis data with image URLs
     * @returns {Promise<Object>} Task information
     */
    async startDebugAnalysis(debugData) {
        try {
            const response = await apiClient.post(
                CONFIG.api.endpoints.debugAnalyze,
                debugData,
                { timeout: CONFIG.polling.timeout }
            );

            console.log('Debug analysis started:', response);
            return response;

        } catch (error) {
            ErrorHandler.handle(error, 'VisualDiffAPI.startDebugAnalysis', {
                showToUser: true,
                logToConsole: true
            });
            throw error;
        }
    }

    /**
     * Get the status of a running task
     * @param {string} taskId - Task ID to check
     * @returns {Promise<Object>} Task status and progress
     */
    async getTaskStatus(taskId) {
        try {
            const response = await apiClient.get(
                CONFIG.api.endpoints.taskStatus(taskId),
                { timeout: CONFIG.polling.timeout }
            );

            return response;

        } catch (error) {
            ErrorHandler.handle(error, 'VisualDiffAPI.getTaskStatus', {
                showToUser: false,  // Don't show polling errors to user
                logToConsole: true
            });
            throw error;
        }
    }

    /**
     * Get report data for a completed analysis
     * Note: Report data is now included in the task status response when status='completed'.
     * This method is kept for backward compatibility but may not be needed.
     * @param {string} taskId - Task ID (same as report ID)
     * @returns {Promise<Object>} Report data from task status
     * @deprecated Use getTaskStatus() instead - report is included when task completes
     */
    async getReportData(taskId) {
        try {
            // Report data is now returned as part of task status when completed
            const response = await this.getTaskStatus(taskId);
            return response.report || response;

        } catch (error) {
            ErrorHandler.handle(error, 'VisualDiffAPI.getReportData', {
                showToUser: true,
                logToConsole: true
            });
            throw error;
        }
    }

    /**
     * Get detailed report by report ID
     * @param {number} reportId - Report ID to fetch
     * @returns {Promise<Object>} Detailed report data with all test analyses
     */
    async getDetailedReport(reportId) {
        try {
            const response = await apiClient.get(
                CONFIG.api.endpoints.reportDetail(reportId),
                { timeout: CONFIG.polling.timeout }
            );

            console.log('Detailed report fetched:', response);
            return response;

        } catch (error) {
            ErrorHandler.handle(error, 'VisualDiffAPI.getDetailedReport', {
                showToUser: true,
                logToConsole: true
            });
            throw error;
        }
    }

    /**
     * Cancel a running analysis
     * @param {string} taskId - Task ID to cancel
     * @returns {Promise<Object>} Cancellation result
     */
    async cancelAnalysis(taskId) {
        try {
            const response = await apiClient.post(
                `/visual-diff/api/cancel-task/${taskId}/`,
                {},
                { timeout: CONFIG.polling.timeout }
            );

            console.log('Analysis cancelled:', response);
            return response;

        } catch (error) {
            ErrorHandler.handle(error, 'VisualDiffAPI.cancelAnalysis', {
                showToUser: true,
                logToConsole: true
            });
            throw error;
        }
    }
}

export default VisualDiffAPI;
