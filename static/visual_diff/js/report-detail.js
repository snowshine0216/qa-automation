/**
 * Report Detail Page - Analysis Mode and Reference Images Handler
 */

import CONFIG from './config.js';
import { formatTime, formatModel, calcPercent } from './utils/helpers.js';

/**
 * Cost Metrics Display Component
 * Renders cost metrics card for report and test-level views
 */
class CostMetricsDisplay {
    constructor(containerId) {
        this.container = document.getElementById(containerId);
    }
    
    /**
     * Render cost metrics from analysis report
     * @param {Object} metrics - Cost metrics from API (cost_metrics field)
     */
    render(metrics) {
        if (!this.container || !metrics) return;
        
        this.container.innerHTML = `
            <div class="cost-metrics-card">
                <h5><i class="fas fa-chart-line"></i> Cost Metrics</h5>
                
                <div class="metrics-grid">
                    <div class="metric-item">
                        <span class="metric-label">Test Count</span>
                        <span class="metric-value">${metrics.test_count || 1}</span>
                    </div>
                    
                    <div class="metric-item">
                        <span class="metric-label">Response Time</span>
                        <span class="metric-value">${formatTime(metrics.response_time_ms)}</span>
                    </div>
                    
                    <div class="metric-item">
                        <span class="metric-label">Model</span>
                        <span class="metric-value model-name">${formatModel(metrics.model_used)}</span>
                    </div>
                    
                    <div class="metric-item highlight">
                        <span class="metric-label">Estimated Cost</span>
                        <span class="metric-value cost">$${(metrics.estimated_cost_usd || 0).toFixed(6)}</span>
                    </div>
                </div>
                
                <div class="token-usage">
                    <h6>Token Usage</h6>
                    <div class="token-bar">
                        <div class="token-segment prompt" 
                             style="width: ${calcPercent(metrics.prompt_tokens, metrics.total_tokens)}%"
                             title="Prompt: ${metrics.prompt_tokens} tokens">
                        </div>
                        <div class="token-segment completion" 
                             style="width: ${calcPercent(metrics.completion_tokens, metrics.total_tokens)}%"
                             title="Completion: ${metrics.completion_tokens} tokens">
                        </div>
                    </div>
                    <div class="token-legend">
                        <span class="legend-item prompt">
                            <i class="fas fa-square"></i> Prompt: ${metrics.prompt_tokens?.toLocaleString() || 0}
                        </span>
                        <span class="legend-item completion">
                            <i class="fas fa-square"></i> Completion: ${metrics.completion_tokens?.toLocaleString() || 0}
                        </span>
                        <span class="legend-item total">
                            <strong>Total: ${metrics.total_tokens?.toLocaleString() || 0}</strong>
                        </span>
                    </div>
                </div>
            </div>
        `;
    }
}

class ReportDetailManager {
    constructor() {
        this.reportData = null;
    }
    
    /**
     * Initialize the manager
     */
    init() {
        this.setupImageModal();
        this.loadReportFromUrl();
    }
    
    /**
     * Load report data from URL parameter or session storage
     */
    async loadReportFromUrl() {
        const urlParams = new URLSearchParams(window.location.search);
        const reportId = urlParams.get('report_id');
        
        if (reportId) {
            // Check session storage first
            const cached = sessionStorage.getItem('viewReportData');
            if (cached) {
                try {
                    const data = JSON.parse(cached);
                    if (data.id === parseInt(reportId)) {
                        this.reportData = data;
                        this.renderAnalysisModeInfo(data);
                        sessionStorage.removeItem('viewReportData');
                        return;
                    }
                } catch (e) {
                    console.warn('Failed to parse cached report data');
                }
            }
            
            // Fetch from API
            await this.loadReportFromApi(reportId);
        }
    }
    
    /**
     * Load report from API
     * @param {number|string} reportId
     */
    async loadReportFromApi(reportId) {
        try {
            const response = await fetch(CONFIG.api.endpoints.reportDetail(reportId), {
                method: 'GET',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': this.getCsrfToken()
                },
                credentials: 'same-origin'
            });
            
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }
            
            const data = await response.json();
            this.reportData = data;
            this.renderAnalysisModeInfo(data);
            
        } catch (error) {
            console.error('Failed to load report:', error);
        }
    }
    
    /**
     * Render analysis mode badge and feature context
     * @param {Object} data - Report data from API
     */
    renderAnalysisModeInfo(data) {
        // Update analysis mode badge
        const badge = document.getElementById('analysisModesBadge');
        if (badge) {
            badge.className = `badge bg-${data.analysis_mode} fs-6`;
            badge.innerHTML = `
                <i class="fas ${this.getModeIcon(data.analysis_mode)}"></i>
                ${data.analysis_mode_display || data.analysis_mode}
            `;
        }
        
        // Render feature context if present
        if (data.feature_context) {
            this.renderFeatureContext(data.feature_context);
        }
        
        // Render cost metrics (for all analysis modes)
        this.renderCostMetrics(data);
    }
    
    /**
     * Render cost metrics for report and test levels
     * @param {Object} data - Report data from API
     */
    renderCostMetrics(data) {
        // Report-level cost metrics (always shown if available)
        if (data.cost_metrics) {
            const reportCostDisplay = new CostMetricsDisplay('reportCostMetrics');
            reportCostDisplay.render(data.cost_metrics);
        }
        
        // Test-level cost metrics (in expandable sections)
        if (data.test_analyses) {
            data.test_analyses.forEach((test, index) => {
                if (test.cost_metrics) {
                    const testCostDisplay = new CostMetricsDisplay(`testCostMetrics-${index}`);
                    testCostDisplay.render(test.cost_metrics);
                }
            });
        }
    }
    
    /**
     * Get icon class for analysis mode
     * @param {string} mode
     * @returns {string}
     */
    getModeIcon(mode) {
        const icons = {
            standard: 'fa-check-circle',
            regression: 'fa-exclamation-triangle',
            feature_change: 'fa-pencil-alt',
            debug: 'fa-bug'
        };
        return icons[mode] || 'fa-circle';
    }
    
    /**
     * Render feature context section
     * @param {Object} featureContext
     */
    renderFeatureContext(featureContext) {
        const container = document.querySelector('.feature-context-section');
        if (!container) {
            // Create the section if it doesn't exist in the template
            this.createFeatureContextSection(featureContext);
            return;
        }
        
        // Update change description
        const descPre = container.querySelector('pre');
        if (descPre) {
            descPre.textContent = featureContext.change_description || '';
        }
        
        // Render reference images
        const gallery = document.getElementById('referenceImagesGallery');
        if (gallery && featureContext.reference_image_urls?.length > 0) {
            gallery.innerHTML = featureContext.reference_image_urls.map((url, index) => `
                <div class="reference-image-card" data-index="${index}">
                    <img src="${url}" alt="Reference Image ${index + 1}"
                         class="reference-image-thumbnail"
                         data-bs-toggle="modal" data-bs-target="#imageModal"
                         data-image-url="${url}">
                    <div class="reference-image-label">Reference ${index + 1}</div>
                </div>
            `).join('');
            
            // Re-setup modal handlers
            this.setupImageModal();
        }
    }
    
    /**
     * Create feature context section dynamically
     * @param {Object} featureContext
     */
    createFeatureContextSection(featureContext) {
        const cardBody = document.querySelector('.card-body');
        if (!cardBody) return;
        
        const section = document.createElement('div');
        section.className = 'feature-context-section';
        section.innerHTML = `
            <hr>
            <h6 class="text-muted mb-3">
                <i class="fas fa-pencil-alt"></i> Feature Change Context
            </h6>
            
            <div class="mb-3">
                <strong>Expected Changes:</strong>
                <div class="card bg-light mt-2">
                    <div class="card-body py-2">
                        <pre class="mb-0" style="white-space: pre-wrap;">${this.escapeHtml(featureContext.change_description || '')}</pre>
                    </div>
                </div>
            </div>
            
            ${featureContext.reference_image_urls?.length > 0 ? `
            <div class="mb-3">
                <strong>Reference Images:</strong>
                <div class="reference-images-gallery mt-2" id="referenceImagesGallery">
                    ${featureContext.reference_image_urls.map((url, index) => `
                        <div class="reference-image-card" data-index="${index}">
                            <img src="${url}" alt="Reference Image ${index + 1}"
                                 class="reference-image-thumbnail"
                                 data-bs-toggle="modal" data-bs-target="#imageModal"
                                 data-image-url="${url}">
                            <div class="reference-image-label">Reference ${index + 1}</div>
                        </div>
                    `).join('')}
                </div>
            </div>
            ` : ''}
        `;
        
        cardBody.appendChild(section);
        this.setupImageModal();
    }
    
    /**
     * Setup image modal click handlers
     */
    setupImageModal() {
        const modal = document.getElementById('imageModal');
        const modalImage = document.getElementById('modalImage');
        
        if (!modal || !modalImage) return;
        
        // Add click handlers to thumbnails
        document.querySelectorAll('.reference-image-thumbnail').forEach(img => {
            img.addEventListener('click', (e) => {
                const imageUrl = e.target.getAttribute('data-image-url');
                if (imageUrl) {
                    modalImage.src = imageUrl;
                }
            });
        });
    }
    
    /**
     * Escape HTML to prevent XSS
     * @param {string} str
     * @returns {string}
     */
    escapeHtml(str) {
        const div = document.createElement('div');
        div.textContent = str;
        return div.innerHTML;
    }
    
    /**
     * Get CSRF token from cookie
     * @returns {string}
     */
    getCsrfToken() {
        const name = 'csrftoken';
        const cookies = document.cookie.split(';');
        for (let cookie of cookies) {
            const [key, value] = cookie.trim().split('=');
            if (key === name) return value;
        }
        return '';
    }
}

// Initialize on page load
document.addEventListener('DOMContentLoaded', () => {
    const manager = new ReportDetailManager();
    manager.init();
});

export { ReportDetailManager };
