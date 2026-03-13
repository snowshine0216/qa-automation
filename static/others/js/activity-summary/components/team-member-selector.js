// static/others/js/activity-summary/components/team-member-selector.js
/**
 * TeamMemberSelector - Multi-select dropdown for team members with email/github mapping.
 * Design Reference: ACTIVITY_SUMMARY_UI_TDD_PLAN.md Section 6.3
 */

import { CONFIG } from '../config.js';

export class TeamMemberSelector {
    constructor(containerId, options = {}) {
        this.containerId = containerId;
        this.container = null;
        this.selectElement = null;
        this.members = [];  // Store full member objects with email/github mapping
        this.options = {
            maxSelection: options.maxSelection || CONFIG.ui.maxTeamMembers,
            placeholder: options.placeholder || 'Select team members...'
        };
    }

    /**
     * Initialize the selector component
     * @param {Object} opts - Optional override options
     */
    init(opts = {}) {
        this.options = { ...this.options, ...opts };
        this.container = document.getElementById(this.containerId);
        
        // Internal tracking of selected indices (fallback for browser quirks)
        this.selectedIndices = new Set();
        
        // STICKY selection - never cleared automatically, only by explicit clear() call
        // This is our last resort fallback for extreme browser quirks
        this._stickySelection = new Set();
        this._stickySelectionTime = 0;
        
        // Timestamp of last successful update (for debouncing)
        this._lastUpdateTime = 0;
        this._lastUpdateCount = 0;
        
        if (!this.container) {
            console.error(`TeamMemberSelector: Container ${this.containerId} not found`);
            return;
        }

        // Create select element
        this.selectElement = document.createElement('select');
        this.selectElement.id = `${this.containerId}-select`;
        this.selectElement.className = 'form-select';
        this.selectElement.multiple = true;
        this.selectElement.size = 6;
        this.selectElement.setAttribute('aria-label', this.options.placeholder);

        // Track selection changes via multiple event handlers for reliability
        // 1. Change event (fires after DOM state is updated)
        this.selectElement.addEventListener('change', () => {
            this.updateInternalSelection();
            this.enforceMaxSelection();
        });
        
        // 2. Mousedown - capture selection intent BEFORE any focus changes
        this.selectElement.addEventListener('mousedown', (e) => {
            // Store that we're actively selecting
            this._isSelecting = true;
        });
        
        // 3. Mouseup - finalize selection tracking
        this.selectElement.addEventListener('mouseup', (e) => {
            if (this._isSelecting) {
                this._isSelecting = false;
                // Sync internal state with current DOM state
                this.updateInternalSelection();
            }
        });
        
        // 4. Focusout - CRITICAL: Capture final selection state BEFORE focus leaves
        // This is when browser quirks often occur (DOM state may become stale)
        this.selectElement.addEventListener('focusout', () => {
            // Force sync internal state one final time while DOM is still reliable
            // Use requestAnimationFrame to ensure DOM is stable
            requestAnimationFrame(() => {
                this.updateInternalSelection();
            });
        });

        this.container.innerHTML = '';
        this.container.appendChild(this.selectElement);

        // Add helper text
        const helpText = document.createElement('small');
        helpText.className = 'form-text text-muted';
        helpText.textContent = `Hold Ctrl/Cmd to select multiple members (max ${this.options.maxSelection})`;
        this.container.appendChild(helpText);
    }

    /**
     * Update internal selection tracking based on current select element state.
     * 
     * IMPORTANT: This uses a "high water mark" approach - we only REMOVE selections
     * if the DOM explicitly shows them deselected. We never clear all selections
     * just because DOM reports 0 (which happens due to browser quirks).
     */
    updateInternalSelection() {
        if (!this.selectElement) return;
        
        const now = Date.now();
        
        // Read current DOM state
        const domSelectedIndices = new Set();
        Array.from(this.selectElement.options).forEach((opt, index) => {
            if (opt.selected) {
                domSelectedIndices.add(index);
            }
        });
        
        const previousCount = this.selectedIndices.size;
        const stickyCount = this._stickySelection ? this._stickySelection.size : 0;
        const domCount = domSelectedIndices.size;
        
        // If DOM shows selections, update ALL tracking states
        if (domCount > 0) {
            this.selectedIndices.clear();
            domSelectedIndices.forEach(index => this.selectedIndices.add(index));
            
            // Also update sticky selection (never auto-cleared)
            this._stickySelection = new Set(domSelectedIndices);
            this._stickySelectionTime = now;
            
            // Track successful update
            this._lastUpdateTime = now;
            this._lastUpdateCount = domCount;
            
            console.log(`TeamMemberSelector: Selection updated - ${this.selectedIndices.size} members selected (DOM: ${domCount})`);
            return;
        }
        
        // DOM shows 0 - check if this is a browser quirk
        // CRITICAL: If we had selections in ANY tracking mechanism, keep them
        if (previousCount > 0 || stickyCount > 0) {
            console.warn(
                `TeamMemberSelector: DOM reports 0 but tracking has selections ` +
                `(internal=${previousCount}, sticky=${stickyCount}). Keeping state.`
            );
            
            // Restore from sticky if internal was somehow cleared
            if (previousCount === 0 && stickyCount > 0) {
                this.selectedIndices = new Set(this._stickySelection);
                console.log(`TeamMemberSelector: Restored ${stickyCount} selections from sticky backup`);
            }
            return;
        }
        
        // DEBOUNCE: If we just had a successful update with selections,
        // ignore updates that would clear the state within 100ms
        if (this._lastUpdateCount > 0 && (now - this._lastUpdateTime) < 100) {
            console.warn(
                `TeamMemberSelector: Ignoring rapid update that would clear ${this._lastUpdateCount} selections.`
            );
            return;
        }
        
        console.log(`TeamMemberSelector: Selection updated - ${this.selectedIndices.size} members selected (DOM: ${domCount})`);
    }

    /**
     * Populate dropdown with team members
     * @param {Array<{name: string, email: string, github_user?: string}>} members
     */
    populateOptions(members) {
        this.members = members || [];
        
        if (!this.selectElement) {
            console.error('TeamMemberSelector: Not initialized');
            return;
        }

        this.selectElement.innerHTML = '';

        this.members.forEach((member, index) => {
            const option = document.createElement('option');
            option.value = index.toString();
            option.textContent = member.name;
            
            // Store mapping data in data attributes
            option.dataset.email = member.email || '';
            option.dataset.githubUser = member.github_user || '';
            option.dataset.name = member.name || '';
            
            this.selectElement.appendChild(option);
        });
    }

    /**
     * Enforce maximum selection limit
     */
    enforceMaxSelection() {
        if (!this.selectElement) return;

        const selectedOptions = Array.from(this.selectElement.selectedOptions);
        if (selectedOptions.length > this.options.maxSelection) {
            // Deselect the last selected items beyond limit
            for (let i = this.options.maxSelection; i < selectedOptions.length; i++) {
                selectedOptions[i].selected = false;
            }
            
            // Show warning
            console.warn(`TeamMemberSelector: Maximum ${this.options.maxSelection} members allowed`);
        }
    }

    /**
     * Get selected members with full mapping data.
     * Uses internal tracking and sticky selection as fallbacks when DOM is unreliable.
     * 
     * @returns {Array<{name: string, email: string, github_user: string}>}
     */
    getSelectedMembers() {
        if (!this.selectElement) return [];

        const allOptions = Array.from(this.selectElement.options);
        
        // First try DOM selectedOptions
        let selectedOptions = Array.from(this.selectElement.selectedOptions);
        
        // FALLBACK 1: If DOM shows 0 but internal tracking has selections
        if (selectedOptions.length === 0 && this.selectedIndices && this.selectedIndices.size > 0) {
            console.warn(
                `TeamMemberSelector.getSelectedMembers: DOM reports 0, using internal tracking (${this.selectedIndices.size} selections)`
            );
            selectedOptions = Array.from(this.selectedIndices)
                .filter(index => index < allOptions.length)
                .map(index => allOptions[index]);
        }
        
        // FALLBACK 2: If internal is also 0 but sticky has selections (within 30s)
        if (selectedOptions.length === 0 && this._stickySelection && this._stickySelection.size > 0) {
            const stickyAge = this._stickySelectionTime ? (Date.now() - this._stickySelectionTime) : Infinity;
            if (stickyAge < 30000) {
                console.warn(
                    `TeamMemberSelector.getSelectedMembers: Using sticky backup (${this._stickySelection.size} selections, age=${Math.round(stickyAge/1000)}s)`
                );
                selectedOptions = Array.from(this._stickySelection)
                    .filter(index => index < allOptions.length)
                    .map(index => allOptions[index]);
            }
        }

        return selectedOptions.map(option => ({
            name: option.dataset.name,
            email: option.dataset.email,
            github_user: option.dataset.githubUser || undefined
        }));
    }

    /**
     * Get list of emails for selected members (for Jira API)
     * @returns {Array<string>}
     */
    getEmailList() {
        return this.getSelectedMembers()
            .map(m => m.email)
            .filter(email => email);
    }

    /**
     * Get list of GitHub usernames for selected members (for GitHub API)
     * @returns {Array<string>}
     */
    getGitHubUserList() {
        return this.getSelectedMembers()
            .map(m => m.github_user)
            .filter(user => user);
    }

    /**
     * Clear selection - explicitly clears ALL tracking including sticky
     */
    clear() {
        if (this.selectElement) {
            Array.from(this.selectElement.options).forEach(opt => opt.selected = false);
        }
        // Clear internal tracking
        if (this.selectedIndices) {
            this.selectedIndices.clear();
        }
        // Clear sticky selection (only done explicitly)
        if (this._stickySelection) {
            this._stickySelection.clear();
        }
        this._stickySelectionTime = 0;
        this._lastUpdateTime = 0;
        this._lastUpdateCount = 0;
    }

    /**
     * Set disabled state
     * @param {boolean} disabled
     */
    setDisabled(disabled) {
        if (this.selectElement) {
            this.selectElement.disabled = disabled;
        }
    }

    /**
     * Check if at least one member is selected
     * Uses multiple fallbacks to handle browser quirks:
     * 1. Sticky selection (never auto-cleared - most reliable)
     * 2. Internal Set tracking
     * 3. Recent successful update count
     * 4. DOM state checks (both selectedOptions and manual iteration)
     * 
     * IMPORTANT: This method NEVER returns false without checking ALL sources.
     * 
     * @returns {boolean}
     */
    hasSelection() {
        if (!this.selectElement) {
            console.warn('TeamMemberSelector.hasSelection: selectElement is null');
            return false;
        }
        
        // Force sync from DOM BEFORE checking - captures any pending state
        // This is critical because the click on Generate button may have caused focus change
        const domSelectedNow = Array.from(this.selectElement.options)
            .filter(opt => opt.selected);
        
        // If DOM shows selections now, update ALL tracking immediately
        if (domSelectedNow.length > 0) {
            if (!this.selectedIndices || this.selectedIndices.size === 0) {
                console.log(`TeamMemberSelector.hasSelection: Force-syncing ${domSelectedNow.length} selections from DOM`);
                this.selectedIndices = new Set();
            }
            domSelectedNow.forEach((opt) => {
                const actualIndex = Array.from(this.selectElement.options).indexOf(opt);
                if (actualIndex >= 0) {
                    this.selectedIndices.add(actualIndex);
                    // Also update sticky
                    if (this._stickySelection) {
                        this._stickySelection.add(actualIndex);
                        this._stickySelectionTime = Date.now();
                    }
                }
            });
            this._lastUpdateTime = Date.now();
            this._lastUpdateCount = domSelectedNow.length;
        }
        
        // 0. STICKY selection - ULTIMATE fallback (never auto-cleared, only by explicit clear())
        const stickyCount = this._stickySelection ? this._stickySelection.size : 0;
        const stickyAge = this._stickySelectionTime ? (Date.now() - this._stickySelectionTime) : Infinity;
        // Consider sticky valid if it was set within the last 30 seconds
        const validStickyCount = stickyAge < 30000 ? stickyCount : 0;
        
        // 1. Internal tracking - PRIMARY source of truth
        const internalCount = this.selectedIndices ? this.selectedIndices.size : 0;
        
        // 2. Recent update count - SECONDARY source (within 500ms)
        const recentUpdateCount = (Date.now() - this._lastUpdateTime < 500) ? this._lastUpdateCount : 0;
        
        // 3. DOM state checks - TERTIARY (may be unreliable when select loses focus)
        const selectedOptionsCount = this.selectElement.selectedOptions.length;
        const manualIterationCount = domSelectedNow.length;
        
        // Log for debugging
        console.log(`TeamMemberSelector.hasSelection: ` +
            `sticky=${validStickyCount}, internal=${internalCount}, recentUpdate=${recentUpdateCount}, ` +
            `selectedOptions=${selectedOptionsCount}, manualCheck=${manualIterationCount}`);
        
        // Use the maximum of all counts - at least one source should be reliable
        const maxCount = Math.max(validStickyCount, internalCount, recentUpdateCount, selectedOptionsCount, manualIterationCount);
        
        // If sticky has selections but internal doesn't, restore from sticky
        if (maxCount > 0 && internalCount === 0 && validStickyCount > 0) {
            console.log(`TeamMemberSelector.hasSelection: Restoring ${validStickyCount} from sticky to internal`);
            this.selectedIndices = new Set(this._stickySelection);
        }
        
        if (maxCount > 0) {
            console.log(`TeamMemberSelector.hasSelection: Found ${maxCount} selections`);
            return true;
        }
        
        console.log('TeamMemberSelector.hasSelection: No selections found');
        return false;
    }

    /**
     * Get the number of selected members
     * @returns {number}
     */
    getSelectionCount() {
        if (!this.selectElement) return 0;
        
        // Use internal tracking if available
        if (this.selectedIndices && this.selectedIndices.size > 0) {
            return this.selectedIndices.size;
        }
        
        // Fallback to selectedOptions
        return this.selectElement.selectedOptions.length;
    }
}

export default TeamMemberSelector;
