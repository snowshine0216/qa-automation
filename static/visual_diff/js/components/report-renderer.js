/**
 * Report Renderer Component
 * Handles rendering of visual diff analysis reports
 * Populates the report section with analysis results
 */

import { escapeHtml } from '../utils/helpers.js';

export class ReportRenderer {
    constructor() {
        // Cache DOM elements
        this.reportSection = document.getElementById('reportSection');
        this.totalTests = document.getElementById('totalTests');
        this.failedTests = document.getElementById('failedTests');
        this.passedTests = document.getElementById('passedTests');
        this.totalDifferences = document.getElementById('totalDifferences');
        this.failedCount = document.getElementById('failedCount');
        this.passedCount = document.getElementById('passedCount');
        this.needsReviewCount = document.getElementById('needsReviewCount');
        this.allTestsTableBody = document.getElementById('allTestsTableBody');
        this.failedTestsContainer = document.getElementById('failedTestsContainer');
        this.passedTestsContainer = document.getElementById('passedTestsContainer');
        this.needsReviewTestsContainer = document.getElementById('needsReviewTestsContainer');
        this.testGroupFilter = document.getElementById('testGroupFilter');
        
        // Store report data for filtering
        this.reportData = null;
        
        // Store all test cases for lookup
        this.testCasesMap = new Map();
        
        // Callback for view details click
        this.onViewDetails = null;
    }
    
    /**
     * Set callback for view details button click
     * @param {Function} callback - Function to call with (testCase, groupName)
     */
    setViewDetailsCallback(callback) {
        this.onViewDetails = callback;
    }

    /**
     * Render the full report
     * @param {Object} report - Report data from API
     */
    render(report) {
        if (!report) {
            console.error('No report data provided');
            return;
        }

        console.log('Rendering report:', report);
        this.reportData = report;
        
        // Build test cases map for quick lookup
        this.buildTestCasesMap(report);

        // Show the report section
        if (this.reportSection) {
            this.reportSection.style.display = 'block';
        }

        // Clear existing content before rendering to prevent stale data
        this.clearAllSections();

        // Update statistics
        this.updateStatistics(report);

        // Populate filter dropdown
        this.populateFilter(report);

        // Render all tests table
        this.renderAllTestsTable(report);

        // Render test groups by status
        this.renderTestGroups(report);

        // Setup filter event listener
        this.setupFilterListener();
        
        // Setup view details button handlers
        this.setupViewDetailsHandlers();
    }
    
    /**
     * Clear all report sections
     */
    clearAllSections() {
        // Clear all tests table
        if (this.allTestsTableBody) {
            this.allTestsTableBody.innerHTML = '';
        }
        
        // Clear test group containers
        if (this.failedTestsContainer) {
            this.failedTestsContainer.innerHTML = '';
        }
        if (this.passedTestsContainer) {
            this.passedTestsContainer.innerHTML = '';
        }
        if (this.needsReviewTestsContainer) {
            this.needsReviewTestsContainer.innerHTML = '';
        }
    }
    
    /**
     * Build a map of test cases for quick lookup
     * @param {Object} report - Report data
     */
    buildTestCasesMap(report) {
        this.testCasesMap.clear();
        
        const processGroups = (groups) => {
            (groups || []).forEach(group => {
                (group.test_cases || []).forEach(tc => {
                    // Use scenario+test_id as key for uniqueness (test_id alone is not unique)
                    const scenario = tc.scenario || tc.test_name || tc.test_id;
                    const key = `${group.job_name}:${scenario}:${tc.test_id}`;
                    this.testCasesMap.set(key, {
                        testCase: tc,
                        groupName: group.job_name,
                        groupUrl: group.test_url
                    });
                });
            });
        };

        processGroups(report.likely_failed_groups);
        processGroups(report.likely_passed_groups);
        processGroups(report.needs_human_review_groups);
    }
    
    /**
     * Setup click handlers for view details buttons
     */
    setupViewDetailsHandlers() {
        // Use event delegation for better performance
        document.addEventListener('click', (e) => {
            const btn = e.target.closest('.view-details-btn');
            if (btn) {
                e.preventDefault();
                const testId = btn.dataset.testId;
                const groupName = btn.dataset.group;
                const scenario = btn.dataset.scenario;
                this.handleViewDetails(testId, groupName, scenario);
            }
        });
    }
    
    /**
     * Handle view details button click
     * @param {string} testId - Test ID
     * @param {string} groupName - Group name  
     * @param {string} scenario - Test scenario (optional, for uniqueness)
     */
    handleViewDetails(testId, groupName, scenario) {
        // Try with scenario first for exact match
        if (scenario) {
            const keyWithScenario = `${groupName}:${scenario}:${testId}`;
            const data = this.testCasesMap.get(keyWithScenario);
            if (data && this.onViewDetails) {
                console.log('Found test case with scenario:', keyWithScenario);
                this.onViewDetails(data.testCase, data.groupName);
                return;
            }
        }
        
        // Fallback: search for any test with matching group+testId
        for (const [key, data] of this.testCasesMap.entries()) {
            if (key.startsWith(`${groupName}:`) && key.endsWith(`:${testId}`)) {
                console.log('Found test case by fallback search:', key);
                if (this.onViewDetails) {
                    this.onViewDetails(data.testCase, data.groupName);
                    return;
                }
            }
        }
        
        console.warn('Test case not found:', { testId, groupName, scenario });
    }

    /**
     * Update statistics cards
     * @param {Object} report - Report data
     */
    updateStatistics(report) {
        if (this.totalTests) {
            this.totalTests.textContent = report.total_tests || 0;
        }
        if (this.failedTests) {
            this.failedTests.textContent = report.failed_tests || 0;
        }
        if (this.passedTests) {
            this.passedTests.textContent = report.passed_tests || 0;
        }
        if (this.totalDifferences) {
            this.totalDifferences.textContent = report.total_differences || 0;
        }
        
        // Update badges - count individual test cases, not groups
        const failedTestCount = this.countTestCases(report.likely_failed_groups);
        const passedTestCount = this.countTestCases(report.likely_passed_groups);
        const reviewTestCount = this.countTestCases(report.needs_human_review_groups);
        
        if (this.failedCount) {
            this.failedCount.textContent = failedTestCount;
        }
        if (this.passedCount) {
            this.passedCount.textContent = passedTestCount;
        }
        if (this.needsReviewCount) {
            this.needsReviewCount.textContent = reviewTestCount;
        }
    }

    /**
     * Count total test cases in groups
     * @param {Array} groups - Array of test groups
     * @returns {number} Total test case count
     */
    countTestCases(groups) {
        if (!groups || !Array.isArray(groups)) return 0;
        return groups.reduce((total, group) => {
            return total + (group.test_cases?.length || 0);
        }, 0);
    }

    /**
     * Populate the test group filter dropdown
     * @param {Object} report - Report data
     */
    populateFilter(report) {
        if (!this.testGroupFilter) return;

        // Clear existing options except "All"
        this.testGroupFilter.innerHTML = '<option value="all" selected>All Test Groups</option>';

        // Collect unique group names
        const groupNames = new Set();
        
        const allGroups = [
            ...(report.likely_failed_groups || []),
            ...(report.likely_passed_groups || []),
            ...(report.needs_human_review_groups || [])
        ];

        allGroups.forEach(group => {
            if (group.job_name) {
                groupNames.add(group.job_name);
            }
        });

        // Add options
        groupNames.forEach(name => {
            const option = document.createElement('option');
            option.value = name;
            option.textContent = name;
            this.testGroupFilter.appendChild(option);
        });
    }

    /**
     * Render all tests table
     * @param {Object} report - Report data
     */
    renderAllTestsTable(report) {
        if (!this.allTestsTableBody) return;

        const allTestCases = this.getAllTestCases(report);
        
        if (allTestCases.length === 0) {
            this.allTestsTableBody.innerHTML = `
                <tr>
                    <td colspan="8" class="text-center text-muted py-4">No test results available</td>
                </tr>
            `;
            return;
        }

        let html = '';
        allTestCases.forEach((testCase, index) => {
            const statusClass = this.getStatusClass(testCase.status);
            const statusText = this.getStatusText(testCase.status);
            const categories = (testCase.categories || []).map(c => 
                `<span class="badge bg-secondary me-1">${escapeHtml(c)}</span>`
            ).join('');

            html += `
                <tr data-group="${escapeHtml(testCase.groupName || '')}">
                    <td>${index + 1}</td>
                    <td><a href="${escapeHtml(testCase.test_url || '#')}" target="_blank" class="text-primary">${escapeHtml(testCase.test_id || 'N/A')}</a></td>
                    <td>${escapeHtml(testCase.test_name || 'Unknown')}</td>
                    <td><span class="badge bg-primary">${escapeHtml(testCase.groupName || 'Unknown')}</span></td>
                    <td><span class="badge bg-${statusClass}">${statusText}</span></td>
                    <td><span class="badge bg-info">${(testCase.differences || []).length}</span></td>
                    <td>${categories || '-'}</td>
                    <td>
                        <div class="btn-group btn-group-sm" role="group">
                            <button class="btn btn-outline-primary view-details-btn" 
                                    data-test-id="${escapeHtml(testCase.test_id || '')}"
                                    data-group="${escapeHtml(testCase.groupName || '')}"
                                    data-scenario="${escapeHtml(testCase.scenario || testCase.test_name || '')}"
                                    title="View Details">
                                <i class="fas fa-eye"></i> Details
                            </button>
                            ${testCase.test_url ? `
                                <a href="${escapeHtml(testCase.test_url)}" 
                                   target="_blank" 
                                   class="btn btn-outline-secondary"
                                   title="Open in Jenkins">
                                    <i class="fas fa-external-link-alt"></i>
                                </a>
                            ` : ''}
                        </div>
                    </td>
                </tr>
            `;
        });

        this.allTestsTableBody.innerHTML = html;
    }

    /**
     * Render test groups (failed, passed, needs review)
     * @param {Object} report - Report data
     */
    renderTestGroups(report) {
        // Render failed tests
        this.renderTestGroupSection(
            this.failedTestsContainer,
            report.likely_failed_groups || [],
            'failed'
        );

        // Render passed tests
        this.renderTestGroupSection(
            this.passedTestsContainer,
            report.likely_passed_groups || [],
            'passed'
        );

        // Render needs review tests
        this.renderTestGroupSection(
            this.needsReviewTestsContainer,
            report.needs_human_review_groups || [],
            'review'
        );
    }

    /**
     * Render a single test group section
     * @param {HTMLElement} container - Container element
     * @param {Array} groups - Array of test groups
     * @param {string} type - Group type (failed, passed, review)
     */
    renderTestGroupSection(container, groups, type) {
        if (!container) return;

        if (!groups || groups.length === 0) {
            container.innerHTML = `<p class="text-muted text-center py-4">No ${type} tests to display</p>`;
            return;
        }

        let html = '';
        // Flatten groups into individual test cases
        groups.forEach(group => {
            const testCases = group.test_cases || [];
            testCases.forEach(testCase => {
                html += this.renderIndividualTestCard(testCase, group, type);
            });
        });

        container.innerHTML = html;
    }

    /**
     * Render an individual test card (not grouped)
     * @param {Object} testCase - Test case data
     * @param {Object} group - Parent group data (for job context)
     * @param {string} type - Group type
     * @returns {string} HTML string
     */
    renderIndividualTestCard(testCase, group, type) {
        const categories = (testCase.categories || []).map(c => 
            `<span class="badge bg-secondary me-1">${escapeHtml(c)}</span>`
        ).join('');

        const statusClass = testCase.likely_passed ? 'success' : 'danger';
        const statusText = testCase.likely_passed ? 'Likely Passed' : 'Likely Failed';
        
        // Generate unique ID for collapse
        const collapseId = `analysis-${group.job_name}-${testCase.test_id}`.replace(/[^a-zA-Z0-9]/g, '-');

        // Image comparison section - Render ALL images
        let imagesHtml = '';
        const images = testCase.images || [];
        
        if (images.length > 0) {
            // Multiple images from image_results
            imagesHtml = images.map((img, idx) => `
                <div class="mt-3">
                    <h6 class="text-muted"><i class="fas fa-image"></i> Screenshot ${idx + 1}: ${escapeHtml(img.screenshot_name || `${idx}.png`)}</h6>
                    <div class="row image-comparison-row">
                        <div class="col-md-4 image-comparison-col">
                            <div class="text-center">
                                <div class="image-label text-danger mb-2"><strong>Diff Image</strong></div>
                                ${img.mismatch_image_url 
                                    ? `<img src="${escapeHtml(img.mismatch_image_url)}" 
                                            class="img-fluid image-thumbnail" 
                                            data-full-url="${escapeHtml(img.mismatch_image_url)}"
                                            alt="Diff Image" 
                                            style="max-height: 400px; cursor: pointer; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);"
                                            loading="lazy">`
                                    : '<p class="text-muted mb-0">No image</p>'
                                }
                            </div>
                        </div>
                        <div class="col-md-4 image-comparison-col">
                            <div class="text-center">
                                <div class="image-label text-info mb-2"><strong>Actual Image</strong></div>
                                ${img.current_image_url 
                                    ? `<img src="${escapeHtml(img.current_image_url)}" 
                                            class="img-fluid image-thumbnail" 
                                            data-full-url="${escapeHtml(img.current_image_url)}"
                                            alt="Actual Image" 
                                            style="max-height: 400px; cursor: pointer; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);"
                                            loading="lazy">`
                                    : '<p class="text-muted mb-0">No image</p>'
                                }
                            </div>
                        </div>
                        <div class="col-md-4 image-comparison-col">
                            <div class="text-center">
                                <div class="image-label text-success mb-2"><strong>Baseline Image</strong></div>
                                ${img.baseline_image_url 
                                    ? `<img src="${escapeHtml(img.baseline_image_url)}" 
                                            class="img-fluid image-thumbnail" 
                                            data-full-url="${escapeHtml(img.baseline_image_url)}"
                                            alt="Baseline Image" 
                                            style="max-height: 400px; cursor: pointer; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);"
                                            loading="lazy">`
                                    : '<p class="text-muted mb-0">No image</p>'
                                }
                            </div>
                        </div>
                    </div>
                </div>
            `).join('');
        } else if (testCase.expected_image_url || testCase.actual_image_url || testCase.diff_image_url) {
            // Fallback to old format with single image URLs
            imagesHtml = `
                <div class="row mt-3 image-comparison-row">
                    <div class="col-md-4 image-comparison-col">
                        <div class="text-center">
                            <div class="image-label text-danger mb-2"><strong>Diff Image</strong></div>
                            ${testCase.diff_image_url 
                                ? `<img src="${escapeHtml(testCase.diff_image_url)}" 
                                        class="img-fluid image-thumbnail" 
                                        data-full-url="${escapeHtml(testCase.diff_image_url)}"
                                        alt="Diff Image" 
                                        style="max-height: 400px; cursor: pointer; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);"
                                        loading="lazy">`
                                : '<p class="text-muted mb-0">No image</p>'
                            }
                        </div>
                    </div>
                    <div class="col-md-4 image-comparison-col">
                        <div class="text-center">
                            <div class="image-label text-info mb-2"><strong>Actual Image</strong></div>
                            ${testCase.actual_image_url 
                                ? `<img src="${escapeHtml(testCase.actual_image_url)}" 
                                        class="img-fluid image-thumbnail" 
                                        data-full-url="${escapeHtml(testCase.actual_image_url)}"
                                        alt="Actual Image" 
                                        style="max-height: 400px; cursor: pointer; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);"
                                        loading="lazy">`
                                : '<p class="text-muted mb-0">No image</p>'
                            }
                        </div>
                    </div>
                    <div class="col-md-4 image-comparison-col">
                        <div class="text-center">
                            <div class="image-label text-success mb-2"><strong>Baseline Image</strong></div>
                            ${testCase.expected_image_url 
                                ? `<img src="${escapeHtml(testCase.expected_image_url)}" 
                                        class="img-fluid image-thumbnail" 
                                        data-full-url="${escapeHtml(testCase.expected_image_url)}"
                                        alt="Baseline Image" 
                                        style="max-height: 400px; cursor: pointer; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);"
                                        loading="lazy">`
                                : '<p class="text-muted mb-0">No image</p>'
                            }
                        </div>
                    </div>
                </div>
            `;
        }

        // Render differences as a table
        const differences = this.renderDifferencesTable(testCase.differences);

        return `
            <div class="card mb-3" data-group="${escapeHtml(group.job_name || '')}">
                <div class="card-header">
                    <div class="d-flex justify-content-between align-items-center">
                        <div>
                            <strong>${escapeHtml(testCase.test_name || 'Unknown Test')}</strong>
                            <small class="text-muted ms-2">ID: ${escapeHtml(testCase.test_id || 'N/A')}</small>
                        </div>
                        <div>
                            <span class="badge bg-${statusClass} me-1">${statusText}</span>
                            ${testCase.needs_human_review ? '<span class="badge bg-warning">Needs Review</span>' : ''}
                        </div>
                    </div>
                    <div class="mt-2">
                        <span class="badge bg-primary me-2">${escapeHtml(group.job_name || 'Unknown Job')}</span>
                        <small class="text-muted">Build #${escapeHtml(group.build_number || 'N/A')}</small>
                        ${group.test_url ? `
                            <a href="${escapeHtml(group.test_url)}" target="_blank" class="ms-2 small">
                                <i class="fas fa-external-link-alt"></i> Jenkins
                            </a>
                        ` : ''}
                    </div>
                </div>
                <div class="card-body">
                    <div class="mb-2">${categories}</div>
                    
                    ${imagesHtml}
                    
                    ${differences ? `
                        <div class="mt-3">
                            <strong class="text-muted"><i class="fas fa-exclamation-triangle"></i> Differences Found:</strong>
                            ${differences}
                        </div>
                    ` : ''}
                    
                    ${testCase.analysis ? `
                        <div class="mt-3">
                            <div class="d-flex justify-content-between align-items-center">
                                <strong class="text-muted"><i class="fas fa-robot"></i> AI Analysis:</strong>
                                <button class="btn btn-sm btn-outline-secondary" type="button" 
                                        data-bs-toggle="collapse" data-bs-target="#${collapseId}" 
                                        aria-expanded="false" aria-controls="${collapseId}">
                                    <i class="fas fa-chevron-down"></i> Show
                                </button>
                            </div>
                            <div class="collapse mt-2" id="${collapseId}">
                                <div class="analysis-text bg-light p-3 rounded" style="max-height: 300px; overflow-y: auto;">
                                    <pre class="mb-0" style="white-space: pre-wrap; font-family: inherit; font-size: 0.85em;">${escapeHtml(testCase.analysis)}</pre>
                                </div>
                            </div>
                        </div>
                    ` : ''}
                </div>
            </div>
        `;
    }

    /**
     * Render a single test group
     * @param {Object} group - Test group data
     * @param {string} type - Group type
     * @returns {string} HTML string
     */
    renderTestGroup(group, type) {
        const testCases = group.test_cases || [];
        const categories = (group.categories || []).map(c => 
            `<span class="badge bg-secondary me-1">${escapeHtml(c)}</span>`
        ).join('');

        let testCasesHtml = '';
        testCases.forEach(tc => {
            testCasesHtml += this.renderTestCase(tc, group.job_name);
        });

        return `
            <div class="test-group-card mb-3" data-group="${escapeHtml(group.job_name || '')}">
                <div class="card">
                    <div class="card-header">
                        <div class="d-flex justify-content-between align-items-center">
                            <div>
                                <strong>${escapeHtml(group.job_name || 'Unknown Job')}</strong>
                                <small class="text-muted ms-2">Build #${escapeHtml(group.build_number || 'N/A')}</small>
                            </div>
                            <div>
                                <span class="badge bg-info me-2">${group.differences || 0} differences</span>
                                ${categories}
                            </div>
                        </div>
                        <div class="mt-2">
                            <a href="${escapeHtml(group.test_url || '#')}" target="_blank" class="text-muted small">
                                <i class="fas fa-external-link-alt"></i> ${escapeHtml(group.test_url || '')}
                            </a>
                        </div>
                    </div>
                    <div class="card-body">
                        ${testCasesHtml || '<p class="text-muted">No test cases</p>'}
                    </div>
                </div>
            </div>
        `;
    }

    /**
     * Render a single test case
     * @param {Object} testCase - Test case data
     * @param {string} groupName - Parent group name
     * @returns {string} HTML string
     */
    renderTestCase(testCase, groupName) {
        // Render differences as a table
        const differences = this.renderDifferencesTable(testCase.differences);

        const categories = (testCase.categories || []).map(c => 
            `<span class="badge bg-secondary me-1">${escapeHtml(c)}</span>`
        ).join('');
        
        const statusClass = testCase.likely_passed ? 'success' : 'danger';
        const statusText = testCase.likely_passed ? 'Likely Passed' : 'Likely Failed';
        
        // Generate unique ID for collapse
        const collapseId = `analysis-${groupName}-${testCase.test_id}`.replace(/[^a-zA-Z0-9]/g, '-');

        // Image comparison section - Render ALL images
        let imagesHtml = '';
        const images = testCase.images || [];
        
        if (images.length > 0) {
            // Multiple images from image_results
            imagesHtml = images.map((img, idx) => `
                <div class="mt-3">
                    <h6 class="text-muted"><i class="fas fa-image"></i> Screenshot ${idx + 1}: ${escapeHtml(img.screenshot_name || `${idx}.png`)}</h6>
                    <div class="row image-comparison-row">
                        <div class="col-md-4 image-comparison-col">
                            <div class="text-center">
                                <div class="image-label text-danger mb-2"><strong>Diff Image</strong></div>
                                ${img.mismatch_image_url 
                                    ? `<img src="${escapeHtml(img.mismatch_image_url)}" 
                                            class="img-fluid image-thumbnail" 
                                            data-full-url="${escapeHtml(img.mismatch_image_url)}"
                                            alt="Diff Image" 
                                            style="max-height: 400px; cursor: pointer; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);"
                                            loading="lazy">`
                                    : '<p class="text-muted mb-0">No image</p>'
                                }
                            </div>
                        </div>
                        <div class="col-md-4 image-comparison-col">
                            <div class="text-center">
                                <div class="image-label text-info mb-2"><strong>Actual Image</strong></div>
                                ${img.current_image_url 
                                    ? `<img src="${escapeHtml(img.current_image_url)}" 
                                            class="img-fluid image-thumbnail" 
                                            data-full-url="${escapeHtml(img.current_image_url)}"
                                            alt="Actual Image" 
                                            style="max-height: 400px; cursor: pointer; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);"
                                            loading="lazy">`
                                    : '<p class="text-muted mb-0">No image</p>'
                                }
                            </div>
                        </div>
                        <div class="col-md-4 image-comparison-col">
                            <div class="text-center">
                                <div class="image-label text-success mb-2"><strong>Baseline Image</strong></div>
                                ${img.baseline_image_url 
                                    ? `<img src="${escapeHtml(img.baseline_image_url)}" 
                                            class="img-fluid image-thumbnail" 
                                            data-full-url="${escapeHtml(img.baseline_image_url)}"
                                            alt="Baseline Image" 
                                            style="max-height: 400px; cursor: pointer; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);"
                                            loading="lazy">`
                                    : '<p class="text-muted mb-0">No image</p>'
                                }
                            </div>
                        </div>
                    </div>
                </div>
            `).join('');
        } else if (testCase.expected_image_url || testCase.actual_image_url || testCase.diff_image_url) {
            // Fallback to old format with single image URLs
            imagesHtml = `
                <div class="row mt-3 image-comparison-row">
                    <div class="col-md-4 image-comparison-col">
                        <div class="text-center">
                            <div class="image-label text-danger mb-2"><strong>Diff Image</strong></div>
                            ${testCase.diff_image_url 
                                ? `<img src="${escapeHtml(testCase.diff_image_url)}" 
                                        class="img-fluid image-thumbnail" 
                                        data-full-url="${escapeHtml(testCase.diff_image_url)}"
                                        alt="Diff Image" 
                                        style="max-height: 400px; cursor: pointer; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);"
                                        loading="lazy">`
                                : '<p class="text-muted mb-0">No image</p>'
                            }
                        </div>
                    </div>
                    <div class="col-md-4 image-comparison-col">
                        <div class="text-center">
                            <div class="image-label text-info mb-2"><strong>Actual Image</strong></div>
                            ${testCase.actual_image_url 
                                ? `<img src="${escapeHtml(testCase.actual_image_url)}" 
                                        class="img-fluid image-thumbnail" 
                                        data-full-url="${escapeHtml(testCase.actual_image_url)}"
                                        alt="Actual Image" 
                                        style="max-height: 400px; cursor: pointer; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);"
                                        loading="lazy">`
                                : '<p class="text-muted mb-0">No image</p>'
                            }
                        </div>
                    </div>
                    <div class="col-md-4 image-comparison-col">
                        <div class="text-center">
                            <div class="image-label text-success mb-2"><strong>Baseline Image</strong></div>
                            ${testCase.expected_image_url 
                                ? `<img src="${escapeHtml(testCase.expected_image_url)}" 
                                        class="img-fluid image-thumbnail" 
                                        data-full-url="${escapeHtml(testCase.expected_image_url)}"
                                        alt="Baseline Image" 
                                        style="max-height: 400px; cursor: pointer; border-radius: 8px; box-shadow: 0 2px 8px rgba(0,0,0,0.1);"
                                        loading="lazy">`
                                : '<p class="text-muted mb-0">No image</p>'
                            }
                        </div>
                    </div>
                </div>
            `;
        }

        return `
            <div class="test-case-item border rounded p-3 mb-3 bg-white">
                <div class="d-flex justify-content-between align-items-start mb-2">
                    <div>
                        <h6 class="mb-1">${escapeHtml(testCase.test_name || 'Unknown Test')}</h6>
                        <small class="text-muted">Test ID: ${escapeHtml(testCase.test_id || 'N/A')}</small>
                        ${testCase.test_url ? `
                            <a href="${escapeHtml(testCase.test_url)}" target="_blank" class="ms-2 small">
                                <i class="fas fa-external-link-alt"></i> Jenkins
                            </a>
                        ` : ''}
                    </div>
                    <div>
                        <span class="badge bg-${statusClass} me-1">${statusText}</span>
                        ${testCase.needs_human_review ? '<span class="badge bg-warning">Needs Review</span>' : ''}
                    </div>
                </div>
                
                <div class="mb-2">${categories}</div>
                
                ${imagesHtml}
                
                ${differences ? `
                    <div class="mt-3">
                        <strong class="text-muted"><i class="fas fa-exclamation-triangle"></i> Differences Found:</strong>
                        ${differences}
                    </div>
                ` : ''}
                
                ${testCase.analysis ? `
                    <div class="mt-3">
                        <div class="d-flex justify-content-between align-items-center">
                            <strong class="text-muted"><i class="fas fa-robot"></i> AI Analysis:</strong>
                            <button class="btn btn-sm btn-outline-secondary" type="button" 
                                    data-bs-toggle="collapse" data-bs-target="#${collapseId}" 
                                    aria-expanded="false" aria-controls="${collapseId}">
                                <i class="fas fa-chevron-down"></i> Show
                            </button>
                        </div>
                        <div class="collapse mt-2" id="${collapseId}">
                            <div class="analysis-text bg-light p-3 rounded" style="max-height: 300px; overflow-y: auto;">
                                <pre class="mb-0" style="white-space: pre-wrap; font-family: inherit; font-size: 0.85em;">${escapeHtml(testCase.analysis)}</pre>
                            </div>
                        </div>
                    </div>
                ` : ''}
            </div>
        `;
    }

    /**
     * Get all test cases from report
     * @param {Object} report - Report data
     * @returns {Array} All test cases with group info
     */
    getAllTestCases(report) {
        const allCases = [];

        const processGroups = (groups, status) => {
            (groups || []).forEach(group => {
                (group.test_cases || []).forEach(tc => {
                    allCases.push({
                        ...tc,
                        groupName: group.job_name,
                        status: status
                    });
                });
            });
        };

        processGroups(report.likely_failed_groups, 'failed');
        processGroups(report.likely_passed_groups, 'passed');
        processGroups(report.needs_human_review_groups, 'review');

        return allCases;
    }

    /**
     * Get status class for badge
     * @param {string} status - Test status
     * @returns {string} Bootstrap class
     */
    getStatusClass(status) {
        const classes = {
            'failed': 'danger',
            'passed': 'success',
            'review': 'warning'
        };
        return classes[status] || 'secondary';
    }

    /**
     * Get status text for display
     * @param {string} status - Test status
     * @returns {string} Display text
     */
    getStatusText(status) {
        const texts = {
            'failed': 'Likely Failed',
            'passed': 'Likely Passed',
            'review': 'Needs Review'
        };
        return texts[status] || 'Unknown';
    }

    /**
     * Render differences as a detailed table
     * @param {Array} differences - Array of difference objects or strings
     * @returns {string} HTML table or list
     */
    renderDifferencesTable(differences) {
        if (!differences || differences.length === 0) {
            return '<p class="text-muted">No differences detected</p>';
        }

        // Check if differences are objects (new format) or strings (old format)
        const firstDiff = differences[0];
        if (typeof firstDiff === 'string') {
            // Old format - render as list
            const items = differences.map((d, i) => 
                `<li>${i + 1}. ${escapeHtml(d)}</li>`
            ).join('');
            return `<ul class="mb-0 mt-1">${items}</ul>`;
        }

        // New format - render as table
        const tableRows = differences.map((diff, idx) => {
            const category = escapeHtml(diff.category || 'N/A');
            const summary = escapeHtml(diff.summary || 'No summary');
            const confidence = diff.confidence ? (diff.confidence * 100).toFixed(0) + '%' : 'N/A';
            const currentValue = escapeHtml(diff.current_value || '-');
            const baselineValue = escapeHtml(diff.baseline_value || '-');
            const location = escapeHtml(diff.location_description || diff.location_bounds || '-');
            const screenshot = escapeHtml(diff.screenshot_name || '-');

            // Color code by category
            let categoryBadge = 'secondary';
            if (category.includes('LAYOUT')) categoryBadge = 'info';
            else if (category.includes('COLOR')) categoryBadge = 'warning';
            else if (category.includes('RENDERING')) categoryBadge = 'danger';
            else if (category.includes('CHART')) categoryBadge = 'primary';

            return `
                <tr>
                    <td>${idx + 1}</td>
                    <td><span class="badge bg-${categoryBadge}">${category}</span></td>
                    <td>${summary}</td>
                    <td class="text-center">${confidence}</td>
                    <td><small>${currentValue}</small></td>
                    <td><small>${baselineValue}</small></td>
                    <td><small>${location}</small></td>
                    <td class="text-center"><small>${screenshot}</small></td>
                </tr>
            `;
        }).join('');

        return `
            <div class="table-responsive mt-2">
                <table class="table table-sm table-bordered table-hover">
                    <thead class="table-light">
                        <tr>
                            <th style="width: 40px;">#</th>
                            <th style="width: 120px;">Category</th>
                            <th>Summary</th>
                            <th style="width: 80px;">Confidence</th>
                            <th style="width: 150px;">Current Value</th>
                            <th style="width: 150px;">Baseline Value</th>
                            <th style="width: 180px;">Location</th>
                            <th style="width: 100px;">Screenshot</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${tableRows}
                    </tbody>
                </table>
            </div>
        `;
    }

    /**
     * Setup filter event listener
     */
    setupFilterListener() {
        if (!this.testGroupFilter) return;

        this.testGroupFilter.addEventListener('change', (e) => {
            this.filterByGroup(e.target.value);
        });
    }

    /**
     * Filter displayed results by group
     * @param {string} groupName - Group name to filter (or 'all')
     */
    filterByGroup(groupName) {
        // Filter table rows
        const tableRows = this.allTestsTableBody?.querySelectorAll('tr[data-group]');
        tableRows?.forEach(row => {
            if (groupName === 'all' || row.dataset.group === groupName) {
                row.style.display = '';
            } else {
                row.style.display = 'none';
            }
        });

        // Filter test group cards
        const groupCards = document.querySelectorAll('.test-group-card[data-group]');
        groupCards.forEach(card => {
            if (groupName === 'all' || card.dataset.group === groupName) {
                card.style.display = '';
            } else {
                card.style.display = 'none';
            }
        });
    }
}

export default ReportRenderer;

