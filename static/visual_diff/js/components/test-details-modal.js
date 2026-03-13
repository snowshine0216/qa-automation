/**
 * Test Details Modal Component
 * Displays detailed test information in a modal dialog
 */

import { escapeHtml } from '../utils/helpers.js';
import ReportRenderer from './report-renderer.js';

export class TestDetailsModal {
    constructor() {
        this.modal = null;
        this.modalInstance = null;
        this.reportRenderer = new ReportRenderer();
        this.createModal();
    }

    /**
     * Create the modal element if it doesn't exist
     */
    createModal() {
        // Check if modal already exists
        let existingModal = document.getElementById('testDetailsModal');
        if (existingModal) {
            this.modal = existingModal;
            return;
        }

        // Create modal HTML
        const modalHtml = `
            <div class="modal fade" id="testDetailsModal" tabindex="-1" aria-labelledby="testDetailsModalLabel" aria-hidden="true">
                <div class="modal-dialog modal-xl modal-dialog-scrollable">
                    <div class="modal-content">
                        <div class="modal-header bg-primary text-white">
                            <h5 class="modal-title" id="testDetailsModalLabel">
                                <i class="fas fa-vial"></i> Test: <span id="modalTestName">-</span>
                            </h5>
                            <button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal" aria-label="Close"></button>
                        </div>
                        <div class="modal-body" id="testDetailsModalBody">
                            <!-- Content will be populated dynamically -->
                        </div>
                        <div class="modal-footer">
                            <a href="#" id="modalJenkinsLink" target="_blank" class="btn btn-outline-primary">
                                <i class="fas fa-external-link-alt"></i> Open in Jenkins
                            </a>
                            <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Close</button>
                        </div>
                    </div>
                </div>
            </div>
        `;

        // Append to body
        document.body.insertAdjacentHTML('beforeend', modalHtml);
        this.modal = document.getElementById('testDetailsModal');
    }

    /**
     * Show the modal with test details
     * @param {Object} testCase - Test case data
     * @param {string} groupName - Group/Job name
     */
    show(testCase, groupName) {
        console.log('TestDetailsModal.show called with:', {
            test_id: testCase.test_id,
            test_name: testCase.test_name,
            test_likely_passed: testCase.test_likely_passed,
            likely_passed: testCase.likely_passed,
            needs_human_review: testCase.needs_human_review,
            needs_review: testCase.needs_review,
            differences_count: (testCase.differences || []).length
        });

        if (!this.modal) {
            this.createModal();
        }

        // Hide existing modal if shown
        if (this.modalInstance) {
            try {
                this.modalInstance.hide();
                this.modalInstance.dispose();
            } catch (e) {
                console.warn('Error disposing modal instance:', e);
            }
            this.modalInstance = null;
        }

        // Wait a tick to ensure old modal is fully disposed
        setTimeout(() => {
            // Update modal title
            const titleSpan = document.getElementById('modalTestName');
            if (titleSpan) {
                titleSpan.textContent = testCase.test_name || 'Unknown Test';
            }

            // Update Jenkins link
            const jenkinsLink = document.getElementById('modalJenkinsLink');
            if (jenkinsLink && testCase.test_url) {
                jenkinsLink.href = testCase.test_url;
                jenkinsLink.style.display = '';
            } else if (jenkinsLink) {
                jenkinsLink.style.display = 'none';
            }

            // Populate modal body with fresh data
            const modalBody = document.getElementById('testDetailsModalBody');
            if (modalBody) {
                // Clear existing content first
                modalBody.innerHTML = '';
                // Then add new content
                modalBody.innerHTML = this.renderTestDetails(testCase, groupName);
            }

            // Show modal using Bootstrap with new instance
            if (typeof bootstrap !== 'undefined') {
                this.modalInstance = new bootstrap.Modal(this.modal);
                this.modalInstance.show();
            } else {
                // Fallback if Bootstrap JS not loaded
                this.modal.classList.add('show');
                this.modal.style.display = 'block';
            }
        }, 100);
    }

    /**
     * Hide the modal
     */
    hide() {
        if (this.modalInstance) {
            this.modalInstance.hide();
        } else if (this.modal) {
            this.modal.classList.remove('show');
            this.modal.style.display = 'none';
        }
    }

    /**
     * Render test details HTML - maintains original modal UI, reuses rendering functions
     * @param {Object} testCase - Test case data
     * @param {string} groupName - Group/Job name
     * @returns {string} HTML string
     */
    renderTestDetails(testCase, groupName) {
        console.log('Rendering test details modal:', {
            test_id: testCase.test_id,
            test_name: testCase.test_name,
            scenario: testCase.scenario,
            test_likely_passed: testCase.test_likely_passed,
            likely_passed: testCase.likely_passed,
            needs_human_review: testCase.needs_human_review,
            differences_count: (testCase.differences || []).length
        });
        
        // Determine status using same logic as ReportRenderer.renderTestCase
        const statusClass = testCase.likely_passed ? 'success' : 'danger';
        const statusText = testCase.likely_passed ? 'Likely Passed' : 'Likely Failed';
        
        // Render categories using same logic
        const categories = (testCase.categories || []).map(c => 
            `<span class="badge bg-secondary me-1">${escapeHtml(c)}</span>`
        ).join('') || '<span class="text-muted">None</span>';

        // Reuse ReportRenderer's renderDifferencesTable function
        const differences = this.reportRenderer.renderDifferencesTable(testCase.differences);

        // Reuse renderImages logic from the test case renderer
        const imagesHtml = this.renderImagesForModal(testCase);
        
        // Render cost metrics if available
        const costMetricsHtml = this.renderCostMetrics(testCase.cost_metrics);

        return `
            <div class="container-fluid">
                <!-- Header Info -->
                <div class="row mb-4">
                    <div class="col-md-4">
                        <strong>Test ID:</strong><br>
                        <span class="text-primary">${escapeHtml(testCase.test_id || 'N/A')}</span>
                    </div>
                    <div class="col-md-4">
                        <strong>Test URL:</strong><br>
                        ${testCase.test_url 
                            ? `<a href="${escapeHtml(testCase.test_url)}" target="_blank" class="text-truncate d-inline-block" style="max-width: 200px;">${escapeHtml(testCase.test_url)}</a>`
                            : '<span class="text-muted">N/A</span>'
                        }
                    </div>
                    <div class="col-md-4">
                        <strong>Platform:</strong><br>
                        ${escapeHtml(testCase.platform || 'Web')}
                    </div>
                </div>

                <div class="row mb-4">
                    <div class="col-md-4">
                        <strong>Job/Group:</strong><br>
                        <span class="badge bg-primary">${escapeHtml(groupName || 'Unknown')}</span>
                    </div>
                    <div class="col-md-4">
                        <strong>Status:</strong><br>
                        <span class="badge bg-${statusClass}">${statusText}</span>
                        ${(testCase.needs_human_review || testCase.needs_review) ? '<span class="badge bg-warning ms-1">Needs Review</span>' : ''}
                    </div>
                    <div class="col-md-4">
                        <strong>Categories:</strong><br>
                        ${categories}
                    </div>
                </div>

                ${costMetricsHtml}

                <hr>

                <!-- Differences Detected -->
                <div class="mb-4">
                    <strong><i class="fas fa-exclamation-triangle"></i> Differences Detected:</strong>
                    <div class="mt-2">
                        ${differences}
                    </div>
                </div>

                <!-- Test Images -->
                ${imagesHtml}
            </div>
        `;
    }
    
    /**
     * Render cost metrics section
     * @param {Object} costMetrics - Cost metrics from API response
     * @returns {string} HTML string
     */
    renderCostMetrics(costMetrics) {
        if (!costMetrics) {
            return '';
        }
        
        // Calculate token usage percentages
        const totalTokens = costMetrics.total_tokens || 0;
        const promptTokens = costMetrics.prompt_tokens || 0;
        const completionTokens = costMetrics.completion_tokens || 0;
        
        const promptPercent = totalTokens > 0 ? ((promptTokens / totalTokens) * 100).toFixed(1) : '0.0';
        const completionPercent = totalTokens > 0 ? ((completionTokens / totalTokens) * 100).toFixed(1) : '0.0';
        
        // Format response time
        const responseTimeSec = costMetrics.response_time_ms 
            ? (costMetrics.response_time_ms / 1000).toFixed(2) + 's'
            : '-';
        
        // Format cost
        const costDisplay = costMetrics.estimated_cost_usd != null
            ? '$' + costMetrics.estimated_cost_usd.toFixed(4)
            : '-';
        
        // Format model name
        const modelName = costMetrics.model_used || '-';
        
        return `
            <div class="cost-metrics-section">
                <h5 class="section-title">
                    <i class="fas fa-dollar-sign"></i> Cost Metrics
                </h5>
                
                <div class="cost-metrics-grid">
                    <!-- Token Stats Row -->
                    <div class="metrics-row">
                        <div class="metric-card">
                            <span class="metric-label">Total Tokens</span>
                            <span class="metric-value">${this.formatNumber(totalTokens)}</span>
                        </div>
                        <div class="metric-card">
                            <span class="metric-label">Prompt</span>
                            <span class="metric-value">${this.formatNumber(promptTokens)}</span>
                        </div>
                        <div class="metric-card">
                            <span class="metric-label">Completion</span>
                            <span class="metric-value">${this.formatNumber(completionTokens)}</span>
                        </div>
                        <div class="metric-card">
                            <span class="metric-label">Response Time</span>
                            <span class="metric-value">${responseTimeSec}</span>
                        </div>
                    </div>
                    
                    <!-- Cost Summary -->
                    <div class="cost-summary">
                        <div class="cost-amount">
                            <span class="cost-label">Estimated Cost:</span>
                            <span class="cost-value">${costDisplay}</span>
                        </div>
                        <div class="cost-model">
                            <span class="model-label">Model:</span>
                            <span class="model-value">${escapeHtml(modelName)}</span>
                        </div>
                    </div>
                    
                    <!-- Token Usage Bar -->
                    <div class="token-usage-bar">
                        <div class="usage-label">Token Usage</div>
                        <div class="usage-bar-container">
                            <div class="usage-bar prompt-bar" style="width: ${promptPercent}%"></div>
                            <div class="usage-bar completion-bar" style="width: ${completionPercent}%"></div>
                        </div>
                        <div class="usage-legend">
                            <span class="legend-item prompt">
                                <span class="legend-color"></span> Prompt: <span>${promptPercent}%</span>
                            </span>
                            <span class="legend-item completion">
                                <span class="legend-color"></span> Completion: <span>${completionPercent}%</span>
                            </span>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }
    
    /**
     * Format number with comma separators
     * @param {number} num - Number to format
     * @returns {string} Formatted number
     */
    formatNumber(num) {
        if (num == null) return '-';
        return num.toLocaleString();
    }

    /**
     * Render images for modal - reuses ReportRenderer image rendering logic
     * @param {Object} testCase - Test case data
     * @returns {string} HTML string
     */
    renderImagesForModal(testCase) {

        // Check for images array (multiple screenshots)
        const images = testCase.images || testCase.all_images || [];
        
        // If no images array, use single image URLs
        if (images.length === 0) {
            // Check if at least one image URL exists and is not null/empty
            const hasAnyImage = (testCase.expected_image_url && testCase.expected_image_url !== '') || 
                               (testCase.actual_image_url && testCase.actual_image_url !== '') || 
                               (testCase.diff_image_url && testCase.diff_image_url !== '');
            
            if (!hasAnyImage) {
                return '<p class="text-muted">No images available</p>';
            }
            
            // Single image set
            return `
                <div class="mb-4">
                    <strong><i class="fas fa-images"></i> Test Images (1 screenshot):</strong>
                    ${this.renderImageSet({
                        screenshot_name: testCase.test_name || 'Screenshot',
                        baseline_image_url: testCase.expected_image_url,
                        current_image_url: testCase.actual_image_url,
                        mismatch_image_url: testCase.diff_image_url
                    })}
                </div>
            `;
        }

        // Multiple images - Render ALL of them
        let html = `
            <div class="mb-4">
                <strong><i class="fas fa-images"></i> Test Images (${images.length} screenshots):</strong>
        `;

        images.forEach((img, index) => {
            html += `
                <div class="mt-3">
                    <h6 class="text-muted"><i class="fas fa-image"></i> Screenshot ${index + 1}: ${escapeHtml(img.screenshot_name || `${index}.png`)}</h6>
                    ${this.renderImageSet(img)}
                </div>
            `;
        });

        html += '</div>';
        return html;
    }

    /**
     * Render a single image set (diff, actual, baseline)
     * @param {Object} imageSet - Image URLs
     * @returns {string} HTML string
     */
    renderImageSet(imageSet) {
        return `
            <div class="row mt-2">
                <div class="col-md-4">
                    <div class="card">
                        <div class="card-header bg-danger text-white py-1">
                            <small><strong>Diff Image</strong></small>
                        </div>
                        <div class="card-body p-2 text-center">
                            ${imageSet.mismatch_image_url 
                                ? `<img src="${escapeHtml(imageSet.mismatch_image_url)}" 
                                        class="img-fluid image-thumbnail" 
                                        alt="Diff" 
                                        style="max-height: 250px; cursor: pointer;"
                                        loading="lazy">`
                                : '<p class="text-muted mb-0">No image</p>'
                            }
                        </div>
                    </div>
                </div>
                <div class="col-md-4">
                    <div class="card">
                        <div class="card-header bg-info text-white py-1">
                            <small><strong>Actual Image</strong></small>
                        </div>
                        <div class="card-body p-2 text-center">
                            ${imageSet.current_image_url 
                                ? `<img src="${escapeHtml(imageSet.current_image_url)}" 
                                        class="img-fluid image-thumbnail" 
                                        alt="Actual" 
                                        style="max-height: 250px; cursor: pointer;"
                                        loading="lazy">`
                                : '<p class="text-muted mb-0">No image</p>'
                            }
                        </div>
                    </div>
                </div>
                <div class="col-md-4">
                    <div class="card">
                        <div class="card-header bg-success text-white py-1">
                            <small><strong>Baseline Image</strong></small>
                        </div>
                        <div class="card-body p-2 text-center">
                            ${imageSet.baseline_image_url 
                                ? `<img src="${escapeHtml(imageSet.baseline_image_url)}" 
                                        class="img-fluid image-thumbnail" 
                                        alt="Baseline" 
                                        style="max-height: 250px; cursor: pointer;"
                                        loading="lazy">`
                                : '<p class="text-muted mb-0">No image</p>'
                            }
                        </div>
                    </div>
                </div>
            </div>
        `;
    }
}

export default TestDetailsModal;

