/**
 * ABA Review Main Page
 * Handles build list and report generation
 */

import { fetchBuilds, generateReport } from './services/review-api.js';
import { showAlert, showLoading } from './components/alert-manager.js';

class ABAReview {
    constructor() {
        this.init();
    }

    init() {
        this.bindEvents();
        this.loadBuildList();
    }

    bindEvents() {
        // Generate report button
        const generateBtn = document.getElementById('generate-report-btn');
        if (generateBtn) {
            generateBtn.addEventListener('click', () => this.handleGenerateReport());
        }

        // Build number input - generate on Enter key
        const buildInput = document.getElementById('build-number-input');
        if (buildInput) {
            buildInput.addEventListener('keypress', (e) => {
                if (e.key === 'Enter') {
                    this.handleGenerateReport();
                }
            });
        }

        // Build list item clicks
        const buildsList = document.getElementById('builds-list');
        if (buildsList) {
            buildsList.addEventListener('click', (e) => this.handleBuildClick(e));
        }
    }

    async loadBuildList() {
        try {
            const data = await fetchBuilds();
            
            if (data.success) {
                this.renderBuildList(data.builds);
            } else {
                showAlert('Error loading builds: ' + data.error, 'error');
            }
        } catch (error) {
            console.error('Error loading builds:', error);
            showAlert('Failed to load builds', 'error');
        }
    }

    renderBuildList(builds) {
        const buildsList = document.getElementById('builds-list');
        if (!buildsList) return;

        if (builds.length === 0) {
            buildsList.innerHTML = `
                <div class="empty-state">
                    <i class="fas fa-database"></i>
                    <h3>No Builds Available</h3>
                    <p>No builds found in the database.</p>
                </div>
            `;
            return;
        }

        buildsList.innerHTML = builds.map(build => `
            <div class="build-item" data-build="${build}">
                <a href="/aba/review/${build}/" class="build-number">${build}</a>
                <span class="build-date">Click to view report</span>
            </div>
        `).join('');
    }

    handleBuildClick(event) {
        const buildItem = event.target.closest('.build-item');
        if (!buildItem) return;
        
        // Remove active class from all items
        document.querySelectorAll('.build-item').forEach(item => {
            item.classList.remove('active');
        });
        
        // Add active class to clicked item
        buildItem.classList.add('active');
        
        // Fill build number input (if not clicking the link)
        if (!event.target.closest('a')) {
            const buildNumber = buildItem.dataset.build;
            const buildInput = document.getElementById('build-number-input');
            if (buildInput) {
                buildInput.value = buildNumber;
            }
        }
    }

    async handleGenerateReport() {
        const buildInput = document.getElementById('build-number-input');
        const generateBtn = document.getElementById('generate-report-btn');
        
        if (!buildInput || !generateBtn) return;

        const buildNumber = buildInput.value.trim();
        if (!buildNumber) {
            showAlert('Please enter a build number', 'error');
            buildInput.focus();
            return;
        }

        // Disable button and show loading state
        generateBtn.disabled = true;
        generateBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Generating...';
        showLoading(true);
        
        try {
            const data = await generateReport(buildNumber);
            
            if (data.success) {
                showAlert(
                    `Review generated successfully for build ${buildNumber}! ` +
                    `Accuracy: ${data.summary.accuracy}% ` +
                    `(${data.summary.total_reviewed} tests reviewed)`,
                    'success'
                );
                
                // Redirect to detail page after a short delay
                setTimeout(() => {
                    window.location.href = `/aba/review/${buildNumber}/`;
                }, 2000);
            } else {
                showAlert('Error: ' + data.error, 'error');
            }
        } catch (error) {
            console.error('Error generating report:', error);
            showAlert('Failed to generate report. Please try again.', 'error');
        } finally {
            // Reset button state
            generateBtn.disabled = false;
            generateBtn.innerHTML = '<i class="fas fa-play"></i> Generate';
            showLoading(false);
        }
    }
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', function() {
    if (document.querySelector('.aba-review-container')) {
        new ABAReview();
    }
});

