/**
 * Downloads Management - File List Component
 * Manages the file listing display and interactions
 */

import { getFileIcon, formatFileSize, formatDate, escapeHtml } from '../utils/helpers.js';

export class FileListComponent {
    /**
     * @param {object} options - Component options
     * @param {HTMLElement} options.tableBody - Table body element
     * @param {HTMLElement} options.tableContainer - Table container element
     * @param {HTMLElement} options.loadingSpinner - Loading spinner element
     * @param {HTMLElement} options.emptyState - Empty state element
     * @param {HTMLElement} options.fileCountBadge - File count badge element
     * @param {boolean} options.isAuthenticated - Whether user is authenticated
     * @param {Function} options.onDownload - Download callback
     * @param {Function} options.onDelete - Delete callback
     */
    constructor(options) {
        this.tableBody = options.tableBody;
        this.tableContainer = options.tableContainer;
        this.loadingSpinner = options.loadingSpinner;
        this.emptyState = options.emptyState;
        this.fileCountBadge = options.fileCountBadge;
        this.isAuthenticated = options.isAuthenticated;
        this.onDownload = options.onDownload;
        this.onDelete = options.onDelete;
        this.files = [];
    }

    /**
     * Show loading state
     */
    showLoading() {
        this.loadingSpinner.style.display = 'block';
        this.emptyState.style.display = 'none';
        this.tableContainer.style.display = 'none';
    }

    /**
     * Hide loading state
     */
    hideLoading() {
        this.loadingSpinner.style.display = 'none';
    }

    /**
     * Render file list
     * @param {Array} files - Array of file objects
     */
    render(files) {
        this.files = files;
        this.hideLoading();
        
        // Update file count
        this.fileCountBadge.textContent = files.length;
        
        if (files.length === 0) {
            this.emptyState.style.display = 'block';
            this.tableContainer.style.display = 'none';
            return;
        }

        this.emptyState.style.display = 'none';
        this.tableContainer.style.display = 'block';
        
        // Clear and rebuild table
        this.tableBody.innerHTML = '';
        files.forEach(file => {
            const row = this.createFileRow(file);
            this.tableBody.appendChild(row);
        });
    }

    /**
     * Create a table row for a file
     * @param {object} file - File object
     * @returns {HTMLTableRowElement} Table row element
     */
    createFileRow(file) {
        const row = document.createElement('tr');
        const icon = getFileIcon(file.name);
        const size = formatFileSize(file.size);
        const date = formatDate(file.modified);
        
        row.innerHTML = `
            <td>
                <div class="file-icon">
                    <i class="${icon}"></i>
                </div>
            </td>
            <td>
                <div class="file-name">${escapeHtml(file.name)}</div>
            </td>
            <td>
                <span class="file-size">${size}</span>
            </td>
            <td>
                <span class="file-date">${date}</span>
            </td>
            <td class="text-end">
                <button class="btn btn-action btn-download btn-sm" data-action="download" data-filename="${escapeHtml(file.name)}">
                    <i class="fas fa-download"></i> Download
                </button>
                ${this.isAuthenticated ? `
                <button class="btn btn-action btn-delete btn-sm ms-2" data-action="delete" data-filename="${escapeHtml(file.name)}">
                    <i class="fas fa-trash"></i> Delete
                </button>
                ` : ''}
            </td>
        `;
        
        // Add event listeners using event delegation pattern
        row.querySelector('[data-action="download"]').addEventListener('click', (e) => {
            const filename = e.currentTarget.dataset.filename;
            this.onDownload(filename);
        });
        
        const deleteBtn = row.querySelector('[data-action="delete"]');
        if (deleteBtn) {
            deleteBtn.addEventListener('click', (e) => {
                const filename = e.currentTarget.dataset.filename;
                this.onDelete(filename);
            });
        }
        
        return row;
    }
}

export default FileListComponent;








