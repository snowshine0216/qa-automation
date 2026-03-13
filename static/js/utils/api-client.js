/**
 * API Client
 * Centralized HTTP client with retry logic and CSRF token handling
 */

export class ApiClient {
    constructor(baseUrl = '', options = {}) {
        this.baseUrl = baseUrl;
        this.defaultOptions = {
            timeout: 300000,  // 5 minutes timeout (increased for long-running operations)
            retries: 0,  // No retries by default - fail fast
            retryDelay: 1000,
            ...options
        };
    }

    async request(endpoint, options = {}) {
        const url = `${this.baseUrl}${endpoint}`;
        const config = {
            ...this.defaultOptions,
            ...options,
            headers: {
                'Content-Type': 'application/json',
                ...this.getCSRFToken(),
                ...options.headers
            }
        };

        return this.requestWithRetry(url, config);
    }

    async requestWithRetry(url, config, attempt = 1) {
        try {
            const controller = new AbortController();
            const timeoutId = setTimeout(
                () => controller.abort(),
                config.timeout
            );

            const response = await fetch(url, {
                ...config,
                signal: controller.signal
            });

            clearTimeout(timeoutId);

            // Parse JSON response body (both success and error responses)
            let responseData;
            try {
                responseData = await response.json();
            } catch (e) {
                responseData = null;
            }

            if (!response.ok) {
                const error = new Error(`HTTP ${response.status}: ${response.statusText}`);
                error.status = response.status;
                error.statusText = response.statusText;
                error.responseData = responseData;  // Attach parsed response data
                throw error;
            }

            return responseData;

        } catch (error) {
            if (attempt < config.retries) {
                await this.sleep(config.retryDelay * attempt);
                return this.requestWithRetry(url, config, attempt + 1);
            }
            throw error;
        }
    }

    async get(endpoint, params = {}, options = {}) {
        // Separate URL query parameters from request options
        const { timeout, retries, retryDelay, ...queryParams } = params;
        
        // Build request options
        const requestOptions = { method: 'GET', ...options };
        if (timeout !== undefined) requestOptions.timeout = timeout;
        if (retries !== undefined) requestOptions.retries = retries;
        if (retryDelay !== undefined) requestOptions.retryDelay = retryDelay;
        
        // Convert query params to query string
        const queryString = Object.keys(queryParams)
            .filter(key => queryParams[key] !== undefined && queryParams[key] !== null)
            .map(key => `${encodeURIComponent(key)}=${encodeURIComponent(queryParams[key])}`)
            .join('&');
        
        // Handle endpoint that may already have query parameters
        const separator = endpoint.includes('?') ? '&' : '?';
        const url = queryString ? `${endpoint}${separator}${queryString}` : endpoint;
        
        return this.request(url, requestOptions);
    }

    async post(endpoint, data, options = {}) {
        return this.request(endpoint, {
            ...options,
            method: 'POST',
            body: JSON.stringify(data)
        });
    }

    async put(endpoint, data, options = {}) {
        return this.request(endpoint, {
            ...options,
            method: 'PUT',
            body: JSON.stringify(data)
        });
    }

    async delete(endpoint, options = {}) {
        return this.request(endpoint, { ...options, method: 'DELETE' });
    }

    getCSRFToken() {
        const token = document.querySelector('[name=csrfmiddlewaretoken]')?.value
            || document.querySelector('meta[name="csrf-token"]')?.content
            || window.csrfToken;

        return token ? { 'X-CSRFToken': token } : {};
    }

    sleep(ms) {
        return new Promise(resolve => setTimeout(resolve, ms));
    }
}

// Default instance
export const apiClient = new ApiClient();
