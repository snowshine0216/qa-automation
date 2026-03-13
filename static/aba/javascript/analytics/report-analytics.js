/**
 * ABA Report User Analytics
 * Main analytics module for ABA reports
 */

import { AnalyticsTracker } from './services/analytics-tracker.js';
import { EventTracker } from './services/event-tracker.js';

export class ABAReportUserAnalytics {
    constructor() {
        this.analyticsTracker = new AnalyticsTracker();
        this.eventTracker = new EventTracker(this.analyticsTracker);
        this.init();
    }

    /**
     * Initialize analytics service
     */
    init() {
        this.setupPageVisibilityTracking();
        this.setupUnloadTracking();
        this.eventTracker.trackPageOpen();
        this.startActivityTracking();
    }

    /**
     * Setup page visibility tracking
     */
    setupPageVisibilityTracking() {
        document.addEventListener('visibilitychange', () => {
            const now = Date.now();
            
            if (document.hidden) {
                if (this.analyticsTracker.isVisible) {
                    this.analyticsTracker.totalStayTime += now - this.analyticsTracker.lastActivityTime;
                    this.analyticsTracker.isVisible = false;
                }
            } else {
                this.analyticsTracker.isVisible = true;
                this.analyticsTracker.lastActivityTime = now;
            }
        });
    }

    /**
     * Setup unload tracking
     */
    setupUnloadTracking() {
        window.addEventListener('beforeunload', () => {
            this.eventTracker.trackPageClose();
        });

        window.addEventListener('pagehide', () => {
            this.eventTracker.trackPageClose();
        });
    }

    /**
     * Start periodic activity tracking
     */
    startActivityTracking() {
        setInterval(() => {
            if (this.analyticsTracker.isVisible) {
                this.analyticsTracker.updateStayTime();
            }
        }, 5000);
    }

    /**
     * Setup scroll tracking
     */
    setupScrollTracking() {
        let maxScrollDepth = 0;
        
        window.addEventListener('scroll', () => {
            const scrollTop = window.pageYOffset || document.documentElement.scrollTop;
            const documentHeight = document.documentElement.scrollHeight - window.innerHeight;
            const scrollPercentage = Math.round((scrollTop / documentHeight) * 100);
            
            if (scrollPercentage > maxScrollDepth) {
                maxScrollDepth = scrollPercentage;
                this.eventTracker.trackScroll(scrollPercentage);
            }
        });
    }

    /**
     * Initialize scroll tracking
     */
    initScrollTracking() {
        if (document.readyState === 'loading') {
            document.addEventListener('DOMContentLoaded', () => {
                this.setupScrollTracking();
            });
        } else {
            this.setupScrollTracking();
        }
    }

    // Public API methods
    trackLinkClick(linkType, linkText, linkUrl, additionalData = {}) {
        return this.eventTracker.trackLinkClick(linkType, linkText, linkUrl, additionalData);
    }

    trackFilterOperation(filterType, filterValue, resultCount, additionalData = {}) {
        return this.eventTracker.trackFilterOperation(filterType, filterValue, resultCount, additionalData);
    }

    trackSectionToggle(sectionId, sectionTitle, action, additionalData = {}) {
        return this.eventTracker.trackSectionToggle(sectionId, sectionTitle, action, additionalData);
    }

    trackModalOperation(modalType, action, contentType, additionalData = {}) {
        return this.eventTracker.trackModalOperation(modalType, action, contentType, additionalData);
    }

    trackButtonClick(buttonType, buttonText, additionalData = {}) {
        return this.eventTracker.trackButtonClick(buttonType, buttonText, additionalData);
    }
}

// Initialize analytics when DOM is ready
document.addEventListener('DOMContentLoaded', function() {
    // Check if we're on an ABA report page
    if (window.location.pathname.includes('/aba/') && 
        !window.location.pathname.includes('/user-analytics') &&
        (window.location.pathname.includes('/view-report') || 
         window.location.pathname.includes('/qm/aba/'))) {
        
        try {
            window.abaAnalytics = new ABAReportUserAnalytics();
            window.abaAnalytics.initScrollTracking();
            
            // Attach to window for debugging and external access
            window.ABAUserAnalytics = {
                instance: window.abaAnalytics,
                trackLinkClick: (linkType, linkText, linkUrl, additionalData = {}) => 
                    window.abaAnalytics.trackLinkClick(linkType, linkText, linkUrl, additionalData),
                trackFilterOperation: (filterType, filterValue, resultCount, additionalData = {}) => 
                    window.abaAnalytics.trackFilterOperation(filterType, filterValue, resultCount, additionalData),
                trackSectionToggle: (sectionId, sectionTitle, action, additionalData = {}) => 
                    window.abaAnalytics.trackSectionToggle(sectionId, sectionTitle, action, additionalData),
                trackModalOperation: (modalType, action, contentType, additionalData = {}) => 
                    window.abaAnalytics.trackModalOperation(modalType, action, contentType, additionalData),
                trackButtonClick: (buttonType, buttonText, additionalData = {}) => 
                    window.abaAnalytics.trackButtonClick(buttonType, buttonText, additionalData)
            };
        } catch (error) {
            console.error('Error initializing ABA analytics:', error);
        }
    }
});

