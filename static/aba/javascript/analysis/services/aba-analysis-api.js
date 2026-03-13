/**
 * ABA Analysis API Service
 * Handles all API communication for ABA analysis
 */

import { apiClient } from '/static/js/utils/api-client.js';
import { ErrorHandler } from '/static/js/utils/error-handler.js';
import CONFIG from '../config.js';

export class ABAAnalysisAPI {
    constructor() {
        this.baseUrl = '';
    }

    /**
     * Call API endpoint with optional retry logic using proxy pattern
     * @param {string} endpoint - Endpoint name from CONFIG.api.endpoints
     * @param {Object} payload - Request payload
     * @param {number} maxRetries - Maximum retries
     * @returns {Promise<Object>} API response
     */
    async callWithRetry(endpoint, payload, maxRetries = CONFIG.api.retries) {
        let lastError;
        const totalAttempts = maxRetries + 1; // At least 1 attempt

        for (let attempt = 1; attempt <= totalAttempts; attempt++) {
            try {
                // Use proxy endpoint with wrapped payload
                const proxyPayload = {
                    endpoint: CONFIG.api.endpoints[endpoint],
                    payload: payload
                };

                const response = await apiClient.post(
                    CONFIG.api.proxyEndpoint,
                    proxyPayload,
                    { 
                        timeout: CONFIG.api.timeout,
                        retries: 0  // Disable apiClient's internal retry logic
                    }
                );

                return response;

            } catch (error) {
                lastError = error;
                
                if (maxRetries === 0 || attempt === totalAttempts) {
                    // No retries or last attempt - fail immediately
                    console.error(`API call failed:`, error);
                } else {
                    console.error(`Attempt ${attempt}/${totalAttempts} failed:`, error);
                }

                if (attempt < totalAttempts && maxRetries > 0) {
                    await this.sleep(CONFIG.api.retryDelay);
                }
            }
        }

        throw lastError;
    }

    /**
     * Sync builds from Jenkins
     * @param {Object} params - Build parameters
     * @returns {Promise<Object>} Sync result
     */
    async syncBuilds(params) {
        try {
            return await this.callWithRetry('syncBuilds', params);
        } catch (error) {
            ErrorHandler.handle(error, 'ABAAnalysisAPI.syncBuilds', { showToUser: false });
            throw error;
        }
    }

    /**
     * Sync tests from builds
     * @param {Object} params - Test parameters
     * @returns {Promise<Object>} Sync result
     */
    async syncTests(params) {
        try {
            return await this.callWithRetry('syncTests', params);
        } catch (error) {
            ErrorHandler.handle(error, 'ABAAnalysisAPI.syncTests', { showToUser: false });
            throw error;
        }
    }

    /**
     * Sync test notes
     * @param {Object} params - Notes parameters
     * @returns {Promise<Object>} Sync result
     */
    async syncNotes(params) {
        try {
            return await this.callWithRetry('syncNotes', params);
        } catch (error) {
            ErrorHandler.handle(error, 'ABAAnalysisAPI.syncNotes', { showToUser: false });
            throw error;
        }
    }

    /**
     * Store RAG data
     * @param {Object} params - RAG parameters
     * @returns {Promise<Object>} Store result
     */
    async storeRagData(params) {
        try {
            return await this.callWithRetry('storeRagData', params);
        } catch (error) {
            ErrorHandler.handle(error, 'ABAAnalysisAPI.storeRagData', { showToUser: false });
            throw error;
        }
    }

    /**
     * Store notes
     * @param {Object} params - Notes parameters
     * @returns {Promise<Object>} Store result
     */
    async storeNotes(params) {
        try {
            return await this.callWithRetry('storeNotes', params);
        } catch (error) {
            ErrorHandler.handle(error, 'ABAAnalysisAPI.storeNotes', { showToUser: false });
            throw error;
        }
    }

    /**
     * Analyze notes
     * @param {Object} params - Analysis parameters
     * @returns {Promise<Object>} Analysis result
     */
    async analyzeNotes(params) {
        try {
            return await this.callWithRetry('analyzeNotes', params);
        } catch (error) {
            ErrorHandler.handle(error, 'ABAAnalysisAPI.analyzeNotes', { showToUser: false });
            throw error;
        }
    }

    /**
     * Analyze results
     * @param {Object} params - Analysis parameters
     * @returns {Promise<Object>} Analysis result
     */
    async analyzeResults(params) {
        try {
            return await this.callWithRetry('analyzeResults', params);
        } catch (error) {
            ErrorHandler.handle(error, 'ABAAnalysisAPI.analyzeResults', { showToUser: false });
            throw error;
        }
    }

    /**
     * Analyze build data
     * @param {Object} params - Analysis parameters
     * @returns {Promise<Object>} Analysis result
     */
    async analyzeBuildData(params) {
        try {
            return await this.callWithRetry('analyzeBuildData', params);
        } catch (error) {
            ErrorHandler.handle(error, 'ABAAnalysisAPI.analyzeBuildData', { showToUser: false });
            throw error;
        }
    }

    /**
     * Prepare analysis data
     * @param {Object} params - Analysis parameters
     * @returns {Promise<Object>} Preparation result
     */
    async prepareAnalysisData(params) {
        try {
            return await this.callWithRetry('prepareAnalysisData', params);
        } catch (error) {
            ErrorHandler.handle(error, 'ABAAnalysisAPI.prepareAnalysisData', { showToUser: false });
            throw error;
        }
    }

    /**
     * Generate report
     * @param {Object} params - Report parameters
     * @returns {Promise<Object>} Report result
     */
    async generateReport(params) {
        try {
            return await this.callWithRetry('generateReport', params);
        } catch (error) {
            ErrorHandler.handle(error, 'ABAAnalysisAPI.generateReport', { showToUser: false });
            throw error;
        }
    }

    /**
     * Sleep utility
     * @param {number} ms - Milliseconds to sleep
     * @returns {Promise<void>}
     */
    sleep(ms) {
        return new Promise(resolve => setTimeout(resolve, ms));
    }
}

export default ABAAnalysisAPI;
