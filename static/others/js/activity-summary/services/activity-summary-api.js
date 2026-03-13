// static/others/js/activity-summary/services/activity-summary-api.js
/**
 * API service for Activity Summary feature.
 * Handles team member fetching and GitHub/Jira summary API calls.
 * Design Reference: ACTIVITY_SUMMARY_UI_TDD_PLAN.md Section 6.1
 */

import { apiClient } from '/static/js/utils/api-client.js';
import { CONFIG } from '../config.js';

export class ActivitySummaryAPI {
    constructor(client = apiClient) {
        this.client = client;
        this.endpoints = CONFIG.api.endpoints;
    }

    /**
     * Fetch team members with email and github_user mapping from team_owner.yaml
     * @returns {Promise<{members: Array<{name: string, email: string, github_user: string}>}>}
     */
    async getTeamMembers() {
        return this.client.get(this.endpoints.teamMembers);
    }

    /**
     * Start GitHub activity summary task
     * @param {Object} request - Request parameters
     * @param {Array<string>} request.user_list - List of GitHub usernames
     * @param {string} request.start_time - Start time ISO string
     * @param {string} request.end_time - End time ISO string
     * @param {string} request.timezone - Timezone name
     * @param {AbortSignal} [signal] - Optional AbortController signal
     * @returns {Promise<{success: boolean, task_id: string, status: string}>}
     */
    async startGitHubSummary(request, signal = null) {
        const options = signal ? { signal } : {};
        return this.client.post(this.endpoints.github.start, request, options);
    }

    /**
     * Start Jira activity summary task
     * @param {Object} request - Request parameters
     * @param {Array<string>} request.user_list - List of email addresses
     * @param {string} request.start_time - Start time ISO string
     * @param {string} request.end_time - End time ISO string
     * @param {string} request.timezone - Timezone name
     * @param {AbortSignal} [signal] - Optional AbortController signal
     * @returns {Promise<{success: boolean, task_id: string, status: string}>}
     */
    async startJiraSummary(request, signal = null) {
        const options = signal ? { signal } : {};
        return this.client.post(this.endpoints.jira.start, request, options);
    }

    /**
     * Get GitHub task status
     * @param {string} taskId - Task ID to poll
     * @param {AbortSignal} [signal] - Optional AbortController signal
     * @returns {Promise<Object>} Task status response
     */
    async getGitHubStatus(taskId, signal = null) {
        const url = `${this.endpoints.github.status}${taskId}/`;
        const options = signal ? { signal } : {};
        return this.client.get(url, {}, options);
    }

    /**
     * Get Jira task status
     * @param {string} taskId - Task ID to poll
     * @param {AbortSignal} [signal] - Optional AbortController signal
     * @returns {Promise<Object>} Task status response
     */
    async getJiraStatus(taskId, signal = null) {
        const url = `${this.endpoints.jira.status}${taskId}/`;
        const options = signal ? { signal } : {};
        return this.client.get(url, {}, options);
    }

    /**
     * Fetch result data from MinIO URL (for large results)
     * @param {string} url - Presigned MinIO URL
     * @returns {Promise<Object>} Result data
     */
    async fetchResultFromUrl(url) {
        const response = await fetch(url);
        if (!response.ok) {
            throw new Error(`Failed to fetch result: ${response.status}`);
        }
        return response.json();
    }
}

export default ActivitySummaryAPI;
