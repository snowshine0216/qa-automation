/**
 * ABA Review API Service
 * Handles API calls for ABA review functionality
 */

/**
 * Get CSRF token from DOM
 * @returns {string} CSRF token
 */
function getCsrfToken() {
    const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]');
    return csrfToken ? csrfToken.value : '';
}

/**
 * Fetch builds list
 * @returns {Promise<Object>} API response
 */
export async function fetchBuilds() {
    const response = await fetch('/aba/review/api/builds/');
    return await response.json();
}

/**
 * Generate report for build number
 * @param {string} buildNumber - Build number
 * @returns {Promise<Object>} API response
 */
export async function generateReport(buildNumber) {
    // Create AbortController for timeout
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 300000); // 5 minutes timeout
    
    try {
        const response = await fetch('/aba/review/api/generate/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': getCsrfToken()
            },
            body: JSON.stringify({
                build_number: buildNumber
            }),
            signal: controller.signal
        });
        
        clearTimeout(timeoutId);
        return await response.json();
    } catch (error) {
        clearTimeout(timeoutId);
        throw error;
    }
}

