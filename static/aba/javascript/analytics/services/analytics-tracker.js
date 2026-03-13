/**
 * ABA Analytics Tracker Service
 * Core analytics tracking functionality
 */

export class AnalyticsTracker {
    constructor() {
        this.sessionId = this.generateSessionId();
        this.reportId = this.extractReportId();
        this.userId = this.extractUserId();
        this.startTime = Date.now();
        this.lastActivityTime = Date.now();
        this.isVisible = true;
        this.totalStayTime = 0;
        this.interactions = [];
        this.pageCloseTracked = false;
    }

    /**
     * Generate unique session ID
     */
    generateSessionId() {
        return 'session_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9);
    }

    /**
     * Extract report ID from URL or page data
     */
    extractReportId() {
        const urlParams = new URLSearchParams(window.location.search);
        const pathParam = urlParams.get('path');
        
        if (pathParam) {
            const buildMatch = pathParam.match(/(\d+\.\d+\.\d+\.\d+)_([A-Za-z]+)/);
            if (buildMatch) {
                return `${buildMatch[1]}_${buildMatch[2]}`;
            }
            
            const buildOnlyMatch = pathParam.match(/(\d+\.\d+\.\d+\.\d+)/);
            if (buildOnlyMatch) {
                return buildOnlyMatch[1];
            }
        }
        
        let reportId = urlParams.get('report_id') || urlParams.get('build_number');
        
        if (!reportId) {
            const titleElement = document.querySelector('h1');
            if (titleElement) {
                const buildMatch = titleElement.textContent.match(/Build:\s*([^\s|]+)/i);
                if (buildMatch) {
                    reportId = buildMatch[1];
                }
            }
        }
        
        if (!reportId) {
            reportId = window.location.pathname.split('/').pop() || 'unknown';
        }
        
        return reportId;
    }

    /**
     * Extract user ID
     */
    extractUserId() {
        const userMetaTag = document.querySelector('meta[name="user-id"]');
        if (userMetaTag) {
            return userMetaTag.getAttribute('content');
        }
        
        if (typeof window.currentUserId !== 'undefined') {
            return window.currentUserId;
        }
        
        const storedUserId = localStorage.getItem('userId') || this.getCookie('userId');
        if (storedUserId) {
            return storedUserId;
        }
        
        return 'anonymous';
    }

    /**
     * Get cookie value by name
     */
    getCookie(name) {
        const value = `; ${document.cookie}`;
        const parts = value.split(`; ${name}=`);
        if (parts.length === 2) {
            return parts.pop().split(';').shift();
        }
        return null;
    }

    /**
     * Get CSRF token
     */
    getCSRFToken() {
        const metaTag = document.querySelector('meta[name="csrf-token"]');
        if (metaTag) {
            return metaTag.getAttribute('content');
        }
        return this.getCookie('csrftoken') || '';
    }

    /**
     * Update total stay time
     */
    updateStayTime() {
        const now = Date.now();
        if (this.isVisible) {
            this.totalStayTime += now - this.lastActivityTime;
            this.lastActivityTime = now;
        }
    }

    /**
     * Get interaction summary
     */
    getInteractionSummary() {
        const summary = {};
        this.interactions.forEach(interaction => {
            const key = `${interaction.type}_${interaction.subtype}`;
            summary[key] = (summary[key] || 0) + 1;
        });
        return summary;
    }

    /**
     * Send analytics event to server
     */
    sendAnalyticsEvent(eventData, useBeacon = false) {
        const url = '/aba/analytics/track/';
        const csrfToken = this.getCSRFToken();
        
        const payload = {
            ...eventData,
            csrfmiddlewaretoken: csrfToken
        };

        if (useBeacon && navigator.sendBeacon) {
            const formData = new FormData();
            Object.keys(payload).forEach(key => {
                formData.append(key, typeof payload[key] === 'object' ? 
                    JSON.stringify(payload[key]) : payload[key]);
            });
            navigator.sendBeacon(url, formData);
        } else {
            fetch(url, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': csrfToken
                },
                body: JSON.stringify(payload),
                keepalive: true
            }).catch(error => {
                console.error('Analytics tracking error:', error);
            });
        }
    }

    /**
     * Throttle function
     */
    throttle(func, delay) {
        let timeoutId;
        let lastExecTime = 0;
        
        return function (...args) {
            const currentTime = Date.now();
            
            if (currentTime - lastExecTime > delay) {
                func.apply(this, args);
                lastExecTime = currentTime;
            } else {
                clearTimeout(timeoutId);
                timeoutId = setTimeout(() => {
                    func.apply(this, args);
                    lastExecTime = Date.now();
                }, delay - (currentTime - lastExecTime));
            }
        };
    }
}

