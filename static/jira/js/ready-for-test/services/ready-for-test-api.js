/**
 * API Service for Ready for Test feature.
 * Handles all API communication for defect management.
 */

import { apiClient } from '/static/js/utils/api-client.js';

export class ReadyForTestApi {
  constructor() {
    this.endpoints = {
      teamOwners: '/api/jira/customer-defects/owners',
      searchUser: '/api/jira/users/search',
      searchDefects: '/api/jira/ready-for-test/search',
      defectDetails: '/api/jira/defect-details',
      analyze: '/api/jira/ready-for-test/analyze',
      markDone: '/api/jira/ready-for-test/mark-done',
      reopen: '/api/jira/ready-for-test/reopen'
    };
  }

  async getTeamOwners() {
    console.log('ReadyForTestApi: Calling getTeamOwners()');
    console.log('ReadyForTestApi: Endpoint:', this.endpoints.teamOwners);
    try {
      const response = await apiClient.get(this.endpoints.teamOwners, { active_only: true });
      console.log('ReadyForTestApi: getTeamOwners response:', response);
      return response;
    } catch (error) {
      console.error('ReadyForTestApi: Error in getTeamOwners:', error);
      throw error;
    }
  }

  async searchUser(query) {
    if (!query) throw new Error('Query is required');
    return apiClient.get(this.endpoints.searchUser, { query });
  }

  async searchDefects(assignee, readyState, useCache) {
    return apiClient.get(this.endpoints.searchDefects, {
      assignee,
      ready_state: readyState,
      use_cache: useCache
    });
  }

  async getDefectDetails(issueKeys, useCache) {
    // Note: use_cache parameter is not supported by backend
    // Caching is handled internally by JiraService
    return apiClient.get(this.endpoints.defectDetails, {
      issue_keys: issueKeys.join(',')
    });
  }

  async analyzeDefect(issueKey, useCache) {
    return apiClient.post(this.endpoints.analyze, {
      issue_key: issueKey,
      use_cache: useCache
    });
  }

  async markDone(issueKey, testSummary) {
    // test_results should be the default value, not the analysis text
    const defaultTestResults = 'test passed on latest build';
    return apiClient.post(this.endpoints.markDone, {
      issue_key: issueKey,
      test_summary: testSummary,
      test_results: defaultTestResults
    });
  }

  async reopen(issueKey, reason, nextSteps) {
    return apiClient.post(this.endpoints.reopen, {
      issue_key: issueKey,
      reason,
      next_steps: nextSteps,
      reassign_to_previous: true
    });
  }
}
