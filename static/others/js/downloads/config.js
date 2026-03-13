/**
 * Downloads Management - Configuration
 * Centralized constants and configuration for downloads feature
 */

export const CONFIG = {
    api: {
        endpoints: {
            list: '/api/downloads/list/',
            download: '/api/downloads/file/',
            upload: '/api/downloads/upload/',
            delete: '/api/downloads/delete/'
        }
    },
    upload: {
        maxFileSize: 100 * 1024 * 1024, // 100MB per file
        allowedExtensions: null // null means all extensions allowed
    },
    ui: {
        alertAutoDismissMs: 5000,
        toastDurationMs: 3000
    }
};

export default CONFIG;








