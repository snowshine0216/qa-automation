/**
 * ABA Report Configuration
 * Centralized configuration for ABA report functionality
 */

export const CONFIG = {
    // UI configuration
    ui: {
        animationDuration: 300,
        modalFadeTime: 200,
        scrollBehavior: 'smooth'
    },

    // Filter configuration
    filters: {
        ownerFilterId: 'ownerFilter',
        clearFilterId: 'clearOwnerFilter',
        filterMessageId: 'filterMessage'
    },

    // Table configuration
    tables: {
        rowGroupAttribute: 'data-group',
        ownerAttribute: 'data-owner',
        osStatsClass: 'os-stats-cell',
        newFailureClass: 'new-failure-highlight'
    },

    // Section configuration
    sections: {
        headerClass: 'section-header',
        contentClass: 'section-content',
        collapsedClass: 'collapsed'
    },

    // Modal configuration
    modal: {
        id: 'detailModal',
        titleId: 'modalTitle',
        bodyId: 'modalBody',
        closeClass: 'close'
    },

    // Analytics configuration
    analytics: {
        enabled: true,
        trackSectionToggle: true,
        trackModalOperations: true,
        trackFilterChanges: true
    },

    // Content types
    contentTypes: {
        note: 'note',
        scenario: 'scenario',
        stackTrace: 'stack_trace',
        errorMessage: 'error_message'
    }
};

export default CONFIG;
