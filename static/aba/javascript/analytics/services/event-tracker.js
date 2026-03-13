/**
 * Event Tracker Service
 * Handles specific event tracking
 */

export class EventTracker {
    constructor(analyticsTracker) {
        this.tracker = analyticsTracker;
    }

    /**
     * Track page open event
     */
    trackPageOpen() {
        const eventData = {
            event_type: 'page_open',
            report_id: this.tracker.reportId,
            session_id: this.tracker.sessionId,
            user_id: this.tracker.userId,
            timestamp: new Date().toISOString(),
            url: window.location.href,
            referrer: document.referrer || 'direct',
            user_agent: navigator.userAgent,
            screen_resolution: `${screen.width}x${screen.height}`,
            viewport_size: `${window.innerWidth}x${window.innerHeight}`
        };

        this.tracker.sendAnalyticsEvent(eventData);
    }

    /**
     * Track page close event
     */
    trackPageClose() {
        if (this.tracker.pageCloseTracked) return;
        
        this.tracker.pageCloseTracked = true;
        this.tracker.updateStayTime();
        
        const eventData = {
            event_type: 'page_close',
            report_id: this.tracker.reportId,
            session_id: this.tracker.sessionId,
            user_id: this.tracker.userId,
            timestamp: new Date().toISOString(),
            stay_duration: Math.round(this.tracker.totalStayTime / 1000),
            total_interactions: this.tracker.interactions.length,
            interaction_summary: this.tracker.getInteractionSummary()
        };

        this.tracker.sendAnalyticsEvent(eventData, true);
    }

    /**
     * Track link click
     */
    trackLinkClick(linkType, linkText, linkUrl, additionalData = {}) {
        const eventData = {
            event_type: 'link_click',
            report_id: this.tracker.reportId,
            session_id: this.tracker.sessionId,
            user_id: this.tracker.userId,
            timestamp: new Date().toISOString(),
            link_type: linkType,
            link_text: linkText || 'N/A',
            link_url: linkUrl || 'N/A',
            ...additionalData
        };

        this.tracker.interactions.push({
            type: 'link_click',
            subtype: linkType,
            timestamp: Date.now()
        });

        this.tracker.sendAnalyticsEvent(eventData);
    }

    /**
     * Track filter operation
     */
    trackFilterOperation(filterType, filterValue, resultCount = null, additionalData = {}) {
        const eventData = {
            event_type: 'filter_operation',
            report_id: this.tracker.reportId,
            session_id: this.tracker.sessionId,
            user_id: this.tracker.userId,
            timestamp: new Date().toISOString(),
            filter_type: filterType,
            filter_value: filterValue,
            result_count: resultCount,
            ...additionalData
        };

        this.tracker.interactions.push({
            type: 'filter',
            subtype: filterType,
            timestamp: Date.now()
        });

        this.tracker.sendAnalyticsEvent(eventData);
    }

    /**
     * Track section toggle
     */
    trackSectionToggle(sectionId, sectionTitle, action, additionalData = {}) {
        const eventData = {
            event_type: 'section_toggle',
            report_id: this.tracker.reportId,
            session_id: this.tracker.sessionId,
            user_id: this.tracker.userId,
            timestamp: new Date().toISOString(),
            section_id: sectionId,
            section_title: sectionTitle,
            action: action,
            ...additionalData
        };

        this.tracker.interactions.push({
            type: 'section_toggle',
            subtype: action,
            timestamp: Date.now()
        });

        this.tracker.sendAnalyticsEvent(eventData);
    }

    /**
     * Track modal operation
     */
    trackModalOperation(modalType, action, content = null, additionalData = {}) {
        const eventData = {
            event_type: 'modal_operation',
            report_id: this.tracker.reportId,
            session_id: this.tracker.sessionId,
            user_id: this.tracker.userId,
            timestamp: new Date().toISOString(),
            modal_type: modalType,
            action: action,
            content_type: content,
            ...additionalData
        };

        this.tracker.interactions.push({
            type: 'modal',
            subtype: `${action}_${modalType}`,
            timestamp: Date.now()
        });

        this.tracker.sendAnalyticsEvent(eventData);
    }

    /**
     * Track button click
     */
    trackButtonClick(buttonType, buttonText, additionalData = {}) {
        const eventData = {
            event_type: 'button_click',
            report_id: this.tracker.reportId,
            session_id: this.tracker.sessionId,
            user_id: this.tracker.userId,
            timestamp: new Date().toISOString(),
            button_type: buttonType,
            button_text: buttonText || 'N/A',
            ...additionalData
        };

        this.tracker.interactions.push({
            type: 'button_click',
            subtype: buttonType,
            timestamp: Date.now()
        });

        this.tracker.sendAnalyticsEvent(eventData);
    }

    /**
     * Track scroll event (throttled)
     */
    trackScroll = this.tracker.throttle((scrollDepth) => {
        const eventData = {
            event_type: 'scroll',
            report_id: this.tracker.reportId,
            session_id: this.tracker.sessionId,
            user_id: this.tracker.userId,
            timestamp: new Date().toISOString(),
            scroll_depth: scrollDepth,
            page_height: document.documentElement.scrollHeight,
            viewport_height: window.innerHeight
        };

        this.tracker.sendAnalyticsEvent(eventData);
    }, 2000);
}

