/**
 * Error Handler
 * Centralized error handling and user messaging
 */

export class ErrorHandler {
    static handle(error, context = '', options = {}) {
        const {
            showToUser = true,
            logToConsole = true,
            logToServer = false
        } = options;

        // Log to console
        if (logToConsole) {
            console.error(`[${context}]`, error);
        }

        // Log to server
        if (logToServer && window.errorTracker) {
            window.errorTracker.log(error, context);
        }

        // Show to user
        if (showToUser) {
            this.showUserMessage(this.getUserMessage(error));
        }

        return error;
    }

    static getUserMessage(error) {
        if (error.response) {
            // HTTP error
            const status = error.response.status;
            if (status === 400) return 'Invalid request. Please check your input.';
            if (status === 401) return 'Please log in to continue.';
            if (status === 403) return 'You don\'t have permission to do that.';
            if (status === 404) return 'Resource not found.';
            if (status >= 500) return 'Server error. Please try again later.';
            return `Error: ${status}`;
        } else if (error.request) {
            // Network error
            return 'Network error. Please check your connection.';
        } else if (error.name === 'AbortError') {
            return 'Request timeout. Please try again.';
        } else {
            // Other error
            return error.message || 'An unexpected error occurred.';
        }
    }

    static showUserMessage(message) {
        // Try to use toast notification if available
        if (window.showToast) {
            window.showToast(message, 'error');
        } else if (window.alert) {
            alert(message);
        } else {
            console.error(message);
        }
    }
}
