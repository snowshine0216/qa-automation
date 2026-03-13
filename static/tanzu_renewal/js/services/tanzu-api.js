/**
 * Tanzu Auto-Renewal API Service
 * Handles all API communication with the backend
 */
import { apiClient } from '/static/js/utils/api-client.js';
import { CONFIG } from '../config.js';

export class TanzuApi {
    constructor() {
        this.baseUrl = CONFIG.api.baseUrl;
    }

    /**
     * Fetch all registrations
     * @returns {Promise<Object>} Registration list response
     */
    async getRegistrations() {
        const url = `${this.baseUrl}${CONFIG.api.endpoints.registrations}`;
        return apiClient.get(url);
    }

    /**
     * Get single registration details
     * @param {string} id - Registration UUID
     * @returns {Promise<Object>} Registration details
     */
    async getRegistration(id) {
        const url = `${this.baseUrl}${CONFIG.api.endpoints.registrations}/${id}`;
        return apiClient.get(url);
    }

    /**
     * Register environments for auto-renewal
     * @param {string[]} environmentIds - Array of environment short IDs
     * @returns {Promise<Object>} Registration result
     */
    async registerEnvironments(environmentIds) {
        const url = `${this.baseUrl}${CONFIG.api.endpoints.registrations}`;
        return apiClient.post(url, { environment_ids: environmentIds });
    }

    /**
     * Deactivate a registration
     * @param {string} id - Registration UUID
     * @returns {Promise<Object>} Deactivation result
     */
    async deactivateRegistration(id) {
        const url = `${this.baseUrl}${CONFIG.api.endpoints.registrations}/${id}`;
        return apiClient.delete(url);
    }

    /**
     * Fetch whitelist environments from GitHub
     * @returns {Promise<Object>} Whitelist environments
     */
    async getWhitelistEnvironments() {
        const url = `${this.baseUrl}${CONFIG.api.endpoints.whitelist}`;
        return apiClient.get(url);
    }

    /**
     * Fetch renewal history
     * @param {number} limit - Maximum number of records
     * @returns {Promise<Object>} Renewal history
     */
    async getHistory(limit = 50) {
        const url = `${this.baseUrl}${CONFIG.api.endpoints.history}?limit=${limit}`;
        return apiClient.get(url);
    }
}

// Export singleton instance
export const tanzuApi = new TanzuApi();
