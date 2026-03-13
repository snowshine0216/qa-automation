/**
 * Downloads Management - API Service
 * Handles all API communication for downloads feature
 */

import CONFIG from '../config.js';
import { getCsrfToken } from '../utils/helpers.js';

export class DownloadsAPI {
    /**
     * Fetch list of available files
     * @returns {Promise<{success: boolean, files: Array, count: number}>}
     */
    async listFiles() {
        const response = await fetch(CONFIG.api.endpoints.list, {
            method: 'GET',
            headers: {
                'Content-Type': 'application/json'
            }
        });
        
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}: Failed to load files`);
        }
        
        return response.json();
    }

    /**
     * Upload a single file
     * @param {File} file - File to upload
     * @returns {Promise<{success: boolean, message: string, file?: object}>}
     */
    async uploadFile(file) {
        const formData = new FormData();
        formData.append('file', file, file.name);
        
        const response = await fetch(CONFIG.api.endpoints.upload, {
            method: 'POST',
            body: formData,
            headers: {
                'X-CSRFToken': getCsrfToken() || ''
            }
        });
        
        const data = await response.json();
        
        if (!response.ok) {
            throw new Error(data.error || `Upload failed with status ${response.status}`);
        }
        
        return data;
    }

    /**
     * Delete a file
     * @param {string} filename - Name of file to delete
     * @returns {Promise<{success: boolean, message: string}>}
     */
    async deleteFile(filename) {
        const response = await fetch(
            `${CONFIG.api.endpoints.delete}${encodeURIComponent(filename)}`,
            {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': getCsrfToken() || ''
                }
            }
        );
        
        const data = await response.json();
        
        if (!response.ok) {
            if (response.status === 403) {
                throw new Error('Authentication required. Please log in to delete files.');
            }
            throw new Error(data.error || `Delete failed with status ${response.status}`);
        }
        
        return data;
    }

    /**
     * Get download URL for a file
     * @param {string} filename - Name of file to download
     * @returns {string} Download URL
     */
    getDownloadUrl(filename) {
        return `${CONFIG.api.endpoints.download}${encodeURIComponent(filename)}`;
    }
}

export default DownloadsAPI;








