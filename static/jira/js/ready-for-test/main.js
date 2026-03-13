/**
 * Ready for Test Main Application.
 * Entry point for the Ready for Test defect monitoring feature.
 */

// CRITICAL: Immediate console log at the very top to verify script execution
// This must appear before any imports to catch execution issues
console.log('=== READY FOR TEST APP: SCRIPT LOADED ===');
console.log('[ReadyForTestApp] Script file loaded and executing...');
console.log('[ReadyForTestApp] Timestamp:', new Date().toISOString());

import { ReadyForTestApi } from './services/ready-for-test-api.js';
import { DefectsTable } from './components/defects-table.js';
import { AnalysisModal } from './components/analysis-modal.js';
import { ErrorHandler } from '/static/js/utils/error-handler.js';
import { showToast } from './utils/toast.js';

console.log('[ReadyForTestApp] All imports completed successfully');

class ReadyForTestApp {
  constructor() {
    console.log('[ReadyForTestApp] Constructor called');
    this.api = new ReadyForTestApi();
    this.table = new DefectsTable('defectsTableBody', (issueKey) => this.openModal(issueKey));
    this.modal = new AnalysisModal('analysisModal', this.api);
    this.modal.onSuccessCallback = () => this.performSearch();
    
    // Cache for user info to avoid duplicate searches
    this.userCache = new Map();
    
    // Flag to prevent change event during initial population
    this.isPopulatingDropdown = false;
    
    // Flag to prevent duplicate search calls
    this.isSearching = false;
    
    // Initialize elements first
    this.initializeElements();
    console.log('[ReadyForTestApp] Elements initialized:', {
      teamOwnerSelect: !!this.elements.teamOwnerSelect,
      searchBtn: !!this.elements.searchBtn,
      readyStateFilter: !!this.elements.readyStateFilter,
      useCacheToggle: !!this.elements.useCacheToggle
    });
    
    // Attach event listeners
    this.attachEventListeners();
    
    // Always load team owners - API call will happen regardless of element state
    // populateTeamOwners will handle element availability
    this.loadTeamOwners().catch(err => {
      console.error('[ReadyForTestApp] Unhandled error in loadTeamOwners:', err);
    });
  }


  initializeElements() {
    this.elements = {
      teamOwnerSelect: document.getElementById('teamOwnerSelect'),
      readyStateFilter: document.getElementById('readyStateFilter'),
      useCacheToggle: document.getElementById('useCacheToggle'),
      searchBtn: document.getElementById('searchDefectsBtn')
    };
    
    // Verify critical elements exist
    if (!this.elements.teamOwnerSelect) {
      console.error('Critical element teamOwnerSelect not found in DOM');
    }
    if (!this.elements.searchBtn) {
      console.error('Critical element searchDefectsBtn not found in DOM');
    }
  }

  attachEventListeners() {
    // Use AbortController to prevent duplicate event listeners
    this.abortController = new AbortController();
    const signal = this.abortController.signal;
    
    this.elements.searchBtn.addEventListener('click', () => this.performSearch(), { signal });
    // Only search user when dropdown changes, not perform full search
    this.elements.teamOwnerSelect.addEventListener('change', () => this.onTeamOwnerChange(), { signal });
  }

  async onTeamOwnerChange() {
    // Skip if we're currently populating the dropdown
    if (this.isPopulatingDropdown) {
      return;
    }
    
    const ownerName = this.elements.teamOwnerSelect.value;
    if (!ownerName) {
      return;
    }
    
    // Check cache first
    if (this.userCache.has(ownerName)) {
      return;
    }
    
    try {
      // Only search user when dropdown changes (if not cached)
      const user = await this.api.searchUser(ownerName);
      if (user) {
        this.userCache.set(ownerName, user);
      }
    } catch (error) {
      ErrorHandler.handle(error, 'onTeamOwnerChange');
      // Don't show error toast for user search on dropdown change
    }
  }

  async loadTeamOwners() {
    try {
      console.log('[ReadyForTestApp] loadTeamOwners() called');
      console.log('[ReadyForTestApp] API instance:', this.api);
      console.log('[ReadyForTestApp] API endpoints:', this.api?.endpoints);
      console.log('[ReadyForTestApp] Endpoint URL:', this.api?.endpoints?.teamOwners);
      
      // Always make the API call, even if element doesn't exist yet
      const response = await this.api.getTeamOwners();
      console.log('[ReadyForTestApp] API response received:', response);
      console.log('[ReadyForTestApp] Response type:', typeof response);
      console.log('[ReadyForTestApp] Response keys:', response ? Object.keys(response) : 'null');
      
      // Handle response structure: {success: true, total: X, owners: [...]}
      // apiClient.get() returns the parsed JSON response directly
      const owners = response?.owners || [];
      
      console.log('[ReadyForTestApp] Extracted owners:', owners);
      console.log('[ReadyForTestApp] Owners count:', owners.length);
      
      if (!owners || owners.length === 0) {
        console.warn('[ReadyForTestApp] No team owners found in response');
        // Still try to populate (will show "No team owners found" message)
        if (this.elements?.teamOwnerSelect) {
          this.populateTeamOwners([]);
        }
        showToast('No team owners found', 'warning');
        return;
      }
      
      console.log(`[ReadyForTestApp] Loaded ${owners.length} team owners, populating dropdown...`);
      
      // Ensure element exists before populating
      if (!this.elements?.teamOwnerSelect) {
        console.warn('[ReadyForTestApp] teamOwnerSelect not found, retrying in 200ms...');
        setTimeout(() => {
          if (this.elements?.teamOwnerSelect) {
            this.populateTeamOwners(owners);
          } else {
            console.error('[ReadyForTestApp] teamOwnerSelect still not found after retry');
            // Store owners for later population
            this.pendingOwners = owners;
          }
        }, 200);
        return;
      }
      
      this.populateTeamOwners(owners);
      console.log('[ReadyForTestApp] Team owners populated successfully');
      // Don't auto-search on page load - user must click search button
    } catch (error) {
      console.error('[ReadyForTestApp] ERROR loading team owners:', error);
      console.error('[ReadyForTestApp] Error name:', error.name);
      console.error('[ReadyForTestApp] Error message:', error.message);
      console.error('[ReadyForTestApp] Error stack:', error.stack);
      if (error.responseData) {
        console.error('[ReadyForTestApp] Error responseData:', error.responseData);
      }
      ErrorHandler.handle(error, 'loadTeamOwners');
      const errorMessage = error.message || error.responseData?.error || 'Unknown error';
      console.error('[ReadyForTestApp] Final error message:', errorMessage);
      showToast(`Failed to load team owners: ${errorMessage}`, 'error');
      // Populate with empty state on error
      if (this.elements?.teamOwnerSelect) {
        this.populateTeamOwners([]);
      }
    }
  }

  populateTeamOwners(owners) {
    console.log('[ReadyForTestApp] populateTeamOwners() called with', owners?.length || 0, 'owners');
    
    // Try to get element if not already initialized
    if (!this.elements?.teamOwnerSelect) {
      console.log('[ReadyForTestApp] Elements not initialized, initializing now...');
      this.initializeElements();
    }
    
    // Ensure element exists
    if (!this.elements?.teamOwnerSelect) {
      console.error('[ReadyForTestApp] CRITICAL: teamOwnerSelect element not found!');
      console.error('[ReadyForTestApp] Storing owners for later population');
      // Store owners for later population
      this.pendingOwners = owners;
      // Try again after a delay
      setTimeout(() => {
        if (this.elements?.teamOwnerSelect) {
          console.log('[ReadyForTestApp] Element found on retry, populating now');
          this.populateTeamOwners(this.pendingOwners || owners);
          delete this.pendingOwners;
        }
      }, 500);
      return;
    }
    
    // Set flag to prevent change event during population
    this.isPopulatingDropdown = true;
    
    // Clear existing options
    this.elements.teamOwnerSelect.innerHTML = '';
    
    if (!owners || owners.length === 0) {
      const option = document.createElement('option');
      option.value = '';
      option.textContent = 'No team owners found';
      this.elements.teamOwnerSelect.appendChild(option);
      this.isPopulatingDropdown = false;
      console.log('[ReadyForTestApp] Populated empty state');
      return;
    }

    // Populate dropdown with team owners
    owners.forEach((owner, index) => {
      const option = document.createElement('option');
      // Handle both object format {name: "...", ...} and string format
      const ownerName = typeof owner === 'string' ? owner : (owner.name || owner);
      option.value = ownerName;
      option.textContent = ownerName;
      if (index === 0) option.selected = true;
      this.elements.teamOwnerSelect.appendChild(option);
    });
    
    console.log(`[ReadyForTestApp] Successfully populated ${owners.length} team owners in dropdown`);
    
    // Reset flag after a short delay to allow DOM to update
    setTimeout(() => {
      this.isPopulatingDropdown = false;
    }, 100);
  }

  async performSearch() {
    // Prevent duplicate calls
    if (this.isSearching) {
      return;
    }
    
    const ownerName = this.elements.teamOwnerSelect.value;
    const readyState = this.elements.readyStateFilter.value;
    const useCache = this.elements.useCacheToggle.checked;

    if (!ownerName) {
      showToast('Please select a team owner', 'warning');
      return;
    }

    this.isSearching = true;
    try {
      // Step 1: Search for user by owner name (use cache if available)
      let user = this.userCache.get(ownerName);
      if (!user) {
        user = await this.api.searchUser(ownerName);
        if (user) {
          this.userCache.set(ownerName, user);
        }
      }
      
      if (!user || !user.displayName) {
        showToast(`User not found: ${ownerName}`, 'error');
        return;
      }

      // Step 2: Search defects to get issue keys
      const searchResult = await this.api.searchDefects(user.displayName, readyState, useCache);
      
      if (!searchResult.defects || searchResult.defects.length === 0) {
        this.table.render([]);
        showToast('No defects found', 'info', 2000);
        return;
      }

      // Step 3: Extract issue keys from search results
      const issueKeys = searchResult.defects.map(d => d.issue_key);
      
      // Step 4: Get full defect details using issue keys
      const detailsResult = await this.api.getDefectDetails(issueKeys, useCache);
      
      if (!detailsResult.success || !detailsResult.defects) {
        this.table.render([]);
        showToast('Failed to retrieve defect details', 'error');
        return;
      }
      
      // Step 5: Normalize defect data to match table expectations
      const normalizedDefects = detailsResult.defects.map(defect => ({
        issue_key: defect.issue_key,
        summary: defect.summary || '',
        priority: defect.priority || 'N/A',
        status: defect.status || '',
        assignee: defect.assignee || 'Unassigned',
        jira_url: defect.url || defect.jira_url || `#${defect.issue_key}`
      }));
      
      // Step 6: Cache in local storage if successful
      this.cacheDefectDetails(normalizedDefects);
      
      // Step 7: Render full defect details in table
      this.table.render(normalizedDefects);
      
      if (detailsResult.total > 0) {
        showToast(`Found ${detailsResult.total} defects`, 'info', 2000);
      } else {
        showToast('No defects found', 'info', 2000);
      }
    } catch (error) {
      ErrorHandler.handle(error, 'performSearch');
      showToast(`Search failed: ${error.message}`, 'error');
    } finally {
      this.isSearching = false;
    }
  }

  cacheDefectDetails(defects) {
    try {
      const cacheKey = 'ready_for_test_defects_cache';
      const cacheData = {
        defects: defects,
        timestamp: new Date().toISOString()
      };
      localStorage.setItem(cacheKey, JSON.stringify(cacheData));
    } catch (error) {
      // Silently fail if localStorage is not available
      console.warn('Failed to cache defect details:', error);
    }
  }

  getCachedDefectDetails() {
    try {
      const cacheKey = 'ready_for_test_defects_cache';
      const cached = localStorage.getItem(cacheKey);
      if (cached) {
        const cacheData = JSON.parse(cached);
        // Check if cache is less than 5 minutes old
        const cacheAge = new Date() - new Date(cacheData.timestamp);
        if (cacheAge < 5 * 60 * 1000) {
          return cacheData.defects;
        }
      }
    } catch (error) {
      console.warn('Failed to retrieve cached defect details:', error);
    }
    return null;
  }

  async openModal(issueKey) {
    const useCache = this.elements.useCacheToggle.checked;
    try {
      await this.modal.show(issueKey, useCache);
    } catch (error) {
      ErrorHandler.handle(error, 'openModal');
      // Error toast already shown in modal.show()
    }
  }
}

// Initialize app when DOM is ready (only once)
// Use immediate execution to ensure this runs as soon as script loads
console.log('[ReadyForTestApp] Module execution started');
console.log('[ReadyForTestApp] document.readyState:', document.readyState);
console.log('[ReadyForTestApp] window.readyForTestApp exists?', !!window.readyForTestApp);

function initReadyForTestApp() {
  console.log('[ReadyForTestApp] initReadyForTestApp() called');
  
  // Verify critical DOM elements exist
  const teamOwnerSelect = document.getElementById('teamOwnerSelect');
  console.log('[ReadyForTestApp] teamOwnerSelect element:', teamOwnerSelect);
  
  if (!teamOwnerSelect) {
    console.error('[ReadyForTestApp] CRITICAL: teamOwnerSelect element not found!');
    console.error('[ReadyForTestApp] Available elements:', {
      searchBtn: !!document.getElementById('searchDefectsBtn'),
      readyStateFilter: !!document.getElementById('readyStateFilter'),
      useCacheToggle: !!document.getElementById('useCacheToggle'),
      defectsTableBody: !!document.getElementById('defectsTableBody')
    });
    // Retry after delay
    setTimeout(initReadyForTestApp, 500);
    return;
  }
  
  try {
    console.log('[ReadyForTestApp] Creating app instance...');
    window.readyForTestApp = new ReadyForTestApp();
    console.log('[ReadyForTestApp] App instance created successfully');
  } catch (error) {
    console.error('[ReadyForTestApp] ERROR creating app instance:', error);
    console.error('[ReadyForTestApp] Error name:', error.name);
    console.error('[ReadyForTestApp] Error message:', error.message);
    console.error('[ReadyForTestApp] Error stack:', error.stack);
  }
}

// Initialize immediately if DOM is ready, otherwise wait
if (!window.readyForTestApp) {
  if (document.readyState === 'loading') {
    console.log('[ReadyForTestApp] DOM still loading, waiting for DOMContentLoaded');
    document.addEventListener('DOMContentLoaded', () => {
      console.log('[ReadyForTestApp] DOMContentLoaded event fired');
      initReadyForTestApp();
    });
  } else {
    console.log('[ReadyForTestApp] DOM already ready, initializing immediately');
    // Small delay to ensure all scripts are loaded
    setTimeout(() => {
      initReadyForTestApp();
    }, 100);
  }
} else {
  console.log('[ReadyForTestApp] App already initialized, skipping');
}
