/**
 * ABA User Analytics Dashboard
 * Handles dashboard visualizations and interactions
 */

// THIS SHOULD RUN IMMEDIATELY WHEN SCRIPT LOADS
console.log('▓▓▓ dashboard.js SCRIPT LOADED ▓▓▓');
console.log('Script execution time:', new Date().toISOString());

class ABAUserAnalyticsDashboard {
    constructor() {
        this.charts = {};
        this.apiBaseUrl = '/aba/user-analytics/api/';
    }

    /**
     * Initialize dashboard with data
     */
    initializeDashboard(data) {
        console.log('Dashboard initialization called with data:', data);
        
        if (data.pageViewsData && Array.isArray(data.pageViewsData)) {
            if (data.pageViewsData.length > 0) {
                this.createPageViewsChart(data.pageViewsData);
            } else {
                console.warn('Page views data is empty');
                this.showNoDataMessage('pageViewsChart', 'No page views data available');
            }
        } else {
            console.error('Page views data is invalid or missing');
        }
        
        if (data.interactionsData && Array.isArray(data.interactionsData)) {
            if (data.interactionsData.length > 0) {
                this.createInteractionsChart(data.interactionsData);
            } else {
                console.warn('Interactions data is empty');
                this.showNoDataMessage('interactionsChart', 'No interactions data available');
            }
        } else {
            console.error('Interactions data is invalid or missing');
        }
    }

    /**
     * Create page views time series chart
     */
    createPageViewsChart(data) {
        const ctx = document.getElementById('pageViewsChart');
        if (!ctx) {
            console.error('Canvas element #pageViewsChart not found');
            return;
        }
        if (typeof Chart === 'undefined') {
            console.error('Chart.js is not loaded');
            return;
        }

        const labels = data.map(item => {
            const date = new Date(item.timestamp);
            return date.toLocaleDateString() + ' ' + 
                date.toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'});
        });
        const values = data.map(item => item.value);

        console.log('Creating page views chart with', data.length, 'data points');

        this.charts.pageViews = new Chart(ctx, {
            type: 'line',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Page Views',
                    data: values,
                    borderColor: '#6c757d',
                    backgroundColor: 'rgba(108, 117, 125, 0.1)',
                    borderWidth: 1,
                    fill: true,
                    tension: 0.3
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: { precision: 0, font: { size: 10 } }
                    },
                    x: {
                        ticks: { maxTicksLimit: 6, font: { size: 10 } }
                    }
                },
                elements: {
                    point: { radius: 2, hoverRadius: 4 }
                }
            }
        });
    }

    /**
     * Create interactions time series chart
     */
    createInteractionsChart(data) {
        const ctx = document.getElementById('interactionsChart');
        if (!ctx) {
            console.error('Canvas element #interactionsChart not found');
            return;
        }
        if (typeof Chart === 'undefined') {
            console.error('Chart.js is not loaded');
            return;
        }

        const labels = data.map(item => {
            const date = new Date(item.timestamp);
            return date.toLocaleDateString() + ' ' + 
                date.toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'});
        });
        const values = data.map(item => item.value);

        console.log('Creating interactions chart with', data.length, 'data points');

        this.charts.interactions = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Interactions',
                    data: values,
                    backgroundColor: 'rgba(108, 117, 125, 0.6)',
                    borderColor: 'rgba(108, 117, 125, 1)',
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: { precision: 0, font: { size: 10 } }
                    },
                    x: {
                        ticks: { maxTicksLimit: 6, font: { size: 10 } }
                    }
                }
            }
        });
    }

    /**
     * Setup form handlers
     */
    setupFormHandlers() {
        const filterForm = document.getElementById('filter-form');
        if (filterForm) {
            filterForm.addEventListener('submit', () => {
                this.showLoading();
            });
        }

        this.setupAutoRefresh();
    }

    /**
     * Setup auto-refresh
     */
    setupAutoRefresh() {
        setInterval(() => {
            this.refreshData();
        }, 5 * 60 * 1000);
    }

    /**
     * Refresh dashboard data
     */
    async refreshData() {
        try {
            const params = new URLSearchParams(window.location.search);
            const response = await fetch(`${this.apiBaseUrl}?${params.toString()}&endpoint=overview`);
            
            if (response.ok) {
                const data = await response.json();
                if (data.success) {
                    this.updateMetrics(data.data);
                }
            }
        } catch (error) {
            console.warn('Failed to refresh analytics data:', error);
        }
    }

    /**
     * Update metrics display
     */
    updateMetrics(data) {
        const metricElements = {
            'total_page_views': data.total_page_views,
            'unique_sessions': data.unique_sessions,
            'avg_session_duration': data.avg_session_duration + 's',
            'bounce_rate': (data.bounce_rate * 100).toFixed(2) + '%',
            'total_interactions': data.total_interactions
        };

        for (const [key, value] of Object.entries(metricElements)) {
            const element = document.querySelector(`[data-metric="${key}"]`);
            if (element) {
                element.textContent = value;
            }
        }
    }

    /**
     * Show loading overlay
     */
    showLoading() {
        const overlay = document.getElementById('loading-overlay');
        if (overlay) {
            overlay.style.display = 'flex';
        }
    }

    /**
     * Hide loading overlay
     */
    hideLoading() {
        const overlay = document.getElementById('loading-overlay');
        if (overlay) {
            overlay.style.display = 'none';
        }
    }

    /**
     * Fetch additional data from API
     */
    async fetchData(endpoint, params = {}) {
        try {
            const queryParams = new URLSearchParams(params);
            const response = await fetch(`${this.apiBaseUrl}?endpoint=${endpoint}&${queryParams.toString()}`);
            
            if (response.ok) {
                const data = await response.json();
                return data.success ? data.data : null;
            }
        } catch (error) {
            console.error(`Failed to fetch ${endpoint} data:`, error);
            return null;
        }
    }

    /**
     * Show a "no data" message in place of a chart
     */
    showNoDataMessage(canvasId, message) {
        const canvas = document.getElementById(canvasId);
        if (!canvas) return;

        const container = canvas.closest('.chart-content');
        if (!container) return;

        // Hide the canvas
        canvas.style.display = 'none';

        // Create and show message
        const messageDiv = document.createElement('div');
        messageDiv.className = 'no-data-message';
        messageDiv.style.cssText = 'text-align: center; padding: 40px; color: #6c757d;';
        messageDiv.innerHTML = `
            <i class="fas fa-chart-line fa-2x mb-3" style="opacity: 0.5;"></i>
            <p>${message}</p>
            <p style="font-size: 0.9em; opacity: 0.7;">Try adjusting your filters or check back later.</p>
        `;
        container.appendChild(messageDiv);
    }
}

// Create ABAUserAnalytics IMMEDIATELY (not waiting for DOMContentLoaded)
console.log('=== Creating ABAUserAnalytics object ===');
console.log('Current pathname:', window.location.pathname);

if (window.location.pathname.includes('/user-analytics')) {
    try {
        console.log('Creating ABAUserAnalyticsDashboard instance...');
        window.analyticsDashboard = new ABAUserAnalyticsDashboard();
        
        // Expose dashboard functionality IMMEDIATELY
        window.ABAUserAnalytics = {
            dashboard: window.analyticsDashboard,
            initializeDashboard: (data) => window.analyticsDashboard.initializeDashboard(data),
            setupFormHandlers: () => window.analyticsDashboard.setupFormHandlers(),
            refreshData: () => window.analyticsDashboard.refreshData(),
            fetchData: (endpoint, params) => window.analyticsDashboard.fetchData(endpoint, params)
        };
        console.log('✓ ABAUserAnalytics created successfully:', typeof window.ABAUserAnalytics);
        
        // Auto-initialize when DOM is ready
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', initializeWithWindowData);
        } else {
            // DOM is already ready
            initializeWithWindowData();
        }
    } catch (error) {
        console.error('Error creating analytics dashboard:', error);
    }
} else {
    console.log('Not on user-analytics page, skipping dashboard creation');
}

/**
 * Initialize dashboard with data from window variables
 */
function initializeWithWindowData() {
    console.log('=== Auto-initializing dashboard with window data ===');
    console.log('pageViewsData:', window.pageViewsData ? window.pageViewsData.length + ' items' : 'undefined');
    console.log('interactionsData:', window.interactionsData ? window.interactionsData.length + ' items' : 'undefined');
    
    if (window.pageViewsData && window.interactionsData && window.ABAUserAnalytics) {
        window.ABAUserAnalytics.initializeDashboard({
            pageViewsData: window.pageViewsData,
            interactionsData: window.interactionsData
        });
        window.ABAUserAnalytics.setupFormHandlers();
        console.log('✓ Dashboard initialized successfully');
    } else {
        console.warn('Cannot initialize dashboard - missing data or ABAUserAnalytics');
    }
}

