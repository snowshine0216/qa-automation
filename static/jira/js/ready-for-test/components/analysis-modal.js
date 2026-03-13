/**
 * Analysis Modal Component.
 * Handles the defect analysis modal display and interactions.
 * 
 * BEST PRACTICES FOR MODAL MANAGEMENT:
 * ====================================
 * 1. ALWAYS hide loading modals BEFORE showing content modals
 *    - Prevents z-index conflicts and visual glitches
 *    - Ensures clean modal transitions
 * 
 * 2. Add a small delay (100ms) between hiding loading modal and showing content modal
 *    - Prevents race conditions when data loads quickly (e.g., from cache)
 *    - Allows DOM to fully process modal hide animations
 * 
 * 3. Always hide loading modals in both success and error cases
 *    - Use try/finally blocks or ensure hideLoadingModal() is called in catch blocks
 * 
 * 4. Never show multiple modals simultaneously
 *    - Check if a modal is already showing before showing another
 *    - Use modal state flags to prevent duplicate shows
 * 
 * 5. Proper z-index management:
 *    - Loading modals: z-index 9999+
 *    - Content modals: z-index 1055 (Bootstrap default)
 *    - Ensure loading modal backdrop is removed when hidden
 * 
 * 6. Use Bootstrap modal events for cleanup:
 *    - Listen to 'hidden.bs.modal' event for cleanup
 *    - Remove event listeners when modal is closed
 */

import { showLoadingModal, hideLoadingModal } from '/static/js/utils/modal-manager.js';
import { showToast } from '../utils/toast.js';

export class AnalysisModal {
  constructor(modalId, api) {
    this.modal = document.getElementById(modalId);
    this.api = api;
    this.currentIssueKey = null;
    
    // Track if already initialized to prevent duplicate event listeners
    this.isInitialized = false;
    
    // Flag to prevent duplicate submissions
    this.isSubmitting = false;
    
    this.initializeElements();
    this.attachEventListeners();
  }

  initializeElements() {
    this.elements = {
      issueKey: document.getElementById('modalIssueKey'),
      issueKeyLink: document.getElementById('modalIssueKeyLink'),
      assignee: document.getElementById('modalAssignee'),
      summary: document.getElementById('modalIssueSummary'),
      status: document.getElementById('modalStatus'),
      priority: document.getElementById('modalPriority'),
      project: document.getElementById('modalProject'),
      analysisEditor: document.getElementById('analysisEditor'),
      analysisDetailsContainer: document.getElementById('analysisDetailsContainer'),
      reopenBtn: document.getElementById('reopenBtn'),
      markDoneBtn: document.getElementById('markDoneBtn')
    };
  }

  async show(issueKey, useCache) {
    this.currentIssueKey = issueKey;
    let loadingModalInstance = null;
    
    try {
      // Show loading modal
      loadingModalInstance = showLoadingModal('Loading defect details...');
      
      // Fetch data in parallel
      const [detailsResponse, analysisResponse] = await Promise.all([
        this.api.getDefectDetails([issueKey], useCache),
        this.api.analyzeDefect(issueKey, useCache)
      ]);
      
      if (!detailsResponse.defects || detailsResponse.defects.length === 0) {
        throw new Error('Defect not found');
      }

      // IMPORTANT: Hide loading modal BEFORE showing analysis modal
      // This prevents z-index conflicts and ensures clean modal transitions
      hideLoadingModal();
      
      // Small delay to ensure loading modal is fully hidden before showing analysis modal
      // This prevents race conditions when data loads quickly (e.g., from cache)
      await new Promise(resolve => setTimeout(resolve, 100));
      
      // Populate and show analysis modal
      this.populateModal(detailsResponse.defects[0], analysisResponse);
      const bootstrapModal = new bootstrap.Modal(this.modal);
      bootstrapModal.show();
      
    } catch (error) {
      // Always hide loading modal on error
      hideLoadingModal();
      showToast(`Failed to load defect: ${error.message}`, 'error');
      throw error;
    }
  }

  populateModal(defect, analysis) {
    // Populate issue information
    this.elements.issueKey.textContent = defect.issue_key;
    this.elements.issueKeyLink.href = defect.url || defect.jira_url || '#';
    this.elements.assignee.textContent = defect.assignee || 'Unassigned';
    this.elements.summary.textContent = defect.summary || '';
    this.elements.status.textContent = defect.status || '';
    this.elements.priority.textContent = defect.priority || 'N/A';
    this.elements.project.textContent = defect.project || '';
    
    // Populate analysis details in organized cards
    this.populateAnalysisDetails(analysis);
    
    // Populate analysis editor with formatted text
    const analysisText = this.formatAnalysisText(analysis);
    this.elements.analysisEditor.value = analysisText;
  }

  populateAnalysisDetails(analysis) {
    if (!analysis) {
      this.elements.analysisDetailsContainer.innerHTML = '<div class="alert alert-info">No analysis available</div>';
      return;
    }

    let html = '';

    // Fix Summary Card
    if (analysis.fix_summary) {
      html += `
        <div class="card mb-3">
          <div class="card-header bg-primary text-white">
            <h6 class="mb-0"><i class="fas fa-wrench me-2"></i>Fix Summary</h6>
          </div>
          <div class="card-body">
            <p class="mb-0">${this.escapeHtml(analysis.fix_summary)}</p>
          </div>
        </div>
      `;
    }

    // Fix Details Card
    if (analysis.fix_details && Array.isArray(analysis.fix_details) && analysis.fix_details.length > 0) {
      html += `
        <div class="card mb-3">
          <div class="card-header bg-info text-white">
            <h6 class="mb-0"><i class="fas fa-list-ul me-2"></i>Fix Details</h6>
          </div>
          <div class="card-body">
            <ul class="mb-0">
              ${analysis.fix_details.map(detail => `<li>${this.escapeHtml(detail)}</li>`).join('')}
            </ul>
          </div>
        </div>
      `;
    }

    // Influence Summary Card
    if (analysis.influence_summary) {
      html += `
        <div class="card mb-3">
          <div class="card-header bg-warning text-dark">
            <h6 class="mb-0"><i class="fas fa-project-diagram me-2"></i>Influence Summary</h6>
          </div>
          <div class="card-body">
            <p class="mb-0">${this.escapeHtml(analysis.influence_summary)}</p>
          </div>
        </div>
      `;
    }

    // Influenced Areas Card
    if (analysis.influenced_areas && Array.isArray(analysis.influenced_areas) && analysis.influenced_areas.length > 0) {
      html += `
        <div class="card mb-3">
          <div class="card-header bg-secondary text-white">
            <h6 class="mb-0"><i class="fas fa-sitemap me-2"></i>Influenced Areas</h6>
          </div>
          <div class="card-body">
            <ul class="mb-0">
              ${analysis.influenced_areas.map(area => `<li>${this.escapeHtml(area)}</li>`).join('')}
            </ul>
          </div>
        </div>
      `;
    }

    // Test Suggestions Card
    if (analysis.test_suggestions && Array.isArray(analysis.test_suggestions) && analysis.test_suggestions.length > 0) {
      html += `
        <div class="card mb-3">
          <div class="card-header bg-success text-white">
            <h6 class="mb-0"><i class="fas fa-lightbulb me-2"></i>Test Suggestions</h6>
          </div>
          <div class="card-body">
            <ol class="mb-0">
              ${analysis.test_suggestions.map(suggestion => `<li>${this.escapeHtml(suggestion)}</li>`).join('')}
            </ol>
          </div>
        </div>
      `;
    }

    // Test Focus Areas Card
    if (analysis.test_focus_areas && Array.isArray(analysis.test_focus_areas) && analysis.test_focus_areas.length > 0) {
      html += `
        <div class="card mb-3">
          <div class="card-header bg-danger text-white">
            <h6 class="mb-0"><i class="fas fa-bullseye me-2"></i>Test Focus Areas</h6>
          </div>
          <div class="card-body">
            <ul class="mb-0">
              ${analysis.test_focus_areas.map(area => `<li><strong>${this.escapeHtml(area)}</strong></li>`).join('')}
            </ul>
          </div>
        </div>
      `;
    }

    // Metadata Card
    const metadataItems = [];
    if (analysis.pr_count !== undefined) {
      metadataItems.push(`<strong>PR Count:</strong> ${analysis.pr_count}`);
    }
    if (analysis.comment_count !== undefined) {
      metadataItems.push(`<strong>Comment Count:</strong> ${analysis.comment_count}`);
    }
    if (analysis.timestamp) {
      const timestamp = new Date(analysis.timestamp).toLocaleString();
      metadataItems.push(`<strong>Analysis Time:</strong> ${timestamp}`);
    }

    if (metadataItems.length > 0) {
      html += `
        <div class="card mb-3">
          <div class="card-header bg-dark text-white">
            <h6 class="mb-0"><i class="fas fa-info-circle me-2"></i>Metadata</h6>
          </div>
          <div class="card-body">
            <div class="row">
              ${metadataItems.map(item => `<div class="col-md-4 mb-2">${item}</div>`).join('')}
            </div>
          </div>
        </div>
      `;
    }

    this.elements.analysisDetailsContainer.innerHTML = html || '<div class="alert alert-warning">No analysis details available</div>';
  }

  escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
  }

  formatAnalysisText(analysis) {
    if (!analysis) return '';
    
    // Build comprehensive analysis text with all details
    const sections = [];
    
    // Fix Summary
    if (analysis.fix_summary) {
      sections.push(`FIX SUMMARY:\n${analysis.fix_summary}`);
    }
    
    // Fix Details
    if (analysis.fix_details && Array.isArray(analysis.fix_details) && analysis.fix_details.length > 0) {
      sections.push(`\nFIX DETAILS:\n${analysis.fix_details.map((detail, idx) => `${idx + 1}. ${detail}`).join('\n')}`);
    }
    
    // Influence Summary
    if (analysis.influence_summary) {
      sections.push(`\nINFLUENCE SUMMARY:\n${analysis.influence_summary}`);
    }
    
    // Influenced Areas
    if (analysis.influenced_areas && Array.isArray(analysis.influenced_areas) && analysis.influenced_areas.length > 0) {
      sections.push(`\nINFLUENCED AREAS:\n${analysis.influenced_areas.map((area, idx) => `• ${area}`).join('\n')}`);
    }
    
    // Test Suggestions
    if (analysis.test_suggestions && Array.isArray(analysis.test_suggestions) && analysis.test_suggestions.length > 0) {
      sections.push(`\nTEST SUGGESTIONS:\n${analysis.test_suggestions.map((suggestion, idx) => `${idx + 1}. ${suggestion}`).join('\n')}`);
    }
    
    // Test Focus Areas
    if (analysis.test_focus_areas && Array.isArray(analysis.test_focus_areas) && analysis.test_focus_areas.length > 0) {
      sections.push(`\nTEST FOCUS AREAS:\n${analysis.test_focus_areas.map((area, idx) => `• ${area}`).join('\n')}`);
    }
    
    return sections.length > 0 ? sections.join('\n\n') : '';
  }

  attachEventListeners() {
    // Prevent duplicate event listeners
    if (this.isInitialized) {
      console.warn('[AnalysisModal] Already initialized, skipping event listener attachment');
      return;
    }
    
    // Use AbortController to manage event listeners
    this.abortController = new AbortController();
    const signal = this.abortController.signal;
    
    this.elements.markDoneBtn.addEventListener('click', () => this.handleMarkDone(), { signal });
    this.elements.reopenBtn.addEventListener('click', () => this.handleReopen(), { signal });
    
    this.isInitialized = true;
  }

  async handleMarkDone() {
    // Guard against null issue key
    if (!this.currentIssueKey) {
      showToast('No defect selected', 'error');
      return;
    }
    
    const analysisText = this.elements.analysisEditor.value.trim();
    if (!analysisText) {
      showToast('Please enter test summary', 'warning');
      return;
    }
    
    // Prevent duplicate submissions
    if (this.isSubmitting) {
      return;
    }
    this.isSubmitting = true;
    
    try {
      await this.api.markDone(this.currentIssueKey, analysisText);
      showToast(`Defect ${this.currentIssueKey} marked as Done`, 'success');
      bootstrap.Modal.getInstance(this.modal).hide();
      this.onSuccess();
    } catch (error) {
      showToast(`Error: ${error.message}`, 'error');
    } finally {
      this.isSubmitting = false;
    }
  }

  async handleReopen() {
    // Guard against null issue key
    if (!this.currentIssueKey) {
      showToast('No defect selected', 'error');
      return;
    }
    
    const analysisText = this.elements.analysisEditor.value.trim();
    if (!analysisText) {
      showToast('Please enter reason for reopening', 'warning');
      return;
    }
    
    // Prevent duplicate submissions
    if (this.isSubmitting) {
      return;
    }
    this.isSubmitting = true;
    
    try {
      await this.api.reopen(this.currentIssueKey, analysisText, analysisText);
      showToast(`Defect ${this.currentIssueKey} reopened`, 'success');
      bootstrap.Modal.getInstance(this.modal).hide();
      this.onSuccess();
    } catch (error) {
      showToast(`Error: ${error.message}`, 'error');
    } finally {
      this.isSubmitting = false;
    }
  }

  onSuccess() {
    // Callback to refresh table
    if (this.onSuccessCallback) {
      this.onSuccessCallback();
    }
  }
}
